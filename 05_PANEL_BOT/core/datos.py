"""Núcleo de datos del Panel Infantil: lectura/escritura atómica, episodios de serie y creador libre de cuentos/canciones."""
import copy, datetime, json, os, re, shutil, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ESTUDIO_DOC = ROOT / "01_ESTUDIO_YOUTUBE_KIDS"
UNIVERSO = ROOT / "02_UNIVERSO_KIDS"
GUION = ROOT / "03_GUIONES_KIDS"
ASSETS = ROOT / "04_ASSETS_KIDS"
BOT = ROOT / "05_PANEL_BOT"
SALIDA = ROOT / "06_SALIDA_KIDS"
VIDEOS_PARA_SUBIR = ROOT / "videos para subir"
IMAGENES_PARA_SUBIR = VIDEOS_PARA_SUBIR / "IMAGENES"
PROYECTO = ROOT / "proyecto_kids.json"
CONFIG = BOT / "config.json"

ESTADOS = ["planificado", "guion", "validado", "voces", "listo"]
TIPOS_PLANO = {"ALEGRE", "DIVERTIDO", "INTERACTIVO", "TIERNO", "EMOCION", "CELEBRACION"}

_LOCK = threading.RLock()


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def epid(n):
    return f"ep{int(n):03d}"


def rjson(p, default=None):
    p = Path(p)
    with _LOCK:
        if not p.exists():
            return default
        try:
            txt = p.read_text(encoding="utf-8-sig").replace("\x00", "").strip()
            if not txt:
                return default
            return json.loads(txt)
        except Exception:
            return default


def safe_replace(src, dst, retries=5, delay=0.10):
    """Reemplazo atómico resiliente en Windows frente a bloqueos temporales (Defender / reproductor / navegador)."""
    src_p, dst_p = Path(src), Path(dst)
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for i in range(max(1, retries)):
        try:
            os.replace(src_p, dst_p)
            return dst_p
        except PermissionError as e:
            last_err = e
            time.sleep(delay * (i + 1))
    # Último recurso: copiar encima si el handle solo bloquea unlink/rename
    try:
        shutil.copyfile(src_p, dst_p)
        try:
            src_p.unlink(missing_ok=True)
        except Exception:
            pass
        return dst_p
    except Exception:
        if last_err:
            raise last_err
        raise


def wjson(p, data):
    p = Path(p)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    with _LOCK:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{threading.get_ident()}.tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        safe_replace(tmp, p)


def rtext(p, default=""):
    p = Path(p)
    with _LOCK:
        return p.read_text(encoding="utf-8-sig") if p.exists() else default


def wtext(p, txt):
    p = Path(p)
    with _LOCK:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{threading.get_ident()}.tmp")
        # newline="\n" evita CRLF (\r\n) que FFmpeg drawtext dibuja como glifo roto .notdef en Windows
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(str(txt).replace("\r\n", "\n").replace("\r", "\n"))
        safe_replace(tmp, p)


def config():
    cfg = {
        "gemini_api_key": "",
        "gemini_model": "gemini-2.5-flash",
        "estilo_default": "3d_pixar",
        "ancho": 1280,
        "alto": 720,
        "fps": 24,
        "volumen_musica": 0.36,
        "subtitulos_quemados": True,
        "badges_educativos": True,
    }
    cfg.update(rjson(CONFIG, {}) or {})
    if cfg.get("gemini_model") in ("gemini-3.6-flash", "gemini-3.8-flash", ""):
        cfg["gemini_model"] = "gemini-2.5-flash"
    return cfg


_FILA = re.compile(r"^\|\s*(\d{3})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")
_BLOQUE = re.compile(r'^##\s*BLOQUE\s*(\d+)\s*:\s*"?(.+?)"?\s*$')


def _parse_temporadas():
    eps = []
    for f in sorted(GUION.glob("TEMPORADA_*.md")):
        temp = f.stem.split("_", 1)[1]
        bloque = "Temporada " + temp
        for line in rtext(f).splitlines():
            mb = _BLOQUE.match(line)
            if mb:
                bloque = f"Bloque {mb.group(1)} · {mb.group(2)}"
                continue
            mf = _FILA.match(line)
            if mf:
                eps.append({
                    "num": int(mf.group(1)),
                    "titulo": mf.group(2).strip(),
                    "trama": mf.group(3).strip(),
                    "formato": mf.group(4).strip(),
                    "bloque": bloque,
                    "personalizado": False,
                })
    return eps


def proyecto():
    with _LOCK:
        p = rjson(PROYECTO) or {"serie": "LILO Y LA PANDILLA ARCOÍRIS", "episodios": {}}
        orig = copy.deepcopy(p)
        eps = p["episodios"]
        for e in _parse_temporadas():
            k = str(e["num"])
            if k not in eps:
                eps[k] = {**e, "estado": "planificado", "estilo_visual": "3d_pixar", "edad_objetivo": "2 a 6 años"}
            elif not eps[k].get("personalizado"):
                for fld in ("titulo", "trama", "formato", "bloque"):
                    eps[k][fld] = e[fld]
            if eps[k]["estado"] == "planificado" and (GUION / f"{epid(e['num'])}.json").exists():
                eps[k]["estado"] = "guion"
        if p != orig or not PROYECTO.exists():
            wjson(PROYECTO, p)
        return p


def episodio(n):
    e = proyecto()["episodios"].get(str(int(n)))
    if not e:
        raise ValueError(f"El video #{n} no existe.")
    return e


def crear_video_libre(titulo, tema_ensenanza, formato="cuento_valores", estilo_visual="3d_pixar", edad="2 a 6 años"):
    """Añade un nuevo video infantil personalizado al panel en 1 clic."""
    with _LOCK:
        p = proyecto()
        eps = p["episodios"]
        nuevo_num = max([int(k) for k in eps.keys()] + [20]) + 1
        eps[str(nuevo_num)] = {
            "num": nuevo_num,
            "titulo": str(titulo).strip() or f"Aventura Mágica #{nuevo_num}",
            "trama": str(tema_ensenanza).strip() or "Aventura educativa llena de alegría, amistad y aprendizaje.",
            "formato": formato,
            "estilo_visual": estilo_visual,
            "edad_objetivo": edad,
            "bloque": "✨ Videos Creados a Medida",
            "estado": "planificado",
            "personalizado": True,
        }
        wjson(PROYECTO, p)
        return eps[str(nuevo_num)]


def set_estado(n, estado, nota=""):
    with _LOCK:
        p = proyecto()
        e = p["episodios"][str(int(n))]
        e["estado"] = estado
        e["ultima_nota"] = nota
        e["actualizado"] = now()
        wjson(PROYECTO, p)


def guion(n):
    return rjson(GUION / f"{epid(n)}.json")


def extraer_json(txt):
    m = re.search(r"```(?:json)?\s*(.*?)```", str(txt), re.S)
    if m:
        txt = m.group(1)
    i, j = txt.find("{"), txt.rfind("}")
    return txt[i:j + 1] if i >= 0 else txt


def guardar_guion(n, data):
    if isinstance(data, str):
        data = json.loads(extraer_json(data))
    data["episodio"] = int(n)
    wjson(GUION / f"{epid(n)}.json", data)
    with _LOCK:
        p = proyecto()
        e = p["episodios"].get(str(int(n)))
        if e and data.get("titulo"):
            e["titulo"] = data["titulo"]
            if data.get("estilo_visual"):
                e["estilo_visual"] = data["estilo_visual"]
            if data.get("formato"):
                e["formato"] = data["formato"]
        wjson(PROYECTO, p)
    set_estado(n, "guion", "guion infantil listo")
    return data


def personajes():
    return {c["id"]: c for c in rjson(UNIVERSO / "personajes_kids.json")["personajes"]}


def actualizar_voz_personaje(cid, voice_id, voice_name=None):
    if "elevenlabs.io/voices/" in str(voice_id):
        voice_id = str(voice_id).split("elevenlabs.io/voices/")[-1].split("?")[0].strip("/")
    voice_id = str(voice_id or "").strip()
    if not voice_id:
        raise ValueError("Voice ID de ElevenLabs vacío.")
    with _LOCK:
        data = rjson(UNIVERSO / "personajes_kids.json")
        cat = {x["id"]: x["nombre"] for x in data.get("catalogo_voces_elevenlabs", [])}
        encontrado = False
        for c in data["personajes"]:
            if c["id"] == cid:
                c.setdefault("elevenlabs", {})["voice_id"] = voice_id
                c["elevenlabs"]["voice_name"] = voice_name or cat.get(voice_id) or f"Voz Personalizada ({voice_id[:8]})"
                encontrado = True
                break
        if not encontrado:
            raise ValueError(f"Personaje '{cid}' no existe.")
        wjson(UNIVERSO / "personajes_kids.json", data)
        return data


def estilos():
    return rjson(UNIVERSO / "estilos_visuales.json")


def pedagogia():
    return rjson(UNIVERSO / "pedagogia_valores.json")

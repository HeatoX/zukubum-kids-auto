"""Pool Automático de Tokens ElevenLabs + Claves Gemini sincronizado con C:\\Users\\PABLO\\Desktop\\Monopolio Cero.
Incluye conexión IPv4 ultrarrápida (<1s, evita bloqueos IPv6 en Windows), rotación automática por cuota
y conmutación transparente a Gemini 2.5 Human TTS / Edge-TTS si se agotan créditos."""
import copy, json, re, subprocess, threading, time
from pathlib import Path
from . import datos as D

EL_POOL_FILE = D.BOT / "elevenlabs_tokens.json"
MONOPOLIO_ENV = Path(r"C:\Users\PABLO\Desktop\Monopolio Cero\config\.env")
MONOPOLIO_EL_TXT = Path(r"C:\Users\PABLO\Desktop\Monopolio Cero\data\elevenlabs_tokens.txt")
SERIE_EL_JSON = Path(r"C:\Users\PABLO\Desktop\SERIE FICCION\05_BOT\elevenlabs_tokens.json")
BANDA_COMPOSER_PY = Path(r"C:\Users\PABLO\Desktop\Banda Msuical\brain\malecon_ai_composer.py")
KIDSTORY_KEYS_JSON = Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\api_keys.json")
KIDSTORY_KEYS_DESKTOP = Path(r"C:\Users\PABLO\Desktop\KidStoryBot\api_keys.json")

_SK_RE = re.compile(r"sk_[A-Za-z0-9_]{32,80}")
_GEMINI_RE = re.compile(r"(?:AQ\.[A-Za-z0-9_\-]{35,90}|AIza[A-Za-z0-9_\-]{30,50})")
_LOCK = threading.RLock()
_ENV_CACHE = {"ts": 0.0, "res": ([], [], "", "")}


def _mask(tok):
    return f"{tok[:9]}…{tok[-5:]}" if tok and len(tok) > 15 else "sin-token"


def _leer_monopolio_env():
    ahora = time.time()
    if _ENV_CACHE["ts"] and (ahora - _ENV_CACHE["ts"]) < 120.0:
        return _ENV_CACHE["res"]
    el_keys, gem_keys, pexels_key, pixabay_key = [], [], "", ""
    for src_path in (MONOPOLIO_ENV, MONOPOLIO_EL_TXT, SERIE_EL_JSON, BANDA_COMPOSER_PY, KIDSTORY_KEYS_JSON, KIDSTORY_KEYS_DESKTOP):
        if src_path.exists():
            try:
                txt = src_path.read_text(encoding="utf-8", errors="ignore")
                for m in _SK_RE.findall(txt):
                    if m not in el_keys:
                        el_keys.append(m)
                for m in _GEMINI_RE.findall(txt):
                    if m not in gem_keys:
                        gem_keys.append(m)
                if src_path == MONOPOLIO_ENV:
                    mp = re.search(r"PEXELS_API_KEY\s*=\s*['\"]?([A-Za-z0-9_\-]+)", txt)
                    if mp:
                        pexels_key = mp.group(1)
                    mx = re.search(r"PIXABAY_API_KEY\s*=\s*['\"]?([A-Za-z0-9_\-]+)", txt)
                    if mx:
                        pixabay_key = mx.group(1)
            except Exception:
                pass
    _ENV_CACHE["ts"] = ahora
    _ENV_CACHE["res"] = (el_keys, gem_keys, pexels_key, pixabay_key)
    return _ENV_CACHE["res"]


def cargar_pool():
    with _LOCK:
        ahora = time.time()
        raw_loaded = D.rjson(EL_POOL_FILE)
        data = copy.deepcopy(raw_loaded) if isinstance(raw_loaded, dict) else {
            "tokens": [],
            "gemini_keys": [],
            "active_index": 0,
            "gemini_index": 0,
            "cooldowns": {},
            "stats": {},
            "modelo_default": "eleven_flash_v2_5",
        }
        orig = copy.deepcopy(data)
        vistos = list(dict.fromkeys(str(t).strip() for t in data.get("tokens", []) if _SK_RE.fullmatch(str(t).strip())))
        gem_vistos = list(dict.fromkeys(str(g).strip() for g in data.get("gemini_keys", []) if len(str(g).strip()) > 25))

        el_ext, gem_ext, _, _ = _leer_monopolio_env()
        for t in el_ext:
            if t not in vistos:
                vistos.append(t)
        for g in gem_ext:
            if g not in gem_vistos:
                gem_vistos.append(g)

        cfg_gem = (D.config().get("gemini_api_key") or "").strip()
        if cfg_gem and cfg_gem not in gem_vistos:
            gem_vistos.insert(0, cfg_gem)

        data["tokens"] = vistos
        data["gemini_keys"] = gem_vistos
        data["cooldowns"] = {k: v for k, v in (data.get("cooldowns") or {}).items() if k in vistos and float(v) > ahora}
        data.setdefault("stats", {})
        data["active_index"] = (int(data.get("active_index", 0)) % len(vistos)) if vistos else 0
        data["gemini_index"] = (int(data.get("gemini_index", 0)) % len(gem_vistos)) if gem_vistos else 0
        if not data.get("modelo_default"):
            data["modelo_default"] = "eleven_flash_v2_5"
        if data != orig or raw_loaded is None:
            D.wjson(EL_POOL_FILE, data)
        return data


def agregar_tokens(texto):
    nuevos_el = _SK_RE.findall(texto or "")
    nuevos_gem = _GEMINI_RE.findall(texto or "")
    with _LOCK:
        data = cargar_pool()
        ag_el, ag_gem = 0, 0
        for t in nuevos_el:
            if t not in data["tokens"]:
                data["tokens"].append(t)
                ag_el += 1
        for g in nuevos_gem:
            if g not in data["gemini_keys"]:
                data["gemini_keys"].append(g)
                ag_gem += 1
        D.wjson(EL_POOL_FILE, data)
    return {"agregados_elevenlabs": ag_el, "agregados_gemini": ag_gem, "total_elevenlabs": len(data["tokens"])}


def cambiar_modelo(modelo_id):
    if modelo_id not in ("eleven_multilingual_v2", "eleven_flash_v2_5"):
        modelo_id = "eleven_flash_v2_5"
    with _LOCK:
        data = cargar_pool()
        data["modelo_default"] = modelo_id
        D.wjson(EL_POOL_FILE, data)
    return modelo_id


def estado_pool():
    with _LOCK:
        data = cargar_pool()
        ahora = time.time()
        tokens = data["tokens"]
        cd = data.get("cooldowns", {})
        disp = [t for t in tokens if float(cd.get(t, 0)) <= ahora]
        detalle = []
        for idx, t in enumerate(tokens, 1):
            rest = max(0, int(float(cd.get(t, 0)) - ahora))
            st = data.get("stats", {}).get(t, {})
            detalle.append({
                "idx": idx,
                "mask": _mask(t),
                "disponible": rest == 0,
                "espera_min": round(rest / 60, 1) if rest else 0,
                "ok": st.get("ok", 0),
                "chars": st.get("chars", 0),
            })
        return {
            "total": len(tokens),
            "disponibles": len(disp),
            "gemini_keys": len(data.get("gemini_keys", [])),
            "activo_idx": (data["active_index"] + 1) if tokens else 0,
            "modelo": data.get("modelo_default", "eleven_flash_v2_5"),
            "tokens": detalle,
        }


def obtener_gemini_keys():
    import os
    with _LOCK:
        data = cargar_pool()
        keys = list(data.get("gemini_keys", []))
        for env_name in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_BACKUP_KEY"):
            ek = (os.environ.get(env_name) or "").strip()
            if ek and ek not in keys:
                keys.insert(0, ek)
        if not keys:
            return []
        idx = int(data.get("gemini_index", 0)) % len(keys)
        data["gemini_index"] = (idx + 1) % len(keys)
        try:
            D.wjson(EL_POOL_FILE, data)
        except Exception:
            pass
        return [keys[(idx + i) % len(keys)] for i in range(len(keys))]


def sintetizar_elevenlabs(
    texto: str,
    voice_id: str,
    out_mp3: Path,
    stability: float = 0.42,
    similarity_boost: float = 0.82,
    style: float = 0.28,
    speed: float = 1.0,
    previous_text: str = None,
    next_text: str = None,
    modelo: str = None,
):
    """Sintetiza audio en ElevenLabs por IPv4 directo (<1s) rotando automáticamente todos los tokens sk_ disponibles."""
    voice_id = str(voice_id or "").strip().strip("/")
    if not voice_id:
        raise ValueError("Voice ID de ElevenLabs vacío.")

    with _LOCK:
        data = cargar_pool()
        tokens = list(data["tokens"])
        start_idx = int(data.get("active_index", 0))
        mod = modelo or data.get("modelo_default") or "eleven_flash_v2_5"

    if not tokens:
        raise RuntimeError("No hay tokens ElevenLabs configurados.")

    ahora = time.time()
    orden = [tokens[(start_idx + i) % len(tokens)] for i in range(len(tokens))]
    sanos = [t for t in orden if float(data["cooldowns"].get(t, 0)) <= ahora]
    enfriando = sorted(
        [t for t in orden if float(data["cooldowns"].get(t, 0)) > ahora],
        key=lambda x: float(data["cooldowns"].get(x, 0)),
    )
    candidatos = sanos + enfriando[:3]

    out_mp3 = Path(out_mp3)
    out_mp3.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "text": texto,
        "model_id": mod,
        "voice_settings": {
            "stability": round(max(0.20, min(0.95, float(stability))), 2),
            "similarity_boost": round(max(0.30, min(0.98, float(similarity_boost))), 2),
            "style": round(max(0.0, min(0.85, float(style))), 2),
            "speed": round(max(0.75, min(1.20, float(speed))), 2),
            "use_speaker_boost": True,
        },
    }
    if mod == "eleven_flash_v2_5":
        payload["language_code"] = "es"
    if previous_text:
        payload["previous_text"] = str(previous_text)[-240:]
    if next_text:
        payload["next_text"] = str(next_text)[:240]

    tid = threading.get_ident()
    body_file = out_mp3.with_name(f".{out_mp3.stem}.{tid}.el_req.json")
    raw_out = out_mp3.with_name(f".{out_mp3.stem}.{tid}.el_raw.mp3")
    body_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    ultimo_err = "Sin respuesta"
    try:
        for tok in candidatos:
            idx_h = tokens.index(tok) + 1
            for intento in range(2):
                r = subprocess.run(
                    [
                        "curl.exe", "-4", "-s", "-m", "35",
                        "-w", "%{http_code}",
                        "-o", str(raw_out),
                        "-H", f"xi-api-key: {tok}",
                        "-H", "Content-Type: application/json; charset=utf-8",
                        "--data-binary", f"@{body_file}",
                        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                    ],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                http_code = (r.stdout or "").strip()
                if http_code == "200" and raw_out.exists() and raw_out.stat().st_size > 1200:
                    D.safe_replace(raw_out, out_mp3)
                    with _LOCK:
                        d2 = cargar_pool()
                        t_list = d2.get("tokens", [])
                        if tok in t_list:
                            d2["active_index"] = t_list.index(tok)
                            d2["cooldowns"].pop(tok, None)
                            st = d2["stats"].setdefault(tok, {"ok": 0, "chars": 0, "err": 0})
                            st["ok"] = st.get("ok", 0) + 1
                            st["chars"] = st.get("chars", 0) + len(texto)
                            D.wjson(EL_POOL_FILE, d2)
                    return {"proveedor": "ElevenLabs", "token_idx": idx_h, "modelo": mod, "chars": len(texto)}

                err_body = ""
                if raw_out.exists() and raw_out.stat().st_size < 8000:
                    err_body = raw_out.read_text(encoding="utf-8", errors="ignore")[:240]
                ultimo_err = f"HTTP {http_code}: {err_body}"
                low = err_body.lower()
                if http_code in ("401", "402", "403") or (http_code == "429" and "concurrent" not in low):
                    cd_s = 300
                elif http_code == "429":
                    cd_s = 25
                else:
                    cd_s = 0
                if cd_s > 0:
                    with _LOCK:
                        d2 = cargar_pool()
                        t_list = d2.get("tokens", [])
                        if tok in t_list:
                            d2["cooldowns"][tok] = round(time.time() + cd_s, 1)
                            d2["active_index"] = (t_list.index(tok) + 1) % len(t_list)
                            D.wjson(EL_POOL_FILE, d2)
                    break
                time.sleep(0.9)
    finally:
        body_file.unlink(missing_ok=True)
        raw_out.unlink(missing_ok=True)

    raise RuntimeError(f"ElevenLabs sin cuota o ocupado ({ultimo_err})")

"""Pool automático de 23+ tokens Hugging Face ZeroGPU (sincronizado con Banda Msuical y SERIE FICCION)."""
import copy, json, re, time, threading, concurrent.futures
from pathlib import Path
from gradio_client import Client
from . import datos as D

POOL_FILE = D.BOT / "hf_tokens.json"
FUENTES_EXTERNAS = [
    Path(r"C:\Users\PABLO\Desktop\Banda Msuical\brain\hf_tokens.json"),
    Path(r"C:\Users\PABLO\Desktop\SERIE FICCION\05_BOT\hf_tokens.json"),
    Path(r"C:\Users\PABLO\Desktop\Monopolio Cero\data\hf_tokens.txt"),
    Path(r"C:\Users\PABLO\Desktop\Monopolio Cero\config\.env"),
    Path(r"C:\Users\PABLO\Desktop\Banda Msuical\brain\malecon_ai_composer.py"),
    Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\api_keys.json"),
    Path(r"C:\Users\PABLO\Desktop\KidStoryBot\api_keys.json"),
]
_TOKEN_RE = re.compile(r"hf_[A-Za-z0-9]{25,60}")
_WAIT_HMS_RE = re.compile(r"(\d+):(\d{2}):(\d{2})")
_WAIT_MIN_RE = re.compile(r"(\d+)\s*(?:min|minute)", re.I)
_WAIT_SEC_RE = re.compile(r"(\d+)\s*(?:sec|second|s\b)", re.I)

_LOCK = threading.RLock()
_CLIENT_CACHE = {}
_RR_CURSOR = 0
_EXT_CACHE = {"ts": 0.0, "tokens": []}


def _mask(tok):
    return f"{tok[:7]}…{tok[-4:]}" if tok else "anónimo"


def _escanear_fuentes_externas(ahora: float):
    if _EXT_CACHE["tokens"] and (ahora - _EXT_CACHE["ts"]) < 120.0:
        return _EXT_CACHE["tokens"]
    hallados = []
    for ext_path in FUENTES_EXTERNAS:
        if ext_path.exists():
            try:
                raw_txt = ext_path.read_text(encoding="utf-8", errors="ignore")
                for m_tok in _TOKEN_RE.findall(raw_txt):
                    t = str(m_tok).strip()
                    if _TOKEN_RE.fullmatch(t) and t not in hallados:
                        hallados.append(t)
            except Exception:
                pass
    _EXT_CACHE["ts"] = ahora
    _EXT_CACHE["tokens"] = hallados
    return hallados


def cargar_pool():
    with _LOCK:
        ahora = time.time()
        raw_loaded = D.rjson(POOL_FILE)
        data = copy.deepcopy(raw_loaded) if isinstance(raw_loaded, dict) else {"tokens": [], "active_index": 0, "cooldowns": {}, "stats": {}}
        orig = copy.deepcopy(data)
        vistos = list(dict.fromkeys(str(t).strip() for t in data.get("tokens", []) if _TOKEN_RE.fullmatch(str(t).strip())))

        for t in _escanear_fuentes_externas(ahora):
            if t not in vistos:
                vistos.append(t)

        data["tokens"] = vistos
        # Limpiar cooldowns vencidos o excesivos (>12 min)
        cd_clean = {}
        for k, v in (data.get("cooldowns") or {}).items():
            if k in vistos and float(v) > ahora:
                cd_clean[k] = min(float(v), round(ahora + 720, 1))
        data["cooldowns"] = cd_clean
        data.setdefault("stats", {})
        data["active_index"] = (int(data.get("active_index", 0)) % len(vistos)) if vistos else 0
        if data != orig or raw_loaded is None:
            D.wjson(POOL_FILE, data)
        return data


def agregar_tokens(texto):
    nuevos = _TOKEN_RE.findall(texto or "")
    with _LOCK:
        data = cargar_pool()
        agregados = 0
        for t in nuevos:
            if t not in data["tokens"]:
                data["tokens"].append(t)
                agregados += 1
        D.wjson(POOL_FILE, data)
    return {"agregados": agregados, "total": len(data["tokens"])}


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
            detalle.append({"idx": idx, "mask": _mask(t), "disponible": rest == 0,
                            "espera_min": round(rest / 60, 1) if rest else 0, "ok": st.get("ok", 0)})
        return {"total": len(tokens), "disponibles": len(disp),
                "activo_idx": (data["active_index"] + 1) if tokens else 0, "tokens": detalle}


def _segundos_cooldown_error(err_txt):
    low = err_txt.lower()
    if any(k in low for k in ("401", "unauthorized", "invalid token", "invalid credentials", "forbidden", "403")):
        return 600
    if any(k in low for k in ("paused", "sleeping", "runtime_error", "failed to allocate", "could not build", "connection error", "timeout")):
        return 0  # Pausa o fallo transitorio de la infraestructura del Space, no es agotamiento de cuota del token
    es_cuota = any(k in low for k in (
        "quota", "zerogpu", "exceeded", "rate limit", "429", "too many requests",
        "try again in", "daily limit", "sign-up", "subscribe to pro", "upgrade to pro", "pro account",
    ))
    if not es_cuota:
        return 0
    m = _WAIT_HMS_RE.search(err_txt)
    if m:
        return max(60, min(600, int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + 15))
    m2 = _WAIT_MIN_RE.search(err_txt)
    if m2:
        return max(60, min(600, int(m2.group(1)) * 60 + 15))
    m3 = _WAIT_SEC_RE.search(err_txt)
    if m3:
        return max(30, min(600, int(m3.group(1)) + 12))
    return 240


def _obtener_cliente(space_id, token):
    key = (space_id, token or "")
    with _LOCK:
        cli = _CLIENT_CACHE.get(key)
    if cli is None:
        cli = Client(space_id, token=token or None, verbose=False)
        with _LOCK:
            if len(_CLIENT_CACHE) >= 32:
                _CLIENT_CACHE.pop(next(iter(_CLIENT_CACHE)), None)
            _CLIENT_CACHE[key] = cli
    return cli


def tokens_sanos():
    """Devuelve la lista rotada de tokens Hugging Face actualmente sanos (sin cooldown), o todos si están enfriando."""
    with _LOCK:
        data = cargar_pool()
        tokens = list(data["tokens"])
        if not tokens:
            return []
        ahora = time.time()
        start = data.get("active_index", 0) % len(tokens)
        ordenados = tokens[start:] + tokens[:start]
        sanos = [t for t in ordenados if float(data["cooldowns"].get(t, 0)) <= ahora]
        return sanos if sanos else ordenados


def tokens_candidatos():
    """Retorna la lista priorizada de los 23+ tokens de Hugging Face (idéntico a Banda Musical get_prioritized_tokens)."""
    global _RR_CURSOR
    with _LOCK:
        data = cargar_pool()
        tokens = list(data["tokens"])
        start_idx = (int(data.get("active_index", 0)) + _RR_CURSOR) % max(1, len(tokens))
        _RR_CURSOR = (_RR_CURSOR + 1) % max(1, len(tokens))
        ahora = time.time()
        orden = [tokens[(start_idx + i) % len(tokens)] for i in range(len(tokens))] if tokens else []
        sanos = [t for t in orden if float(data["cooldowns"].get(t, 0)) <= ahora]
        enfriando = sorted(
            [t for t in orden if float(data["cooldowns"].get(t, 0)) > ahora],
            key=lambda x: float(data["cooldowns"].get(x, 0)),
        )
        return sanos + enfriando + [None]


def marcar_exito(tok):
    if not tok:
        return
    with _LOCK:
        d2 = cargar_pool()
        tokens = d2.get("tokens", [])
        if tok in tokens:
            d2["active_index"] = tokens.index(tok)
            d2["cooldowns"].pop(tok, None)
            st = d2["stats"].setdefault(tok, {"ok": 0, "err": 0})
            st["ok"] = st.get("ok", 0) + 1
            D.wjson(POOL_FILE, d2)


def registrar_error_cuota(tok, err_msg=""):
    if not tok:
        return
    cd_seg = _segundos_cooldown_error(str(err_msg or "")) or 180
    with _LOCK:
        d2 = cargar_pool()
        tokens = d2.get("tokens", [])
        if tok in tokens:
            st = d2["stats"].setdefault(tok, {"ok": 0, "err": 0})
            st["err"] = st.get("err", 0) + 1
            d2["cooldowns"][tok] = round(time.time() + cd_seg, 1)
            d2["active_index"] = (tokens.index(tok) + 1) % len(tokens)
            D.wjson(POOL_FILE, d2)


def ejecutar_zerogpu(space_id, call_fn, max_intentos=10, on_rotate=None):
    global _RR_CURSOR
    with _LOCK:
        data = cargar_pool()
        tokens = list(data["tokens"])
        start_idx = (int(data.get("active_index", 0)) + _RR_CURSOR) % max(1, len(tokens))
        _RR_CURSOR = (_RR_CURSOR + 1) % max(1, len(tokens))

    ahora = time.time()
    candidatos = []
    if tokens:
        orden = [tokens[(start_idx + i) % len(tokens)] for i in range(len(tokens))]
        sanos = [t for t in orden if float(data["cooldowns"].get(t, 0)) <= ahora]
        enfriando = sorted([t for t in orden if float(data["cooldowns"].get(t, 0)) > ahora],
                           key=lambda x: float(data["cooldowns"].get(x, 0)))
        candidatos = sanos + enfriando
    candidatos.append(None)

    ultimo_err = None
    intentos = 0
    for tok in candidatos:
        if intentos >= max_intentos:
            break
        intentos += 1
        idx_h = (tokens.index(tok) + 1) if (tok and tok in tokens) else 0
        etiqueta = f"Token #{idx_h}/{len(tokens)}" if idx_h else "Anónimo"
        try:
            cli = _obtener_cliente(space_id, tok)
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                res = ex.submit(call_fn, cli).result(timeout=160)
            if tok:
                with _LOCK:
                    d2 = cargar_pool()
                    t_list = d2.get("tokens", [])
                    if tok in t_list:
                        d2["active_index"] = (t_list.index(tok) + 1) % len(t_list)
                        d2["cooldowns"].pop(tok, None)
                        st = d2["stats"].setdefault(tok, {"ok": 0, "err": 0})
                        st["ok"] = st.get("ok", 0) + 1
                        D.wjson(POOL_FILE, d2)
            return res, etiqueta
        except Exception as e:
            ultimo_err = e
            msg = str(e)
            with _LOCK:
                _CLIENT_CACHE.pop((space_id, tok or ""), None)
            cd_seg = _segundos_cooldown_error(msg)
            if tok:
                with _LOCK:
                    d2 = cargar_pool()
                    t_list = d2.get("tokens", [])
                    if tok in t_list:
                        st = d2["stats"].setdefault(tok, {"ok": 0, "err": 0})
                        st["err"] = st.get("err", 0) + 1
                        if cd_seg > 0:
                            d2["cooldowns"][tok] = round(time.time() + cd_seg, 1)
                        d2["active_index"] = (t_list.index(tok) + 1) % len(t_list)
                        D.wjson(POOL_FILE, d2)
            if on_rotate:
                motivo = "cuota ZeroGPU agotada, rotando token" if cd_seg > 0 else f"reintentando ({msg[:65]})"
                on_rotate(f"{etiqueta}: {motivo}")
            if cd_seg == 0 and any(k in msg.lower() for k in ("runtime_error", "paused", "sleeping", "not found", "503", "502")):
                if intentos >= 2:
                    break
            time.sleep(0.8)
    raise RuntimeError(f"ZeroGPU ({space_id}) no disponible tras {intentos} intentos: {ultimo_err}")

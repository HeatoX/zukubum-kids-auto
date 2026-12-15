"""Monitor de progreso en tiempo real para el Panel Creador de Videos para Niños."""
import threading, time

_LOCK = threading.Lock()
_STATE = {
    "activo": False, "macro": False, "ep": None, "tarea": "", "fase": "",
    "actual": 0, "total": 100, "pct": 0, "detalle": "Listo para crear",
    "t0": 0.0, "cancelar": False, "logs": [], "resultado": None, "error": None,
}


def _stamp():
    return time.strftime("%H:%M:%S")


def _push_log(msg):
    if not msg:
        return
    ln = f"[{_stamp()}] {msg}"
    if not _STATE["logs"] or _STATE["logs"][-1] != ln:
        _STATE["logs"].append(ln)
        if len(_STATE["logs"]) > 45:
            _STATE["logs"] = _STATE["logs"][-45:]


def log(msg):
    with _LOCK:
        _push_log(msg)


def iniciar_macro(tarea, total, ep=None, detalle="Preparando estudio infantil…"):
    with _LOCK:
        _STATE.update({
            "activo": True, "macro": True, "ep": ep, "tarea": tarea, "fase": "Iniciando",
            "actual": 0, "total": max(1, int(total)), "pct": 1, "detalle": detalle,
            "t0": time.time(), "cancelar": False, "logs": [], "resultado": None, "error": None,
        })
        _push_log(f"🌈 {tarea} — {detalle}")


def avanzar_macro(actual, fase="", detalle="", log_msg=None):
    with _LOCK:
        tot = max(1, _STATE["total"])
        _STATE["actual"] = int(actual)
        _STATE["pct"] = min(99, max(1, int(round(actual * 100 / tot))))
        if fase:
            _STATE["fase"] = fase
        if detalle:
            _STATE["detalle"] = detalle
        if log_msg:
            _push_log(log_msg)


def terminar_macro(detalle="¡Video infantil terminado!", resultado=None):
    with _LOCK:
        _STATE.update({
            "activo": False, "macro": False, "pct": 100, "actual": _STATE["total"],
            "fase": "¡Listo!", "detalle": detalle, "resultado": resultado, "cancelar": False,
        })
        _push_log(f"🎉 {detalle}")


def error_macro(msg):
    with _LOCK:
        _STATE.update({
            "activo": False, "macro": False, "fase": "Pausado",
            "detalle": str(msg), "error": str(msg), "cancelar": False,
        })
        _push_log(f"⚠️ {msg}")


def solicitar_cancelacion():
    with _LOCK:
        if _STATE["activo"]:
            _STATE["cancelar"] = True
            _STATE["detalle"] = "Pausando al terminar la escena actual (todo queda guardado)…"
            _push_log("⏹ Pausa segura solicitada…")
            return True
        return False


def cancelado():
    with _LOCK:
        return bool(_STATE["cancelar"])


def ocupado():
    with _LOCK:
        return bool(_STATE["activo"])


def iniciar(tarea, total=100, detalle="Iniciando…"):
    with _LOCK:
        if _STATE["macro"]:
            _STATE["detalle"] = detalle
            _push_log(f"▶ {tarea}: {detalle}")
            return
        _STATE.update({
            "activo": True, "macro": False, "tarea": tarea, "fase": tarea,
            "actual": 0, "total": max(1, int(total)), "pct": 2, "detalle": detalle,
            "t0": time.time(), "cancelar": False, "resultado": None, "error": None,
        })
        _push_log(f"▶ {tarea}")


def avanzar(actual, detalle=""):
    with _LOCK:
        if _STATE["macro"]:
            if detalle:
                _STATE["detalle"] = detalle
            return
        tot = max(1, _STATE["total"])
        _STATE.update({"actual": int(actual), "pct": min(99, max(2, int(round(actual * 100 / tot)))),
                       "detalle": detalle or _STATE["detalle"]})


def terminar(detalle="Completado"):
    with _LOCK:
        if _STATE["macro"]:
            _STATE["detalle"] = detalle
            _push_log(f"✓ {detalle}")
            return
        _STATE.update({"activo": False, "pct": 100, "actual": _STATE["total"], "detalle": detalle, "cancelar": False})
        _push_log(f"✓ {detalle}")


def error(msg):
    with _LOCK:
        if _STATE["macro"]:
            _push_log(f"✗ {msg}")
            return
        _STATE.update({"activo": False, "detalle": f"Error: {msg}", "error": str(msg), "cancelar": False})
        _push_log(f"✗ Error: {msg}")


def estudio_ocupado(shorts_mgr=None, music_mgr=None):
    """Devuelve (ocupado_bool, motivo_str) verificando Episodios Largos, Shorts y Canciones."""
    if ocupado():
        st = estado()
        return True, f"Hay una producción de episodio en curso ({st.get('tarea') or 'Video Largo'})."
    if shorts_mgr is not None and getattr(shorts_mgr, "activo", False):
        return True, "La Fábrica de Shorts 9:16 está produciendo en este momento."
    if music_mgr is not None:
        try:
            mst = music_mgr.estado()
            if mst.get("running"):
                return True, f"El Estudio Musical está produciendo «{mst.get('current_title') or mst.get('song_title') or 'Canción'}»."
        except Exception:
            pass
    return False, ""


def estado():
    with _LOCK:
        seg = round(time.time() - _STATE["t0"], 1) if _STATE["t0"] and _STATE["activo"] else 0.0
        return {**_STATE, "logs": list(_STATE["logs"][-22:]), "segundos": seg}

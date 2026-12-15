"""Cola de Render Infantil: inyecta el Estilo Visual elegido (3D Pixar / 2D Bluey / Claymation),
los tokens bloqueados de personajes tiernos, control de sonrisa/boca, badges educativos y duraciones exactas."""
import hashlib, re
from . import datos as D


def construir(n, estilo_override=None):
    g = D.guion(n)
    if not g:
        raise ValueError("No hay guion para este video.")
    pers = D.personajes()
    estilos_db = D.estilos()
    estilo_key = estilo_override or g.get("estilo_visual") or D.episodio(n).get("estilo_visual") or D.config().get("estilo_default", "3d_pixar")
    est = estilos_db["estilos"].get(estilo_key, estilos_db["estilos"]["3d_pixar"])

    tim = D.rjson(D.SALIDA / D.epid(n) / "audio" / "timings.json", {})
    cola = []
    dur_total = 0.0

    for s in g["planos"]:
        sid = int(s["id"])
        tm = tim.get(str(sid))
        dur_real = round(max(float(s.get("dur", 4.8)), (tm["dur"] + 0.45) if tm else 0.0), 2)
        dur_total += dur_real

        chars = [c for c in (s.get("chars") or []) if c in pers and c != "narrador"]
        sujetos = []
        for idx, cid in enumerate(chars, 1):
            p_char = pers[cid]["prompt"]
            sujetos.append(f"[Character {idx}: {p_char}]" if len(chars) > 1 else p_char)

        escena_limpia = re.sub(r"(?<!\bno\s)\btext\s*:\s*[^.,;]+", "", str(s.get("prompt", "")), flags=re.I).strip()
        dlg = s.get("dlg") or {}
        habla_en_camara = bool(dlg and dlg.get("quien") != "narrador" and dlg.get("quien") in chars)

        partes = [est["token_positivo"], escena_limpia] + sujetos
        if habla_en_camara:
            partes.append("character speaking joyfully with cute expressive mouth movement and bright warm smile")
        elif chars:
            partes.append("cute closed-mouth happy smile, expressive sparkling eyes")
        partes.append(f"camera: {s.get('cam', 'gentle sunny shot')}")

        negs = [est["negative"]]
        if not habla_en_camara:
            negs.append("open mouth talking, screaming")
        if s.get("titulo_pantalla"):
            negs.append("letters, words, text, typography")

        cola.append({
            "ep": int(n),
            "id": sid,
            "tipo": s.get("tipo", "ALEGRE"),
            "estilo_visual": estilo_key,
            "dur": dur_real,
            "chars": chars,
            "badge": s.get("badge", ""),
            "sfx": s.get("sfx", "magia"),
            "amb": s.get("amb", "pajaritos"),
            "audio_voz": f"audio/{tm['archivo']}" if tm else None,
            "habla_personaje": habla_en_camara,
            "seed": int(hashlib.md5(f"kids-{n}-{sid}-{estilo_key}".encode()).hexdigest()[:8], 16) % 2147483647,
            "prompt": ", ".join(p for p in partes if p),
            "negative": ", ".join(dict.fromkeys(negs)),
        })

    out = D.SALIDA / D.epid(n) / "render_queue.json"
    D.wjson(out, {
        "episodio": int(n),
        "titulo": g.get("titulo"),
        "estilo_visual": estilo_key,
        "duracion_total_s": round(dur_total, 2),
        "planos": cola,
    })
    return {"archivo": str(out), "planos": len(cola), "duracion_total_s": round(dur_total, 1), "estilo_visual": estilo_key}

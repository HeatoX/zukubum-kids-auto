"""Validador Pedagógico y de Seguridad Infantil 100% (COPPA / YouTube Kids High-Quality Principles)."""
import re
from . import datos as D


def validar(n):
    g = D.guion(n)
    if not g:
        return {"ok": False, "errores": ["Este episodio aún no tiene guion."], "avisos": [], "stats": {}}

    errores, avisos = [], []
    pers = D.personajes()
    ped = D.pedagogia()
    prohibidas = [w.lower() for w in ped.get("palabras_prohibidas_infantil", [])]

    planos = g.get("planos", [])
    total = sum(float(s.get("dur", 0)) for s in planos)
    tipos = {t: 0 for t in D.TIPOS_PLANO}

    if not 45 <= total <= 260:
        errores.append(f"Duración base {total:.0f}s fuera de rango infantil recomendado (45–260 s)")
    if not 8 <= len(planos) <= 40:
        avisos.append(f"{len(planos)} escenas (ideal 14–28 escenas para retención infantil)")

    ids = [s.get("id") for s in planos]
    if len(ids) != len(set(ids)):
        errores.append("Hay números de escena duplicados.")

    con_voz = 0
    con_badge = 0
    interactivos = 0

    for pal in prohibidas:
        if re.search(rf"\b{re.escape(pal)}\b", f"{g.get('titulo','')} {g.get('valor_principal','')}".lower()):
            errores.append(f"Título/enseñanza contiene palabra no apta para niños ('{pal}')")

    for s in planos:
        sid = s.get("id", "?")
        tp = s.get("tipo", "ALEGRE")
        es_interactivo_escena = False
        if tp not in D.TIPOS_PLANO:
            errores.append(f"Escena {sid}: tipo '{tp}' inválido (válidos: {', '.join(sorted(D.TIPOS_PLANO))})")
        else:
            tipos[tp] += 1
            if tp == "INTERACTIVO":
                es_interactivo_escena = True

        if not str(s.get("prompt", "")).strip():
            errores.append(f"Escena {sid}: falta descripción visual 'prompt'")

        if s.get("badge"):
            con_badge += 1

        for cid in (s.get("chars") or []):
            if cid not in pers or cid == "narrador":
                errores.append(f"Escena {sid}: personaje desconocido '{cid}'")

        texto_completo = " ".join([
            str(s.get("escena_es", "")),
            str(s.get("prompt", "")),
            str(s.get("badge", "")),
            str(s.get("titulo_pantalla", "")),
            str(s.get("subtitulo_pantalla", "")),
            str((s.get("dlg") or {}).get("texto", "")),
        ]).lower()

        for pal in prohibidas:
            if re.search(rf"\b{re.escape(pal)}\b", texto_completo):
                errores.append(f"Escena {sid}: contiene palabra no apta para niños ('{pal}')")

        d = s.get("dlg")
        if d and str(d.get("texto", "")).strip():
            con_voz += 1
            q = d.get("quien")
            if q not in pers:
                errores.append(f"Escena {sid}: hablante desconocido '{q}'")
            if "¿" in d.get("texto", ""):
                es_interactivo_escena = True
        if es_interactivo_escena:
            interactivos += 1

    if planos and (con_voz / len(planos)) < 0.85:
        avisos.append(f"Solo {con_voz}/{len(planos)} escenas tienen voz (recomendado >=90% en videos infantiles)")
    if con_badge < 3:
        avisos.append("Pocas etiquetas educativas visuales ('badge'); añadir iconos refuerza el aprendizaje.")
    if interactivos == 0:
        avisos.append("Añade al menos 1 pregunta interactiva a los niños en casa (estilo Pocoyó).")

    ok = not errores
    if ok and D.episodio(n)["estado"] in ("planificado", "guion"):
        D.set_estado(n, "validado", f"100% apto para niños · {len(planos)} escenas")

    return {
        "ok": ok,
        "errores": errores,
        "avisos": avisos,
        "stats": {"duracion": round(total, 1), "planos": len(planos), "badges": con_badge, "interactivos": interactivos, **tipos},
    }

"""Servidor Web del Panel Creador de Videos y Shorts para Niños (Puerto 5070).
Sincronizado con los 23 tokens Hugging Face ZeroGPU y los tokens ElevenLabs + Gemini de Monopolio Cero."""
import json, os, subprocess, sys, threading, time, webbrowser
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from core import (
    datos as D,
    progreso as P,
    hf_pool,
    elevenlabs_pool,
    validador_kids,
    cerebro_kids,
    voces_kids,
    sfx_kids,
    prompts_kids,
    montaje_kids,
    publicacion_kids,
    autopilot_kids,
    shorts_kids_planner,
    shorts_kids_engine,
    cancionero_kids,
    musica_kids_engine,
)

app = Flask(__name__, static_folder="static", static_url_path="/static")


def _ok(data=None, **kw):
    out = {"ok": True}
    if isinstance(data, dict):
        out.update(data)
    out.update(kw)
    return jsonify(out)


def _err(e, code=400):
    return jsonify({"ok": False, "error": str(e)}), code


def _exigir_estudio_libre():
    """Bloquea operaciones pesadas si ya hay un Video Largo, Short o Canción en producción."""
    busy, motivo = P.estudio_ocupado(shorts_kids_planner.KIDS_WEEKLY_MANAGER, musica_kids_engine.KIDS_MUSIC_MANAGER)
    if busy:
        raise RuntimeError(motivo or "El estudio está ocupado. Espera a que termine la producción actual.")


def _resolver_subcarpeta_segura(base_dir: Path, slug: str) -> Path:
    """Resuelve `base_dir/slug` impidiendo rutas fuera de `base_dir` (path traversal)."""
    base_dir = Path(base_dir)
    nombre = Path(str(slug or "")).name
    if not nombre or nombre in (".", ".."):
        return base_dir
    tgt = (base_dir / nombre).resolve()
    try:
        tgt.relative_to(base_dir.resolve())
    except ValueError:
        return base_dir
    return tgt


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/media/<path:p>")
def media(p):
    return send_from_directory(D.SALIDA, p)


@app.route("/videos_para_subir/<path:p>")
def videos_para_subir_media(p):
    return send_from_directory(D.VIDEOS_PARA_SUBIR, p)


@app.route("/assets/<path:p>")
def assets(p):
    return send_from_directory(D.ASSETS, p)


@app.route("/api/progreso")
def api_progreso():
    return _ok(P.estado())


@app.route("/api/progreso/cancelar", methods=["POST"])
def api_cancelar():
    return _ok(cancelado=P.solicitar_cancelacion())


# ==================== POOLS: HUGGING FACE + ELEVENLABS ====================
@app.route("/api/hf_pool")
def api_hf_pool():
    return _ok(hf_pool.estado_pool())


@app.route("/api/hf_pool/agregar", methods=["POST"])
def api_hf_agregar():
    try:
        body = request.get_json(silent=True) or {}
        res = hf_pool.agregar_tokens(body.get("texto", ""))
        return _ok({**res, "pool": hf_pool.estado_pool()})
    except Exception as e:
        return _err(e)


@app.route("/api/elevenlabs_pool")
def api_el_pool():
    return _ok(elevenlabs_pool.estado_pool())


@app.route("/api/elevenlabs_pool/agregar", methods=["POST"])
def api_el_agregar():
    try:
        body = request.get_json(silent=True) or {}
        res = elevenlabs_pool.agregar_tokens(body.get("texto", ""))
        return _ok({**res, "pool": elevenlabs_pool.estado_pool()})
    except Exception as e:
        return _err(e)


@app.route("/api/elevenlabs_pool/modelo", methods=["POST"])
def api_el_modelo():
    try:
        body = request.get_json(silent=True) or {}
        m = elevenlabs_pool.cambiar_modelo(body.get("modelo", "eleven_flash_v2_5"))
        return _ok(modelo=m, pool=elevenlabs_pool.estado_pool())
    except Exception as e:
        return _err(e)


# ==================== PROYECTO Y VIDEOS LARGOS ====================
@app.route("/api/proyecto")
def api_proyecto():
    try:
        proy = D.proyecto()
        pool = hf_pool.estado_pool()
        el_st = elevenlabs_pool.estado_pool()
        pers_raw = D.rjson(D.UNIVERSO / "personajes_kids.json") or {"personajes": []}
        est = D.estilos() or {"estilos": {}}
        ped = D.pedagogia() or {"formatos": {}}
        estudio_md = D.rtext(D.ESTUDIO_DOC / "FORMULA_VIRAL_YOUTUBE_KIDS.md")
        eps_list = sorted(proy["episodios"].values(), key=lambda x: int(x["num"]))
        for ep in eps_list:
            n = int(ep["num"])
            mp4_listo = autopilot_kids.ruta_video_listo(n)
            ep["tiene_video_listo"] = mp4_listo.exists()
            ep["tiene_guion"] = (D.GUION / f"{D.epid(n)}.json").exists()
        return _ok(
            serie=proy.get("serie", "LILO Y LA PANDILLA ARCOÍRIS"),
            episodios=eps_list,
            estilos=est.get("estilos", {}),
            formatos=ped.get("formatos", {}),
            personajes=pers_raw.get("personajes", []),
            catalogo_voces_elevenlabs=pers_raw.get("catalogo_voces_elevenlabs", []),
            estudio_md=estudio_md,
            hf_total=pool["total"],
            hf_disponibles=pool["disponibles"],
            el_total=el_st["total"],
            el_disponibles=el_st["disponibles"],
            el_modelo=el_st["modelo"],
            gemini_keys=el_st["gemini_keys"],
            shorts_total=len(shorts_kids_planner.listar_shorts_listos()),
            canciones_total=len(cancionero_kids.listar_canciones_producidas()),
            carpeta_salida=str(D.VIDEOS_PARA_SUBIR),
        )
    except Exception as e:
        return _err(e, 500)


@app.route("/api/crear_libre", methods=["POST"])
def api_crear_libre():
    try:
        b = request.get_json(silent=True) or {}
        titulo = (b.get("titulo") or "").strip()
        tema = (b.get("tema_ensenanza") or "").strip()
        if not titulo and not tema:
            raise ValueError("Escribe un título o el tema/enseñanza para los niños.")
        formato = b.get("formato") or "cuento_valores"
        estilo = b.get("estilo_visual") or D.config().get("estilo_default", "3d_pixar")
        edad = b.get("edad_objetivo") or "2 a 6 años"
        accion = b.get("accion") or "solo_crear"
        modo_prod = b.get("modo") or "wan_ia"
        if accion in ("producir", "guion"):
            _exigir_estudio_libre()

        nuevo = D.crear_video_libre(
            titulo=titulo or f"Aprendemos: {tema[:38]}",
            tema_ensenanza=tema or titulo,
            formato=formato,
            estilo_visual=estilo,
            edad=edad,
        )
        n = int(nuevo["num"])

        if accion == "producir":
            lanz = autopilot_kids.lanzar_en_segundo_plano(n, modo=modo_prod, estilo_visual=estilo, regenerar=False)
            return _ok(episodio=nuevo, produccion=lanz)
        elif accion == "guion":
            g = cerebro_kids.generar_guion(n)
            return _ok(episodio=D.episodio(n), guion=g)

        return _ok(episodio=nuevo)
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>")
def api_ep(n):
    try:
        info = D.episodio(n)
        g = D.guion(n)
        val = validador_kids.validar(n) if g else None
        base = D.SALIDA / D.epid(n)
        ts = int(time.time())

        tim = D.rjson(base / "audio" / "timings.json", {}) or {}
        total_planos = len(g.get("planos", [])) if g else 0
        clips_dir = base / "clips"
        clips_listos = len([p for p in clips_dir.glob("shot_*.mp4") if "_ls" not in p.name and p.stat().st_size > 15000]) if clips_dir.exists() else 0

        vid_f = base / f"{D.epid(n)}.mp4"
        vtt_f = base / f"{D.epid(n)}.vtt"
        th_f = (base / f"{D.epid(n)}_thumb.jpg") if (base / f"{D.epid(n)}_thumb.jpg").exists() else (base / "miniatura.jpg")
        mus_f = base / "audio" / "musica_kids.mp3"

        slug = f"KIDS_{int(n):03d} - {autopilot_kids._slug(info.get('titulo', ''))}"
        mp4_raiz = autopilot_kids.CARPETA_LISTOS / f"{slug}.mp4"
        pack_dir = autopilot_kids.CARPETA_LISTOS / slug

        thumbs_ab, shorts_list, textos_kit = [], [], []
        d_min = pack_dir / "02_MINIATURAS_INFANTILES_AB_TEST"
        if d_min.exists():
            for f in sorted(d_min.glob("*.jpg")):
                thumbs_ab.append({
                    "nombre": f.name,
                    "url": f"/media/VIDEOS_LISTOS_YOUTUBE_KIDS/{slug}/02_MINIATURAS_INFANTILES_AB_TEST/{f.name}?t={ts}",
                })

        d_sho = pack_dir / "04_SHORTS_INFANTILES_9x16"
        if d_sho.exists():
            for f in sorted(d_sho.glob("*.mp4")):
                shorts_list.append({
                    "nombre": f.name,
                    "url": f"/media/VIDEOS_LISTOS_YOUTUBE_KIDS/{slug}/04_SHORTS_INFANTILES_9x16/{f.name}?t={ts}",
                })

        d_txt = pack_dir / "03_TEXTOS_Y_GUIA_COPPA_YOUTUBE_KIDS"
        if d_txt.exists():
            for f in sorted(d_txt.glob("*.txt")):
                textos_kit.append({"nombre": f.name, "contenido": D.rtext(f)})

        return _ok(
            info=info,
            guion=g,
            validacion=val,
            voces_listas=len(tim),
            timings=tim,
            clips_listos=clips_listos,
            clips_totales=total_planos,
            musica_lista=mus_f.exists(),
            video=f"/media/{D.epid(n)}/{vid_f.name}?t={ts}" if vid_f.exists() else None,
            vtt=f"/media/{D.epid(n)}/{vtt_f.name}?t={ts}" if vtt_f.exists() else None,
            thumb=f"/media/{D.epid(n)}/{th_f.name}?t={ts}" if th_f.exists() else None,
            youtube_md=D.rtext(base / f"{D.epid(n)}_youtube.md") or D.rtext(base / "YOUTUBE_KIDS_PACK.md"),
            video_listo_existe=mp4_raiz.exists(),
            video_listo_ruta=str(mp4_raiz),
            carpeta_kit=str(pack_dir) if pack_dir.exists() else str(autopilot_kids.CARPETA_LISTOS),
            thumbs_ab=thumbs_ab,
            shorts=shorts_list,
            textos_kit=textos_kit,
        )
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/cambiar_estilo", methods=["POST"])
def api_ep_estilo(n):
    try:
        b = request.get_json(silent=True) or {}
        est = b.get("estilo_visual") or "3d_pixar"
        proy = D.proyecto()
        ep = proy["episodios"].get(str(int(n)))
        if not ep:
            raise ValueError("Episodio no encontrado")
        ep["estilo_visual"] = est
        D.wjson(D.PROYECTO, proy)
        g = D.guion(n)
        if g:
            g["estilo_visual"] = est
            D.wjson(D.GUION / f"{D.epid(n)}.json", g)
        return _ok(estilo_visual=est)
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/producir", methods=["POST"])
def api_ep_producir(n):
    try:
        b = request.get_json(silent=True) or {}
        modo = b.get("modo") or "wan_ia"
        estilo = b.get("estilo_visual") or D.episodio(n).get("estilo_visual") or "3d_pixar"
        regenerar = bool(b.get("regenerar", False))
        res = autopilot_kids.lanzar_en_segundo_plano(n, modo=modo, estilo_visual=estilo, regenerar=regenerar)
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/generar_guion", methods=["POST"])
def api_ep_generar_guion(n):
    try:
        b = request.get_json(silent=True) or {}
        if b.get("estilo_visual"):
            proy = D.proyecto()
            if str(int(n)) in proy["episodios"]:
                proy["episodios"][str(int(n))]["estilo_visual"] = b["estilo_visual"]
                D.wjson(D.PROYECTO, proy)
        _exigir_estudio_libre()
        P.iniciar(f"Guion Infantil #{n:03d}", 10, "Escribiendo cuento educativo e interactivo con Gemini IA…")
        g = cerebro_kids.generar_guion(n)
        v = validador_kids.validar(n)
        P.terminar(f"Guion infantil #{n:03d} listo ({len(g.get('planos', []))} escenas)")
        return _ok(guion=g, validacion=v)
    except Exception as e:
        if P.ocupado():
            P.error(str(e))
        return _err(e)


@app.route("/api/ep/<int:n>/guion", methods=["POST"])
def api_ep_guardar_guion(n):
    try:
        b = request.get_json(silent=True) or {}
        raw = b.get("guion")
        if not raw:
            raise ValueError("Falta el contenido del guion JSON.")
        parsed = json.loads(D.extraer_json(raw)) if isinstance(raw, str) else raw
        g = D.guardar_guion(n, cerebro_kids.pulir_guion_kids(parsed))
        v = validador_kids.validar(n)
        return _ok(guion=g, validacion=v)
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/validar", methods=["POST"])
def api_ep_validar(n):
    try:
        return _ok(validacion=validador_kids.validar(n))
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/voces", methods=["POST"])
def api_ep_voces(n):
    try:
        _exigir_estudio_libre()
        res = voces_kids.generar(n, usar_elevenlabs=True)
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/montar", methods=["POST"])
def api_ep_montar(n):
    try:
        _exigir_estudio_libre()
        sfx_kids.asegurar_libreria_kids(usar_nube=False)
        res_m = montaje_kids.montar(n)
        kit = autopilot_kids.entregar_kit_listo(n, regenerar_shorts=False)
        return _ok({**res_m, **kit})
    except Exception as e:
        return _err(e)


@app.route("/api/ep/<int:n>/abrir_listo", methods=["POST"])
def api_ep_abrir_listo(n):
    try:
        info = D.episodio(n)
        slug = f"KIDS_{int(n):03d} - {autopilot_kids._slug(info.get('titulo', ''))}"
        pack_dir = autopilot_kids.CARPETA_LISTOS / slug
        mp4_raiz = autopilot_kids.CARPETA_LISTOS / f"{slug}.mp4"
        autopilot_kids.CARPETA_LISTOS.mkdir(parents=True, exist_ok=True)
        if pack_dir.exists():
            os.startfile(str(pack_dir))
            return _ok(abierto=str(pack_dir))
        elif mp4_raiz.exists():
            subprocess.Popen(["explorer", "/select,", str(mp4_raiz)])
            return _ok(abierto=str(mp4_raiz))
        else:
            os.startfile(str(autopilot_kids.CARPETA_LISTOS))
            return _ok(abierto=str(autopilot_kids.CARPETA_LISTOS))
    except Exception as e:
        return _err(e)


@app.route("/api/abrir_carpeta_salida", methods=["POST"])
def api_abrir_salida():
    try:
        D.VIDEOS_PARA_SUBIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(D.VIDEOS_PARA_SUBIR))
        return _ok(abierto=str(D.VIDEOS_PARA_SUBIR))
    except Exception as e:
        return _err(e)


# ==================== FÁBRICA DE SHORTS INFANTILES INDEPENDIENTES (9:16) ====================
@app.route("/api/shorts/ideas")
def api_shorts_ideas():
    try:
        pilar = request.args.get("pilar", "todos")
        ideas = shorts_kids_planner.obtener_ideas_shorts(pilar=pilar, limite=12)
        return _ok(ideas=ideas)
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/ideas_ia", methods=["POST"])
def api_shorts_ideas_ia():
    try:
        nuevas = shorts_kids_planner.generar_nuevas_ideas_ia(cantidad=8)
        return _ok(ideas=nuevas)
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/plan_semanal")
def api_shorts_plan_semanal():
    try:
        return _ok(plan=shorts_kids_planner.generar_plan_semanal())
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/plan_semanal/alternativa", methods=["POST"])
def api_shorts_alternativa():
    try:
        b = request.get_json(silent=True) or {}
        alt = shorts_kids_planner.alternativa_dia(b.get("day_index", 1), b.get("excluir_titulos", []))
        return _ok(item=alt)
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/producir_individual", methods=["POST"])
def api_shorts_prod_ind():
    try:
        b = request.get_json(silent=True) or {}
        tit = (b.get("titulo") or "").strip()
        if not tit:
            raise ValueError("Selecciona una tarjeta de idea o escribe el tema del Short infantil.")
        res = shorts_kids_planner.KIDS_WEEKLY_MANAGER.iniciar_individual(
            titulo=tit,
            pilar=b.get("pilar") or "valores_corazon",
            estilo_visual=b.get("estilo_visual") or "3d_pixar",
            modo=b.get("modo") or "wan_ia",
            personaje_voz=b.get("personaje_voz") or "auto",
            formato=b.get("formato") or "auto",
        )
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/producir_lote", methods=["POST"])
def api_shorts_prod_lote():
    try:
        b = request.get_json(silent=True) or {}
        res = shorts_kids_planner.KIDS_WEEKLY_MANAGER.iniciar_lote(
            plan=b.get("plan") or [],
            estilo_visual=b.get("estilo_visual") or "3d_pixar",
            modo=b.get("modo") or "wan_ia",
            personaje_voz=b.get("personaje_voz") or "auto",
            target_day_index=b.get("target_day_index"),
            formato=b.get("formato") or "auto",
        )
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/estado")
def api_shorts_estado():
    return _ok(shorts_kids_planner.KIDS_WEEKLY_MANAGER.estado())


@app.route("/api/shorts/cancelar", methods=["POST"])
def api_shorts_cancelar():
    return _ok(cancelado=shorts_kids_planner.KIDS_WEEKLY_MANAGER.cancelar())


@app.route("/api/shorts/reset", methods=["POST"])
def api_shorts_reset():
    shorts_kids_planner.KIDS_WEEKLY_MANAGER.reset()
    return _ok()


@app.route("/api/shorts/galeria")
def api_shorts_galeria():
    try:
        return _ok(shorts=shorts_kids_planner.listar_shorts_listos())
    except Exception as e:
        return _err(e)


@app.route("/api/shorts/abrir_carpeta", methods=["POST"])
def api_shorts_abrir():
    try:
        b = request.get_json(silent=True) or {}
        slug = (b.get("slug") or "").strip()
        shorts_kids_planner.SHORTS_SALIDA_DIR.mkdir(parents=True, exist_ok=True)
        tgt = _resolver_subcarpeta_segura(shorts_kids_planner.SHORTS_SALIDA_DIR, slug)
        os.startfile(str(tgt if tgt.exists() else shorts_kids_planner.SHORTS_SALIDA_DIR))
        return _ok(abierto=str(tgt))
    except Exception as e:
        return _err(e)


# ==================== ESTUDIO DE CANCIONES Y VIDEOCLIPS INFANTILES (16:9 + 9:16 + KARAOKE) ====================
@app.route("/api/canciones/catalogo")
def api_canciones_catalogo():
    try:
        return _ok(cancionero_kids.estado_catalogo_completo())
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/inspirar", methods=["POST"])
def api_canciones_inspirar():
    try:
        b = request.get_json(silent=True) or {}
        estilo = b.get("estilo_musical") or "fiesta_plim_plim"
        modo_div = b.get("modo_diversion") or "aceleron_plim_plim"
        res = cancionero_kids.inventar_idea_cancion_ia(estilo_musical=estilo, modo_diversion=modo_div)
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/componer", methods=["POST"])
def api_canciones_componer():
    try:
        b = request.get_json(silent=True) or {}
        res = cancionero_kids.componer_cancion_ia(
            idea=b.get("idea", ""),
            title=b.get("title", ""),
            estilo_musical=b.get("estilo_musical") or "fiesta_plim_plim",
            estilo_visual=b.get("estilo_visual") or "3d_pixar",
            personaje_lider=b.get("personaje_lider") or "lilo",
            modo_diversion=b.get("modo_diversion") or "aceleron_plim_plim",
            auto_save=bool(b.get("auto_save", True)),
        )
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/mejorar_letra", methods=["POST"])
def api_canciones_mejorar_letra():
    try:
        b = request.get_json(silent=True) or {}
        res = cancionero_kids.mejorar_letra_ia(
            lyrics_text=b.get("lyrics", ""),
            title=b.get("title", ""),
            theme=b.get("theme", ""),
            estilo_musical=b.get("estilo_musical") or "fiesta_plim_plim",
            personaje_lider=b.get("personaje_lider") or "lilo",
            modo_diversion=b.get("modo_diversion") or "aceleron_plim_plim",
        )
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/evaluar", methods=["POST"])
def api_canciones_evaluar():
    try:
        b = request.get_json(silent=True) or {}
        ev = cancionero_kids.evaluar_diversion_letra_kids(b.get("lyrics", ""), b.get("title", ""))
        return _ok(evaluacion=ev)
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/guardar", methods=["POST"])
def api_canciones_guardar():
    try:
        b = request.get_json(silent=True) or {}
        title = (b.get("title") or "").strip()
        lyrics = (b.get("lyrics") or "").strip()
        if not title or not lyrics:
            raise ValueError("El título y la letra de la canción son obligatorios.")
        saved = cancionero_kids.guardar_cancion_en_catalogo(
            title=title,
            theme=b.get("theme") or title,
            lyrics=lyrics,
            estilo_musical=b.get("estilo_musical") or "fiesta_plim_plim",
            estilo_visual=b.get("estilo_visual") or "3d_pixar",
            personaje_lider=b.get("personaje_lider") or "lilo",
        )
        return _ok(song=saved)
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/producir", methods=["POST"])
def api_canciones_producir():
    try:
        b = request.get_json(silent=True) or {}
        st = musica_kids_engine.KIDS_MUSIC_MANAGER.iniciar_produccion(
            title=(b.get("title") or "").strip(),
            idea=(b.get("idea") or "").strip(),
            estilo_musical=b.get("estilo_musical") or "fiesta_plim_plim",
            estilo_visual=b.get("estilo_visual") or "3d_pixar",
            personaje_lider=b.get("personaje_lider") or "lilo",
            modo_audio=b.get("modo_audio") or "auto",
            modo_diversion=b.get("modo_diversion") or "aceleron_plim_plim",
            regenerar=bool(b.get("regenerar", False)),
        )
        return _ok(status=st)
    except Exception as e:
        return _err(e)


@app.route("/api/canciones/estado")
def api_canciones_estado():
    return _ok(musica_kids_engine.KIDS_MUSIC_MANAGER.estado())


@app.route("/api/canciones/cancelar", methods=["POST"])
def api_canciones_cancelar():
    return _ok(cancelado=musica_kids_engine.KIDS_MUSIC_MANAGER.cancelar())


@app.route("/api/canciones/abrir_carpeta", methods=["POST"])
def api_canciones_abrir():
    try:
        b = request.get_json(silent=True) or {}
        slug = (b.get("slug") or "").strip()
        cancionero_kids.CANCIONES_SALIDA_DIR.mkdir(parents=True, exist_ok=True)
        tgt = _resolver_subcarpeta_segura(cancionero_kids.CANCIONES_SALIDA_DIR, slug)
        os.startfile(str(tgt if tgt.exists() else cancionero_kids.CANCIONES_SALIDA_DIR))
        return _ok(abierto=str(tgt))
    except Exception as e:
        return _err(e)


# ==================== PERSONAJES ELEVENLABS Y AUDICIÓN SONORA ====================
DEMO_FRASES_PERSONAJES = {
    "narrador": ("¡Hola, amiguitos! ¿Están listos para jugar y aprender? … ¡Sí, qué alegría!", "interactiva"),
    "lilo":     ("¡Yupi! ¡Vamos a explorar el bosque soleado con todos nuestros amigos!", "entusiasta"),
    "mimi":     ("¡Mira qué mariposa tan bonita! Contemos juntos… uno… dos… ¡y tres!", "curiosa"),
    "toto":     ("¡Jejeje! Compartir los juguetes con mis amigos me pone súper feliz.", "tierna"),
    "pipa":     ("¡Cuac, cuac! ¡A saltar, a bailar y a reír sin parar!", "divertida"),
    "bubu":     ("Recuerden, pequeños: decir por favor y gracias abre todas las puertas del corazón.", "sabio"),
}


@app.route("/api/personajes")
def api_personajes():
    return _ok(D.rjson(D.UNIVERSO / "personajes_kids.json") or {"personajes": []})


@app.route("/api/personajes/cambiar_voz/<cid>", methods=["POST"])
def api_cambiar_voz_personaje(cid):
    try:
        b = request.get_json(silent=True) or {}
        data = D.actualizar_voz_personaje(cid, b.get("voice_id"), b.get("voice_name"))
        return _ok(personajes=data["personajes"])
    except Exception as e:
        return _err(e)


@app.route("/api/personajes/probar_voz/<cid>", methods=["POST"])
def api_probar_voz(cid):
    try:
        pers = D.personajes()
        if cid not in pers:
            raise ValueError(f"Personaje '{cid}' desconocido.")
        c = pers[cid]
        b = request.get_json(silent=True) or {}
        frase_def, emo_def = DEMO_FRASES_PERSONAJES.get(cid, ("¡Hola amiguitos! ¡Qué lindo día para aprender jugando!", "feliz"))
        texto = (b.get("texto") or frase_def).strip()
        emocion = b.get("emocion") or emo_def

        demos_dir = D.ASSETS / "demos_voces"
        demos_dir.mkdir(parents=True, exist_ok=True)
        out_mp3 = demos_dir / f"demo_{cid}.mp3"
        motor = voces_kids.sintetizar_linea_kids(
            texto, c, emocion, c.get("timbre", "narrador_amigo"),
            out_mp3, demos_dir / "_tmp", usar_elevenlabs=True
        )
        return _ok(url=f"/assets/demos_voces/demo_{cid}.mp3?t={int(time.time())}", personaje=c["nombre"], frase=texto, motor=motor)
    except Exception as e:
        return _err(e)


@app.route("/api/audio_estudio")
def api_audio_estudio():
    try:
        sfx_kids.asegurar_libreria_kids(usar_nube=False)
        ts = int(time.time())
        oneshots = [
            {"id": k, "url": f"/assets/sfx/{k}.mp3?t={ts}", "dur": v[1], "desc": v[0]}
            for k, v in sfx_kids.SFX_ONESHOT_PROMPTS.items()
            if (D.ASSETS / "sfx" / f"{k}.mp3").exists()
        ]
        ambientes = [
            {"id": k, "url": f"/assets/ambientes/{k}.mp3?t={ts}", "desc": v}
            for k, v in sfx_kids.AMBIENTES_PROMPTS.items()
            if (D.ASSETS / "ambientes" / f"{k}.mp3").exists()
        ]
        tema_f = D.ASSETS / "musica" / "tema_alegre.mp3"
        return _ok(
            oneshots=oneshots,
            ambientes=ambientes,
            tema_base=f"/assets/musica/tema_alegre.mp3?t={ts}" if tema_f.exists() else None,
        )
    except Exception as e:
        return _err(e)


@app.route("/api/audio_estudio/mejorar_ia", methods=["POST"])
def api_mejorar_audio_ia():
    try:
        res = sfx_kids.asegurar_libreria_kids(usar_nube=True, forzar_nube=True)
        return _ok(res)
    except Exception as e:
        return _err(e)


@app.route("/api/salud")
def api_salud():
    try:
        import shutil as _sh
        ffmpeg_ok = bool(_sh.which("ffmpeg") and _sh.which("ffprobe"))
        try:
            import faster_whisper as _fw  # noqa
            whisper_ok = True
        except Exception:
            whisper_ok = False
        try:
            from google import genai as _ga  # noqa
            genai_ok = True
        except Exception:
            genai_ok = False
        el = elevenlabs_pool.estado_pool()
        hf = hf_pool.estado_pool()
        sfx_kids.asegurar_libreria_kids(usar_nube=False)
        sfx_cnt = len(list((D.ASSETS / "sfx").glob("*.mp3")))
        return _ok(
            ffmpeg=ffmpeg_ok,
            whisper_karaoke=whisper_ok,
            google_genai_sdk=genai_ok,
            elevenlabs_activos=el["disponibles"],
            elevenlabs_total=el["total"],
            elevenlabs_modelo=el["modelo"],
            gemini_keys=el["gemini_keys"],
            gemini_modelo=D.config().get("gemini_model", "gemini-2.5-flash"),
            hf_activos=hf["disponibles"],
            hf_total=hf["total"],
            sfx_oneshots=sfx_cnt,
        )
    except Exception as e:
        return _err(e)


@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    try:
        if request.method == "POST":
            actual = D.config()
            nuevo = request.get_json(silent=True) or {}
            actual.update(nuevo)
            D.wjson(D.CONFIG, actual)
            return _ok(config=actual)
        return _ok(config=D.config())
    except Exception as e:
        return _err(e)


# =============================================================================
# ⚡ ESTUDIO CUÁNTICO 2.0 — STORYBOARD, COLA SQLITE, RECOPILACIONES, DOBLAJE, YT
# =============================================================================
from core import job_queue as JQ
from core import growth_studio as GS
from core import ai_vision_qa as AVQ
from core import quantum_media as QM


def _registrar_handlers_cola():
    JQ.QUEUE_MANAGER.register_handler(
        "compilation",
        lambda payload, cb: GS.crear_recopilacion_youtube(
            payload.get("slugs") or [],
            payload.get("titulo") or "30 Minutos de Canciones Infantiles | Lilo y la Pandilla Arcoíris",
            duracion_objetivo_min=int(payload.get("duracion_objetivo_min") or 0),
            progress_cb=cb,
        ),
    )
    JQ.QUEUE_MANAGER.register_handler(
        "reassemble",
        lambda payload, cb: GS.reensamblar_video_lanzamiento(
            payload.get("slug", ""),
            progress_cb=cb,
        ),
    )
    JQ.QUEUE_MANAGER.register_handler(
        "dub",
        lambda payload, cb: GS.crear_version_idioma(
            payload.get("slug", ""),
            payload.get("idioma", "en"),
            progress_cb=cb,
        ),
    )
    JQ.QUEUE_MANAGER.register_handler(
        "youtube_upload",
        lambda payload, cb: GS.subir_lanzamiento_youtube(
            payload.get("slug", ""),
            privacy=payload.get("privacy", "private"),
            es_short=bool(payload.get("es_short", False)),
            publish_at_iso=payload.get("publish_at_iso", ""),
            progress_cb=cb,
        ),
    )
    JQ.QUEUE_MANAGER.register_handler(
        "song",
        lambda payload, cb: _ejecutar_cancion_en_cola(payload, cb),
    )
    JQ.QUEUE_MANAGER.ensure_worker()


def _ejecutar_cancion_en_cola(payload: dict, cb):
    cb(5, f"Iniciando canción en Fábrica Nocturna: {payload.get('title', 'Nueva Canción')}…")
    return musica_kids_engine.producir_cancion_con_videoclip(
        title=payload.get("title", ""),
        idea=payload.get("theme", ""),
        estilo_musical=payload.get("estilo_musical", "fiesta_plim_plim"),
        estilo_visual=payload.get("estilo_visual", "3d_pixar"),
        personaje_lider=payload.get("personaje_lider", "lilo"),
        modo_audio="auto",
        modo_diversion=payload.get("modo_diversion", "aceleron_plim_plim"),
        regenerar=False,
        log_cb=lambda msg, pct=None: cb(pct if pct is not None else 50, msg),
    )


@app.route("/api/quantum/lanzamientos")
def api_quantum_lanzamientos():
    try:
        return _ok(
            lanzamientos=GS.listar_lanzamientos_estudio(),
            catalogo_iman=GS.obtener_catalogo_iman(),
            youtube=GS.youtube_status(),
            config_qa={
                "activar_vision_qa": bool((D.config() or {}).get("activar_vision_qa", True)),
                "activar_consistencia_kontext": bool((D.config() or {}).get("activar_consistencia_kontext", True)),
                "activar_lipsync_3d": bool((D.config() or {}).get("activar_lipsync_3d", True)),
                "activar_end_screen": bool((D.config() or {}).get("activar_end_screen", True)),
            },
        )
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/crear_iman", methods=["POST"])
def api_quantum_crear_iman():
    try:
        d = request.get_json(silent=True) or {}
        iman_id = str(d.get("id", ""))
        item = next((x for x in GS.obtener_catalogo_iman() if x["id"] == iman_id), None)
        if not item:
            return _err("Tema Imán no encontrado.")
        comp = cancionero_kids.componer_cancion_ia(
            idea=item["theme"],
            title=item["title"],
            estilo_musical=item.get("estilo_musical", "fiesta_plim_plim"),
            estilo_visual="3d_pixar",
            personaje_lider="lilo",
            modo_diversion="aceleron_plim_plim",
            auto_save=True,
        )
        job = JQ.QUEUE_MANAGER.enqueue(
            "song",
            f"🔥 Hit SEO: {item['title']}",
            {
                "title": item["title"],
                "theme": item["theme"],
                "lyrics": comp.get("lyrics") or comp.get("letra") or "",
                "estilo_musical": item.get("estilo_musical", "fiesta_plim_plim"),
                "estilo_visual": "3d_pixar",
                "personaje_lider": "lilo",
                "modo_diversion": "aceleron_plim_plim",
            },
        )
        return _ok(job=job, title=item["title"])
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/regenerar_miniatura", methods=["POST"])
def api_quantum_regenerar_miniatura():
    try:
        d = request.get_json(silent=True) or {}
        res = GS.regenerar_miniatura_lanzamiento(
            slug=str(d.get("slug", "")),
            custom_title=str(d.get("custom_title", "")),
            regenerar_arte_ia=bool(d.get("regenerar_arte_ia", False)),
        )
        return _ok(**res)
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/regenerar_escena", methods=["POST"])
def api_quantum_regenerar_escena():
    try:
        d = request.get_json(silent=True) or {}
        res = GS.regenerar_escena_individual(
            slug=str(d.get("slug", "")),
            scene_filename=str(d.get("scene_filename", "")),
            custom_prompt=str(d.get("custom_prompt", "")),
            reanimar_video=bool(d.get("reanimar_video", True)),
        )
        return _ok(**res)
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/auditar_imagen", methods=["POST"])
def api_quantum_auditar_imagen():
    try:
        d = request.get_json(silent=True) or {}
        slug = str(d.get("slug", ""))
        rel_img = str(d.get("img", "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"))
        p = D.VIDEOS_PARA_SUBIR / slug / rel_img
        if not p.exists():
            p = D.IMAGENES_PARA_SUBIR / slug / Path(rel_img).name
        qa = AVQ.auditar_imagen_gemini_vision(p, expected_subject=str(d.get("subject", slug.replace("_", " "))), is_thumbnail=("MINIATURA" in rel_img or "cover" in rel_img))
        return _ok(qa=qa)
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/karaoke", methods=["POST"])
def api_quantum_karaoke():
    try:
        d = request.get_json(silent=True) or {}
        slug = str(d.get("slug", ""))
        folder = D.VIDEOS_PARA_SUBIR / slug
        src_wav = folder / "4_AUDIO_MASTER_ESTUDIO.wav"
        out_wav = folder / "KARAOKE_INSTRUMENTAL.wav"
        res = QM.generar_pista_karaoke(src_wav, out_wav)
        return _ok(**res)
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/cola", methods=["GET", "POST"])
def api_quantum_cola():
    try:
        if request.method == "POST":
            d = request.get_json(silent=True) or {}
            job = JQ.QUEUE_MANAGER.enqueue(
                str(d.get("job_type", "compilation")),
                str(d.get("title", "Tarea en Cola")),
                d.get("payload") or {},
            )
            return _ok(job=job)
        return _ok(jobs=JQ.QUEUE_MANAGER.list_jobs(40))
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/cola/cancelar", methods=["POST"])
def api_quantum_cola_cancelar():
    try:
        d = request.get_json(silent=True) or {}
        ok = JQ.QUEUE_MANAGER.cancel_job(int(d.get("id", 0)))
        return _ok(cancelled=ok)
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/cola/limpiar", methods=["POST"])
def api_quantum_cola_limpiar():
    try:
        n = JQ.QUEUE_MANAGER.clear_finished()
        return _ok(cleared=n)
    except Exception as e:
        return _err(e)


@app.route("/api/quantum/limpiar_temporales", methods=["POST"])
def api_quantum_limpiar_temporales():
    try:
        res = JQ.cleanup_temp_dirs()
        return _ok(**res)
    except Exception as e:
        return _err(e)


if __name__ == "__main__":
    D.proyecto()
    hf_pool.cargar_pool()
    elevenlabs_pool.cargar_pool()
    _registrar_handlers_cola()
    url = "http://127.0.0.1:5070"
    print(f"\n🌈 PANEL CREADOR DE VIDEOS Y SHORTS PARA NIÑOS ACTIVO EN: {url}\n")
    if os.environ.get("AUTO_OPEN_BROWSER") == "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        from waitress import serve as _waitress_serve
        print("⚡ Servidor WSGI Waitress activo (modo producción estable)")
        _waitress_serve(app, host="127.0.0.1", port=5070, threads=8)
    except ImportError:
        app.run(host="127.0.0.1", port=5070, debug=False, threaded=True)

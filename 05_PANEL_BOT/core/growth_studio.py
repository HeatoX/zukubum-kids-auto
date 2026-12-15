"""
Estudio de Crecimiento 10x (LiloSolKids 2026):
1. Inspector de Storyboard y Regeneración Quirúrgica (1 sola escena o 1 sola miniatura).
2. Fábrica de Recopilaciones Largas ("20-30 Minutos de Canciones de Lilo") con capítulos automáticos.
3. Doblaje Multi-Idioma (Inglés / Portugués) reutilizando los clips 3D existentes.
4. Publicador Automático YouTube Data API v3 (OAuth 2.0 + COPPA Made for Kids + 1 Miniatura oficial).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path
from . import datos as D
from . import voces_kids

YT_SECRETS = D.BOT / "youtube_client_secrets.json"
YT_TOKEN = D.BOT / "youtube_token.json"
YT_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

# Regla 70/30 de Canales Gigantes: Temas de ALTO VOLUMEN DE BÚSQUEDA REAL DE PADRES (Dominio Público & Rutinas)
CATALOGO_IMAN_BUSQUEDAS = [
    {
        "id": "sonidos_animales_granja",
        "categoria": "🐄 Clásico Viral",
        "title": "Los Sonidos de los Animales de la Granja",
        "theme": "Canción infantil alegre para aprender los sonidos de la vaca, el pollito, el perro, el gato, el pato y el cerdito junto a Lilo el zorrito.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "ruedas_autobus",
        "categoria": "🚌 Clásico Viral",
        "title": "Las Ruedas del Autobús Giran sin Parar",
        "theme": "Clásico infantil en dominio público: las ruedas del autobús girando, las puertas abriendo y cerrando, la bocina pip-pip y los limpiaparabrisas con Lilo y la Pandilla.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "cabeza_hombros_rodillas",
        "categoria": "🤸 Clásico Viral",
        "title": "Cabeza Hombros Rodillas y Pies",
        "theme": "Juego musical de coordinación corporal rápida para niños pequeños tocando cabeza, hombros, rodillas, pies, ojos, orejas, boca y nariz.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "ganas_aplaudir",
        "categoria": "👏 Clásico Viral",
        "title": "Si Tú Tienes Muchas Ganas de Aplaudir",
        "theme": "Clásico interactivo preescolar de palmas, zapateo, saltos y risas para cantar y bailar en familia.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "aprender_colores",
        "categoria": "🌈 Educativa Top",
        "title": "La Canción de los Colores para Niños",
        "theme": "Aprender rojo, azul, amarillo, verde y naranja con globos, frutas y animales alegres saltando al ritmo de 140 BPM.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "contar_1_al_10",
        "categoria": "🔢 Educativa Top",
        "title": "Contar del 1 al 10 Saltando sin Parar",
        "theme": "Canción infantil de los números del 1 al 10 con saltos, palmas y dedos para preescolares de 2 a 5 años.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "cepillarse_dientes",
        "categoria": "🪥 Rutina Padres",
        "title": "Canción para Cepillarse los Dientes",
        "theme": "Rutina divertida de higiene bucal: cepillar arriba, abajo y en circulitos con espuma brillante para que los niños disfruten lavarse los dientes.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "lavarse_manos",
        "categoria": "🧼 Rutina Padres",
        "title": "Canción para Lavarse las Manos con Jabón",
        "theme": "Rutina preescolar de agua y jabón haciendo burbujas arcoíris antes de comer y después de jugar.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "comer_frutas_verduras",
        "categoria": "🍎 Rutina Padres",
        "title": "A Comer Frutas y Verduras ¡Qué Rico Está!",
        "theme": "Canción alegre para animar a los niños a comer manzana, banana, brócoli y zanahoria con energía y fuerza.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "recoger_juguetes",
        "categoria": "🧸 Rutina Padres",
        "title": "A Guardar los Juguetes ¡Todos a Ordenar!",
        "theme": "Canción práctica para padres: convertir el momento de recoger y ordenar los juguetes en un juego rápido y alegre.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "partes_del_cuerpo",
        "categoria": "🕺 Educativa Top",
        "title": "Las Partes del Cuerpo para Bailar",
        "theme": "Mover manos, brazos, pancita, piernas y cintura aprendiendo el esquema corporal con ritmo explosivo.",
        "estilo_musical": "fiesta_plim_plim",
    },
    {
        "id": "vocales_alegres",
        "categoria": "🔤 Educativa Top",
        "title": "Las Vocales A E I O U para Cantar",
        "theme": "Aprender las cinco vocales A E I O U con animales, sonidos y bailes divertidos para preescolar.",
        "estilo_musical": "fiesta_plim_plim",
    },
]


def obtener_catalogo_iman() -> list:
    return CATALOGO_IMAN_BUSQUEDAS


def listar_lanzamientos_estudio() -> list:
    """Lista todos los lanzamientos válidos (omite carpetas vacías de renders cancelados)."""
    out = []
    if not D.VIDEOS_PARA_SUBIR.exists():
        return out
    for folder in sorted(D.VIDEOS_PARA_SUBIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not folder.is_dir():
            continue
        if folder.name in ("IMAGENES", "BRANDING_CANAL_YOUTUBE_KIDS"):
            continue
        if not any(folder.iterdir()):
            continue
        meta = D.rjson(folder / "metadata_release.json", {})
        img_dir = D.IMAGENES_PARA_SUBIR / folder.name
        scenes = []
        if img_dir.exists():
            for jpg in sorted(img_dir.glob("scene_*.jpg")):
                scenes.append({
                    "name": jpg.name,
                    "url": f"/videos_para_subir/IMAGENES/{folder.name}/{jpg.name}",
                    "has_mp4": jpg.with_suffix(".mp4").exists(),
                })
        thumb = folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"
        vid16 = folder / "video_youtube_16_9.mp4"
        out.append({
            "slug": folder.name,
            "title": meta.get("title") or folder.name.replace("_", " "),
            "bpm": meta.get("bpm", 140),
            "duration": round(float(meta.get("duration") or 0), 1),
            "created_at": meta.get("created_at", ""),
            "has_video": vid16.exists(),
            "has_thumb": thumb.exists(),
            "thumb_url": f"/videos_para_subir/{folder.name}/3_MINIATURA_YOUTUBE_ALTO_CTR.jpg" if thumb.exists() else "",
            "shorts_thumb_url": f"/videos_para_subir/{folder.name}/MINIATURA_SHORTS_9_16.jpg" if (folder / "MINIATURA_SHORTS_9_16.jpg").exists() else "",
            "scenes": scenes,
            "scenes_count": len(scenes),
            "protegido": "011" in folder.name,
        })
    return out


def regenerar_miniatura_lanzamiento(
    slug: str,
    custom_title: str = "",
    regenerar_arte_ia: bool = False,
) -> dict:
    """
    Regenera la ÚNICA miniatura oficial 16:9 (+ 9:16 y CD) de un lanzamiento existente
    sin tocar audio ni video. Protege permanentemente el Lanzamiento 011.
    """
    if "011" in slug:
        raise ValueError("KIDS_Lanzamiento_011 es el Estándar de Oro Inmutable y está protegido.")
    folder = D.VIDEOS_PARA_SUBIR / slug
    if not folder.exists():
        raise FileNotFoundError(f"Lanzamiento no encontrado: {slug}")

    from . import musica_kids_engine as MKE
    from . import ai_vision_qa as AVQ

    meta = D.rjson(folder / "metadata_release.json", {})
    title = (custom_title or "").strip() or meta.get("title") or slug.replace("_", " ")
    estilo_nombre = meta.get("estilo_nombre") or "Fiesta Infantil Plim Plim"
    img_dir = D.IMAGENES_PARA_SUBIR / slug
    img_dir.mkdir(parents=True, exist_ok=True)
    hero_169 = img_dir / "cover_hero_16_9.jpg"
    hero_916 = img_dir / "cover_hero_9_16.jpg"

    qa_res = None
    if regenerar_arte_ia or not (hero_169.exists() and hero_169.stat().st_size > 15000):
        sb = D.rjson(img_dir / "storyboard_scenes.json", {})
        cov_prompt = sb.get("cover_prompt") or (
            f"Pixar Disney 3D feature animation style, bright sunny warm daylight, ultra expressive happy smiling character for '{title}', "
            f"high-CTR YouTube Kids widescreen thumbnail composition, clean anatomy, no text"
        )
        import random
        seed = random.randint(1000, 999999)
        if hero_169.exists():
            hero_169.unlink(missing_ok=True)
        res16 = AVQ.generar_keyframe_consistente(
            cov_prompt, hero_169, w=1280, h=720, seed=seed,
            expected_subject=title, is_thumbnail=True, usar_kontext=False, usar_vision_qa=True, max_qa_retries=2,
        )
        qa_res = res16.get("qa")
        if hero_916.exists():
            hero_916.unlink(missing_ok=True)
        AVQ.generar_keyframe_consistente(
            f"Vertical 9:16 mobile portrait framing, centered close-up portrait of {cov_prompt}",
            hero_916, w=720, h=1280, seed=seed + 77,
            ref_image_path=hero_169, expected_subject=title, is_thumbnail=True, usar_kontext=True, usar_vision_qa=True, max_qa_retries=1,
        )

    th16, cov16, cd11, sh916 = MKE._disenar_portadas_cancion_kids(folder, title, estilo_nombre, hero_169)
    return {
        "ok": True,
        "slug": slug,
        "title": title,
        "thumb_16_9": f"/videos_para_subir/{slug}/{th16.name}",
        "thumb_9_16": f"/videos_para_subir/{slug}/{sh916.name}",
        "qa": qa_res,
    }


def regenerar_escena_individual(
    slug: str,
    scene_filename: str,
    custom_prompt: str = "",
    reanimar_video: bool = True,
) -> dict:
    """Regenera 1 sola escena (keyframe con Guardián Visual + clip Wan 2.2 opcional) sin rehacer todo el video."""
    if "011" in slug:
        raise ValueError("KIDS_Lanzamiento_011 está protegido.")
    img_dir = D.IMAGENES_PARA_SUBIR / slug
    jpg_path = img_dir / Path(scene_filename).name
    if not img_dir.exists():
        raise FileNotFoundError(f"No existe la carpeta de imágenes de {slug}")

    from . import ai_vision_qa as AVQ
    from . import autopilot_kids as AK
    import random

    sb = D.rjson(img_dir / "storyboard_scenes.json", {})
    scenes = sb.get("scenes") or []
    base_name = re.sub(r"^scene_\d+_", "", jpg_path.stem)
    matched = next((s for s in scenes if s.get("name") == base_name), None)
    prompt = (custom_prompt or "").strip() or (matched or {}).get("prompt") or f"Pixar 3D cheerful sunny kids animation scene {base_name}"
    motion_prompt = (matched or {}).get("motion_prompt") or "cute 3D Pixar character dancing happily and smiling"
    hero_ref = img_dir / "cover_hero_16_9.jpg"

    if jpg_path.exists():
        jpg_path.unlink(missing_ok=True)
    seed = random.randint(1000, 999999)
    res_kf = AVQ.generar_keyframe_consistente(
        prompt, jpg_path, w=1280, h=720, seed=seed,
        ref_image_path=hero_ref if hero_ref.exists() else None,
        expected_subject=slug.replace("_", " "), is_thumbnail=False,
        usar_kontext=True, usar_vision_qa=True, max_qa_retries=2,
    )

    anim_motor = "sin_reanimar"
    if reanimar_video:
        mp4_path = jpg_path.with_suffix(".mp4")
        for ext in (".mp4", ".ia_raw.mp4", ".ia_motor.txt"):
            p_del = jpg_path.with_suffix(ext)
            if p_del.exists():
                p_del.unlink(missing_ok=True)
        item = {"id": 1, "seed": seed, "prompt": prompt, "dur": 4.2, "descripcion": motion_prompt}
        anim_motor = AK._generar_video_escena(item, motion_prompt, jpg_path, mp4_path, modo="ia", space_offset=seed % 3)

    return {
        "ok": True,
        "slug": slug,
        "scene": jpg_path.name,
        "url": f"/videos_para_subir/IMAGENES/{slug}/{jpg_path.name}",
        "keyframe_motor": res_kf.get("motor"),
        "qa": res_kf.get("qa"),
        "anim_motor": anim_motor,
    }


def reensamblar_video_lanzamiento(slug: str, progress_cb=None) -> dict:
    """
    Re-ensambla video_youtube_16_9.mp4 y video_shorts_9_16.mp4 de un lanzamiento existente
    usando el audio maestro y las escenas 3D ya generadas (ideal tras corregir 1 escena).
    Cero gasto de créditos de IA. Protege Lanzamiento 011.
    """
    if "011" in slug:
        raise ValueError("KIDS_Lanzamiento_011 es el Estándar de Oro Inmutable y está protegido.")
    folder = D.VIDEOS_PARA_SUBIR / slug
    audio_wav = folder / "4_AUDIO_MASTER_ESTUDIO.wav"
    if not audio_wav.exists():
        raise FileNotFoundError(f"Falta el audio maestro en {slug}")

    from . import musica_kids_engine as MKE
    from . import cancionero_kids as CK

    meta = D.rjson(folder / "metadata_release.json", {})
    title = meta.get("title") or slug.replace("_", " ")
    estilo_id = meta.get("estilo_musical") or "fiesta_plim_plim"
    est_cfg = (CK.ESTILOS_MUSICALES_KIDS or {}).get(estilo_id) or {"nombre": "Fiesta Infantil Plim Plim", "bpm": int(meta.get("bpm") or 140), "color_hex": "0xFFDE59"}
    aligned_lines = D.rjson(folder / "aligned_words.json", [])
    total_dur = voces_kids.duracion(audio_wav) or float(meta.get("duration") or 125.0)

    img_dir = D.IMAGENES_PARA_SUBIR / slug
    mp4s = sorted(img_dir.glob("scene_*.mp4"))
    scene_assets = []
    for idx, mp4 in enumerate(mp4s):
        if mp4.name.endswith(".ia_raw.mp4"):
            continue
        jpg = mp4.with_suffix(".jpg")
        scene_assets.append({
            "idx": idx,
            "name": re.sub(r"^scene_\d+_", "", mp4.stem),
            "section": "verse",
            "prompt": "",
            "motion_prompt": "",
            "seed": 1000 + idx,
            "jpg": jpg if jpg.exists() else mp4,
            "mp4": mp4,
        })
    if not scene_assets:
        raise RuntimeError(f"No se encontraron clips scene_*.mp4 en {img_dir}")

    tmp_dir = D.SALIDA / f"_tmp_reassemble_{slug[:24]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    if progress_cb:
        progress_cb(15, f"Re-ensamblando {len(scene_assets)} escenas 3D + Pantalla Final 8s…")
    MKE._renderizar_videoclip_y_short(
        folder, audio_wav, scene_assets, aligned_lines, title, est_cfg, total_dur, tmp_dir,
        log_cb=(lambda msg, pct=None: progress_cb(pct or 60, msg)) if progress_cb else None,
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)
    if progress_cb:
        progress_cb(100, f"¡Video 16:9 y Short 9:16 re-ensamblados para {slug}!")
    return {"ok": True, "slug": slug, "scenes_used": len(scene_assets)}


def _fmt_chapter_ts(sec: float) -> str:
    s = max(0, int(round(sec)))
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def crear_recopilacion_youtube(
    slugs: list,
    titulo_recopilacion: str = "30 Minutos de Canciones Infantiles para Bailar | Lilo y la Pandilla Arcoíris",
    duracion_objetivo_min: int = 0,
    progress_cb=None,
) -> dict:
    """
    Crea automáticamente una Recopilación Larga o Maratón TV (30 o 60 min) uniendo los videos 16:9 seleccionados,
    con normalización uniforme 1080p24, capítulos exactos para YouTube, Pantalla Final 8s y 1 miniatura de Alto CTR.
    """
    if not slugs:
        raise ValueError("Selecciona al menos 1 canción para crear una recopilación/maratón.")

    from . import musica_kids_engine as MKE
    from . import quantum_media as QM

    valid_entries = []
    for sl in slugs:
        f = D.VIDEOS_PARA_SUBIR / sl
        v = f / "video_youtube_16_9.mp4"
        if v.exists():
            meta = D.rjson(f / "metadata_release.json", {})
            dur = voces_kids.duracion(v) or float(meta.get("duration") or 120.0)
            valid_entries.append({
                "slug": sl,
                "folder": f,
                "video": v,
                "title": meta.get("title") or sl.replace("_", " "),
                "dur": dur,
            })

    if not valid_entries:
        raise ValueError("No se encontraron archivos video_youtube_16_9.mp4 válidos.")
    if len(valid_entries) < 2 and int(duracion_objetivo_min or 0) <= 0:
        raise ValueError("Selecciona al menos 2 canciones o indica una Duración Objetivo (ej. 30 o 60 min).")

    clean_slug = re.sub(r"[^a-zA-Z0-9]+", "_", titulo_recopilacion).strip("_")[:48]
    out_folder = D.VIDEOS_PARA_SUBIR / f"RECOPILACION_{clean_slug}"
    out_folder.mkdir(parents=True, exist_ok=True)
    tmp_dir = D.SALIDA / f"_tmp_comp_{clean_slug}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    if progress_cb:
        progress_cb(15, f"Normalizando {len(valid_entries)} canciones base para recopilación…")

    # Normalizar cada canción única UNA sola vez (ahorra 10x de CPU en maratones de 30-60 min)
    norm_map = {}
    for i, ent in enumerate(valid_entries):
        norm_p = tmp_dir / f"base_{i:02d}.ts"
        if progress_cb:
            progress_cb(18 + int(52 * (i / len(valid_entries))), f"Normalizando {i+1}/{len(valid_entries)}: {ent['title']}…")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(ent["video"]),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=24,format=yuv420p",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                "-f", "mpegts", str(norm_p),
            ],
            check=True,
        )
        norm_map[ent["slug"]] = norm_p

    # Construir secuencia (Modo Normal o Modo Maratón 30/60 min con orden rotado para cero monotonía)
    target_s = max(0, int(duracion_objetivo_min or 0)) * 60.0
    seq_entries = list(valid_entries)
    total_s = sum(e["dur"] for e in seq_entries)
    ronda = 1
    while target_s > 0 and total_s < target_s and len(seq_entries) < 40:
        rot = valid_entries[ronda % len(valid_entries):] + valid_entries[:ronda % len(valid_entries)]
        for ent in rot:
            if total_s >= target_s:
                break
            seq_entries.append(ent)
            total_s += ent["dur"]
        ronda += 1

    chapters = []
    cur_t = 0.0
    concat_lines = []
    for ent in seq_entries:
        chapters.append(f"{_fmt_chapter_ts(cur_t)} - {ent['title']}")
        cur_t += ent["dur"]
        concat_lines.append(f"file '{norm_map[ent['slug']].as_posix()}'")

    concat_txt = tmp_dir / "concat_list.txt"
    concat_txt.write_text("\n".join(concat_lines), encoding="utf-8")
    out_mp4 = out_folder / "video_youtube_16_9.mp4"
    if progress_cb:
        progress_cb(78, f"Ensamblando Maratón Full HD ({round(cur_t/60, 1)} min)…")

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c", "copy", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )

    # 1 Miniatura Oficial de Alto CTR + Pantalla Final 8s
    first_hero = D.IMAGENES_PARA_SUBIR / valid_entries[0]["slug"] / "cover_hero_16_9.jpg"
    if not first_hero.exists():
        first_hero = valid_entries[0]["folder"] / "cover_art_16_9.jpg"
    QM.crear_y_anexar_pantalla_final_8s(out_mp4, first_hero, tmp_dir, dur_s=8.0)
    short_title = f"¡{max(1, int(round(cur_t / 60)))} MINUTOS! CANCIONES DE LILO"
    MKE._disenar_portadas_cancion_kids(out_folder, short_title, "Recopilación Oficial Kids", first_hero)

    # Ficha YouTube con capítulos exactos
    desc = (
        f"TÍTULO: {titulo_recopilacion}\n\n"
        f"¡Canta y baila sin parar con esta recopilación de {len(valid_entries)} canciones infantiles 3D de Lilo y la Pandilla Arcoíris!\n\n"
        f"⏱️ CAPÍTULOS / LISTA DE CANCIONES:\n" + "\n".join(chapters) + "\n\n"
        f"#CancionesInfantiles #LiloYLaPandillaArcoiris #YoutubeKids #MusicaParaNinos #RecopilacionInfantil\n"
    )
    (out_folder / "6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt").write_text(desc, encoding="utf-8")
    D.wjson(
        out_folder / "metadata_release.json",
        {
            "slug": out_folder.name,
            "title": titulo_recopilacion,
            "tipo_contenido": "recopilacion_infantil",
            "duration": round(cur_t, 1),
            "canciones_incluidas": [e["slug"] for e in valid_entries],
            "chapters": chapters,
            "created_at": D.now(),
        },
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)
    if progress_cb:
        progress_cb(100, f"Recopilación lista ({round(cur_t/60, 1)} min) en {out_folder.name}")
    return {
        "ok": True,
        "folder": str(out_folder),
        "slug": out_folder.name,
        "duration_min": round(cur_t / 60.0, 1),
        "chapters": chapters,
    }


def crear_version_idioma(
    slug: str,
    idioma: str = "en",
    progress_cb=None,
) -> dict:
    """
    Crea una versión internacional (Inglés 'en' o Portugués 'pt') de una canción existente:
    - Traduce título, letra y metadatos SEO con Gemini.
    - Genera pista karaoke + subtítulos localizados + 1 miniatura traducida reutilizando los clips 3D existentes.
    """
    lang_map = {
        "en": ("English", "EN", "Kids Songs & Nursery Rhymes | Lilo & The Rainbow Gang"),
        "pt": ("Português (Brasil)", "PT", "Músicas Infantis para Dançar | Lilo e a Turma Arco-Íris"),
    }
    if idioma not in lang_map:
        raise ValueError("Idioma soportado: 'en' (Inglés) o 'pt' (Portugués).")
    lang_name, lang_tag, brand_suffix = lang_map[idioma]

    src_folder = D.VIDEOS_PARA_SUBIR / slug
    if not src_folder.exists():
        raise FileNotFoundError(f"Lanzamiento no encontrado: {slug}")

    from . import cerebro_kids as CBK
    from . import musica_kids_engine as MKE
    from . import quantum_media as QM

    meta = D.rjson(src_folder / "metadata_release.json", {})
    orig_title = meta.get("title") or slug.replace("_", " ")
    orig_lyrics = meta.get("lyrics") or ""

    if progress_cb:
        progress_cb(20, f"Adaptando letra y título a {lang_name} con Gemini…")

    prompt_tr = (
        f"Adapt this Spanish preschool kids song into natural, catchy, singable {lang_name} keeping the exact rhythm and joyful tone.\n"
        f"Original title: {orig_title}\n"
        f"Original lyrics:\n{orig_lyrics}\n\n"
        f"Return STRICT JSON ONLY:\n"
        f'{{"title": "short catchy title in {lang_name}", "lyrics": "full adapted lyrics with [Intro]/[Verse]/[Chorus] tags", "description": "YouTube Kids SEO description in {lang_name}"}}'
    )
    raw = CBK.llm(prompt_tr)
    tr_data = D.extraer_json(raw) or {"title": f"{orig_title} ({lang_tag})", "lyrics": orig_lyrics, "description": orig_title}

    out_slug = f"{slug}_{lang_tag}"
    out_folder = D.VIDEOS_PARA_SUBIR / out_slug
    out_folder.mkdir(parents=True, exist_ok=True)

    # Generar pista karaoke instrumental reutilizable para grabación/síntesis vocal en el nuevo idioma
    src_wav = src_folder / "4_AUDIO_MASTER_ESTUDIO.wav"
    if src_wav.exists():
        if progress_cb:
            progress_cb(55, "Generando pista instrumental Karaoke para doblaje…")
        QM.generar_pista_karaoke(src_wav, out_folder / f"KARAOKE_INSTRUMENTAL_{lang_tag}.wav")

    # 1 Miniatura localizada con el mismo arte 3D del protagonista
    if progress_cb:
        progress_cb(80, f"Diseñando miniatura oficial en {lang_name}…")
    hero_169 = D.IMAGENES_PARA_SUBIR / slug / "cover_hero_16_9.jpg"
    if not hero_169.exists():
        hero_169 = src_folder / "cover_art_16_9.jpg"
    tr_title = str(tr_data.get("title") or orig_title)
    MKE._disenar_portadas_cancion_kids(out_folder, tr_title, f"{lang_name} Kids Edition", hero_169)

    (out_folder / "5_LETRA_ADAPTADA.txt").write_text(str(tr_data.get("lyrics") or ""), encoding="utf-8")
    yt_txt = f"TITLE: {tr_title} 🎵 {brand_suffix}\n\n{tr_data.get('description', '')}\n\nLYRICS:\n{tr_data.get('lyrics', '')}\n"
    (out_folder / "6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt").write_text(yt_txt, encoding="utf-8")
    D.wjson(
        out_folder / "metadata_release.json",
        {
            "slug": out_slug,
            "source_slug": slug,
            "language": idioma,
            "title": tr_title,
            "lyrics": tr_data.get("lyrics", ""),
            "created_at": D.now(),
        },
    )

    if progress_cb:
        progress_cb(100, f"Paquete {lang_name} listo en {out_slug}")
    return {"ok": True, "slug": out_slug, "title": tr_title, "folder": str(out_folder)}


def youtube_status() -> dict:
    """Informa si el Publicador YouTube Data API v3 está listo y autenticado."""
    return {
        "client_secrets_exists": YT_SECRETS.exists(),
        "token_exists": YT_TOKEN.exists(),
        "ready": YT_SECRETS.exists(),
        "secrets_path": str(YT_SECRETS),
        "instrucciones": (
            "Coloca tu archivo OAuth 2.0 'youtube_client_secrets.json' desde Google Cloud Console "
            "en 05_PANEL_BOT/ para habilitar subida directa con 1 clic."
        ),
    }


def subir_lanzamiento_youtube(
    slug: str,
    privacy: str = "private",
    es_short: bool = False,
    publish_at_iso: str = "",
    progress_cb=None,
) -> dict:
    """
    Sube un lanzamiento directamente a YouTube mediante YouTube Data API v3 (OAuth 2.0):
    - Marca automáticamente selfDeclaredMadeForKids = True (COPPA).
    - Adjunta la miniatura oficial 3_MINIATURA_YOUTUBE_ALTO_CTR.jpg (en videos 16:9).
    """
    if not YT_SECRETS.exists():
        raise FileNotFoundError(
            f"Falta '{YT_SECRETS.name}' en 05_PANEL_BOT/. Descarga tus credenciales OAuth 2.0 de YouTube Data API v3 en Google Cloud Console."
        )

    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    folder = D.VIDEOS_PARA_SUBIR / slug
    video_file = folder / ("video_shorts_9_16.mp4" if es_short else "video_youtube_16_9.mp4")
    if not video_file.exists():
        raise FileNotFoundError(f"No existe el video: {video_file}")

    meta = D.rjson(folder / "metadata_release.json", {})
    yt_meta = meta.get("youtube_metadata") or {}
    title = (yt_meta.get("title") or meta.get("title") or slug)[:98]
    if es_short and "#Shorts" not in title:
        title = f"{title[:88]} #Shorts"
    desc = yt_meta.get("description") or title
    tags = yt_meta.get("tags") or ["canciones infantiles", "youtube kids", "lilo y la pandilla arcoiris"]

    if progress_cb:
        progress_cb(15, "Autenticando con YouTube Data API v3…")

    creds = None
    if YT_TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(YT_TOKEN), YT_SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(YT_SECRETS), YT_SCOPES)
            creds = flow.run_local_server(port=0)
        YT_TOKEN.write_text(creds.to_json(), encoding="utf-8")

    yt = build("youtube", "v3", credentials=creds)
    status_body = {
        "privacyStatus": privacy if privacy in ("private", "unlisted", "public") else "private",
        "selfDeclaredMadeForKids": True,
    }
    if publish_at_iso:
        status_body["privacyStatus"] = "private"
        status_body["publishAt"] = publish_at_iso

    body = {
        "snippet": {
            "title": title,
            "description": desc[:4900],
            "tags": tags[:25],
            "categoryId": "10",
            "defaultLanguage": "es",
        },
        "status": status_body,
    }

    if progress_cb:
        progress_cb(35, f"Subiendo {video_file.name} a YouTube…")

    media = MediaFileUpload(str(video_file), chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status and progress_cb:
            progress_cb(35 + int(status.progress() * 50), f"Subiendo a YouTube: {int(status.progress() * 100)}%")

    vid_id = resp.get("id")
    thumb_path = folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"
    if vid_id and (not es_short) and thumb_path.exists():
        if progress_cb:
            progress_cb(90, "Adjuntando miniatura oficial de Alto CTR…")
        try:
            yt.thumbnails().set(
                videoId=vid_id,
                media_body=MediaFileUpload(str(thumb_path), mimetype="image/jpeg"),
            ).execute()
        except Exception:
            pass

    if progress_cb:
        progress_cb(100, f"¡Publicado en YouTube! ID: {vid_id}")
    return {"ok": True, "video_id": vid_id, "url": f"https://youtu.be/{vid_id}"}

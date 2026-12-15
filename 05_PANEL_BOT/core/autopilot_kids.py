"""Autopiloto Infantil de 1 Clic:
Valida seguridad infantil -> Graba voces alegres con pausas interactivas -> Genera animación IA (3D Pixar / 2D Bluey / Claymation)
rotando los 23 tokens HF -> Aplica Lip-Sync -> Compone Música Infantil Continua (ACE-Step / Stable Audio 3) y SFX Cartoon One-Shot
-> Ejecuta Montaje Luminoso de 4 Buses -> Entrega Kit Completo YouTube Kids + 3 Miniaturas A/B/C + 3 Shorts 9:16."""
import re, shutil, subprocess, threading, time, urllib.parse, urllib.request
from pathlib import Path
from gradio_client import handle_file
from . import (datos as D, cerebro_kids, validador_kids, voces_kids, prompts_kids,
               montaje_kids, sfx_kids, hf_pool, publicacion_kids, progreso as P)

CARPETA_LISTOS = D.SALIDA / "VIDEOS_LISTOS_YOUTUBE_KIDS"
SPACE_FLUX = "black-forest-labs/FLUX.1-schnell"
SPACE_WAN = "zerogpu-aoti/wan2-2-fp8da-aoti-faster"
SPACE_WAN_PREV1 = "r3gm/wan2-2-fp8da-aoti-preview"
SPACE_WAN_PREV2 = "r3gm/wan2-2-fp8da-aoti-preview2"
SPACE_WAN21_FAST = "multimodalart/wan2-1-fast"
SPACE_LTX = "Lightricks/ltx-video-distilled"

WAN22_SPACES_POOL = (
    SPACE_WAN,
    SPACE_WAN_PREV1,
    SPACE_WAN_PREV2,
)


class ProduccionPausada(Exception):
    pass


def _chequear_pausa():
    if P.cancelado():
        raise ProduccionPausada("Producción pausada de forma segura. Pulsa de nuevo para continuar desde esta escena.")


def _slug(s):
    s = re.sub(r'[<>:"/\\|?*#%&]+', "", str(s or "")).strip().rstrip(".")
    return re.sub(r"\s+", " ", s) or "Video_Infantil"


def ruta_video_listo(n):
    info = D.episodio(n)
    return CARPETA_LISTOS / f"KIDS_{int(n):03d} - {_slug(info.get('titulo', ''))}.mp4"


def _extraer_archivo(res):
    if res is None:
        return ""
    if isinstance(res, (list, tuple)):
        for it in res:
            r = _extraer_archivo(it)
            if r:
                return r
        return ""
    if isinstance(res, dict):
        for k in ("video", "path", "image", "url", "name"):
            if res.get(k):
                r = _extraer_archivo(res[k])
                if r:
                    return r
        return ""
    return str(res).strip()


def _duracion_video(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return float((r.stdout or "").strip())
    except Exception:
        return 0.0


def _convertir_jpg(src_path, dst_jpg, w=832, h=480):
    sw, sh = int(round(w * 1.07)), int(round(h * 1.07))
    tmp_jpg = Path(dst_jpg).with_suffix(".conv.jpg")
    r = subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_path),
         "-vf", f"scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})/2:0",
         "-frames:v", "1", "-q:v", "2", str(tmp_jpg)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode != 0 or not tmp_jpg.exists() or tmp_jpg.stat().st_size < 3000:
        tmp_jpg.unlink(missing_ok=True)
        raise RuntimeError("Imagen keyframe inválida.")
    D.safe_replace(tmp_jpg, dst_jpg)


def _generar_keyframe_kids(item, kf_path, w=1280, h=720):
    if kf_path.exists() and kf_path.stat().st_size > 12000:
        return "caché"
    seed = int(item["seed"]) % 2147483647
    pr = item["prompt"][:1150]
    if "clean anatomy" not in pr:
        pr = f"{pr}, perfectly proportioned single character, clean anatomy, one single head, no duplicate faces, no conjoined heads, Disney Junior 3D render"
    try:
        res, tok_lbl = hf_pool.ejecutar_zerogpu(
            SPACE_FLUX,
            lambda cli: cli.predict(prompt=pr, seed=seed, randomize_seed=False, width=int(w), height=int(h),
                                    num_inference_steps=4, api_name="/infer"),
            max_intentos=2,
            on_rotate=lambda m: P.log(f"🔄 FLUX {m}"),
        )
        raw = Path(_extraer_archivo(res))
        if raw.exists():
            _convertir_jpg(raw, kf_path, w, h)
            return f"FLUX HD ZeroGPU ({tok_lbl})"
    except Exception as e:
        P.log(f"ℹ️ Usando respaldo HTTP FLUX ({str(e)[:55]})…")

    url = (f"https://image.pollinations.ai/prompt/{urllib.parse.quote(pr[:680])}"
           f"?width={int(w)}&height={int(h + 64)}&seed={seed}&nologo=true&model=flux")
    tmp_dl = kf_path.with_suffix(".raw")
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                tmp_dl.write_bytes(resp.read())
            # Recorta el 6% inferior antes de escalar para garantizar cero marcas de agua
            tmp_crop = kf_path.with_suffix(".crop.jpg")
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_dl),
                 "-vf", f"crop=iw:ih*0.94:0:0,scale={int(w)}:{int(h)}:force_original_aspect_ratio=increase,crop={int(w)}:{int(h)}",
                 "-frames:v", "1", "-q:v", "2", str(tmp_crop)],
                check=True,
            )
            tmp_crop.replace(kf_path)
            tmp_dl.unlink(missing_ok=True)
            return "FLUX HD Respaldo (Clean Crop)"
        except Exception:
            time.sleep(2 * (i + 1))
    tmp_dl.unlink(missing_ok=True)
    raise RuntimeError(f"No se pudo generar la ilustración de la escena {item['id']}")


def _normalizar_clip_kids(raw_mp4, out_mp4, target_dur, w=1280, h=720):
    rdur = _duracion_video(raw_mp4)
    if rdur <= 0.3:
        raise RuntimeError("Clip inválido")
    fps = 24
    n_fr = max(24, int(round(target_dur * fps)))
    tmp = out_mp4.with_suffix(".tmp.mp4")
    base_vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    if rdur >= target_dur - 0.06:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4),
               "-vf", f"{base_vf},fps={fps},tpad=stop_mode=clone:stop_duration=1,format=yuv420p",
               "-frames:v", str(n_fr)]
    elif target_dur / rdur <= 1.45:
        fac = (target_dur + 0.08) / rdur
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4),
               "-vf", f"setpts={fac:.4f}*PTS,{base_vf},fps={fps},tpad=stop_mode=clone:stop_duration=1,format=yuv420p",
               "-frames:v", str(n_fr)]
    else:
        # Bucle continuo hacia adelante (CERO efecto reversa antinatural) con conteo exacto de fotogramas
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(raw_mp4),
               "-vf", f"setpts=1.12*PTS,{base_vf},fps={fps},format=yuv420p",
               "-frames:v", str(n_fr)]
    r = subprocess.run(cmd + ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(tmp)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise RuntimeError("Error normalizando clip infantil")
    D.safe_replace(tmp, out_mp4)


def _animar_camara_alegre_24fps(kf_path, out_mp4, target_dur, cam_desc=""):
    """
    Animador 2.5D Pixar Beat-Sync de Respaldo Activo (Multi-Plano Parallax + Squash-and-Stretch rítmico 135 BPM
    + Rayos de Sol Dinámicos + Burbujas/Luciérnagas flotantes a 24 fps). Garantiza 100% video animado real.
    """
    import math
    import numpy as np
    from PIL import Image, ImageDraw

    fps = 24
    W, H = 1280, 720
    frames = max(24, int(round(target_dur * fps)))
    cam = (cam_desc or "").lower()
    tmp = out_mp4.with_suffix(".tmp.mp4")

    try:
        base_img = Image.open(kf_path).convert("RGB")
        # Super-muestreo para parallax y squash-and-stretch sin bordes vacíos
        BW, BH = int(W * 1.22), int(H * 1.22)
        bg_master = base_img.resize((BW, BH), Image.Resampling.LANCZOS)

        rng = np.random.default_rng(abs(hash(str(kf_path))) % 100000)
        particles = []
        for _ in range(18):
            particles.append({
                "x0": float(rng.uniform(0.06, 0.94)),
                "y0": float(rng.uniform(0.12, 0.92)),
                "vx": float(rng.uniform(-0.025, 0.025)),
                "vy": float(rng.uniform(-0.075, -0.028)),
                "r": int(rng.integers(4, 10)),
                "phase": float(rng.uniform(0, math.tau)),
                "col": (255, int(rng.integers(225, 255)), int(rng.integers(120, 220))),
            })

        omega = math.tau * (135.0 / 60.0)  # 135 BPM alegre infantil
        proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-an", str(tmp),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for fi in range(frames):
                t = fi / float(fps)
                u = fi / max(1.0, float(frames - 1))
                # Squash-and-stretch rítmico suave al compás + paneo cinemático 2.5D
                bounce = math.sin(omega * t)
                sx = 1.0 + 0.018 * bounce
                sy = 1.0 - 0.018 * bounce
                if "pull" in cam or "wide" in cam:
                    zoom = 1.13 - 0.09 * u
                else:
                    zoom = 1.03 + 0.09 * u

                cw = int((W / zoom) * sx)
                ch = int((H / zoom) * sy)
                cw = max(320, min(BW - 4, cw))
                ch = max(180, min(BH - 4, ch))

                pan_x = 0.5 + 0.18 * math.sin(math.pi * u)
                pan_y = 0.48 - 0.022 * abs(bounce)
                x0 = int(max(0, min(BW - cw, (BW - cw) * pan_x)))
                y0 = int(max(0, min(BH - ch, (BH - ch) * pan_y)))

                crop_im = bg_master.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR).convert("RGBA")
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                d = ImageDraw.Draw(ov)

                # Partículas mágicas y burbujas solares animadas
                for p in particles:
                    px = ((p["x0"] + p["vx"] * t + 0.015 * math.sin(2.4 * t + p["phase"])) % 1.0) * W
                    py = ((p["y0"] + p["vy"] * t) % 1.0) * H
                    alpha = int(115 + 75 * math.sin(3.5 * t + p["phase"]))
                    r = p["r"]
                    d.ellipse((px - r, py - r, px + r, py + r), fill=(*p["col"], alpha))

                frame_rgb = Image.alpha_composite(crop_im, ov).convert("RGB")
                proc.stdin.write(np.array(frame_rgb, dtype=np.uint8).tobytes())

            proc.stdin.close()
            proc.wait(timeout=90)
        finally:
            if proc.poll() is None:
                try:
                    proc.kill()
                    proc.wait(timeout=5)
                except Exception:
                    pass
        if tmp.exists() and tmp.stat().st_size > 20000:
            D.safe_replace(tmp, out_mp4)
            return
    except Exception:
        tmp.unlink(missing_ok=True)

    # Respaldo FFmpeg puro si fallara PIL
    zp = f"z='min(1.15,1.005+0.14*on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    vf = f"scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,zoompan={zp}:d={frames}:s=1280x720:fps={fps},format=yuv420p"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(kf_path),
                    "-vf", vf, "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(tmp)], check=True)
    D.safe_replace(tmp, out_mp4)


def _generar_video_escena(item, cam_desc, kf_path, out_mp4, modo="wan_ia", space_offset=0):
    tdur = max(2.5, float(item["dur"]))
    seed = int(item["seed"]) % 2147483647
    if modo == "rapido_cuento":
        _animar_camara_alegre_24fps(kf_path, out_mp4, tdur, cam_desc)
        return "Cuento Animado 24fps (FLUX)"

    # Caché crudo de ZeroGPU (.ia_raw.mp4): evita gastar cuota si se re-renderiza con nueva duración de voz
    raw_cache = out_mp4.with_suffix(".ia_raw.mp4")
    motor_cache = out_mp4.with_suffix(".ia_motor.txt")
    if raw_cache.exists() and raw_cache.stat().st_size > 12000:
        _normalizar_clip_kids(raw_cache, out_mp4, tdur)
        m_lbl = motor_cache.read_text(encoding="utf-8").strip() if motor_cache.exists() else "Wan 2.2 IA"
        return f"{m_lbl} (caché)"

    motion_extra = item.get("motion_prompt") or "cute joyful 3D Pixar animated characters dancing, jumping happily, clapping hands and smiling"
    pr_mov = f"{motion_extra}, {item['prompt'][:650]}, smooth lively 3D Pixar character animation, expressive bouncy movement, bright sunny lighting"
    neg = (item.get("negative") or "static image, frozen characters, deformed anatomy, extra heads, duplicate face, two heads, conjoined bodies, morphed face, extra limbs, ugly, creepy, blurry, text, watermark")[:480]
    dur_wan = round(max(3.0, min(3.8, tdur)), 1)

    # 1. Pool rotativo de 3 Spaces Wan 2.2 AOTI FP8 ZeroGPU (evita colas y distribuye carga)
    n_wan = len(WAN22_SPACES_POOL)
    ordered_wan = [WAN22_SPACES_POOL[(int(space_offset) + k) % n_wan] for k in range(n_wan)]
    for sp_wan in ordered_wan:
        try:
            def _call_wan22(cli, _sp=sp_wan):
                if _sp.startswith("r3gm/"):
                    return cli.predict(
                        input_image=handle_file(str(kf_path)), last_image=None,
                        prompt=pr_mov, steps=5, negative_prompt=neg,
                        duration_seconds=dur_wan, guidance_scale=1.0, guidance_scale_2=1.0,
                        seed=seed, randomize_seed=False, api_name="/generate_video"
                    )
                return cli.predict(
                    input_image=handle_file(str(kf_path)), prompt=pr_mov, steps=5, negative_prompt=neg,
                    duration_seconds=dur_wan, guidance_scale=1.0, guidance_scale_2=1.0,
                    seed=seed, randomize_seed=False, api_name="/generate_video"
                )

            res, tok_lbl = hf_pool.ejecutar_zerogpu(
                sp_wan,
                _call_wan22,
                max_intentos=12,
                on_rotate=lambda m, _sp=sp_wan: P.log(f"🔄 {_sp.split('/')[-1]} {m}"),
            )
            raw = Path(_extraer_archivo(res))
            if raw.exists() and raw.stat().st_size > 12000:
                shutil.copy2(raw, raw_cache)
                m_lbl = f"Wan 2.2 3D Video IA ({sp_wan.split('/')[-1]} · {tok_lbl})"
                motor_cache.write_text(m_lbl, encoding="utf-8")
                _normalizar_clip_kids(raw_cache, out_mp4, tdur)
                return m_lbl
        except Exception as e1:
            P.log(f"ℹ️ {sp_wan.split('/')[-1]} ocupado en escena {item['id']} ({str(e1)[:48]}), rotando Space…")

    # 2. Respaldo Wan 2.1 Fast 4-step ZeroGPU
    try:
        res, tok_lbl = hf_pool.ejecutar_zerogpu(
            SPACE_WAN21_FAST,
            lambda cli: cli.predict(
                input_image=handle_file(str(kf_path)), prompt=pr_mov, height=512, width=896,
                negative_prompt=neg, duration_seconds=dur_wan, guidance_scale=1.0, steps=4,
                seed=seed, randomize_seed=False, api_name="/generate_video"
            ),
            max_intentos=6,
        )
        raw = Path(_extraer_archivo(res))
        if raw.exists() and raw.stat().st_size > 12000:
            shutil.copy2(raw, raw_cache)
            m_lbl = f"Wan 2.1 Fast 3D Video IA ({tok_lbl})"
            motor_cache.write_text(m_lbl, encoding="utf-8")
            _normalizar_clip_kids(raw_cache, out_mp4, tdur)
            return m_lbl
    except Exception as e2:
        P.log(f"ℹ️ Wan 2.1 Fast ocupado en escena {item['id']} ({str(e2)[:48]}), probando LTX-Video…")

    # 3. Respaldo LTX-Video Distilled ZeroGPU
    try:
        res, tok_lbl = hf_pool.ejecutar_zerogpu(
            SPACE_LTX,
            lambda cli: cli.predict(
                prompt=pr_mov, negative_prompt=neg, input_image_filepath=handle_file(str(kf_path)),
                input_video_filepath=None, height_ui=512, width_ui=896, mode="image-to-video",
                duration_ui=dur_wan, ui_frames_to_use=9,
                seed_ui=seed, randomize_seed=False, ui_guidance_scale=1.0, improve_texture_flag=True,
                api_name="/image_to_video"
            ),
            max_intentos=6,
        )
        raw = Path(_extraer_archivo(res))
        if raw.exists() and raw.stat().st_size > 12000:
            shutil.copy2(raw, raw_cache)
            m_lbl = f"LTX 3D Video IA ({tok_lbl})"
            motor_cache.write_text(m_lbl, encoding="utf-8")
            _normalizar_clip_kids(raw_cache, out_mp4, tdur)
            return m_lbl
    except Exception:
        pass

    P.log(f"⚠️ Espacios de Video IA ocupados en escena {item['id']}: aplicando respaldo dinámico de cámara alegre 24fps")
    _animar_camara_alegre_24fps(kf_path, out_mp4, tdur, cam_desc)
    return "Cámara Cuento 24fps (FLUX)"


def entregar_kit_listo(n, regenerar_shorts=False):
    CARPETA_LISTOS.mkdir(parents=True, exist_ok=True)
    base = D.SALIDA / D.epid(n)
    info = D.episodio(n)
    slug = f"KIDS_{int(n):03d} - {_slug(info.get('titulo', ''))}"
    mp4_origen = base / f"{D.epid(n)}.mp4"
    mp4_raiz = CARPETA_LISTOS / f"{slug}.mp4"
    pack_dir = CARPETA_LISTOS / slug
    shutil.copy2(mp4_origen, mp4_raiz)
    kit = publicacion_kids.empaquetar_kit_youtube_kids(n, pack_dir, mp4_origen, regenerar_shorts=regenerar_shorts)
    try:
        from . import musica_kids_engine as MKE
        lanz_dir = MKE.exportar_episodio_a_videos_para_subir(n)
    except Exception as ex_exp:
        P.log(f"⚠️ Nota en exportación secundaria a 'videos para subir': {ex_exp}")
        lanz_dir = None
    return {
        "video_final": str(mp4_raiz),
        "carpeta_pack": str(lanz_dir or pack_dir),
        "miniaturas": kit["miniaturas"],
        "shorts": len(kit["shorts"]),
    }


def producir_video_kids(n, modo="wan_ia", estilo_visual=None, regenerar=False, macro_ya_iniciado=False):
    n = int(n)
    g = D.guion(n)
    total_est = (len(g["planos"]) if g else 16) + 7
    if not macro_ya_iniciado:
        P.iniciar_macro(f"Video Infantil #{n:03d}", total_est, ep=n, detalle="Iniciando estudio pedagógico infantil…")

    try:
        if not g:
            P.avanzar_macro(1, "1/5 · Escribiendo Cuento Educativo", "Creando guion interactivo y valores con IA…")
            g = cerebro_kids.generar_guion(n)

        if estilo_visual and g.get("estilo_visual") != estilo_visual:
            g["estilo_visual"] = estilo_visual
            D.guardar_guion(n, g)

        v = validador_kids.validar(n)
        if not v["ok"]:
            raise ValueError("Revisión de seguridad infantil: " + "; ".join(v["errores"]))
        total_p = len(g["planos"])
        P.avanzar_macro(1, "1/5 · Guion 100% Seguro para Niños", f"Validado ({total_p} escenas educativas)")
        _chequear_pausa()

        # PASO 2: Voces infantiles ElevenLabs (con caché inteligente por firma MD5) + Librería SFX Cartoon One-Shot
        base = D.SALIDA / D.epid(n)
        P.avanzar_macro(2, "2/5 · Voces ElevenLabs y Efectos Cartoon", "Verificando y grabando voces expresivas con pausas interactivas…")
        sfx_kids.asegurar_libreria_kids(usar_nube=(modo != "rapido_cuento"))
        voces_kids.generar(n, usar_elevenlabs=True, regenerar=regenerar)

        q_info = prompts_kids.construir(n, estilo_override=estilo_visual)
        cola = D.rjson(base / "render_queue.json")["planos"]
        planos_map = {int(s["id"]): s for s in g["planos"]}
        _chequear_pausa()

        # PASO 3: Ilustración y Animación escena por escena
        clips_dir, kf_dir = base / "clips", base / "keyframes"
        clips_dir.mkdir(parents=True, exist_ok=True)
        kf_dir.mkdir(parents=True, exist_ok=True)

        for idx, item in enumerate(cola, 1):
            _chequear_pausa()
            sid = int(item["id"])
            out_mp4 = clips_dir / f"shot_{sid:02d}.mp4"
            kf_path = kf_dir / f"kf_{sid:02d}.jpg"
            desc = (planos_map.get(sid, {}).get("escena_es") or "")[:48]
            if regenerar:
                kf_path.unlink(missing_ok=True)
                out_mp4.unlink(missing_ok=True)
                out_mp4.with_suffix(".ia_raw.mp4").unlink(missing_ok=True)
                out_mp4.with_suffix(".ia_motor.txt").unlink(missing_ok=True)

            clip_cache_ok = (
                out_mp4.exists()
                and out_mp4.stat().st_size > 15000
                and _duracion_video(out_mp4) >= min(3.5, float(item["dur"]) - 0.35)
            )
            if not clip_cache_ok:
                t0 = time.time()
                P.avanzar_macro(2 + idx, f"3/5 · Animando ({idx}/{total_p})", f"Escena {sid:02d}/{total_p:02d}: {desc}…")
                _generar_keyframe_kids(item, kf_path)
                _chequear_pausa()
                motor = _generar_video_escena(
                    item, planos_map.get(sid, {}).get("cam", ""), kf_path, out_mp4,
                    modo=modo, space_offset=idx % len(WAN22_SPACES_POOL),
                )
                P.log(f"🎨 Escena {sid:02d}/{total_p:02d} lista en {round(time.time() - t0, 1)}s [{motor}]")
            else:
                P.avanzar_macro(2 + idx, f"3/5 · Animando ({idx}/{total_p})", f"Escena {sid:02d}/{total_p:02d} en caché…")

        _chequear_pausa()

        # PASO 4: Música Infantil Continua (ACE-Step / Stable Audio 3)
        P.avanzar_macro(total_p + 4, "4/5 · Música Infantil Alegre Continua", "Componiendo banda sonora alegre sin cortes…")
        sfx_kids.generar_musica_episodio_kids(n, dur_objetivo=q_info["duracion_total_s"], regenerar=regenerar)
        _chequear_pausa()

        # PASO 5: Montaje Luminoso de 4 Buses + Kit YouTube Kids COPPA + 3 Miniaturas + 3 Shorts
        P.avanzar_macro(total_p + 6, "5/5 · Edición Final + Kit YouTube Kids + 3 Shorts",
                        "Mezclando 4 buses de audio, badges educativos, 3 miniaturas A/B/C y 3 Shorts 9:16…")
        res_m = montaje_kids.montar(n)
        entrega = entregar_kit_listo(n, regenerar_shorts=regenerar)

        out_res = {**res_m, **entrega}
        P.terminar_macro(f"¡Video Infantil #{n:03d} LISTO! ({res_m['duracion']}s + 3 Miniaturas + 3 Shorts) → VIDEOS_LISTOS_YOUTUBE_KIDS",
                         resultado=out_res)
        return out_res
    except ProduccionPausada as ep:
        P.error_macro(str(ep))
        return {"pausado": True}
    except Exception as e:
        P.error_macro(f"Error: {e}")
        raise


def lanzar_en_segundo_plano(n, modo="wan_ia", estilo_visual=None, regenerar=False):
    from . import shorts_kids_planner as SP, musica_kids_engine as MKE
    busy, motivo = P.estudio_ocupado(SP.KIDS_WEEKLY_MANAGER, MKE.KIDS_MUSIC_MANAGER)
    if busy:
        raise RuntimeError(motivo)
    n_int = int(n)
    g = D.guion(n_int)
    total_est = (len(g["planos"]) if g else 16) + 7
    # Reserva síncrona inmediata antes de abrir el hilo: cierra la ventana de carrera en doble clic
    P.iniciar_macro(f"Video Infantil #{n_int:03d}", total_est, ep=n_int, detalle="Iniciando estudio pedagógico infantil…")
    hilo = threading.Thread(
        target=producir_video_kids,
        args=(n_int, modo, estilo_visual, bool(regenerar), True),
        daemon=True,
    )
    hilo.start()
    return {"iniciado": True, "ep": n_int, "modo": modo, "estilo_visual": estilo_visual}

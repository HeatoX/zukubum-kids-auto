"""
Motor Cuántico Audiovisual (2026):
1. Grilla de Cortes al Beat Exacto (Beat-Synced Cuts) para 138-140 BPM estilo Plim Plim.
2. Lip-Sync 3D en primeros planos (Hook / Coro) vía ZeroGPU (MuseTalk / LatentSync / Wan2.2-S2V).
3. Generador de Pista Karaoke / Instrumental automática (separación vocal ZeroGPU o filtro Mid-Side).
"""
import shutil
import subprocess
from pathlib import Path
from . import hf_pool

LIPSYNC_SPACES = [
    ("TMElyralab/MuseTalk", "/inference"),
    ("fffiloni/LatentSync", "/main"),
]

VOCAL_SEP_SPACES = [
    ("abidlabs/music-separation", "/predict"),
]


def calcular_grilla_beat_bpm(bpm: float, total_dur: float, n_escenas: int, beats_por_corte: int = 4) -> list:
    """
    Calcula duraciones de corte sincronizadas EXACTAMENTE al compás musical del BPM.
    Ejemplo a 140 BPM:
      - 1 beat = 60 / 140 = 0.42857 s
      - 4 beats (1 compás) = 1.714 s
      - 8 beats (2 compases) = 3.428 s
    Devuelve una lista de (start_s, end_s, dur_s) que cubre total_dur sin desfase.
    """
    bpm_eff = max(90.0, min(180.0, float(bpm or 140.0)))
    beat_s = 60.0 / bpm_eff
    slot_s = beat_s * max(4, int(beats_por_corte))
    # Si el slot es muy corto (< 1.6s), usar 8 beats; si es muy largo (> 3.8s), usar 4 beats
    if slot_s < 1.6:
        slot_s = beat_s * 8
    elif slot_s > 3.8:
        slot_s = beat_s * 4

    cortes = []
    t = 0.0
    while t < total_dur - 0.15:
        nxt = min(total_dur, t + slot_s)
        if total_dur - nxt < 0.85:
            nxt = total_dur
        cortes.append((round(t, 3), round(nxt, 3), round(nxt - t, 3)))
        t = nxt
    return cortes


def _recortar_audio_wav(audio_wav: Path, start_s: float, dur_s: float, out_wav: Path) -> bool:
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{max(0.0, start_s):.3f}",
        "-t", f"{max(1.0, dur_s):.3f}",
        "-i", str(audio_wav),
        "-ac", "1", "-ar", "16000",
        str(out_wav),
    ]
    r = subprocess.run(cmd, capture_output=True)
    return r.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 2000


def aplicar_lipsync_zero_gpu(
    clip_mp4: Path,
    audio_wav: Path,
    start_s: float,
    dur_s: float,
    out_mp4: Path,
    tmp_dir: Path,
    log_cb=None,
) -> bool:
    """
    Aplica Lip-Sync 3D dirigido por audio sobre un clip de primer plano (ej. Hook o Coro)
    usando HuggingFace ZeroGPU (MuseTalk / LatentSync).
    Si los espacios están saturados o no responden, devuelve False de forma segura
    para mantener el clip Wan 2.2 original sin interrumpir el render.
    """
    from gradio_client import handle_file
    from . import autopilot_kids as AK

    clip_mp4 = Path(clip_mp4)
    out_mp4 = Path(out_mp4)
    if not clip_mp4.exists() or not Path(audio_wav).exists():
        return False

    seg_wav = Path(tmp_dir) / f"lipsync_seg_{int(start_s * 10)}.wav"
    if not _recortar_audio_wav(Path(audio_wav), start_s, min(dur_s, 6.0), seg_wav):
        return False

    for sp_id, api_ep in LIPSYNC_SPACES:
        try:
            if log_cb:
                log_cb(f"🎤 Aplicando Lip-Sync 3D en primer plano ({sp_id})…", None)
            res, tok_lbl = hf_pool.ejecutar_zerogpu(
                sp_id,
                lambda cli, ep=api_ep: cli.predict(
                    handle_file(str(clip_mp4)),
                    handle_file(str(seg_wav)),
                    api_name=ep,
                ),
                max_intentos=1,
            )
            raw = Path(AK._extraer_archivo(res))
            if raw.exists() and raw.stat().st_size > 30000:
                shutil.copy2(raw, out_mp4)
                if log_cb:
                    log_cb(f"✅ Lip-Sync 3D aplicado con éxito ({tok_lbl})", None)
                return True
        except Exception:
            continue
    return False


def generar_pista_karaoke(master_wav: Path, out_karaoke_wav: Path, log_cb=None) -> dict:
    """
    Genera una pista Instrumental / Karaoke a partir del audio maestro.
    1. Intenta separación de stems por IA (ZeroGPU).
    2. Respaldo instantáneo de estudio con FFmpeg stereotools (cancelación vocal central + refuerzo de graves).
    """
    master_wav = Path(master_wav)
    out_karaoke_wav = Path(out_karaoke_wav)
    if not master_wav.exists():
        raise FileNotFoundError(f"No existe el audio maestro: {master_wav}")

    # Intento 1: Separación IA ZeroGPU
    try:
        from gradio_client import handle_file
        from . import autopilot_kids as AK
        for sp_id, api_ep in VOCAL_SEP_SPACES:
            res, tok_lbl = hf_pool.ejecutar_zerogpu(
                sp_id,
                lambda cli, ep=api_ep: cli.predict(handle_file(str(master_wav)), api_name=ep),
                max_intentos=1,
            )
            # Muchos espacios devuelven [vocals, accompaniment]
            target = res[1] if isinstance(res, (list, tuple)) and len(res) >= 2 else res
            raw = Path(AK._extraer_archivo(target))
            if raw.exists() and raw.stat().st_size > 50000:
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-ar", "48000", "-ac", "2", str(out_karaoke_wav)],
                    check=True,
                )
                return {"ok": True, "path": str(out_karaoke_wav), "motor": f"AI Stem Separation ({tok_lbl})"}
    except Exception:
        pass

    # Intento 2: Filtro Mid-Side Karaoke de Estudio (FFmpeg instantáneo CPU)
    if log_cb:
        log_cb("🎹 Generando pista Karaoke Instrumental (filtro de estudio Mid-Side)…", None)
    af = "pan=stereo|c0=c0-0.85*c1|c1=c1-0.85*c0,lowshelf=g=4:f=140,loudnorm=I=-14:TP=-1.2:LRA=9"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(master_wav), "-af", af, "-ar", "48000", "-ac", "2", str(out_karaoke_wav)],
        check=True,
    )
    return {"ok": True, "path": str(out_karaoke_wav), "motor": "FFmpeg Studio Karaoke Filter"}


def crear_y_anexar_pantalla_final_8s(
    video_16_9: Path,
    hero_img: Path,
    tmp_dir: Path,
    dur_s: float = 8.0,
) -> bool:
    """
    Genera una Pantalla Final profesional de 8 segundos (End-Screen YouTube Kids)
    con marcos luminosos exactos para las 2 tarjetas 'Siguiente Video' + botón 'Suscríbete'
    y la anexa suavemente al final de video_youtube_16_9.mp4 sin alterar la sincronía de la canción.
    """
    from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

    video_16_9 = Path(video_16_9)
    if not video_16_9.exists():
        return False

    tmp_dir = Path(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    TW, TH = 1920, 1080

    if hero_img and Path(hero_img).exists():
        bg = Image.open(hero_img).convert("RGB").resize((TW, TH), Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=24))
        bg = ImageEnhance.Brightness(bg).enhance(0.82)
        bg = ImageEnhance.Color(bg).enhance(1.20)
    else:
        bg = Image.new("RGB", (TW, TH), (32, 118, 212))

    ov = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Borde dorado festivo
    d.rounded_rectangle((20, 20, TW - 20, TH - 20), radius=34, outline=(255, 220, 60, 245), width=8)

    f_path = None
    for fn in ("SHOWG.TTF", "COOPBL.TTF", "impact.ttf", "arialbd.ttf"):
        p = Path(rf"C:\Windows\Fonts\{fn}")
        if p.exists():
            f_path = p
            break
    f_tit = ImageFont.truetype(str(f_path), 76) if f_path else ImageFont.load_default()
    f_lbl = ImageFont.truetype(str(f_path), 36) if f_path else ImageFont.load_default()

    tit = "¡SIGUE BAILANDO CON LILO!"
    bb = d.textbbox((0, 0), tit, font=f_tit)
    tw = bb[2] - bb[0]
    tx = (TW - tw) // 2
    d.text((tx + 5, 68), tit, font=f_tit, fill=(10, 24, 56, 220), stroke_width=14, stroke_fill=(10, 24, 56, 220))
    d.text((tx, 62), tit, font=f_tit, fill=(255, 255, 255, 255), stroke_width=12, stroke_fill=(255, 255, 255, 255))
    d.text((tx, 62), tit, font=f_tit, fill=(255, 225, 35, 255), stroke_width=4, stroke_fill=(220, 60, 0, 255))

    # 2 Marcos exactos de zona segura YouTube End-Screen (Izquierda y Derecha)
    for x1, x2, lbl in ((110, 690, "SIGUIENTE CANCIÓN"), (1230, 1810, "MÁS AVENTURAS")):
        d.rounded_rectangle((x1, 290, x2, 630), radius=28, fill=(12, 28, 60, 145), outline=(255, 225, 60, 250), width=7)
        bb_l = d.textbbox((0, 0), lbl, font=f_lbl)
        d.text(((x1 + x2 - (bb_l[2] - bb_l[0])) // 2, 650), lbl, font=f_lbl, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(12, 28, 60, 255))

    # Círculo central para el botón oficial de Suscripción
    cx, cy, r = TW // 2, 460, 145
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(235, 45, 85, 195), outline=(255, 255, 255, 255), width=8)
    sub_txt = "¡SUSCRÍBETE!"
    bb_s = d.textbbox((0, 0), sub_txt, font=f_lbl)
    d.text((cx - (bb_s[2] - bb_s[0]) // 2, cy + r + 24), sub_txt, font=f_lbl, fill=(255, 235, 60, 255), stroke_width=5, stroke_fill=(12, 28, 60, 255))

    end_jpg = tmp_dir / "end_screen_16_9.jpg"
    Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB").save(end_jpg, "JPEG", quality=94)

    # Renderizar 8 segundos con suave fade-in/fade-out y audio silencioso 48kHz estéreo
    end_ts = tmp_dir / "end_screen_8s.ts"
    main_ts = tmp_dir / "main_song.ts"
    merged_mp4 = tmp_dir / "merged_with_endscreen.mp4"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-t", f"{dur_s:.2f}", "-i", str(end_jpg),
            "-f", "lavfi", "-t", f"{dur_s:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-vf", f"fps=24,fade=t=in:st=0:d=0.45,fade=t=out:st={dur_s - 0.6:.2f}:d=0.6,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
            "-shortest", "-f", "mpegts", str(end_ts),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(video_16_9), "-c", "copy", "-bsf:v", "h264_mp4toannexb", "-f", "mpegts", str(main_ts),
        ],
        check=True,
    )
    concat_p = tmp_dir / "concat_endscreen.txt"
    concat_p.write_text(f"file '{main_ts.as_posix()}'\nfile '{end_ts.as_posix()}'\n", encoding="utf-8")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_p),
            "-c", "copy", "-movflags", "+faststart", str(merged_mp4),
        ],
        check=True,
    )
    if merged_mp4.exists() and merged_mp4.stat().st_size > video_16_9.stat().st_size * 0.8:
        shutil.move(str(merged_mp4), str(video_16_9))
        return True
    return False

"""Editor de Video Infantil Luminoso (Mejora Integral de Edición y Audio de 4 Buses):
- Pantalla completa 16:9 HD luminosa con LUT Pixar-Sunny (sin barras oscuras ni viñetas lúgubres).
- Micro-fundidos cálidos color crema-sol entre escenas y Badges Educativos redondeados PNG (cero cuadros rotos).
- Subtítulos redondeados alegres (amarillo sol / blanco crema con borde azul marino suave).
- Mezcla Maestra de 4 Buses exactos al microsegundo:
  1) Bus Voz Infantil (-14 LUFS)
  2) Bus SFX Cartoon PUNTUAL One-Shot (suena 1 sola vez en el gesto, SIN bucles repetitivos)
  3) Bus Ambiente Soleado suave (pajaritos / brisa)
  4) Música Infantil Continua con ecualización 'Voice-Pocket' (-3.5 dB a 1.85 kHz) + ducking suave."""
import re, shutil, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from . import datos as D, sfx_kids as SFX, progreso as P

LUT_PIXAR_SUNNY = "eq=contrast=1.08:brightness=0.035:saturation=1.28:gamma=1.02,colorbalance=rh=0.04:gh=0.02:bh=-0.02"

PALETA_BADGES = [
    ((255, 196, 36, 242), (18, 52, 96, 255), (255, 255, 255, 255)),   # Amarillo Sol + Azul Marino
    ((58, 178, 255, 242), (255, 255, 255, 255), (255, 230, 80, 255)), # Azul Cielo + Blanco
    ((255, 108, 136, 242),(255, 255, 255, 255), (255, 240, 120, 255)),# Rosa Coral + Blanco
    ((72, 204, 132, 242), (255, 255, 255, 255), (255, 242, 110, 255)),# Verde Menta + Blanco
]


def _run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("FFmpeg falló en montaje infantil:\n" + r.stderr[-1500:])


def _ts(t, sep=","):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}{sep}{int((s % 1) * 1000):03d}"


def _limpiar_ascii_latino(texto):
    """Elimina emojis fuera de BMP para que las fuentes TTF estándar nunca dibujen cuadros vacíos '□'."""
    limpio = re.sub(r"[^\u0020-\u024F\u2010-\u203A¡¿·…]", "", str(texto or ""))
    return re.sub(r"\s+", " ", limpio).strip()


def _crear_badge_educativo_png(texto_raw, dst_png, color_idx=0):
    texto = _limpiar_ascii_latino(texto_raw).upper()
    if not texto:
        return False
    bg_col, txt_col, star_col = PALETA_BADGES[color_idx % len(PALETA_BADGES)]
    f_path = Path(r"C:\Windows\Fonts\trebucbd.ttf")
    if not f_path.exists():
        f_path = Path(r"C:\Windows\Fonts\arialbd.ttf")
    font = ImageFont.truetype(str(f_path), 30) if f_path.exists() else ImageFont.load_default()

    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    bb = dd.textbbox((0, 0), texto, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]

    W = tw + 92
    H = 66
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Sombra suave
    d.rounded_rectangle((4, 6, W - 2, H - 1), radius=30, fill=(10, 25, 48, 95))
    # Pastilla principal redondeada con borde blanco luminoso
    d.rounded_rectangle((2, 2, W - 5, H - 5), radius=30, fill=bg_col, outline=(255, 255, 255, 250), width=4)
    # Círculo con estrella alegre a la izquierda
    d.ellipse((14, 13, 52, 51), fill=(255, 255, 255, 65))
    cx, cy = 33, 32
    pts = [(cx, cy - 13), (cx + 4, cy - 4), (cx + 13, cy - 4), (cx + 6, cy + 2),
           (cx + 9, cy + 12), (cx, cy + 6), (cx - 9, cy + 12), (cx - 6, cy + 2),
           (cx - 13, cy - 4), (cx - 4, cy - 4)]
    d.polygon(pts, fill=star_col)
    d.text((62, (H - th) // 2 - 5), texto, font=font, fill=txt_col)
    im.save(dst_png, "PNG")
    return True


def _partir_subtitulo_kids(texto, max_c=38):
    texto = " ".join(str(texto or "").split())
    if len(texto) <= max_c:
        return [texto]
    lineas = textwrap.wrap(texto, width=max_c, break_long_words=False, break_on_hyphens=False)
    if len(lineas) <= 2:
        return lineas
    return [lineas[0], " ".join(lineas[1:])]


def _duracion(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return float((r.stdout or "").strip())
    except Exception:
        return 0.0


def montar(n):
    n = int(n)
    g = D.guion(n)
    if not g:
        raise ValueError("No hay guion para montar.")
    total_pasos = len(g["planos"]) + 3
    P.iniciar(f"Edición Infantil Luminosa ep{n:03d}", total_pasos, "Preparando mezcla de 4 buses y gráficos educativos…")

    try:
        SFX.asegurar_libreria_kids(usar_nube=False)
        cfg = D.config()
        W, H, FPS = int(cfg["ancho"]), int(cfg["alto"]), int(cfg["fps"])
        quemar_subs = cfg.get("subtitulos_quemados", True)
        mostrar_badges = cfg.get("badges_educativos", True)

        base = D.SALIDA / D.epid(n)
        clips, audio, tmp = base / "clips", base / "audio", base / "tmp"
        for p in (clips, audio, tmp):
            p.mkdir(parents=True, exist_ok=True)

        treb = Path(r"C:\Windows\Fonts\trebucbd.ttf")
        arial_bd = Path(r"C:\Windows\Fonts\arialbd.ttf")
        f_elegida = treb if treb.exists() else arial_bd
        if f_elegida.exists():
            shutil.copy(f_elegida, tmp / "kfont.ttf")

        tim = D.rjson(audio / "timings.json", {})
        t = 0.0
        srt, vtt = [], ["WEBVTT\n"]
        lv, lvoz, lone, lamb = [], [], [], []
        reales, lipsync_usados, badges_usados = 0, 0, 0

        for idx, s in enumerate(g["planos"], 1):
            sid = int(s["id"])
            desc = (s.get("escena_es") or s.get("prompt", ""))[:52]
            P.avanzar(idx, f"Editando escena {sid:02d}/{len(g['planos']):02d}: {desc}…")

            tm = tim.get(str(sid))
            n_fr = max(int(FPS * 2), int(round(max(float(s.get("dur", 4.8)), (tm["dur"] + 0.45) if tm else 0.0) * FPS)))
            dur = n_fr / float(FPS)
            n_samples = int(round(n_fr * 48000.0 / float(FPS)))

            clip_ls = clips / f"shot_{sid:02d}_ls.mp4"
            clip_raw = clips / f"shot_{sid:02d}.mp4"
            clip = clip_ls if (tm and clip_ls.exists() and clip_ls.stat().st_size > 15000) else clip_raw
            if clip == clip_ls and clip.exists():
                lipsync_usados += 1

            seg_v = f"segv_{sid:02d}.mp4"
            seg_voz = f"segvoz_{sid:02d}.wav"
            seg_one = f"segone_{sid:02d}.wav"
            seg_amb = f"segamb_{sid:02d}.wav"

            # 1) Tarjetas de título alegres superiores (0.05s - 2.95s) para no tapar los subtítulos inferiores
            tit_vf = ""
            tit_clean = _limpiar_ascii_latino(s.get("titulo_pantalla", ""))
            sub_clean = _limpiar_ascii_latino(s.get("subtitulo_pantalla", ""))
            if tit_clean:
                fin_tit = min(dur - 0.10, 2.95)
                D.wtext(tmp / f"ktit_{sid:02d}.txt", tit_clean)
                tit_vf += (f",drawbox=x=0:y=24:w={W}:h=126:color=0x163a66@0.78:t=fill:enable='between(t,0.05,{fin_tit:.2f})',"
                           f"drawtext=fontfile=kfont.ttf:textfile=ktit_{sid:02d}.txt:expansion=none:"
                           f"fontcolor=0xffe047:fontsize=40:borderw=4:bordercolor=0x0d2340:"
                           f"x=(w-text_w)/2:y=42:enable='between(t,0.05,{fin_tit:.2f})'")
                if sub_clean:
                    D.wtext(tmp / f"ksub_{sid:02d}.txt", sub_clean)
                    tit_vf += (f",drawtext=fontfile=kfont.ttf:textfile=ksub_{sid:02d}.txt:expansion=none:"
                               f"fontcolor=0xffffff:fontsize=25:borderw=3:bordercolor=0x0d2340:"
                               f"x=(w-text_w)/2:y=96:enable='between(t,0.05,{fin_tit:.2f})'")

            # 2) Subtítulos amigables estilo infantil en el 100% de escenas habladas
            sub_vf = ""
            if tm and quemar_subs:
                lineas_sub = [x for x in _partir_subtitulo_kids(_limpiar_ascii_latino(tm["texto"]), max_c=38) if x]
                fin_sub = min(dur - 0.06, tm["dur"] + 0.28)
                y_base = H - (96 if len(lineas_sub) == 2 else 58)
                for li, ltxt in enumerate(lineas_sub):
                    sf = f"ksubl_{sid:02d}_{li}.txt"
                    D.wtext(tmp / sf, ltxt)
                    sub_vf += (f",drawtext=fontfile=kfont.ttf:textfile={sf}:expansion=none:"
                               f"fontcolor=0xfffdf5:fontsize=31:borderw=4:bordercolor=0x102a4c@0.95:"
                               f"shadowx=2:shadowy=3:shadowcolor=0x0a192f@0.75:"
                               f"x=(w-text_w)/2:y={y_base + li * 38}:enable='between(t,0.08,{fin_sub:.2f})'")

            # 3) Badge Educativo PNG redondeado (esquina superior izquierda)
            badge_png = tmp / f"badge_{sid:02d}.png"
            tiene_badge = False
            if mostrar_badges and s.get("badge") and not tit_clean:
                tiene_badge = _crear_badge_educativo_png(s["badge"], badge_png, color_idx=idx)
                if tiene_badge:
                    badges_usados += 1

            # Micro-fundido cálido color crema-sol entre escenas (evita cortes bruscos sin desfasar audio)
            warm_fade = f",fade=t=in:st=0:d=0.12:color=0xfff9eb,fade=t=out:st={max(0.15, dur - 0.12):.2f}:d=0.12:color=0xfff9eb"
            base_scale = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"

            if clip.exists():
                reales += 1
                cdur = max(0.5, _duracion(clip))
                in_loop = []
                if clip == clip_ls or cdur >= dur - 0.08:
                    pad_stop = max(3.0, dur - cdur + 1.0)
                    v_core = f"[0:v]{base_scale},fps={FPS},tpad=stop_duration={pad_stop:.2f}:stop_mode=clone,{LUT_PIXAR_SUNNY}{tit_vf}{sub_vf}{warm_fade}"
                elif dur / cdur <= 1.45:
                    fac = (dur + 0.08) / cdur
                    v_core = f"[0:v]setpts={fac:.4f}*PTS,{base_scale},fps={FPS},tpad=stop_duration=1.0:stop_mode=clone,{LUT_PIXAR_SUNNY}{tit_vf}{sub_vf}{warm_fade}"
                else:
                    # Bucle continuo hacia adelante (CERO reversa ping-pong antinatural)
                    in_loop = ["-stream_loop", "-1"]
                    v_core = f"[0:v]setpts=1.10*PTS,{base_scale},fps={FPS},{LUT_PIXAR_SUNNY}{tit_vf}{sub_vf}{warm_fade}"

                if tiene_badge:
                    fc = f"{v_core}[vb];[vb][1:v]overlay=34:28:enable='between(t,0.16,{max(0.3, dur - 0.18):.2f})',format=yuv420p[v]"
                    _run(["ffmpeg", "-y", "-loglevel", "error", *in_loop, "-i", str(clip), "-i", badge_png.name,
                          "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n_fr),
                          "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", seg_v], tmp)
                else:
                    fc = f"{v_core},format=yuv420p[v]"
                    _run(["ffmpeg", "-y", "-loglevel", "error", *in_loop, "-i", str(clip),
                          "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n_fr),
                          "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", seg_v], tmp)
            else:
                # Tarjeta storyboard infantil soleada de respaldo si aún no se renderizaron los videos IA
                D.wtext(tmp / f"kdesc_{sid:02d}.txt", "\n".join(textwrap.wrap(_limpiar_ascii_latino(desc), 46)))
                vf = (f"drawtext=fontfile=kfont.ttf:textfile=kdesc_{sid:02d}.txt:expansion=none:"
                      f"fontcolor=0x163a66:fontsize=32:x=(w-text_w)/2:y=(h-text_h)/2{tit_vf}{sub_vf},format=yuv420p")
                _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0xfff3d1:s={W}x{H}:r={FPS}",
                      "-frames:v", str(n_fr), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", seg_v], tmp)

            # 4) BUS 1: VOZ INFANTIL (muestras 48 kHz exactas = n_fr fotogramas -> CERO deriva acumulada)
            if tm and (audio / tm["archivo"]).exists():
                af_voz = (f"dynaudnorm=f=150:g=7:p=0.92,aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,"
                          f"adelay=100|100,apad,asetpts=N/SR/TB,atrim=end_sample={n_samples},"
                          f"afade=t=in:d=0.025,afade=t=out:st={max(0.05, dur - 0.06):.3f}:d=0.06")
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio / tm["archivo"]),
                      "-af", af_voz, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_voz], tmp)
            else:
                _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                      "-af", f"asetpts=N/SR/TB,atrim=end_sample={n_samples}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_voz], tmp)

            # 5) BUS 2: SFX CARTOON PUNTUAL ONE-SHOT (suena UNA sola vez a los 120ms del gesto, SIN stream_loop)
            oneshot = SFX.resolver_oneshot(s.get("sfx"), ep_num=n, shot_id=sid)
            if oneshot and oneshot.exists():
                af_one = (f"aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,volume=0.44,"
                          f"adelay=120|120,apad,asetpts=N/SR/TB,atrim=end_sample={n_samples},"
                          f"afade=t=out:st={max(0.15, dur - 0.12):.3f}:d=0.12")
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(oneshot),
                      "-af", af_one, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_one], tmp)
            else:
                _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                      "-af", f"asetpts=N/SR/TB,atrim=end_sample={n_samples}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_one], tmp)

            # 6) BUS 3: AMBIENTE SOLEADO SUAVE (pajaritos / parque / arroyo a volumen sutil 0.18)
            amb_f = SFX.resolver_ambiente(s.get("amb", "pajaritos"))
            if amb_f and amb_f.exists():
                af_amb = (f"aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,volume=0.18,"
                          f"apad,asetpts=N/SR/TB,atrim=end_sample={n_samples}")
                _run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(amb_f),
                      "-af", af_amb, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_amb], tmp)
            else:
                _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                      "-af", f"asetpts=N/SR/TB,atrim=end_sample={n_samples}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_amb], tmp)

            if tm:
                txt_srt = "\n".join(_partir_subtitulo_kids(tm["texto"], max_c=38))
                fin_s = min(t + dur - 0.05, t + tm["dur"] + 0.25)
                srt.append(f"{len(srt) + 1}\n{_ts(t + 0.08, ',')} --> {_ts(fin_s, ',')}\n{txt_srt}\n")
                vtt.append(f"{_ts(t + 0.08, '.')} --> {_ts(fin_s, '.')}\n{txt_srt}\n")

            lv.append(f"file '{seg_v}'")
            lvoz.append(f"file '{seg_voz}'")
            lone.append(f"file '{seg_one}'")
            lamb.append(f"file '{seg_amb}'")
            t += dur

        P.avanzar(len(g["planos"]) + 1, "Uniendo los 4 buses sincronizados al microsegundo…")
        D.wtext(tmp / "lv.txt", "\n".join(lv))
        D.wtext(tmp / "lvoz.txt", "\n".join(lvoz))
        D.wtext(tmp / "lone.txt", "\n".join(lone))
        D.wtext(tmp / "lamb.txt", "\n".join(lamb))

        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "lv.txt", "-c", "copy", "bus_video.mp4"], tmp)
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "lvoz.txt", "-c", "copy", "bus_voz.wav"], tmp)
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "lone.txt", "-c", "copy", "bus_oneshot.wav"], tmp)
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "lamb.txt", "-c", "copy", "bus_amb.wav"], tmp)

        srt_path = base / f"{D.epid(n)}.srt"
        vtt_path = base / f"{D.epid(n)}.vtt"
        D.wtext(srt_path, "\n".join(srt))
        D.wtext(vtt_path, "\n".join(vtt))
        shutil.copy(srt_path, tmp / "subs.srt")

        P.avanzar(len(g["planos"]) + 2, "Mezclando Voces + SFX Cartoon + Ambiente + Música Alegre con Voice-Pocket EQ…")
        mus = audio / "musica_kids.mp3"
        if not (mus.exists() and mus.stat().st_size > 30000):
            mus = D.ASSETS / "musica" / "tema_alegre.mp3"

        final = base / f"{D.epid(n)}.mp4"
        tmp_final = base / f".{D.epid(n)}.tmp.mp4"
        fade_st = max(1.0, t - 1.2)
        vol_m = max(0.20, min(0.55, float(cfg.get("volumen_musica", 0.36))))

        # Ecualización Voice-Pocket (-3.5 dB a 1850 Hz en la música) para claridad total de las voces infantiles
        fc_master = (
            f"[0:v]fade=t=in:st=0:d=0.35:color=0xfff9eb,fade=t=out:st={fade_st:.2f}:d=1.2:color=0xfff9eb[v];"
            f"[1:a]asplit=2[voz][sc];"
            f"[2:a]volume=1.0[one];"
            f"[3:a]volume=1.0[amb];"
            f"[4:a]aresample=48000,aformat=channel_layouts=stereo,equalizer=f=1850:t=q:w=1.2:g=-3.5,"
            f"volume={vol_m},atrim=0:{t:.2f},afade=t=in:d=0.5,afade=t=out:st={fade_st:.2f}:d=1.2[m];"
            f"[m][sc]sidechaincompress=threshold=0.05:ratio=2.2:attack=80:release=600[md];"
            f"[voz][one][amb][md]amix=inputs=4:duration=first:normalize=0,"
            f"alimiter=limit=0.95,loudnorm=I=-14:TP=-1.2:LRA=9[a]"
        )
        tiene_srt = (tmp / "subs.srt").exists() and (tmp / "subs.srt").stat().st_size > 10
        if tiene_srt:
            _run(["ffmpeg", "-y", "-loglevel", "error",
                  "-i", "bus_video.mp4", "-i", "bus_voz.wav", "-i", "bus_oneshot.wav", "-i", "bus_amb.wav",
                  "-stream_loop", "-1", "-i", str(mus), "-i", "subs.srt",
                  "-filter_complex", fc_master, "-map", "[v]", "-map", "[a]", "-map", "5:s",
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                  "-c:s", "mov_text", "-metadata:s:s:0", "language=spa", "-movflags", "+faststart", str(tmp_final)], tmp)
        else:
            _run(["ffmpeg", "-y", "-loglevel", "error",
                  "-i", "bus_video.mp4", "-i", "bus_voz.wav", "-i", "bus_oneshot.wav", "-i", "bus_amb.wav",
                  "-stream_loop", "-1", "-i", str(mus),
                  "-filter_complex", fc_master, "-map", "[v]", "-map", "[a]",
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                  "-movflags", "+faststart", str(tmp_final)], tmp)
        D.safe_replace(tmp_final, final)

        D.set_estado(n, "listo", f"{reales}/{len(g['planos'])} videos · {badges_usados} badges · 4 buses HD")
        P.terminar(f"Video infantil montado ({round(t, 1)}s · 4 buses de sonido HD)")
        return {
            "archivo": str(final),
            "url": f"/media/{D.epid(n)}/{final.name}",
            "vtt": f"/media/{D.epid(n)}/{vtt_path.name}",
            "duracion": round(t, 1),
            "clips_reales": reales,
            "lipsync_clips": lipsync_usados,
            "badges": badges_usados,
        }
    except Exception as e:
        P.error(str(e))
        raise

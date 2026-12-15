"""Motor de Publicación Oficial YouTube Kids (Cumplimiento COPPA 'Creado para niños' + Principios de Alta Calidad),
3 Miniaturas Infantiles A/B/C (incluyendo Miniatura B 100% visual sin texto para preescolares)
y 3 Shorts Verticales Infantiles Luminosos 9:16 (1080x1920)."""
import re, shutil, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from . import datos as D, sfx_kids as SFX, montaje_kids as MK, progreso as P


def _slug(s):
    s = re.sub(r'[<>:"/\\|?*#%&]+', "", str(s or "")).strip().rstrip(".")
    return re.sub(r"\s+", " ", s) or "Video_Infantil"


def _fuente(candidatos, size):
    fd = Path(r"C:\Windows\Fonts")
    for fn in candidatos:
        if (fd / fn).exists():
            try:
                return ImageFont.truetype(str(fd / fn), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _duracion(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return float((r.stdout or "").strip())
    except Exception:
        return 0.0


def _elegir_3_frames_kids(n, g, base):
    kf_dir = base / "keyframes"
    clips_dir = base / "clips"
    planos = g.get("planos", [])

    def _frame(sid):
        kf = kf_dir / f"kf_{int(sid):02d}.jpg"
        if kf.exists() and kf.stat().st_size > 4000:
            return kf
        cl = clips_dir / f"shot_{int(sid):02d}.mp4"
        if cl.exists():
            tf = base / "tmp" / f"_kth_{int(sid):02d}.jpg"
            tf.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(cl),
                            "-frames:v", "1", "-q:v", "2", str(tf)], capture_output=True)
            if tf.exists():
                return tf
        return None

    # A: Primer plano súper expresivo del protagonista
    ca = sorted([(6 if "close-up" in (s.get("cam", "") + s.get("prompt", "")).lower() else 2) + (4 if "lilo" in (s.get("chars") or []) else 0), int(s["id"])] for s in planos)[::-1]
    # B: Escena colorida de juego / descubrimiento (para miniatura 100% visual preescolar)
    cb = sorted([(5 if s.get("badge") else 1) + (4 if s.get("tipo") in ("DIVERTIDO", "INTERACTIVO") else 0), int(s["id"])] for s in planos)[::-1]
    # C: Escena grupal alegre de amigos (confianza familiar para padres)
    cc = sorted([(len(s.get("chars") or []) * 3) + (4 if s.get("tipo") == "CELEBRACION" else 0), int(s["id"])] for s in planos)[::-1]

    usados, picks = set(), []
    for lst in (ca, cb, cc):
        p = None
        for _, sid in lst:
            if sid not in usados and _frame(sid):
                p = _frame(sid)
                usados.add(sid)
                break
        if not p and planos:
            p = _frame(planos[0]["id"])
        picks.append(p)
    return picks


def _dibujar_estrella(draw, cx, cy, r_ext, r_int, fill, outline=None):
    import math
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        r = r_ext if i % 2 == 0 else r_int
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=fill, outline=outline)


def _recortar_palabras_completas(texto, max_chars=24, max_palabras=4):
    """Recorta en fronteras exactas de palabra para que ninguna miniatura corte una palabra a la mitad."""
    stop_end = {"DE", "LA", "EL", "LOS", "LAS", "Y", "EN", "CON", "POR", "PARA", "UN", "UNA", "A", "AL", "DEL"}
    palabras = [w for w in str(texto or "").upper().split() if w]
    elegidas = []
    for w in palabras[:max_palabras]:
        cand = (" ".join(elegidas + [w])).strip()
        if len(cand) <= max_chars or not elegidas:
            elegidas.append(w)
        else:
            break
    while len(elegidas) > 1 and elegidas[-1] in stop_end:
        elegidas.pop()
    return " ".join(elegidas) or str(texto or "")[:max_chars]


def _fuente_ajustada(candidatos, texto, max_px, size_ini=72, size_min=38):
    dummy = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    for sz in range(size_ini, size_min - 1, -4):
        f = _fuente(candidatos, sz)
        bb = dummy.textbbox((0, 0), texto, font=f)
        if (bb[2] - bb[0]) <= max_px:
            return f
    return _fuente(candidatos, size_min)


def generar_miniaturas_kids(n, out_dir):
    """Crea 3 Miniaturas Infantiles Luminosas 1280x720 HD (<2 MB):
    A) Expresiva con texto corto grande alegre sin palabras cortadas (Padres + Niños)
    B) 100% Visual SIN TEXTO con estrellas brillantes (especial bebés y preescolares de 1-4 años en YouTube Kids)
    C) Tarjeta Cuento Educativo estilo Disney+/Bluey."""
    n = int(n)
    base = D.SALIDA / D.epid(n)
    g = D.guion(n) or {"planos": []}
    info = D.episodio(n)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    frames = _elegir_3_frames_kids(n, g, base)
    f_med = _fuente(["trebucbd.ttf", "arialbd.ttf"], 42)
    f_pill = _fuente(["trebucbd.ttf", "arialbd.ttf"], 26)

    tit_base = MK._limpiar_ascii_latino(g.get("titulo") or info.get("titulo") or "AVENTURA MAGICA").upper()
    val_base = MK._limpiar_ascii_latino(g.get("valor_principal") or tit_base).upper()
    gancho_corto = _recortar_palabras_completas(val_base, max_chars=24, max_palabras=3)
    tit_tarjeta = _recortar_palabras_completas(tit_base, max_chars=32, max_palabras=6)
    f_huge = _fuente_ajustada(["ariblk.ttf", "trebucbd.ttf", "arialbd.ttf"], gancho_corto, max_px=1180, size_ini=72, size_min=46)
    f_tit_c = _fuente_ajustada(["trebucbd.ttf", "arialbd.ttf"], tit_tarjeta, max_px=1180, size_ini=44, size_min=32)

    variantes = [
        ("Miniatura_A_Principal_Alegre.jpg", frames[0], "texto_alegre"),
        ("Miniatura_B_Preescolar_Sin_Texto.jpg", frames[1], "visual_pura"),
        ("Miniatura_C_Cuento_Familiar.jpg", frames[2], "cuento_padres"),
    ]
    rutas = []

    for fname, src, modo in variantes:
        if src and Path(src).exists():
            im = Image.open(src).convert("RGB")
            iw, ih = im.size
            esc = max(1280 / iw, 720 / ih)
            im = im.resize((int(iw * esc), int(ih * esc)), Image.Resampling.LANCZOS)
            x0 = (im.width - 1280) // 2
            y0 = max(0, int((im.height - 720) * 0.35))
            im = im.crop((x0, y0, x0 + 1280, y0 + 720))
            # Colores alegres, luminosos y saludables (sin sombras negras oscuras)
            im = ImageEnhance.Brightness(im).enhance(1.06)
            im = ImageEnhance.Color(im).enhance(1.22)
            im = ImageEnhance.Contrast(im).enhance(1.10)
            im = im.filter(ImageFilter.UnsharpMask(radius=1.5, percent=110, threshold=3)).convert("RGBA")
        else:
            im = Image.new("RGBA", (1280, 720), (110, 205, 255, 255))

        ov = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Marco redondeado alegre color amarillo sol + blanco
        d.rectangle((0, 0, 1279, 719), outline=(255, 214, 46, 255), width=12)
        d.rectangle((12, 12, 1267, 707), outline=(255, 255, 255, 210), width=4)
        _dibujar_estrella(d, 1205, 68, 34, 15, (255, 224, 58, 250), (255, 255, 255, 255))
        _dibujar_estrella(d, 1142, 112, 20, 9, (255, 135, 162, 245))

        if modo == "texto_alegre":
            # Degradado inferior azul cielo profundo suave (nunca negro lúgubre)
            for y in range(440, 708):
                a = int(185 * (((y - 440) / 268) ** 1.4))
                d.line([(12, y), (1267, y)], fill=(16, 62, 122, a))
            d.rounded_rectangle((36, 32, 395, 86), radius=24, fill=(255, 112, 67, 245), outline=(255, 255, 255, 255), width=4)
            d.text((58, 43), f"CUENTO INFANTIL · #{n:02d}", font=f_pill, fill=(255, 255, 255, 255))
            im = Image.alpha_composite(im, ov)
            d2 = ImageDraw.Draw(im)
            d2.text((44, 578), gancho_corto, font=f_huge, fill=(255, 232, 64, 255),
                    stroke_width=10, stroke_fill=(14, 48, 96, 255))
        elif modo == "visual_pura":
            # 100% visual sin texto para bebés/preescolares que hacen clic en rostros expresivos y estrellas
            _dibujar_estrella(d, 74, 72, 38, 17, (255, 224, 58, 250), (255, 255, 255, 255))
            _dibujar_estrella(d, 134, 114, 22, 10, (78, 205, 255, 245))
            im = Image.alpha_composite(im, ov)
        else:
            for y in range(460, 708):
                a = int(190 * (((y - 460) / 248) ** 1.4))
                d.line([(12, y), (1267, y)], fill=(22, 54, 104, a))
            d.rounded_rectangle((36, 32, 430, 86), radius=24, fill=(46, 178, 118, 245), outline=(255, 255, 255, 255), width=4)
            d.text((58, 43), f"APRENDE JUGANDO · {info.get('edad_objetivo', '2-6 AÑOS').upper()}", font=f_pill, fill=(255, 255, 255, 255))
            im = Image.alpha_composite(im, ov)
            d2 = ImageDraw.Draw(im)
            d2.text((46, 535), "LILO Y SU PANDILLA", font=f_med, fill=(255, 226, 70, 255), stroke_width=7, stroke_fill=(14, 42, 84, 255))
            d2.text((46, 594), tit_tarjeta,
                    font=f_tit_c, fill=(255, 255, 255, 255), stroke_width=7, stroke_fill=(14, 42, 84, 255))

        dst = out_dir / fname
        im.convert("RGB").save(dst, "JPEG", quality=93, optimize=True)
        rutas.append(dst)

    if rutas:
        shutil.copy2(rutas[0], base / f"{D.epid(n)}_thumb.jpg")
        shutil.copy2(rutas[0], base / "miniatura.jpg")
    return rutas


def generar_shorts_kids(n, out_shorts_dir, regenerar=False):
    """Crea 3 Shorts verticales luminosos 9:16 (1080x1920) sin repetir escenas, con marco alegre azul cielo/sol."""
    n = int(n)
    FPS = 24
    SW, SH = 1080, 1920
    VW, VH, VY = 1080, 1320, 260
    base = D.SALIDA / D.epid(n)
    clips_dir, audio_dir = base / "clips", base / "audio"
    tim = D.rjson(audio_dir / "timings.json", {})
    g = D.guion(n)
    if not g:
        return []

    out_shorts_dir = Path(out_shorts_dir)
    out_shorts_dir.mkdir(parents=True, exist_ok=True)
    tmp = base / "tmp_shorts"
    tmp.mkdir(parents=True, exist_ok=True)

    treb = Path(r"C:\Windows\Fonts\trebucbd.ttf")
    arial_bd = Path(r"C:\Windows\Fonts\arialbd.ttf")
    shutil.copy(treb if treb.exists() else arial_bd, tmp / "ksfont.ttf")

    planos = [s for s in g.get("planos", []) if (clips_dir / f"shot_{int(s['id']):02d}.mp4").exists()]
    if len(planos) < 3:
        return []

    tercio = max(1, len(planos) // 3)
    bloques = [
        ("SHORT_01_Inicio_Mágico.mp4", "DESCUBRE CON LILO", planos[:tercio]),
        ("SHORT_02_Momento_Divertido.mp4", "JUEGA Y APRENDE", planos[tercio:tercio * 2]),
        ("SHORT_03_Gran_Enseñanza.mp4", "CANTEMOS JUNTOS", planos[tercio * 2:]),
    ]

    mus = audio_dir / "musica_kids.mp3"
    if not (mus.exists() and mus.stat().st_size > 30000):
        mus = D.ASSETS / "musica" / "tema_alegre.mp3"

    creados = []
    tit_ep = MK._limpiar_ascii_latino(g.get("titulo") or f"Episodio {n}")

    for idx_s, (fname, hook, sub_planos) in enumerate(bloques, 1):
        if not sub_planos:
            continue
        out_mp4 = out_shorts_dir / fname
        if not regenerar and out_mp4.exists() and out_mp4.stat().st_size > 200000:
            creados.append({"archivo": fname, "ruta": str(out_mp4), "duracion": round(_duracion(out_mp4), 1),
                            "titulo_yt": f"{tit_ep} ({hook.title()}) | Cuento Infantil #Shorts"})
            continue

        P.log(f"📱 Renderizando Short Infantil {idx_s}/3 (9:16 luminoso): {fname}…")
        D.wtext(tmp / f"kh1_{idx_s}.txt", "LILO Y LA PANDILLA ARCOIRIS")
        D.wtext(tmp / f"kh2_{idx_s}.txt", hook)

        lv, lvoz, lone = [], [], []
        t_sh = 0.0
        for s in sub_planos:
            sid = int(s["id"])
            tm = tim.get(str(sid))
            n_fr = max(48, int(round(max(float(s.get("dur", 4.8)), (tm["dur"] + 0.40) if tm else 0.0) * FPS)))
            dur = n_fr / float(FPS)
            n_samples = int(round(n_fr * 48000.0 / float(FPS)))
            clip_ls = clips_dir / f"shot_{sid:02d}_ls.mp4"
            clip = clip_ls if (tm and clip_ls.exists() and clip_ls.stat().st_size > 15000) else (clips_dir / f"shot_{sid:02d}.mp4")
            cdur = max(0.5, _duracion(clip))

            sv = f"ks{idx_s}_v_{sid:02d}.mp4"
            svoz = f"ks{idx_s}_voz_{sid:02d}.wav"
            sone = f"ks{idx_s}_one_{sid:02d}.wav"

            sub_vf = ""
            if tm:
                lineas = textwrap.wrap(MK._limpiar_ascii_latino(tm["texto"]), width=24)[:3]
                fin_sub = min(dur - 0.06, tm["dur"] + 0.25)
                y0 = 1350 - (len(lineas) - 1) * 48
                for li, lt in enumerate(lineas):
                    sfn = f"ks{idx_s}_sub_{sid:02d}_{li}.txt"
                    D.wtext(tmp / sfn, lt)
                    sub_vf += (f",drawtext=fontfile=ksfont.ttf:textfile={sfn}:expansion=none:"
                               f"fontcolor=0xfffdf5:fontsize=41:borderw=5:bordercolor=0x10325c:"
                               f"x=(w-text_w)/2:y={y0 + li * 50}:enable='between(t,0.08,{fin_sub:.2f})'")

            in_loop = []
            if clip == clip_ls or cdur >= dur - 0.08:
                pad_stop = max(3.0, dur - cdur + 1.0)
                prep = f"[0:v]fps={FPS},tpad=stop_duration={pad_stop:.2f}:stop_mode=clone"
            elif dur / cdur <= 1.45:
                fac = (dur + 0.08) / cdur
                prep = f"[0:v]setpts={fac:.4f}*PTS,fps={FPS},tpad=stop_duration=1.0:stop_mode=clone"
            else:
                # Bucle hacia adelante fluido (CERO efecto reversa antinatural)
                in_loop = ["-stream_loop", "-1"]
                prep = f"[0:v]setpts=1.10*PTS,fps={FPS}"

            fc_v = (
                f"{prep},split=2[bg0][fg0];"
                f"[bg0]scale={SW}:{SH}:force_original_aspect_ratio=increase,crop={SW}:{SH},boxblur=24:3,eq=brightness=0.05:saturation=1.2[bg];"
                f"[fg0]scale={VW}:{VH}:force_original_aspect_ratio=increase,crop={VW}:{VH},{MK.LUT_PIXAR_SUNNY}[fg];"
                f"[bg][fg]overlay=0:{VY},"
                f"drawbox=x=0:y=0:w={SW}:h={VY}:color=0x195696@0.65:t=fill,"
                f"drawbox=x=0:y={VY - 6}:w={SW}:h=6:color=0xffdc3c:t=fill,"
                f"drawbox=x=0:y={VY + VH}:w={SW}:h=6:color=0xffdc3c:t=fill,"
                f"drawtext=fontfile=ksfont.ttf:textfile=kh1_{idx_s}.txt:expansion=none:fontcolor=0xffe44d:fontsize=36:borderw=4:bordercolor=0x0d2847:x=(w-text_w)/2:y=128,"
                f"drawtext=fontfile=ksfont.ttf:textfile=kh2_{idx_s}.txt:expansion=none:fontcolor=0xffffff:fontsize=27:borderw=3:bordercolor=0x0d2847:x=(w-text_w)/2:y=184"
                f"{sub_vf},setsar=1,format=yuv420p[v]"
            )
            MK._run(["ffmpeg", "-y", "-loglevel", "error", *in_loop, "-i", str(clip), "-filter_complex", fc_v, "-map", "[v]",
                     "-frames:v", str(n_fr), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", sv], tmp)

            if tm and (audio_dir / tm["archivo"]).exists():
                af_v = (
                    f"dynaudnorm=f=150:g=7:p=0.92,aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"adelay=100|100,apad,asetpts=N/SR/TB,atrim=end_sample={n_samples},"
                    f"afade=t=in:d=0.025,afade=t=out:st={max(0.05, dur - 0.06):.3f}:d=0.06"
                )
                MK._run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_dir / tm["archivo"]), "-af", af_v, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", svoz], tmp)
            else:
                MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-af", f"asetpts=N/SR/TB,atrim=end_sample={n_samples}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", svoz], tmp)

            oneshot = SFX.resolver_oneshot(s.get("sfx"), ep_num=n, shot_id=sid)
            if oneshot and oneshot.exists():
                af_o = (
                    f"aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,volume=0.42,"
                    f"adelay=120|120,apad,asetpts=N/SR/TB,atrim=end_sample={n_samples},"
                    f"afade=t=out:st={max(0.15, dur - 0.12):.3f}:d=0.12"
                )
                MK._run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(oneshot), "-af", af_o, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", sone], tmp)
            else:
                MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-af", f"asetpts=N/SR/TB,atrim=end_sample={n_samples}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", sone], tmp)

            lv.append(f"file '{sv}'")
            lvoz.append(f"file '{svoz}'")
            lone.append(f"file '{sone}'")
            t_sh += dur

        D.wtext(tmp / f"klv_{idx_s}.txt", "\n".join(lv))
        D.wtext(tmp / f"klvoz_{idx_s}.txt", "\n".join(lvoz))
        D.wtext(tmp / f"klone_{idx_s}.txt", "\n".join(lone))
        MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"klv_{idx_s}.txt", "-c", "copy", f"kbv_{idx_s}.mp4"], tmp)
        MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"klvoz_{idx_s}.txt", "-c", "copy", f"kbvoz_{idx_s}.wav"], tmp)
        MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"klone_{idx_s}.txt", "-c", "copy", f"kbone_{idx_s}.wav"], tmp)

        fst = max(0.6, t_sh - 0.8)
        fc_m = (
            f"[0:v]fade=t=in:st=0:d=0.2:color=0xfff9eb,fade=t=out:st={fst:.2f}:d=0.8:color=0xfff9eb[v];"
            f"[1:a]asplit=2[voz][sc];[2:a]volume=1.0[one];"
            f"[3:a]aresample=48000,aformat=channel_layouts=stereo,equalizer=f=1850:t=q:w=1.2:g=-3.5,volume=0.38,"
            f"atrim=0:{t_sh:.2f},afade=t=in:d=0.3,afade=t=out:st={fst:.2f}:d=0.8[m];"
            f"[m][sc]sidechaincompress=threshold=0.05:ratio=2.2:attack=80:release=550[md];"
            f"[voz][one][md]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95,loudnorm=I=-14:TP=-1.2:LRA=9[a]"
        )
        tmp_f = out_mp4.with_suffix(".tmp.mp4")
        MK._run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"kbv_{idx_s}.mp4", "-i", f"kbvoz_{idx_s}.wav", "-i", f"kbone_{idx_s}.wav",
                 "-stream_loop", "-1", "-i", str(mus), "-filter_complex", fc_m, "-map", "[v]", "-map", "[a]",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp_f)], tmp)
        D.safe_replace(tmp_f, out_mp4)
        creados.append({"archivo": fname, "ruta": str(out_mp4), "duracion": round(t_sh, 1),
                        "titulo_yt": f"{tit_ep} ({hook.title()}) | Cuento Educativo Infantil #Shorts"})
    return creados


def empaquetar_kit_youtube_kids(n, pack_dir, mp4_origen, regenerar_shorts=False):
    """Entrega la carpeta lista para subir a YouTube Kids (COPPA 100% seguro, SEO para padres, 3 miniaturas A/B/C y 3 Shorts)."""
    n = int(n)
    base = D.SALIDA / D.epid(n)
    g = D.guion(n) or {}
    info = D.episodio(n)
    tit = g.get("titulo") or info.get("titulo") or f"Aventura {n}"
    valor = g.get("valor_principal") or info.get("trama") or "Valores, amistad y aprendizaje temprano"
    edad = g.get("edad_objetivo") or info.get("edad_objetivo") or "2 a 6 años"
    slug = f"KIDS_{n:03d} - {_slug(tit)}"

    pack_dir = Path(pack_dir)
    d_vid = pack_dir / "01_VIDEO_PRINCIPAL_YOUTUBE_KIDS"
    d_min = pack_dir / "02_MINIATURAS_INFANTILES_AB_TEST"
    d_txt = pack_dir / "03_TEXTOS_Y_GUIA_COPPA_YOUTUBE_KIDS"
    d_sho = pack_dir / "04_SHORTS_INFANTILES_9x16"
    for d in (d_vid, d_min, d_txt, d_sho):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(mp4_origen, d_vid / f"{slug}.mp4")
    srt = base / f"{D.epid(n)}.srt"
    if srt.exists():
        shutil.copy2(srt, d_vid / f"{slug} - Subtitulos_ES.srt")

    miniaturas = generar_miniaturas_kids(n, d_min)
    shorts = generar_shorts_kids(n, d_sho, regenerar=regenerar_shorts)
    dur_total = _duracion(mp4_origen)

    titulo_yt = f"{tit} | Cuento Infantil Educativo en Español para Niños ({edad}) · Zuku y su Pandilla"[:100]
    titulo_alt = f"Aprende Jugando: {tit} | Dibujos Animados Educativos para Niños y Preescolar"[:100]

    descripcion = f"""🌈 «{tit}» — Cuento infantil educativo y dibujos animados en español para niños de {edad}.
📚 ¿QUÉ APRENDEN LOS NIÑOS EN ESTE EPISODIO?: {valor}.
Junto a Zuku el Dinobebé, Bumba la Elefantita, Kiki el Monito, Lula la Koala y el sabio Profe Tortu, los más pequeños aprenden valores positivos, hábitos saludables, vocabulario, colores y números en un entorno 100% tranquilo, luminoso y seguro para el desarrollo infantil.

👨‍👩‍👧 INFORMACIÓN PEDAGÓGICA PARA PADRES Y EDUCADORES (Principios de Alta Calidad YouTube Kids):
• Edad recomendada: Preescolar e Infantil ({edad}).
• Objetivo socioemocional y cognitivo: {valor}.
• Ritmo saludable: Colores armoniosos sin sobreestimulación, vocabulario claro en español neutro, pausas interactivas para estimular el habla y música acústica alegre.
• Duración del episodio: {int(dur_total // 60)}:{int(dur_total % 60):02d}

⏱️ MOMENTOS DEL EPISODIO:
00:00 Bienvenida al Isla Melodía
00:20 El descubrimiento de Zuku
00:55 Aprendemos juntos con el Profe Tortu
01:25 ¡Jugamos y celebramos en equipo!

🎬 Producción original infantil «Zuku y la Pandilla Arcoíris» (Episodio #{n:02d}), creada con guion pedagógico original, voces actuadas en español, música infantil original y animación asistida por IA.

#CuentosInfantiles #VideosParaNiños #DibujosAnimados #EducacionInfantil #Preescolar"""

    tags = ", ".join([
        "cuentos infantiles en español", "videos para niños", "dibujos animados educativos",
        "videos educativos preescolar", "aprender a compartir niños", "canciones y cuentos infantiles",
        "videos para bebes y niños", "valores para niños", "lilo y la pandilla arcoiris",
        "cuentos para niños de 2 a 6 años", "animacion infantil 3d español"
    ])[:475]

    D.wtext(d_txt / "1_TITULO_Y_DESCRIPCION_YOUTUBE_KIDS.txt",
            f"=== TÍTULO PRINCIPAL (SEO PADRES + YOUTUBE KIDS) ===\n{titulo_yt}\n\n"
            f"=== TÍTULO ALTERNATIVO ===\n{titulo_alt}\n\n"
            f"=== DESCRIPCIÓN PEDAGÓGICA COMPLETA (COPIAR Y PEGAR) ===\n{descripcion}\n\n"
            f"=== ETIQUETAS / TAGS ({len(tags)}/500 chars) ===\n{tags}\n")

    guia_coppa = f"""========================================================================
GUÍA OFICIAL ANTI-BLOQUEO PARA SUBIR VIDEOS INFANTILES A YOUTUBE (COPPA + YOUTUBE KIDS)
========================================================================

¡MUY IMPORTANTE! Las reglas de YouTube para videos de niños son DISTINTAS a las de adultos.
Sigue exactamente estas respuestas para cumplir la ley COPPA y entrar en la app YOUTUBE KIDS:

1. TÍTULO Y DESCRIPCIÓN:
   -> Copia y pega desde "1_TITULO_Y_DESCRIPCION_YOUTUBE_KIDS.txt".
   -> Las 3 primeras líneas incluyen el rango de edad ({edad}) y el objetivo educativo para que el clasificador automático de YouTube Kids lo recomiende a familias y escuelas.

2. MINIATURA (PRUEBA A/B/C):
   -> Sube las 3 miniaturas de "02_MINIATURAS_INFANTILES_AB_TEST":
      • Miniatura_A_Principal_Alegre.jpg (con gancho corto para padres y niños)
      • Miniatura_B_Preescolar_Sin_Texto.jpg (100% visual sin letras: ¡los niños de 1 a 4 años no leen y hacen muchísimo clic en esta!)
      • Miniatura_C_Cuento_Familiar.jpg (estilo tarjeta Disney+/Bluey)

3. AUDIENCIA (LEY COPPA — OBLIGATORIO EN CONTENIDO INFANTIL):
   -> Pregunta: "¿Este video está creado para niños?"
      MARCAR OBLIGATORIAMENTE: [X] "SÍ, está creado para niños"
   (Nota: Al marcar "Sí", YouTube desactiva automáticamente los comentarios y la campanita por ley de privacidad infantil, ¡eso es normal y correcto! A cambio, protege tu canal al 100% contra multas/bloqueos y habilita que el video entre al motor de recomendación de YouTube Kids, donde los niños repiten sus videos favoritos muchas veces).

4. CONTENIDO ALTERADO O SINTÉTICO:
   -> En animación infantil caricaturesca 3D/2D claramente fantástica (zorritos y conejitos que hablan), YouTube indica que solo es obligatorio marcar "Sí" cuando una persona o evento real parece fotorrealista; sin embargo, puedes marcar [X] "No" (por ser dibujos animados estilizados no realistas) o [X] "Sí" si prefieres máxima transparencia. Además ya incluimos la nota transparente al final de la descripción.

5. CATEGORÍA RECOMENDADA:
   -> Selecciona: "Educación" (Education) o "Cine y animación" (Film & Animation). "Educación" refuerza los Principios de Alta Calidad de YouTube Kids.

6. IDIOMA Y SUBTÍTULOS:
   -> Idioma del video: Español.
   -> En "Elementos del video -> Subtítulos", sube el archivo .SRT de la carpeta 01 (permite traducción automática a inglés/portugués para multiplicar vistas globales).

7. LOS 3 SHORTS VERTICALES (CARPETA 04_SHORTS_INFANTILES_9x16):
   -> Al subir cada Short, marca también [X] "Sí, está creado para niños" y vincula en "VIDEO RELACIONADO" este episodio completo.
"""
    D.wtext(d_txt / "2_GUIA_PASO_A_PASO_YOUTUBE_KIDS_COPPA.txt", guia_coppa)

    sh_txt = "\n\n".join(
        f"SHORT #{i}: {s['archivo']} ({s['duracion']}s)\nTítulo: {s['titulo_yt']}\nVideo relacionado: {titulo_yt}"
        for i, s in enumerate(shorts, 1)
    )
    D.wtext(d_sho / "3_TITULOS_DE_LOS_SHORTS_INFANTILES.txt", sh_txt)

    # Copias para vista previa en el Panel Web
    wt, ws = base / "thumbs", base / "shorts"
    wt.mkdir(parents=True, exist_ok=True)
    ws.mkdir(parents=True, exist_ok=True)
    for m in miniaturas:
        shutil.copy2(m, wt / m.name)
    for s in shorts:
        shutil.copy2(s["ruta"], ws / s["archivo"])

    D.wtext(base / f"{D.epid(n)}_youtube.md", f"# Kit YouTube Kids — {tit}\n\n**Título:** `{titulo_yt}`\n\n```text\n{descripcion}\n```")
    return {"miniaturas": [m.name for m in miniaturas], "shorts": shorts, "carpeta_kit": str(pack_dir)}

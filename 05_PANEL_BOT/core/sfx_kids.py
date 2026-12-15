"""Diseño Sonoro Infantil Mejorado (2 Capas + Música Continua):
1) Música alegre continua sin cortes de bucle con ACE-Step (canciones/instrumental hasta 240s) + Stable Audio 3 (hasta 240s) + TangoFlux.
2) Efectos Cartoon PUNTUALES (One-Shot: boing, magia, xilófono, risa, pop, aplausos, animalitos) que suenan UNA vez en el momento justo, sin bucles repetitivos.
3) Capa separada de Ambiente Soleado Suave (pajaritos, parque, arroyo)."""
import copy, hashlib, shutil, subprocess
from pathlib import Path
from . import datos as D, hf_pool, progreso as P

SPACE_ACESTEP = "ACE-Step/ACE-Step"
SPACE_STABLE3 = "stabilityai/stable-audio-3"
SPACE_TANGO = "declare-lab/TangoFlux"

# Efectos Cartoon PUNTUALES (One-Shot de 1.5s a 3.0s: NO se repiten en bucle durante el plano)
SFX_ONESHOT_PROMPTS = {
    "magia":    ("magical sparkling fairy wand chime, bright celesta glissando and twinkling stars sound effect, clean cartoon foley", 2.6),
    "boing":    ("cute cartoon bouncy spring boing jump sound effect, playful rubbery bounce, clean foley, no music", 1.8),
    "xilofono": ("cheerful ascending wooden xylophone discovery chime ta-da sound effect, bright kids cartoon", 2.2),
    "risa":     ("happy cute young child joyful giggle laugh sound effect, warm and cheerful, clean audio", 2.2),
    "pop":      ("cute playful soap bubble pop plop cartoon sound effect, crisp and clean", 1.4),
    "aplausos": ("happy small group of kids clapping hands cheering celebration sound effect, warm joyful", 3.2),
    "silbato":  ("cute wooden toy train whistle choo-choo sound effect, cheerful playful kids toy", 2.4),
    "patito":   ("cute friendly little duckling quack quack sound effect, cartoon animal foley", 2.0),
    "perrito":  ("happy cute little puppy friendly woof bark sound effect, clean foley", 2.0),
    "gatito":   ("sweet cute little kitten meow sound effect, clean foley", 2.0),
    "tambor":   ("playful cheerful toy drum roll and cymbal ding cartoon sound effect", 2.2),
}

# Ambientes soleados suaves (12s continuos para fondo delicado)
AMBIENTES_PROMPTS = {
    "pajaritos": "gentle sunny morning meadow ambience with cheerful songbirds chirping softly in distance, peaceful nature, no music",
    "parque":    "gentle sunny breeze rustling leaves in peaceful garden with distant happy birds, calm nature ambience",
    "agua":      "gentle crystal clear brook water bubbling softly in sunny meadow with cheerful birds",
}

# Respaldo local musical y foley polifónico real para CADA UNO de los 11 efectos (cero duplicados)
ONESHOT_LOCAL_SYNTH = {
    "magia":    ("aevalsrc='0.35*sin(2*PI*1046.5*t)*exp(-2.2*t)+0.32*sin(2*PI*1318.5*max(0,t-0.11))*exp(-2.0*max(0,t-0.11))+0.32*sin(2*PI*1568*max(0,t-0.22))*exp(-1.8*max(0,t-0.22))+0.35*sin(2*PI*2093*max(0,t-0.34))*exp(-1.4*max(0,t-0.34))':s=48000:d=2.2", "afade=t=out:st=1.6:d=0.6"),
    "xilofono": ("aevalsrc='0.4*sin(2*PI*523.25*t)*exp(-4*t)+0.4*sin(2*PI*659.25*max(0,t-0.13))*exp(-4*max(0,t-0.13))+0.45*sin(2*PI*783.99*max(0,t-0.26))*exp(-3*max(0,t-0.26))+0.5*sin(2*PI*1046.5*max(0,t-0.40))*exp(-2.2*max(0,t-0.40))':s=48000:d=1.8", "afade=t=out:st=1.3:d=0.5"),
    "boing":    ("aevalsrc='0.55*sin(2*PI*(190+260*t)*t)*exp(-3.2*t)':s=48000:d=1.2", "afade=t=out:st=0.8:d=0.4"),
    "pop":      ("aevalsrc='0.65*sin(2*PI*(320+900*t)*t)*exp(-14*t)':s=48000:d=0.6", "afade=t=out:st=0.35:d=0.25"),
    "silbato":  ("aevalsrc='(0.45*sin(2*PI*587.3*t)+0.35*sin(2*PI*740*t))*(lt(t,0.38)+gt(t,0.52)*lt(t,1.15))':s=48000:d=1.4", "afade=t=in:d=0.04,afade=t=out:st=1.0:d=0.35"),
    "risa":     ("aevalsrc='0.42*sin(2*PI*(620+95*sin(2*PI*8*t))*t)*(gt(sin(2*PI*4.5*t),0))*exp(-1.1*t)':s=48000:d=1.6", "afade=t=in:d=0.02,afade=t=out:st=1.2:d=0.4"),
    "aplausos": ("anoisesrc=c=pink:r=48000:a=0.45:d=2.2", "highpass=f=750,lowpass=f=4800,tremolo=f=9.5:d=0.82,afade=t=in:d=0.06,afade=t=out:st=1.5:d=0.7"),
    "patito":   ("aevalsrc='(0.45*sin(2*PI*(340-90*mod(t,0.42))*t)+0.32*sin(2*PI*3*(340-90*mod(t,0.42))*t))*(lt(t,0.28)+gt(t,0.42)*lt(t,0.72))':s=48000:d=1.1", "highpass=f=300,afade=t=out:st=0.8:d=0.3"),
    "perrito":  ("aevalsrc='(0.50*sin(2*PI*(270-120*mod(t,0.45))*t)+0.25*sin(2*PI*2*(270-120*mod(t,0.45))*t))*(lt(t,0.22)+gt(t,0.45)*lt(t,0.68))':s=48000:d=1.1", "afade=t=out:st=0.8:d=0.3"),
    "gatito":   ("aevalsrc='(0.42*sin(2*PI*(640+140*sin(PI*t/0.9))*t)+0.22*sin(2*PI*2*(640+140*sin(PI*t/0.9))*t))*exp(-1.5*t)':s=48000:d=1.2", "afade=t=in:d=0.05,afade=t=out:st=0.85:d=0.35"),
    "tambor":   ("aevalsrc='0.48*sin(2*PI*145*t)*abs(sin(2*PI*14*t))*lt(t,0.85)+0.45*sin(2*PI*1318.5*max(0,t-0.85))*exp(-3.0*max(0,t-0.85))*gt(t,0.85)':s=48000:d=1.9", "afade=t=out:st=1.4:d=0.5"),
}


def _extraer_ruta(res):
    if res is None:
        return ""
    if isinstance(res, (list, tuple)):
        for it in res:
            r = _extraer_ruta(it)
            if r:
                return r
        return ""
    if isinstance(res, dict):
        for k in ("path", "audio", "video", "url", "name"):
            if res.get(k):
                r = _extraer_ruta(res[k])
                if r:
                    return r
        return ""
    return str(res).strip()


def _duracion_audio(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        return float((r.stdout or "").strip())
    except Exception:
        return 0.0


def normalizar_audio(src, dst, lufs=-16.0, dur_max=None):
    tmp = Path(dst).with_suffix(".norm.mp3")
    dur_in = _duracion_audio(src)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    if dur_max:
        cmd += ["-t", f"{float(dur_max):.2f}"]
    # Para one-shots cortos (< 3.0s), EBU R128 loudnorm no tiene ventana de 3s y falla o satura;
    # aplicamos dynaudnorm + limitador limpio para one-shots breves y loudnorm para pistas >= 3.0s.
    eff_dur = min(dur_in, float(dur_max)) if (dur_max and dur_in > 0) else dur_in
    if 0 < eff_dur < 3.0:
        af = "aresample=48000,aformat=channel_layouts=stereo,dynaudnorm=f=75:g=5:p=0.88,alimiter=limit=0.92"
    else:
        af = f"aresample=48000,aformat=channel_layouts=stereo,loudnorm=I={lufs}:TP=-1.5:LRA=9"
    r = subprocess.run(cmd + ["-af", af, "-c:a", "libmp3lame", "-b:a", "192k", str(tmp)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Error al normalizar audio: {r.stderr[-250:]}")
    D.safe_replace(tmp, dst)


def _sintetizar_musica_alegre_local(dst_mp3, dur_s=90):
    """Sintetiza una melodía infantil real en Do Mayor con timbre de marimba/celesta si no hubiera red."""
    notas = [523.25, 659.25, 783.99, 880.00, 783.99, 659.25, 587.33, 523.25,
             587.33, 659.25, 783.99, 659.25, 587.33, 523.25, 440.00, 523.25]
    paso = 0.45
    partes_expr = []
    for i, f in enumerate(notas):
        t0 = i * paso
        partes_expr.append(f"0.32*sin(2*PI*{f}*mod(t,7.2))*gt(mod(t,7.2),{t0:.2f})*lt(mod(t,7.2),{t0+paso:.2f})*exp(-3.5*(mod(t,7.2)-{t0:.2f}))")
    armonia = "0.14*sin(2*PI*261.63*t)+0.11*sin(2*PI*329.63*t)+0.10*sin(2*PI*392.00*t)"
    expr = "+".join(partes_expr) + "+" + armonia
    tmp = Path(dst_mp3).with_suffix(".raw.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={int(dur_s)}",
         "-af", f"afade=t=in:d=0.8,afade=t=out:st={max(1, dur_s - 1.5):.1f}:d=1.5", "-c:a", "libmp3lame", "-b:a", "192k", str(tmp)],
        check=True
    )
    normalizar_audio(tmp, dst_mp3, lufs=-16.0)
    tmp.unlink(missing_ok=True)


def asegurar_libreria_kids(usar_nube=True, forzar_nube=False):
    """Prepara los efectos Cartoon One-Shot, los ambientes soleados y el tema alegre base."""
    sfx_dir = D.ASSETS / "sfx"
    amb_dir = D.ASSETS / "ambientes"
    mus_dir = D.ASSETS / "musica"
    for d in (sfx_dir, amb_dir, mus_dir):
        d.mkdir(parents=True, exist_ok=True)

    manifest_f = sfx_dir / "sfx_manifest.json"
    raw_manifest = D.rjson(manifest_f)
    manifest = copy.deepcopy(raw_manifest) if isinstance(raw_manifest, dict) else {"version": 0, "fuentes": {}}
    orig_manifest = copy.deepcopy(manifest)
    if manifest.get("version", 0) < 2:
        # Limpiar los 6 efectos que en v1 compartían síntesis de xilófono si no eran de nube
        for old_k in ("risa", "aplausos", "patito", "perrito", "gatito", "tambor"):
            if manifest.get("fuentes", {}).get(old_k) != "nube":
                (sfx_dir / f"{old_k}.mp3").unlink(missing_ok=True)
        manifest["version"] = 2

    creados = []
    # 1) Efectos Cartoon One-Shot
    for nombre, (pr, dur_fx) in SFX_ONESHOT_PROMPTS.items():
        dst = sfx_dir / f"{nombre}.mp3"
        ya_es_nube = manifest.get("fuentes", {}).get(nombre) == "nube"
        if dst.exists() and dst.stat().st_size > 4000 and (not forzar_nube or ya_es_nube):
            continue
        ok_nube = False
        if usar_nube:
            try:
                res, _ = hf_pool.ejecutar_zerogpu(
                    SPACE_STABLE3,
                    lambda c, p=pr, d=dur_fx: c.predict(
                        variant_key="small-sfx", prompt=p, duration=round(d + 0.6, 1),
                        steps=8, cfg_scale=1.0, sampler_type="pingpong", seed=42, api_name="/infer"
                    ),
                    max_intentos=2,
                )
                raw = Path(_extraer_ruta(res))
                if raw.exists():
                    normalizar_audio(raw, dst, lufs=-15.0, dur_max=dur_fx)
                    manifest.setdefault("fuentes", {})[nombre] = "nube"
                    creados.append(f"sfx/{dst.name} (StableAudio3)")
                    ok_nube = True
            except Exception:
                pass
            if not ok_nube:
                try:
                    res, _ = hf_pool.ejecutar_zerogpu(
                        SPACE_TANGO,
                        lambda c, p=pr, d=dur_fx: c.predict(prompt=p, steps=22, guidance=4.5, duration=max(3.0, d), api_name="/predict"),
                        max_intentos=2,
                    )
                    raw = Path(_extraer_ruta(res))
                    if raw.exists():
                        normalizar_audio(raw, dst, lufs=-15.0, dur_max=dur_fx)
                        manifest.setdefault("fuentes", {})[nombre] = "nube"
                        creados.append(f"sfx/{dst.name} (TangoFlux)")
                        ok_nube = True
                except Exception:
                    pass
        if not ok_nube and not (dst.exists() and dst.stat().st_size > 4000):
            src_e, af_e = ONESHOT_LOCAL_SYNTH.get(nombre, ONESHOT_LOCAL_SYNTH["xilofono"])
            tmp_r = sfx_dir / f"_{nombre}_r.mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", src_e,
                            "-af", af_e, "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_r)], check=True)
            normalizar_audio(tmp_r, dst, lufs=-15.0)
            tmp_r.unlink(missing_ok=True)
            manifest.setdefault("fuentes", {})[nombre] = "local_v2"
            creados.append(f"sfx/{dst.name} (local_v2)")

    if manifest != orig_manifest or raw_manifest is None:
        D.wjson(manifest_f, manifest)

    # 2) Ambientes soleados suaves
    for nombre, pr in AMBIENTES_PROMPTS.items():
        dst = amb_dir / f"{nombre}.mp3"
        if dst.exists() and dst.stat().st_size > 15000:
            continue
        ok_amb = False
        if usar_nube:
            try:
                res, _ = hf_pool.ejecutar_zerogpu(
                    SPACE_TANGO,
                    lambda c, p=pr: c.predict(prompt=p, steps=24, guidance=4.2, duration=12, api_name="/predict"),
                    max_intentos=2,
                )
                raw = Path(_extraer_ruta(res))
                if raw.exists():
                    normalizar_audio(raw, dst, lufs=-20.0)
                    ok_amb = True
            except Exception:
                pass
        if not ok_amb:
            tmp_a = amb_dir / f"_{nombre}_a.mp3"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:a=0.15:d=12",
                 "-af", "highpass=f=900,lowpass=f=3800,tremolo=f=3.2:d=0.45", "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_a)],
                check=True
            )
            normalizar_audio(tmp_a, dst, lufs=-22.0)
            tmp_a.unlink(missing_ok=True)

    # 3) Tema alegre maestro
    tema = mus_dir / "tema_alegre.mp3"
    if not (tema.exists() and tema.stat().st_size > 50000):
        _sintetizar_musica_alegre_local(tema, dur_s=90)
    return {"creados": creados}


def generar_musica_episodio_kids(n, dur_objetivo=110.0, regenerar=False):
    """Compone una pista musical infantil alegre y CONTINUA (sin costuras de bucle) para todo el episodio
    usando ACE-Step (canciones/instrumental largo) o Stable Audio 3 (hasta 240s de una sola pieza)."""
    base = D.SALIDA / D.epid(n)
    audio_dir = base / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    out_mus = audio_dir / "musica_kids.mp3"
    if not regenerar and out_mus.exists() and out_mus.stat().st_size > 80000:
        return out_mus

    g = D.guion(n) or {}
    ped = D.pedagogia()
    fmt = g.get("formato", "cuento_valores")
    pr_mus = g.get("musica_prompt") or ped["formatos"].get(fmt, {}).get(
        "musica_prompt",
        "cheerful children animated series music, ukulele, marimba, xylophone, pizzicato strings, 108 BPM, sunny major key"
    )
    letra = str(g.get("cancion_letra") or "").strip()
    dur_gen = round(min(210.0, max(65.0, float(dur_objetivo) + 8.0)), 1)

    # Motor 1: ACE-Step ZeroGPU (ideal tanto para canción cantada en español como instrumental alegre continuo de hasta 210s)
    try:
        P.log(f"🎵 Componiendo música infantil continua ({round(dur_gen)}s) con ACE-Step IA…")
        lyrics_in = letra if (fmt == "aventura_musical" and letra) else "[instrumental]"
        res, tok_lbl = hf_pool.ejecutar_zerogpu(
            SPACE_ACESTEP,
            lambda cli: cli.predict(
                audio_duration=dur_gen,
                prompt=pr_mus,
                lyrics=lyrics_in,
                infer_step=35,
                guidance_scale=12.0,
                scheduler_type="euler",
                cfg_type="apg",
                omega_scale=10.0,
                manual_seeds=str(1000 + int(n)),
                guidance_interval=0.5,
                guidance_interval_decay=0.0,
                min_guidance_scale=3.0,
                use_erg_tag=True,
                use_erg_lyric=bool(letra),
                use_erg_diffusion=True,
                oss_steps="",
                guidance_scale_text=0.0,
                guidance_scale_lyric=0.0,
                audio2audio_enable=False,
                ref_audio_strength=0.5,
                ref_audio_input=None,
                lora_name_or_path="none",
                api_name="/__call__",
            ),
            max_intentos=3,
            on_rotate=lambda m: P.log(f"🔄 ACE-Step {m}"),
        )
        raw_m = Path(_extraer_ruta(res))
        if raw_m.exists() and raw_m.stat().st_size > 25000:
            normalizar_audio(raw_m, out_mus, lufs=-16.0)
            P.log(f"🎶 Música infantil continua creada con éxito [{tok_lbl}]")
            return out_mus
    except Exception as e1:
        P.log(f"ℹ️ ACE-Step ocupado ({str(e1)[:55]}), probando Stable Audio 3…")

    # Motor 2: Stable Audio 3 ZeroGPU (hasta 240s continuos en 8 pasos)
    try:
        res, tok_lbl = hf_pool.ejecutar_zerogpu(
            SPACE_STABLE3,
            lambda cli: cli.predict(
                variant_key="medium",
                prompt=f"{pr_mus}, clean cheerful instrumental children music, no dark sounds",
                duration=dur_gen,
                steps=8,
                cfg_scale=1.0,
                sampler_type="pingpong",
                seed=1000 + int(n),
                api_name="/infer",
            ),
            max_intentos=3,
            on_rotate=lambda m: P.log(f"🔄 StableAudio3 {m}"),
        )
        raw_m = Path(_extraer_ruta(res))
        if raw_m.exists() and raw_m.stat().st_size > 25000:
            normalizar_audio(raw_m, out_mus, lufs=-16.0)
            P.log(f"🎶 Música infantil continua creada con Stable Audio 3 [{tok_lbl}]")
            return out_mus
    except Exception as e2:
        P.log(f"ℹ️ Stable Audio 3 ocupado ({str(e2)[:55]}), componiendo melodía local de marimba…")

    _sintetizar_musica_alegre_local(out_mus, dur_s=dur_gen)
    return out_mus


def generar_musica_short_kids(out_wav, musica_prompt="", dur_objetivo=52.0, usar_ia=True):
    """Genera pista musical infantil alegre para un Short 9:16 usando ACE-Step / Stable Audio 3 (o tema_alegre de respaldo)."""
    out_wav = Path(out_wav)
    if out_wav.exists() and out_wav.stat().st_size > 40000:
        return out_wav
    pr_mus = (musica_prompt or "cheerful upbeat children party pop cartoon background music, bright ukulele, marimba, xylophone, handclaps, 126 BPM, sunny major key").strip()
    dur_gen = round(min(62.0, max(42.0, float(dur_objetivo) + 4.0)), 1)
    tmp_mp3 = out_wav.with_suffix(".gen.mp3")
    seed_dyn = 2000 + (int(hashlib.md5(f"{out_wav.parent.name}|{pr_mus}".encode("utf-8")).hexdigest()[:6], 16) % 80000)

    if usar_ia:
        try:
            res, _ = hf_pool.ejecutar_zerogpu(
                SPACE_ACESTEP,
                lambda cli: cli.predict(
                    audio_duration=dur_gen, prompt=pr_mus, lyrics="[instrumental]",
                    infer_step=28, guidance_scale=11.5, scheduler_type="euler", cfg_type="apg",
                    omega_scale=10.0, manual_seeds=str(seed_dyn), guidance_interval=0.5,
                    guidance_interval_decay=0.0, min_guidance_scale=3.0, use_erg_tag=True,
                    use_erg_lyric=False, use_erg_diffusion=True, oss_steps="",
                    guidance_scale_text=0.0, guidance_scale_lyric=0.0, audio2audio_enable=False,
                    ref_audio_strength=0.5, ref_audio_input=None, lora_name_or_path="none",
                    api_name="/__call__",
                ),
                max_intentos=2,
            )
            raw_m_s = _extraer_ruta(res)
            raw_m = Path(raw_m_s) if raw_m_s else None
            if raw_m and raw_m.exists() and raw_m.stat().st_size > 20000:
                normalizar_audio(raw_m, tmp_mp3, lufs=-16.0)
        except Exception:
            pass

        if not tmp_mp3.exists():
            try:
                res, _ = hf_pool.ejecutar_zerogpu(
                    SPACE_STABLE3,
                    lambda cli: cli.predict(
                        variant_key="medium",
                        prompt=f"{pr_mus}, clean cheerful instrumental children music, no dark sounds",
                        duration=dur_gen, steps=8, cfg_scale=1.0, sampler_type="pingpong", seed=seed_dyn, api_name="/infer",
                    ),
                    max_intentos=2,
                )
                raw_m_s = _extraer_ruta(res)
                raw_m = Path(raw_m_s) if raw_m_s else None
                if raw_m and raw_m.exists() and raw_m.stat().st_size > 20000:
                    normalizar_audio(raw_m, tmp_mp3, lufs=-16.0)
            except Exception:
                pass

    if not tmp_mp3.exists():
        asegurar_libreria_kids(usar_nube=False)
        tmp_mp3 = D.ASSETS / "musica" / "tema_alegre.mp3"

    tmp_wav = out_wav.with_suffix(".tmp.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_mp3), "-ar", "48000", "-ac", "2", str(tmp_wav)], check=True)
    D.safe_replace(tmp_wav, out_wav)
    if tmp_mp3.name.endswith(".gen.mp3"):
        tmp_mp3.unlink(missing_ok=True)
    return out_wav


def resolver_oneshot(sfx_key, ep_num=None, shot_id=None):
    if ep_num is not None and shot_id is not None:
        custom = D.SALIDA / D.epid(ep_num) / "sfx_shots" / f"sfx_{int(shot_id):02d}.mp3"
        if custom.exists() and custom.stat().st_size > 5000:
            return custom
    low = str(sfx_key or "").strip().lower()
    if not low or low in ("none", "ninguno", "sin_sfx", "off", "no"):
        return None
    sfx_dir = D.ASSETS / "sfx"
    # 1. Comprobación directa exacta por nombre de archivo
    exacto = sfx_dir / f"{low}.mp3"
    if exacto.exists():
        return exacto
    # 2. Búsqueda por coincidencia en archivos existentes de la carpeta sfx
    for f in sfx_dir.glob("*.mp3"):
        stem = f.stem.lower()
        if stem and (low == stem or low in stem or stem in low):
            return f
    # 3. Mapeo en claves de prompts
    for k in SFX_ONESHOT_PROMPTS:
        if k in low and (sfx_dir / f"{k}.mp3").exists():
            return sfx_dir / f"{k}.mp3"
    return (sfx_dir / "magia.mp3") if (sfx_dir / "magia.mp3").exists() else None


def resolver_ambiente(amb_key):
    low = str(amb_key or "pajaritos").lower()
    amb_dir = D.ASSETS / "ambientes"
    for k in AMBIENTES_PROMPTS:
        if k in low and (amb_dir / f"{k}.mp3").exists():
            return amb_dir / f"{k}.mp3"
    return (amb_dir / "pajaritos.mp3") if (amb_dir / "pajaritos.mp3").exists() else None

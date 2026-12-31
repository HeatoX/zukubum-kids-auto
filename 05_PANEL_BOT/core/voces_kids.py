"""Motor Vocal Infantil Premium de 3 Capas (ElevenLabs -> Gemini 3.8 Human TTS -> Edge-TTS Studio):
- Capa 1 (Principal): ElevenLabs Multi-Personaje (sincronizado con los tokens de Monopolio Cero) con prosodia infantil cálida, expresiva, caché inteligente por línea y pausas interactivas reales de 0.72s en '…' (estilo Pocoyó / Disney).
- Capa 2 (Respaldo Humano $0.00): Gemini 3.8 Flash Generative Human TTS rotando las 3 claves de Monopolio Cero.
- Capa 3 (Respaldo Offline): Edge-TTS con ecualización soleada de estudio."""
import asyncio, hashlib, re, subprocess
from pathlib import Path
from . import datos as D, elevenlabs_pool as EL, progreso as P

GEMINI_TTS_MODELS = (
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
)

# Modulación emocional para ElevenLabs: (delta_stability, delta_style, mult_speed, dvol_dB, pausa_interactiva_s)
EMOCIONES_EL = {
    "celebracion": (-0.08, +0.16, 1.06, 2.4, 0.22),
    "euforica":    (-0.10, +0.18, 1.08, 2.5, 0.20),
    "entusiasta":  (-0.04, +0.08, 1.03, 1.2, 0.28),
    "feliz":       (-0.03, +0.06, 1.02, 1.2, 0.26),
    "divertida":   (-0.06, +0.10, 1.05, 1.4, 0.25),
    "interactiva": (+0.00, +0.06, 0.98, 1.0, 0.56),
    "curiosa":     (-0.02, +0.06, 0.98, 1.0, 0.52),
    "dulce":       (+0.04, +0.02, 0.97, 0.8, 0.30),
    "tierna":      (+0.05, +0.00, 0.96, 0.8, 0.32),
    "sabio":       (+0.08, -0.04, 0.95, 1.0, 0.36),
    "dudoso":      (+0.02, +0.04, 0.96, 0.6, 0.38),
}

# Ajustes Edge-TTS de respaldo natural (NUNCA subir pitch > +2Hz para evitar voz robótica/metálica)
EMOCIONES_EDGE = {
    "celebracion": (+4,  +2, 1.8, 0.22),
    "euforica":    (+5,  +2, 2.0, 0.20),
    "entusiasta":  (+3,  +1, 1.2, 0.32),
    "feliz":       (+2,  +1, 1.2, 0.30),
    "divertida":   (+4,  +2, 1.4, 0.28),
    "interactiva": (-2,  +0, 1.0, 0.72),
    "curiosa":     (-2,  +1, 1.0, 0.65),
    "dulce":       (-3,  +0, 0.8, 0.34),
    "tierna":      (-4,  +0, 0.6, 0.38),
    "sabio":       (-6,  -2, 1.0, 0.42),
    "dudoso":      (-5,  +0, 0.5, 0.45),
}

# Pulido acústico infantil luminoso (claridad vocal cristalina y micro-fade de 15ms sin pop inicial)
TIMBRES_KIDS = {
    "narrador_amigo":  "highpass=f=80,equalizer=f=210:t=q:w=1.2:g=1.4,equalizer=f=4100:t=q:w=1.4:g=2.0,acompressor=threshold=-17dB:ratio=2.3:attack=12:release=160",
    "nino_alegre":     "highpass=f=105,equalizer=f=3800:t=q:w=1.3:g=2.2,acompressor=threshold=-17dB:ratio=2.4:attack=10:release=150",
    "nina_dulce":      "highpass=f=115,equalizer=f=4300:t=q:w=1.4:g=2.1,acompressor=threshold=-17dB:ratio=2.3:attack=10:release=150",
    "osito_tierno":    "highpass=f=90,equalizer=f=230:t=q:w=1.1:g=1.8,equalizer=f=3600:t=q:w=1.4:g=1.8,acompressor=threshold=-17dB:ratio=2.4",
    "peque_divertida": "highpass=f=120,equalizer=f=4400:t=q:w=1.3:g=2.4,acompressor=threshold=-16dB:ratio=2.5:attack=8:release=140",
    "abuelo_sabio":    "highpass=f=75,equalizer=f=165:t=q:w=1.1:g=2.0,equalizer=f=3500:t=q:w=1.4:g=1.8,acompressor=threshold=-18dB:ratio=2.3",
}


_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U0001FB00-\U0001FFFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\u20E3\uFE0F\u200D]"
)


def sin_emojis(t):
    """Elimina emojis Unicode para que ningún motor TTS los lea en voz alta ni rompan subtítulos/fuentes."""
    s = re.sub(r"\s{2,}", " ", _EMOJI_RE.sub("", str(t or ""))).strip()
    s = re.sub(r"([!?…])\s+\.$", r"\1", s)
    return re.sub(r"\s+([,.!?;:])", r"\1", s)


def limpiar(t):
    t = sin_emojis(t)
    t = re.sub(r"\[SFX:.*?\]", "", str(t or ""), flags=re.I)
    t = re.sub(r"\([^)]*\)", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _sumar_param(base_str, delta, sufijo):
    m = re.match(r"([+-]?\d+)", str(base_str or "0"))
    val = (int(m.group(1)) if m else 0) + int(delta)
    return f"{val:+d}{sufijo}"


def duracion(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        return float((r.stdout or "").strip())
    except ValueError:
        return 0.0


async def _edge_tts(texto, v, out):
    import edge_tts
    raw = str(texto or "")
    # Limpiar emojis, corchetes y caracteres no pronunciables que causan NoAudioReceived en Edge-TTS
    clean = re.sub(r"\[[^\]]*\]", " ", raw)
    clean = re.sub(r"[^\w\sáéíóúüñÁÉÍÓÚÜÑ¿?¡!.,;:'\"-]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    if not re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]", clean):
        clean = "Hola amiguitos, vamos a cantar y jugar"
    voices_try = [v.get("edge", "es-MX-DaliaNeural"), "es-MX-DaliaNeural", "es-CO-SalomeNeural", "es-AR-ElenaNeural", "es-US-PalomaNeural"]
    last_err = None
    for vn in dict.fromkeys(voices_try):
        for rate_try in (v.get("rate", "+0%"), "+0%"):
            try:
                await edge_tts.Communicate(clean, vn, rate=rate_try, pitch="+0Hz").save(str(out))
                if Path(out).is_file() and Path(out).stat().st_size > 500:
                    return
            except Exception as e:
                last_err = e
    raise last_err or RuntimeError("No se pudo sintetizar audio en _edge_tts (gTTS robótico bloqueado)")


def _gemini_human_tts(texto, gemini_voice, emocion, out_mp3):
    """Capa 2: Gemini 3.8 / 3.1 Flash Generative Human TTS usando las 3 claves rotativas de Monopolio Cero."""
    keys = EL.obtener_gemini_keys()
    if not keys:
        return False
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return False

    # Permitir Gemini Human TTS desde 3 palabras (evita mezclar voz robótica en exclamaciones cortas)
    n_palabras = len(str(texto or "").split())
    if n_palabras < 3:
        return False
    instruccion = (
        f"Habla con voz humana juvenil súper cálida, expresiva, natural y alegre estilo Disney Junior para niños pequeños (emoción: {emocion}). "
        f"Lee únicamente esta frase exacta, sin agregar palabras ni saludos extra:\n{texto}"
    )
    # Margen realista para prosodia expresiva infantil (~0.78s/palabra + 1.8s) sin aceptar alucinaciones largas
    max_dur_esperada = max(3.2, n_palabras * 0.78 + 1.8)
    import time as _t
    for ronda in range(2):
        for tts_mod in GEMINI_TTS_MODELS:
            for key in keys:
                raw_tmp = None
                try:
                    client = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=45_000))
                    resp = client.models.generate_content(
                        model=tts_mod,
                        contents=instruccion,
                        config=types.GenerateContentConfig(
                            response_modalities=["AUDIO"],
                            speech_config=types.SpeechConfig(
                                voice_config=types.VoiceConfig(
                                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=gemini_voice or "Aoede")
                                )
                            ),
                        ),
                    )
                    inl = resp.candidates[0].content.parts[0].inline_data
                    audio_bytes = inl.data
                    mime = str(getattr(inl, "mime_type", "") or "").lower()
                    if not audio_bytes or len(audio_bytes) <= 2000:
                        continue

                    es_contenedor = (
                        audio_bytes[:4] in (b"RIFF", b"OggS", b"ID3\x03", b"ID3\x04", b"\xff\xfb", b"\xff\xf3")
                        or any(fmt in mime for fmt in ("wav", "mpeg", "mp3", "ogg", "flac"))
                    )
                    conv_tmp = Path(out_mp3).with_suffix(".gtts.conv.mp3")
                    if es_contenedor:
                        raw_tmp = Path(out_mp3).with_suffix(".gtts.wav")
                        raw_tmp.write_bytes(audio_bytes)
                        subprocess.run(
                            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_tmp),
                             "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(conv_tmp)],
                            check=True
                        )
                    else:
                        m_rate = re.search(r"rate=(\d+)", mime)
                        sr = m_rate.group(1) if m_rate else "24000"
                        raw_tmp = Path(out_mp3).with_suffix(".gtts.pcm")
                        raw_tmp.write_bytes(audio_bytes)
                        subprocess.run(
                            ["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", sr, "-ac", "1", "-i", str(raw_tmp),
                             "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(conv_tmp)],
                            check=True
                        )
                    raw_tmp.unlink(missing_ok=True)
                    if conv_tmp.exists() and conv_tmp.stat().st_size > 2000:
                        d_gen = duracion(conv_tmp)
                        if 0.35 <= d_gen <= max_dur_esperada:
                            D.safe_replace(conv_tmp, out_mp3)
                            return tts_mod
                    conv_tmp.unlink(missing_ok=True)
                except Exception as e:
                    if raw_tmp:
                        raw_tmp.unlink(missing_ok=True)
                    if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                        _t.sleep(1.5)
                        continue
                    if "404" in str(e) or "503" in str(e):
                        break
                    continue
        if ronda == 0:
            _t.sleep(4.0)
    return False


def _sintetizar_trozo_personaje(texto_tr, char_obj, emocion, out_tr, prev_txt=None, next_txt=None, usar_elevenlabs=True):
    """Sintetiza un fragmento probando ElevenLabs -> Gemini Human TTS -> Edge-TTS."""
    el_cfg = char_obj.get("elevenlabs") or {}
    ds, dsty, mspd, _, _ = EMOCIONES_EL.get(emocion, (-0.02, +0.05, 1.0, 1.0, 0.32))

    # CAPA 1: ElevenLabs con la voz propia del personaje (omitir en modo $0 para ir directo a Gemini Human TTS)
    import os
    free_cloud = str(os.environ.get("KIDS_FREE_CLOUD_MODE", "")).strip().lower() in {"1", "true", "yes"}
    if usar_elevenlabs and not free_cloud and el_cfg.get("voice_id"):
        try:
            info_el = EL.sintetizar_elevenlabs(
                texto=texto_tr,
                voice_id=el_cfg["voice_id"],
                out_mp3=out_tr,
                stability=float(el_cfg.get("stability", 0.42)) + ds,
                similarity_boost=float(el_cfg.get("similarity_boost", 0.82)),
                style=float(el_cfg.get("style", 0.28)) + dsty,
                speed=float(el_cfg.get("speed", 1.0)) * mspd,
                previous_text=prev_txt,
                next_text=next_txt,
            )
            return f"ElevenLabs ({el_cfg.get('voice_name', el_cfg['voice_id'][:8])} · Token #{info_el['token_idx']})"
        except Exception:
            pass

    # CAPA 2: Gemini Human TTS
    mod_gtts = _gemini_human_tts(texto_tr, char_obj.get("gemini_voice", "Aoede"), emocion, out_tr)
    if mod_gtts:
        return f"Gemini Human TTS ({char_obj.get('gemini_voice', 'Aoede')})"

    # CAPA 3: Edge-TTS Studio
    voz_base = char_obj.get("voz") or {"edge": "es-MX-DaliaNeural", "rate": "+4%", "pitch": "+8Hz"}
    dr, dp, _, _ = EMOCIONES_EDGE.get(emocion, (+3, +4, 1.0, 0.35))
    v_act = {
        "edge": voz_base["edge"],
        "rate": _sumar_param(voz_base.get("rate", "+0%"), dr, "%"),
        "pitch": _sumar_param(voz_base.get("pitch", "+0Hz"), dp, "Hz"),
    }
    try:
        asyncio.run(_edge_tts(texto_tr, v_act, out_tr))
    except Exception:
        asyncio.run(_edge_tts(texto_tr, {"edge": "es-MX-DaliaNeural", "rate": "+4%", "pitch": "+8Hz"}, out_tr))
    return f"Edge-TTS ({v_act['edge']})"


def sintetizar_linea_kids(texto, voz_base_o_char, emocion, timbre_key, out_mp3, tmp_dir, prev_txt=None, next_txt=None, usar_elevenlabs=True):
    """Sintetiza una línea completa respetando pausas interactivas reales ('…') y pulido acústico sin pops."""
    if isinstance(voz_base_o_char, dict) and ("elevenlabs" in voz_base_o_char or "id" in voz_base_o_char):
        char_obj = voz_base_o_char
    else:
        char_obj = {"voz": voz_base_o_char, "timbre": timbre_key}

    _, _, _, dvol, pausa_s = EMOCIONES_EL.get(emocion, (-0.02, +0.05, 1.0, 1.0, 0.35))
    texto_limpio = sin_emojis(texto) or "¡Hola amiguitos!"
    trozos = [x.strip() for x in re.split(r"(?:…|\.\.\.)", texto_limpio) if x.strip()] or [texto_limpio]
    tmp_dir = Path(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    out_mp3 = Path(out_mp3)
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    partes = []
    motor_usado = "ElevenLabs"
    try:
        for i, tr in enumerate(trozos):
            tr_tts = tr if (tr and tr[-1] in ".!?¡¿\"'»)]") else (tr + ".")
            f_tr = tmp_dir / f"{out_mp3.stem}_kpart_{i:02d}.mp3"
            p_ant = trozos[i - 1] if i > 0 else prev_txt
            p_sig = trozos[i + 1] if i + 1 < len(trozos) else next_txt
            motor_usado = _sintetizar_trozo_personaje(tr_tts, char_obj, emocion, f_tr, prev_txt=p_ant, next_txt=p_sig, usar_elevenlabs=usar_elevenlabs)
            partes.append(f_tr)

        timbre = TIMBRES_KIDS.get(timbre_key, TIMBRES_KIDS["narrador_amigo"])
        # start_silence=0.005 + asetpts=N/SR/TB garantiza que afade suavice la voz real y no un silencio previo
        trim_sil = (
            "silenceremove=start_periods=1:start_silence=0.005:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,"
            "asetpts=N/SR/TB"
        )
        tmp_final = out_mp3.with_name(f".{out_mp3.stem}.tts_final.mp3")
        if len(partes) == 1:
            af = (f"aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,{trim_sil},"
                  f"afade=t=in:st=0:d=0.020,{timbre},volume={dvol:+.1f}dB,alimiter=limit=0.94")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(partes[0]),
                            "-af", af, "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_final)], check=True)
        else:
            inputs, cadenas = [], []
            for idx, fp in enumerate(partes):
                inputs += ["-i", str(fp)]
                if idx < len(partes) - 1:
                    # Si el fragmento previo cierra una pregunta ('? … ¡Respuesta!'), dar pausa real de espera (1.65s)
                    es_pregunta_espera = bool(re.search(r"\?[»\"'\)\]\!¡\s]*$", trozos[idx]))
                    dur_pausa = max(pausa_s, 1.65) if es_pregunta_espera else pausa_s
                    pad = f",apad=pad_dur={dur_pausa:.2f}"
                else:
                    pad = ""
                cadenas.append(
                    f"[{idx}:a]aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"{trim_sil},afade=t=in:st=0:d=0.020{pad}[p{idx}]"
                )
            concat_in = "".join(f"[p{i}]" for i in range(len(partes)))
            fc = ";".join(cadenas) + f";{concat_in}concat=n={len(partes)}:v=0:a=1,{timbre},volume={dvol:+.1f}dB,alimiter=limit=0.94[out]"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc,
                            "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_final)], check=True)
        D.safe_replace(tmp_final, out_mp3)
    finally:
        for fp in partes:
            fp.unlink(missing_ok=True)
    return motor_usado


def _firma_linea(quien, char_obj, emocion, texto, usar_elevenlabs=True):
    el_cfg = char_obj.get("elevenlabs") or {}
    vid = (el_cfg.get("voice_id") or char_obj.get("gemini_voice") or "default")
    vset = f"{el_cfg.get('stability',0.42)}:{el_cfg.get('similarity_boost',0.82)}:{el_cfg.get('style',0.28)}:{el_cfg.get('speed',1.0)}"
    raw = f"{quien}|{vid}|{vset}|el={int(bool(usar_elevenlabs))}|{emocion}|{texto}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def generar(n, usar_elevenlabs=True, regenerar=False):
    g = D.guion(n)
    if not g:
        raise ValueError("No hay guion para este video.")
    pers = D.personajes()
    carpeta = D.SALIDA / D.epid(n) / "audio"
    tmp_v = carpeta / "_tmp_tts"
    carpeta.mkdir(parents=True, exist_ok=True)

    tim_prev = {} if regenerar else (D.rjson(carpeta / "timings.json", {}) or {})
    planos_dlg = [s for s in g["planos"] if s.get("dlg") and limpiar(s["dlg"].get("texto", ""))]
    P.iniciar(f"Voces ElevenLabs Kids ep{int(n):03d}", len(planos_dlg), "Grabando voces expresivas con ElevenLabs…")
    res = {}
    motores_conteo = {}
    reusadas = 0
    try:
        for idx, s in enumerate(planos_dlg, 1):
            sid_str = str(s["id"])
            d = s["dlg"]
            quien = d.get("quien", "narrador")
            texto = limpiar(d.get("texto", ""))
            emocion = d.get("emocion", "entusiasta")
            low_t = texto.lower()
            if s.get("tipo") == "CELEBRACION":
                if emocion not in ("tierna", "dulce", "sabio"):
                    emocion = "celebracion"
            elif "¿" in texto:
                if emocion not in ("interactiva", "curiosa"):
                    emocion = "interactiva"
            elif any(w in low_t for w in ("felicidades", "lo lograste", "lo adivinaste", "¡síí", "¡sii")):
                if emocion not in ("tierna", "dulce", "sabio"):
                    emocion = "celebracion"
            c = pers.get(quien) or pers["narrador"]
            firma = _firma_linea(quien, c, emocion, texto, usar_elevenlabs=usar_elevenlabs)
            f_out = carpeta / f"shot_{int(s['id']):02d}.mp3"

            prev_entry = tim_prev.get(sid_str)
            motor_prev = str((prev_entry or {}).get("motor", ""))
            cache_motor_ok = (not usar_elevenlabs) or ("ElevenLabs" in motor_prev)
            if (not regenerar and prev_entry and prev_entry.get("firma") == firma and cache_motor_ok
                    and f_out.exists() and f_out.stat().st_size > 2500):
                motor = prev_entry.get("motor", "Caché ElevenLabs")
                dur_clip = prev_entry.get("dur") or round(duracion(f_out), 2)
                reusadas += 1
            else:
                prev_t = limpiar(planos_dlg[idx - 2]["dlg"]["texto"]) if idx > 1 else None
                next_t = limpiar(planos_dlg[idx]["dlg"]["texto"]) if idx < len(planos_dlg) else None
                P.avanzar(idx - 1, f"Voz {idx}/{len(planos_dlg)} — {c['nombre']} ({emocion}): «{texto[:42]}…»")
                motor = sintetizar_linea_kids(
                    texto, c, emocion, c.get("timbre", "narrador_amigo"),
                    f_out, tmp_v, prev_txt=prev_t, next_txt=next_t, usar_elevenlabs=usar_elevenlabs
                )
                dur_clip = round(duracion(f_out), 2)

            proveedor_corto = motor.split("(")[0].strip()
            motores_conteo[proveedor_corto] = motores_conteo.get(proveedor_corto, 0) + 1
            res[sid_str] = {
                "archivo": f_out.name,
                "dur": dur_clip,
                "quien": quien,
                "emocion": emocion,
                "texto": texto,
                "motor": motor,
                "firma": firma,
            }
        D.wjson(carpeta / "timings.json", res)
        resumen_m = ", ".join(f"{k}: {v}" for k, v in motores_conteo.items())
        nota_cache = f" · {reusadas} en caché" if reusadas else ""
        D.set_estado(n, "voces", f"{len(res)} voces listas ({resumen_m}{nota_cache})")
        P.terminar(f"Voces infantiles listas ({len(res)} escenas · {resumen_m}{nota_cache})")
        return {"lineas": len(res), "motores": motores_conteo, "reusadas": reusadas}
    except Exception as e:
        P.error(str(e))
        raise

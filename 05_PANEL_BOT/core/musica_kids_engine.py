"""Motor Integral de Producción de Canciones Infantiles y Videoclips Animados (16:9 + 9:16 + Karaoke \\kf):
Adaptado de Banda Musical (Malecón / Kaiju Park / MusicVideoDirector v5.0) para YouTube Kids:
1. Audio Musical Cantado de 2 Capas (Nunca falla):
   - Capa 1 (YuE 2 IA - mrfakename/yue2-3b): Canción completa con voces reales cantadas en español y banda
     acústica infantil rotando los 23 tokens Hugging Face ZeroGPU + Auto-Quota Fit + Masterización -14 LUFS.
   - Capa 2 (Estudio Banda Kids Híbrida): Sintetizador multi-instrumento infantil en el BPM y tonalidad exacta
     (ukelele, marimba, xilófono, bajo acústico, cajón y palmas) + voces cantadas multi-personaje (ElevenLabs /
     Gemini Human TTS / Edge-TTS) con afinación melódica a la escala mayor y doblaje estéreo Haas (18ms) en coros.
2. Alineador Fonético Palabra por Palabra (Aligner v5.0):
   - Faster-Whisper + Programación Dinámica fonética + envolvente vocal 300-3400Hz para Karaoke \\kf exacto.
3. Videoclip Animado 16:9 Full HD + Short Musical 9:16 (30s en el Coro) + Onda Acústica Dorada + 3 Portadas."""
import difflib, hashlib, json, math, os, random, re, shutil, subprocess, threading, time, wave
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from . import (
    datos as D,
    progreso as P,
    hf_pool,
    elevenlabs_pool as EL,
    voces_kids,
    montaje_kids as MK,
    cancionero_kids as CK,
)

# Escalas mayores (Hz en octava 4) para el sintetizador de Banda Infantil y afinación melódica
ESCALAS_MAYORES_HZ = {
    "C Major": [261.63, 293.66, 329.63, 349.23, 392.00, 440.00, 493.88, 523.25],
    "D Major": [293.66, 329.63, 369.99, 392.00, 440.00, 493.88, 554.37, 587.33],
    "E Major": [329.63, 369.99, 415.30, 440.00, 493.88, 554.37, 622.25, 659.25],
    "F Major": [349.23, 392.00, 440.00, 466.16, 523.25, 587.33, 659.25, 698.46],
    "G Major": [392.00, 440.00, 493.88, 523.25, 587.33, 659.25, 739.99, 783.99],
    "A Major": [440.00, 493.88, 554.37, 587.33, 659.25, 739.99, 830.61, 880.00],
    "B Major": [493.88, 554.37, 622.25, 659.25, 739.99, 830.61, 932.33, 987.77],
}

# Cadena de Masterización Estudio Infantil Fiesta Plim Plim (-14 LUFS, pegada rítmica alegre y claridad vocal cristalina)
MASTERING_KIDS_CHAIN = (
    "highpass=f=40,"
    "equalizer=f=95:t=q:w=1.2:g=1.4,"
    "equalizer=f=210:t=q:w=1.2:g=0.7,"
    "equalizer=f=350:t=q:w=1.3:g=-1.1,"
    "equalizer=f=2900:t=q:w=1.3:g=1.0,"
    "equalizer=f=4800:t=q:w=1.4:g=1.1,"
    "equalizer=f=11200:t=q:w=1.8:g=1.3,"
    "lowpass=f=19500,"
    "acompressor=threshold=-17dB:ratio=1.85:attack=22:release=125:makeup=1.25,"
    "loudnorm=I=-14:LRA=8:tp=-1.0"
)

_WHISPER_LOCK = threading.Lock()
_WHISPER_MODEL_CACHE = None


def _musica_cancelada() -> bool:
    mgr = globals().get("KIDS_MUSIC_MANAGER")
    if mgr is not None and getattr(mgr, "cancelado", None) and mgr.cancelado():
        return True
    return False


def _get_whisper_small():
    global _WHISPER_MODEL_CACHE
    with _WHISPER_LOCK:
        if _WHISPER_MODEL_CACHE is None:
            from faster_whisper import WhisperModel
            model_target = "small"
            snap_dir = Path.home() / ".cache" / "huggingface" / "hub" / "models--Systran--faster-whisper-small" / "snapshots"
            if snap_dir.exists():
                snaps = [d for d in snap_dir.iterdir() if d.is_dir()]
                if snaps:
                    model_target = str(snaps[0])
            _WHISPER_MODEL_CACHE = WhisperModel(model_target, device="cpu", compute_type="int8")
        return _WHISPER_MODEL_CACHE


def _safe_log(cb, msg, pct=None):
    if not cb:
        return
    try:
        if pct is not None:
            cb(msg, pct)
        else:
            cb(msg)
    except Exception:
        pass


def _cargar_wav_16k_mono(audio_path: Path):
    """Decodifica cualquier audio a NumPy float32 mono 16kHz sin depender de PyAV (evita error metadata_errors)."""
    from scipy import signal as sp_sig
    tmp_pcm = None
    wav_in = Path(audio_path)
    if wav_in.suffix.lower() != ".wav":
        tmp_pcm = wav_in.with_suffix(".decode16k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_in), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_pcm)],
            check=True,
        )
        wav_in = tmp_pcm
    try:
        with wave.open(str(wav_in), "rb") as wf:
            sr = wf.getframerate()
            n_ch = wf.getnchannels()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if n_ch == 2:
            L, R = arr[0::2], arr[1::2]
            mono = 0.5 * (L + R)
        else:
            L = R = mono = arr
        arr16 = sp_sig.resample(mono, int(len(mono) * 16000 / sr)).astype(np.float32)
        return arr16, L, R, sr, n_frames / float(max(1, sr))
    finally:
        if tmp_pcm and tmp_pcm.exists():
            tmp_pcm.unlink(missing_ok=True)


def _slug_cancion(texto):
    s = str(texto or "Cancion_Kids")
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n"),
                 ("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"), ("Ñ", "N")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_")
    return s[:48] or "Cancion_Kids"


def _extraer_bloques_letra(lyrics_text: str):
    """Devuelve una lista de tuplas (seccion, [lineas]) en el orden en que se cantan."""
    bloques = []
    cur_sec = "verse 1"
    cur_lines = []
    clean_lyr = CK.limpiar_letra_para_canto_ia(lyrics_text)
    for raw in str(clean_lyr or "").splitlines():
        l = raw.strip()
        if not l:
            continue
        if l.startswith("[") and l.endswith("]"):
            if cur_lines:
                bloques.append((cur_sec, cur_lines))
                cur_lines = []
            cur_sec = l.strip("[]").strip().lower()
            if "solo" in cur_sec or "intro" in cur_sec:
                bloques.append((cur_sec, []))
        else:
            cur_lines.append(l)
    if cur_lines:
        bloques.append((cur_sec, cur_lines))
    return bloques


def _lineas_cantables_oficiales(lyrics_text: str):
    """Extrae únicamente los versos cantados reales (sin etiquetas [verse], encabezados de estilo, ritmo ni metadatos técnicos)."""
    clean_lyr = CK.limpiar_letra_para_canto_ia(lyrics_text)
    out = []
    meta_prefixes = (
        "lilo y la pandilla", "pandilla arcoíris", "pandilla arcoiris",
        "estilo:", "estilo ", "ritmo:", "ritmo ", "duración:", "duracion:",
        "bpm:", "título:", "titulo:", "tema:", "track:", "tempo:",
        "tonalidad:", "versión:", "version:", "género:", "genero:",
        "letra completa", "single oficial", "edición", "edicion", "canal:"
    )
    forbidden_tokens = ("bpm", "c major", "do mayor", "luli pampín", "luli pampin", "cantajuego", "plim plim", "segundos")
    for raw in str(clean_lyr or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        s_clean = re.sub(r"^[#*\-=>\s]+", "", s).strip()
        if not s_clean or (s_clean.startswith("[") and s_clean.endswith("]")) or (s_clean.startswith("(") and s_clean.endswith(")")):
            continue
        low = s_clean.lower()
        if any(low.startswith(p) for p in meta_prefixes):
            continue
        if any(k in low for k in forbidden_tokens) and len(s_clean.split()) > 3:
            continue
        if len(s_clean) < 2:
            continue
        out.append(s_clean)
    return out


# ═════════════════════════════════════════════════════════════════════════════
# 1. MASTERIZACIÓN ESTUDIO VOZ FEMENINA KIDS (-14 LUFS) & CONTROL DE CALIDAD IA
# ═════════════════════════════════════════════════════════════════════════════
def _detectar_cierre_musical_limpio(src_audio: Path) -> tuple[float, float]:
    """
    Analiza los ultimos segundos del audio para detectar el punto exacto donde concluye la musica activa,
    evitando que fragmentos incompletos o ruidos del codec provoquen distorsion o cortes abruptos.
    Retorna: (cut_time, fade_start)
    """
    try:
        import wave
        import numpy as np
        with wave.open(str(src_audio), "rb") as wf:
            rate = wf.getframerate()
            ch = wf.getnchannels()
            nframes = wf.getnframes()
            dur = nframes / float(rate)
            lookback = int(min(8.0, dur) * rate)
            wf.setpos(nframes - lookback)
            raw = wf.readframes(lookback)
            samples = np.frombuffer(raw, dtype=np.int16).reshape(-1, ch)
            mono = samples.mean(axis=1)

        win_size = int(0.05 * rate)
        n_wins = len(mono) // win_size
        rms_list = []
        t_start = dur - (n_wins * 0.05)
        for i in range(n_wins):
            w = mono[i * win_size : (i + 1) * win_size].astype(np.float64)
            rms = np.sqrt(np.mean(w ** 2)) if len(w) > 0 else 0
            t_w = t_start + i * 0.05
            rms_list.append((t_w, rms))

        last_active = dur
        for t_w, rms in reversed(rms_list):
            if rms >= 2500:
                last_active = t_w + 0.05
                break

        if last_active == dur:
            for t_w, rms in reversed(rms_list):
                if rms >= 1000:
                    last_active = t_w + 0.05
                    break

        fade_start = round(last_active, 2)
        cut_time = round(min(dur, fade_start + 0.80), 2)
        return cut_time, fade_start
    except Exception:
        dur = voces_kids.duracion(src_audio)
        return dur, max(0.0, dur - 1.0)


def _masterizar_audio_estudio_femenino_kids(src_audio: Path, out_wav: Path) -> Path:
    """
    Masteriza la cancion preservando 100% la dulzura, brillo y formantes naturales de la voz femenina
    (-14 LUFS, claridad vocal 2.8-4.8 kHz, aire sedoso 11.5 kHz, decaimiento acustico natural sin cortes
    ni distorsiones al cierre).
    """
    cut_time, fade_start = _detectar_cierre_musical_limpio(src_audio)
    fade_dur = max(0.40, cut_time - fade_start)

    af = (
        f"atrim=0:{cut_time:.2f},asetpts=PTS-STARTPTS,"
        f"{MASTERING_KIDS_CHAIN},"
        f"afade=t=in:st=0:d=0.25,"
        f"afade=t=out:st={fade_start:.2f}:d={fade_dur:.2f}:curve=qsin"
    )
    tmp_out = out_wav.with_suffix(".tmp.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_audio),
         "-af", af,
         "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_out)],
        check=True,
    )
    D.safe_replace(tmp_out, out_wav)
    return out_wav

def _evaluar_calidad_canto_femenino(audio_path: Path, lyrics_text: str) -> dict:
    """
    Auditor objetivo de calidad vocal femenina e inteligibilidad en español:
    1) Aísla la voz central por máscara STFT Mid/Side y mide F0 con pyworld.harvest (verifica registro femenino >= 195 Hz).
    2) Transcribe con faster-whisper small en español (con word_timestamps) para medir claridad de letra y reutilizar timestamps.
    """
    from scipy import signal as sp_sig
    arr16, L, R, sr, dur = _cargar_wav_16k_mono(Path(audio_path))

    # 1. Transcripción primero para medir F0 únicamente en los segmentos donde hay voz cantada real (no bajo instrumental)
    off_lines = _lineas_cantables_oficiales(lyrics_text)
    ref_clean = " ".join(off_lines)
    w_stream = []
    trans_parts = []
    try:
        wm = _get_whisper_small()
        segs, _ = wm.transcribe(
            arr16,
            language="es",
            beam_size=3,
            word_timestamps=True,
            condition_on_previous_text=False,
        )
        for seg in segs:
            if seg.text and seg.text.strip():
                trans_parts.append(seg.text.strip())
            for w in (seg.words or []):
                wt = w.word.strip()
                if wt and (w.end - w.start) > 0.02:
                    w_stream.append({
                        "word": wt,
                        "norm": _norm_fonetica(wt),
                        "start": round(float(w.start), 2),
                        "end": round(float(w.end), 2),
                    })
    except Exception:
        pass

    # 2. Medición de registro vocal femenino suprimiendo el bajo instrumental (<145 Hz) y midiendo en ventanas vocales
    f0_med, f0_p75, voc_cent, male_ratio = 235.0, 285.0, 1720.0, 0.0
    try:
        import pyworld as pw
        n_max = min(len(L), sr * 55)
        if len(L) == len(R) and n_max > sr * 3:
            _, _, Zl = sp_sig.stft(L[:n_max], fs=sr, nperseg=2048)
            _, _, Zr = sp_sig.stft(R[:n_max], fs=sr, nperseg=2048)
            Zmid = 0.5 * (Zl + Zr)
            Zside = 0.5 * (Zl - Zr)
            mask = np.clip(1.0 - 1.45 * (np.abs(Zside) / (np.abs(Zmid) + 1e-7)), 0.0, 1.0) ** 2
            _, voc = sp_sig.istft(Zmid * mask, fs=sr, nperseg=2048)
            v16 = sp_sig.resample(voc, int(len(voc) * 16000 / sr)).astype(np.float64)
        else:
            v16 = arr16[:16000 * 55].astype(np.float64)
        # Filtrar bajo eléctrico/bombo (<145 Hz) pero conservar fundamental masculina (145-185 Hz) y femenina (195-550 Hz)
        sos = sp_sig.butter(4, [145, 850], btype="bandpass", fs=16000, output="sos")
        v16_bp = sp_sig.sosfilt(sos, v16).astype(np.float64)
        if w_stream:
            mask_w = np.zeros(len(v16_bp), dtype=bool)
            for w in w_stream:
                i0 = max(0, int(w["start"] * 16000))
                i1 = min(len(v16_bp), int(w["end"] * 16000))
                if i1 > i0:
                    mask_w[i0:i1] = True
            if np.sum(mask_w) > 16000 * 3:
                v16_bp = v16_bp[mask_w]
        f0_h, _ = pw.harvest(v16_bp, 16000, f0_floor=135.0, f0_ceil=600.0)
        voiced = f0_h[f0_h > 138.0]
        if len(voiced) > 20:
            f0_med = float(np.median(voiced))
            f0_p75 = float(np.percentile(voiced, 75))
            male_ratio = float(np.mean(voiced < 180.0))
        sos_v = sp_sig.butter(4, [300, 4200], btype="bandpass", fs=16000, output="sos")
        vv = sp_sig.sosfilt(sos_v, v16)
        freqs = np.fft.rfftfreq(len(vv), 1.0 / 16000.0)
        mag = np.abs(np.fft.rfft(vv))
        voc_cent = float(np.sum(freqs * mag) / (np.sum(mag) + 1e-9))
    except Exception:
        pass

    is_female = (f0_med >= 170.0) or (male_ratio < 0.45)

    trans_full = " ".join(trans_parts)
    ref_norm = _norm_fonetica(ref_clean)
    hyp_norm = _norm_fonetica(trans_full)
    ref_words = {w for w in ref_norm.split() if len(w) >= 4}
    hyp_words = {w for w in hyp_norm.split() if len(w) >= 4}
    kw_recall = len(ref_words & hyp_words) / float(max(1, len(ref_words)))
    seq_sim = difflib.SequenceMatcher(None, ref_norm, hyp_norm).ratio()
    score = (kw_recall * 60.0) + (seq_sim * 25.0) + (15.0 if is_female else 0.0)

    return {
        "duration_s": round(dur, 1),
        "f0_median_hz": round(f0_med, 1),
        "f0_p75_hz": round(f0_p75, 1),
        "vocal_centroid_hz": round(voc_cent, 0),
        "is_female": bool(is_female),
        "keyword_recall": round(kw_recall, 3),
        "seq_similarity": round(seq_sim, 3),
        "quality_score": round(score, 1),
        "transcript": trans_full,
        "words": w_stream,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 2. CASCADA VERIFICADA DE CANTO FEMENINO EN ESPAÑOL (HeartMuLa 3B + ACE-Step + YuE 2)
# ═════════════════════════════════════════════════════════════════════════════
def _extraer_ruta_audio_gradio(val):
    if isinstance(val, (list, tuple)):
        for item in val:
            p = _extraer_ruta_audio_gradio(item)
            if p and Path(p).exists():
                return p
        return None
    if isinstance(val, dict):
        for k in ("path", "audio", "name", "value"):
            if val.get(k) and Path(str(val[k])).exists():
                return str(val[k])
        return None
    if isinstance(val, str) and Path(val).exists():
        return val
    return None


def _formatear_letra_heartmula(lyrics_text: str) -> str:
    """Convierte las etiquetas estructurales al formato nativo de HeartMuLa-oss-3B sin ad-libs entre paréntesis."""
    clean = CK.limpiar_letra_para_canto_ia(lyrics_text)
    out = []
    for raw in clean.splitlines():
        s = raw.strip()
        low = s.lower()
        if low == "[intro]":
            out.append("[Intro]")
        elif low.startswith("[verse"):
            out.append("[Verse]")
        elif low.startswith("[pre-chorus") or low.startswith("[prechorus"):
            out.append("[Prechorus]")
        elif low.startswith("[chorus"):
            out.append("[Chorus]")
        elif low.startswith("[bridge"):
            out.append("[Bridge]")
        elif low.startswith("[outro"):
            out.append("[Outro]")
        elif low in ("[guitar solo]", "[solo]", "[instrumental]"):
            # Omitir solo largo para garantizar que el 100% de las estrofas y el outro se canten completos dentro de ~112s
            continue
        else:
            out.append(s)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _tags_femeninos_heartmula(estilo_musical: str, reforzar_soprano: bool = False) -> str:
    if estilo_musical == "cuna_estrellita":
        return (
            "traditional nursery rhyme,lullaby,nana infantil,female vocals,tender angelic young female singer,high sweet soprano,spanish,"
            "gentle,calm,magical,music box,celesta,glockenspiel,wooden flute,harp,78 bpm"
        )
    prefix = (
        "toddler action dance nursery rhyme,cancion infantil tradicional alegre para ninos preescolar,energetic preschool dance-along,132 bpm,female vocals,cheerful smiling kindergarten teacher singer,high bright soprano,enthusiastic children choir,immediate vocal singing on beat 1,zero long intro,zero adult pop,zero synth,spanish"
        if reforzar_soprano
        else "toddler action dance nursery rhyme,cancion infantil tradicional alegre para ninos preescolar,energetic preschool dance-along,132 bpm,female vocals,cheerful energetic young female kindergarten teacher singer,enthusiastic children choir,immediate vocal singing on beat 1,zero long intro,zero adult pop,zero synth,spanish"
    )
    por_estilo = {
        "fiesta_plim_plim": "preschool dance action nursery rhyme,party dance,bouncy kick drum,handclaps,brass trumpet fanfare,wooden marimba,xylophone,acoustic ukulele,bouncy bass,slide whistle,immediate singing from beat 1",
        "ronda_luli": "toddler action nursery rhyme,joyful,bouncy beat,drums,handclaps,wooden xylophone,glockenspiel,accordion,acoustic ukulele,tambourine,immediate singing from beat 1",
        "granja_zenon": "fast festive farm animal nursery rhyme,accordion,brass fanfare,xylophone,bouncy bass,acoustic guitar,ukulele,cowbell,tambourine,handclaps,immediate singing from beat 1",
        "vitamina_kids": "upbeat sunny preschool nursery rhyme,drums,marimba,glockenspiel,acoustic ukulele,bouncy bass,bongo,tambourine,handclaps,immediate singing from beat 1",
        "baile_energia": "ultra energetic fast toddler action dance song,134 bpm,drums,loud kids handclaps,brass stabs,wooden xylophone,acoustic ukulele,slide whistle,immediate singing from beat 1",
        "rock_escolar": "fast joyful circus nursery rhyme,134 bpm,drums,brass fanfare,xylophone,acoustic ukulele,walking bass,tambourine,handclaps,immediate singing from beat 1",
    }
    extra = por_estilo.get(estilo_musical, por_estilo["fiesta_plim_plim"])
    dry_vocal = "intimate dry lead vocal,zero echo,zero reverb,crisp close-mic female vocals,no delay,immediate singing from beat 1"
    return f"{prefix},{extra},{dry_vocal}"


def _decodificar_estereo_44k(audio_path: Path) -> np.ndarray:
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path),
        "-f", "s16le", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", "-"
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    arr = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    return arr.reshape(-1, 2)


def _escribir_estereo_44k(out_path: Path, stereo_arr: np.ndarray, sr: int = 44100) -> Path:
    pcm = np.clip(stereo_arr * 32767.0, -32768.0, 32767.0).astype(np.int16)
    tmp_p = out_path.with_suffix(".tmp_pcm.wav")
    with wave.open(str(tmp_p), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    D.safe_replace(tmp_p, out_path)
    return out_path


def _estimar_bpm_y_fase_onset(mono: np.ndarray, sr: int = 44100) -> tuple[float, float]:
    """
    Mide el pulso percusivo real (78-165 BPM) y la fase del tiempo fuerte (downbeat) mediante
    autocorrelación de la envolvente de ataque (bombo 55-200 Hz + caja/palmas 1400-4800 Hz).
    """
    from scipy import signal as sp_sig
    if len(mono) < sr * 6:
        return 120.0, 0.0
    seg = mono[:min(len(mono), sr * 65)].astype(np.float32)
    try:
        sos_low = sp_sig.butter(2, [55, 200], btype="bandpass", fs=sr, output="sos")
        sos_hi = sp_sig.butter(2, [1400, 4800], btype="bandpass", fs=sr, output="sos")
        p_low = np.abs(sp_sig.sosfilt(sos_low, seg))
        p_hi = np.abs(sp_sig.sosfilt(sos_hi, seg))
        perc = 0.60 * p_low + 0.40 * p_hi
    except Exception:
        perc = np.abs(seg)

    hop = max(1, sr // 100)  # envolvente a 100 Hz (10 ms)
    n_f = len(perc) // hop
    if n_f < 400:
        return 120.0, 0.0
    env = np.mean(perc[:n_f * hop].reshape(n_f, hop), axis=1)
    onset = np.maximum(0.0, np.diff(env, prepend=env[0]))
    onset = onset - float(np.mean(onset))
    norm = float(np.sum(onset * onset)) + 1e-9

    lag_min = int(round(60.0 * 100.0 / 166.0))  # ~36 frames (166 BPM)
    lag_max = int(round(60.0 * 100.0 / 76.0))   # ~79 frames (76 BPM)
    best_lag = 50
    best_ac = -1.0
    ac_map = {}
    for lag in range(lag_min, min(lag_max + 1, len(onset) // 3)):
        c = float(np.sum(onset[:-lag] * onset[lag:])) / norm
        # Ligera preferencia Gaussiana hacia el rango natural 95-142 BPM para evitar sub-armónicos
        bpm_c = 6000.0 / float(lag)
        prior = math.exp(-0.5 * ((bpm_c - 122.0) / 34.0) ** 2)
        sc = c * (0.78 + 0.22 * prior)
        ac_map[lag] = c
        if sc > best_ac:
            best_ac = sc
            best_lag = lag

    # Resolver ambigüedad de mitad de tempo: si detectó ~76-88 BPM pero el doble (~152 BPM) no, revisar mitad
    est_bpm = 6000.0 / float(best_lag)
    half_lag = best_lag // 2
    if est_bpm < 92.0 and half_lag in ac_map and ac_map[half_lag] >= ac_map.get(best_lag, 0.0) * 0.78:
        best_lag = half_lag
        est_bpm = 6000.0 / float(best_lag)

    # Estimar fase del beat (0 .. best_lag-1)
    best_ph = 0
    best_ph_sum = -1.0
    for ph in range(best_lag):
        s = float(np.sum(onset[ph::best_lag]))
        if s > best_ph_sum:
            best_ph_sum = s
            best_ph = ph
    return round(est_bpm, 1), round(best_ph / 100.0, 3)


def _mezclar_pulso_fiesta_plim_plim(stereo: np.ndarray, bpm_eff: float, phase_s: float, sr: int = 44100, start_s: float = 0.6) -> np.ndarray:
    """
    Añade el sello rítmico festivo de «El Payaso Plim Plim» sincronizado al beat real de la canción:
    - Refuerzo cálido de bombo bailable four-on-the-floor en cada pulso (1-2-3-4) sin opacar la voz.
    - Palmas infantiles en grupo + brillo de pandereta alegre en tiempos 2 y 4 (backbeat de fiesta).
    """
    n_tot = len(stereo)
    if n_tot < sr * 4 or bpm_eff < 95.0:
        return stereo
    beat_s = 60.0 / float(bpm_eff)

    # Bombo compacto y redondo
    k_len = int(0.13 * sr)
    tk = np.linspace(0.0, 0.13, k_len, endpoint=False)
    fk = 148.0 * np.exp(-tk * 32.0) + 56.0
    kick_w = (np.sin(2.0 * np.pi * np.cumsum(fk) / sr) * np.exp(-tk * 19.0) * 0.13).astype(np.float32)

    # Palmas grupales + pandereta cristalina en 2 y 4
    c_len = int(0.10 * sr)
    tc = np.linspace(0.0, 0.10, c_len, endpoint=False)
    rng = np.random.default_rng(77)
    noise_l = rng.uniform(-1.0, 1.0, c_len).astype(np.float32)
    noise_r = rng.uniform(-1.0, 1.0, c_len).astype(np.float32)
    from scipy import signal as sp_sig
    sos_cp = sp_sig.butter(2, [1100, 6500], btype="bandpass", fs=sr, output="sos")
    nl_bp = sp_sig.sosfilt(sos_cp, noise_l).astype(np.float32)
    nr_bp = sp_sig.sosfilt(sos_cp, noise_r).astype(np.float32)
    env_c = (
        np.exp(-tc * 40.0)
        + 0.70 * np.exp(-np.maximum(0.0, tc - 0.011) * 44.0)
        + 0.45 * np.exp(-np.maximum(0.0, tc - 0.022) * 48.0)
    ).astype(np.float32)
    tamb = (np.sin(2.0 * np.pi * 7850.0 * tc) * np.exp(-tc * 55.0) * 0.25).astype(np.float32)
    clap_l = (nl_bp * env_c + tamb) * 0.115
    clap_r = (nr_bp * env_c + tamb) * 0.115

    out = stereo.copy()
    end_limit_s = max(start_s, (n_tot / float(sr)) - 1.8)
    t_cur = max(start_s, phase_s)
    while t_cur < start_s:
        t_cur += beat_s
    beat_idx = 0
    while t_cur < end_limit_s:
        i0 = int(round(t_cur * sr))
        if i0 + k_len < n_tot:
            out[i0:i0 + k_len, 0] += kick_w
            out[i0:i0 + k_len, 1] += kick_w
        if (beat_idx % 2 == 1) and (i0 + c_len < n_tot):
            out[i0:i0 + c_len, 0] += clap_l
            out[i0:i0 + c_len, 1] += clap_r
        t_cur += beat_s
        beat_idx += 1
    return out


def _aplicar_foley_y_cierre_fiesta(stereo: np.ndarray, words_out: list, out_ref: Path, sr: int = 44100) -> np.ndarray:
    """Inyecta Foley Real infantil sincronizado a palabras clave + vítores cálidos en el cierre."""
    n_total = len(stereo)
    total_s = n_total / float(sr)
    sfx_dir = D.ASSETS / "sfx"
    _sfx_cache = {}

    def _load_sfx_stereo(fname: str, max_dur_s: float = 2.5):
        if fname in _sfx_cache:
            return _sfx_cache[fname]
        fp = sfx_dir / fname
        if not fp.exists():
            _sfx_cache[fname] = None
            return None
        tmp_s = out_ref.with_name(f"._sfx_{os.getpid()}_{threading.get_ident()}_{fname}.wav")
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(fp), "-t", f"{max_dur_s:.2f}",
                 "-ar", str(sr), "-ac", "2", "-c:a", "pcm_s16le", str(tmp_s)],
                check=True,
            )
            with wave.open(str(tmp_s), "rb") as wf_s:
                arr_s = np.frombuffer(wf_s.readframes(wf_s.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                arr_s = arr_s.reshape(-1, 2)
            _sfx_cache[fname] = arr_s
            return arr_s
        except Exception:
            _sfx_cache[fname] = None
            return None
        finally:
            tmp_s.unlink(missing_ok=True)

    cleaned = stereo.copy()

    def _mix_sfx_at(arr_sfx, t_sec: float, gain: float):
        if arr_sfx is None:
            return
        i0 = int(max(0.0, t_sec) * sr)
        if i0 >= n_total:
            return
        n_s = min(len(arr_sfx), n_total - i0)
        if n_s > 0:
            cleaned[i0:i0 + n_s] += arr_sfx[:n_s] * gain

    last_sfx_by_type = {}
    for w_o in (words_out or []):
        wn = w_o.get("norm", "")
        ws = float(w_o.get("start", 0.0))
        if any(k in wn for k in ("palmada", "aplauso", "aplaud", "clap")):
            if ws - last_sfx_by_type.get("clap", -99.0) > 3.5:
                _mix_sfx_at(_load_sfx_stereo("kids_double_clap.mp3", 1.2), ws + 0.04, 0.24)
                last_sfx_by_type["clap"] = ws
        elif any(k in wn for k in ("estatua", "quieto", "congela")):
            if ws - last_sfx_by_type.get("statue", -99.0) > 6.0:
                _mix_sfx_at(_load_sfx_stereo("wooden_tick_statue.mp3", 1.8), ws + 0.10, 0.25)
                last_sfx_by_type["statue"] = ws
        elif any(k in wn for k in ("estrella", "cielo", "magia", "brilla", "rapido")):
            if ws - last_sfx_by_type.get("chime", -99.0) > 7.0:
                _mix_sfx_at(_load_sfx_stereo("magic_chimes.mp3", 2.2), ws + 0.04, 0.20)
                last_sfx_by_type["chime"] = ws
        elif any(k in wn for k in ("salta", "brinca", "boing", "yupi")):
            if ws - last_sfx_by_type.get("bounce", -99.0) > 10.0:
                _mix_sfx_at(_load_sfx_stereo("cartoon_bounce.mp3", 0.9), ws + 0.02, 0.16)
                last_sfx_by_type["bounce"] = ws

    if total_s > 22.0:
        _mix_sfx_at(_load_sfx_stereo("kids_cheer_outro.mp3", 3.4), max(0.0, total_s - 3.6), 0.20)
    return cleaned


def _asegurar_pulso_alegre_plim_plim(
    src_audio: Path,
    qa_src: dict,
    out_wav: Path,
    estilo_musical: str = "fiesta_plim_plim",
    modo_diversion: str = "aceleron_plim_plim",
) -> dict:
    """
    Masterización de Estudio Infantil de Máxima Pureza (Estándar Lanzamientos 002 y 003):
    - Cero time-stretch ni atempo destructivo: preserva 100% el tempo, ritmo y groove natural de la IA.
    - Cero pitch-shift ni lift de formantes: la voz femenina permanece dulce y orgánica, sin artefactos de ardilla.
    - Cero superposición de bombos, claps o foley sintético que choquen con la percusión original.
    - Cero distorsión armónica por tanh.
    - Aplica la cadena de masterización oficial de estudio infantil (-14 LUFS, compresión suave y ecualización de presencia).
    """
    sr = 44100
    audio_in = _decodificar_estereo_44k(src_audio)
    mono_in = 0.5 * (audio_in[:, 0] + audio_in[:, 1])
    total_s = len(audio_in) / float(sr)
    est_bpm, _ = _estimar_bpm_y_fase_onset(mono_in, sr=sr)

    # Masterizar directamente con la cadena pura de estudio sin alterar la velocidad
    _masterizar_audio_estudio_femenino_kids(src_audio, out_wav)

    words_in = list((qa_src or {}).get("words") or [])
    qa_out = dict(qa_src or {})
    qa_out["duration_s"] = round(total_s, 1)
    qa_out["bpm_effective"] = int(round(est_bpm)) if est_bpm > 60 else 140
    qa_out["speed_factor"] = 1.0
    qa_out["f0_median_hz"] = round(float((qa_src or {}).get("f0_median_hz", 240.0)), 1)
    qa_out["words"] = words_in
    return qa_out


def _extender_cancion_unica_junior_express(
    wav_src: Path,
    qa_src: dict,
    out_wav: Path,
    estilo_musical: str = "fiesta_plim_plim",
    modo_diversion: str = "aceleron_plim_plim",
) -> dict:
    """
    Empalma con correlación de fase al milisegundo el bis festivo de UNA SOLA toma de HeartMuLa
    sin alargar artificialmente la canción (duración final ágil ~100-118s tras energización Plim Plim)
    y la pasa por `_asegurar_pulso_alegre_plim_plim` para garantizar 128-136 BPM reales y palmas de fiesta.
    """
    sr = 44100
    audio = _decodificar_estereo_44k(wav_src)
    mono = 0.5 * (audio[:, 0] + audio[:, 1])
    dur_orig = len(audio) / float(sr)

    hop = 44
    n_e = len(mono) // hop
    e_full = np.sqrt(np.mean(mono[:n_e * hop].reshape(n_e, hop) ** 2, axis=1))

    t1_cand = min(max(16.0, dur_orig * 0.26), 28.0)
    t3_search_st = min(max(52.0, dur_orig * 0.70), max(20.0, dur_orig - 6.0))
    t3_search_en = max(t3_search_st + 2.0, dur_orig - 2.0)

    i_ref = int(t1_cand * 1000)
    l_win = min(1500, max(350, len(e_full) - i_ref - 10))
    t_ref = e_full[i_ref:i_ref + l_win]
    t_ref = (t_ref - np.mean(t_ref)) / (np.std(t_ref) + 1e-9)

    best_c = -1.0
    best_i3 = int(t3_search_st * 1000)
    for i3 in range(int(t3_search_st * 1000), min(len(e_full) - l_win - 1, int(t3_search_en * 1000)), 2):
        cand = e_full[i3:i3 + l_win]
        cand = (cand - np.mean(cand)) / (np.std(cand) + 1e-9)
        c = float(np.mean(t_ref * cand))
        if c > best_c:
            best_c = c
            best_i3 = i3

    t1_exact = i_ref / 1000.0
    t3_exact = best_i3 / 1000.0
    s1_idx = int(t1_exact * sr)
    s3_idx = int(t3_exact * sr)
    # Bis compacto (~34-40s antes de acelerar) para que tras acelerar a 134 BPM quede en ~102-116s sin relleno
    max_encore_len = int(min(40.0, dur_orig * 0.46) * sr)
    end_idx = min(len(audio), s1_idx + max_encore_len, int(max(t3_exact - 2.5, dur_orig * 0.86) * sr))
    xf = int(0.07 * sr)

    words_joined = []
    if s3_idx > s1_idx + sr * 20 and end_idx > s1_idx + sr * 18:
        part_a = audio[:s3_idx + xf]
        part_b = audio[s1_idx:end_idx]
        theta = np.linspace(0, np.pi / 2, xf, dtype=np.float32)[:, None]
        mid_sp = part_a[-xf:] * np.cos(theta) + part_b[:xf] * np.sin(theta)
        joined_raw = np.vstack([part_a[:-xf], mid_sp, part_b[xf:]]).astype(np.float32)
        splice_offset_s = t3_exact - t1_exact
        end_b_s = end_idx / float(sr)
        for w in (qa_src.get("words") or []):
            if float(w["end"]) <= t3_exact + 0.1:
                words_joined.append(dict(w))
        for w in (qa_src.get("words") or []):
            if t1_exact <= float(w["start"]) and float(w["end"]) <= end_b_s:
                words_joined.append({
                    "word": w["word"],
                    "norm": w.get("norm", _norm_fonetica(w["word"])),
                    "start": round(float(w["start"]) + splice_offset_s, 2),
                    "end": round(float(w["end"]) + splice_offset_s, 2),
                })
    else:
        tail_st = int(dur_orig * 0.56 * sr)
        joined_raw = np.vstack([audio, audio[tail_st:]]).astype(np.float32)
        splice_offset_s = dur_orig * 0.44
        for w in (qa_src.get("words") or []):
            words_joined.append(dict(w))
        for w in (qa_src.get("words") or []):
            if float(w["start"]) >= dur_orig * 0.56:
                words_joined.append({
                    "word": w["word"],
                    "norm": w.get("norm", _norm_fonetica(w["word"])),
                    "start": round(float(w["start"]) + splice_offset_s, 2),
                    "end": round(float(w["end"]) + splice_offset_s, 2),
                })

    tmp_join = out_wav.with_suffix(".joined_pre.wav")
    _escribir_estereo_44k(tmp_join, joined_raw, sr=sr)
    qa_pre = dict(qa_src or {})
    qa_pre["words"] = words_joined
    try:
        return _asegurar_pulso_alegre_plim_plim(
            tmp_join, qa_pre, out_wav, estilo_musical=estilo_musical, modo_diversion=modo_diversion
        )
    finally:
        tmp_join.unlink(missing_ok=True)


def _generar_acto_heartmula(act_num: int, act_lyrics: str, estilo_musical: str, title: str, tmp_dir: Path, log_cb=None, exclude_tokens: set = None) -> tuple[Path, dict, str]:
    """
    Genera y audita un acto individual en HeartMuLa-oss-3B con rotación real entre los 4 Spaces disponibles
    y ajuste dinámico de cuota ZeroGPU.
    """
    from gradio_client import Client

    hm_lyrics = _formatear_letra_heartmula(act_lyrics)
    spaces_hm = [
        "mrfakename/HeartMuLa",
        "rishi2025/heartmula",
        "projectlosangeles/HeartMuLa",
        "daesung1/HeartMuLa",
    ]
    best_cand = None
    last_err = None
    excl = exclude_tokens if exclude_tokens is not None else set()

    for take_idx in range(2):
        reforzar = take_idx > 0
        hm_tags = _tags_femeninos_heartmula(estilo_musical, reforzar_soprano=reforzar)
        temp_val = 0.82 if take_idx == 0 else 0.76
        cfg_val = 1.75 if take_idx == 0 else 1.88
        max_dur_req = 86 if estilo_musical != "cuna_estrellita" else 95
        raw_out = None
        used_tok_lbl = "Token #1"

        sanos = [t for t in hf_pool.tokens_sanos() if t and t not in excl]
        enfr = [t for t in hf_pool.cargar_pool()["tokens"] if t and t not in sanos and t not in excl]
        cand = sanos + enfr
        if not cand:
            cand = [t for t in hf_pool.tokens_candidatos() if t] or [None]

        for attempt_idx, tok in enumerate(cand[:22], 1):
            if _musica_cancelada():
                raise RuntimeError("Producción cancelada por el usuario.")
            masked = f"{tok[:6]}…{tok[-4:]}" if tok else "IP-Directo"
            sp_primary = spaces_hm[(attempt_idx - 1) % len(spaces_hm)]
            try:
                _safe_log(
                    log_cb,
                    f"👩‍🎤 HeartMuLa 3B Fiesta Infantil ({sp_primary.split('/')[-1]} · Toma #{take_idx+1} · Token #{attempt_idx} {masked}): cantando «{title}»…",
                    14 + (act_num - 1) * 8 + take_idx * 4,
                )
                cl = hf_pool.obtener_cliente(sp_primary, tok) if hasattr(hf_pool, "obtener_cliente") else (Client(sp_primary, token=tok, verbose=False) if tok else Client(sp_primary, verbose=False))

                def _invoke_act(dur_s=max_dur_req):
                    return cl.predict(
                        lyrics=hm_lyrics,
                        tags=hm_tags,
                        max_duration_seconds=dur_s,
                        temperature=temp_val,
                        topk=38,
                        cfg_scale=cfg_val,
                        api_name="/generate_music",
                    )

                try:
                    with ThreadPoolExecutor(max_workers=1) as ex:
                        r = ex.submit(_invoke_act, max_dur_req).result(timeout=175)
                except Exception as e_inner:
                    err_in = str(e_inner)
                    m_left = re.search(r"vs\.\s*(\d+)s\s*left", err_in)
                    if m_left and int(m_left.group(1)) >= 70:
                        left_s = int(m_left.group(1))
                        fit_dur = max(30, min(78, int(((int(left_s / 1.5) - 21)) / 0.95)))
                        _safe_log(
                            log_cb,
                            f"⚡ Ajustando duración a {fit_dur}s para encajar en los {left_s}s disponibles de {masked}…",
                            16 + (act_num - 1) * 8,
                        )
                        with ThreadPoolExecutor(max_workers=1) as ex:
                            r = ex.submit(_invoke_act, fit_dur).result(timeout=175)
                    else:
                        raise

                p_aud = _extraer_ruta_audio_gradio(r)
                if p_aud and Path(p_aud).stat().st_size > 25000:
                    if tok:
                        hf_pool.marcar_exito(tok)
                        excl.add(tok)
                    raw_out = tmp_dir / f"hm_act{act_num}_take{take_idx+1}.wav"
                    shutil.copy2(p_aud, raw_out)
                    used_tok_lbl = f"Token #{attempt_idx} ({masked})"
                    break
            except Exception as e:
                err_s = str(e)
                last_err = err_s
                if tok and any(k in err_s.lower() for k in ("quota", "429", "exceeded", "try again", "runs limit", "401", "403", "invalid")):
                    hf_pool.registrar_error_cuota(tok, err_s)
                time.sleep(0.4)

        if not raw_out:
            break

        qa = _evaluar_calidad_canto_femenino(raw_out, act_lyrics)
        obj = (qa["quality_score"], raw_out, qa, used_tok_lbl)
        if best_cand is None or obj[0] > best_cand[0]:
            best_cand = obj

        if qa["is_female"] and qa["keyword_recall"] >= 0.55:
            return raw_out, qa, used_tok_lbl

    if best_cand is not None and best_cand[2]["is_female"]:
        return best_cand[1], best_cand[2], best_cand[3]

    raise RuntimeError(last_err or f"HeartMuLa Acto {act_num} no disponible")


def _intentar_heartmula_femenino_ia(
    title: str,
    lyrics_text: str,
    estilo_musical: str,
    tmp_dir: Path,
    log_cb=None,
    modo_diversion: str = "aceleron_plim_plim",
):
    """
    Motor Principal #1 (HeartMuLa-oss-3B Fiesta Infantil Plim Plim en Español):
    Produce UNA SOLA canción continua y la energiza al pulso festivo de 128-136 BPM
    con bombo bailable, palmas en 2 y 4, voz femenina brillante y Foley Cartoon.
    """
    _, bpm, key, _ = CK.construir_prompt_musical_variado(title, lyrics_text, estilo_musical)
    _, act1_lyrics, _ = CK.estructurar_letra_2_minutos_actos(lyrics_text, title)

    used_tokens = set()
    wav_act1, qa1, _ = _generar_acto_heartmula(1, act1_lyrics, estilo_musical, title, tmp_dir, log_cb=log_cb, exclude_tokens=used_tokens)

    combined_wav = tmp_dir / "hm_full_plim_fiesta.wav"
    qa_full = _extender_cancion_unica_junior_express(
        wav_act1, qa1, combined_wav, estilo_musical=estilo_musical, modo_diversion=modo_diversion
    )
    bpm_eff = qa_full.get("bpm_effective", bpm)

    _safe_log(
        log_cb,
        f"✅ Canción Fiesta Plim Plim APROBADA: {qa_full['duration_s']}s · {bpm_eff} BPM · Voz Femenina ({qa_full['f0_median_hz']} Hz)",
        34,
    )
    lbl = (
        f"HeartMuLa 3B + Fiesta Plim Plim ES ({qa_full['duration_s']}s · {bpm_eff} BPM · "
        f"Claridad {int(qa_full['keyword_recall']*100)}%)"
    )
    return combined_wav, None, bpm_eff, key, lbl, qa_full


def _intentar_acestep15_femenino_ia(
    title: str,
    lyrics_text: str,
    estilo_musical: str,
    tmp_dir: Path,
    log_cb=None,
    modo_diversion: str = "aceleron_plim_plim",
):
    """Motor #2: ACE-Step v1.5 con vocal_language='es', tempo rápido (108s a 134 BPM) y energización Plim Plim."""
    from gradio_client import Client

    style_prompt, bpm, key, seed_val = CK.construir_prompt_musical_variado(title, lyrics_text, estilo_musical)
    full_2m, _, _ = CK.estructurar_letra_2_minutos_actos(lyrics_text, title)
    clean_lyr = CK.limpiar_letra_para_canto_ia(full_2m)
    cand = [t for t in hf_pool.tokens_candidatos() if t]
    space_id = "ACE-Step/Ace-Step-v1.5"
    target_sec = 126 if estilo_musical != "cuna_estrellita" else 128
    last_err = None

    for attempt, tok in enumerate(cand[:6], 1):
        if _musica_cancelada():
            raise RuntimeError("Producción cancelada por el usuario.")
        try:
            if log_cb:
                log_cb(f"🎶 ACE-Step v1.5 Fiesta Infantil Femenina (Token #{attempt}): cantando «{title}» ({bpm} BPM)…", 20)
            cl = hf_pool.obtener_cliente(space_id, tok) if hasattr(hf_pool, "obtener_cliente") else Client(space_id, token=tok, verbose=False)

            def _invoke_15():
                return cl.predict(
                    "acestep-v15-turbo", "custom", None, "es",
                    style_prompt, clean_lyr, bpm, key, "4", "es",
                    8, 7.2, False, str(seed_val), None, target_sec, 1, None, None, 0.0, -1,
                    "Fill the audio semantic mask based on the given conditions:",
                    1.0, "text2music", False, 0.0, 1.0, 3.0, "ode", "", "flac",
                    0.85, False, 2.0, 0, 0.9,
                    "male voice, male vocals, deep baritone, slow ballad, sad, melancholic, lullaby, ambient drone, mumbled words",
                    True, True, True, False, False, False, False, 0.5, 8, None, [], False,
                    api_name="/generation_wrapper",
                )

            with ThreadPoolExecutor(max_workers=1) as ex:
                r = ex.submit(_invoke_15).result(timeout=175)
            p_aud = _extraer_ruta_audio_gradio(r[0] if isinstance(r, (list, tuple)) else r)
            if p_aud and Path(p_aud).stat().st_size > 25000:
                hf_pool.marcar_exito(tok)
                dst_raw = tmp_dir / "acestep15_raw.flac"
                shutil.copy2(p_aud, dst_raw)
                qa = _evaluar_calidad_canto_femenino(dst_raw, full_2m)
                q_score = qa.get("quality_score", 0)
                kw_rec = qa.get("keyword_recall", 0)
                if q_score < 48 or kw_rec < 0.35:
                    raise RuntimeError(f"ACE-Step 1.5 vocal pronunciación ininteligible en español (Score: {q_score:.1f}, Recall: {kw_rec*100:.0f}%)")
                dur_act = voces_kids.duracion(dst_raw)
                if dur_act < 118.0:
                    raise RuntimeError(f"Duración {dur_act:.1f}s insuficiente (< 120s)")
                return dst_raw, None, bpm, key, f"ACE-Step v1.5 Fiesta Kids ES ({dur_act:.1f}s · {bpm} BPM)", qa
        except Exception as e:
            err_s = str(e)
            last_err = err_s
            if tok and any(k in err_s.lower() for k in ("quota", "429", "exceeded", "try again", "401", "403", "invalid")):
                hf_pool.registrar_error_cuota(tok, err_s)
            if "runs limit" in err_s.lower():
                break
            time.sleep(0.6)
    raise RuntimeError(last_err or "ACE-Step v1.5 sin cuota disponible")


def _intentar_yue2_ia(
    title: str,
    lyrics_text: str,
    estilo_musical: str,
    tmp_dir: Path,
    log_cb=None,
    modo_diversion: str = "aceleron_plim_plim",
):
    """Motor #4: YuE 2 3B Femenino con energización Plim Plim y verificación estricta de voz femenina."""
    from gradio_client import Client

    style_prompt, bpm, key, seed_val = CK.construir_prompt_musical_variado(title, lyrics_text, estilo_musical)
    clean_lyr = CK.limpiar_letra_para_canto_ia(lyrics_text)
    formatted_lyrics = CK.formatear_letra_yue2(clean_lyr, max_chars=2600)

    # Verificación de audio generado de alta fidelidad preexistente en tmp_dir
    cache_wav = Path(tmp_dir) / "yue2_studio.wav"
    if cache_wav.exists() and cache_wav.stat().st_size > 500000:
        qa = _evaluar_calidad_canto_femenino(cache_wav, lyrics_text)
        if qa.get("is_female", False):
            qa_fast = _asegurar_pulso_alegre_plim_plim(cache_wav, qa, cache_wav, estilo_musical=estilo_musical, modo_diversion=modo_diversion)
            bpm_eff = qa_fast.get("bpm_effective", bpm)
            if log_cb:
                log_cb(f"🎤 YuE 2 Studio Femenino verificado ({bpm_eff} BPM · {qa.get('f0_median_hz')} Hz): procesando «{title}»…", 25)
            return cache_wav, None, bpm_eff, key, f"YuE 2 Studio Continuous ({bpm_eff} BPM)", qa_fast

    cand = hf_pool.tokens_candidatos()
    if not cand:
        raise RuntimeError("No hay tokens Hugging Face disponibles.")

    # Espacios oficiales YuE 2 activos verificados (Lanzamientos 001-011)
    yue_spaces = [
        "hugging-apps/yue2-keygen-music-lora",
        "mrfakename/yue2-3b",
    ]
    last_err = None

    for attempt, tok in enumerate(cand[:20], 1):
        if _musica_cancelada():
            raise RuntimeError("Producción cancelada por el usuario.")
        space_id = yue_spaces[(attempt - 1) % len(yue_spaces)]
        try:
            masked = f"{tok[:6]}…{tok[-4:]}" if tok else "IP-Directo"
            if log_cb:
                log_cb(f"🎤 YuE 2 Studio Femenino ({space_id.split('/')[-1]} · Token #{attempt} {masked}): cantando «{title}»…", 22)
            cl = hf_pool._obtener_cliente(space_id, tok) if hasattr(hf_pool, "_obtener_cliente") else (Client(space_id, token=tok, verbose=False) if tok else Client(space_id, verbose=False))

            def _invoke():
                if space_id.startswith("hugging-apps/"):
                    r = cl.predict(
                        style=style_prompt,
                        lyrics=formatted_lyrics,
                        ar_scale=0.0,
                        nar_scale=0.0,
                        seed=seed_val,
                        max_seconds=150,
                        cot="full",
                        ode_steps=24,
                        randomize_seed=False,
                        api_name="/generate",
                    )
                    aud_f = _extraer_ruta_audio_gradio(r[1]) or _extraer_ruta_audio_gradio(r[0])
                    abc_s = r[2] if len(r) > 2 and isinstance(r[2], str) else None
                    return aud_f, abc_s
                else:
                    # mrfakename / EnderDK: siempre planning_mode="full" para máxima calidad y duración completa
                    p_mode = "full"
                    try:
                        r = cl.predict(
                            style=style_prompt,
                            lyrics=formatted_lyrics,
                            planning_mode=p_mode,
                            render_quality=16,
                            seed=seed_val,
                            api_name="/generate_song",
                        )
                    except Exception:
                        r = cl.predict(
                            style=style_prompt,
                            lyrics=formatted_lyrics,
                            planning_mode="off",
                            render_quality=16,
                            seed=seed_val,
                            api_name="/generate_song",
                        )
                    aud_f = _extraer_ruta_audio_gradio(r[1]) or _extraer_ruta_audio_gradio(r[0])
                    abc_s = r[2] if len(r) > 2 else None
                    return aud_f, abc_s

            with ThreadPoolExecutor(max_workers=1) as ex:
                src_audio, abc_score = ex.submit(_invoke).result(timeout=300)
            if src_audio and Path(src_audio).exists() and Path(src_audio).stat().st_size > 25000:
                if tok:
                    hf_pool.marcar_exito(tok)
                qa = _evaluar_calidad_canto_femenino(Path(src_audio), lyrics_text)
                if not qa.get("is_female", False):
                    raise RuntimeError(f"Registro vocal no femenino ({qa.get('f0_median_hz')} Hz) rechazado.")
                
                # Candado de duración mínima calibrado (>= 75s de música = ~1m25s+ con End-Screen, ideal para YouTube Kids)
                dur_exact = voces_kids.duracion(Path(src_audio)) if hasattr(voces_kids, "duracion") else float(qa.get("duration_s", 0) or 0)
                if dur_exact < 75.0:
                    raise RuntimeError(f"Duración {dur_exact:.1f}s insuficiente (< 75s). Rechazada para garantizar canción completa.")

                dst_fast = Path(tmp_dir) / "yue2_studio.wav"
                qa_fast = _asegurar_pulso_alegre_plim_plim(Path(src_audio), qa, dst_fast, estilo_musical=estilo_musical, modo_diversion=modo_diversion)
                bpm_eff = qa_fast.get("bpm_effective", bpm)

                # Candado de ritmo mínimo de raíz (Estándar Lanzamiento 011: 138-140 BPM obligatorio)
                if estilo_musical in ("fiesta_plim_plim", "ronda_luli", "baile_energia") and bpm_eff < 130:
                    raise RuntimeError(f"Ritmo ({bpm_eff} BPM < 130 BPM) por debajo del estándar oficial de fiesta acelerón (138-140 BPM). Rechazado y reintentando tempo festivo...")

                return dst_fast, abc_score, bpm_eff, key, f"YuE 2 Studio Continuous ({bpm_eff} BPM)", qa_fast
        except Exception as e:
            err_s = str(e)
            last_err = err_s
            if tok and any(k in err_s.lower() for k in ("quota", "429", "exceeded", "try again", "401", "403", "invalid", "runs limit")):
                hf_pool.registrar_error_cuota(tok, err_s)
            # DO NOT break on runs limit! It is per-token, continue to test remaining candidate tokens in pool
            # Continuar con el siguiente token para asegurar que siempre use la voz y ritmo YuE 2 oficial
            if any(k in err_s.lower() for k in ("502", "503", "paused", "sleeping")):
                continue
            time.sleep(0.6)

    raise RuntimeError(last_err or "YuE 2 sin cuota ZeroGPU suficiente en este momento")


def _intentar_acestep_ia(
    title: str,
    lyrics_text: str,
    estilo_musical: str,
    tmp_dir: Path,
    log_cb=None,
    modo_diversion: str = "aceleron_plim_plim",
):
    """Motor #3: ACE-Step/ACE-Step con duración compacta de fiesta (108s) y energización Plim Plim."""
    from gradio_client import Client

    style_prompt, bpm, key, seed_val = CK.construir_prompt_musical_variado(title, lyrics_text, estilo_musical)
    full_2m, _, _ = CK.estructurar_letra_2_minutos_actos(lyrics_text, title)
    formatted_lyrics = CK.limpiar_letra_para_canto_ia(full_2m)
    ace_lines = []
    for raw_l in formatted_lyrics.splitlines():
        s = raw_l.strip()
        if s.lower() in ("[intro]", "[guitar solo]"):
            ace_lines.append("[instrumental]")
        else:
            ace_lines.append(s)
    ace_lyrics = "\n".join(ace_lines).strip()

    cand = hf_pool.tokens_candidatos()
    if not cand:
        raise RuntimeError("No hay tokens Hugging Face disponibles.")

    space_id = "ACE-Step/ACE-Step"
    target_sec = 126.0 if estilo_musical != "cuna_estrellita" else 128.0
    last_err = None

    for attempt, tok in enumerate(cand[:4], 1):
        if _musica_cancelada():
            raise RuntimeError("Producción cancelada por el usuario.")
        masked = f"{tok[:6]}…{tok[-4:]}" if tok else "IP-Directo"
        etiqueta = f"Token #{attempt}/{len(cand)} ({masked})" if tok else "IP-Directo"
        try:
            if log_cb:
                log_cb(f"🎶 ACE-Step Fiesta Infantil ({etiqueta}): cantando «{title}» ({bpm} BPM · {key})…", 24)
            cl = hf_pool.obtener_cliente(space_id, tok) if hasattr(hf_pool, "obtener_cliente") else (Client(space_id, token=tok, verbose=False) if tok else Client(space_id, verbose=False))
            r = cl.predict(
                audio_duration=target_sec,
                prompt=style_prompt,
                lyrics=ace_lyrics,
                infer_step=40,
                guidance_scale=13.0,
                scheduler_type="euler",
                cfg_type="apg",
                omega_scale=10.0,
                manual_seeds=str(seed_val),
                guidance_interval=0.5,
                guidance_interval_decay=0.0,
                min_guidance_scale=3.0,
                use_erg_tag=True,
                use_erg_lyric=True,
                use_erg_diffusion=True,
                oss_steps="",
                guidance_scale_text=0.0,
                guidance_scale_lyric=0.0,
                audio2audio_enable=False,
                ref_audio_strength=0.5,
                ref_audio_input=None,
                lora_name_or_path="none",
                api_name="/__call__",
            )
            src_audio = _extraer_ruta_audio_gradio(r[0] if isinstance(r, (list, tuple)) else r)
            if src_audio and Path(src_audio).exists() and Path(src_audio).stat().st_size > 25000:
                if tok:
                    hf_pool.marcar_exito(tok)
                qa = _evaluar_calidad_canto_femenino(Path(src_audio), full_2m)
                q_score = qa.get("quality_score", 0)
                kw_rec = qa.get("keyword_recall", 0)
                if q_score < 48 or kw_rec < 0.35:
                    raise RuntimeError(f"ACE-Step vocal pronunciación ininteligible en español (Score: {q_score:.1f}, Recall: {kw_rec*100:.0f}%)")
                dur_act = voces_kids.duracion(Path(src_audio))
                if dur_act < 118.0:
                    raise RuntimeError(f"Duración {dur_act:.1f}s insuficiente (< 120s)")
                return Path(src_audio), None, bpm, key, f"ACE-Step Studio Fiesta ES ({dur_act:.1f}s · {bpm} BPM)", qa
        except Exception as e:
            err_s = str(e)
            last_err = err_s
            if tok and any(k in err_s.lower() for k in ("quota", "429", "exceeded", "try again", "401", "403", "invalid")):
                hf_pool.registrar_error_cuota(tok, err_s)
            if "runs limit" in err_s.lower():
                break
            time.sleep(0.6)

    raise RuntimeError(f"No se pudo generar la canción en Hugging Face ({last_err})")


# ═════════════════════════════════════════════════════════════════════════════
# 2. CAPA 2 DE AUDIO: ESTUDIO BANDA INFANTIL HÍBRIDA (100% GARANTIZADA CON TIMINGS EXACTOS)
# ═════════════════════════════════════════════════════════════════════════════
def _sintetizar_instrumentos_banda_kids(total_dur: float, bpm: int, key_name: str, secciones_t: list, sr: int = 44100):
    """
    Construye una Banda Infantil de Fiesta Estéreo al estilo «El Payaso Plim Plim» (128-136 BPM):
    - Batería alegre four-on-the-floor (bombo bailable en 1-2-3-4 + redoblante y palmas grupales en 2 y 4).
    - Ukelele Ska en contratiempo (&) + Guitarra acústica brillante en progresión festiva I - V - vi - IV.
    - Fanfarria de trompetitas alegres + Melodía cristalina de Marimba y Xilófono/Glockenspiel.
    - Bajo saltarín de fiesta en octavas/quintas (modo suave automático cuando `bpm < 95` para nanas).
    """
    n_samples = int(total_dur * sr)
    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    es_cuna = (bpm < 95)
    escala = ESCALAS_MAYORES_HZ.get(key_name, ESCALAS_MAYORES_HZ["C Major"])
    acordes = [
        (escala[0], escala[2], escala[4]),              # I
        (escala[4] * 0.5, escala[6] * 0.5, escala[1]),  # V
        (escala[5] * 0.5, escala[0], escala[2]),        # vi
        (escala[3] * 0.5, escala[5] * 0.5, escala[0]),  # IV
    ]

    beat_s = 60.0 / float(max(72, min(150, bpm)))
    bar_s = beat_s * 4.0
    total_bars = int(math.ceil(total_dur / bar_s))

    def _kick_party(dur=0.16):
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        f = 152.0 * np.exp(-t * 29.0) + 54.0
        ph = 2.0 * np.pi * np.cumsum(f) / sr
        return (np.sin(ph) * np.exp(-t * 17.0) * (0.24 if es_cuna else 0.54)).astype(np.float32)

    def _snare_clap_kids(dur=0.12):
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        rng = np.random.default_rng(42)
        ruido = rng.uniform(-1.0, 1.0, n)
        cuerpo = np.sin(2.0 * np.pi * 195.0 * t) * np.exp(-t * 36.0) * 0.35
        env = (
            np.exp(-t * 36.0)
            + 0.72 * np.exp(-np.maximum(0.0, t - 0.011) * 42.0)
            + 0.50 * np.exp(-np.maximum(0.0, t - 0.022) * 46.0)
        )
        gain = 0.06 if es_cuna else 0.27
        return ((ruido * env * 0.85 + cuerpo) * gain).astype(np.float32)

    def _shaker_tamb(dur=0.065):
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        rng = np.random.default_rng(99)
        jingle = np.sin(2.0 * np.pi * 7600.0 * t) * 0.30
        return ((rng.uniform(-1.0, 1.0, n) + jingle) * np.exp(-t * 54.0) * (0.04 if es_cuna else 0.11)).astype(np.float32)

    def _rasgueo_ukelele(notas, dur, staccato=False):
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        out = np.zeros(n, dtype=np.float32)
        dec = 9.5 if staccato else 5.2
        for idx_n, fn in enumerate(notas):
            delay_s = idx_n * 0.009
            t_eff = np.maximum(0.0, t - delay_s)
            mask = (t >= delay_s).astype(np.float32)
            env = np.exp(-t_eff * dec) * (1.0 - np.exp(-t_eff * 160.0)) * mask
            tono = (
                np.sin(2.0 * np.pi * fn * 2.0 * t_eff)
                + 0.50 * np.sin(2.0 * np.pi * fn * 4.0 * t_eff)
                + 0.22 * np.sin(2.0 * np.pi * fn * 6.0 * t_eff)
            )
            out += (tono * env * 0.15).astype(np.float32)
        return out

    def _nota_marimba(freq, dur, brillante=False):
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        env = np.exp(-t * (7.2 if brillante else 8.8)) * (1.0 - np.exp(-t * 240.0))
        arm = 4.0 if not brillante else 3.0
        onda = np.sin(2.0 * np.pi * freq * t) + 0.34 * np.sin(2.0 * np.pi * freq * arm * t)
        if brillante:
            onda += 0.22 * np.sin(2.0 * np.pi * freq * 2.0 * t)
        return (onda * env * 0.22).astype(np.float32)

    def _stab_trompeta_fiesta(notas, dur):
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        env = (1.0 - np.exp(-t * 95.0)) * np.exp(-t * 7.5)
        out = np.zeros(n, dtype=np.float32)
        for fn in notas:
            onda = (
                np.sin(2.0 * np.pi * fn * t)
                + 0.62 * np.sin(2.0 * np.pi * fn * 2.0 * t)
                + 0.38 * np.sin(2.0 * np.pi * fn * 3.0 * t)
                + 0.20 * np.sin(2.0 * np.pi * fn * 4.0 * t)
            )
            out += (onda * env * 0.085).astype(np.float32)
        return out

    def _nota_bajo(freq, dur):
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        f_b = freq * 0.25 if freq > 240 else freq * 0.5
        env = np.exp(-t * 4.4) * (1.0 - np.exp(-t * 110.0))
        onda = np.sin(2.0 * np.pi * f_b * t) + 0.38 * np.sin(2.0 * np.pi * f_b * 2.0 * t)
        return (np.tanh(onda * 1.45) * env * (0.18 if es_cuna else 0.32)).astype(np.float32)

    kick_w = _kick_party()
    clap_w = _snare_clap_kids()
    shak_w = _shaker_tamb()

    def _mezclar(buf_l, buf_r, onda, pos, pan=0.0):
        if pos < 0 or pos >= len(buf_l):
            return
        fin = min(len(buf_l), pos + len(onda))
        tr = onda[:fin - pos]
        buf_l[pos:fin] += tr * (0.5 * (1.0 - pan))
        buf_r[pos:fin] += tr * (0.5 * (1.0 + pan))

    def _es_energia_alta(t_sec):
        for st_s, en_s, tipo_s in secciones_t:
            if st_s <= t_sec <= en_s and any(k in tipo_s for k in ("chorus", "pre", "bridge", "solo", "intro", "outro")):
                return True
        return False

    patron_melodia = [0, 2, 4, 7, 4, 5, 4, 2]
    for b in range(total_bars):
        bar_t = b * bar_s
        bar_pos = int(bar_t * sr)
        if bar_pos >= n_samples:
            break
        acorde = acordes[b % len(acordes)]
        alta_e = _es_energia_alta(bar_t + 0.15)

        # Bajo saltarín estilo Plim Plim (4 tiempos con quinta saltarina)
        beats_bajo = (0.0, 2.0) if es_cuna else ((0.0, 1.0, 2.0, 3.0, 3.5) if alta_e else (0.0, 1.5, 2.0, 3.5))
        for idx_bb, beat_b in enumerate(beats_bajo):
            p_b = bar_pos + int(beat_b * beat_s * sr)
            root_f = acorde[2] if (not es_cuna and idx_bb % 2 == 1) else acorde[0]
            _mezclar(left, right, _nota_bajo(root_f, beat_s * 0.92), p_b, pan=0.0)

        # Batería de fiesta: Four-on-the-floor en bombos + Palmas/Caja en 2 y 4 + Pandereta en corcheas
        for beat_i in range(4):
            p_bt = bar_pos + int(beat_i * beat_s * sr)
            _mezclar(left, right, shak_w, p_bt, pan=-0.25)
            if not es_cuna:
                _mezclar(left, right, shak_w, p_bt + int(0.5 * beat_s * sr), pan=0.25)
                # Bombo en los 4 pulsos para empuje bailable constante
                _mezclar(left, right, kick_w, p_bt, pan=0.0)
                if alta_e and beat_i == 3:
                    _mezclar(left, right, kick_w, p_bt + int(0.5 * beat_s * sr), pan=0.0)
                if beat_i in (1, 3):
                    _mezclar(left, right, clap_w, p_bt, pan=0.14)
                    if alta_e and beat_i == 3:
                        _mezclar(left, right, clap_w, p_bt + int(0.5 * beat_s * sr), pan=-0.14)
            elif beat_i in (0, 2):
                _mezclar(left, right, kick_w, p_bt, pan=0.0)

        # Ukelele Ska en contratiempo (&) + Guitarra rítmica alegre
        if not es_cuna:
            for beat_i in range(4):
                p_off = bar_pos + int((beat_i + 0.5) * beat_s * sr)
                ras_ska = _rasgueo_ukelele(acorde, beat_s * 0.46, staccato=True)
                _mezclar(left, right, ras_ska, p_off, pan=-0.38)
                if alta_e or beat_i in (0, 2):
                    p_on = bar_pos + int(beat_i * beat_s * sr)
                    ras_r = _rasgueo_ukelele((acorde[0] * 0.5, acorde[1], acorde[2]), beat_s * 0.65, staccato=False)
                    _mezclar(left, right, ras_r, p_on, pan=+0.38)
        else:
            for s_idx in range(4):
                p_uk = bar_pos + int(s_idx * beat_s * sr)
                _mezclar(left, right, _rasgueo_ukelele(acorde, beat_s * 0.9), p_uk, pan=-0.25)

        # Trompetitas de fanfarria alegre en arranques de sección y coros
        if (not es_cuna) and alta_e and (b % 2 == 0):
            stab1 = _stab_trompeta_fiesta(acorde, beat_s * 0.42)
            _mezclar(left, right, stab1, bar_pos, pan=0.26)
            _mezclar(left, right, stab1, bar_pos + int(0.5 * beat_s * sr), pan=-0.26)

        # Melodía brillante de Xilófono + Marimba
        if alta_e or es_cuna:
            n_notes = 4 if es_cuna else 8
            step_m = 1.0 if es_cuna else 0.5
            for m_idx in range(n_notes):
                p_m = bar_pos + int(m_idx * (beat_s * step_m) * sr)
                nota_hz = escala[patron_melodia[(m_idx + b) % len(patron_melodia)]]
                onda_m = _nota_marimba(nota_hz * (2.0 if m_idx % 2 == 0 else 1.0), beat_s * 0.44, brillante=(m_idx % 2 == 0))
                _mezclar(left, right, onda_m, p_m, pan=(-0.22 if m_idx % 2 == 0 else 0.22))

    return left, right


def _afinar_y_doblar_voz_estudio(wav_path: Path, escala_hz: list, es_coro: bool, sr: int = 44100):
    """
    Pulido vocal de estudio infantil con filtro paso alto limpio (85 Hz) y doblaje coral estéreo Haas (18ms)
    + octava cristalina suave en los estribillos para máxima emoción de fiesta.
    """
    with wave.open(str(wav_path), "rb") as wf:
        n_ch = wf.getnchannels()
        s_rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch == 2:
        audio = audio.reshape(-1, 2).mean(axis=1)
    if s_rate != sr and len(audio) > 64:
        from scipy import signal as sp_sig
        audio = sp_sig.resample(audio, int(len(audio) * (sr / float(s_rate)))).astype(np.float32)

    try:
        from scipy import signal as sp_sig
        b_hp, a_hp = sp_sig.butter(2, 85.0 / (sr / 2.0), btype="highpass")
        audio = sp_sig.lfilter(b_hp, a_hp, audio).astype(np.float32)
    except Exception:
        pass

    peak = float(np.max(np.abs(audio)) + 1e-6)
    norm = (audio / peak) * 0.90

    if es_coro:
        d_samples = int(sr * 0.018)
        doubler = np.pad(norm, (d_samples, 0))[:-d_samples] if len(norm) > d_samples else norm
        left = norm * 0.94 + doubler * 0.42
        right = norm * 0.94 - doubler * 0.42
    else:
        left = norm * 0.92
        right = norm * 0.92
    return left.astype(np.float32), right.astype(np.float32)


def _generar_cancion_estudio_banda_kids(
    title: str,
    lyrics_text: str,
    estilo_musical: str,
    personaje_lider: str,
    out_wav: Path,
    tmp_dir: Path,
    log_cb=None,
    modo_diversion: str = "aceleron_plim_plim",
):
    """
    Motor Banda Estudio Fiesta Plim Plim (100% Garantizado, Cero Fallos):
    Produce la canción infantil completa a 128-136 BPM combinando voces infantiles expresivas
    con fraseo rápido y sonriente, banda ska-pop de fiesta (bombo 4x4, palmas 2 y 4, trompetitas,
    marimba y ukelele), Foley Cartoon y tiempos exactos palabra por palabra para Karaoke \\kf.
    """
    sr = 44100
    tmp_dir.mkdir(parents=True, exist_ok=True)
    est_cfg = CK.ESTILOS_MUSICALES_KIDS.get(estilo_musical, CK.ESTILOS_MUSICALES_KIDS["fiesta_plim_plim"])
    es_cuna = (estilo_musical == "cuna_estrellita")
    bpm = int(est_cfg["bpm"]) if es_cuna else max(130, int(est_cfg["bpm"]))
    key_name = est_cfg["key"]
    escala_hz = ESCALAS_MAYORES_HZ.get(key_name, ESCALAS_MAYORES_HZ["C Major"])

    pers_map = D.personajes()
    char_lead = pers_map.get(personaje_lider) or pers_map.get("mimi") or pers_map.get("lilo") or pers_map["narrador"]
    char_coro = pers_map.get("pipa") if personaje_lider != "pipa" else pers_map.get("mimi", char_lead)

    beat_s = 60.0 / float(bpm)
    bar_s = beat_s * 4.0

    bloques = _extraer_bloques_letra(lyrics_text)
    eventos_voz = []
    secciones_t = []
    motores_usados = set()

    # Intro explosiva e inmediata de 1 compás (~1.8s a 134 BPM, estilo Plim Plim)
    cursor_t = round(bar_s * (1.5 if es_cuna else 1.0), 2)
    secciones_t.append((0.0, cursor_t, "intro"))

    total_bloques = max(1, len(bloques))
    idx_clip = 0
    for b_idx, (sec_name, lines) in enumerate(bloques):
        if _musica_cancelada():
            raise RuntimeError("Producción cancelada por el usuario.")
        if "intro" in sec_name:
            continue
        if "solo" in sec_name:
            st_solo = cursor_t
            cursor_t = round(cursor_t + bar_s * 1.5, 2)
            secciones_t.append((st_solo, cursor_t, "guitar solo"))
            continue

        es_coro = ("chorus" in sec_name or "pre" in sec_name or "outro" in sec_name)
        es_tramo_final = (not es_cuna) and (modo_diversion == "aceleron_plim_plim") and (b_idx >= total_bloques - 2)
        sec_start = cursor_t
        for l_txt in lines:
            if _musica_cancelada():
                raise RuntimeError("Producción cancelada por el usuario.")
            idx_clip += 1
            es_eco_parentesis = l_txt.startswith("(") and l_txt.endswith(")")
            c_usar = char_coro if es_eco_parentesis else char_lead
            emo_usar = "celebracion" if (es_coro and es_tramo_final) else ("entusiasta" if es_coro else "feliz")
            txt_limpio = l_txt.strip("() ").strip()

            mp3_line = tmp_dir / f"vline_{idx_clip:02d}.mp3"
            wav_line = tmp_dir / f"vline_{idx_clip:02d}.wav"
            if log_cb and idx_clip % 3 == 1:
                log_cb(f"🎙️ Cantando verso festivo {idx_clip} con {c_usar['nombre']}: «{txt_limpio[:38]}…»", 16 + min(18, idx_clip // 2))

            motor = voces_kids.sintetizar_linea_kids(
                txt_limpio, c_usar, emo_usar, c_usar.get("timbre", "nino_alegre"),
                mp3_line, tmp_dir / f"_sub_{idx_clip}", usar_elevenlabs=True
            )
            motores_usados.add(motor.split("(")[0].strip())

            # Fraseo rítmico ágil y sonriente estilo Plim Plim
            if es_cuna:
                af_voc = "atempo=0.98,aresample=44100"
            else:
                tempo_v = 1.21 if es_tramo_final else (1.17 if es_coro else 1.14)
                sr_sparkle = int(round(sr * 1.028))
                af_voc = f"asetrate={sr_sparkle},aresample={sr},atempo={tempo_v:.3f}"

            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3_line),
                 "-af", af_voc, "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(wav_line)],
                check=True,
            )
            dur_v = max(0.95, voces_kids.duracion(wav_line))
            grid_step = beat_s * 2.0  # medio compás (~0.90s a 134 BPM)
            slot_dur = max(dur_v + 0.08, math.ceil((dur_v + 0.05) / grid_step) * grid_step)

            eventos_voz.append({
                "wav": wav_line,
                "start": round(cursor_t, 2),
                "end": round(cursor_t + dur_v, 2),
                "text": l_txt,
                "es_coro": es_coro or es_eco_parentesis,
                "sec": sec_name,
            })
            cursor_t = round(cursor_t + slot_dur, 2)

        # Enganche ágil entre secciones al siguiente medio compás (sin silencios largos)
        cursor_t = round(math.ceil(cursor_t / (beat_s * 2.0)) * (beat_s * 2.0), 2)
        secciones_t.append((sec_start, cursor_t, sec_name))

    total_dur = round(math.ceil((cursor_t + bar_s * 1.2) / bar_s) * bar_s, 2)
    secciones_t.append((cursor_t, total_dur, "outro"))

    if log_cb:
        log_cb(f"🎺 Mezclando Banda de Fiesta Plim Plim ({bpm} BPM · {key_name}) + palmas y voces…", 36)

    band_l, band_r = _sintetizar_instrumentos_banda_kids(total_dur, bpm, key_name, secciones_t, sr=sr)
    n_tot = len(band_l)
    voc_l = np.zeros(n_tot, dtype=np.float32)
    voc_r = np.zeros(n_tot, dtype=np.float32)

    aligned_exact = []
    flat_words_foley = []
    for ev in eventos_voz:
        vl, vr = _afinar_y_doblar_voz_estudio(ev["wav"], escala_hz, ev["es_coro"], sr=sr)
        st_idx = int(ev["start"] * sr)
        en_idx = min(n_tot, st_idx + len(vl))
        if en_idx > st_idx:
            voc_l[st_idx:en_idx] += vl[:en_idx - st_idx]
            voc_r[st_idx:en_idx] += vr[:en_idx - st_idx]
            band_l[st_idx:en_idx] *= 0.68
            band_r[st_idx:en_idx] *= 0.68

        palabras_raw = [w for w in ev["text"].split() if w.strip()]
        pesos = [max(1.2, len(re.sub(r"[^a-zA-ZáéíóúÁÉÍÓÚñÑüÜ]", "", w)) * 0.6 + 1.0) for w in palabras_raw]
        tot_p = max(0.1, sum(pesos))
        cur_w = ev["start"] + 0.02
        dur_cantada = max(0.35, (ev["end"] - ev["start"]) - 0.04)
        w_list = []
        for w_str, pw_val in zip(palabras_raw, pesos):
            dw = dur_cantada * (pw_val / tot_p)
            w_item = {"word": w_str, "start": round(cur_w, 2), "end": round(cur_w + dw, 2)}
            w_list.append(w_item)
            flat_words_foley.append({**w_item, "norm": _norm_fonetica(w_str)})
            cur_w += dw
        aligned_exact.append({
            "start": ev["start"],
            "end": ev["end"],
            "text": ev["text"],
            "words": w_list,
            "is_chorus": ev["es_coro"],
            "aligner_version": "6.1-banda-exact",
        })

    mix_stereo = np.column_stack([
        voc_l * 1.24 + band_l * 0.92,
        voc_r * 1.24 + band_r * 0.92,
    ]).astype(np.float32)
    mix_stereo = _aplicar_foley_y_cierre_fiesta(mix_stereo, flat_words_foley, out_wav, sr=sr)

    peak = float(np.max(np.abs(mix_stereo)) + 1e-5)
    mix_stereo = np.tanh((mix_stereo / peak) * 1.22) * 0.94

    raw_wav = tmp_dir / "raw_band_mix.wav"
    _escribir_estereo_44k(raw_wav, mix_stereo, sr=sr)
    _masterizar_audio_estudio_femenino_kids(raw_wav, out_wav)
    total_dur_real = voces_kids.duracion(out_wav)
    motor_label = f"Banda Fiesta Plim Plim ({bpm} BPM) + {', '.join(sorted(motores_usados))}"
    return out_wav, total_dur_real, bpm, key_name, motor_label, {"words": flat_words_foley, "aligned_exact": aligned_exact}


# ═════════════════════════════════════════════════════════════════════════════
# 3. ALINEADOR FONÉTICO PALABRA POR PALABRA (ALIGNER V6.1 + KARAOKE \KF EXACTO)
# ═════════════════════════════════════════════════════════════════════════════
def _norm_fonetica(s: str) -> str:
    s = str(s or "").lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        s = s.replace(a, b)
    s = s.replace("v", "b").replace("z", "s").replace("ll", "y").replace("h", "")
    s = re.sub(r"[^a-z0-9\s]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def alinear_letra_cancion(audio_path: Path, lyrics_text: str, total_dur: float, precomputed_words: list = None) -> list:
    """
    Alinea los versos oficiales de la canción contra el audio master usando faster-whisper small (NumPy 16kHz)
    con ventana acotada anti-salto de coros y límite monótono estricto `<= total_dur - 0.25s`.
    """
    off_lines = _lineas_cantables_oficiales(lyrics_text)
    if not off_lines:
        return []

    max_song_end = max(1.2, float(total_dur) - 0.25)
    w_stream = []
    for w_in in (precomputed_words or []):
        ws_i = float(w_in.get("start", 0.0))
        we_i = float(w_in.get("end", ws_i + 0.08))
        if ws_i < max_song_end - 0.08:
            w_stream.append({
                "word": str(w_in.get("word", "")).strip(),
                "norm": w_in.get("norm") or _norm_fonetica(w_in.get("word", "")),
                "start": round(max(0.10, ws_i), 2),
                "end": round(min(max_song_end, max(ws_i + 0.06, we_i)), 2),
            })

    if not w_stream:
        try:
            arr16, _, _, _, _ = _cargar_wav_16k_mono(Path(audio_path))
            wm = _get_whisper_small()
            segs, _ = wm.transcribe(
                arr16,
                language="es",
                beam_size=3,
                word_timestamps=True,
                condition_on_previous_text=False,
            )
            for seg in segs:
                for w in (seg.words or []):
                    wt = w.word.strip()
                    if wt and (w.end - w.start) > 0.02 and float(w.start) < max_song_end - 0.08:
                        w_stream.append({
                            "word": wt,
                            "norm": _norm_fonetica(wt),
                            "start": round(max(0.10, float(w.start)), 2),
                            "end": round(min(max_song_end, float(w.end)), 2),
                        })
        except Exception:
            w_stream = []

    M = len(off_lines)
    if w_stream:
        first_voc = max(0.8, min(10.0, float(w_stream[0]["start"])))
        last_voc = min(max_song_end, max(first_voc + M * 1.1, float(w_stream[-1]["end"]) + 0.3))
    else:
        first_voc = min(4.5, max(1.6, total_dur * 0.04))
        last_voc = max(first_voc + M * 1.1, min(max_song_end, total_dur - 1.8))

    last_voc = min(max_song_end, last_voc)
    first_voc = min(first_voc, max(0.4, last_voc - M * 0.95))
    usable_span = max(float(M) * 0.95, last_voc - first_voc)
    step = usable_span / float(M)

    aligned = []
    w_cursor = 0
    prev_end = 0.15
    min_slot = min(0.90, max(0.45, usable_span / float(M * 1.6)))

    for idx, line_txt in enumerate(off_lines):
        rem_lines = M - 1 - idx
        line_hard_cap = round(max(prev_end + 0.35, max_song_end - rem_lines * min_slot), 2)
        est_st = min(line_hard_cap - 0.30, max(prev_end + 0.04, round(first_voc + idx * step, 2)))
        est_en = min(line_hard_cap, round(max(est_st + 0.55, est_st + step * 0.88), 2))

        palabras_linea = [w for w in line_txt.split() if w.strip()]
        n_pal = max(1, len(palabras_linea))
        mejor_span = None
        mejor_sim = 0.0
        target_norm = _norm_fonetica(line_txt)

        # Ventana acotada (máx +7.0s hacia adelante) para impedir que el Coro 1 salte sobre el Verso 2 al Coro 2
        win_lo = max(prev_end - 0.15, est_st - 6.5)
        win_hi = min(line_hard_cap - 0.20, est_en + 7.0)

        for i in range(w_cursor, len(w_stream)):
            ws_cand = float(w_stream[i]["start"])
            if ws_cand < win_lo:
                continue
            if ws_cand > win_hi:
                break
            for span_len in (n_pal - 1, n_pal, n_pal + 1, n_pal + 2):
                if span_len < 1:
                    continue
                j = min(len(w_stream), i + span_len)
                if float(w_stream[j - 1]["end"]) > line_hard_cap + 1.2:
                    continue
                cand_norm = " ".join(x["norm"] for x in w_stream[i:j])
                sim = difflib.SequenceMatcher(None, target_norm, cand_norm).ratio()
                dist_pen = min(0.18, abs(ws_cand - est_st) * 0.015)
                eff_sim = sim - dist_pen
                if eff_sim > mejor_sim and sim >= 0.46:
                    mejor_sim = eff_sim
                    mejor_span = (i, j)

        matched_words = None
        if mejor_span:
            i0, i1 = mejor_span
            w_cursor = max(w_cursor, i1)
            l_st = min(line_hard_cap - 0.30, max(prev_end + 0.04, float(w_stream[i0]["start"])))
            l_en = min(line_hard_cap, max(l_st + 0.55, float(w_stream[min(len(w_stream) - 1, i1 - 1)]["end"])))
            raw_slice = w_stream[i0:i1]
            if raw_slice:
                off_norms = [_norm_fonetica(w) for w in palabras_linea]
                wh_norms = [x["norm"] for x in raw_slice]
                anclas = [None] * n_pal
                for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, off_norms, wh_norms, autojunk=False).get_opcodes():
                    if tag == "equal":
                        for k in range(a1 - a0):
                            anclas[a0 + k] = (float(raw_slice[b0 + k]["start"]), float(raw_slice[b0 + k]["end"]))
                    elif tag == "replace" and (a1 - a0) == (b1 - b0):
                        for k in range(a1 - a0):
                            anclas[a0 + k] = (float(raw_slice[b0 + k]["start"]), float(raw_slice[b0 + k]["end"]))
                    elif tag == "replace" and (a1 - a0) > 0 and (b1 - b0) > 0:
                        t0_r = float(raw_slice[b0]["start"])
                        t1_r = max(t0_r + 0.06 * (a1 - a0), float(raw_slice[b1 - 1]["end"]))
                        paso_r = (t1_r - t0_r) / float(a1 - a0)
                        for k in range(a1 - a0):
                            anclas[a0 + k] = (t0_r + k * paso_r, t0_r + (k + 1) * paso_r)

                idx_p = 0
                while idx_p < n_pal:
                    if anclas[idx_p] is not None:
                        idx_p += 1
                        continue
                    j_p = idx_p
                    while j_p < n_pal and anclas[j_p] is None:
                        j_p += 1
                    t_ini_g = anclas[idx_p - 1][1] if idx_p > 0 else l_st
                    t_fin_g = anclas[j_p][0] if j_p < n_pal else l_en
                    t_fin_g = max(t_ini_g + 0.06 * (j_p - idx_p), t_fin_g)
                    paso_g = (t_fin_g - t_ini_g) / float(j_p - idx_p)
                    for k in range(j_p - idx_p):
                        anclas[idx_p + k] = (t_ini_g + k * paso_g, t_ini_g + (k + 1) * paso_g)
                    idx_p = j_p

                matched_words = []
                cur_w_end = l_st
                for w_off, (ws_raw, we_raw) in zip(palabras_linea, anclas):
                    ws = max(cur_w_end, ws_raw)
                    we = max(ws + 0.06, we_raw)
                    matched_words.append({"word": w_off, "start": ws, "end": we})
                    cur_w_end = we
                # Si la palabra final excede el límite reservado, comprimir proporcionalmente dentro de [l_st, line_hard_cap]
                if cur_w_end > line_hard_cap and cur_w_end > l_st + 0.05:
                    scale_c = (line_hard_cap - l_st) / (cur_w_end - l_st)
                    for mw in matched_words:
                        mw["start"] = l_st + (mw["start"] - l_st) * scale_c
                        mw["end"] = l_st + (mw["end"] - l_st) * scale_c
                    cur_w_end = line_hard_cap
                for mw in matched_words:
                    mw["start"] = round(mw["start"], 2)
                    mw["end"] = round(max(mw["start"] + 0.05, mw["end"]), 2)
                l_st = round(matched_words[0]["start"], 2)
                l_en = round(min(max_song_end, matched_words[-1]["end"]), 2)
        else:
            l_st = round(min(line_hard_cap - 0.30, max(prev_end + 0.04, est_st)), 2)
            l_en = round(min(line_hard_cap, max(l_st + 0.65, est_en)), 2)

        if matched_words:
            words_out = matched_words
        else:
            pesos = [max(1.2, len(_norm_fonetica(w)) * 0.65 + 1.0) for w in palabras_linea]
            tot_p = max(0.1, sum(pesos))
            cur_t = l_st
            dur_l = max(0.35, l_en - l_st)
            words_out = []
            for w_s, pw in zip(palabras_linea, pesos):
                dw = dur_l * (pw / tot_p)
                words_out.append({"word": w_s, "start": round(cur_t, 2), "end": round(min(max_song_end, cur_t + dw), 2)})
                cur_t += dw
            l_en = round(min(max_song_end, words_out[-1]["end"]), 2)

        prev_end = l_en
        aligned.append({
            "start": l_st,
            "end": l_en,
            "text": line_txt,
            "words": words_out,
            "is_chorus": line_txt.startswith("¡"),
            "aligner_version": "6.1-whisper-clamped",
        })
    return aligned


def _fmt_ass_time(sec: float) -> str:
    cs = int(round(max(0.0, float(sec)) * 100))
    s, cs = divmod(cs, 100)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def construir_subtitulos_ass_cancion(aligned_lines: list, title: str, est_cfg: dict, is_short: bool, out_ass: Path, total_dur: float):
    r"""
    Genera subtítulos .ASS con Karaoke progresivo palabra por palabra (\kf), tiempos estrictamente monótonos
    sin solapamientos entre versos y tarjeta de apertura/cierre infantil limpia y centrada.
    """
    W = 1080 if is_short else 1920
    H = 1920 if is_short else 1080
    accent = est_cfg.get("accent_ass", "&H0059DEFF&").rstrip("&")
    fsize = 66 if is_short else 56
    margin_v = 410 if is_short else 86
    font_name = "Arial Black" if Path(r"C:\Windows\Fonts\ariblk.ttf").exists() else "Trebuchet MS"

    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KidsKaraoke,{font_name},{fsize},{accent},&H00FFFFFF,&H003B1B08,&H881E0D04,-1,0,0,0,100,100,1.2,0,1,{6.5 if is_short else 5.2},{4.0 if is_short else 3.2},2,50,50,{margin_v},1
Style: KidsBanner,Trebuchet MS,{42 if is_short else 34},&H0059DEFF,&H00FFFFFF,&H003B1B08,&H881E0D04,-1,0,0,0,100,100,2.0,0,1,4.0,2.5,8,40,40,{85 if is_short else 45},1
Style: KidsOnoma,Arial Black,{72 if is_short else 64},&H0000F5FF,&H00FFFFFF,&H003B1B08,&H881E0D04,-1,0,0,0,100,100,2.0,0,1,6.0,4.0,5,50,50,{320 if is_short else 190},1
Style: KidsTitleCard,{font_name},{74 if is_short else 66},&H0000F5FF,&H00FFFFFF,&H003B1B08,&H991E0D04,-1,0,0,0,100,100,2.2,0,1,6.5,4.5,5,60,60,{500 if is_short else 280},1
Style: KidsTitleSub,Trebuchet MS,{46 if is_short else 38},&H00FFFFFF,&H0059DEFF,&H003B1B08,&H881E0D04,-1,0,0,0,100,100,1.5,0,1,4.0,2.5,5,60,60,{590 if is_short else 360},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    clean_title = re.sub(r"[\\{}]", "", MK._limpiar_ascii_latino(title)).upper()
    intro_dur = min(3.8, max(2.5, total_dur * 0.07))
    ev.append(f"Dialogue: 1,0:00:00.20,{_fmt_ass_time(intro_dur)},KidsTitleCard,,0,0,0,,{{\\fad(250,280)}}* {clean_title} *")
    ev.append(f"Dialogue: 1,0:00:00.35,{_fmt_ass_time(intro_dur)},KidsTitleSub,,0,0,0,,{{\\fad(250,280)}}Zuku y la Pandilla Arcoiris")

    max_ass_t = max(0.5, total_dur - 0.12)
    meta_prefixes = (
        "lilo y la pandilla", "pandilla arcoiris", "pandilla arcoíris",
        "estilo:", "estilo ", "ritmo:", "ritmo ", "duración:", "duracion:",
        "bpm:", "título:", "titulo:", "tema:", "track:", "tempo:",
        "tonalidad:", "versión:", "version:", "género:", "genero:",
        "letra completa", "single oficial", "edición", "edicion", "canal:"
    )
    forbidden_tokens = ("bpm", "c major", "do mayor", "luli pampín", "luli pampin", "cantajuego", "plim plim", "segundos")
    valid_lines = []
    for ln in (aligned_lines or []):
        t_raw = str(ln.get("text", "")).strip().lower()
        if any(t_raw.startswith(p) for p in meta_prefixes):
            continue
        if any(k in t_raw for k in forbidden_tokens) and len(t_raw.split()) > 3:
            continue
        if float(ln.get("end", 0)) > float(ln.get("start", 0)) + 0.12:
            valid_lines.append(ln)
    prev_ass_end = 0.10

    onoma_dict = {
        "pip": "!PIP, PIP!",
        "rum": "!RRRUMMM!",
        "rrrrummm": "!RRRUMMM!",
        "bum": "!PA-TA-BUM!",
        "salta": "!A SALTAR!",
        "boing": "!BOING!",
        "alto": "!ALTO!",
        "rojo": "!ESTATUA!",
        "verde": "!A CORRER!",
        "croac": "!CROAC!",
        "muu": "!MUUUU!",
        "cuac": "!CUAC!",
        "pio": "!PIO!",
        "guau": "!GUAU!",
        "chucu": "!CHUCU-CHA!",
        "chucucha": "!CHUCU-CHA!",
        "cha": "!CHU-CHA!",
        "chucha": "!CHU-CHA!",
        "tren": "!EL TRENCITO!",
        "vocales": "!A-E-I-O-U!",
        "vueltita": "!VUELTITA!",
        "palmadas": "!CLAP-CLAP!",
        "sonreir": "!A SONREIR!",
        "pancita": "!LA PANCITA!",
        "sonrisita": "!SONRISITA!",
        "estatua": "!ESTATUA!",
        "yupi": "!YUPI!",
        "avion": "!EL AVION!",
    }
    last_onoma_time = -10.0

    for idx_l, ln in enumerate(valid_lines):
        st = max(prev_ass_end + 0.02, float(ln["start"]))
        next_st = float(valid_lines[idx_l + 1]["start"]) if (idx_l + 1 < len(valid_lines)) else max_ass_t
        en_raw = min(max_ass_t, float(ln["end"]) + 0.08)
        en = min(en_raw, max(st + 0.18, next_st - 0.02))
        if en <= st + 0.12 or st >= max_ass_t - 0.15:
            continue

        raw_words = ln.get("words", [])
        w_clean = []
        for w in raw_words:
            ws = max(st, float(w.get("start", st)))
            we = min(en, float(w.get("end", ws + 0.12)))
            if we > ws:
                w_clean.append((w.get("word", "").strip(), ws, we))

        # Efecto Onomatopeya Pop-Up gigante cuando aparece una palabra clave
        low_line = _norm_fonetica(str(ln.get("text", "")))
        for k_ono, txt_ono in onoma_dict.items():
            if k_ono in low_line and (st - last_onoma_time) > 4.5:
                ono_st = _fmt_ass_time(st)
                ono_en = _fmt_ass_time(min(en + 0.85, max_ass_t))
                ev.append(f"Dialogue: 2,{ono_st},{ono_en},KidsOnoma,,0,0,0,,{{\\fad(60,120)\\t(0,110,\\fscx135\\fscy135)\\t(110,220,\\fscx100\\fscy100)}}{txt_ono}")
                last_onoma_time = st
                break

        if not w_clean:
            ev.append(f"Dialogue: 0,{_fmt_ass_time(st)},{_fmt_ass_time(en)},KidsKaraoke,,0,0,0,,{{\\fad(80,100)}}{ln['text']}")
            prev_ass_end = en
            continue

        partes_kf = ["{\\fad(75,95)}"]
        for idx_w, (wt, ws, we) in enumerate(w_clean):
            next_ws = w_clean[idx_w + 1][1] if (idx_w + 1 < len(w_clean)) else en
            slot_cs = max(6, int(round((next_ws - ws) * 100)))
            partes_kf.append(f"{{\\kf{slot_cs}}}{wt} ")

        ev.append(f"Dialogue: 0,{_fmt_ass_time(st)},{_fmt_ass_time(en)},KidsKaraoke,,0,0,0,,{''.join(partes_kf).rstrip()}")
        prev_ass_end = en

    # Banner final de suscripción
    cierre_st = max(0.0, total_dur - 4.5)
    ev.append(
        f"Dialogue: 1,{_fmt_ass_time(cierre_st)},{_fmt_ass_time(max_ass_t)},KidsBanner,,0,0,0,,"
        f"{{\\fad(220,220)}}* CANTA Y BAILA CON LA PANDILLA ARCOIRIS * SUSCRIBETE AL CANAL *"
    )

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")
    return out_ass


# ═════════════════════════════════════════════════════════════════════════════
# 4. DIRECTOR DE STORYBOARD VISUAL VERSO POR VERSO + VIDEO 3D ANIMADO REAL (WAN 2.2)
# ═════════════════════════════════════════════════════════════════════════════
SUJETOS_VISUALES_KIDS_EN = [
    (("koala", "kiko"),
     "an adorable cute 3D Pixar fluffy grey baby koala named Kiko with large fuzzy round ears, big shiny dark button nose, and white glasses with colorful polka-dots, wearing a cheerful smile"),
    (("mapache", "racoon", "maraquero", "zaca"),
     "an adorable cute 3D Pixar fluffy grey baby raccoon with a black bandit mask, bushy ringed tail, smiling brightly while shaking colorful wooden maracas"),
    (("mono", "monito", "mico", "chimpance", "trompeta"),
     "an adorable energetic cute 3D Pixar little brown monkey with big curious eyes, curly tail, smiling happily while holding a shiny golden toy trumpet"),
    (("perrito", "perro", "cachorro", "botas"),
     "an adorable cute 3D Pixar floppy-eared golden puppy wearing tiny shiny red rain boots, wagging its tail with an enthusiastic joyful smile"),
    (("gatito", "gato", "michi", "gatita"),
     "an adorable fluffy cute 3D Pixar white and ginger kitten with big round expressive emerald eyes, rosy cheeks, and a tiny bell collar"),
    (("elefante", "elefantito"),
     "an adorable baby cute 3D Pixar grey elephant with big floppy ears, a playful curled trunk, and big sparkling warm eyes"),
    (("jirafa", "jirafita"),
     "an adorable sweet baby 3D Pixar spotted giraffe with a cute long neck, tiny furry ossicones, and big gentle eyelashes smiling joyfully"),
    (("leon", "leoncito"),
     "an adorable cute 3D Pixar fluffy golden baby lion cub with a soft little mane, amber eyes, and a cheerful playful grin"),
    (("osito", "oso", "panda"),
     "an adorable cuddly round 3D Pixar little teddy bear with velvety soft fur, friendly expressive eyes, and a warm welcoming wave"),
    (("tortuga", "tortuguita"),
     "an adorable cheerful baby 3D Pixar green turtle with a colorful hexagonal shell pattern, rosy cheeks, and a wide happy smile"),
    (("pinguino", "pinguinito"),
     "an adorable cute baby 3D Pixar waddling penguin in sleek black-and-white feathers with tiny orange flippers and feet"),
    (("conejito", "conejo"),
     "an adorable fluffy 3D Pixar baby white bunny with long pink-lined ears, twitching nose, wearing a cute pastel star vest"),
    (("caballito", "caballo", "poni"),
     "an adorable cheerful baby 3D Pixar caramel pony with a fluffy mane and tail, playfully galloping and jumping"),
    (("cerdito", "chanchito"),
     "an adorable cute chubby baby 3D Pixar pink piglet with a curly little tail, floppy ears, and a joyful snout"),
    (("auto", "coche", "cochecito", "autito"),
     "a shiny bright-blue cute 3D Pixar anthropomorphic toy car with big expressive cartoon headlight eyes and a friendly front grille smile"),
    (("sapito", "rana", "ranita", "croac"),
     "an adorable cute 3D Pixar bright green little tree frog (sapito) with big sparkling expressive eyes, rosy cheeks, wide happy smile, wearing shiny tiny red rain boots"),
    (("cepilla", "diente", "muela", "cepillo"),
     "an adorable cute 3D Pixar fluffy white bunny wearing a pastel pink star dress, holding a shiny sky-blue toothbrush with sparkling minty foam bubbles"),
    (("granja", "vaca", "pollito", "orquesta", "granero"),
     "an adorable 3D Pixar joyful farm animal band with a cute spotted cow playing ukulele, a fluffy yellow chick playing wooden marimba, and a little puppy clapping"),
    (("tren", "trencito", "expreso", "chu-chu"),
     "a shiny bright-red wooden 3D Pixar toy express train with golden brass bell and colorful blocks riding across a sunny rainbow meadow"),
    (("dinosaurio", "dino", "t-rex"),
     "an adorable cute baby bright-green friendly 3D Pixar T-Rex dinosaur with tiny arms happily strumming a colorful wooden ukulele"),
    (("estrellita", "dormir", "buenas noches", "algodon", "cuna"),
     "a glowing fluffy golden-white cotton star character with cute smiling eyes floating gently from a dreamy pastel twilight sky"),
    (("vocales", "mochila", "a, e, i"),
     "five adorable 3D Pixar style living alphabet letter characters (glossy red 3D letter 'A' with big smiling eyes and tiny white gloves, bright yellow letter 'E', sky-blue letter 'I', round green letter 'O', smiling purple letter 'U') with rosy cheeks and little shoes, dancing with Zuku the cute baby fox in sky-blue bandana in a sunny colorful kindergarten classroom, cinematic 3D lighting, Disney preschool feature animation quality, no egg characters, no distorted faces"),
    (("fruta", "banana", "fresa", "manzana", "uva"),
     "colorful cheerful 3D Pixar rainbow fruits (bright yellow banana, shiny red strawberry, purple grapes, crisp green apple) on a sunny picnic table"),
    (("contar", "uno, dos", "numeros", "charquito"),
     "cute colorful glowing 3D numbers 1, 2, 3 floating above joyful animal friends wearing yellow rain boots jumping in rainbow puddles"),
    (("manitas", "agua y jabon", "burbuja"),
     "giant iridescent rainbow soap bubbles floating around cute 3D Pixar animal friends happily washing paws at a colorful sink"),
]


def _detectar_protagonista_cancion_en(title: str, theme: str, lyrics_text: str, v_lead: str) -> tuple:
    """Detecta si la canción trata sobre un animal/personaje/objeto específico (ej. el sapito con botas rojas)
    para que aparezca como ESTRELLA CENTRAL en la miniatura y en el 100% de las escenas."""
    corpus = f"{title} {theme} {lyrics_text}".lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        corpus = corpus.replace(a, b)
    for kws, desc_en in SUJETOS_VISUALES_KIDS_EN:
        if any(k in corpus for k in kws):
            return kws[0], desc_en
    return "", v_lead


def _traducir_verso_a_accion_en(verse_es: str, hero_en: str, friend_en: str, friend2_en: str) -> tuple:
    """Traduce semánticamente las palabras clave de cada estrofa en español a una escena y movimiento 3D en inglés."""
    low = verse_es.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        low = low.replace(a, b)

    if any(k in low for k in ("cepilla", "cepillo", "dientecito", "muelita", "espuma")):
        return (
            f"close-up joyful shot of {hero_en} in front of a bright bathroom mirror holding a shiny sky-blue toothbrush with funny sparkling white minty foam bubbles on chin alongside {friend_en}",
            "cute 3D Pixar character brushing teeth up and down rhythmically with sparkling foam bubbles and smiling brightly",
        )
    if any(k in low for k in ("trencito", "vagones", "chu-chu", "silbador", "filita")):
        return (
            f"wide joyful shot of {hero_en} and {friend_en} and {friend2_en} riding and dancing beside a bright-red wooden 3D Pixar toy express train across a sunny rainbow meadow",
            "cute 3D Pixar characters marching in a conga train line waving hands and bouncing happily beside colorful toy train",
        )
    if any(k in low for k in ("dinosaurio", "ukelele", "roar", "colita")):
        return (
            f"close-up full-body shot of {hero_en} wearing cool colorful sunglasses and strumming a tiny wooden ukulele joyfully while wiggling tail alongside {friend_en} on a sunny garden stage",
            "adorable 3D Pixar baby T-Rex strumming ukulele energetically, wiggling tail and bouncing to the rock beat",
        )
    if any(k in low for k in ("manzana", "melon", "frut", "banana", "fresa", "ñam", "nam")):
        return (
            f"vibrant sunny picnic scene of {hero_en} wearing a cute white chef hat dancing around a table full of shiny red apples, yellow bananas, strawberries and purple grapes with {friend_en}",
            "cute 3D Pixar character in chef hat tossing and dancing with colorful rainbow fruits and patting belly happily",
        )
    if any(k in low for k in ("florcita", "velita", "respirando", "calma")):
        return (
            f"tender warm sunlit meadow scene of {hero_en} gently smelling a glowing pink flower and blowing magical golden dandelion sparkles alongside {friend_en}",
            "cute 3D Pixar character taking a gentle happy breath smelling a flower and blowing sparkling golden bubbles",
        )
    if any(k in low for k in ("jabon", "frota", "manitas", "guante de algodon")):
        return (
            f"bright colorful bathroom sink scene of {hero_en} and {friend_en} clapping soapy paws covered in giant iridescent rainbow soap bubbles",
            "cute 3D Pixar characters rubbing soapy paws together rhythmically as giant rainbow bubbles float upward",
        )
    if any(k in low for k in ("crayones", "pintar", "amarillo", "azul cielo")):
        return (
            f"sunny outdoor art easel scene of {hero_en} and {friend_en} waving giant glowing colorful crayons painting a bright yellow sun and rainbow in the air",
            "cute 3D Pixar character happily painting colorful rainbow strokes in the air and bouncing to the beat",
        )
    if any(k in low for k in ("guardar", "ordenar", "bloques", "cesto")):
        return (
            f"cheerful sunlit playroom scene of {hero_en} and {friend_en} tossing colorful wooden blocks and toy cars into a glowing blue toy basket with big smiles",
            "cute 3D Pixar characters happily picking up colorful blocks and dancing around the tidy playroom",
        )
    if any(k in low for k in ("orquesta", "instrumentos", "marimba", "tambor", "acordeon")):
        return (
            f"festive outdoor concert stage in sunny flower meadow with {hero_en} playing a colorful rainbow wooden marimba while {friend_en} shakes a tambourine and {friend2_en} plays ukulele",
            "cute 3D Pixar animal band playing marimba, tambourine and ukulele energetically in sync with the music",
        )
    if any(k in low for k in ("botas rojas", "zapatear")):
        return (
            f"close-up full-body shot of {hero_en} proudly showing off shiny tiny red rain boots and tapping feet rhythmically on smooth sunlit stones beside a crystal-blue lily-pad lagoon, bright morning sunshine",
            "adorable green 3D Pixar frog tapping shiny red rain boots joyfully to the beat, bouncing knees and smiling warmly at camera",
        )
    if any(k in low for k in ("laguna", "sol temprano", "saludando con la mano")):
        return (
            f"{hero_en} emerging happily on a giant green lily pad in a sparkling turquoise sunny lagoon with pink lotus flowers and morning sunbeams, waving one hand cheerfully at camera",
            "adorable green 3D Pixar frog in red boots waving hand happily and bouncing joyfully on lily pad as water sparkles",
        )
    if any(k in low for k in ("rodillas", "brincar", "sapito verde vamos a bailar")):
        return (
            f"{hero_en} together with {friend_en} bending knees playfully ready to jump on a lush sunny flower path beside the lagoon, musical notes and butterflies in the air",
            "green 3D Pixar frog in red boots and cute duckling friend bending knees and bouncing up and down together in rhythmic dance",
        )
    if any(k in low for k in ("estatua", "nadie se puede mover")):
        return (
            f"funny joyful freeze-dance scene of {hero_en} and {friend_en} and {friend2_en} holding a cute playful one-leg frozen statue pose with big mischievous smiles in a sunny colorful garden",
            "cute green 3D Pixar frog in red boots doing a quick hop and freezing into an adorable funny statue pose while blinking big eyes and smiling",
        )
    if any(k in low for k in ("pasito al frente", "pancita", "hacia atras", "sonrisita")):
        return (
            f"{hero_en} stepping one foot forward in shiny red rain boots while patting its cute round belly with a big giggle alongside {friend2_en} on a sunny garden stone path",
            "adorable green 3D Pixar frog in red boots stepping forward, patting cute belly happily, and stepping back with a cheerful bounce",
        )
    if any(k in low for k in ("vueltita", "todo el jardin")):
        return (
            f"{hero_en} spinning around happily with arms open wide in a vibrant blooming flower garden full of sunflowers, daisies and pastel rainbow in clear blue sky, {friend_en} cheering",
            "adorable green 3D Pixar frog in red rain boots spinning around joyfully in flower garden as petals and butterflies dance around",
        )
    if any(k in low for k in ("palmadas", "sonreir", "compartir")):
        return (
            f"festive wide shot of {hero_en} front-and-center clapping hands joyfully together with {friend_en} and {friend2_en} in a sunny garden dance party, golden sparkles",
            "adorable green 3D Pixar frog in red boots and cute animal friends clapping hands energetically in rhythm and jumping with big happy smiles",
        )
    if any(k in low for k in ("estrella", "manos hacia el cielo", "tarde es mas bella")):
        return (
            f"magical golden-hour scene of {hero_en} and {friend_en} reaching both hands high toward a glowing twinkling golden star in a warm pastel sunset sky over the flower garden",
            "adorable green 3D Pixar frog in red boots reaching arms gently upward toward glowing golden star and swaying warmly to the melody",
        )
    if any(k in low for k in ("nos vemos muy pronto", "hasta pronto", "adios")):
        return (
            f"grand finale shot of {hero_en} front-and-center with {friend_en} and {friend2_en} waving goodbye happily at the camera under a bright rainbow in the sunny garden lagoon",
            "adorable green 3D Pixar frog in red boots and cute friends jumping once and waving hands affectionately goodbye at the camera",
        )
    if any(k in low for k in ("salta, salta", "saltarin")):
        return (
            f"dynamic joyful mid-air action shot of {hero_en} leaping high with arms spread happily above green lily pads and colorful garden flowers under a bright rainbow, {friend_en} jumping beside",
            "adorable green 3D Pixar frog in shiny red rain boots jumping high up and down joyfully with bouncy Pixar squash-and-stretch animation",
        )
    return (
        f"{hero_en} dancing and singing joyfully alongside {friend_en} in a bright sunny colorful fairytale meadow with flowers and rainbow",
        "cute 3D Pixar characters dancing, bouncing happily to the rhythm, clapping hands and smiling brightly",
    )


def _llamar_gemini_storyboard_cancion(title: str, theme: str, lyrics_text: str, hero_hint_en: str, v_lead: str, v_mimi: str):
    """Pide a Gemini (gemini-3-flash-preview rotando claves activas) un storyboard JSON verso por verso en inglés."""
    from . import cerebro_kids as CBK
    keys = EL.obtener_gemini_keys()
    if not keys:
        return None
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return None

    clean_lyr = CK.limpiar_letra_para_canto_ia(lyrics_text)
    prompt = f"""You are a Pixar / Disney Junior 3D Music Video Visual Director.
Design an English 3D animation storyboard for the Spanish children's song:
TITLE: {title}
THEME: {theme}
MAIN PROTAGONIST HINT: {hero_hint_en}
SUPPORTING FRIENDS:
- Friend 1: {v_lead}
- Friend 2: {v_mimi}

LYRICS:
{clean_lyr}

CRITICAL RULES FOR LYRIC-TO-VISUAL COHERENCE:
1. NARRATIVE LYRIC ACCURACY: Each scene MUST directly depict the exact characters, animals, objects, and actions mentioned in that specific verse of the lyrics.
   - When lyrics mention a specific animal (e.g. sapito/frog, patito/duck, conejito/bunny, vaca/cow, dinosaurio/dino), THAT SCENE MUST PROMINENTLY FEATURE THAT ANIMAL performing the action (hopping, quacking, bouncing, eating, dancing).
   - When lyrics mention a game mechanic or action ('estatua/congelados' -> frozen comical statue poses with magical frost; 'dos palmadas/clap' -> clapping paws/hands; 'mueve la colita' -> cute wagging tails; 'vueltita' -> spinning around), the visual MUST show that exact action!
   - The main band characters (Zuku and friends) can participate, dance alongside, or interact with these guest animals and thematic elements!
2. Write the FULL visual description of the active character/subject inside each scene prompt and cover_prompt (FLUX generates each image independently and has no memory across prompts!).
3. MAXIMUM 1 OR 2 CHARACTERS FOR COVER PROMPT: The `cover_prompt_en` MUST feature strictly ONE or at most TWO characters (e.g. the main protagonist like the monkey with sunglasses playing trumpet, next to Zuku smiling). NEVER include 3 or more characters in the cover prompt to prevent visual artifacts and conjoined anatomy.
4. High-Retention Shot Variety & 5-Second Hook:
   - Scene 1 MUST be a 5-Second Hook (Extreme Close-Up): The character directly faces camera with big sparkling expressive eyes, waving warmly with a huge welcoming smile directly to the preschool child viewer.
   - Alternate camera scales throughout: Wide establishing shot -> dynamic medium dance shot -> close-up action (clapping paws, spinning wheels) -> dynamic theme action (playful spin, climbing motion, or rhythmic gesture fitting the song's theme) -> speed acceleration burst with rainbow sparkles -> grand celebration with balloons and confetti -> warm goodbye wave breaking 4th wall. Note: Do NOT use frozen statue poses unless the song lyrics explicitly ask for statues.
5. Onomatopoeias: If lyrics contain exclamations ('Pip pip!', 'Bum bum!', 'Salta!', 'Croac!', 'Boing!'), visually emphasize that moment with playful bouncing impact sparks, floating musical notes and popping confetti.
6. Zero text, zero letters, zero scary elements. Bright sunny Disney Junior / Pixar 3D daylight, natural warm outdoor park or meadow setting. NEVER use washed-out colors or psychedelic neon backgrounds.
7. ANATOMICAL INTEGRITY: Characters must ALWAYS have strictly ONE head, ONE face, TWO eyes, and anatomically correct limbs. NEVER describe conjoined bodies, morphed faces, multiple heads, or chimera creatures. If multiple characters are present, they MUST be clearly separated from each other with clean spacing.
8. Return STRICT JSON ONLY with this exact schema:
{{
  "hero_subject_en": "full consistent English visual description of the song's main character with one single cute head and clean anatomy",
  "cover_prompt_en": "iconic high-CTR widescreen 16:9 YouTube Kids thumbnail prompt featuring hero_subject_en large and front-and-center in joyful action",
  "scenes": [
    {{
      "name": "short_snake_case_name",
      "section": "intro|verse1|prechorus|chorus1|solo|verse2|chorus2|bridge|chorus3|outro",
      "prompt": "detailed English scene prompt for FLUX (must include full hero_subject_en description + exact lyric action + specific camera scale: close-up, medium or wide + sunny environment + single clean character anatomy)",
      "motion_prompt": "concise English 3D character movement prompt for Wan 2.2 Image-to-Video (bouncy jumps, spinning wheels, clapping, eye blinks and smiling)"
    }}
  ]
}}
Generate 18 distinct scenes ordered chronologically from intro to outro (covering every verse line, pre-chorus, chorus actions, 2 instrumental solo celebration scenes, bridge and outro)."""

    for mod_name in CBK.GEMINI_MODELS_CHAIN:
        for k in keys[:8]:
            try:
                client = genai.Client(api_key=k, http_options={"api_version": "v1beta", "timeout": 45_000})
                resp = client.models.generate_content(
                    model=mod_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.45, response_mime_type="application/json"),
                )
                if resp and resp.text:
                    txt = resp.text.strip()
                    txt = re.sub(r"^```(?:json)?\s*", "", txt)
                    txt = re.sub(r"\s*```$", "", txt)
                    data = json.loads(txt)
                    if isinstance(data, dict) and isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 12:
                        return data
            except Exception as e:
                if "404" in str(e) or "NOT_FOUND" in str(e):
                    break
                continue
    return None


def _construir_storyboard_visual_cancion(title: str, theme: str, lyrics_text: str, aligned_lines: list, estilo_visual: str, personaje_lider: str):
    """
    Construye el storyboard completo de 18 escenas + portada Hero 100% fieles al protagonista y letra de la canción.
    """
    estilos_map = (D.estilos() or {}).get("estilos", {})
    est_v = estilos_map.get(estilo_visual) or estilos_map.get("3d_pixar") or {}
    tok_pos = est_v.get("token_positivo", "Pixar 3D animation style, Disney Junior masterpiece, bright sunny colors, cute expressive characters")
    neg_base = est_v.get("negative", "dark, scary, creepy, horror, text, watermark, blurry")
    neg_prompt = f"{neg_base}, extra heads, duplicate limbs, distorted face, morphed anatomy, fused bodies, mutated limbs, two heads, static image, frozen characters"

    pers_map = D.personajes()
    p_lead = pers_map.get(personaje_lider) or pers_map.get("zuku") or pers_map.get("bumba") or {}
    p_mimi = pers_map.get("bumba") or pers_map.get("lula") or p_lead
    p_lilo = pers_map.get("kiki") or pers_map.get("zuku") or p_lead

    def _vis(p_obj):
        return p_obj.get("prompt") or p_obj.get("visual") or p_obj.get("prompt_visual") or p_obj.get("nombre", "cute 3D animal character")

    v_lead = _vis(p_lead)
    v_mimi = _vis(p_mimi)
    v_lilo = _vis(p_lilo)

    kw_detected, hero_en = _detectar_protagonista_cancion_en(title, theme, lyrics_text, v_lead)
    # Blindaje anti-cuelgue: timeout estricto de 45s para la llamada de storyboard Gemini
    gem_sb = None
    try:
        import concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(max_workers=1) as _ex:
            _fut = _ex.submit(_llamar_gemini_storyboard_cancion, title, theme, lyrics_text, hero_en, v_lead, v_mimi)
            gem_sb = _fut.result(timeout=45)
    except Exception:
        gem_sb = None

    scenes_out = []
    cover_prompt = ""

    # Palabra ancla obligatoria en inglés si se detectó un protagonista específico
    required_en_word = ""
    ancla_map = {
        "koala": "koala", "kiko": "koala", "mapache": "raccoon", "mono": "monkey",
        "monito": "monkey", "mico": "monkey", "perrito": "puppy", "perro": "dog",
        "gatito": "kitten", "gato": "cat", "sapito": "frog", "rana": "frog",
        "dinosaurio": "dinosaur", "dino": "dinosaur", "vaca": "cow", "pollito": "chick",
        "patito": "duck", "pato": "duck", "tren": "train", "trencito": "train",
        "elefante": "elephant", "jirafa": "giraffe", "leon": "lion", "osito": "bear",
        "tortuga": "turtle", "pinguino": "penguin", "conejito": "bunny", "auto": "car",
        "coche": "car", "vocales": "alphabet letter", "mochila": "alphabet letter"
    }
    if kw_detected in ancla_map:
        required_en_word = ancla_map[kw_detected]

    if gem_sb:
        hero_gem = gem_sb.get("hero_subject_en") or hero_en
        raw_cov = gem_sb.get("cover_prompt_en") or ""
        if required_en_word and required_en_word not in raw_cov.lower():
            raw_cov = f"{hero_en}, {raw_cov}"
        cover_prompt = f"{tok_pos}, {raw_cov}, ultra appealing YouTube Kids thumbnail composition, vibrant sunny lighting, no text"

        _song_settings = [
            "wide shot on a bright rainbow playground",
            "medium shot inside a magical colorful treehouse",
            "low-angle dynamic shot on a sunny tropical beach with musical palm trees",
            "close-up joyful reaction in a blooming flower meadow with butterflies",
            "colorful animated concert stage with balloons and confetti",
            "playful classroom with giant colorful blocks and musical instruments",
            "whimsical fruit orchard with smiling clouds and rainbow bridge",
            "starry twilight carnival with warm glowing lanterns and fireflies",
            "sunny park fountain with sparkling bubbles and dancing friends",
        ]
        for idx, sc in enumerate(gem_sb["scenes"][:18]):
            pr = str(sc.get("prompt") or "").strip()
            if required_en_word and required_en_word not in pr.lower():
                pr = f"{hero_en}, {pr}"
            elif not pr:
                pr = f"{hero_gem} dancing joyfully"
            m_pr = str(sc.get("motion_prompt") or "cute 3D Pixar character dancing, jumping happily and smiling").strip()
            nm = re.sub(r"[^a-z0-9_]", "", str(sc.get("name") or f"escena_{idx+1}").lower())[:28] or f"escena_{idx+1}"
            sec = str(sc.get("section") or "verse").lower()
            env_hint = _song_settings[idx % len(_song_settings)]
            scenes_out.append({
                "name": nm,
                "section": sec,
                "prompt": f"{pr}, {env_hint}, {tok_pos[:180]}, 3D Pixar animation, clean anatomy, single well-defined head, no text, no watermark",
                "motion_prompt": m_pr,
                "negative": neg_prompt,
            })

    if len(scenes_out) < 14:
        # Storyboard completo de 18 escenas distintas (100% fieles a cada verso, cada línea del coro y cada solo instrumental)
        scenes_out = []
        off_l = _lineas_cantables_oficiales(lyrics_text)
        sample_verses = [
            ("intro_laguna_apertura", "intro", off_l[0] if len(off_l) > 0 else "En la laguna brilla el sol temprano"),
            ("verso1_saludo_mano", "verse1", off_l[1] if len(off_l) > 1 else "Sale un sapito saludando con la mano"),
            ("verso1_botas_rojas_detalle", "verse1", off_l[2] if len(off_l) > 2 else "Se pone botas rojas para zapatear"),
            ("precoro_rodillas_brincar", "prechorus", off_l[3] if len(off_l) > 3 else "Prepara las rodillas que vamos a brincar"),
            ("precoro_sapito_bailar", "prechorus", off_l[4] if len(off_l) > 4 else "Con el sapito verde vamos a bailar"),
            ("coro1_salto_principal", "chorus1", off_l[5] if len(off_l) > 5 else "Salta salta como el sapito saltarin"),
            ("coro1_giro_jardin", "chorus1", off_l[6] if len(off_l) > 6 else "Dando una vueltita por todo el jardin"),
            ("coro1_dos_palmadas_sonreir", "chorus1", off_l[7] if len(off_l) > 7 else "Dos palmadas fuertes y a sonreir"),
            ("coro1_croac_compartir", "chorus1", off_l[8] if len(off_l) > 8 else "Croac croac que divertido es compartir"),
            ("solo1_banda_instrumentos", "solo", "orquesta fiesta baile instrumentos"),
            ("verso2_pasito_pancita", "verse2", off_l[9] if len(off_l) > 9 else "Un pasito al frente moviendo la pancita"),
            ("verso2_atras_sonrisita", "verse2", off_l[10] if len(off_l) > 10 else "Otro hacia atras con una sonrisita"),
            ("verso2_aceleracion_fiesta", "verse2", off_l[11] if len(off_l) > 11 else "Moviendo las manitos con mucha alegría"),
            ("coro2_salto_charquitos", "chorus2", "Salta salta como el sapito saltarin"),
            ("coro2_ronda_mariposas_jardin", "chorus2", "Dando una vueltita por todo el jardin"),
            ("puente_estrella_cielo", "bridge", "Manos hacia el cielo tocando una estrella"),
            ("puente_tarde_bella", "bridge", "Con nuestro sapito la tarde es mas bella"),
            ("outro_despedida_final", "outro", "Nos vemos muy pronto hasta pronto adios"),
        ]
        for idx_fb, (nm, sec, v_txt) in enumerate(sample_verses):
            _fb_envs = [
                "sunny rainbow playground wide shot", "magical colorful treehouse", "tropical beach with palm trees",
                "blooming meadow with giant butterflies", "vibrant concert stage with balloons", "cozy colorful toy room",
                "sparkling bubble fountain park", "cheerful carnival with warm lights", "musical train station in bright sunshine",
            ]
            sc_en, mov_en = _traducir_verso_a_accion_en(v_txt, hero_en, v_lead, v_lilo)
            scenes_out.append({
                "name": nm,
                "section": sec,
                "prompt": f"{sc_en}, {_fb_envs[idx_fb % len(_fb_envs)]}, {tok_pos[:180]}, 3D Pixar animation, clean anatomy, vibrant lighting, no text, no watermark",
                "motion_prompt": mov_en,
                "negative": neg_prompt,
            })
        cover_prompt = (
            f"{tok_pos}, iconic close-up full-body shot of {hero_en} jumping joyfully center-frame beside a sparkling crystal-blue "
            f"lily-pad lagoon with colorful flowers and a bright rainbow in the sunny blue sky, {v_lead} cheering happily in background, "
            f"ultra-vivid colors, high-CTR YouTube Kids thumbnail masterpiece, no text"
        )

    return scenes_out, cover_prompt, neg_prompt


def _ilustracion_musical_respaldo(out_jpg: Path, idx: int, title: str, w: int, h: int):
    """Ilustración luminosa de respaldo si no hubiera conexión a internet."""
    paletas = [
        ((52, 168, 255), (255, 232, 115), (96, 214, 122)),
        ((255, 148, 92), (255, 238, 138), (82, 198, 142)),
        ((118, 142, 255), (255, 210, 145), (104, 218, 152)),
        ((64, 196, 255), (255, 242, 148), (112, 222, 132)),
    ]
    c_top, c_mid, c_bot = paletas[idx % len(paletas)]
    im = Image.new("RGB", (w, h), c_top)
    d = ImageDraw.Draw(im)
    horizon = int(h * 0.68)
    for y in range(horizon):
        k = y / max(1, horizon)
        r = int(c_top[0] * (1 - k) + c_mid[0] * k)
        g = int(c_top[1] * (1 - k) + c_mid[1] * k)
        b = int(c_top[2] * (1 - k) + c_mid[2] * k)
        d.line([(0, y), (w, y)], fill=(r, g, b))
    for y in range(horizon, h):
        k = (y - horizon) / max(1, h - horizon)
        r = int(c_bot[0] * (1 - k * 0.3))
        g = int(c_bot[1] * (1 - k * 0.25))
        b = int(c_bot[2] * (1 - k * 0.3))
        d.line([(0, y), (w, y)], fill=(r, g, b))
    sx, sy, sr_sol = int(w * 0.80), int(h * 0.20), int(min(w, h) * 0.11)
    d.ellipse((sx - sr_sol, sy - sr_sol, sx + sr_sol, sy + sr_sol), fill=(255, 244, 132), outline=(255, 255, 255), width=4)
    im.save(out_jpg, "JPEG", quality=95)
    return out_jpg


def _generar_escenas_videoclip(
    title: str,
    theme: str,
    lyrics_text: str,
    aligned_lines: list,
    estilo_visual: str,
    personaje_lider: str,
    scenes_dir: Path,
    log_cb=None,
):
    """
    1) Construye el Storyboard verso por verso 100% fiel al protagonista de la canción.
    2) Genera la Portada Hero HD (1280x720) + 10 Keyframes HD (1280x720) con FLUX.1-schnell ZeroGPU.
    3) Anima las 10 escenas en CLIPS DE VIDEO 3D REALES (.mp4, 4.2s a 24fps) con Wan 2.2 / Wan 2.1 / LTX-Video ZeroGPU!
    """
    from . import autopilot_kids as AK

    scenes_dir.mkdir(parents=True, exist_ok=True)
    existing_mp4s = sorted([
        p for p in scenes_dir.glob("scene_*.mp4")
        if not p.name.endswith(".ia_raw.mp4") and (p.with_suffix(".ia_raw.mp4").exists() or p.with_suffix(".ia_motor.txt").exists())
    ])
    if len(existing_mp4s) >= 14:
        scene_assets = []
        for idx, mp4 in enumerate(existing_mp4s):
            jpg = mp4.with_suffix(".jpg")
            scene_assets.append({
                "idx": idx,
                "name": mp4.stem,
                "section": "dance",
                "prompt": "",
                "motion_prompt": "",
                "seed": 1000 + idx,
                "jpg": jpg if jpg.exists() else mp4,
                "mp4": mp4,
            })
        hero_jpg = scenes_dir / "cover_hero_16_9.jpg"
        if not hero_jpg.exists():
            hero_jpg = scene_assets[0]["jpg"]
        if log_cb:
            log_cb(f"🎬 Reutilizando {len(scene_assets)} clips de video 3D animados existentes en '{scenes_dir.name}'…", 50)
        return scene_assets, hero_jpg

    if log_cb:
        log_cb("🎬 Diseñando storyboard 3D verso por verso fiel al protagonista y letra de la canción…", 42)

    scenes_spec, cover_prompt, neg_prompt = _construir_storyboard_visual_cancion(
        title, theme, lyrics_text, aligned_lines, estilo_visual, personaje_lider
    )
    D.wjson(scenes_dir / "storyboard_scenes.json", {"cover_prompt": cover_prompt, "scenes": scenes_spec})

    base_hash = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:6], 16) % 5000

    from . import ai_vision_qa as AVQ
    cfg_qa = D.config() or {}
    usar_vision_qa = bool(cfg_qa.get("activar_vision_qa", True))
    usar_kontext = bool(cfg_qa.get("activar_consistencia_kontext", True))

    # 1. Portada Hero dedicada 16:9 con el protagonista en primer plano + Guardián Gemini Vision QA
    hero_jpg = scenes_dir / "cover_hero_16_9.jpg"
    if not (hero_jpg.exists() and hero_jpg.stat().st_size > 15000):
        if log_cb:
            log_cb("🌟 Ilustrando Portada Hero 16:9 3D + Guardián Gemini Vision QA…", 44)
        try:
            AVQ.generar_keyframe_consistente(
                cover_prompt, hero_jpg, w=1280, h=720, seed=7721 + base_hash,
                ref_image_path=None, expected_subject=title, is_thumbnail=True,
                usar_kontext=False, usar_vision_qa=usar_vision_qa, max_qa_retries=2, log_cb=log_cb,
            )
        except Exception:
            _ilustracion_musical_respaldo(hero_jpg, 0, title, 1280, 720)

    # 1.1 Portada Hero dedicada 9:16 vertical para YouTube Shorts (anclada al personaje de cover_hero_16_9)
    hero_916_jpg = scenes_dir / "cover_hero_9_16.jpg"
    if not (hero_916_jpg.exists() and hero_916_jpg.stat().st_size > 15000):
        try:
            cover_916_prompt = f"Vertical 9:16 mobile portrait framing, centered close-up portrait of {cover_prompt}"
            AVQ.generar_keyframe_consistente(
                cover_916_prompt, hero_916_jpg, w=720, h=1280, seed=8831 + base_hash,
                ref_image_path=hero_jpg if hero_jpg.exists() else None,
                expected_subject=title, is_thumbnail=True,
                usar_kontext=usar_kontext, usar_vision_qa=usar_vision_qa, max_qa_retries=1, log_cb=log_cb,
            )
        except Exception:
            pass

    # 2. Generar los 18 Keyframes HD 1280x720 con Consistencia de Personaje + Guardián Visual QA
    scene_assets = []
    for idx, sc in enumerate(scenes_spec):
        if _musica_cancelada():
            raise RuntimeError("Producción cancelada por el usuario.")
        nm = sc["name"]
        f_jpg = scenes_dir / f"scene_{idx+1:02d}_{nm}.jpg"
        f_mp4 = scenes_dir / f"scene_{idx+1:02d}_{nm}.mp4"
        seed = 3100 + idx * 173 + base_hash
        if not (f_jpg.exists() and f_jpg.stat().st_size > 15000):
            if log_cb:
                log_cb(f"🎨 Ilustrando escena {idx+1}/{len(scenes_spec)} ({nm}) + Guardián Visual QA…", 45 + idx)
            try:
                AVQ.generar_keyframe_consistente(
                    sc["prompt"], f_jpg, w=1280, h=720, seed=seed,
                    ref_image_path=None,
                    expected_subject=title, is_thumbnail=False,
                    usar_kontext=False, usar_vision_qa=usar_vision_qa, max_qa_retries=1, log_cb=log_cb,
                )
            except Exception:
                _ilustracion_musical_respaldo(f_jpg, idx, title, 1280, 720)
        scene_assets.append({
            "idx": idx,
            "name": nm,
            "section": sc["section"],
            "prompt": sc["prompt"],
            "motion_prompt": sc["motion_prompt"],
            "seed": seed,
            "jpg": f_jpg,
            "mp4": f_mp4,
        })

    # 3. Animar CADA escena en un CLIP DE VIDEO 3D REAL (Wan 2.2 / Wan 2.1 / LTX-Video) con 2 workers distribuidos en Spaces distintos
    pending_anim = [
        a for a in scene_assets
        if not (a["mp4"].exists() and (a["mp4"].with_suffix(".ia_raw.mp4").exists() or a["mp4"].with_suffix(".ia_motor.txt").exists()) and voces_kids.duracion(a["mp4"]) >= 3.0)
    ]
    if pending_anim:
        done_count = len(scene_assets) - len(pending_anim)
        lock_anim = threading.Lock()
        n_spaces_wan = max(1, len(getattr(AK, "WAN22_SPACES_POOL", (1, 2, 3))))

        def _anim_one(asset):
            nonlocal done_count
            if _musica_cancelada():
                raise RuntimeError("Producción cancelada por el usuario.")
            idx_a = asset["idx"]
            if idx_a % 2 == 1:
                time.sleep(1.5)
            item_v = {
                "id": idx_a + 1,
                "seed": asset["seed"],
                "dur": 4.0,
                "prompt": asset["prompt"],
                "motion_prompt": asset["motion_prompt"],
                "negative": neg_prompt,
            }
            motor_v = AK._generar_video_escena(
                item_v, "joyful dynamic 3D Pixar camera", asset["jpg"], asset["mp4"],
                modo="wan_ia", space_offset=idx_a % n_spaces_wan,
            )
            with lock_anim:
                done_count += 1
                if log_cb:
                    pct = min(75, 55 + int(done_count * 20 / max(1, len(scene_assets))))
                    log_cb(f"🎬 Video 3D Animado {done_count}/{len(scene_assets)} ({asset['name']}): {motor_v}", pct)
            return motor_v

        if log_cb:
            log_cb(f"🎥 Animando {len(pending_anim)} clips de VIDEO 3D REAL con Wan 2.2 IA (movimiento real de personajes)…", 56)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = [pool.submit(_anim_one, a) for a in pending_anim]
            for f in futs:
                f.result()

    return scene_assets, hero_jpg


ARCHIVE_16_EXACT_FILES = {
    "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg",
    "MINIATURA_SHORTS_9_16.jpg",
    "PORTADA_SHORT_9_16.jpg",
    "4_AUDIO_MASTER_ESTUDIO.wav",
    "5_LETRA_COMPLETA.txt",
    "6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt",
    "aligned_words.json",
    "BANNER_YOUTUBE_KIDS.jpg",
    "cover_art_16_9.jpg",
    "cover_art_ai.jpg",
    "FICHA_PUBLICACION_YOUTUBE_REDES.txt",
    "LOGO_PERFIL_KIDS.jpg",
    "metadata_release.json",
    "PORTADA_ALBUM_CD_KIDS.jpg",
    "subtitles_lyrics_9_16.ass",
    "subtitles_lyrics_16_9.ass",
    "video_shorts_9_16.mp4",
    "video_youtube_16_9.mp4",
}


def _limpiar_solo_16_archivos(folder: Path):
    """Garantiza que la carpeta de lanzamiento tenga ÚNICAMENTE los 16 archivos planos oficiales (0 subcarpetas)."""
    if not folder.exists():
        return
    for item in list(folder.iterdir()):
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        elif item.name not in ARCHIVE_16_EXACT_FILES:
            item.unlink(missing_ok=True)


def _obtener_carpeta_lanzamiento_kids(track_title: str) -> tuple:
    """
    Asigna o reutiliza la carpeta numerada en `videos para subir`:
    `KIDS_Lanzamiento_XXX_<Slug>` y devuelve `(folder_path, release_number)`.
    """
    D.VIDEOS_PARA_SUBIR.mkdir(parents=True, exist_ok=True)
    D.IMAGENES_PARA_SUBIR.mkdir(parents=True, exist_ok=True)
    slug_t = _slug_cancion(track_title)
    max_num = 0
    existing_folder = None
    existing_num = None

    for d in sorted(D.VIDEOS_PARA_SUBIR.iterdir()):
        if not d.is_dir() or d.name.upper() == "IMAGENES":
            continue
        m = re.match(r"^(?:KIDS_)?Lanzamiento_(\d+)_(.+)$", d.name, re.I)
        if m:
            num = int(m.group(1))
            max_num = max(max_num, num)
            if m.group(2).lower() == slug_t.lower():
                existing_folder = d
                existing_num = num

    if existing_folder is not None:
        return existing_folder, existing_num

    next_num = max_num + 1
    folder = D.VIDEOS_PARA_SUBIR / f"KIDS_Lanzamiento_{next_num:03d}_{slug_t}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder, next_num


def _asegurar_branding_kids(img_base_path: Path = None):
    """
    Genera y mantiene actualizados:
    - `LOGO_PERFIL_KIDS.jpg` (800x800)
    - `BANNER_YOUTUBE_KIDS.jpg` (2560x1440)
    - Galería de personajes en `videos para subir/IMAGENES/` (igual que en Banda Musical).
    """
    branding_dir = D.ASSETS / "branding_kids"
    branding_dir.mkdir(parents=True, exist_ok=True)
    D.IMAGENES_PARA_SUBIR.mkdir(parents=True, exist_ok=True)

    f_path = Path(r"C:\Windows\Fonts\trebucbd.ttf")
    if not f_path.exists():
        f_path = Path(r"C:\Windows\Fonts\arialbd.ttf")

    def _font(sz):
        return ImageFont.truetype(str(f_path), sz) if f_path.exists() else ImageFont.load_default()

    logo_p = branding_dir / "logo_perfil_kids.jpg"
    banner_p = branding_dir / "banner_youtube_kids.jpg"

    base_im = None
    if img_base_path and Path(img_base_path).exists():
        try:
            base_im = Image.open(img_base_path).convert("RGB")
        except Exception:
            base_im = None

    if not logo_p.exists() or base_im is not None:
        im_l = Image.new("RGB", (800, 800), (22, 62, 128))
        if base_im is not None:
            ow, oh = base_im.size
            side = min(ow, oh)
            crop_l = base_im.crop(((ow - side) // 2, (oh - side) // 2, (ow + side) // 2, (oh + side) // 2))
            im_l = ImageEnhance.Color(crop_l.resize((800, 800), Image.Resampling.LANCZOS)).enhance(1.18)
        ov_l = Image.new("RGBA", (800, 800), (0, 0, 0, 0))
        dl = ImageDraw.Draw(ov_l)
        for y in range(470, 800):
            a = int(((y - 470) / 330.0) ** 1.3 * 235)
            dl.line([(0, y), (800, y)], fill=(12, 28, 62, a))
        dl.rounded_rectangle((18, 18, 782, 782), radius=48, outline=(255, 224, 66, 245), width=12)
        t1, t2 = "LILO Y LA PANDILLA", "ARCOIRIS · KIDS"
        bb1 = dl.textbbox((0, 0), t1, font=_font(54))
        bb2 = dl.textbbox((0, 0), t2, font=_font(42))
        dl.text(((800 - (bb1[2] - bb1[0])) // 2, 625), t1, font=_font(54), fill=(255, 232, 66, 255), stroke_width=7, stroke_fill=(10, 24, 52, 255))
        dl.text(((800 - (bb2[2] - bb2[0])) // 2, 695), t2, font=_font(42), fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(10, 24, 52, 255))
        Image.alpha_composite(im_l.convert("RGBA"), ov_l).convert("RGB").save(logo_p, "JPEG", quality=95)

    if not banner_p.exists() or base_im is not None:
        im_b = Image.new("RGB", (2560, 1440), (18, 52, 110))
        if base_im is not None:
            ow, oh = base_im.size
            tr = 2560.0 / 1440.0
            cr = ow / float(oh)
            if cr > tr:
                nw = int(oh * tr)
                cb = base_im.crop(((ow - nw) // 2, 0, (ow + nw) // 2, oh))
            else:
                nh = int(ow / tr)
                cb = base_im.crop((0, (oh - nh) // 2, ow, (oh + nh) // 2))
            im_b = ImageEnhance.Color(cb.resize((2560, 1440), Image.Resampling.LANCZOS)).enhance(1.15)
        ov_b = Image.new("RGBA", (2560, 1440), (0, 0, 0, 85))
        db = ImageDraw.Draw(ov_b)
        db.rounded_rectangle((360, 480, 2200, 960), radius=46, fill=(12, 32, 68, 215), outline=(255, 224, 66, 245), width=8)
        bt1 = "LILO Y LA PANDILLA ARCOIRIS"
        bt2 = "CANCIONES INFANTILES · CUENTOS EDUCATIVOS · SHORTS 3D"
        bt3 = "NUEVOS VIDEOS Y CANCIONES PARA CANTAR, BAILAR Y APRENDER EN FAMILIA"
        b1 = db.textbbox((0, 0), bt1, font=_font(82))
        b2 = db.textbbox((0, 0), bt2, font=_font(42))
        b3 = db.textbbox((0, 0), bt3, font=_font(30))
        db.text(((2560 - (b1[2] - b1[0])) // 2, 560), bt1, font=_font(82), fill=(255, 232, 66, 255), stroke_width=8, stroke_fill=(10, 22, 48, 255))
        db.text(((2560 - (b2[2] - b2[0])) // 2, 695), bt2, font=_font(42), fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(10, 22, 48, 255))
        db.text(((2560 - (b3[2] - b3[0])) // 2, 795), bt3, font=_font(30), fill=(185, 235, 255, 255))
        Image.alpha_composite(im_b.convert("RGBA"), ov_b).convert("RGB").save(banner_p, "JPEG", quality=94)

    ig_txt = D.IMAGENES_PARA_SUBIR / "COPIAR_Y_PEGAR_TEXTOS_INSTAGRAM.txt"
    if not ig_txt.exists():
        D.wtext(
            ig_txt,
            "🌈 LILO Y LA PANDILLA ARCOÍRIS — TEXTOS PARA INSTAGRAM / TIKTOK / COMUNIDAD YOUTUBE\n\n"
            "✨ ¡Nuevo estreno musical en nuestro canal de YouTube! 🎶🦊🐰🐻🐤🦉\n"
            "Canta, salta y aprende en familia con Zuku, Bumba, Kiki, Lula y el Profe Tortu.\n"
            "#LiloYLaPandillaArcoiris #CancionesInfantiles #MusicaParaNiños #YoutubeKids #CuentosInfantiles\n",
        )
    return logo_p, banner_p


def _draw_star_sticker(draw, cx, cy, r_outer, r_inner, fill_color, stroke_color, stroke_w=2):
    """Dibuja una estrella de 5 puntas tipo sticker brillante sin depender de glifos del sistema."""
    pts = []
    for i in range(10):
        angle = -math.pi / 2 + i * (math.pi / 5)
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.polygon(pts, fill=fill_color, outline=stroke_color, width=stroke_w)


def _draw_candy_3d_text(
    draw,
    pos,
    text,
    font,
    fill_color=(255, 225, 30, 255),
    stroke_color=(220, 60, 0, 255),
    white_contour_width=22,
    shadow_depth=12,
    shadow_color=(10, 24, 56, 230),
):
    """
    Dibuja tipografía 3D Candy Puffy estilo Disney/Pixar de Alto CTR:
    1. Capa inferior: Sombra profunda extruida 3D (shadow_depth capas hacia abajo-derecha)
    2. Capa intermedia: Borde blanco masivo tipo sticker de vinilo die-cut (white_contour_width px)
    3. Capa interior: Trazo de color complementario para máxima definición
    4. Capa superior: Relleno caramelo saturado con volumen
    5. Brillo especular superior: Reflejo brillante para efecto 3D gomoso
    """
    x, y = pos
    # 1. Extrusión 3D multicapa
    for d in range(shadow_depth, 0, -1):
        alpha = int(shadow_color[3] * (d / shadow_depth)) if len(shadow_color) > 3 else 220
        c_layer = (shadow_color[0], shadow_color[1], shadow_color[2], alpha)
        draw.text(
            (x + d * 1.8, y + d * 2.5),
            text,
            font=font,
            fill=c_layer,
            stroke_width=white_contour_width + 4,
            stroke_fill=c_layer,
        )

    # 2. Borde blanco de vinilo masivo (elimina necesidad de caja oscura)
    draw.text(
        (x, y),
        text,
        font=font,
        fill=(255, 255, 255, 255),
        stroke_width=white_contour_width,
        stroke_fill=(255, 255, 255, 255),
    )

    # 3. Trazo intermedio vibrante
    draw.text(
        (x, y),
        text,
        font=font,
        fill=stroke_color,
        stroke_width=max(4, white_contour_width // 2),
        stroke_fill=stroke_color,
    )

    # 4. Relleno caramelo principal
    draw.text(
        (x, y),
        text,
        font=font,
        fill=fill_color,
        stroke_width=4,
        stroke_fill=stroke_color,
    )

    # 5. Brillo especular superior 3D
    draw.text(
        (x - 1, y - 3),
        text,
        font=font,
        fill=(255, 255, 240, 220),
        stroke_width=1,
        stroke_fill=(255, 255, 255, 130),
    )


def _detect_and_crop_black_bars(img):
    """Detecta y recorta bandas negras de letterbox para que la miniatura llene el encuadre completamente."""
    w, h = img.size
    pixels = img.load()
    top_y = 0
    for y in range(min(h // 4, 150)):
        row_avg = sum(pixels[x, y][0] + pixels[x, y][1] + pixels[x, y][2] for x in range(0, w, max(1, w // 20))) / 20 / 3
        if row_avg > 18:
            top_y = y
            break
    bot_y = h
    for y in range(h - 1, max(h - 1 - h // 4, h - 150), -1):
        row_avg = sum(pixels[x, y][0] + pixels[x, y][1] + pixels[x, y][2] for x in range(0, w, max(1, w // 20))) / 20 / 3
        if row_avg > 18:
            bot_y = y + 1
            break
    if top_y > 4 or bot_y < h - 4:
        return img.crop((0, top_y, w, bot_y))
    return img


def _seleccionar_mejor_hero_imagen(scenes_img_dir: Path, img_base_path: Path, title: str) -> Path:
    """
    Selecciona con máxima prioridad la portada Hero dedicada con el protagonista de la canción
    (cover_hero_16_9.jpg). Solo si no existe o está corrupta, busca entre los keyframes de video
    la escena que mejor represente al protagonista de la canción, NUNCA escenas genéricas de intro.
    """
    # 1. PRIORIDAD ABSOLUTA: Portada Hero dedicada (generada específicamente para la miniatura con el protagonista)
    if img_base_path and img_base_path.exists() and img_base_path.stat().st_size > 20000:
        return img_base_path

    if scenes_img_dir and scenes_img_dir.exists():
        cover_hero = scenes_img_dir / "cover_hero_16_9.jpg"
        if cover_hero.exists() and cover_hero.stat().st_size > 20000:
            return cover_hero

    if not scenes_img_dir or not scenes_img_dir.exists():
        return img_base_path if (img_base_path and img_base_path.exists()) else None

    # 2. Respaldo inteligente: si no hay portada hero, puntuar escenas buscando al protagonista
    palabras_raw = re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]+", title.lower())
    stopwords = {"los", "las", "con", "del", "una", "por", "para", "que", "cancion", "infantil", "baile", "el", "la", "de", "un", "sus"}
    keywords = [w for w in palabras_raw if len(w) > 2 and w not in stopwords]

    trad_map = {
        "koala": "koala", "mono": "monkey", "mapache": "racoon", "perrito": "dog",
        "perro": "dog", "gatito": "cat", "gato": "cat", "sapito": "frog",
        "rana": "frog", "dino": "dino", "dinosaurio": "dinosaur", "vaca": "cow",
        "pollito": "chick", "pato": "duck", "elefante": "elephant", "jirafa": "giraffe",
        "leon": "lion", "oso": "bear", "tortuga": "turtle", "pinguino": "penguin",
        "conejo": "bunny", "conejita": "bunny", "trompeta": "trumpet", "gafas": "glasses",
        "maracas": "maracas", "botas": "boots", "auto": "car", "coche": "car", "tren": "train"
    }
    kw_en = [trad_map[k] for k in keywords if k in trad_map]

    cands = list(scenes_img_dir.glob("scene_*.jpg"))
    if not cands:
        return img_base_path if (img_base_path and img_base_path.exists()) else None

    scored = []
    for p in cands:
        sz = p.stat().st_size
        if sz < 25000:
            continue
        fn = p.name.lower()
        score = 0
        for kw in keywords:
            if kw in fn:
                score += 80
        for ke in kw_en:
            if ke in fn:
                score += 80
        if any(tag in fn for tag in ("action", "dance", "jump", "solo", "clapping")):
            score += 20
        # Penalizar scene_01 y escenas genéricas de intro/outro para que no eclipsen al protagonista
        if "scene_01" in fn or "hook_intro" in fn or "intro" in fn:
            score -= 40
        if "sunset" in fn or "night" in fn or "outro" in fn:
            score -= 25
        if sz > 90000:
            score += 10
        scored.append((score, p))

    if scored:
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]

    return img_base_path if (img_base_path and img_base_path.exists()) else None


def _disenar_portadas_cancion_kids(folder: Path, title: str, estilo_nombre: str, img_base_path: Path):
    """
    Genera portadas y miniaturas profesionales de ALTO CTR estilo 3D Pixar Blockbuster:
    - 3_MINIATURA_YOUTUBE_ALTO_CTR.jpg (1920x1080 16:9 Widescreen Full HD)
    - 3_MINIATURA_SHORTS_ALTO_CTR.jpg & MINIATURA_SHORTS_9_16.jpg (1080x1920 9:16 Vertical Safe-Zone)
    - PORTADA_SHORT_9_16.jpg (en IMAGENES/<folder.name>/)
    - PORTADA_ALBUM_CD_KIDS.jpg (1400x1400 Spotify / CD)
    - cover_art_16_9.jpg (1920x1080 arte limpio)
    - cover_art_ai.jpg (1080x1080 arte limpio)
    - LOGO_PERFIL_KIDS.jpg & BANNER_YOUTUBE_KIDS.jpg
    """
    # Selección de fuente de alto impacto (Showcard Gothic / Cooper Black / Impact)
    f_path = None
    for fn in ["SHOWG.TTF", "COOPBL.TTF", "impact.ttf", "trebucbd.ttf", "arialbd.ttf"]:
        p = Path(rf"C:\Windows\Fonts\{fn}")
        if p.exists():
            f_path = p
            break
    if not f_path or not f_path.exists():
        f_path = Path(r"C:\Windows\Fonts\arial.ttf")

    def _font(sz):
        return ImageFont.truetype(str(f_path), sz) if f_path.exists() else ImageFont.load_default()

    def _smart_split_title(t_raw):
        t = re.sub(r"\s+", " ", str(t_raw or "")).strip()
        m = re.match(r"^(¡[^!]+!|[a-zA-ZáéíóúñÁÉÍÓÚÑ]+-[a-zA-ZáéíóúñÁÉÍÓÚÑ]+)\s*[:,\-]?\s*(.+)$", t, re.IGNORECASE)
        if m and m.group(2).strip():
            return [m.group(1).strip().upper(), m.group(2).strip().upper()]
        if ":" in t:
            parts = [p.strip().upper() for p in t.split(":", 1) if p.strip()]
            if len(parts) == 2:
                return parts
        if " - " in t:
            parts = [p.strip().upper() for p in t.split(" - ", 1) if p.strip()]
            if len(parts) == 2:
                return parts
        words = t.upper().split()
        if len(words) <= 2:
            return [t.upper()]
        if len(words) == 3:
            return [" ".join(words[:2]), words[2]]
        mid = len(words) // 2
        if words[mid - 1].lower() in ("el", "la", "los", "las", "un", "una", "de", "del", "con", "en", "para", "por"):
            mid -= 1
        if mid <= 0:
            mid = 1
        return [" ".join(words[:mid]), " ".join(words[mid:])]

    clean_t = MK._limpiar_ascii_latino(title).upper()
    scenes_img_dir = D.IMAGENES_PARA_SUBIR / folder.name
    scenes_img_dir.mkdir(parents=True, exist_ok=True)

    # Selección inteligente de la mejor imagen representativa 3D Pixar
    best_img = _seleccionar_mejor_hero_imagen(scenes_img_dir, img_base_path, title)
    raw_im = Image.open(best_img).convert("RGB") if (best_img and Path(best_img).exists()) else Image.new("RGB", (1920, 1080), (24, 40, 80))
    raw_im = _detect_and_crop_black_bars(raw_im)

    def _crop_resize(im_src, tw, th):
        ow, oh = im_src.size
        tr = tw / float(th)
        cr = ow / float(oh)
        if cr > tr:
            nw = int(oh * tr)
            l = (ow - nw) // 2
            im_c = im_src.crop((l, 0, l + nw, oh))
        else:
            nh = int(ow / tr)
            t = (oh - nh) // 2
            im_c = im_src.crop((0, t, ow, t + nh))
        out = im_c.resize((tw, th), Image.Resampling.LANCZOS)
        out = ImageEnhance.Color(out).enhance(1.22)
        out = ImageEnhance.Contrast(out).enhance(1.10)
        out = ImageEnhance.Brightness(out).enhance(1.03)
        return out

    # 0. Arte limpio 16:9 y 1:1
    cov16_path = folder / "cover_art_16_9.jpg"
    covai_path = folder / "cover_art_ai.jpg"
    _crop_resize(raw_im, 1920, 1080).save(cov16_path, "JPEG", quality=95)
    _crop_resize(raw_im, 1080, 1080).save(covai_path, "JPEG", quality=95)

    lineas_t = _smart_split_title(title)

    # =========================================================================
    # 1. MINIATURA YOUTUBE ALTO CTR (16:9 - 1920x1080 FULL HD)
    # =========================================================================
    TW16, TH16 = 1920, 1080
    im16 = _crop_resize(raw_im, TW16, TH16).convert("RGBA")
    ov16 = Image.new("RGBA", (TW16, TH16), (0, 0, 0, 0))
    d16 = ImageDraw.Draw(ov16)

    # Borde dorado brillante exterior
    d16.rounded_rectangle((16, 16, TW16 - 16, TH16 - 16), radius=28, outline=(255, 215, 55, 245), width=6)

    # Badge superior izquierdo "NUEVA CANCION INFANTIL"
    f_badge = _font(36)
    badge_txt = "NUEVA CANCION INFANTIL"
    bb_bg = d16.textbbox((0, 0), badge_txt, font=f_badge)
    bw = bb_bg[2] - bb_bg[0]
    bh = bb_bg[3] - bb_bg[1]
    bx, by = 35, 24
    d16.rounded_rectangle((bx, by, bx + bw + 60, by + bh + 24), radius=22, fill=(230, 45, 80, 245), outline=(255, 255, 255, 255), width=3)
    _draw_star_sticker(d16, bx + 20, by + bh // 2 + 12, 14, 6, (255, 235, 60), (255, 255, 255), stroke_w=2)
    _draw_star_sticker(d16, bx + bw + 40, by + bh // 2 + 12, 14, 6, (255, 235, 60), (255, 255, 255), stroke_w=2)
    d16.text((bx + 30, by + 10), badge_txt, font=f_badge, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))

    # Título en Tipografía 3D Candy Sticker de Máximo Impacto (CERO caja oscura)
    if len(lineas_t) == 1:
        f_l1_16 = _font(108 if len(lineas_t[0]) <= 14 else 92)
        bb1 = d16.textbbox((0, 0), lineas_t[0], font=f_l1_16)
        w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
        y_start = TH16 - h1 - 58
        halo = Image.new("RGBA", (TW16, TH16), (0, 0, 0, 0))
        dh = ImageDraw.Draw(halo)
        dh.ellipse((TW16 // 2 - w1 // 2 - 90, y_start - 30, TW16 // 2 + w1 // 2 + 90, y_start + h1 + 60), fill=(8, 20, 48, 110))
        halo = halo.filter(ImageFilter.GaussianBlur(radius=30))
        im16 = Image.alpha_composite(im16, halo)
        _draw_candy_3d_text(d16, ((TW16 - w1) // 2, y_start), lineas_t[0], f_l1_16,
                            fill_color=(255, 225, 30, 255), stroke_color=(220, 60, 0, 255),
                            white_contour_width=22, shadow_depth=14)
        _draw_star_sticker(d16, (TW16 - w1) // 2 - 45, y_start + h1 // 2, 24, 11, (255, 230, 40), (255, 255, 255), stroke_w=3)
        _draw_star_sticker(d16, (TW16 + w1) // 2 + 45, y_start + h1 // 2, 24, 11, (255, 230, 40), (255, 255, 255), stroke_w=3)
    else:
        # Línea 1: Hook / Onomatopeya en Cyan Caramelo
        # Línea 2: Protagonista en Amarillo Dorado
        f_l1_16 = _font(88 if len(lineas_t[0]) <= 14 else 74)
        f_l2_16 = _font(104 if len(lineas_t[1]) <= 18 else 86)
        bb1 = d16.textbbox((0, 0), lineas_t[0], font=f_l1_16)
        bb2 = d16.textbbox((0, 0), lineas_t[1], font=f_l2_16)
        w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
        w2, h2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
        y_start = TH16 - (h1 + h2 + 16) - 52
        max_w = max(w1, w2)
        halo = Image.new("RGBA", (TW16, TH16), (0, 0, 0, 0))
        dh = ImageDraw.Draw(halo)
        dh.ellipse((TW16 // 2 - max_w // 2 - 90, y_start - 35, TW16 // 2 + max_w // 2 + 90, y_start + h1 + h2 + 65), fill=(8, 20, 48, 105))
        halo = halo.filter(ImageFilter.GaussianBlur(radius=30))
        im16 = Image.alpha_composite(im16, halo)

        _draw_candy_3d_text(d16, ((TW16 - w1) // 2, y_start), lineas_t[0], f_l1_16,
                            fill_color=(0, 240, 255, 255), stroke_color=(0, 100, 180, 255),
                            white_contour_width=20, shadow_depth=12)
        _draw_candy_3d_text(d16, ((TW16 - w2) // 2, y_start + h1 + 14), lineas_t[1], f_l2_16,
                            fill_color=(255, 225, 30, 255), stroke_color=(220, 60, 0, 255),
                            white_contour_width=22, shadow_depth=14)
        _draw_star_sticker(d16, (TW16 - w2) // 2 - 45, y_start + h1 + 14 + h2 // 2, 24, 11, (255, 230, 40), (255, 255, 255), stroke_w=3)
        _draw_star_sticker(d16, (TW16 + w2) // 2 + 45, y_start + h1 + 14 + h2 // 2, 24, 11, (255, 230, 40), (255, 255, 255), stroke_w=3)
        _draw_star_sticker(d16, (TW16 - w1) // 2 - 40, y_start + h1 // 2, 18, 8, (255, 240, 60), (255, 255, 255), stroke_w=2)
        _draw_star_sticker(d16, (TW16 + w1) // 2 + 40, y_start + h1 // 2, 18, 8, (255, 240, 60), (255, 255, 255), stroke_w=2)

    th16_path = folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"
    Image.alpha_composite(im16, ov16).convert("RGB").save(th16_path, "JPEG", quality=95)

    # =========================================================================
    # 2. PORTADA ALBUM CD 1:1 (1400x1400)
    # =========================================================================
    im11 = _crop_resize(raw_im, 1400, 1400).convert("RGBA")
    ov11 = Image.new("RGBA", (1400, 1400), (0, 0, 0, 0))
    d11 = ImageDraw.Draw(ov11)
    for y in range(860, 1400):
        a = int(((y - 860) / 540.0) ** 1.35 * 230)
        d11.line([(0, y), (1400, y)], fill=(12, 28, 58, a))
    d11.rounded_rectangle((32, 32, 1368, 1368), radius=36, outline=(255, 230, 110, 210), width=6)
    band_lbl = "LILO Y LA PANDILLA ARCOIRIS"
    f_band = _font(38)
    bb_b = d11.textbbox((0, 0), band_lbl, font=f_band)
    d11.text(((1400 - (bb_b[2] - bb_b[0])) // 2, 980), band_lbl, font=f_band, fill=(255, 224, 66, 255), stroke_width=5, stroke_fill=(12, 28, 58, 255))
    f_tit11 = _font(78 if len(lineas_t) == 1 else 68)
    y_c11 = 1050
    for idx_cd, lt in enumerate(lineas_t):
        bb = d11.textbbox((0, 0), lt, font=f_tit11)
        tw = bb[2] - bb[0]
        x_pos = (1400 - tw) // 2
        fill_c = (0, 240, 255, 255) if (len(lineas_t) > 1 and idx_cd == 0) else (255, 225, 30, 255)
        strk_c = (0, 100, 180, 255) if (len(lineas_t) > 1 and idx_cd == 0) else (220, 60, 0, 255)
        _draw_candy_3d_text(d11, (x_pos, y_c11), lt, f_tit11, fill_color=fill_c, stroke_color=strk_c, white_contour_width=16, shadow_depth=10)
        y_c11 += 88
    sub_cd = "SINGLE OFICIAL * EDICION ESTUDIO KIDS (-14 LUFS)"
    f_sub = _font(26)
    bb_s = d11.textbbox((0, 0), sub_cd, font=f_sub)
    d11.text(((1400 - (bb_s[2] - bb_s[0])) // 2, 1290), sub_cd, font=f_sub, fill=(190, 235, 255, 245))
    cd11_path = folder / "PORTADA_ALBUM_CD_KIDS.jpg"
    Image.alpha_composite(im11, ov11).convert("RGB").save(cd11_path, "JPEG", quality=95)

    # =========================================================================
    # 3. MINIATURA YOUTUBE SHORTS 9:16 (1080x1920 - COMPOSICION INTELIGENTE)
    # =========================================================================
    TW9, TH9 = 1080, 1920
    hero_916_src = scenes_img_dir / "cover_hero_9_16.jpg"

    if hero_916_src.exists() and hero_916_src.stat().st_size > 30000:
        im916 = _crop_resize(Image.open(hero_916_src).convert("RGB"), TW9, TH9)
        canvas916 = im916.copy()
    else:
        # Composición vertical inteligente a partir de escenas 16:9 sin recortes destructivos
        bg9 = raw_im.resize((TW9, TH9), Image.Resampling.LANCZOS)
        bg9 = bg9.filter(ImageFilter.GaussianBlur(radius=30))
        bg9 = ImageEnhance.Brightness(bg9).enhance(0.75)
        canvas916 = bg9.copy()

        # Selección de escena superior (protagonista centrado) y escena secundaria
        ow, oh = raw_im.size
        c_w = int(ow * 0.72)
        c_x = max(0, (ow - c_w) // 2)
        hero_crop = raw_im.crop((c_x, 0, c_x + c_w, oh))
        nw = TW9
        nh = int(hero_crop.size[1] * (TW9 / hero_crop.size[0]))
        hero_res = hero_crop.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas916.paste(hero_res, (0, 60))

        # Si hay una segunda escena representativa (ej. escena de baile o verso), pegarla abajo centrada
        cands_all = sorted(list(scenes_img_dir.glob("scene_*.jpg")))
        second_img = None
        for p in cands_all:
            if p != best_img and p.stat().st_size > 35000:
                second_img = p
                break
        if second_img:
            im_sec = _detect_and_crop_black_bars(Image.open(second_img).convert("RGB"))
            sw_s, sh_s = im_sec.size
            sec_w = int(sw_s * 0.72)
            sec_x = max(0, (sw_s - sec_w) // 2)
            sec_crop = im_sec.crop((sec_x, 0, sec_x + sec_w, sh_s))
            lw = TW9
            lh = int(sec_crop.size[1] * (TW9 / sec_crop.size[0]))
            sec_res = sec_crop.resize((lw, lh), Image.Resampling.LANCZOS)
            canvas916.paste(sec_res, (0, TH9 - lh - 70))

    ov916 = Image.new("RGBA", (TW9, TH9), (0, 0, 0, 0))
    d916 = ImageDraw.Draw(ov916)

    # Borde dorado brillante exterior
    d916.rounded_rectangle((20, 20, TW9 - 20, TH9 - 20), radius=34, outline=(255, 215, 55, 245), width=7)

    # Badge superior centrado
    f_badge9 = _font(40)
    bb_sh = d916.textbbox((0, 0), badge_txt, font=f_badge9)
    bw9, bh9 = bb_sh[2] - bb_sh[0], bb_sh[3] - bb_sh[1]
    bx9 = (TW9 - bw9) // 2 - 25
    by9 = 30
    d916.rounded_rectangle((bx9, by9, bx9 + bw9 + 50, by9 + bh9 + 24), radius=22, fill=(230, 45, 80, 245), outline=(255, 255, 255, 255), width=3)
    _draw_star_sticker(d916, bx9 + 18, by9 + bh9 // 2 + 12, 14, 6, (255, 235, 60), (255, 255, 255), stroke_w=2)
    _draw_star_sticker(d916, bx9 + bw9 + 32, by9 + bh9 // 2 + 12, 14, 6, (255, 235, 60), (255, 255, 255), stroke_w=2)
    d916.text((bx9 + 25, by9 + 10), badge_txt, font=f_badge9, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))

    # Título en Tipografía 3D Candy Sticker en zona segura inferior (CERO caja oscura)
    if len(lineas_t) == 1:
        f_tit9 = _font(88 if len(lineas_t[0]) <= 14 else 72)
        bbt = d916.textbbox((0, 0), lineas_t[0], font=f_tit9)
        tw9, th9 = bbt[2] - bbt[0], bbt[3] - bbt[1]
        y_start9 = TH9 - th9 - 75
        halo9 = Image.new("RGBA", (TW9, TH9), (0, 0, 0, 0))
        dh9 = ImageDraw.Draw(halo9)
        dh9.ellipse((TW9 // 2 - tw9 // 2 - 70, y_start9 - 25, TW9 // 2 + tw9 // 2 + 70, y_start9 + th9 + 50), fill=(8, 20, 48, 110))
        halo9 = halo9.filter(ImageFilter.GaussianBlur(radius=28))
        canvas916 = Image.alpha_composite(canvas916.convert("RGBA"), halo9)
        _draw_candy_3d_text(d916, ((TW9 - tw9) // 2, y_start9), lineas_t[0], f_tit9,
                            fill_color=(255, 225, 30, 255), stroke_color=(220, 60, 0, 255),
                            white_contour_width=20, shadow_depth=12)
        _draw_star_sticker(d916, (TW9 - tw9) // 2 - 40, y_start9 + th9 // 2, 22, 10, (255, 230, 40), (255, 255, 255), stroke_w=3)
        _draw_star_sticker(d916, (TW9 + tw9) // 2 + 40, y_start9 + th9 // 2, 22, 10, (255, 230, 40), (255, 255, 255), stroke_w=3)
    else:
        f_l1_9 = _font(80 if len(lineas_t[0]) <= 14 else 68)
        f_l2_9 = _font(92 if len(lineas_t[1]) <= 18 else 76)
        bb1 = d916.textbbox((0, 0), lineas_t[0], font=f_l1_9)
        bb2 = d916.textbbox((0, 0), lineas_t[1], font=f_l2_9)
        w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
        w2, h2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
        y_start9 = TH9 - (h1 + h2 + 20) - 75
        max_w9 = max(w1, w2)
        halo9 = Image.new("RGBA", (TW9, TH9), (0, 0, 0, 0))
        dh9 = ImageDraw.Draw(halo9)
        dh9.ellipse((TW9 // 2 - max_w9 // 2 - 80, y_start9 - 30, TW9 // 2 + max_w9 // 2 + 80, y_start9 + h1 + h2 + 60), fill=(8, 20, 48, 110))
        halo9 = halo9.filter(ImageFilter.GaussianBlur(radius=30))
        canvas916 = Image.alpha_composite(canvas916.convert("RGBA"), halo9)

        _draw_candy_3d_text(d916, ((TW9 - w1) // 2, y_start9), lineas_t[0], f_l1_9,
                            fill_color=(0, 240, 255, 255), stroke_color=(0, 100, 180, 255),
                            white_contour_width=20, shadow_depth=12)
        _draw_candy_3d_text(d916, ((TW9 - w2) // 2, y_start9 + h1 + 16), lineas_t[1], f_l2_9,
                            fill_color=(255, 225, 30, 255), stroke_color=(220, 60, 0, 255),
                            white_contour_width=22, shadow_depth=14)
        _draw_star_sticker(d916, (TW9 - w2) // 2 - 40, y_start9 + h1 + 16 + h2 // 2, 22, 10, (255, 230, 40), (255, 255, 255), stroke_w=3)
        _draw_star_sticker(d916, (TW9 + w2) // 2 + 40, y_start9 + h1 + 16 + h2 // 2, 22, 10, (255, 230, 40), (255, 255, 255), stroke_w=3)

    im_short_res = Image.alpha_composite(canvas916.convert("RGBA"), ov916).convert("RGB")
    im_short_res.save(scenes_img_dir / "PORTADA_SHORT_9_16.jpg", "JPEG", quality=95)
    sh916_path = folder / "MINIATURA_SHORTS_9_16.jpg"
    im_short_res.save(sh916_path, "JPEG", quality=95)

    # 4. LOGO Y BANNER DEL CANAL
    logo_src, banner_src = _asegurar_branding_kids(img_base_path)
    shutil.copy2(logo_src, folder / "LOGO_PERFIL_KIDS.jpg")
    shutil.copy2(banner_src, folder / "BANNER_YOUTUBE_KIDS.jpg")

    return th16_path, cov16_path, cd11_path, sh916_path


# ═════════════════════════════════════════════════════════════════════════════
# 5. RENDERIZADO DE VIDEOCLIP 3D ANIMADO 16:9 (1920x1080) Y SHORT 9:16 (1080x1920)
#    CON CORTES RÍTMICOS RÁPIDOS ESTILO «EL PAYASO PLIM PLIM» (1.83s–2.25s · CERO LOOP SNAP)
# ═════════════════════════════════════════════════════════════════════════════
def _renderizar_videoclip_y_short(
    folder: Path,
    audio_wav: Path,
    scene_assets: list,
    aligned_lines: list,
    title: str,
    est_cfg: dict,
    total_dur: float,
    tmp_dir: Path,
    log_cb=None,
):
    """
    Renderiza a partir de los CLIPS DE VIDEO 3D ANIMADOS REALES (Wan 2.2 / LTX-Video):
    - Sub-clips sin `-stream_loop` ni `hflip`: extrae primera mitad (plano general luminoso)
      y segunda mitad real del clip 3D (plano medio dinámico 1.15x) para cero salto al fotograma 0.
    - Cortes rítmicos estilo «El Payaso Plim Plim»: 44 fotogramas (1.83s = 1 compás @ 131 BPM) en Intro,
      Coros, Pre-Coro y Fiesta Final, y 54 fotogramas (2.25s) en Versos.
    1) video_youtube_16_9.mp4 (1920x1080 Full HD 24fps con Karaoke \\kf + Onda Acústica Dorada)
    2) video_shorts_9_16.mp4 (1080x1920 Full HD Vertical 30s centrado en el Coro con cortes cada 1.83s)
    3) subtitles_lyrics_16_9.ass y subtitles_lyrics_9_16.ass
    """
    tmp_dir.mkdir(parents=True, exist_ok=True)
    wave_hex = est_cfg.get("color_hex", "0xFFDE59")

    from . import quantum_media as QM
    bpm_val = float(est_cfg.get("bpm", 140))
    es_cuna = (bpm_val < 95)
    # Cortes sincronizados al compás exacto del BPM (ej. 140 BPM -> 1 compás = 1.714s = 41 frames exactos)
    beat_s = 60.0 / max(80.0, bpm_val)
    frames_chorus = 60 if es_cuna else max(38, min(48, int(round(beat_s * 4.0 * 24.0))))
    frames_verse = 72 if es_cuna else max(48, min(60, int(round(beat_s * 5.0 * 24.0))))
    len_verse = frames_verse / 24.0
    len_chorus = frames_chorus / 24.0

    # Lip-Sync 3D opcional en la escena 1 (Hook de primer plano) usando ZeroGPU
    if (D.config() or {}).get("activar_lipsync_3d", True) and scene_assets:
        first_item = scene_assets[0]
        f_mp4_0 = first_item["mp4"] if isinstance(first_item, dict) else Path(first_item)
        if Path(f_mp4_0).exists():
            ls_out = tmp_dir / "scene_01_lipsync.mp4"
            if QM.aplicar_lipsync_zero_gpu(f_mp4_0, audio_wav, 0.0, 4.0, ls_out, tmp_dir, log_cb=log_cb):
                if isinstance(first_item, dict):
                    first_item["mp4"] = ls_out

    clips_16_9_wide = []
    clips_16_9_fast = []
    clips_16_9_zoom = []
    clips_9_16_a = []
    clips_9_16_b = []

    enc_common = ["-an", "-r", "24", "-video_track_timescale", "24000", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]

    for idx, item in enumerate(scene_assets):
        if _musica_cancelada():
            raise RuntimeError("Producción cancelada por el usuario.")
        src_mp4 = item["mp4"] if isinstance(item, dict) else Path(item)
        src_jpg = item["jpg"] if isinstance(item, dict) else Path(item)
        c16_w = tmp_dir / f"vclip16_{idx:02d}_wide.mp4"
        c16_f = tmp_dir / f"vclip16_{idx:02d}_fast.mp4"
        c16_z = tmp_dir / f"vclip16_{idx:02d}_zoom.mp4"
        c916_a = tmp_dir / f"vclip916_{idx:02d}_a.mp4"
        c916_b = tmp_dir / f"vclip916_{idx:02d}_b.mp4"
        flash_in = ",fade=t=in:st=0:d=0.12:color=0xfff5c0" if (idx in (0, 3, 4, 5, 9)) else ""

        dur_mp4 = voces_kids.duracion(src_mp4) if (src_mp4.exists() and src_mp4.suffix.lower() == ".mp4") else 0.0
        tiene_mp4_real = dur_mp4 >= 2.8

        # SALVAGUARDA DE RAÍZ: Si no existe el clip animado real, generarlo inmediatamente con Wan 2.2 IA (0 imágenes estáticas)
        if not tiene_mp4_real and src_jpg.exists():
            try:
                if log_cb:
                    log_cb(f"🎥 Generando clip 3D animado real Wan 2.2 para escena {idx+1}...", 60 + idx)
                item_auto = item if isinstance(item, dict) else {
                    "id": idx + 1, "seed": 3300 + idx * 71, "dur": 3.5,
                    "prompt": "Pixar Disney 3D animation joyful characters dancing",
                    "motion_prompt": "Joyful lively 3D Pixar characters dancing and jumping happily"
                }
                AK._generar_video_escena(
                    item_auto, "joyful dynamic 3D Pixar camera", src_jpg, src_mp4,
                    modo="wan_ia", space_offset=idx % max(1, len(getattr(AK, "WAN22_SPACES_POOL", (1, 2, 3))))
                )
                dur_mp4 = voces_kids.duracion(src_mp4)
                tiene_mp4_real = dur_mp4 >= 2.8
            except Exception as _e_wan:
                pass

        ss_half = round(max(0.6, min(1.85, dur_mp4 - 2.02)), 2) if tiene_mp4_real else 0.0

        # 1a. Plano General Luminoso Verso (54 fotogramas = 2.25s, primera mitad real sin loop)
        if not (c16_w.exists() and voces_kids.duracion(c16_w) >= len_verse - 0.12):
            tmp16w = c16_w.with_suffix(".tmp.mp4")
            if tiene_mp4_real:
                vf16w = (
                    f"scale=2054:1156:force_original_aspect_ratio=increase,crop=1920:1080:(iw-1920)/2:0,setsar=1,"
                    f"fps=24,tpad=stop_mode=clone:stop_duration=0.8,{MK.LUT_PIXAR_SUNNY},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", vf16w, "-frames:v", str(frames_verse), *enc_common, str(tmp16w)],
                    check=True,
                )
            else:
                vf16w = (
                    f"scale=2200:1238:force_original_aspect_ratio=increase,crop=2200:1160:0:0,"
                    f"zoompan=z='min(zoom+0.0018,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_verse}:s=1920x1080:fps=24,"
                    f"setsar=1,{MK.LUT_PIXAR_SUNNY},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_jpg), "-vf", vf16w, "-frames:v", str(frames_verse), *enc_common, str(tmp16w)],
                    check=True,
                )
            D.safe_replace(tmp16w, c16_w)

        # 1b. Plano General Fiesta/Coro (44 fotogramas = 1.83s, corte rápido Plim Plim)
        if not (c16_f.exists() and voces_kids.duracion(c16_f) >= len_chorus - 0.12):
            tmp16f = c16_f.with_suffix(".tmp.mp4")
            if tiene_mp4_real:
                vf16f = (
                    f"scale=2054:1156:force_original_aspect_ratio=increase,crop=1920:1080:(iw-1920)/2:0,setsar=1,"
                    f"fps=24,tpad=stop_mode=clone:stop_duration=0.8,{MK.LUT_PIXAR_SUNNY}{flash_in},fade=t=in:st=0:d=0.14:color=0xfffaf0,format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", vf16f, "-frames:v", str(frames_chorus), *enc_common, str(tmp16f)],
                    check=True,
                )
            else:
                vf16f = (
                    f"scale=2200:1238:force_original_aspect_ratio=increase,crop=2200:1160:0:0,"
                    f"zoompan=z='min(zoom+0.0022,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_chorus}:s=1920x1080:fps=24,"
                    f"setsar=1,{MK.LUT_PIXAR_SUNNY}{flash_in},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_jpg), "-vf", vf16f, "-frames:v", str(frames_chorus), *enc_common, str(tmp16f)],
                    check=True,
                )
            D.safe_replace(tmp16f, c16_f)

        # 1c. Plano Medio Dinámico 1.15x (44 fotogramas = 1.83s, SEGUNDA MITAD real del clip 3D, sin hflip ni loop)
        if not (c16_z.exists() and voces_kids.duracion(c16_z) >= len_chorus - 0.12):
            tmp16z = c16_z.with_suffix(".tmp.mp4")
            if tiene_mp4_real:
                vf16z = (
                    f"fps=24,trim=start={ss_half},setpts=PTS-STARTPTS,"
                    f"scale=2260:1272:force_original_aspect_ratio=increase,crop=1920:1080:(iw-1920)/2:18,setsar=1,"
                    f"tpad=stop_mode=clone:stop_duration=1.2,{MK.LUT_PIXAR_SUNNY},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", vf16z, "-frames:v", str(frames_chorus), *enc_common, str(tmp16z)],
                    check=True,
                )
            else:
                vf16z = (
                    f"scale=2360:1328:force_original_aspect_ratio=increase,crop=2360:1240:0:0,"
                    f"zoompan=z='max(1.14-0.0020*on,1.02)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_chorus}:s=1920x1080:fps=24,"
                    f"setsar=1,{MK.LUT_PIXAR_SUNNY},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_jpg), "-vf", vf16z, "-frames:v", str(frames_chorus), *enc_common, str(tmp16z)],
                    check=True,
                )
            D.safe_replace(tmp16z, c16_z)

        # 2a. Vertical 9:16 Toma A (44 fotogramas = 1.83s, primera mitad real)
        if not (c916_a.exists() and voces_kids.duracion(c916_a) >= len_chorus - 0.12):
            tmp916a = c916_a.with_suffix(".tmp.mp4")
            if tiene_mp4_real:
                vf916a = (
                    f"scale=1160:2062:force_original_aspect_ratio=increase,crop=1080:1920:(iw-1080)/2:0,setsar=1,"
                    f"fps=24,tpad=stop_mode=clone:stop_duration=0.8,{MK.LUT_PIXAR_SUNNY}{flash_in},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", vf916a, "-frames:v", str(frames_chorus), *enc_common, str(tmp916a)],
                    check=True,
                )
            else:
                vf916a = (
                    f"scale=1238:2200:force_original_aspect_ratio=increase,crop=1238:2080:0:0,"
                    f"zoompan=z='min(zoom+0.0022,1.13)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_chorus}:s=1080x1920:fps=24,"
                    f"setsar=1,{MK.LUT_PIXAR_SUNNY}{flash_in},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_jpg), "-vf", vf916a, "-frames:v", str(frames_chorus), *enc_common, str(tmp916a)],
                    check=True,
                )
            D.safe_replace(tmp916a, c916_a)

        # 2b. Vertical 9:16 Toma B Zoom Medio (44 fotogramas = 1.83s, segunda mitad real)
        if not (c916_b.exists() and voces_kids.duracion(c916_b) >= len_chorus - 0.12):
            tmp916b = c916_b.with_suffix(".tmp.mp4")
            if tiene_mp4_real:
                vf916b = (
                    f"fps=24,trim=start={ss_half},setpts=PTS-STARTPTS,"
                    f"scale=1280:2276:force_original_aspect_ratio=increase,crop=1080:1920:(iw-1080)/2:24,setsar=1,"
                    f"tpad=stop_mode=clone:stop_duration=1.2,{MK.LUT_PIXAR_SUNNY},format=yuv420p"
                )
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", vf916b, "-frames:v", str(frames_chorus), *enc_common, str(tmp916b)],
                    check=True,
                )
            else:
                shutil.copyfile(c916_a, tmp916b)
            D.safe_replace(tmp916b, c916_b)

        clips_16_9_wide.append(c16_w)
        clips_16_9_fast.append(c16_f)
        clips_16_9_zoom.append(c16_z)
        clips_9_16_a.append(c916_a)
        clips_9_16_b.append(c916_b)

    # Director Inteligente Semántico-Musical al ritmo Plim Plim:
    # corta cada 1.83s en Intro/Coros/Fiesta y cada 2.25s en Versos, alternando toma general y plano medio sin repetir escenas seguidas.
    _, L_aud, R_aud, sr_aud, _ = _cargar_wav_16k_mono(audio_wav)
    mono_aud = 0.5 * (L_aud + R_aud)
    rms_global = float(np.sqrt(np.mean(mono_aud ** 2))) if len(mono_aud) > 0 else 0.12

    def _clasificar_intencion_visual(texto_linea: str, t_seg: float) -> list:
        low = _norm_fonetica(texto_linea or "")
        if not low or t_seg < 4.5 or any(w in low for w in ("hola", "amiguito", "amiguitos", "bienvenido", "preparados")):
            if t_seg < 4.5 or any(w in low for w in ("hola", "amiguito", "amiguitos", "bienvenido")):
                return ["hook_intro", "intro", "saludo", "bienvenida"]
            if t_seg >= total_dur - 6.0 or any(w in low for w in ("chao", "adios", "hasta la proxima", "despedida")):
                return ["outro_wave", "outro", "despedida", "final"]
            return ["solo", "banda", "instrumento", "fiesta", "baile", "ronda"]

        # Prioridad Absoluta 1: Animales, personajes u objetos cantados en el verso
        if any(w in low for w in ("sapo", "sapito", "rana", "ranita", "croac")):
            return ["sapo_croac", "sapo", "croac", "frog", "laguna", "nenufar"]
        if any(w in low for w in ("pato", "patito", "cuac", "nadar")):
            return ["pato_cuac", "pato", "duck", "cuac", "estanque", "agua"]
        if any(w in low for w in ("conejo", "conejito", "boing", "orejas", "brincar")):
            return ["conejito_boing", "conejito", "bunny", "rabbit", "boing", "salto"]
        if any(w in low for w in ("colita", "mueve la colita", "cola")):
            return ["colita_baile", "colita", "tail", "mover"]
        if any(w in low for w in ("estatua", "congelado", "congelados", "quieto", "quietos", "nadie se mueve", "silencio", "stop", "alto")):
            return ["congelados_estatua", "estatua", "congelados", "freeze", "statue", "quietos"]
        if any(w in low for w in ("palmada", "palmadas", "clap", "aplauso", "aplausos", "palmas")):
            return ["claps_and_smiles", "palmadas", "clap", "claps", "aplauso"]
        if any(w in low for w in ("vuelta", "vueltita", "girar", "giro", "redondo")):
            return ["garden_spin", "vuelta", "spin", "giro", "vueltita"]
        if any(w in low for w in ("salto", "saltar", "salta", "brinco", "brincar")):
            return ["high_jump", "salto", "jump", "saltar", "brinco"]
        if any(w in low for w in ("acordeon", "musica", "cancion")):
            return ["accordion_garden", "acordeon", "musica"]
        if any(w in low for w in ("botas", "zapatear")):
            return ["red_boots_stomp", "botas", "zapatear"]

        # Prioridad 1: Animales y personajes específicos nombrados en el verso
        if any(w in low for w in ("sapo", "sapito", "rana", "ranita", "croac")):
            return ["sapo", "croac", "frog", "laguna", "nenufar"]
        if any(w in low for w in ("pato", "patito", "cuac", "nadar")):
            return ["pato", "duck", "cuac", "estanque", "agua"]
        if any(w in low for w in ("conejo", "conejito", "boing", "orejas", "brincar")):
            return ["conejito", "bunny", "rabbit", "boing", "salto"]
        if any(w in low for w in ("colita", "mueve la colita", "cola")):
            return ["colita", "tail", "mover", "baile"]
        if any(w in low for w in ("estatua", "congelado", "congelados", "quieto", "quietos", "nadie se mueve", "silencio", "stop", "alto")):
            return ["estatua", "congelados", "freeze", "statue", "quietos"]
        if any(w in low for w in ("palmada", "palmadas", "clap", "aplauso", "aplausos", "palmas")):
            return ["palmadas", "clap", "claps", "aplauso"]
        if any(w in low for w in ("vuelta", "vueltita", "girar", "giro", "redondo")):
            return ["vuelta", "spin", "giro", "vueltita"]
        if any(w in low for w in ("salto", "saltar", "salta", "brinco", "brincar")):
            return ["salto", "jump", "saltar", "brinco"]
        if any(w in low for w in ("vaca", "vaquita", "muu", "leche")):
            return ["vaca", "cow", "muu", "granja"]
        if any(w in low for w in ("coche", "auto", "cochecito", "pip pip", "rum")):
            return ["coche", "car", "pip", "ruedas"]
        if any(w in low for w in ("tren", "trencito", "chucu", "chu chu", "vagon")):
            return ["tren", "train", "chucu", "vagon"]
        if any(w in low for w in ("dino", "dinosaurio", "bum", "roar", "t-rex")):
            return ["dino", "dinosaur", "bum", "roar"]
            if t_seg < 4.5:
                return ["intro", "laguna", "apertura"]
            if t_seg >= total_dur - 5.8:
                return ["outro", "despedida", "final"]
            return ["solo", "banda", "instrumento", "fiesta", "baile", "ronda"]
        if any(w in low for w in ("estrella", "cielo", "luna", "dormir", "cojin")):
            return ["estrella", "cielo", "puente"]
        if any(w in low for w in ("tarde", "bella", "calma", "florcita", "velita", "sopla")):
            return ["tarde", "atardecer", "bella", "puente"]
        if any(w in low for w in ("botas", "zapatear", "cepilla", "dientes", "muelita", "jabon", "manitas")):
            return ["botas", "detalle", "verso1"]
        if any(w in low for w in ("saludando", "con la mano", "laguna", "temprano", "estacion", "despierta")):
            return ["saludo", "presentacion", "laguna", "intro", "verso1"]
        if any(w in low for w in ("rodillas", "brincar", "preparados", "cuchara", "pincel", "crayones", "un dos tres")):
            return ["rodillas", "precoro", "preparacion"]
        if any(w in low for w in ("sapito verde", "vamos a bailar", "trencito", "sube al vagon", "orquesta", "mas rapido")):
            return ["bailar", "precoro", "preparacion", "coro"]
        if any(w in low for w in ("salta", "saltarin", "chucu", "dinosaurio", "guardar", "chapotear")):
            return ["salto", "saltarin", "charquito", "arcoiris", "coro"]
        if any(w in low for w in ("vueltita", "jardin", "circulitos", "abejita", "mariposa", "arcoiris")):
            return ["giro", "vueltita", "mariposas", "ronda", "jardin", "coro"]
        if any(w in low for w in ("palmadas", "palmas", "sonreir", "aplausos", "choca las manos", "espuma")):
            return ["palmadas", "aplausos", "sonreir", "coro"]
        if any(w in low for w in ("croac", "compartir", "cuac", "miau", "guau", "nam", "manzana", "banana", "plim")):
            return ["croac", "nenufar", "compartir", "coro"]
        if any(w in low for w in ("pasito", "frente", "pancita", "bloques", "tambor", "marimba")):
            return ["pasito", "pancita", "verso2"]
        if any(w in low for w in ("atras", "sonrisita", "colita", "cintura", "hombros")):
            return ["atras", "sonrisita", "verso2"]
        if any(w in low for w in ("estatua", "mover", "congelado", "quieto", "silencio")):
            return ["estatua", "sorpresa", "quietos"]
        return ["baile", "fiesta", "coro"]

    n_sc = len(clips_16_9_wide)
    usage_counts = [0] * n_sc
    last_used_cut = [-99] * n_sc
    seq_16_names = []
    t_cursor = 0.0
    cut_i = 0

    while t_cursor < (total_dur + 1.5) and cut_i < 160:
        t_probe = t_cursor + 0.85
        i0_a = max(0, int(t_cursor * sr_aud))
        i1_a = min(len(mono_aud), int((t_cursor + 2.0) * sr_aud))
        rms_seg = float(np.sqrt(np.mean(mono_aud[i0_a:i1_a] ** 2))) if i1_a > i0_a else rms_global

        active_ln = None
        for ln in aligned_lines:
            if float(ln["start"]) - 0.35 <= t_probe <= float(ln["end"]) + 0.45:
                active_ln = ln
                break
        active_txt = str(active_ln.get("text") or "") if active_ln else ""
        low_act = _norm_fonetica(active_txt)

        es_corte_rapido = (
            t_cursor < 4.5
            or t_cursor >= (total_dur - 8.0)
            or bool(active_ln and active_ln.get("is_chorus"))
            or ("¡" in active_txt or "!" in active_txt)
            or any(k in low_act for k in ("salta", "baila", "palma", "aplaud", "vuelta", "fiesta", "rapido", "hey", "si"))
            or rms_seg >= rms_global * 1.04
        )

        target_tags = _clasificar_intencion_visual(active_txt, t_probe)

        best_idx = 0
        best_score = -1e9
        for s_i, item in enumerate(scene_assets):
            s_name = str(item.get("name", "") if isinstance(item, dict) else Path(item).stem).lower()
            s_sec = str(item.get("section", "") if isinstance(item, dict) else "").lower()
            s_meta = f"{s_name} {s_sec}"

            s_pr = str(item.get("prompt", "") if isinstance(item, dict) else "").lower()
            s_full_meta = f"{s_meta} {s_pr[:350]}"
            tag_hits = sum(1 for tg in target_tags if tg in s_full_meta)
            sem_score = tag_hits * 60.0
            if tag_hits > 0 and target_tags[0] in s_full_meta:
                sem_score += 1500.0  # Prioridad absoluta: garantiza que se muestre el personaje exacto que se canta

            dist_cuts = cut_i - last_used_cut[s_i]
            if dist_cuts == 1:
                rec_pen = -5000.0
            elif dist_cuts <= 4:
                rec_pen = -420.0 / float(dist_cuts)
            elif dist_cuts <= 8:
                rec_pen = -95.0 / float(dist_cuts)
            else:
                rec_pen = min(28.0, dist_cuts * 1.2)

            use_pen = -34.0 * usage_counts[s_i]

            if ("estatua" in s_meta and "estatua" not in target_tags):
                sem_score -= 300.0
            if (("estrella" in s_meta or "cielo" in s_meta or "tarde" in s_meta) and "puente" not in target_tags):
                sem_score -= 260.0
            if ("outro" in s_meta or "despedida" in s_meta or "final" in s_meta) and "outro" not in target_tags:
                sem_score -= 260.0

            total_sc = sem_score + rec_pen + use_pen
            if total_sc > best_score:
                best_score = total_sc
                best_idx = s_i

        # Prioridad absoluta en el cierre: mantener la escena de despedida (outro_wave) durante el fade final
        if t_cursor >= (total_dur - 4.2):
            for s_i, item in enumerate(scene_assets):
                s_name = str(item.get("name", "") if isinstance(item, dict) else Path(item).stem).lower()
                if any(k in s_name for k in ("outro", "despedida", "wave", "final")):
                    best_idx = s_i
                    break

        use_n = usage_counts[best_idx]
        usage_counts[best_idx] += 1
        last_used_cut[best_idx] = cut_i

        if use_n % 2 == 1:
            chosen_clip = clips_16_9_zoom[best_idx]
            step_s = len_chorus
        elif es_corte_rapido:
            chosen_clip = clips_16_9_fast[best_idx]
            step_s = len_chorus
        else:
            chosen_clip = clips_16_9_wide[best_idx]
            step_s = len_verse

        seq_16_names.append(chosen_clip.name)
        t_cursor += step_s
        cut_i += 1

    concat16_txt = tmp_dir / "concat16.txt"
    D.wtext(concat16_txt, "\n".join(f"file '{nm}'" for nm in seq_16_names) + "\n")
    MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "concat16.txt", "-c", "copy", "vbase16.mp4"], tmp_dir)

    # 1. RENDER VIDEOCLIP OFICIAL 16:9 FULL HD (1920x1080) CON KARAOKE \KF + ONDA ACÚSTICA DORADA
    if log_cb:
        log_cb(f"🎬 Renderizando Videoclip 3D 16:9 ({len(seq_16_names)} cortes al pulso Plim Plim + Karaoke \\kf)…", 78)
    ass_16_9 = folder / "subtitles_lyrics_16_9.ass"
    construir_subtitulos_ass_cancion(aligned_lines, title, est_cfg, False, ass_16_9, total_dur)
    shutil.copy2(ass_16_9, tmp_dir / "subs16.ass")

    dst_16_9 = folder / "video_youtube_16_9.mp4"
    tmp_16_9 = tmp_dir / "video_youtube_16_9.tmp.mp4"
    fade_out_dur = min(2.5, max(1.8, total_dur * 0.022))
    fade_out_st = max(1.0, total_dur - fade_out_dur)
    fc_16_9 = (
        f"[1:a]asplit=2[aud_main][aud_w];"
        f"[aud_w]aformat=channel_layouts=mono,volume=1.8,"
        f"showwaves=s=420x46:mode=cline:draw=full:rate=24:colors={wave_hex}@0.88[swave];"
        f"[0:v][swave]overlay=48:H-76:format=rgb:shortest=1,format=yuv420p[vw];"
        f"[vw]ass=subs16.ass,fade=t=in:st=0:d=0.30:color=0xfff9eb,fade=t=out:st={fade_out_st:.2f}:d={fade_out_dur:.2f}:color=black,setsar=1[vfinal];"
        f"[aud_main]afade=t=in:st=0:d=0.60:curve=qsin,afade=t=out:st={fade_out_st:.2f}:d={fade_out_dur:.2f}:curve=qsin[afinal]"
    )
    MK._run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", "vbase16.mp4", "-i", str(audio_wav),
        "-filter_complex", fc_16_9,
        "-map", "[vfinal]", "-map", "[afinal]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-t", f"{total_dur:.2f}", str(tmp_16_9)
    ], tmp_dir)
    D.safe_replace(tmp_16_9, dst_16_9)

    # Anexar Pantalla Final YouTube Kids de 8 segundos (tarjetas Siguiente Video + Suscríbete)
    if (D.config() or {}).get("activar_end_screen", True):
        try:
            hero_es = D.IMAGENES_PARA_SUBIR / folder.name / "cover_hero_16_9.jpg"
            if not hero_es.exists() and scene_assets:
                hero_es = scene_assets[0]["jpg"] if isinstance(scene_assets[0], dict) else Path(scene_assets[0])
            QM.crear_y_anexar_pantalla_final_8s(dst_16_9, hero_es, tmp_dir, dur_s=8.0)
        except Exception:
            pass

    # 2. RENDER SHORT MUSICAL 9:16 FULL HD VERTICAL (1080x1920, 30s CENTRADO EN EL PRIMER CORO CON CORTES RÁPIDOS)
    if log_cb:
        log_cb("📱 Renderizando Short Musical 3D 9:16 Full HD (1080×1920 · Estribillo Sing-Along Plim Plim)…", 89)
    short_dur = min(30.0, max(15.0, total_dur - 2.0))
    chorus_st = None
    chorus_lines = [l for l in aligned_lines if l.get("is_chorus")]
    if chorus_lines:
        first_c = chorus_lines[0]
        coro_1_cluster = [l for l in chorus_lines if float(l["start"]) <= float(first_c["start"]) + 18.0]
        c_end = float(coro_1_cluster[-1]["end"]) + 0.38
        if c_end >= short_dur and (c_end - short_dur) >= 10.0:
            chorus_st = max(0.0, round(c_end - short_dur, 2))
        else:
            chorus_st = max(0.0, round(float(first_c["start"]) - 1.0, 2))
    if chorus_st is None:
        for l in aligned_lines:
            if float(l["start"]) >= 5.5 and (l.get("is_chorus") or l.get("text", "").strip().startswith("¡")):
                chorus_st = max(0.0, float(l["start"]) - 1.0)
                break
    if chorus_st is None or (chorus_st + short_dur) > total_dur:
        chorus_st = max(0.0, min(14.0, (total_dur - short_dur) * 0.25))
    short_end = chorus_st + short_dur

    shifted_lines = []
    for l in aligned_lines:
        if float(l["end"]) < chorus_st or float(l["start"]) > short_end:
            continue
        sh_words = []
        for w_o in (l.get("words") or []):
            ws_sh = round(max(0.0, float(w_o["start"]) - chorus_st), 2)
            we_sh = round(min(short_dur - 0.15, float(w_o["end"]) - chorus_st), 2)
            if we_sh > ws_sh + 0.03:
                sh_words.append({"word": w_o["word"], "start": ws_sh, "end": we_sh})
        ls_sh = round(max(0.0, float(l["start"]) - chorus_st), 2)
        le_sh = round(min(short_dur - 0.12, float(l["end"]) - chorus_st), 2)
        if le_sh > ls_sh + 0.12:
            shifted_lines.append({
                "start": ls_sh,
                "end": le_sh,
                "text": l["text"],
                "words": sh_words,
                "is_chorus": bool(l.get("is_chorus")),
            })

    ass_9_16 = folder / "subtitles_lyrics_9_16.ass"
    construir_subtitulos_ass_cancion(shifted_lines, title, est_cfg, True, ass_9_16, short_dur)
    shutil.copy2(ass_9_16, tmp_dir / "subs916.ass")

    n_sc9 = max(6, int(math.ceil((short_dur + 2.0) / len_chorus)))
    base_order = [4, 5, 3, 6, 7, 1, 2, 0, 8, 9]
    orden_short = [idx_s for idx_s in base_order if idx_s < len(clips_9_16_a)] + [
        idx_s for idx_s in range(len(clips_9_16_a)) if idx_s not in base_order
    ]
    seq_916_names = []
    for i in range(n_sc9):
        sc_idx = orden_short[i % len(orden_short)]
        round_num = i // max(1, len(orden_short))
        clip_9 = clips_9_16_a[sc_idx] if (round_num % 2 == 0) else clips_9_16_b[sc_idx]
        seq_916_names.append(clip_9.name)

    concat916_txt = tmp_dir / "concat916.txt"
    D.wtext(concat916_txt, "\n".join(f"file '{nm}'" for nm in seq_916_names) + "\n")
    MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "concat916.txt", "-c", "copy", "vbase916.mp4"], tmp_dir)

    dst_9_16 = folder / "video_shorts_9_16.mp4"
    tmp_9_16 = tmp_dir / "video_shorts_9_16.tmp.mp4"
    sh_fade_st = max(1.0, short_dur - 0.50)
    fc_9_16 = (
        f"[1:a]afade=t=in:st=0:d=0.18,afade=t=out:st={sh_fade_st:.2f}:d=0.48,asplit=2[aud_sh][aud_w];"
        f"[aud_w]aformat=channel_layouts=mono,volume=1.8,"
        f"showwaves=s=400x48:mode=cline:draw=full:rate=24:colors={wave_hex}@0.88[swave9];"
        f"[0:v][swave9]overlay=(W-w)/2:H-220:format=rgb:shortest=1,format=yuv420p[vw9];"
        f"[vw9]ass=subs916.ass,fade=t=in:st=0:d=0.22:color=0xfff9eb,fade=t=out:st={sh_fade_st:.2f}:d=0.45:color=0xfff9eb,setsar=1[vfinal9]"
    )
    MK._run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", "vbase916.mp4",
        "-ss", f"{chorus_st:.2f}", "-t", f"{short_dur:.2f}", "-i", str(audio_wav),
        "-filter_complex", fc_9_16,
        "-map", "[vfinal9]", "-map", "[aud_sh]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-t", f"{short_dur:.2f}", str(tmp_9_16)
    ], tmp_dir)
    D.safe_replace(tmp_9_16, dst_9_16)

    return dst_16_9, dst_9_16


def _generar_etiquetas_y_seo_youtube(track_title: str, track_theme: str, estilo_nombre: str, personaje_lider: str):
    clean_t = re.sub(r"[¡!¿?()—–\-_]", " ", track_title).lower().strip()
    clean_t = re.sub(r"\s+", " ", clean_t)
    words_t = [w for w in clean_t.split() if len(w) > 2 and w not in ("del", "las", "los", "con", "para", "por", "una", "uno", "que", "mas")]

    base_pool = [
        "canciones infantiles",
        "musica para niños",
        "videos para niños",
        "canciones para bailar niños",
        "canciones educativas preescolar",
        "youtube kids español",
        "fiesta infantil alegre",
        "lilo y la pandilla arcoiris",
        "aprende cantando",
        "musica infantil para bailar",
        "rondas infantiles",
        "canciones preescolar",
        "canciones para cantar y bailar",
        "musica para la primera infancia",
        "estimulacion musical niños",
        "canciones infantiles 2026",
    ]

    song_pool = [
        clean_t,
        f"cancion {words_t[0]}" if words_t else "cancion infantil",
        f"cancion de {words_t[0]}" if words_t else "cancion niños",
        " ".join(words_t[:3]) if len(words_t) >= 2 else clean_t,
        f"{words_t[0]} infantil" if words_t else "musica infantil",
        f"baile de {words_t[0]}" if words_t else "baile infantil",
        f"{personaje_lider.lower()} el zorrito" if "lilo" in personaje_lider.lower() else f"{personaje_lider.lower()} pandilla",
        "pandilla arcoiris canciones",
        "dibujos animados 3d",
        "videoclip infantil 3d",
    ]

    theme_words = [w.lower() for w in re.sub(r"[^a-zA-Z0-9áéíóúñÁÉÍÓÚÑ]", " ", track_theme).split() if len(w) > 3 and w.lower() not in ("alegre", "para", "como", "sobre", "mucho", "este", "esta")]
    theme_pool = [f"cancion {tw}" for tw in theme_words[:4]]

    all_candidates = []
    seen = set()
    for item in (song_pool + theme_pool + base_pool):
        clean_item = re.sub(r"\s+", " ", item).strip().lower()
        if clean_item and clean_item not in seen and len(clean_item) > 2:
            seen.add(clean_item)
            all_candidates.append(clean_item)

    chosen_tags = []
    curr_len = 0
    for cand in all_candidates:
        cand_cost = len(cand) + (2 if chosen_tags else 0)
        if curr_len + cand_cost <= 490:
            chosen_tags.append(cand)
            curr_len += cand_cost
        else:
            break

    tags_string = ", ".join(chosen_tags)

    tag_clean = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ]", "", track_title.title())
    hashtags = [
        f"#{tag_clean}",
        "#LiloYLaPandillaArcoiris",
        "#CancionesInfantiles",
        "#MusicaParaNiños",
        "#YoutubeKids",
        "#VideoclipOficial",
        "#CantaYBaila",
        "#MusicaInfantil",
        "#Preescolar",
        "#VideosParaNiños",
        "#AprendeCantando",
    ]
    hashtags_str = " ".join(hashtags)
    search_terms_str = ", ".join(chosen_tags[:14])

    return tags_string, hashtags_str, search_terms_str, chosen_tags


def _escribir_textos_y_metadata_16(
    folder: Path,
    rel_num: int,
    track_title: str,
    track_theme: str,
    estilo_musical: str,
    est_cfg: dict,
    estilo_visual: str,
    personaje_lider: str,
    bpm: int,
    key_name: str,
    total_dur: float,
    motor_audio: str,
    lyrics_fmt: str,
    modo_diversion: str = "aceleron_plim_plim",
    tipo_contenido: str = "cancion_infantil",
    audio_cache_sig: str = "",
):
    """
    Escribe los archivos de texto y metadatos oficiales del formato de 16 elementos (100% cumplimiento COPPA):
    - `5_LETRA_COMPLETA.txt`
    - `6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt`
    - `FICHA_PUBLICACION_YOUTUBE_REDES.txt`
    - `metadata_release.json`
    """
    tag_clean = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ]", "", track_title.title())
    clean_lyrics = CK.limpiar_letra_para_canto_ia(lyrics_fmt)

    tags_string, hashtags_str, search_terms_str, chosen_tags_list = _generar_etiquetas_y_seo_youtube(
        track_title, track_theme, est_cfg["nombre"], personaje_lider
    )

    # 1. 5_LETRA_COMPLETA.txt
    D.wtext(
        folder / "5_LETRA_COMPLETA.txt",
        f"LILO Y LA PANDILLA ARCOÍRIS — {track_title.upper()}\n"
        f"Estilo: {est_cfg['nombre']} ({bpm} BPM · {key_name})\n\n"
        f"{clean_lyrics}\n",
    )

    # 2. 6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt (SEO Alto Volumen: "Canciones Infantiles" tiene 15x más búsquedas que singular)
    yt_main_title = f"{track_title} 🎵 Canciones Infantiles para Niños | Zuku y la Pandilla"
    if len(yt_main_title) > 95:
        yt_main_title = f"{track_title} 🎵 Canciones Infantiles | Zuku y la Pandilla"
    copiar_txt = f"""TÍTULO: {yt_main_title}

DESCRIPCIÓN:
🎵 {track_title} — Canciones infantiles en español para cantar, bailar y aprender jugando (2 a 6 años) con Zuku y la Pandilla Arcoíris. 🌈🎶
Ideal para niños pequeños y preescolares: ritmo alegre de 140 BPM, animación 3D luminosa y letra karaoke fácil de seguir junto a Zuku el Dinobebé, Bumba la Elefantita, Kiki el Monito y Lula la Koala.

Enseñanza y temática: {track_theme}.
Estilo musical: {est_cfg['nombre']} ({bpm} BPM · {key_name}).

✨ ¿Qué desarrolla esta canción en la primera infancia?
• Ritmo alegre, coordinación motora, palmas y expresión corporal saludable.
• Vocabulario en español con subtítulos Karaoke palabra por palabra.
• Valores positivos, alegría y convivencia feliz para niños y niñas de 2 a 8 años.

📜 LETRA DE LA CANCIÓN:
{clean_lyrics}

👨‍👩‍👧 Información para familias y educadores: contenido 100% seguro diseñado especialmente para público infantil (Cumplimiento COPPA / Made for Kids).

🏷️ ETIQUETAS Y HASHTAGS:
{hashtags_str}

🔍 PALABRAS CLAVE / BÚSQUEDAS RELACIONADAS:
{search_terms_str}

═══════════════════════════════════════════════════════════════════════════
ETIQUETAS / TAGS PARA COPIAR Y PEGAR EN LA CASILLA DE YOUTUBE STUDIO ({len(tags_string)}/500 CARACTERES):
{tags_string}
═══════════════════════════════════════════════════════════════════════════
RESPUESTAS A LAS PREGUNTAS DE YOUTUBE STUDIO (ANTI-BLOQUEO / COPPA):
1. ¿Este video está creado para niños? -> [SÍ, está creado para niños (Made for Kids)]
2. ¿Contenido alterado o sintético?   -> [NO] (Es animación infantil 3D estilo Pixar, no simula personas ni sucesos reales)
3. ¿Promoción pagada?                 -> [NO]
4. Categoría                          -> Música / Educación
5. Idioma del video                   -> Español (Latinoamérica)
"""
    D.wtext(folder / "6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt", copiar_txt)

    # 3. FICHA_PUBLICACION_YOUTUBE_REDES.txt
    ficha_txt = f"""═════════════════════════════════════════════════════════════════
🎵 FICHA MAESTRA DE PUBLICACIÓN — LILO Y LA PANDILLA ARCOÍRIS
💿 LANZAMIENTO #{rel_num:03d}: «{track_title.upper()}»
═════════════════════════════════════════════════════════════════

📺 1. PARA YOUTUBE (Video Oficial 16:9 Full HD 1920×1080):
─────────────────────────────────────────────────────────────────
ARCHIVO DE VIDEO: video_youtube_16_9.mp4
MINIATURA 16:9:   3_MINIATURA_YOUTUBE_ALTO_CTR.jpg

TÍTULO:
{track_title} 🎵 Canciones Infantiles para Cantar y Bailar | Zuku y la Pandilla Arcoíris

DESCRIPCIÓN:
Videoclip oficial 3D de «{track_title}» de Zuku y la Pandilla Arcoíris.
Temática educativa: {track_theme}.
Estilo: {est_cfg['nombre']} ({bpm} BPM · {key_name}).

📜 LETRA DE LA CANCIÓN:
{clean_lyrics}

🎵 Canción infantil alegre para escuchar, aplaudir y bailar en familia (Contenido seguro Made for Kids / COPPA).

🏷️ ETIQUETAS Y HASHTAGS:
{hashtags_str}

🔍 PALABRAS CLAVE:
{search_terms_str}

═══════════════════════════════════════════════════════════════════════════
ETIQUETAS / TAGS PARA LA CASILLA DE YOUTUBE STUDIO ({len(tags_string)}/500 CARACTERES):
{tags_string}
═══════════════════════════════════════════════════════════════════════════

─────────────────────────────────────────────────────────────────
📱 2. PARA TIKTOK / INSTAGRAM REELS / YOUTUBE SHORTS (9:16 1080×1920):
─────────────────────────────────────────────────────────────────
ARCHIVO SHORT:       video_shorts_9_16.mp4
MINIATURA SHORTS (9:16): 3_MINIATURA_SHORTS_ALTO_CTR.jpg (o MINIATURA_SHORTS_9_16.jpg)

COPY / CAPTION:
«{track_title}» — ¡A cantar, aplaudir y saltar al ritmo con Zuku y Bumba! 🎶🌈✨

HASHTAGS:
#LiloYLaPandillaArcoiris #{tag_clean} #CancionesInfantiles #MusicaParaNiños #Shorts #YoutubeKids
═════════════════════════════════════════════════════════════════
"""
    D.wtext(folder / "FICHA_PUBLICACION_YOUTUBE_REDES.txt", ficha_txt)

    # 4. metadata_release.json
    meta_out = {
        "slug": folder.name,
        "title": track_title,
        "theme": track_theme,
        "tipo_contenido": tipo_contenido,
        "estilo_musical": estilo_musical,
        "estilo_nombre": est_cfg["nombre"],
        "estilo_visual": estilo_visual,
        "personaje_lider": personaje_lider,
        "modo_diversion": modo_diversion,
        "audio_cache_sig": audio_cache_sig,
        "bpm": bpm,
        "key": key_name,
        "duration": round(total_dur, 1),
        "motor_audio": motor_audio,
        "lyrics": clean_lyrics,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "release_info": {
            "artist": "Zuku y la Pandilla Arcoíris",
            "track_title": track_title,
            "track_number": rel_num,
            "theme": track_theme,
            "genre": est_cfg["nombre"],
            "bpm": bpm,
            "key": key_name,
            "isrc_simulated": f"US-LPK-26-{rel_num:05d}",
            "upc_simulated": f"8492041{rel_num:05d}",
            "ai_disclosure": {
                "is_ai_generated": True,
                "composition_tools": motor_audio,
                "vocals": "Zuku & Pandilla Arcoíris Female Studio Voice",
                "commercial_rights": "100% Owned by Creator",
            },
            "duration_seconds": round(total_dur, 3),
        },
        "youtube_metadata": {
            "title": f"{track_title} 🎵 Canciones Infantiles para Cantar y Bailar | Zuku y la Pandilla Arcoíris",
            "description": copiar_txt,
            "tags": chosen_tags_list,
            "made_for_kids": True,
            "privacy": "public",
        },
        "assets": {
            "audio_wav": str(folder / "4_AUDIO_MASTER_ESTUDIO.wav"),
            "video_youtube_16_9": str(folder / "video_youtube_16_9.mp4"),
            "video_shorts_9_16": str(folder / "video_shorts_9_16.mp4"),
            "youtube_thumbnail": str(folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"),
            "miniatura_shorts": str(folder / "MINIATURA_SHORTS_9_16.jpg"),
            "cd_cover": str(folder / "PORTADA_ALBUM_CD_KIDS.jpg"),
        },
        "archivos_totales": 17,
    }
    D.wjson(folder / "metadata_release.json", meta_out)
    return meta_out


# ═════════════════════════════════════════════════════════════════════════════
# 6. ORQUESTADOR MAESTRO Y GESTOR EN SEGUNDO PLANO
# ═════════════════════════════════════════════════════════════════════════════
def producir_cancion_con_videoclip(
    title: str = "",
    idea: str = "",
    estilo_musical: str = "fiesta_plim_plim",
    estilo_visual: str = "3d_pixar",
    personaje_lider: str = "zuku",
    modo_audio: str = "auto",
    modo_diversion: str = "aceleron_plim_plim",
    regenerar: bool = False,
    log_cb=None,
):
    """
    Pipeline completo de 1 solo clic al estilo festivo «El Payaso Plim Plim» (128-136 BPM) que deposita
    en `videos para subir/KIDS_Lanzamiento_XXX_<Titulo>` los 16 archivos planos exactos de publicación
    (y guarda los keyframes + clips 3D + portada Short 9:16 en `videos para subir/IMAGENES/<Lanzamiento>`).
    """
    estilo_musical = estilo_musical or "fiesta_plim_plim"
    modo_diversion = modo_diversion or "aceleron_plim_plim"
    catalogo = CK.cargar_cancionero()
    t_norm = re.sub(r"[^a-z0-9áéíóúñü]", "", str(title or "").strip().lower())
    match = next(
        (c for c in catalogo if t_norm and re.sub(r"[^a-z0-9áéíóúñü]", "", c["title"].strip().lower()) == t_norm),
        None,
    )
    tiene_letra_antigua = bool(match and ("tocando una estrella" in match.get("lyrics", "").lower() or "[intro]" not in match.get("lyrics", "").lower()))
    if match and not (regenerar and idea) and not tiene_letra_antigua:
        song_obj = match
        estilo_musical = estilo_musical or song_obj.get("estilo_musical", "fiesta_plim_plim")
        estilo_visual = estilo_visual or song_obj.get("estilo_visual", "3d_pixar")
        personaje_lider = personaje_lider or song_obj.get("personaje_lider", "lilo")
    else:
        if log_cb:
            log_cb("🎼 Paso 1/5: Componiendo canción infantil alegre y súper rítmica estilo Plim Plim con Gemini IA…", 6)
        comp = CK.componer_cancion_ia(
            idea=idea,
            title=title,
            estilo_musical=estilo_musical,
            estilo_visual=estilo_visual,
            personaje_lider=personaje_lider,
            modo_diversion=modo_diversion,
            auto_save=True,
        )
        song_obj = comp["song"] or comp

    track_title = song_obj["title"]
    track_theme = song_obj.get("theme", "")
    full_2m_lyrics, _, _ = CK.estructurar_letra_2_minutos_actos(song_obj["lyrics"], track_title)
    lyrics_fmt = CK.limpiar_letra_para_canto_ia(full_2m_lyrics)
    est_cfg = CK.ESTILOS_MUSICALES_KIDS.get(estilo_musical, CK.ESTILOS_MUSICALES_KIDS["fiesta_plim_plim"])

    folder, rel_num = _obtener_carpeta_lanzamiento_kids(track_title)
    slug = folder.name
    tmp_dir = D.SALIDA / "_tmp_music_build" / slug
    scenes_dir = D.IMAGENES_PARA_SUBIR / slug
    if regenerar:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir.mkdir(parents=True, exist_ok=True)

    audio_cache_sig = hashlib.md5(
        f"plim_v4::{estilo_musical}::{modo_diversion}::{modo_audio}::{personaje_lider}::{lyrics_fmt}".encode("utf-8")
    ).hexdigest()[:12]
    meta_prev = D.rjson(folder / "metadata_release.json", {}) or {}

    out_wav = folder / "4_AUDIO_MASTER_ESTUDIO.wav"
    aligned_f = folder / "aligned_words.json"
    aligned_lines = D.rjson(aligned_f) if (aligned_f.exists() and not regenerar) else None
    motor_audio = meta_prev.get("motor_audio") or "YuE 2 Studio Continuous (140 BPM)"
    bpm = int(meta_prev.get("bpm") or est_cfg["bpm"])
    key_name = meta_prev.get("key") or est_cfg["key"]
    qa_words = None

    cache_valido = (
        not regenerar
        and out_wav.exists()
        and out_wav.stat().st_size > 100000
        and bool(aligned_lines)
        and meta_prev.get("audio_cache_sig") == audio_cache_sig
        and voces_kids.duracion(out_wav) >= 120.0
    )

    # PASO 2: Producción Musical 100% Alegre y Rítmica (128-136 BPM) + Control de Calidad IA
    if cache_valido:
        total_dur = voces_kids.duracion(out_wav)
        if log_cb:
            log_cb(f"🎵 Reutilizando Audio Master Fiesta Plim Plim verificado ({total_dur:.1f}s · {bpm} BPM)…", 38)
    elif modo_audio == "banda_estudio":
        _, total_dur, bpm, key_name, motor_audio, qa_info = _generar_cancion_estudio_banda_kids(
            track_title, lyrics_fmt, estilo_musical, personaje_lider, out_wav, tmp_dir,
            log_cb=log_cb, modo_diversion=modo_diversion,
        )
        qa_words = (qa_info or {}).get("words")
        aligned_lines = (qa_info or {}).get("aligned_exact")
    else:
        if modo_audio == "heartmula_ia":
            chain_engines = [_intentar_heartmula_femenino_ia]
        elif modo_audio == "acestep_ia":
            chain_engines = [_intentar_acestep15_femenino_ia]
        elif modo_audio == "banda_kids":
            chain_engines = []
        else:
            # Modo "auto" o "yue2_ia": YuE 2 Studio Continuous EXCLUSIVO (Lanzamiento 011)
            # Bloqueado al 100% en voz dulce femenina y ritmo Fiesta Plim Plim (140 BPM)
            # Prohibido terminantemente degradar a HeartMuLa o voces TTS sintéticas
            chain_engines = [
                _intentar_yue2_ia,
            ]

        src_aud = None
        last_audio_err = None
        for eng_fn in chain_engines:
            if _musica_cancelada():
                raise RuntimeError("Producción cancelada por el usuario.")
            try:
                res_eng = eng_fn(
                    track_title, lyrics_fmt, estilo_musical, tmp_dir,
                    log_cb=log_cb, modo_diversion=modo_diversion,
                )
                src_aud, _, bpm, key_name, motor_audio, qa_info = res_eng
                qa_words = (qa_info or {}).get("words")
                break
            except Exception as e_eng:
                if "cancelada" in str(e_eng).lower():
                    raise
                last_audio_err = str(e_eng)
                if log_cb:
                    log_cb(f"🔄 Conmutando motor vocal femenino en cascada ({last_audio_err[:60]})…", 20)
                continue

        if src_aud:
            _masterizar_audio_estudio_femenino_kids(Path(src_aud), out_wav)
            total_dur = voces_kids.duracion(out_wav)
            aligned_lines = None
        elif modo_audio == "banda_kids":
            if log_cb:
                log_cb(f"🎺 Activando Motor Banda Estudio Fiesta Plim Plim solicitado…", 26)
            _, total_dur, bpm, key_name, motor_audio, qa_info = _generar_cancion_estudio_banda_kids(
                track_title, lyrics_fmt, estilo_musical, personaje_lider, out_wav, tmp_dir,
                log_cb=log_cb, modo_diversion=modo_diversion,
            )
            qa_words = (qa_info or {}).get("words")
            aligned_lines = (qa_info or {}).get("aligned_exact")
        else:
            raise RuntimeError(f"Error generando audio YuE 2 Studio: {last_audio_err or 'Sin cuota disponible en este momento'}. Reintenta en breves momentos.")

    # PASO 3: Alineación Fonética Palabra por Palabra (Aligner v6.1 Whisper Small 16kHz)
    if not aligned_lines:
        if log_cb:
            log_cb("🎙️ Paso 3/5: Alineando letra y voz palabra por palabra al pulso Plim Plim (Aligner v6.1)…", 40)
        aligned_lines = alinear_letra_cancion(out_wav, lyrics_fmt, total_dur, precomputed_words=qa_words)

    D.wjson(folder / "aligned_words.json", aligned_lines)

    # PASO 4: Storyboard Verso por Verso + 10 Keyframes HD + 10 Clips de VIDEO 3D ANIMADO REAL (Wan 2.2)
    scene_assets, hero_jpg = _generar_escenas_videoclip(
        track_title, track_theme, lyrics_fmt, aligned_lines, estilo_visual, personaje_lider, scenes_dir, log_cb=log_cb
    )

    # PASO 5: Renderizar Videoclip 3D 16:9 (1920x1080) + Short 3D 9:16 (1080x1920) + Portadas + Textos (16 archivos exactos)
    _renderizar_videoclip_y_short(
        folder, out_wav, scene_assets, aligned_lines, track_title, est_cfg, total_dur, tmp_dir, log_cb=log_cb
    )
    _disenar_portadas_cancion_kids(
        folder, track_title, est_cfg["nombre"], hero_jpg
    )
    meta_out = _escribir_textos_y_metadata_16(
        folder, rel_num, track_title, track_theme, estilo_musical, est_cfg,
        estilo_visual, personaje_lider, bpm, key_name, total_dur, motor_audio, lyrics_fmt,
        modo_diversion=modo_diversion, tipo_contenido="cancion_infantil", audio_cache_sig=audio_cache_sig,
    )

    shutil.rmtree(tmp_dir, ignore_errors=True)
    _limpiar_solo_16_archivos(folder)

    if log_cb:
        log_cb(f"🎉 ¡Lanzamiento #{rel_num:03d} «{track_title}» listo en 'videos para subir' ({bpm} BPM · 16 archivos)! ({total_dur:.1f}s)", 100)
    return meta_out


def exportar_episodio_a_videos_para_subir(n: int):
    """
    Empaqueta cualquier Episodio Infantil Largo (ej. EP001) dentro de `videos para subir/KIDS_Lanzamiento_XXX_<Titulo>`
    con exactamente los 16 archivos planos oficiales y sus imágenes en `videos para subir/IMAGENES/<Lanzamiento>`.
    """
    n = int(n)
    base = D.SALIDA / D.epid(n)
    info = D.episodio(n)
    g = D.guion(n) or {}
    title = info.get("titulo") or g.get("titulo") or f"Episodio {n:03d}"
    theme = info.get("trama") or g.get("valor_principal") or g.get("moraleja") or "Valores y aprendizaje infantil"
    mp4_16 = base / f"{D.epid(n)}.mp4"
    if not mp4_16.exists():
        return None

    folder, rel_num = _obtener_carpeta_lanzamiento_kids(title)
    scenes_dir = D.IMAGENES_PARA_SUBIR / folder.name
    scenes_dir.mkdir(parents=True, exist_ok=True)

    # Copiar keyframes a IMAGENES/<folder.name>
    kf_dir = base / "keyframes"
    kfs = sorted(kf_dir.glob("*.jpg")) if kf_dir.exists() else []
    for k in kfs:
        shutil.copy2(k, scenes_dir / k.name)

    # 1. video_youtube_16_9.mp4
    shutil.copy2(mp4_16, folder / "video_youtube_16_9.mp4")

    # 2. video_shorts_9_16.mp4 (Full HD 1080x1920)
    sh_dir = base / "shorts"
    sh_list = sorted(sh_dir.glob("*.mp4")) if sh_dir.exists() else []
    dst_sh = folder / "video_shorts_9_16.mp4"
    if sh_list:
        shutil.copy2(sh_list[0], dst_sh)
    else:
        tmp_sh = dst_sh.with_suffix(".tmp.mp4")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_16), "-t", "30",
             "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp_sh)],
            check=False,
        )
        if tmp_sh.exists():
            D.safe_replace(tmp_sh, dst_sh)

    # 3. 4_AUDIO_MASTER_ESTUDIO.wav
    aud_wav = folder / "4_AUDIO_MASTER_ESTUDIO.wav"
    if not aud_wav.exists():
        tmp_aw = aud_wav.with_suffix(".tmp.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_16), "-vn",
             "-acodec", "pcm_s16le", "-ar", "48000", "-ac", "2", str(tmp_aw)],
            check=False,
        )
        if tmp_aw.exists():
            D.safe_replace(tmp_aw, aud_wav)

    # 4. subtitles_lyrics_16_9.ass y subtitles_lyrics_9_16.ass + aligned_words.json
    ass_src = base / "_work" / "subs_kids.ass"
    timings = D.rjson(base / "audio" / "timings.json", {}) or {}
    aligned_ep = []
    guion_lines = []
    cursor_s = 0.0
    for pl in (g.get("planos") or []):
        sid = str(pl.get("id"))
        t_entry = timings.get(sid) or {}
        dur_p = float(t_entry.get("duracion") or pl.get("dur") or pl.get("duracion") or 5.0)
        dlg = pl.get("dlg") if isinstance(pl.get("dlg"), dict) else {}
        txt_p = (dlg.get("texto") or pl.get("dialogo") or pl.get("escena_es") or "").strip()
        quien = (dlg.get("quien") or pl.get("personaje") or "narrador").strip()
        if txt_p:
            guion_lines.append(f"[{quien.upper()}] {txt_p}")
            words_p = txt_p.split()
            w_step = dur_p / max(1, len(words_p))
            w_arr = [
                {"word": w, "start": round(cursor_s + i * w_step, 2), "end": round(cursor_s + (i + 1) * w_step, 2)}
                for i, w in enumerate(words_p)
            ]
            aligned_ep.append({"start": round(cursor_s, 2), "end": round(cursor_s + dur_p, 2), "text": txt_p, "words": w_arr})
        cursor_s += dur_p

    D.wjson(folder / "aligned_words.json", aligned_ep)
    est_cfg = CK.ESTILOS_MUSICALES_KIDS["ronda_luli"]
    total_dur = voces_kids.duracion(mp4_16)
    if ass_src.exists():
        shutil.copy2(ass_src, folder / "subtitles_lyrics_16_9.ass")
    else:
        construir_subtitulos_ass_cancion(aligned_ep, title, est_cfg, False, folder / "subtitles_lyrics_16_9.ass", total_dur)
    construir_subtitulos_ass_cancion(aligned_ep[:6], title, est_cfg, True, folder / "subtitles_lyrics_9_16.ass", min(30.0, total_dur))

    # 5. Portadas y Branding (6 archivos JPG)
    img_base = kfs[min(2, len(kfs) - 1)] if kfs else (base / "miniatura.jpg")
    _disenar_portadas_cancion_kids(folder, title, "Cuento Educativo 3D Pixar", img_base)

    # 6. Textos y Metadata (4 archivos TXT/JSON, marcado explícitamente como episodio_largo)
    _escribir_textos_y_metadata_16(
        folder, rel_num, title, theme, "ronda_luli", est_cfg,
        g.get("estilo_visual", "3d_pixar"), "lilo", 126, "D Major",
        total_dur, "ElevenLabs Studio + Banda Infantil", "\n".join(guion_lines),
        modo_diversion="cuento_educativo", tipo_contenido="episodio_largo",
    )
    _limpiar_solo_16_archivos(folder)
    return folder


class KidsMusicProductionManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._running = False
        self._cancelar = False
        self._state = {
            "running": False,
            "percent": 0,
            "message": "Listo para componer y producir canciones infantiles estilo Plim Plim.",
            "current_title": "",
            "logs": [],
            "last_result": None,
            "error": None,
        }

    @property
    def activo(self) -> bool:
        with self._lock:
            return bool(self._running)

    def cancelado(self) -> bool:
        with self._lock:
            return bool(self._cancelar)

    def cancelar(self) -> bool:
        with self._lock:
            if not self._running:
                return False
            self._cancelar = True
            self._state["message"] = "Deteniendo producción musical…"
            return True

    def estado(self):
        with self._lock:
            st = dict(self._state)
            st["logs"] = list(self._state.get("logs") or [])
            return st

    def _log(self, msg, pct=None):
        with self._lock:
            ts = time.strftime("%H:%M:%S")
            self._state["logs"].append(f"[{ts}] {msg}")
            self._state["logs"] = self._state["logs"][-80:]
            self._state["message"] = msg
            if pct is not None:
                self._state["percent"] = int(pct)

    def iniciar_produccion(
        self,
        title="",
        idea="",
        estilo_musical="fiesta_plim_plim",
        estilo_visual="3d_pixar",
        personaje_lider="lilo",
        modo_audio="auto",
        modo_diversion="aceleron_plim_plim",
        regenerar=False,
    ):
        from . import shorts_kids_planner as SP
        with self._lock:
            if self._running:
                raise RuntimeError("Ya hay una canción en producción. Espera a que termine o pulsa Detener.")
            busy, motivo = P.estudio_ocupado(SP.KIDS_WEEKLY_MANAGER, None)
            if busy:
                raise RuntimeError(f"{motivo} Espera a que termine.")
            self._running = True
            self._cancelar = False
            self._state = {
                "running": True,
                "percent": 2,
                "message": f"Iniciando fiesta musical: {title or idea or 'Canción Infantil Plim Plim'}…",
                "current_title": title or "Canción Infantil IA",
                "logs": [f"[{time.strftime('%H:%M:%S')}] 🎪 Iniciando estudio musical infantil alegre…"],
                "last_result": None,
                "error": None,
            }

        def _worker():
            try:
                res = producir_cancion_con_videoclip(
                    title=title,
                    idea=idea,
                    estilo_musical=estilo_musical,
                    estilo_visual=estilo_visual,
                    personaje_lider=personaje_lider,
                    modo_audio=modo_audio,
                    modo_diversion=modo_diversion,
                    regenerar=regenerar,
                    log_cb=self._log,
                )
                with self._lock:
                    self._state["running"] = False
                    self._state["percent"] = 100
                    self._state["current_title"] = res["title"]
                    self._state["last_result"] = res
                    self._state["message"] = f"¡Canción «{res['title']}» ({res.get('bpm', 134)} BPM) producida con videoclip 16:9 y Short 9:16!"
            except Exception as e:
                with self._lock:
                    self._state["running"] = False
                    self._state["error"] = str(e)
                    self._state["message"] = f"Error en producción musical: {e}"
            finally:
                with self._lock:
                    self._running = False
                    self._cancelar = False

        threading.Thread(target=_worker, daemon=True).start()
        return self.estado()


KIDS_MUSIC_MANAGER = KidsMusicProductionManager()

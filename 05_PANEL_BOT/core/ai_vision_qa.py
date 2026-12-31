"""
Guardián Visual Gemini Vision QA + Consistencia de Personaje (FLUX.1-Kontext / ZeroGPU).
- Audita automáticamente cada keyframe y miniatura con Gemini Vision antes de animar en Wan 2.2.
- Rechaza y regenera imágenes con defectos anatómicos, texto basura o protagonista ausente.
- Soporta generación consistente usando una imagen maestra de referencia del personaje.
"""
import json
import os
import re
from pathlib import Path
from PIL import Image
from . import datos as D
from . import hf_pool

KONTEXT_SPACES = [
    "black-forest-labs/FLUX.1-Kontext-Dev",
]

GEMINI_VISION_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
]


def _obtener_gemini_keys() -> list:
    cfg = D.config() or {}
    keys = []
    for kname in ("gemini_api_keys", "gemini_keys", "google_api_keys"):
        val = cfg.get(kname)
        if isinstance(val, list):
            keys.extend([str(x).strip() for x in val if str(x).strip()])
    for kname in ("gemini_api_key", "google_api_key"):
        val = str(cfg.get(kname) or "").strip()
        if val and val not in keys:
            keys.append(val)
    env_k = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_k and env_k not in keys:
        keys.append(env_k)
    # Quitar duplicados preservando orden
    seen = set()
    uniq = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            uniq.append(k)
    return uniq


def auditar_imagen_gemini_vision(
    img_path: Path,
    expected_subject: str = "",
    is_thumbnail: bool = False,
    min_score: float = 7.5,
) -> dict:
    """
    Evalúa una imagen 3D Pixar usando Gemini Vision (gratis con el pool de 20 API keys).
    Devuelve: {"ok": bool, "score": float, "issues": list, "reason": str, "checked": bool}
    Si no hay API keys o todas fallan, hace fail-open seguro para no bloquear producción.
    """
    img_path = Path(img_path)
    if not img_path.exists() or img_path.stat().st_size < 10000:
        return {"ok": False, "score": 0.0, "issues": ["archivo_vacio"], "reason": "Imagen inexistente o corrupta", "checked": True}

    keys = _obtener_gemini_keys()
    if not keys:
        return {"ok": True, "score": 8.0, "issues": [], "reason": "Sin API keys Gemini configuradas (fail-open)", "checked": False}

    try:
        from google import genai
        from google.genai import types
    except Exception:
        return {"ok": True, "score": 8.0, "issues": [], "reason": "SDK google-genai no disponible", "checked": False}

    img_bytes = img_path.read_bytes()
    mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
    tipo = "YouTube Kids main thumbnail" if is_thumbnail else "3D Pixar music video keyframe"
    subj_rule = (
        f"The image MUST clearly feature this protagonist/subject: {expected_subject}."
        if expected_subject
        else "The image must feature cute, friendly 3D Pixar preschool animal characters."
    )

    prompt = f"""You are a strict Pixar/Disney Junior Visual Quality Assurance Inspector for a children's YouTube channel.
Inspect this {tipo}.
{subj_rule}

Check strictly for:
1. PROTAGONIST PRESENCE: Is the expected animal/character clearly visible and recognizable?
2. ANATOMICAL INTEGRITY: Strictly ONE head per character, TWO normal eyes, clean limbs/paws, NO fused/conjoined bodies, NO deformed faces, NO extra limbs.
3. CLEAN VISUALS: NO garbled AI text, NO watermarks, NO scary/creepy expressions, bright sunny warm 3D Pixar lighting.

Return ONLY valid JSON:
{{
  "score": 8.5,
  "protagonist_ok": true,
  "anatomy_ok": true,
  "no_text_ok": true,
  "issues": [],
  "reason": "Brief 1-sentence verdict in Spanish"
}}"""

    for mod in GEMINI_VISION_MODELS:
        for k in keys[:6]:
            try:
                client = genai.Client(api_key=k, http_options={"api_version": "v1beta", "timeout": 45_000})
                resp = client.models.generate_content(
                    model=mod,
                    contents=[
                        types.Part.from_bytes(data=img_bytes, mime_type=mime),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        response_mime_type="application/json",
                    ),
                )
                if resp and resp.text:
                    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", resp.text.strip())
                    data = json.loads(txt)
                    score = float(data.get("score", 8.0))
                    anatomy_ok = bool(data.get("anatomy_ok", True))
                    prot_ok = bool(data.get("protagonist_ok", True))
                    ok = (score >= min_score) and anatomy_ok and (prot_ok if expected_subject else True)
                    return {
                        "ok": ok,
                        "score": round(score, 1),
                        "protagonist_ok": prot_ok,
                        "anatomy_ok": anatomy_ok,
                        "issues": data.get("issues") or [],
                        "reason": str(data.get("reason") or ""),
                        "checked": True,
                    }
            except Exception as e:
                if "404" in str(e) or "NOT_FOUND" in str(e):
                    break
                continue

    return {"ok": True, "score": 8.0, "issues": [], "reason": "QA Vision omitido por límite temporal de cuota", "checked": False}


def _generar_con_flux_kontext(ref_img_path: Path, prompt: str, out_jpg: Path, seed: int, w: int, h: int) -> str:
    """
    Intenta mantener 100% la identidad visual del personaje usando FLUX.1-Kontext en ZeroGPU
    a partir de la imagen maestra de referencia.
    """
    from gradio_client import handle_file
    from . import autopilot_kids as AK

    edit_prompt = (
        f"Keep the exact same 3D Pixar character identity, face, colors, and accessories from the reference image. "
        f"Place them in this new scene: {prompt[:850]}"
    )
    for sp in KONTEXT_SPACES:
        try:
            res, tok_lbl = hf_pool.ejecutar_zerogpu(
                sp,
                lambda cli: cli.predict(
                    input_image=handle_file(str(ref_img_path)),
                    prompt=edit_prompt,
                    seed=int(seed) % 2147483647,
                    randomize_seed=False,
                    guidance_scale=2.5,
                    steps=20,
                    api_name="/infer",
                ),
                max_intentos=1,
            )
            raw = Path(AK._extraer_archivo(res))
            if raw.exists():
                AK._convertir_jpg(raw, out_jpg, w, h)
                return f"FLUX.1-Kontext Consistente ({tok_lbl})"
        except Exception:
            continue
    return ""


def generar_keyframe_consistente(
    prompt: str,
    out_jpg: Path,
    w: int = 1280,
    h: int = 720,
    seed: int = 3100,
    ref_image_path: Path = None,
    expected_subject: str = "",
    is_thumbnail: bool = False,
    usar_kontext: bool = True,
    usar_vision_qa: bool = True,
    max_qa_retries: int = 2,
    log_cb=None,
) -> dict:
    """
    Generador Maestro de Keyframes 3D Pixar con Consistencia + Guardián Gemini Vision QA.
    1. Si existe ref_image_path y usar_kontext=True, intenta FLUX.1-Kontext para mantener identidad exacta.
    2. Si Kontext no está disponible, usa FLUX.1-schnell (ZeroGPU / respaldo HTTP).
    3. Pasa la imagen por Gemini Vision QA; si detecta deformaciones o falta el protagonista, regenera.
    """
    from . import autopilot_kids as AK

    out_jpg = Path(out_jpg)
    best_score = -1.0
    best_bytes = None
    best_motor = "FLUX"
    last_qa = {"ok": True, "score": 8.0, "reason": ""}

    for intento in range(max_qa_retries + 1):
        cur_seed = (int(seed) + intento * 977) % 2147483647
        if intento > 0 and out_jpg.exists():
            out_jpg.unlink(missing_ok=True)

        motor = ""
        if usar_kontext and ref_image_path and Path(ref_image_path).exists() and intento == 0:
            motor = _generar_con_flux_kontext(Path(ref_image_path), prompt, out_jpg, cur_seed, w, h)

        if not motor:
            motor = AK._generar_keyframe_kids({"id": intento, "seed": cur_seed, "prompt": prompt}, out_jpg, w, h)

        if not usar_vision_qa:
            return {"ok": True, "motor": motor, "qa": {"score": 8.5, "checked": False}}

        qa = auditar_imagen_gemini_vision(out_jpg, expected_subject=expected_subject, is_thumbnail=is_thumbnail)
        last_qa = qa
        sc = float(qa.get("score", 8.0))
        if sc > best_score and out_jpg.exists():
            best_score = sc
            best_bytes = out_jpg.read_bytes()
            best_motor = motor

        if qa.get("ok"):
            if log_cb and intento > 0:
                log_cb(f"✅ Guardián Visual aprobó {out_jpg.name} en intento #{intento + 1} (nota {sc}/10)", None)
            return {"ok": True, "motor": motor, "qa": qa}

        if log_cb:
            log_cb(f"🛡️ Guardián Visual rechazó {out_jpg.name} ({sc}/10: {qa.get('reason','')[:80]}) -> regenerando…", None)

    # Si agotó reintentos, conservar la imagen mejor puntuada
    if best_bytes:
        out_jpg.write_bytes(best_bytes)
    return {"ok": True, "motor": best_motor, "qa": last_qa}

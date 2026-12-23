"""
Orquestador Cloud 100% Autónomo para ZUKUBUM KIDS (@ZukuBumKids).

Funciona a $0 en GitHub Actions (sin PC encendida):
1. Fuerza modo gratuito: usa las 6 voces Gemini 2.5 Flash Human TTS mapeadas en personajes_kids.json
   (Aoede, Puck, Leda, Fenrir, Kore, Orus) sin gastar ElevenLabs.
2. Rota el Pack Evergreen estilo Drilo (Cumpleaños, Baile del Cuerpo, Escuela, Frutas, Días, Animales)
   + canciones/cuentos inéditos con memoria anti-repetición en 02_UNIVERSO_KIDS/zukubum_rotation_state.json.
3. Publica automáticamente en YouTube marcando OBLIGATORIAMENTE `selfDeclaredMadeForKids: True` (COPPA).
4. Envía el video + ficha lista a Telegram.
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent
BOT_DIR = ROOT / "05_PANEL_BOT"
for p in (str(ROOT), str(BOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("ZukuBumKids.CloudRunner")

STATE_FILE = ROOT / "02_UNIVERSO_KIDS" / "zukubum_rotation_state.json"
TOKEN_FILE = ROOT / "02_UNIVERSO_KIDS" / "youtube_token.json"


def _load_state() -> Dict[str, Any]:
    if STATE_FILE.is_file():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"used_titles": [], "history": []}


def _save_state(state: Dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["history"] = state.get("history", [])[-300:]
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _is_kids_duplicate(candidate: str, existing: List[str]) -> bool:
    import re as _re
    import unicodedata as _ud
    stop = {"para", "ninos", "kids", "zukubum", "cancion", "baile", "aprender", "jugando", "con", "los", "las", "del", "una"}
    def _toks(s: str) -> set[str]:
        norm = _ud.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode("ascii")
        return {w for w in _re.findall(r"[a-z0-9]{4,}", norm) if w not in stop}
    c_low = (candidate or "").lower().strip()
    c_t = _toks(candidate)
    for ex in existing:
        e_low = (ex or "").lower().strip()
        if not e_low:
            continue
        if c_low == e_low or c_low in e_low or e_low in c_low:
            return True
        e_t = _toks(ex)
        if c_t and e_t:
            shared = c_t & e_t
            if len(shared) >= 2 and (len(shared) / min(len(c_t), len(e_t))) >= 0.50:
                return True
    return False


def _pick_next_topic(state: Dict[str, Any]) -> Dict[str, Any]:
    import random
    from core.zukubum_brand import EVERGREEN_PACK
    existing = list(state.get("used_titles", [])) + list(state.get("published_youtube_titles", []))
    unused = [item for item in EVERGREEN_PACK if not _is_kids_duplicate(item["titulo"], existing)]

    # Auto-optimización COPPA: ponderar temas inéditos según los pilares que más vistas generan
    if unused:
        try:
            from core.zukubum_growth_analyst import load_kids_insights
            weights = (load_kids_insights() or {}).get("pillar_weights") or {}
            if weights:
                item_w = [float(weights.get(it["pilar"], 1.0)) for it in unused]
                chosen = random.choices(unused, weights=item_w, k=1)[0]
                logger.info("🦕📈 [Auto-Optimización Kids] Tema priorizado por métricas: %s (pilar=%s)", chosen["titulo"], chosen["pilar"])
                return chosen
        except Exception:
            pass
        return random.choice(unused)

    # Si ya se produjo el pack evergreen, usar cancionero_kids.json
    canc_file = ROOT / "02_UNIVERSO_KIDS" / "cancionero_kids.json"
    if canc_file.is_file():
        try:
            data = json.loads(canc_file.read_text(encoding="utf-8"))
            items = data if isinstance(data, list) else data.get("canciones", [])
            unused_canc = []
            for c in items:
                t = str(c.get("titulo") or c.get("title") or "").strip()
                if t and not _is_kids_duplicate(t, existing):
                    unused_canc.append({"titulo": t, "pilar": c.get("pilar", "baile_cuerpo"), "bpm": c.get("bpm", 126), "accion": c.get("accion", "aplaude, salta y gira")})
            if unused_canc:
                return random.choice(unused_canc)
        except Exception:
            pass

    # Si se agotaron ambos bancos, crear 1 tema infantil 100% nuevo con Gemini (jamás repetir el mismo tema)
    try:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if api_key:
            from google import genai
            from google.genai import types
            cli = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
            avoid = ", ".join(existing[-25:])
            resp = cli.models.generate_content(
                model="gemini-flash-latest",
                contents=f"Inventa 1 título alegre y educativo para una canción/video infantil de ZukuBum Kids (máx 55 chars, sin comillas) sobre animales, números, estaciones, transporte, hábitos o naturaleza. NO repitas ninguno de estos: {avoid}",
            )
            fresh = (getattr(resp, "text", "") or "").strip().splitlines()[0].strip("\"' -•*")
            if len(fresh) >= 10 and not _is_kids_duplicate(fresh, existing):
                return {"titulo": fresh, "pilar": "baile_cuerpo", "bpm": 126, "accion": "aplaude, salta y gira"}
    except Exception:
        pass
    return random.choice(EVERGREEN_PACK)


def _upload_to_youtube_kids(
    video_path: Path,
    title: str,
    description: str,
    tags: List[str],
    thumbnail_path: Optional[Path] = None,
    privacy: str = "public",
) -> Optional[str]:
    """Sube el video a YouTube cumpliendo COPPA (selfDeclaredMadeForKids=True)."""
    if not TOKEN_FILE.is_file():
        logger.warning("Token OAuth no encontrado en %s (subida YouTube omitida).", TOKEN_FILE)
        return None

    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": title[:95],
            "description": description[:4900],
            "tags": tags[:20],
            "categoryId": "10",  # Music / Kids Entertainment
            "defaultLanguage": "es",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": True,  # OBLIGATORIO COPPA para YouTube Kids
            "embeddable": True,
        },
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()

    vid_id = resp.get("id")
    if vid_id and thumbnail_path and thumbnail_path.is_file():
        try:
            yt.thumbnails().set(videoId=vid_id, media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")).execute()
            logger.info("🖼️ Miniatura Kids subida correctamente: %s", thumbnail_path.name)
        except Exception as exc:
            logger.warning("⚠️ Error subiendo miniatura Kids: %s", exc)
    return vid_id


def _ensure_kids_thumbnail(video_path: Path, existing_thumb: Optional[Path], title: str) -> Optional[Path]:
    """Garantiza una miniatura vibrante 1280x720 (JPG < 2MB) para YouTube Kids."""
    if existing_thumb and existing_thumb.is_file() and existing_thumb.stat().st_size > 10000:
        return existing_thumb
    for pat in ("*miniatura*.jpg", "*miniatura*.png", "*portada*.jpg", "*thumb*.jpg"):
        found = list(video_path.parent.glob(pat))
        if found:
            return found[0]
    # Extraer frame brillante del video + título colorido estilo Pixar Kids
    try:
        import subprocess
        from PIL import Image, ImageDraw, ImageFont, ImageEnhance
        thumb_out = video_path.parent / "MINIATURA_KIDS_YT.jpg"
        raw_frame = video_path.parent / "_thumb_frame.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "4", "-i", str(video_path), "-vframes", "1", "-q:v", "2", str(raw_frame)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
        )
        if not raw_frame.is_file():
            return None
        img = Image.open(raw_frame).convert("RGB")
        # Ajustar a 1280x720 con fondo difuminado si es vertical 9:16
        tw, th = 1280, 720
        if img.height > img.width:
            from PIL import ImageFilter
            bg = img.resize((tw, th), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(18))
            fg_h = th
            fg_w = int(img.width * (th / img.height))
            fg = img.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
            bg.paste(fg, ((tw - fg_w) // 2, 0))
            img = bg
        else:
            img = img.resize((tw, th), Image.Resampling.LANCZOS)
        img = ImageEnhance.Color(img).enhance(1.32)
        img = ImageEnhance.Contrast(img).enhance(1.14)
        img = ImageEnhance.Sharpness(img).enhance(1.18)
        # Marco sutil vibrante + banda inferior suave para máximo contraste CTR estilo Plim Plim
        ov = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for y in range(int(th * 0.68), th):
            a = int(155 * ((y - th * 0.68) / (th * 0.32)))
            od.line([(0, y), (tw, y)], fill=(18, 24, 62, a))
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        draw = ImageDraw.Draw(img)
        font = None
        f_badge = None
        for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
            if Path(fp).is_file():
                font = ImageFont.truetype(fp, 72)
                f_badge = ImageFont.truetype(fp, 32)
                break
        font = font or ImageFont.load_default()
        f_badge = f_badge or ImageFont.load_default()
        # Etiqueta superior brillante ZUKUBUM KIDS
        badge_txt = "ZUKUBUM KIDS  •  ¡A CANTAR!"
        bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
        bw = bb[2] - bb[0]
        bx = (tw - bw) // 2
        draw.rounded_rectangle([bx - 26, 28, bx + bw + 26, 82], radius=26, fill=(255, 72, 128), outline=(255, 245, 130), width=4)
        draw.text((bx, 37), badge_txt, font=f_badge, fill=(255, 255, 255))
        short_title = title.split("|")[0].replace('"', "").strip()[:30].upper()
        bbox = draw.textbbox((0, 0), short_title, font=font)
        tx = max(30, (tw - (bbox[2] - bbox[0])) // 2)
        ty = th - 122
        for dx in (-6, -3, 0, 3, 6):
            for dy in (-6, -3, 0, 3, 6):
                draw.text((tx + dx, ty + dy), short_title, font=font, fill=(18, 18, 48))
        draw.text((tx, ty), short_title, font=font, fill=(255, 232, 42))
        img.save(thumb_out, format="JPEG", quality=94)
        raw_frame.unlink(missing_ok=True)
        return thumb_out if thumb_out.is_file() else None
    except Exception as exc:
        logger.warning("No se pudo autogenerar miniatura Kids: %s", exc)
        return None


def _notify_telegram(video_path: Path, title: str, yt_url: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    import requests
    caption = f"🦕🎵 *ZUKUBUM KIDS — LISTO*\n\n📌 {title}\n" + (f"🚀 YouTube: {yt_url}\n" if yt_url else "")
    api = f"https://api.telegram.org/bot{token}"
    try:
        if video_path.is_file() and (video_path.stat().st_size / (1024 * 1024)) <= 49.0:
            with open(video_path, "rb") as vf:
                requests.post(
                    f"{api}/sendVideo",
                    data={"chat_id": chat_id, "caption": caption[:1000], "parse_mode": "Markdown", "supports_streaming": "true"},
                    files={"video": (video_path.name, vf, "video/mp4")},
                    timeout=180,
                ).raise_for_status()
        else:
            (_r := requests.post(f"{api}/sendMessage", json={"chat_id": chat_id, "text": caption, "parse_mode": "Markdown"}, timeout=30)).status_code != 200 and requests.post(f"{api}/sendMessage", json={"chat_id": chat_id, "text": caption.replace("*", "")}, timeout=30)
    except Exception as exc:
        logger.warning("Telegram omitido: %s", exc)


def main() -> None:
    parser = argparse.ArgumentParser(description="ZukuBum Kids — Piloto Automático ($0)")
    parser.add_argument("--mode", choices=["short", "cancion"], default="short")
    parser.add_argument("--topic", type=str, default="")
    parser.add_argument("--upload-youtube", action="store_true")
    parser.add_argument("--privacy", type=str, default=os.getenv("YOUTUBE_PRIVACY", "public"))
    parser.add_argument("--analyze-only", action="store_true", help="Solo ejecutar el Bot Analista Kids COPPA")
    args = parser.parse_args()

    # Bot Analista Semanal COPPA automático (cada 6 días o bajo demanda con --analyze-only)
    try:
        from core.zukubum_growth_analyst import run_kids_growth_analysis, should_run_weekly_kids_analysis
        if args.analyze_only:
            run_kids_growth_analysis(notify_telegram=True)
            return
        if args.upload_youtube and should_run_weekly_kids_analysis():
            logger.info("🦕📊 Ejecutando análisis semanal COPPA de métricas ZukuBum Kids...")
            run_kids_growth_analysis(notify_telegram=True)
    except Exception as ga_err:
        logger.debug("Kids GrowthAnalyst omitido: %s", ga_err)

    # Forzar modo $0 (Gemini TTS en lugar de ElevenLabs)
    os.environ["ELEVENLABS_API_KEY"] = ""
    os.environ["KIDS_FREE_CLOUD_MODE"] = "1"

    from core.zukubum_brand import BRAND_CONFIG, build_choreography_prompt_addon, format_kids_title

    t0 = time.time()
    state = _load_state()
    pick = {"titulo": args.topic, "pilar": "baile_cuerpo", "bpm": 126, "accion": "aplaude, salta y gira"} if args.topic else _pick_next_topic(state)
    title_yt = format_kids_title(pick["titulo"])
    logger.info("🦊 Iniciando ZukuBum Kids [%s]: %s", args.mode.upper(), title_yt)

    out_video: Optional[Path] = None
    out_thumb: Optional[Path] = None

    if args.mode == "short":
        from core import shorts_kids_engine as ske
        slug = f"zukubum_short_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}"
        out_dir = ROOT / "06_SALIDA_KIDS" / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        res = ske.producir_short_kids_independiente(
            titulo_tema=f"{pick['titulo']} ({pick['accion']})",
            output_dir=out_dir,
            pilar=pick["pilar"],
            estilo_visual="3d_pixar",
            modo="wan_ia",
            personaje_voz="zuku",
        )
        if isinstance(res, dict):
            v = res.get("video_mp4") or res.get("video_path") or res.get("mp4_path") or res.get("video")
            th = res.get("miniatura_a") or res.get("thumbnail_path") or res.get("miniatura")
            if v:
                out_video = Path(v)
            if th:
                out_thumb = Path(th)
    elif args.mode == "cancion":
        from core.musica_kids_engine import producir_cancion_con_videoclip
        res = producir_cancion_con_videoclip(
            title=pick["titulo"],
            idea=f"Canción infantil pegadiza con coreografía guiada ({pick['accion']}) con Zuku el Dinobebé, Bumba la Elefantita, Kiki el Monito y Lula la Koala en Isla Melodía",
            estilo_musical="fiesta_plim_plim",
            estilo_visual="3d_pixar",
            personaje_lider="zuku",
            modo_audio="auto",
            modo_diversion="aceleron_plim_plim",
            regenerar=False,
        )
        if isinstance(res, dict):
            v = res.get("video_16_9") or res.get("videoclip_16_9") or res.get("video_mp4") or res.get("video_path") or res.get("mp4_16_9")
            th = res.get("portada_16_9") or res.get("thumbnail_16_9") or res.get("miniatura")
            if v:
                out_video = Path(v)
            if th:
                out_thumb = Path(th)

    # Buscar el MP4 más reciente en 06_SALIDA_KIDS, salida o 'videos para subir'
    if not out_video or not out_video.is_file():
        candidates = []
        for d in (ROOT / "videos para subir", ROOT / "06_SALIDA_KIDS", BOT_DIR / "salida"):
            if d.is_dir():
                for mp4 in d.rglob("*.mp4"):
                    # Evitar clips sueltos dentro de IMAGENES/ o shots_916/
                    low = str(mp4).lower()
                    if "imagenes" in low or "shots_916" in low or "_tmp" in low:
                        continue
                    candidates.append(mp4)
        if candidates:
            # Preferir videoclip 16:9 en modo cancion, o SHORT.mp4 en modo short
            if args.mode == "cancion":
                pref = [p for p in candidates if "16_9" in p.name.lower() or "videoclip" in p.name.lower()]
                out_video = max(pref or candidates, key=lambda p: p.stat().st_mtime)
            else:
                out_video = max(candidates, key=lambda p: p.stat().st_mtime)

    if not out_video or not out_video.is_file():
        raise RuntimeError("No se generó ningún archivo MP4 de salida.")

    out_thumb = _ensure_kids_thumbnail(out_video, out_thumb, title_yt)

    ai_ht = ""
    gb_p = ROOT / "02_UNIVERSO_KIDS" / "growth_brain.json"
    if gb_p.is_file():
        try:
            rec_ht = (json.loads(gb_p.read_text(encoding="utf-8")).get("ai_recommendations") or {}).get("recommended_hashtags") or []
            ai_ht = " " + " ".join(h if str(h).startswith("#") else f"#{h}" for h in rec_ht[:4])
        except Exception:
            pass

    desc = (
        f"¡Bienvenidos a {BRAND_CONFIG['channel_name']}! 🦕🎵 {BRAND_CONFIG['tagline']}\n\n"
        f"Hoy cantamos, bailamos y aprendemos con: {pick['titulo']}.\n"
        f"¡{pick['accion'].capitalize()} junto a Zuku el Dinobebé, Bumba la Elefantita, Kiki el Monito y Lula la Koala en Isla Melodía!\n\n"
        "🌟 Contenido 100% seguro, colorido y educativo para niños y bebés (Made for Kids).\n"
        f"#ZukuBumKids #CancionesInfantiles #MusicaParaNiños #VideosParaNiños #AprenderJugando{ai_ht}"
    )

    seo_tags = list(dict.fromkeys(
        list(BRAND_CONFIG["default_tags"])
        + ["canciones infantiles", "musica para niños", "videos educativos para niños", "rondas infantiles", "canciones para bailar niños", "dibujos animados 3d", "preescolar", "aprender jugando", "zukubum kids"]
    ))

    yt_url = ""
    if args.upload_youtube:
        vid_id = _upload_to_youtube_kids(
            video_path=out_video,
            title=title_yt,
            description=desc,
            tags=seo_tags,
            thumbnail_path=out_thumb,
            privacy=args.privacy,
        )
        if vid_id:
            yt_url = f"https://youtu.be/{vid_id}"
            logger.info("🚀 Publicado en YouTube Kids: %s", yt_url)

    _notify_telegram(out_video, title_yt, yt_url)
    if args.mode == "cancion":
        try:
            from music_release_packager import publish_music_release_pack
            publish_music_release_pack(
                root_dir=ROOT,
                source_media=out_video,
                title=pick["titulo"],
                artist="ZukuBum Kids",
                genre="Children's Music",
                secondary_genre="Latin",
                language="Spanish",
                instrumental=False,
                bpm=int(pick.get("bpm", 126)),
                cover_source=out_thumb if (out_thumb and out_thumb.is_file()) else None,
                fallback_logo=ROOT / "LOGO_CANAL_YOUTUBE_ORIGINAL.jpg",
                github_repo="HeatoX/zukubum-kids-auto",
                max_duration_sec=0,
            )
        except Exception as _me:
            logger.warning("Music release pack hook skipped: %s", _me)
        try:
            from podcast_publisher import publish_podcast_episode
            publish_podcast_episode(
                root_dir=ROOT,
                source_media=out_video,
                title=title_yt,
                description=desc,
                duration_sec=0,
                youtube_url=yt_url,
                config={
                    "slug": "zukubum-kids",
                    "title": "ZukuBum Kids — Canciones y Rondas Infantiles para Bailar",
                    "author": "ZukuBum Kids",
                    "description": "Canciones alegres, educativas y rondas musicales infantiles para cantar, bailar y aprender jugando con Zuku, Bumba, Kiki y Lula.",
                    "category": "Kids & Family",
                    "subcategory": "Stories for Kids",
                    "language": "es",
                    "email": "pablogonzalez1515@gmail.com",
                    "github_repo": "HeatoX/zukubum-kids-auto",
                    "pages_base": "https://heatox.github.io/zukubum-kids-auto",
                    "website": "https://www.youtube.com/@ZukuBumKids",
                },
            )
        except Exception as _pe:
            logger.warning("Podcast hook skipped: %s", _pe)

    state.setdefault("used_titles", []).append(pick["titulo"])
    state.setdefault("history", []).append({
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "mode": args.mode,
        "titulo": pick["titulo"],
        "youtube": yt_url,
    })
    _save_state(state)
    logger.info("✨ ZukuBum Kids completado en %.1fs -> %s", time.time() - t0, out_video)


if __name__ == "__main__":
    main()

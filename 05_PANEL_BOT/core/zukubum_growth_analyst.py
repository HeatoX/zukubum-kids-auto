"""
Bot Analista de Crecimiento Infantil COPPA para ZUKUBUM KIDS (@zukubumkids).

Diseñado específicamente para el algoritmo de YouTube Kids (2-7 años, Made for Kids):
- En canales infantiles los comentarios están desactivados por COPPA: NO usa comentarios.
- Optimiza por Velocidad Evergreen (reproducciones sostenidas/día con bonus de re-visualización
  para videos que siguen creciendo tras 7+ días) + Ratio de Aprobación de Padres (likes/vistas).
- Calcula pesos Multi-Armed Bandit por pilar infantil (baile_cuerpo, animales_sonidos, rutinas,
  numeros_contar, colores_baile, cumpleanos, alimentacion_colores, rutina_noche).
- Identifica automáticamente el Top 5 de canciones/videos ganadores para futuras Recopilaciones
  de 15-20 minutos en Smart TV ('Los Favoritos de ZukuBum Kids').
- Guarda insights en `02_UNIVERSO_KIDS/zukubum_analytics_insights.json` y en
  `02_UNIVERSO_KIDS/zukubum_rotation_state.json`, y envía reporte semanal a Telegram.
"""

from __future__ import annotations

import datetime
import json
import logging
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("ZukuBumKids.GrowthAnalyst")

ROOT = Path(__file__).resolve().parents[2]
INSIGHTS_FILE = ROOT / "02_UNIVERSO_KIDS" / "zukubum_analytics_insights.json"
ROTATION_STATE_FILE = ROOT / "02_UNIVERSO_KIDS" / "zukubum_rotation_state.json"
TOKEN_FILE = ROOT / "02_UNIVERSO_KIDS" / "youtube_token.json"

KIDS_PILLAR_KEYWORDS: Dict[str, List[str]] = {
    "cumpleanos": ["cumpleaños", "cumpleanos", "fiesta", "velas", "pastel"],
    "baile_cuerpo": ["baile", "cuerpo", "saltar", "salta", "manos", "twist", "ritmo", "maracas"],
    "rutinas_habitos": ["escuela", "dientes", "lavarse", "bañarse", "ordenar", "hábitos", "rutina"],
    "alimentacion_colores": ["fruta", "frutas", "verdura", "comer", "manzana", "banana"],
    "educativo_dias": ["días", "semana", "lunes", "martes", "vocales", "abecedario"],
    "animales_sonidos": ["animal", "granja", "pío", "guau", "perrito", "vaca", "pollito", "elefante", "mono", "dino"],
    "numeros_contar": ["número", "numeros", "contar", "tren", "1 al 10"],
    "rutina_noche": ["dormir", "estrellitas", "cuna", "noche", "luna", "descansar"],
    "colores_baile": ["color", "colores", "arcoíris", "arcoiris", "pintar"],
}


def _parse_iso_duration_sec(iso_dur: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(iso_dur or ""))
    if not m:
        return 60
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _classify_kids_pillar(title: str, desc: str = "") -> str:
    txt = f"{title} {desc}".lower()
    best_p, best_hits = "baile_cuerpo", 0
    for pillar, kws in KIDS_PILLAR_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in txt)
        if hits > best_hits:
            best_p, best_hits = pillar, hits
    return best_p


def load_kids_insights() -> Dict[str, Any]:
    for p in (INSIGHTS_FILE, ROTATION_STATE_FILE):
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if p == ROTATION_STATE_FILE:
                    data = data.get("analytics_insights") or {}
                if data and isinstance(data, dict) and data.get("pillar_weights"):
                    return data
            except Exception:
                pass
    return {}


def should_run_weekly_kids_analysis() -> bool:
    ins = load_kids_insights()
    last = ins.get("updated_at", "")
    if not last:
        return True
    try:
        dt = datetime.datetime.fromisoformat(last)
        return (datetime.datetime.now() - dt).days >= 6
    except Exception:
        return True


def _send_telegram_kids_report(insights: Dict[str, Any]) -> None:
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        return

    top_v = insights.get("top_videos", [])[:3]
    weights = insights.get("pillar_weights", {})
    top_p = sorted(weights.items(), key=lambda x: x[1], reverse=True)[:3]

    lines = [
        "🦕📊 *REPORTE SEMANAL — ZUKUBUM KIDS*",
        f"Videos analizados: {insights.get('total_analyzed', 0)} | Reproducciones totales: {insights.get('total_views', 0):,}",
        "",
        "🏆 *Top Videos por Repetición Infantil (Evergreen):*",
    ]
    for i, v in enumerate(top_v, start=1):
        lines.append(f"{i}. {v['title'][:46]} — {v['views']} vistas ({v['views_per_day']:.1f}/día)")
    lines.append("")
    lines.append("🎵 *Temáticas priorizadas próxima semana:*")
    for p, w in top_p:
        lines.append(f"• `{p}` (peso {w:.2f}x)")

    try:
        import requests
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": "\n".join(lines), "parse_mode": "Markdown"},
            timeout=20,
        )
    except Exception as exc:
        logger.debug("Telegram Kids report omitido: %s", exc)


def run_kids_growth_analysis(max_videos: int = 35, notify_telegram: bool = True) -> Optional[Dict[str, Any]]:
    """Analiza métricas COPPA de @zukubumkids y actualiza pesos infantiles + candidatos a recopilación."""
    if not TOKEN_FILE.is_file():
        return None

    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE))
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
        yt = build("youtube", "v3", credentials=creds)
    except Exception as exc:
        logger.warning("No se pudo conectar YouTube API para ZukuBum Kids: %s", exc)
        return None

    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()
    items = ch.get("items") or []
    if not items:
        return None

    uploads_pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl_res = yt.playlistItems().list(part="contentDetails", playlistId=uploads_pl, maxResults=min(50, max_videos)).execute()
    vid_ids = [it["contentDetails"]["videoId"] for it in (pl_res.get("items") or [])]
    if not vid_ids:
        return None

    vids_res = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(vid_ids)).execute()
    now_utc = datetime.datetime.now(datetime.timezone.utc)

    rows: List[Dict[str, Any]] = []
    pillar_scores: Dict[str, List[float]] = {p: [] for p in KIDS_PILLAR_KEYWORDS}
    total_views = 0

    for v in (vids_res.get("items") or []):
        snip = v.get("snippet") or {}
        stats = v.get("statistics") or {}
        cdet = v.get("contentDetails") or {}

        title = str(snip.get("title") or "")
        desc = str(snip.get("description") or "")
        views = int(stats.get("viewCount") or 0)
        likes = int(stats.get("likeCount") or 0)
        dur_s = _parse_iso_duration_sec(cdet.get("duration", "PT60S"))
        pub_str = str(snip.get("publishedAt") or "").replace("Z", "+00:00")
        try:
            pub_dt = datetime.datetime.fromisoformat(pub_str)
            age_days = max(0.5, (now_utc - pub_dt).total_seconds() / 86400.0)
        except Exception:
            age_days = 7.0

        views_per_day = views / age_days
        parent_like_rate = likes / max(views, 1)
        # Bonus evergreen: si un video infantil sigue sumando vistas tras >7 días, los niños lo repiten en bucle
        evergreen_bonus = 1.35 if (age_days >= 7.0 and views_per_day >= 5.0) else 1.0
        kids_score = round(views_per_day * evergreen_bonus * (1.0 + min(parent_like_rate * 10.0, 2.0)) + math.log1p(views) * 0.5, 2)

        pillar = _classify_kids_pillar(title, desc)
        pillar_scores.setdefault(pillar, []).append(kids_score)
        total_views += views

        rows.append({
            "id": v.get("id"),
            "title": title,
            "pillar": pillar,
            "views": views,
            "likes": likes,
            "views_per_day": round(views_per_day, 2),
            "kids_score": kids_score,
            "duration_s": dur_s,
        })

    rows.sort(key=lambda r: r["kids_score"], reverse=True)
    pillar_avgs = {p: (sum(sc) / len(sc)) if sc else 1.0 for p, sc in pillar_scores.items()}
    global_avg = max(0.5, sum(pillar_avgs.values()) / max(len(pillar_avgs), 1))
    pillar_weights = {p: round(max(0.55, min(2.8, avg / global_avg)), 2) for p, avg in pillar_avgs.items()}

    insights = {
        "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "total_analyzed": len(rows),
        "total_views": total_views,
        "pillar_weights": pillar_weights,
        "top_videos": rows[:5],
        "compilation_candidates": [r["title"] for r in rows if r["duration_s"] > 65][:5],
    }

    INSIGHTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    INSIGHTS_FILE.write_text(json.dumps(insights, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        rstate = json.loads(ROTATION_STATE_FILE.read_text(encoding="utf-8")) if ROTATION_STATE_FILE.is_file() else {}
        rstate["analytics_insights"] = insights
        ROTATION_STATE_FILE.write_text(json.dumps(rstate, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    if notify_telegram:
        _send_telegram_kids_report(insights)

    logger.info("🦕📈 [ZukuBum GrowthAnalyst] Análisis COPPA completado (%d videos, %d vistas).", len(rows), total_views)
    return insights

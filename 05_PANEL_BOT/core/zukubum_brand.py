"""
Identidad Oficial y Motor de Mejoras Estilo 'La Pandilla de Drilo' para ZUKUBUM KIDS (@ZukuBumKids).

Incluye:
1. Identidad central de marca (ZukuBum Kids | ZukuBum TV).
2. Pack Evergreen de búsqueda diaria masiva (Cumpleaños, Escuela, Frutas, Días de la Semana, Baile del Cuerpo, Animales).
3. Reglas de estribillo ultra-pegadizo con coreografía física guiada (aplaude, salta, gira, manos arriba).
4. Cálculo exacto de duración por plano sincronizado al BPM (Beat-Sync cada 8 tiempos).
5. Auto-Compilador FFmpeg de Recopilaciones de 15-20 minutos ("Los Favoritos de ZukuBum Kids") cada 5 videos ($0).
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("ZukuBumKids.Brand")

BRAND_CONFIG: Dict[str, Any] = {
    "channel_name": "ZukuBum Kids",
    "short_tv": "ZukuBum TV",
    "handle": "@ZukuBumKids",
    "tagline": "¡Canta, baila y aprende jugando!",
    "made_for_kids": True,
    "title_template": '"{titulo}" - ZukuBum Kids | ZukuBum TV',
    "default_tags": [
        "ZukuBum Kids",
        "canciones infantiles",
        "videos para niños",
        "musica infantil",
        "baile para niños",
        "cuentos infantiles",
        "aprender jugando",
        "preescolar",
        "canciones para bailar niños",
        "YouTube Kids español",
    ],
}

# Pack Evergreen inspirado en el éxito de La Pandilla de Drilo (búsqueda diaria todo el año)
EVERGREEN_PACK: List[Dict[str, Any]] = [
    {"titulo": "ZukuBum te felicita por tu Cumpleaños", "pilar": "cumpleanos", "bpm": 124, "accion": "aplaude y sopla las velas"},
    {"titulo": "El Baile del Cuerpo: Manos Arriba y a Saltar", "pilar": "baile_cuerpo", "bpm": 128, "accion": "manos arriba, gira y salta"},
    {"titulo": "Vamos a la Escuela Cantando", "pilar": "rutinas_habitos", "bpm": 122, "accion": "marcha, ponte la mochila y saluda"},
    {"titulo": "La Canción de las Frutas de Colores", "pilar": "alimentacion_colores", "bpm": 126, "accion": "muerde, sonríe y baila"},
    {"titulo": "Los Días de la Semana con ZukuBum", "pilar": "educativo_dias", "bpm": 120, "accion": "cuenta con los dedos y aplaude"},
    {"titulo": "Pío Pío y Guau Guau: Los Animales de la Granja", "pilar": "animales_sonidos", "bpm": 128, "accion": "imita cada animal y salta"},
    {"titulo": "A Lavarse los Dientes: Chiqui Chiqui Cha", "pilar": "rutinas_habitos", "bpm": 124, "accion": "cepilla arriba, abajo y en círculos"},
    {"titulo": "El Tren Azul de los Números del 1 al 10", "pilar": "numeros_contar", "bpm": 126, "accion": "mueve los brazos como tren y cuenta"},
    {"titulo": "A Dormir con las Estrellitas del Valle", "pilar": "rutina_noche", "bpm": 88, "accion": "bosteza suave y cierra los ojitos"},
    {"titulo": "El Twist de los Colores del Arcoíris", "pilar": "colores_baile", "bpm": 130, "accion": "gira la cintura y señala los colores"},
]


def get_beat_sync_duration(bpm: int = 128, beats_per_cut: int = 8) -> float:
    """Devuelve la duración exacta en segundos de un corte sincronizado al golpe del compás."""
    safe_bpm = max(70, min(160, int(bpm or 128)))
    return round((60.0 / safe_bpm) * beats_per_cut, 3)


def build_choreography_prompt_addon(accion: str = "aplaude, salta y gira") -> str:
    """Inyección obligatoria para que cada canción/Short tenga estribillo pegadizo con acción física."""
    return (
        f"REGLAS ESTILO DRILO / YOUTUBE KIDS VIRAL:\n"
        f"1. ESTRIBILLO ULTRA-PEGADIZO (4-6 palabras repetitivas) fácil de cantar para niños de 2 a 5 años.\n"
        f"2. COREOGRAFÍA FÍSICA GUIADA: Invita al niño en casa a moverse ({accion}).\n"
        f"3. ONOMATOPEYAS ALEGRES: Usa sonidos divertidos (¡Zuku-bum!, ¡Pim-pam!, ¡Guau-guau!, ¡Clap-clap!).\n"
        f"4. CIERRE AMIGABLE: Termina despidiéndose con alegría ('¡Bravo amiguitos! ¡Nos vemos en el próximo video de ZukuBum Kids!').\n"
    )


def format_kids_title(raw_title: str) -> str:
    """Aplica el formato ganador de marca: '\"Título\" - ZukuBum Kids | ZukuBum TV'."""
    clean = str(raw_title or "Canción Infantil").strip().strip('"')
    if "zukubum" in clean.lower():
        return clean[:95]
    return f'"{clean}" - {BRAND_CONFIG["channel_name"]} | {BRAND_CONFIG["short_tv"]}'[:95]


def build_compilation_15min(
    video_paths: List[Path],
    output_mp4: Path,
    ffmpeg_exe: Optional[str] = None,
) -> Optional[Path]:
    """
    Arma una Recopilación automática de 15-20 min ('Los Favoritos de ZukuBum Kids')
    uniendo videos ya generados con FFmpeg (costo $0 en IA, ideal para Smart TV).
    """
    valid = [Path(p) for p in video_paths if Path(p).is_file()]
    if len(valid) < 3:
        logger.info("Se necesitan al menos 3 videos para compilar una recopilación.")
        return None

    exe = ffmpeg_exe or shutil.which("ffmpeg") or "ffmpeg"
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    concat_txt = output_mp4.with_suffix(".concat.txt")
    lines = []
    for p in valid:
        safe = str(p.resolve()).replace("\\", "/").replace("'", "'\\''")
        lines.append(f"file '{safe}'")
    concat_txt.write_text("\n".join(lines), encoding="utf-8")

    cmd = [
        exe, "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "libx264", "-preset", "faster", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        str(output_mp4),
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=600)
        concat_txt.unlink(missing_ok=True)
        logger.info("✅ Recopilación ZukuBum Kids creada (%d videos) -> %s", len(valid), output_mp4)
        return output_mp4
    except Exception as exc:
        logger.warning("Error creando recopilación FFmpeg: %s", exc)
        return None

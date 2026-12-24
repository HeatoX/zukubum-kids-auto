"""Suite Profesional de Shorts Infantiles Independientes (9:16 · 1080x1920) — ESTUDIO MÁGICO KIDS.
Copia la arquitectura broadcast de Monopolio Cero y la adapta 100% al público infantil y YouTube Kids (COPPA):
1. Duración estricta de 38 a 52 segundos (< 58s garantizado) con final en bucle suave (>110% retención).
2. 10 micro-cortes verticales nativos 9:16 (3.4s a 4.6s): Ilustraciones/Animación 9:16 + Tarjetas Educativas Animadas (Flashcards Slam).
3. Voces Multi-Personaje en ElevenLabs (con pausas interactivas reales '…' estilo Pocoyó).
4. Subtítulos Karaoke Palabra por Palabra (Faster-Whisper + respaldo exacto) en la Safe Zone de YouTube Shorts.
5. Banda sonora alegre con Voice-Pocket EQ, Sidechain Ducking y SFX Cartoon One-Shot sincronizados (-14 LUFS).
6. 3 Miniaturas Verticales 1080x1920 (A: Gancho Curioso, B: 100% Visual Sin Texto Preescolar, C: Padres/Valor) + Portada incrustada en frame 0 (0.04s).
7. Kit Completo de Subida YouTube Shorts Kids (COPPA)."""
import hashlib, json, math, os, re, shutil, subprocess, time, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from gradio_client import handle_file
from . import (
    datos as D,
    cerebro_kids,
    voces_kids,
    sfx_kids as SFX,
    montaje_kids as MK,
    hf_pool,
    shorts_kids_planner as PLANNER,
)

W, H = 1080, 1920
FPS = 24
SPACE_FLUX = "black-forest-labs/FLUX.1-schnell"
SPACE_WAN = "zerogpu-aoti/wan2-2-fp8da-aoti-faster"
WAN22_SPACES_POOL = ("zerogpu-aoti/wan2-2-fp8da-aoti-faster", "r3gm/wan2-2-fp8da-aoti-preview", "r3gm/wan2-2-fp8da-aoti-preview2")
SPACE_WAN21_FAST = "multimodalart/wan2-1-fast"
SPACE_LTX = "Lightricks/ltx-video-distilled"


def _extraer_archivo(res):
    """Extrae recursivamente la ruta de archivo de cualquier respuesta de Gradio."""
    if res is None:
        return ""
    if isinstance(res, (list, tuple)):
        for it in res:
            r = _extraer_archivo(it)
            if r:
                return r
        return ""
    if isinstance(res, dict):
        for k in ("video", "path", "image", "audio", "url", "name"):
            if res.get(k):
                r = _extraer_archivo(res[k])
                if r:
                    return r
        return ""
    return str(res).strip()

_WHISPER_MODEL = None
_PALABRAS_VERDES = {
    "1", "2", "3", "4", "5", "UNO", "DOS", "TRES", "CUATRO", "CINCO",
    "ROJO", "ROJA", "AZUL", "AMARILLO", "AMARILLA", "VERDE", "GRACIAS", "COMPARTIR",
}
_DANGLING_ES = {
    "al", "del", "el", "la", "los", "las", "un", "una", "de", "en", "a", "con",
    "por", "para", "sin", "que", "qué", "como", "cómo", "y", "e", "o", "pero",
    "porque", "mi", "tu", "su", "muy", "más",
}


def _fuente(tam):
    tam = max(12, int(tam))
    candidates = [
        Path(r"C:\Windows\Fonts\ariblk.ttf"),
        Path(r"C:\Windows\Fonts\trebucbd.ttf"),
        Path(r"C:\Windows\Fonts\segoeuib.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ]
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), tam)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=tam)
    except Exception:
        return ImageFont.load_default()


def _limpiar_txt(s):
    return MK._limpiar_ascii_latino(s)


def _limpiar_cierre_completo(texto):
    """Guardián anti-frases mochas y ortografía española impecable (¿? ¡!)."""
    return cerebro_kids.pulir_texto_espanol(texto)


_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U0001FB00-\U0001FFFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\u20E3\uFE0F\u200D]"
)
_NUM_PALABRA = {"0": "CERO", "1": "UNO", "2": "DOS", "3": "TRES", "4": "CUATRO", "5": "CINCO",
                "6": "SEIS", "7": "SIETE", "8": "OCHO", "9": "NUEVE", "10": "DIEZ"}
_FEMENINOS_SIN_A = {"serpiente", "liebre", "perdiz", "codorniz", "lombriz", "nariz", "flor", "nube", "luz", "llave", "leche", "miel", "mano", "foto", "moto", "radio"}
_MASCULINOS_CON_A = {"dia", "mapa", "planeta", "koala", "panda", "puma", "colibri", "gorila", "jaguar", "cometa", "tigre", "pijama", "sofa"}
_FEM_A_TONICA = {"agua", "aguila", "hada", "hacha", "ala"}


def _sin_emojis(s):
    """Quita emojis: ElevenLabs/Edge pueden leerlos en voz alta y las fuentes TTF los dibujan como cuadros."""
    s = re.sub(r"\s{2,}", " ", _EMOJI_RE.sub("", str(s or ""))).strip()
    s = re.sub(r"([!?…])\s+\.$", r"\1", s)          # '¡Choca esos cinco! .' -> '¡Choca esos cinco!'
    return re.sub(r"\s+([,.!?;:])", r"\1", s)


def _norm_es(s):
    """Normaliza texto español para comparar (sin tildes, sin signos, minúsculas)."""
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ]", " ", s)).strip()


def _con_articulo(nombre):
    """'conejo' -> 'un conejo', 'jirafa' -> 'una jirafa', 'oso polar' -> 'un oso polar'."""
    n = str(nombre or "").strip()
    base = _norm_es(n)
    if re.match(r"^(un|una|unos|unas|el|la|los|las)\s", base):
        return n
    palabras = base.split()
    nucleo = palabras[0] if palabras else ""
    if nucleo in _FEM_A_TONICA:
        return f"un {n.lower()}"
    es_plural = nucleo.endswith("s") and nucleo not in ("gris", "mes", "pais", "compas", "autobus")
    base_sing = nucleo[:-1] if (es_plural and nucleo.endswith("as")) else nucleo
    fem = (base_sing.endswith("a") and base_sing not in _MASCULINOS_CON_A) or nucleo in _FEMENINOS_SIN_A
    if es_plural:
        return f"{'unas' if fem else 'unos'} {n.lower()}"
    return f"{'una' if fem else 'un'} {n.lower()}"


def _dibujar_estrella(draw, cx, cy, r_ext, r_int, fill, outline=None):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        r = r_ext if i % 2 == 0 else r_int
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=fill, outline=outline)


def _envolver_lineas(txt, font, max_w):
    dummy = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    out, cur = [], ""
    for w in str(txt or "").split():
        cand = (cur + " " + w).strip()
        bb = dummy.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w:
            cur = cand
        else:
            if cur:
                out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


# ═════════════════════════════════════════════════════════════════════════════
# ═════════════════════════════════════════════════════════════════════════════
# CATÁLOGO DE FORMATOS DE SHORTS (VARIEDAD: cuentos, retos, adivinanzas, canciones, chistes…)
# ═════════════════════════════════════════════════════════════════════════════
FORMATOS_SHORTS = {
    "mini_cuento": {
        "nombre": "MINI-CUENTO ANIMADO (historia con inicio, problema, solución y moraleja)",
        "reglas": "Cuento corto con 2 o 3 personajes de la pandilla dialogando, un problema real (se perdió algo, una pelea, un miedo) y un giro tierno. Puede tener narradora.",
        "estructura": " - Corte 1: situación intrigante (\"¡Oh no! ¡El globo de Lula se escapó!\")\n - Corte 2-3: el problema crece, los personajes reaccionan\n - Corte 4: ¡idea brillante! (mecanica \"toca_pantalla\": el niño ayuda a activar la solución)\n - Corte 5-6: la solución con acción y emoción\n - Corte 7: moraleja corta + \"celebracion\" (valor_grande con la palabra clave, ej. \"¡AMISTAD!\")",
    },
    "reto_numeros": {
        "nombre": "RETO MATEMÁTICO RÁPIDO",
        "reglas": "Contar hasta 10, sumas y restas simples con objetos visibles. El niño compite con el personaje.",
        "estructura": " - Corte 1: reto intrigante\n - Corte 2: presenta los objetos\n - Corte 3-4: \"cuenta_3d\" con números o sumas\n - Corte 5: \"quiz_opciones\" (\"¡Piensa rápido! 3, 2, 1…\")\n - Corte 6: \"celebracion\" + ¿Sabías que…?\n - Corte 7: \"choca_cinco\"",
    },
    "adivinanza": {
        "nombre": "ADIVINANZA CON PISTAS",
        "reglas": "El Short es 100% UNA ADIVINANZA CLARA de principio a fin. NUNCA mezclar con otros juegos. El Corte 1 DEBE abrir diciendo claramente: \"¡Vamos a jugar a las adivinanzas! Adivina, adivinador... ¿Qué animal soy?\" (o fruta/objeto). Dar 3 pistas claras y visuales en los cortes 2, 3 y 4 con conectores cálidos y fluidos (NUNCA fórmulas secas ni robóticas como 'Pista 1: X. Pista 2: Y.'). El Corte 5 pregunta diciendo las 3 opciones del quiz en voz alta y da 3 segundos de cuenta regresiva. El Corte 6 revela la respuesta con euforia y celebración. El Corte 7 celebra con choca esos cinco y cierre en bucle.",
        "estructura": " - Corte 1: \"¡Vamos a jugar a las adivinanzas! Adivina, adivinador... ¿Qué animal soy?\"\n - Corte 2: Primera pista fluida (ej: \"¡Aquí va la primera pista!... [descripción divertida]\")\n - Corte 3: Segunda pista fluida (ej: \"¿Ya sabes quién es? ¡Aquí viene la pista dos!... [descripción alegre]\")\n - Corte 4: Tercera pista fluida (ej: \"¡Y la última súper pista es!... [descripción clave]\")\n - Corte 5: \"quiz_opciones\" con opciones en voz alta: \"¿Quién soy? ¿Soy un... un... o un...? ¡Tienes 3 segundos! ¡Tres... dos... uno...!\"\n - Corte 6: revelación alegre (\"¡SIII! ¡Es el ...! ¡Felicidades, eres súper inteligente, lo adivinaste!\") + \"celebracion\"\n - Corte 7: \"choca_cinco\" + despedida en bucle",
    },
    "sabias_que": {
        "nombre": "¿SABÍAS QUÉ? DATOS ASOMBROSOS",
        "reglas": "3 datos reales y sorprendentes (animales, espacio, cuerpo humano, naturaleza) explicados con humor. Exactitud científica obligatoria.",
        "estructura": " - Corte 1: pregunta asombrosa (\"¿Sabías que el pulpo tiene 3 corazones?\")\n - Corte 2-4: datos 1, 2 y 3 con reacción de sorpresa\n - Corte 5: \"quiz_opciones\" sobre lo aprendido\n - Corte 6: \"celebracion\"\n - Corte 7: \"Cuéntale este dato a tu familia\"",
    },
    "mini_cancion": {
        "nombre": "MINI-CANCIÓN CON COREOGRAFÍA",
        "reglas": "Letra rimada, pegadiza y repetitiva, con un movimiento corporal por verso que el niño imita (saltar, girar, aplaudir, estatua).",
        "estructura": " - Corte 1: \"¡Levántate y baila conmigo!\"\n - Corte 2-6: un verso rimado por corte, cada uno con una acción de baile distinta en motion_916\n - Corte 7: final con pose y \"celebracion\"",
    },
    "chiste_risas": {
        "nombre": "SITUACIÓN CÓMICA / CHISTE INFANTIL",
        "reglas": "Humor blanco físico y de malentendidos (estilo Bluey/Pocoyó): algo sale gracioso, sin burlas ni humillaciones.",
        "estructura": " - Corte 1: preparación del chiste o situación\n - Corte 2-4: complicación creciente y graciosa\n - Corte 5: remate sorpresa\n - Corte 6: los personajes ríen juntos (\"celebracion\" con \"¡JA JA JA!\")\n - Corte 7: \"¿Te hizo reír? ¡Cuéntaselo a alguien!\"",
    },
    "juego_movimiento": {
        "nombre": "JUEGO DE MOVIMIENTO (Simón dice / Estatua / Imita al animal)",
        "reglas": "Juego 100% físico donde el niño se levanta y se mueve. OBLIGATORIO abrir con: \"¡Zuku dice: levántate y muévete conmigo!\". NUNCA meter preguntas de adivinanzas ni opciones múltiples de texto. Es solo acción física corporal.",
        "estructura": " - Corte 1: \"¡Zuku dice: levántate y muévete conmigo!\"\n - Corte 2: \"¡Zuku dice: salta como canguro!\"\n - Corte 3: \"¡Zuku dice: vuela como águila!\"\n - Corte 4: \"¡Zuku dice: pisa como elefante!\"\n - Corte 5: \"¡Zuku dice: nada como pez!\"\n - Corte 6: \"¡Zuku dice... ESTATUA! ¡Nadie se mueva!\" (\"celebracion\" con \"¡ESTATUA!\")\n - Corte 7: \"choca_cinco\"",
    },
    "emociones": {
        "nombre": "HISTORIA DE EMOCIONES",
        "reglas": "Un personaje siente algo (enojo, miedo, celos, tristeza) y aprende una estrategia concreta (respirar, hablar, pedir ayuda).",
        "estructura": " - Corte 1: el personaje muestra la emoción\n - Corte 2-3: qué la causó\n - Corte 4: \"toca_pantalla\" para ayudarle a respirar/calmarse\n - Corte 5-6: la estrategia funciona\n - Corte 7: \"celebracion\" con la estrategia (ej. \"¡RESPIRA!\")",
    },
}

_FORMATOS_POR_PILAR = {
    "numeros_contar": ["reto_numeros", "adivinanza", "mini_cuento"],
    "colores_formas": ["adivinanza", "reto_numeros", "mini_cuento", "sabias_que"],
    "animales_sonidos": ["sabias_que", "adivinanza", "chiste_risas", "juego_movimiento"],
    "valores_corazon": ["mini_cuento", "emociones", "chiste_risas"],
    "habitos_superheroes": ["mini_cuento", "mini_cancion", "sabias_que"],
    "calma_emociones": ["emociones", "mini_cuento", "juego_movimiento"],
    "mini_canciones": ["mini_cancion", "juego_movimiento"],
}


_REGLAS_FORMATO_TITULO = [
    ("adivinanza",       r"\b(adivin\w*|quien soy|quien hace|quien salta|que animal soy|pistas?|que color aparece|de que color es|encuentra l[ao]s)\b"),
    ("reto_numeros",     r"\b(contemos|contar|cuant[oa]s|donde hay mas|1\s*2\s*3|3\s*2\s*1|numeros?|sumas?|restas?)\b"),
    ("mini_cancion",     r"\b(cancion\w*|rimas?|vocales|ritmo|cabeza hombros|cinco patitos|salta gira y aplaude)\b"),
    ("juego_movimiento", r"\b(simon dice|lilo dice|estatua|muevete conmigo|imita al)\b"),
    ("emociones",        r"\b(enojad[oa]|sentir calma|respir\w+|abrazo de tortuga|carita pongo|extrano a mama|miedo|triste\w*)\b"),
    ("chiste_risas",     r"\b(chistes?|risas?|gracios[oa]|bromas?|ja ja)\b"),
    ("sabias_que",       r"\b(sabias que|curiosidad\w*|datos? asombros\w*|donde vive cada|opuestos)\b"),
]


def inferir_formato_por_titulo(titulo=""):
    """Detecta si el título pide explícitamente una adivinanza, conteo, canción, juego, etc."""
    tn = _norm_es(titulo)
    if not tn:
        return None
    for fmt_id, patron in _REGLAS_FORMATO_TITULO:
        if re.search(patron, tn):
            return fmt_id
    return None


def elegir_formato_short(pilar="", formato="auto", titulo=""):
    """Elige formato respetando primero el formato explícito, luego el tema del título y finalmente variedad por pilar."""
    if formato in FORMATOS_SHORTS:
        return formato
    inferido = inferir_formato_por_titulo(titulo)
    if inferido in FORMATOS_SHORTS:
        return inferido
    import random
    candidatos = list(_FORMATOS_POR_PILAR.get(pilar) or FORMATOS_SHORTS.keys())
    hist = D.rjson(D.UNIVERSO / "shorts_kids_history.json", []) or []
    recientes = [h.get("formato") for h in hist[-3:] if h.get("formato")]
    frescos = [f for f in candidatos if f not in recientes] or [f for f in FORMATOS_SHORTS if f not in recientes] or candidatos
    return random.choice(frescos)


# ═════════════════════════════════════════════════════════════════════════════
# 1. GENERADOR DE GUION DIDÁCTICO E INTERACTIVO 1 A 1 (< 40s · ALTA RETENCIÓN)
# ═════════════════════════════════════════════════════════════════════════════
def generar_guion_short_kids(titulo_tema, pilar="numeros_contar", estilo_visual="3d_pixar", personaje_voz="zuku", formato="auto"):
    formato = elegir_formato_short(pilar, formato, titulo=titulo_tema)
    fmt = FORMATOS_SHORTS[formato]
    univ = D.rjson(D.UNIVERSO / "personajes_kids.json")
    pers_map = {c["id"]: c for c in univ["personajes"]}
    char_id = "lilo" if (not personaje_voz or personaje_voz == "auto") else personaje_voz
    if char_id not in pers_map:
        char_id = "lilo"
    char_nombre = pers_map[char_id]["nombre"]

    prompt = f"""Eres el DIRECTOR CREATIVO de los Shorts infantiles más vistos de YouTube (nivel Blippi, Super Simple, Numberblocks, Bluey).
Crea el guion vertical 9:16 de un SHORT EDUCATIVO E INTERACTIVO para niños de 3 a 8 AÑOS (no bebés: niños que ya hablan, cuentan y les encantan los retos).

TEMA: "{titulo_tema}" (Pilar: {pilar}, Estilo: {estilo_visual}).
PROTAGONISTA: {char_nombre} ({char_id}) habla directo al niño, como un amigo mayor divertido y retador.

REGLAS DE RETENCIÓN PARA 3-8 AÑOS (aplican a todos los formatos):
1. GANCHO EN 2 SEGUNDOS: el corte 1 abre con algo intrigante (pregunta, problema, sorpresa), nunca con un saludo lento.
2. NADA DE CONTENIDO DE BEBÉ: vocabulario y retos para niños que ya hablan, cuentan y razonan.
3. FLUIDEZ Y CALIDEZ: NUNCA usar fórmulas secas de robot como "Pista 1: ... Pista 2: ...". Usa siempre transiciones conversacionales alegres y fluidas ("¡Primera pista!... ¿Ya adivinaste quién soy? ¡Aquí viene la número dos!... ¡Y la última súper pista es...!").
4. OPCIONES EN VOZ ALTA: En preguntas o quizzes, menciona SIEMPRE las 3 opciones en voz alta en el diálogo (los niños de 3 a 6 años aún no leen texto rápido en pantalla).
5. CELEBRACIÓN EUFÓRICA: Cuando se revela la respuesta o se gana el reto, la voz debe celebrar con euforia genuina ("¡SIII! ¡Es el conejo! ¡Felicidades, eres un genio total!").
6. CIERRE: invita a repetir/contar la historia o el reto con su familia (sin pedir comentarios ni suscripción, COPPA).
7. LENGUAJE: frases cortas (6 a 12 palabras), energía alta, español latino neutro.
8. ANIMACIÓN: cada corte DEBE tener "motion_916" en INGLÉS describiendo una ACCIÓN FÍSICA CLARA y DIFERENTE del personaje
   (jumps, spins, dances, points at camera, claps, runs toward camera, picks up an object, gasps surprised, hugs a friend) + movimiento de cámara
   (push in, orbit, tilt up). Nunca "standing still" ni "looking at camera" solamente.
9. "prompt_916" en INGLÉS: escenario 3D Pixar colorido y DISTINTO en cada corte, con los objetos/personajes de la historia visibles.
10. "chars": incluye a los personajes de la pandilla que aparezcan (lilo, mimi, toto, pipa, bubu); "quien" = quién habla en ese corte.

FORMATO DE ESTE SHORT: {fmt["nombre"]}
{fmt["reglas"]}

ESTRUCTURA OBLIGATORIA DE ESTE FORMATO (30 a 45 s):
{fmt["estructura"]}

Mecánicas disponibles (úsalas SÓLO donde la estructura lo indique; el resto "none"):
 - "cuenta_3d": valor_grande = número o suma corta ("4", "10", "2+3")
 - "quiz_opciones": "pregunta", "opciones" (3 textos cortos), "correcta" (índice 0-2)
 - "toca_pantalla", "celebracion" (valor_grande = texto corto), "choca_cinco"

Responde ÚNICAMENTE con JSON válido con este esquema:
{{
  "titulo": "{titulo_tema}",
  "edad_objetivo": "3 a 8 años",
  "badge_portada": "ETIQUETA (máx 18 letras, ej. ¡RETO RÁPIDO!)",
  "gancho_portada": "TITULAR CORTO (ej. ¿PUEDES RESOLVERLO?)",
  "valor_principal": "Aprendizaje concreto",
  "musica_prompt": "upbeat playful kids pop, marimba, ukulele, claps, 128 BPM, major key",
  "titulos_youtube": ["…#Shorts", "…#Shorts", "…#Shorts"],
  "shots": [
    {{
      "i": 1,
      "type": "escena_916",
      "mecanica_ui": "none|toca_pantalla|cuenta_3d|quiz_opciones|celebracion|choca_cinco",
      "chars": ["{char_id}"],
      "prompt_916": "colorful 3D Pixar scene description in English",
      "motion_916": "the fox jumps up excitedly and points at the camera, camera pushes in",
      "valor_grande": "",
      "subtexto": "TEXTO CORTO EN PANTALLA",
      "pregunta": "",
      "opciones": [],
      "correcta": 0,
      "sfx": "pop|boing|xilofono|magia|aplausos|silbato",
      "quien": "{char_id}",
      "emocion": "entusiasta|interactiva|divertida|feliz|sorprendida",
      "texto": "¿Puedes resolver este reto antes que yo?"
    }}
  ]
}}"""
    _gb_block = ""
    try:
        _gb_p = Path(__file__).resolve().parents[2] / "02_UNIVERSO_KIDS" / "growth_brain.json"
        if _gb_p.is_file():
            _gb = json.loads(_gb_p.read_text(encoding="utf-8")).get("ai_recommendations") or {}
            if _gb:
                _gb_block = (
                    "\nAPRENDIZAJE DIARIO DE AUDIENCIA REAL (APLICAR EN TÍTULOS Y GANCHOS COPPA):\n"
                    f"- Fórmulas de título ganadoras: {_gb.get('winning_title_formulas', [])}\n"
                    f"- Temas a potenciar: {_gb.get('topics_to_double_down', [])}\n"
                    f"- Evitar: {_gb.get('angles_to_avoid', [])}\n"
                )
    except Exception:
        pass
    data = json.loads(D.extraer_json(cerebro_kids.llm(prompt + _gb_block)))
    shots = data.get("shots") or []
    if len(shots) < 5:
        raise RuntimeError("El guion didáctico del Short infantil devolvió muy pocos cortes.")
    prohibidas = [w.lower() for w in (D.pedagogia().get("palabras_prohibidas_infantil") or [])]
    coppa_cta_re = re.compile(r"\b(suscrib\w*|dale\s+like|comenta\w*|campanita|haz\s+clic)\b", re.IGNORECASE)
    for idx, sh in enumerate(shots, 1):
        sh["i"] = idx
        raw_txt = voces_kids.limpiar(_sin_emojis(sh.get("texto", "¡Qué divertido es aprender jugando!")))
        raw_txt = coppa_cta_re.sub("jugar en familia", raw_txt)
        for pal in prohibidas:
            raw_txt = re.sub(rf"\b{re.escape(pal)}\b", "sorpresa", raw_txt, flags=re.IGNORECASE)
        sh["texto"] = _limpiar_cierre_completo(raw_txt)
        p_extra = str(sh.get("prompt_916") or "bright sunny cheerful playground with blooming flowers and rainbow in sky").strip()
        for pal in prohibidas:
            p_extra = re.sub(rf"\b{re.escape(pal)}\b", "sunny cheerful", p_extra, flags=re.IGNORECASE)
        # Guardamos la escena específica pura (sin prefijo repetitivo de flores/sol que hace todos los cortes iguales)
        sh["prompt_916"] = p_extra
        if not sh.get("mecanica_ui"):
            if sh.get("opciones"):
                sh["mecanica_ui"] = "quiz_opciones"
            elif any(k in sh["texto"].lower() for k in ("toca", "dedito", "aprieta")):
                sh["mecanica_ui"] = "toca_pantalla"
            elif any(k in sh["texto"].lower() for k in ("uno", "dos", "tres", "cuenta")):
                sh["mecanica_ui"] = "cuenta_3d"
            elif any(k in sh["texto"].lower() for k in ("logramos", "despegue", "genial", "excelente", "felicidades")):
                sh["mecanica_ui"] = "celebracion"
            elif any(k in sh["texto"].lower() for k in ("choca", "cinco", "amigo")):
                sh["mecanica_ui"] = "choca_cinco"
            else:
                sh["mecanica_ui"] = "none"

    # Enriquecimiento didáctico: pistas fluidas, opciones en voz alta y máxima emoción al ganar
    respuesta_quiz = None
    for idx, sh in enumerate(shots, 1):
        # 0. Suavizar pistas secas o robóticas a diálogo fluido y cálido de TV infantil
        txt = sh.get("texto", "")
        txt = re.sub(r"^(?:¡?Pista\s+(?:1|uno|primera)[:\.\-!]?\s*)", "¡Primera pista! ", txt, flags=re.IGNORECASE)
        txt = re.sub(r"^(?:¡?Pista\s+(?:2|dos|segunda)[:\.\-!]?\s*)", "¿Ya adivinaste quién soy? ¡Aquí viene la pista dos! ", txt, flags=re.IGNORECASE)
        txt = re.sub(r"^(?:¡?Pista\s+(?:3|tres|tercera)[:\.\-!]?\s*)", "¡Y la última súper pista es! ", txt, flags=re.IGNORECASE)
        # Mayúscula tras el conector ('¡Primera pista! tengo…' -> '¡Primera pista! Tengo…')
        txt = re.sub(r"([!?]\s+)([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), txt)
        sh["texto"] = txt

        # 1. Si es Quiz con opciones, Zuku DEBE decirlas en voz alta para niños 3-8 que aún no leen
        if sh.get("mecanica_ui") == "quiz_opciones" and sh.get("opciones") and len(sh["opciones"]) >= 2:
            ops = [
                re.sub(r"^(?:[A-Ca-c1-3][\)\.\-:]\s*)", "", re.sub(r"[^\w\s+=-]", "", str(o)).strip())
                for o in sh["opciones"]
            ]
            ops = [o for o in ops if o][:3]
            while len(ops) < 3:
                ops.append("Sorpresa")
            sh["opciones"] = ops
            try:
                sh["correcta"] = max(0, min(len(ops) - 1, int(sh.get("correcta", 0))))
            except Exception:
                sh["correcta"] = 0
            txt_n = _norm_es(sh.get("texto", ""))
            todas_dichas = all(bool(re.search(rf"\b{re.escape(_norm_es(o))}\b", txt_n)) for o in ops if _norm_es(o))
            if not todas_dichas:
                if formato == "adivinanza":
                    sh["texto"] = (f"¿Quién soy? ¿Soy {_con_articulo(ops[0])}… {_con_articulo(ops[1])}… "
                                   f"o {_con_articulo(ops[2])}? ¡Tienes 3 segundos para responder! ¡Tres… dos… uno…!")
                elif formato == "reto_numeros":
                    sh["texto"] = f"¿Cuántos son? ¿Serán {ops[0]}… {ops[1]}… o {ops[2]}? ¡Tienes 3 segundos para responder! ¡Tres… dos… uno…!"
                elif formato == "sabias_que":
                    sh["texto"] = f"¿Lo recuerdas? ¿Es {ops[0]}… {ops[1]}… o {ops[2]}? ¡Tienes 3 segundos para responder! ¡Tres… dos… uno…!"
                else:
                    preg = sh.get("pregunta") or "¿Cuál es la respuesta correcta?"
                    sh["texto"] = f"{preg} ¿Será {ops[0]}… {ops[1]}… o {ops[2]}? ¡Tienes 3 segundos para responder! ¡Tres… dos… uno…!"
            elif not re.search(r"tres\W+dos\W+uno", txt_n):
                sh["texto"] = sh["texto"].rstrip() + " ¡Tienes 3 segundos para responder! ¡Tres… dos… uno…!"
            sh["emocion"] = "interactiva"
            sh["sfx"] = "silbato"
            respuesta_quiz = ops[sh["correcta"]]

        # 2. Si es Celebración / Revelación, euforia y felicitación máxima (solo si viene de un quiz real del mismo video)
        if sh.get("mecanica_ui") == "celebracion":
            sh["emocion"] = "celebracion"
            sh["sfx"] = "aplausos"
            if respuesta_quiz:
                sh["valor_grande"] = f"¡{respuesta_quiz.upper()}!"
                txt_act = _norm_es(sh.get("texto", ""))
                if formato in ("adivinanza", "reto_numeros", "sabias_que") and _norm_es(respuesta_quiz) not in txt_act:
                    if formato == "adivinanza":
                        sh["texto"] = f"¡Síííí! ¡Soy {_con_articulo(respuesta_quiz)}! ¡Felicidades, eres súper inteligente, lo adivinaste!"
                    elif formato == "reto_numeros":
                        sh["texto"] = f"¡Síííí! ¡Son {respuesta_quiz}! ¡Felicidades, cuentas súper rápido, eres un campeón!"
                    else:
                        sh["texto"] = f"¡Síííí! ¡Exacto, es {respuesta_quiz}! ¡Increíble, aprendes súper rápido!"

        sh["texto"] = _sin_emojis(sh["texto"])

    data["shots"] = shots[:8]
    data["formato"] = formato
    data["estilo_visual"] = estilo_visual
    data["personaje_lider"] = char_id
    return data


# ═════════════════════════════════════════════════════════════════════════════
# 2. LOCUCIÓN MULTI-PERSONAJE ELEVENLABS CALIBRADA (< 53s)
# ═════════════════════════════════════════════════════════════════════════════
def _dur_min_visual(sh):
    """Duración mínima que necesita cada plano (el audio se rellena con silencio hasta este valor)."""
    return 6.2 if sh.get("mecanica_ui") == "quiz_opciones" else 2.2


def _hash_voz(shots):
    pers = D.personajes()
    partes = []
    for s in shots:
        q = s.get("quien") or "narrador"
        vid = ((pers.get(q) or {}).get("elevenlabs") or {}).get("voice_id", "")
        partes.append(f"{q}:{vid}:{s.get('emocion')}:{s.get('mecanica_ui')}:{s.get('texto','')}")
    return hashlib.md5("|".join(partes).encode("utf-8")).hexdigest()


def generar_voz_short_kids(short_data, out_voice_mp3, log_cb=None):
    pers = D.personajes()
    shots = short_data["shots"]

    # Reanudación: si la voz ya se generó con estos mismos textos y voces, no se vuelve a gastar ElevenLabs
    cache = short_data.get("voz_cache") or {}
    if out_voice_mp3.exists() and cache.get("hash") == _hash_voz(shots) and len(cache.get("turnos") or []) == len(shots):
        if log_cb:
            log_cb("🎙️ Voces reutilizadas desde caché (mismo guion, 0 créditos ElevenLabs).", 22)
        return voces_kids.duracion(out_voice_mp3), [dict(t) for t in cache["turnos"]]

    tmp_dir = out_voice_mp3.parent / "_tmp_short_tts"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    wavs = []
    turnos = []
    t_acum = 0.0
    motores = set()

    for idx, sh in enumerate(shots):
        quien = sh.get("quien", "narrador")
        if quien not in pers:
            quien = "narrador"
        c = pers[quien]
        txt = _sin_emojis(sh.get("texto", ""))
        emo = sh.get("emocion", "entusiasta")
        if "¿" in txt and emo not in ("interactiva", "curiosa", "celebracion", "euforica"):
            emo = "interactiva"

        prev_t = _sin_emojis(shots[idx - 1].get("texto", "")) if idx > 0 else None
        next_t = _sin_emojis(shots[idx + 1].get("texto", "")) if idx + 1 < len(shots) else None
        seg_mp3 = tmp_dir / f"turn_{idx+1:02d}.mp3"
        seg_wav = tmp_dir / f"turn_{idx+1:02d}.wav"
        d_min = _dur_min_visual(sh)

        if txt.strip():
            motor = voces_kids.sintetizar_linea_kids(
                txt, c, emo, c.get("timbre", "narrador_amigo"),
                seg_mp3, tmp_dir / f"p_{idx}", prev_txt=prev_t, next_txt=next_t, usar_elevenlabs=True
            )
            motores.add(motor.split("(")[0].strip())
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(seg_mp3),
                 "-af", f"aresample=48000,adelay=120|120,apad=pad_dur=0.28,apad=whole_dur={d_min:.2f}",
                 "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(seg_wav)],
                check=True
            )
        else:
            # Tarjetas educativas silenciosas mantienen relación 1:1 exacta con shots y turnos
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={d_min:.2f}",
                 "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(seg_wav)],
                check=True
            )
        d_seg = voces_kids.duracion(seg_wav)
        turnos.append({"i": sh.get("i", idx + 1), "start": round(t_acum, 3), "end": round(t_acum + d_seg, 3), "dur": round(d_seg, 3), "texto": txt, "quien": quien})
        t_acum += d_seg
        wavs.append(seg_wav)

    concat_txt = tmp_dir / "concat_turns.txt"
    concat_txt.write_text("\n".join(f"file '{w.name}'" for w in wavs), encoding="utf-8")
    merged_wav = tmp_dir / "merged.wav"
    MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "concat_turns.txt", "-c", "copy", "merged.wav"], tmp_dir)

    factor_vel = 1.0
    # Se nivela con dynaudnorm limpio aquí y se aplica UN ÚNICO loudnorm EBU R128 (-14 LUFS) en la mezcla maestra final
    af_master = "afade=t=in:st=0:d=0.015,dynaudnorm=f=150:g=7:p=0.92"
    if t_acum > 53.0:
        factor_vel = round(min(1.24, t_acum / 50.5), 3)
        af_master = f"atempo={factor_vel:.3f}," + af_master

    tmp_voice = out_voice_mp3.with_suffix(".tmp.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(merged_wav),
         "-af", af_master, "-c:a", "libmp3lame", "-b:a", "256k", str(tmp_voice)],
        check=True
    )
    D.safe_replace(tmp_voice, out_voice_mp3)
    dur_final = voces_kids.duracion(out_voice_mp3)
    if factor_vel > 1.001:
        for tr in turnos:
            tr["start"] = round(tr["start"] / factor_vel, 3)
            tr["end"] = round(tr["end"] / factor_vel, 3)
            tr["dur"] = round(tr["dur"] / factor_vel, 3)

    shutil.rmtree(tmp_dir, ignore_errors=True)
    if log_cb:
        log_cb(f"🎙️ Voces infantiles listas ({dur_final:.1f}s · Motor: {', '.join(sorted(motores))})", 22)
    return dur_final, turnos


# ═════════════════════════════════════════════════════════════════════════════
# 3. SUBTÍTULOS KARAOKE PALABRA POR PALABRA EN SAFE ZONE (FASTER-WHISPER + RESPALDO)
# ═════════════════════════════════════════════════════════════════════════════
def _fmt_ass(sec):
    cs = int(round(max(0.0, float(sec)) * 100))
    s, cs = divmod(cs, 100)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def _fmt_srt(sec):
    ms = int(round(max(0.0, float(sec)) * 1000))
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _palabras_whisper_o_respaldo(voice_mp3, turnos):
    global _WHISPER_MODEL
    words = []
    tmp_w = Path(voice_mp3).with_suffix(".w16k.wav")
    try:
        import wave
        from faster_whisper import WhisperModel
        if _WHISPER_MODEL is None:
            _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_mp3), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp_w)],
            check=True,
        )
        with wave.open(str(tmp_w), "rb") as wf:
            arr16 = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        segs, _ = _WHISPER_MODEL.transcribe(arr16, language="es", word_timestamps=True)
        for seg in segs:
            for w in (seg.words or []):
                wt = _limpiar_txt(w.word).strip()
                if wt:
                    words.append({"word": wt.upper(), "start": float(w.start), "end": float(w.end)})
    except Exception:
        words = []
    finally:
        tmp_w.unlink(missing_ok=True)

    return _alinear_guion_con_tiempos(turnos, words)


def _tokens_guion(texto):
    """Palabras del guion tal como se muestran en pantalla (sin emojis, puntos suspensivos ni metacaracteres ASS)."""
    t = _sin_emojis(_limpiar_txt(texto)).replace("…", " ").replace("...", " ")
    t = re.sub(r"[{}\\]", "", t)
    return [w.upper() for w in t.split() if re.sub(r"[^\wÁÉÍÓÚÑáéíóúñ]", "", w)]


def _norm_tok(w):
    n = _norm_es(w).replace(" ", "")
    return _NUM_PALABRA.get(n, n.upper())


def _alinear_guion_con_tiempos(turnos, wh_words):
    """Subtítulos con el TEXTO EXACTO del guion, usando de Whisper solamente los tiempos.
    Garantiza tiempos estrictamente monótonos crecientes (CERO subtítulos encimados en ASS)."""
    import difflib
    out = []
    prev_global_end = 0.0
    for ti, tr in enumerate(turnos):
        toks = _tokens_guion(tr.get("texto", ""))
        if not toks:
            continue
        tr_ini = max(float(tr["start"]) + 0.06, prev_global_end)
        tr_fin = max(tr_ini + 0.25, float(tr["end"]) - 0.12)
        ws = [w for w in (wh_words or []) if tr["start"] - 0.08 <= w["start"] < tr["end"] - 0.02]
        times = [None] * len(toks)
        if ws:
            sm = difflib.SequenceMatcher(None, [_norm_tok(t) for t in toks], [_norm_tok(w["word"]) for w in ws], autojunk=False)
            for op, a1, a2, b1, b2 in sm.get_opcodes():
                if op == "equal" or (op == "replace" and (a2 - a1) == (b2 - b1)):
                    for k in range(a2 - a1):
                        times[a1 + k] = (ws[b1 + k]["start"], ws[b1 + k]["end"])
                elif op == "replace":
                    t0, t1 = ws[b1]["start"], ws[b2 - 1]["end"]
                    pesos = [max(2, len(toks[m])) for m in range(a1, a2)]
                    tot, cur = float(sum(pesos)), t0
                    for m, p in zip(range(a1, a2), pesos):
                        d = max(0.05, (t1 - t0) * p / tot)
                        times[m] = (cur, cur + d)
                        cur += d
            ini, fin = max(tr_ini, ws[0]["start"]), min(tr_fin, max(ws[-1]["end"], tr_ini + 0.20))
        else:
            # Si no hubo Whisper (o línea con pausas '…'), repartir en el tramo real del turno
            ini = tr_ini
            fin = max(ini + 0.40, float(tr["end"]) - 0.28)
        k = 0
        while k < len(toks):
            if times[k] is not None:
                k += 1
                continue
            j = k
            while j < len(toks) and times[j] is None:
                j += 1
            t0 = times[k - 1][1] if k > 0 else ini
            t1 = times[j][0] if j < len(toks) else fin
            if t1 <= t0 + 0.04 * (j - k):
                t1 = min(tr_fin, t0 + 0.16 * (j - k))
                if t1 <= t0:
                    t1 = t0 + 0.08 * (j - k)
            pesos = [max(2, len(toks[m])) for m in range(k, j)]
            tot, cur = float(sum(pesos)), t0
            for m, p in zip(range(k, j), pesos):
                d = (t1 - t0) * p / tot
                times[m] = (cur, cur + d)
                cur += d
            k = j
        # Paso de monotonicidad estricta dentro del turno
        cur_floor = tr_ini
        for tok, (s, e) in zip(toks, times):
            s_c = max(cur_floor, min(float(s), tr_fin - 0.05))
            e_c = max(s_c + 0.06, min(float(e), float(tr["end"]) - 0.02))
            cur_floor = e_c
            out.append({"word": tok, "start": round(s_c, 3), "end": round(e_c, 3), "turno": ti})
        prev_global_end = max(prev_global_end, cur_floor)
    return out


def generar_subtitulos_karaoke_kids(voice_mp3, turnos, out_ass, out_srt):
    words = _palabras_whisper_o_respaldo(voice_mp3, turnos)
    chunks, cur, cur_len = [], [], 0
    for w in words:
        largo = len(w["word"]) + (1 if cur else 0)
        if cur and (len(cur) >= 3 or cur_len + largo > 16 or w.get("turno") != cur[-1].get("turno")):
            chunks.append(cur)
            cur, cur_len, largo = [], 0, len(w["word"])
        cur.append(w)
        cur_len += largo
    if cur:
        chunks.append(cur)

    font_ass = "Arial Black" if Path(r"C:\Windows\Fonts\ariblk.ttf").exists() else "DejaVu Sans"
    ass_hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KidsKaraoke,{font_ass},78,&H0030E6FF,&H0018FF50,&H00581078,&H80140624,-1,0,0,0,100,100,1.2,0,1,8,4,2,45,45,255,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev_ass, ev_srt = [], []
    prev_we = 0.0
    for idx_c, c_words in enumerate(chunks, 1):
        c_start = max(prev_we, c_words[0]["start"])
        c_end = max(c_start + 0.12, c_words[-1]["end"])
        ev_srt.append(f"{idx_c}\n{_fmt_srt(c_start)} --> {_fmt_srt(c_end)}\n{' '.join(x['word'] for x in c_words)}\n")
        n_w = len(c_words)
        next_chunk_start = chunks[idx_c][0]["start"] if idx_c < len(chunks) else (c_end + 1.0)
        for act in range(n_w):
            ws = max(prev_we, c_words[act]["start"])
            we_raw = c_words[act + 1]["start"] if (act + 1 < n_w) else c_words[act]["end"]
            we = min(max(ws + 0.06, we_raw), max(ws + 0.06, next_chunk_start))
            prev_we = we
            partes = []
            for j, w_obj in enumerate(c_words):
                wt = re.sub(r"[{}\\]", "", w_obj["word"])
                w_clean = re.sub(r"[^A-Z0-9ÁÉÍÓÚÑ]", "", wt)
                if j == act:
                    if w_clean in _PALABRAS_VERDES or any(ch.isdigit() for ch in w_clean):
                        partes.append(r"{\c&H0058F224&\fscx112\fscy112}" + wt + r"{\fscx100\fscy100\c&H00FFFDF8&}")
                    else:
                        partes.append(r"{\c&H0028E1FF&\fscx110\fscy110}" + wt + r"{\fscx100\fscy100\c&H00FFFDF8&}")
                else:
                    partes.append(r"{\c&H00FFFDF8&}" + wt)
            ev_ass.append(f"Dialogue: 0,{_fmt_ass(ws)},{_fmt_ass(we)},KidsKaraoke,,0,0,0,,{' '.join(partes)}")

    D.wtext(out_ass, ass_hdr + "\n".join(ev_ass))
    D.wtext(out_srt, "\n".join(ev_srt))
    return words


# ═════════════════════════════════════════════════════════════════════════════
# 4. VISUALES VERTICALES NATIVOS 9:16 (1080x1920) + TARJETAS EDUCATIVAS ANIMADAS
# ═════════════════════════════════════════════════════════════════════════════
def _generar_imagen_916(prompt_en, out_jpg, seed):
    if out_jpg.exists() and out_jpg.stat().st_size > 12000:
        return out_jpg
    seed = int(seed) % 2147483647
    try:
        res, _ = hf_pool.ejecutar_zerogpu(
            SPACE_FLUX,
            lambda cli: cli.predict(prompt=prompt_en[:1200], seed=seed, randomize_seed=False, width=768, height=1344, num_inference_steps=8, api_name="/infer"),
            max_intentos=6,
        )
        raw_p = _extraer_archivo(res)
        if raw_p and Path(str(raw_p)).exists():
            tmp_jpg = out_jpg.with_suffix(".conv.jpg")
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_p),
                 "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                 "-frames:v", "1", "-q:v", "2", str(tmp_jpg)],
                check=True
            )
            if tmp_jpg.exists() and tmp_jpg.stat().st_size > 10000:
                D.safe_replace(tmp_jpg, out_jpg)
                return out_jpg
            tmp_jpg.unlink(missing_ok=True)
    except Exception:
        pass

    # Respaldo ZeroGPU Pixar 3D #2 (FLUX.1-dev) antes de tocar Pollinations
    try:
        res, _ = hf_pool.ejecutar_zerogpu(
            "black-forest-labs/FLUX.1-dev",
            lambda cli: cli.predict(prompt=prompt_en[:1200], seed=seed, randomize_seed=False, width=768, height=1344, guidance_scale=3.5, num_inference_steps=18, api_name="/infer"),
            max_intentos=4,
        )
        raw_p = _extraer_archivo(res)
        if raw_p and Path(str(raw_p)).exists():
            tmp_jpg = out_jpg.with_suffix(".conv.jpg")
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_p),
                 "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                 "-frames:v", "1", "-q:v", "2", str(tmp_jpg)],
                check=True
            )
            if tmp_jpg.exists() and tmp_jpg.stat().st_size > 10000:
                D.safe_replace(tmp_jpg, out_jpg)
                return out_jpg
            tmp_jpg.unlink(missing_ok=True)
    except Exception:
        pass

    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt_en[:580])}?width=768&height=1344&seed={seed}&nologo=true"
    tmp_r = out_jpg.with_suffix(".raw")
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                tmp_r.write_bytes(resp.read())
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_r),
                 "-vf", f"crop=iw:ih*0.94:0:0,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                 "-frames:v", "1", "-q:v", "2", str(out_jpg)],
                check=True
            )
            tmp_r.unlink(missing_ok=True)
            return out_jpg
        except Exception:
            time.sleep(2 * (i + 1))
    tmp_r.unlink(missing_ok=True)
    # Lienzo soleado de respaldo garantizado
    img = Image.new("RGB", (W, H), (125, 206, 255))
    d = ImageDraw.Draw(img)
    d.ellipse([80, 120, 360, 400], fill=(255, 224, 72))
    d.ellipse([-200, 1320, 1280, 2100], fill=(108, 214, 118))
    img.save(out_jpg, quality=94)
    return out_jpg


STICKERS_DIR = D.ASSETS / "stickers_didacticos"
_STICKER_CACHE = {}
_STICKER_CACHE_MAX = 30


def _get_sticker(name: str):
    if name not in _STICKER_CACHE:
        p = STICKERS_DIR / name
        if p.exists():
            _STICKER_CACHE[name] = Image.open(p).convert("RGBA")
        else:
            _STICKER_CACHE[name] = None
        # LRU limit: evict oldest entries if cache grows too large
        if len(_STICKER_CACHE) > _STICKER_CACHE_MAX:
            oldest = next(iter(_STICKER_CACHE))
            del _STICKER_CACHE[oldest]
    return _STICKER_CACHE[name]


_GLIFO_STICKER = {**{str(d): f"numero_{d}.png" for d in range(10)}, "+": "simbolo_mas.png", "=": "simbolo_igual.png"}


def _componer_valor_3d(valor: str, alto: int):
    """Arma un número/suma con stickers 3D por glifo (ej. '10', '2+3'). Si algún carácter no tiene sticker (ej. '-'), devuelve None para dibujar texto limpio."""
    limpio = str(valor).replace(" ", "")
    if not limpio or any(ch not in _GLIFO_STICKER for ch in limpio):
        return None
    glifos = list(limpio)
    piezas = []
    for g in glifos:
        stk = _get_sticker(_GLIFO_STICKER[g])
        if stk is None:
            return None
        bb = stk.getbbox() or (0, 0, stk.width, stk.height)
        stk = stk.crop(bb)
        esc = alto / float(stk.height) * (0.62 if g in "+=" else 1.0)
        piezas.append(stk.resize((max(1, int(stk.width * esc)), max(1, int(stk.height * esc))), Image.Resampling.LANCZOS))
    sep = int(alto * 0.04)
    ancho = sum(p.width for p in piezas) + sep * (len(piezas) - 1)
    lienzo = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    x = 0
    for p in piezas:
        lienzo.alpha_composite(p, (x, (alto - p.height) // 2))
        x += p.width + sep
    return lienzo


def _render_overlay_toca_pantalla(fi, n_frames, fps, target_x=540, target_y=1180, subtexto="¡TOCA LA PANTALLA!"):
    """Dibuja el botón 3D de estrella mágica en zona táctil central-baja (y=1180, por encima de subtítulos Karaoke)."""
    t = fi / float(fps)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    stk = _get_sticker("toca_aqui.png")

    cx, cy = target_x, target_y
    cycle = (t % 0.85) / 0.85
    scale = 1.0 + 0.08 * math.sin(cycle * math.pi * 2)

    for ring_i in range(3):
        r_prog = (cycle + ring_i * 0.33) % 1.0
        rad = int(80 + r_prog * 220)
        alpha = int(220 * (1.0 - r_prog))
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(255, 230, 70, alpha), width=int(10 * (1.0 - r_prog * 0.5)))

    if stk:
        target_sz = int(310 * scale)
        stk_scaled = stk.resize((target_sz, target_sz), Image.Resampling.LANCZOS)
        ov.alpha_composite(stk_scaled, (cx - target_sz // 2, cy - target_sz // 2))

    f_pill = _fuente(50)
    txt_pill = re.sub(r'[^\w\s¡!¿?,\.-]', '', subtexto or '¡TOCA LA PANTALLA!').strip()[:26]
    bb = d.textbbox((0, 0), txt_pill, font=f_pill)
    pw = bb[2] - bb[0]
    px = max(44, min(W - pw - 44, (W - pw) // 2))
    py = cy + 185
    d.rounded_rectangle([px - 32, py - 14, px + pw + 32, py + 70], radius=32, fill=(245, 120, 32, 235), outline=(255, 255, 255, 255), width=6)
    d.text((px, py), txt_pill, font=f_pill, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(160, 60, 10, 255))

    return ov


def _render_overlay_cuenta_3d(fi, n_frames, fps, valor_grande="1", subtexto="¡UNO!"):
    """Renderiza el sticker 3D Pixar genuino del número/operación en la esquina superior derecha."""
    t = fi / float(fps)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    val_s = re.sub(r"[^\d+=\-]", "", str(valor_grande or "1")) or "1"
    cx, cy = 800, 360

    if t < 0.35:
        p = t / 0.35
        scale = 1.25 * math.sin(p * math.pi * 0.72)
    else:
        p_idle = t - 0.35
        scale = 1.0 + 0.04 * math.sin(p_idle * 4.2)

    scale = max(0.08, scale)

    rad_bg = int(195 * scale)
    d.ellipse([cx - rad_bg, cy - rad_bg, cx + rad_bg, cy + rad_bg],
              fill=(255, 255, 255, 185), outline=(255, 225, 60, 245), width=max(2, int(8 * scale)))

    for s_idx, ang_deg in enumerate((0, 72, 144, 216, 288)):
        ang = math.radians(ang_deg + t * 65)
        dist = int((rad_bg + 24) + 12 * math.sin(t * 5 + s_idx))
        sx = cx + int(dist * math.cos(ang))
        sy = cy + int(dist * math.sin(ang))
        _dibujar_estrella(d, sx, sy, max(4, int(22 * scale)), max(2, int(10 * scale)), fill=(255, 235, 75, 230), outline=(210, 130, 20, 220))

    comp = _componer_valor_3d(val_s, max(24, int(250 * scale)))
    if comp is not None:
        max_w = max(24, int(rad_bg * 1.75))
        if comp.width > max_w:
            comp = comp.resize((max_w, max(1, int(comp.height * max_w / comp.width))), Image.Resampling.LANCZOS)
        ov.alpha_composite(comp, (cx - comp.width // 2, cy - comp.height // 2))
    else:
        sz_num = int((145 if len(val_s) >= 3 else 185) * scale)
        f_num = _fuente(sz_num)
        bbn = d.textbbox((0, 0), val_s, font=f_num)
        d.text((cx - (bbn[2] - bbn[0]) // 2, cy - (bbn[3] - bbn[1]) // 2 - bbn[1]), val_s, font=f_num,
               fill=(255, 120, 60, 255), stroke_width=max(2, int(10 * scale)), stroke_fill=(255, 255, 255, 255))

    txt_sub = (subtexto or f"¡{val_s}!").upper()[:20]
    f_pill = _fuente(int(50 * min(1.0, scale)))
    bb = d.textbbox((0, 0), txt_sub, font=f_pill)
    pw = bb[2] - bb[0]
    px = max(36, min(W - pw - 36, cx - pw // 2))
    py = cy + int(175 * scale)
    d.rounded_rectangle([px - 26, py - 10, px + pw + 26, py + 62], radius=26, fill=(110, 24, 160, 235), outline=(255, 235, 75, 255), width=5)
    d.text((px, py), txt_sub, font=f_pill, fill=(255, 245, 95, 255), stroke_width=4, stroke_fill=(60, 10, 95, 255))

    return ov


def _render_overlay_celebracion(fi, n_frames, fps, mensaje="¡EXCELENTE TRABAJO!"):
    """Dibuja el trofeo 3D Pixar en la parte superior con lluvia multicolor de confeti."""
    t = fi / float(fps)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    stk = _get_sticker("celebracion.png")

    # Lluvia animada de confeti multicolor
    rng = np.random.default_rng(2026)
    col_list = [(255, 92, 64), (255, 218, 48), (48, 188, 255), (68, 225, 115), (255, 120, 210), (160, 95, 255)]
    for i in range(48):
        seed_x = float(rng.uniform(0.06, 0.94))
        speed_y = float(rng.uniform(400, 900))
        c_cx = int(seed_x * W + 60 * math.sin(t * 3.5 + i))
        c_cy = int((speed_y * t + i * 42) % (H + 120) - 60)
        c_w = int(rng.integers(18, 36))
        col = col_list[i % len(col_list)]
        if i % 2 == 0:
            d.ellipse([c_cx - c_w//2, c_cy - c_w//2, c_cx + c_w//2, c_cy + c_w//2], fill=(*col, 240))
        else:
            _dibujar_estrella(d, c_cx, c_cy, c_w, c_w // 2, fill=(*col, 240))

    # Trofeo 3D en la parte superior
    cx, cy = 540, 360
    scale = 1.0 + 0.05 * math.sin(t * 4.0)
    if stk:
        target_sz = int(360 * scale)
        stk_scaled = stk.resize((target_sz, target_sz), Image.Resampling.LANCZOS)
        ov.alpha_composite(stk_scaled, (cx - target_sz // 2, cy - target_sz // 2))

    # Píldora de celebración
    f_cel = _fuente(60)
    raw_m = (mensaje or "¡LO LOGRAMOS!").strip().upper()
    txt = f"¡{raw_m.replace('¡', '').replace('!', '')}!" if raw_m else "¡EXCELENTE!"
    bb_m = d.textbbox((0, 0), txt, font=f_cel)
    mw = bb_m[2] - bb_m[0]
    mx = 540 - (mw // 2)
    my = cy + 200
    d.rounded_rectangle([mx - 38, my - 16, mx + mw + 38, my + 82], radius=34, fill=(18, 54, 112, 235), outline=(255, 225, 60, 255), width=7)
    d.text((mx, my), txt, font=f_cel, fill=(255, 245, 85, 255), stroke_width=5, stroke_fill=(14, 42, 85, 255))

    return ov


def _render_overlay_choca_cinco(fi, n_frames, fps, subtexto="¡CHOCA ESOS CINCO!"):
    """Dibuja la tierna patita 3D Pixar en zona táctil central-baja (y=1180, libre de subtítulos Karaoke)."""
    t = fi / float(fps)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    stk = _get_sticker("choca_cinco.png")

    cx, cy = 540, 1180
    cycle = (t % 0.8) / 0.8
    scale = 1.0 + 0.10 * math.sin(cycle * math.pi * 2)

    for r_i in range(3):
        p_ring = (cycle + r_i * 0.33) % 1.0
        rad = int(140 + p_ring * 210)
        alpha = int(200 * (1.0 - p_ring))
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(255, 225, 80, alpha), width=int(10 * (1.0 - p_ring * 0.5)))

    if stk:
        target_sz = int(380 * scale)
        stk_scaled = stk.resize((target_sz, target_sz), Image.Resampling.LANCZOS)
        ov.alpha_composite(stk_scaled, (cx - target_sz // 2, cy - target_sz // 2))

    f_txt = _fuente(52)
    txt_s = re.sub(r'[^\w\s¡!¿?,\.-]', '', subtexto or '¡CHOCA ESOS CINCO!').strip()[:26]
    bb = d.textbbox((0, 0), txt_s, font=f_txt)
    bw = bb[2] - bb[0]
    bx = max(44, min(W - bw - 44, (W - bw) // 2))
    by = cy + 190
    d.rounded_rectangle([bx - 36, by - 14, bx + bw + 36, by + 74], radius=34, fill=(110, 24, 160, 245), outline=(255, 235, 75, 255), width=6)
    d.text((bx, by), txt_s, font=f_txt, fill=(255, 245, 95, 255), stroke_width=5, stroke_fill=(60, 10, 95, 255))

    return ov


def _timing_quiz(words, tr, dur, opciones=None):
    """Tiempos (relativos al plano) en que la voz nombra cada opción, dice 'Tienes 3 segundos' y cuenta 3-2-1.
    Garantiza invariante estricto: t_cd_start < t_tres < t_dos < t_uno < t_reveal <= dur - 0.20."""
    dur = max(3.2, float(dur))
    tr_st, tr_en = float(tr.get("start", 0.0)), float(tr.get("end", dur))
    ti = tr.get("_idx")
    sw = [w for w in (words or []) if (w.get("turno") == ti if ti is not None and "turno" in w
                                       else tr_st - 0.1 <= w["start"] <= tr_en + 0.1)]
    norm = [_norm_tok(w["word"]) for w in sw]
    rel = lambda s: round(max(0.0, min(dur, s - tr_st)), 3)
    t = {}
    tri = None
    for i in range(len(norm) - 2):
        if norm[i] == "TRES" and norm[i + 1] == "DOS" and norm[i + 2] == "UNO":
            tri = i
    if tri is not None:
        t["t_tres"], t["t_dos"], t["t_uno"] = rel(sw[tri]["start"]), rel(sw[tri + 1]["start"]), rel(sw[tri + 2]["start"])
        t["t_reveal"] = rel(sw[tri + 2]["end"] + 0.15)
        for j in range(tri - 1, max(-1, tri - 10), -1):
            if norm[j] in ("TIENES", "TIENE"):
                t["t_cd_start"] = rel(sw[j]["start"])
                break
        t.setdefault("t_cd_start", max(0.0, t["t_tres"] - 1.35))
    else:
        t = {"t_cd_start": max(0.6, dur - 4.4), "t_tres": max(1.1, dur - 3.3), "t_dos": max(1.7, dur - 2.2),
             "t_uno": max(2.3, dur - 1.1), "t_reveal": max(2.8, dur - 0.35)}

    # Momento en que se nombra cada opción (búsqueda ordenada + respaldo desordenado si el LLM cambió el orden)
    lim = (tri if tri is not None else len(sw))
    t_ops, desde = [], 0
    for op in (opciones or [])[:3]:
        palabras_op = [p for p in str(op).split() if _norm_es(p) not in ("el", "la", "los", "las", "un", "una", "unos", "unas")]
        clave = _norm_tok(palabras_op[0]) if palabras_op else ""
        hit = None
        if clave:
            for j in range(desde, lim):
                if norm[j] == clave:
                    hit = j
                    break
            if hit is None:
                for j in range(0, lim):
                    if norm[j] == clave:
                        hit = j
                        break
        if hit is None:
            t_ops.append(None)
        else:
            t_ops.append(rel(sw[hit]["start"]))
            if hit >= desde:
                desde = hit + 1
    t["t_ops"] = t_ops

    # Clamp hacia atrás y hacia adelante garantizando orden estrictamente monótono dentro de [0.15, dur - 0.20]
    t_rev = min(dur - 0.20, max(t["t_reveal"], t["t_uno"] + 0.28))
    t_uno = min(t_rev - 0.28, t["t_uno"])
    t_dos = min(t_uno - 0.28, t["t_dos"])
    t_tres = min(t_dos - 0.28, t["t_tres"])
    t_cd = max(0.10, min(t_tres - 0.20, t["t_cd_start"]))
    # Asegurar progresión positiva si el clip es muy corto
    t_tres = max(t_cd + 0.18, t_tres)
    t_dos = max(t_tres + 0.22, t_dos)
    t_uno = max(t_dos + 0.22, t_uno)
    t_rev = min(dur - 0.18, max(t_uno + 0.22, t_rev))
    t.update({
        "t_cd_start": round(t_cd, 3),
        "t_tres": round(t_tres, 3),
        "t_dos": round(t_dos, 3),
        "t_uno": round(t_uno, 3),
        "t_reveal": round(t_rev, 3),
    })
    return t


def _render_overlay_quiz(fi, n_frames, fps, pregunta="", opciones=None, correcta=0, timing=None):
    """Quiz 3-8 años: pregunta arriba, 3 opciones de colores, aro de cuenta regresiva 3-2-1
    y revelación de la correcta 100% sincronizada con el momento exacto de la voz."""
    t = fi / float(fps)
    dur = n_frames / float(fps)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    opciones = [re.sub(r"[^\w\s¡!¿?,\.+=-]", "", str(o)).strip().upper()[:22] for o in (opciones or [])][:3]
    while len(opciones) < 3:
        opciones.append("?")
    try:
        correcta = max(0, min(2, int(correcta)))
    except Exception:
        correcta = 0

    # Sincronización exacta con el habla de Zuku:
    timing = dict(timing or {})
    t_cd_start = float(timing.get("t_cd_start", max(0.5, dur - 4.6)))
    t_tres     = float(timing.get("t_tres", max(t_cd_start + 1.2, dur - 3.4)))
    t_dos      = float(timing.get("t_dos", max(t_tres + 0.9, dur - 2.3)))
    t_uno      = float(timing.get("t_uno", max(t_dos + 0.9, dur - 1.2)))
    t_rev      = float(timing.get("t_reveal", max(t_uno + 0.6, dur - 0.4)))
    revelado   = (t >= t_rev)

    # Pregunta
    preg = re.sub(r"[^\w\s¡!¿?,\.+=-]", "", pregunta or "¿CUÁL ES LA CORRECTA?").strip().upper()
    f_q = _fuente(54)
    lineas = _envolver_lineas(preg, f_q, W - 200)[:2]
    y = 210
    alto_caja = 40 + 70 * len(lineas)
    d.rounded_rectangle([70, y - 20, W - 70, y - 20 + alto_caja], radius=40, fill=(255, 255, 255, 238), outline=(255, 196, 36, 255), width=8)
    for k, ln in enumerate(lineas):
        bb = d.textbbox((0, 0), ln, font=f_q)
        d.text(((W - (bb[2] - bb[0])) // 2, y + k * 70), ln, font=f_q, fill=(70, 20, 120, 255))

    # Aro de cuenta regresiva: APARECE ÚNICAMENTE cuando Zuku dice "Tienes 3 segundos para responder"
    if t >= t_cd_start:
        cxr, cyr, rr = W - 150, y + alto_caja + 110, 78
        scale_c = min(1.0, (t - t_cd_start) / 0.22)
        r_dyn = int(rr * scale_c)

        if not revelado:
            # Seleccionar número 3, 2, 1 según el momento exacto en que la voz lo pronuncia
            if t < t_tres:
                s = "3"
                frac = min(1.0, (t - t_cd_start) / max(0.1, t_tres - t_cd_start))
            elif t < t_dos:
                s = "3"
                frac = 1.0 - ((t - t_tres) / max(0.1, t_dos - t_tres))
            elif t < t_uno:
                s = "2"
                frac = 1.0 - ((t - t_dos) / max(0.1, t_uno - t_dos))
            else:
                s = "1"
                frac = 1.0 - ((t - t_uno) / max(0.1, t_rev - t_uno))

            d.ellipse([cxr - r_dyn, cyr - r_dyn, cxr + r_dyn, cyr + r_dyn], fill=(110, 24, 160, 235))
            d.arc([cxr - r_dyn, cyr - r_dyn, cxr + r_dyn, cyr + r_dyn], start=-90, end=-90 + int(360 * frac), fill=(255, 225, 60, 255), width=14)
            f_c = _fuente(int(92 * scale_c))
            bb = d.textbbox((0, 0), s, font=f_c)
            d.text((cxr - (bb[2] - bb[0]) // 2, cyr - (bb[3] - bb[1]) // 2 - bb[1]), s, font=f_c, fill=(255, 255, 255, 255))
        else:
            # Tiempo cumplido: medalla / estrella dorada de revelación
            d.ellipse([cxr - rr, cyr - rr, cxr + rr, cyr + rr], fill=(40, 200, 90, 245), outline=(255, 255, 255, 255), width=8)
            _dibujar_estrella(d, cxr, cyr, 52, 24, fill=(255, 235, 75, 255), outline=(210, 130, 20, 255))

    # Opciones
    colores = [(255, 102, 72), (36, 160, 255), (34, 196, 120)]
    letras = ["A", "B", "C"]
    f_o = _fuente(56)
    f_l = _fuente(54)
    for k, op in enumerate(opciones):
        # Cada tarjeta aparece (pop elástico) justo cuando la voz nombra esa opción
        t_ops = timing.get("t_ops") or []
        t_hab = t_ops[k] if k < len(t_ops) and t_ops[k] is not None else None
        t_ap = (t_hab - 0.12) if t_hab is not None else 0.15 * k
        aparece = min(1.0, max(0.0, (t - t_ap) / 0.25))
        if aparece <= 0:
            continue
        es_ok = (k == correcta)
        esc = 0.72 + 0.28 * aparece + 0.10 * math.sin(aparece * math.pi)
        alpha = 245
        col = colores[k]
        hablando = (t_hab is not None and t_hab <= t < t_hab + 0.9 and not revelado)
        if revelado:
            if es_ok:
                col = (40, 200, 90)
                esc = 1.0 + 0.06 * math.sin((t - t_rev) * 9)
            else:
                alpha = 90
        bw = int((W - 220) * esc)
        bh = int(124 * esc)
        bx = (W - bw) // 2
        by = 1060 + k * 160 - (bh - 124) // 2
        d.rounded_rectangle([bx + 6, by + 10, bx + bw + 6, by + bh + 10], radius=56, fill=(0, 0, 0, int(alpha * 0.25)))
        if hablando:
            d.rounded_rectangle([bx - 12, by - 12, bx + bw + 12, by + bh + 12], radius=66, outline=(255, 235, 75, 255), width=10)
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=56, fill=(*col, alpha), outline=(255, 255, 255, alpha), width=7)
        d.ellipse([bx + 18, by + 14, bx + 18 + bh - 28, by + bh - 14], fill=(255, 255, 255, alpha))
        bbl = d.textbbox((0, 0), letras[k], font=f_l)
        d.text((bx + 18 + (bh - 28 - (bbl[2] - bbl[0])) // 2, by + (bh - (bbl[3] - bbl[1])) // 2 - bbl[1]), letras[k], font=f_l, fill=(*col, 255))
        bbo = d.textbbox((0, 0), op, font=f_o)
        d.text((bx + bh + 20, by + (bh - (bbo[3] - bbo[1])) // 2 - bbo[1]), op, font=f_o, fill=(255, 255, 255, alpha),
               stroke_width=4, stroke_fill=(0, 0, 0, int(alpha * 0.35)))
        if revelado and es_ok:
            px = bx + bw - 90
            py = by + bh // 2
            d.line([(px - 32, py), (px - 8, py + 26), (px + 36, py - 30)], fill=(255, 255, 255, 255), width=16, joint="curve")
            for s_i in range(6):
                ang = math.radians(s_i * 60 + (t - t_rev) * 200)
                dist = 80 + 160 * min(1.0, (t - t_rev) / 0.5)
                _dibujar_estrella(d, bx + bw // 2 + dist * 1.8 * math.cos(ang), py + dist * math.sin(ang), 26, 12,
                                  fill=(255, 235, 75, 240), outline=(210, 130, 20, 220))
    return ov


def _overlay_mecanica(mecanica_ui, fi, n_frames, params):
    if mecanica_ui == "toca_pantalla":
        return _render_overlay_toca_pantalla(fi, n_frames, FPS, subtexto=params.get("subtexto"))
    if mecanica_ui == "cuenta_3d":
        return _render_overlay_cuenta_3d(fi, n_frames, FPS, valor_grande=params.get("valor_grande"), subtexto=params.get("subtexto"))
    if mecanica_ui == "celebracion":
        return _render_overlay_celebracion(fi, n_frames, FPS, mensaje=params.get("valor_grande") or params.get("subtexto") or "¡CORRECTO!")
    if mecanica_ui == "choca_cinco":
        return _render_overlay_choca_cinco(fi, n_frames, FPS, subtexto=params.get("subtexto") or "¡CHOCA ESOS CINCO!")
    if mecanica_ui == "quiz_opciones":
        return _render_overlay_quiz(fi, n_frames, FPS, pregunta=params.get("pregunta") or params.get("subtexto"),
                                    opciones=params.get("opciones"), correcta=params.get("correcta", 0),
                                    timing=params.get("timing"))
    return None


def _normalizar_clip_916(raw_v, dst, dur):
    """Escala a 1080x1920 con movimiento 100% fluido a 24fps y setsar=1.
    Sale con el número EXACTO de fotogramas del plano para que el video nunca se desfase de la voz."""
    rdur = max(0.5, voces_kids.duracion(raw_v))
    n_fr = max(24, int(round(float(dur) * FPS)))
    base = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    tail = f"fps={FPS},{MK.LUT_PIXAR_SUNNY},format=yuv420p"
    fc = f"[0:v]{base},{tail},tpad=stop_mode=clone:stop_duration=1[v]"
    loop = [] if rdur >= dur else ["-stream_loop", str(int(math.ceil(dur / rdur)) + 1)]
    tmp_dst = Path(dst).with_suffix(".norm916.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *loop, "-i", str(raw_v), "-filter_complex", fc, "-map", "[v]",
                    "-frames:v", str(n_fr), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", str(tmp_dst)], check=True)
    if tmp_dst.exists() and tmp_dst.stat().st_size > 15000:
        D.safe_replace(tmp_dst, dst)
        return True
    tmp_dst.unlink(missing_ok=True)
    return False


def _video_ia_916(kf_small, prompt_mov, neg_en, dur, idx, log=None):
    """Genera video IA vertical real. Devuelve (ruta_raw, motor) o (None, None)."""
    d_ia = round(min(4.5, max(3.0, dur)), 1)
    n_wan = len(WAN22_SPACES_POOL)
    for k in range(n_wan):
        sp_wan = WAN22_SPACES_POOL[(idx + k) % n_wan]
        try:
            def _call(cli, _sp=sp_wan):
                kw = dict(input_image=handle_file(str(kf_small)), prompt=prompt_mov, steps=6, negative_prompt=neg_en,
                          duration_seconds=d_ia, guidance_scale=1.0, guidance_scale_2=1.0, seed=1000 + idx,
                          randomize_seed=False, api_name="/generate_video")
                if _sp.startswith("r3gm/"):
                    kw["last_image"] = None
                return cli.predict(**kw)
            res, _ = hf_pool.ejecutar_zerogpu(sp_wan, _call, max_intentos=8)
            raw = Path(_extraer_archivo(res))
            if raw.exists() and raw.stat().st_size > 12000:
                return raw, f"Wan 2.2 ({sp_wan.split('/')[-1]})"
        except Exception as e:
            if log:
                log(f"ℹ️ {sp_wan.split('/')[-1]} ocupado ({str(e)[:60]}), rotando…")
    try:
        res, _ = hf_pool.ejecutar_zerogpu(
            SPACE_WAN21_FAST,
            lambda cli: cli.predict(input_image=handle_file(str(kf_small)), prompt=prompt_mov, height=832, width=480,
                                    negative_prompt=neg_en, duration_seconds=min(3.5, d_ia), guidance_scale=1.0, steps=4,
                                    seed=1000 + idx, randomize_seed=False, api_name="/generate_video"),
            max_intentos=6,
        )
        raw = Path(_extraer_archivo(res))
        if raw.exists() and raw.stat().st_size > 12000:
            return raw, "Wan 2.1 Fast"
    except Exception:
        pass
    try:
        res, _ = hf_pool.ejecutar_zerogpu(
            SPACE_LTX,
            lambda cli: cli.predict(prompt=prompt_mov, negative_prompt=neg_en, input_image_filepath=handle_file(str(kf_small)),
                                    input_video_filepath=None, height_ui=832, width_ui=480, mode="image-to-video",
                                    duration_ui=d_ia, ui_frames_to_use=9, seed_ui=1000 + idx, randomize_seed=False,
                                    ui_guidance_scale=1.0, improve_texture_flag=True, api_name="/image_to_video"),
            max_intentos=6,
        )
        raw = Path(_extraer_archivo(res))
        if raw.exists() and raw.stat().st_size > 12000:
            return raw, "LTX-Video"
    except Exception:
        pass
    return None, None


def _animar_vertical_916(img_jpg, out_mp4, dur, idx, prompt_en="", neg_en="", modo="wan_ia", mecanica_ui="none",
                         valor_grande="", subtexto="", motion_en="", params=None, log=None):
    """Cada corte del Short es VIDEO IA REAL (personaje moviéndose). La cámara 2.5D sólo es último recurso."""
    dur = max(1.5, float(dur))
    n_frames = max(36, int(round(dur * FPS)))
    params = dict(params or {})
    params.setdefault("valor_grande", valor_grande)
    params.setdefault("subtexto", subtexto)
    clip_base = out_mp4.with_suffix(".base.mp4")
    motor = None

    if modo != "beatsync_25d":
        # Caché del video IA crudo: re-sincronizar o re-montar un Short NO vuelve a gastar cuota de Wan 2.2
        ia_cache = out_mp4.with_suffix(".ia_raw.mp4")
        ia_motor = out_mp4.with_suffix(".ia_motor.txt")
        if ia_cache.exists() and ia_cache.stat().st_size > 12000:
            motor = (ia_motor.read_text(encoding="utf-8").strip() if ia_motor.exists() else "Video IA") + " (caché)"
            if not _normalizar_clip_916(ia_cache, clip_base, dur):
                motor = None
    if modo != "beatsync_25d" and motor is None:
        kf_small = img_jpg.with_suffix(".ia480.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(img_jpg), "-vf", "scale=480:832", "-q:v", "2", str(kf_small)], check=True)
        mov = motion_en or "the character jumps happily, dances and waves at the camera, camera slowly pushes in"
        prompt_mov = (f"{mov}, {prompt_en[:600]}, lively expressive full-body 3D Pixar character animation, "
                      f"big bouncy movements, background elements moving, vibrant saturated colors, bright sunny lighting")
        neg_mov = (f"{neg_en[:300]}, static image, still frame, frozen pose, slideshow, motionless, blurry, "
                   f"distorted anatomy, extra limbs, text, watermark")[:480]
        try:
            raw, motor = _video_ia_916(kf_small, prompt_mov, neg_mov, dur, idx, log=log)
            if raw is not None:
                try:
                    shutil.copyfile(raw, out_mp4.with_suffix(".ia_raw.mp4"))
                    out_mp4.with_suffix(".ia_motor.txt").write_text(str(motor), encoding="utf-8")
                except Exception:
                    pass
            if raw is None or not _normalizar_clip_916(raw, clip_base, dur):
                motor = None
        finally:
            kf_small.unlink(missing_ok=True)

    if motor is None:
        # Cámara cinemática 2.5D avanzada (push-in, órbita, respiración, partículas)
        base_img = Image.open(img_jpg).convert("RGB").resize((W, H))
        base_arr = np.array(base_img, dtype=np.uint8)
        # Elegir perfil de cámara según mecánica y posición en el Short
        cam_profiles = [
            "push_in_fast",     # Corte 1: gancho rápido
            "drift_left",       # Corte 2
            "zoom_bounce",      # Corte 3
            "orbit_right",      # Corte 4
            "push_in_slow",     # Corte 5
            "drift_right",      # Corte 6
            "zoom_out_reveal",  # Corte 7: cierre
        ]
        cam = cam_profiles[idx % len(cam_profiles)]
        if mecanica_ui == "celebracion":
            cam = "zoom_bounce"
        elif mecanica_ui == "toca_pantalla":
            cam = "push_in_fast"

        proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-vf", f"setsar=1,{MK.LUT_PIXAR_SUNNY},format=yuv420p", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "18", "-an", str(clip_base)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        rng_p = np.random.default_rng(2026 + idx)
        n_sparkles = 18
        sparkle_x = rng_p.uniform(0.08, 0.92, n_sparkles)
        sparkle_y = rng_p.uniform(0.08, 0.92, n_sparkles)
        sparkle_speed = rng_p.uniform(1.5, 4.0, n_sparkles)
        sparkle_size = rng_p.integers(3, 8, n_sparkles)
        sparkle_colors = [(255, 235, 75), (255, 180, 60), (180, 230, 255), (255, 150, 200), (130, 255, 180)]
        try:
            for fi in range(n_frames):
                t = fi / float(FPS)
                p = fi / float(n_frames)
                breath = 0.006 * math.sin(t * 2.8)
                if cam == "push_in_fast":
                    zoom = 1.02 + 0.18 * (1 - (1 - p) ** 2.5) + breath
                    ox_off = 15 * math.sin(p * math.pi * 0.7)
                    oy_off = -60 * p
                elif cam == "push_in_slow":
                    zoom = 1.03 + 0.08 * p + breath
                    ox_off = 10 * math.sin(p * math.pi)
                    oy_off = -25 * p
                elif cam == "drift_left":
                    zoom = 1.06 + 0.05 * math.sin(p * math.pi) + breath
                    ox_off = -80 * p + 15 * math.sin(p * math.pi * 2)
                    oy_off = -20 * math.sin(p * math.pi)
                elif cam == "drift_right":
                    zoom = 1.06 + 0.05 * math.sin(p * math.pi) + breath
                    ox_off = 80 * p - 15 * math.sin(p * math.pi * 2)
                    oy_off = -20 * math.sin(p * math.pi)
                elif cam == "orbit_right":
                    zoom = 1.08 + 0.04 * math.sin(p * math.pi) + breath
                    ox_off = 60 * math.sin(p * math.pi)
                    oy_off = -30 * math.sin(p * math.pi * 0.5)
                elif cam == "zoom_bounce":
                    bounce = abs(math.sin(p * math.pi * 3)) * 0.06
                    zoom = 1.04 + 0.12 * p + bounce + breath
                    ox_off = 20 * math.sin(p * math.pi * 2)
                    oy_off = -40 * p + 15 * math.sin(p * math.pi * 3)
                elif cam == "zoom_out_reveal":
                    zoom = 1.20 - 0.14 * p + breath
                    ox_off = -10 * math.sin(p * math.pi)
                    oy_off = 30 * (1 - p)
                else:
                    zoom = 1.04 + 0.10 * p + breath
                    ox_off = 30 * math.sin(p * math.pi)
                    oy_off = -40 * p

                cw, ch = int(W / zoom), int(H / zoom)
                cx = max(0, min(W - cw, (W - cw) // 2 + int(ox_off)))
                cy = max(0, min(H - ch, (H - ch) // 2 + int(oy_off)))
                frame = np.array(
                    Image.fromarray(base_arr[cy:cy+ch, cx:cx+cw]).resize((W, H), Image.Resampling.BILINEAR),
                    dtype=np.uint8
                )

                for si in range(n_sparkles):
                    sx = int(sparkle_x[si] * W + 30 * math.sin(t * sparkle_speed[si] + si))
                    sy = int(sparkle_y[si] * H + 20 * math.cos(t * sparkle_speed[si] * 0.7 + si * 0.5))
                    alpha = 0.4 + 0.6 * abs(math.sin(t * sparkle_speed[si] * 1.5 + si * 0.8))
                    sz = int(sparkle_size[si] * (0.6 + 0.4 * alpha))
                    col = sparkle_colors[si % len(sparkle_colors)]
                    y1, y2 = max(0, sy - sz), min(H, sy + sz)
                    x1, x2 = max(0, sx - sz), min(W, sx + sz)
                    if y2 > y1 and x2 > x1:
                        region = frame[y1:y2, x1:x2].astype(np.float32)
                        overlay_c = np.array(col, dtype=np.float32)
                        frame[y1:y2, x1:x2] = np.clip(
                            region * (1.0 - alpha * 0.7) + overlay_c * (alpha * 0.7), 0, 255
                        ).astype(np.uint8)

                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            proc.wait(timeout=90)
        finally:
            if proc.poll() is None:
                try:
                    proc.kill()
                    proc.wait(timeout=5)
                except Exception:
                    pass
        motor = "camara_cinematica_2.5D"

    if mecanica_ui in ("toca_pantalla", "cuenta_3d", "celebracion", "choca_cinco", "quiz_opciones"):
        tmp_ov = out_mp4.with_suffix(".ov.mp4")
        proc_in = subprocess.Popen(
            ["ffmpeg", "-loglevel", "error", "-i", str(clip_base), "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        proc_out = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-vf", "setsar=1,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
             "-an", str(tmp_ov)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            fb = W * H * 3
            last = None
            for fi in range(n_frames):
                raw_f = proc_in.stdout.read(fb)
                if raw_f and len(raw_f) == fb:
                    last = raw_f
                elif last is None:
                    break
                fr = Image.frombytes("RGB", (W, H), last)
                ov = _overlay_mecanica(mecanica_ui, fi, n_frames, params)
                if ov is not None:
                    fr.paste(ov, (0, 0), ov)
                proc_out.stdin.write(np.array(fr).tobytes())
            proc_in.stdout.close()
            proc_in.wait(timeout=60)
            proc_out.stdin.close()
            proc_out.wait(timeout=90)
        finally:
            for pr in (proc_in, proc_out):
                if pr.poll() is None:
                    try:
                        pr.kill()
                        pr.wait(timeout=5)
                    except Exception:
                        pass
        clip_base.unlink(missing_ok=True)
        D.safe_replace(tmp_ov, out_mp4)
    else:
        D.safe_replace(clip_base, out_mp4)
    return motor


def render_flashcard_educativa_916(sh, out_mp4, dur, bg_jpg=None, color_idx=0):
    """Contraparte infantil luminosa del Stat-Slam de Monopolio Cero:
    Tarjeta Educativa 3D redondeada con animación pop-elástica sobre fondo soleado difuminado."""
    paletas = [
        ((255, 102, 72),  (255, 224, 66), (20, 44, 76)),   # Coral alegre + Sol
        ((24, 152, 245),  (255, 232, 75), (14, 38, 72)),   # Azul cielo + Sol
        ((22, 188, 120),  (255, 235, 85), (14, 52, 38)),   # Verde menta + Sol
        ((142, 84, 248),  (255, 228, 78), (32, 18, 68)),   # Violeta mágico + Sol
    ]
    c_card, c_accent, c_dark = paletas[color_idx % len(paletas)]

    if bg_jpg and Path(bg_jpg).exists():
        bg = Image.open(bg_jpg).convert("RGB").resize((W, H), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(18))
        arr = np.clip(np.array(bg, dtype=np.float32) * 0.88 + 22, 0, 255).astype(np.uint8)
        bg = Image.fromarray(arr)
    else:
        bg = Image.new("RGB", (W, H), (130, 206, 255))

    valor = _limpiar_txt(sh.get("valor_grande") or "1 · 2 · 3").upper()[:14]
    etiq = _limpiar_txt(sh.get("etiqueta") or "APRENDE JUGANDO").upper()[:24]
    subt = _limpiar_txt(sh.get("subtexto") or sh.get("texto", "")).upper()[:42]

    f_et = _fuente(36)
    f_val = _fuente(132 if len(valor) <= 6 else (102 if len(valor) <= 10 else 82))
    f_sub = _fuente(44)

    cw, ch = 920, 660
    card = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
    dc = ImageDraw.Draw(card)
    dc.rounded_rectangle([24, 28, cw + 24, ch + 28], radius=56, fill=(14, 32, 58, 115))
    card = card.filter(ImageFilter.GaussianBlur(10))
    dc = ImageDraw.Draw(card)
    dc.rounded_rectangle([16, 16, cw + 16, ch + 16], radius=54, fill=(*c_card, 250), outline=(255, 255, 255, 255), width=12)
    dc.rounded_rectangle([38, 38, cw - 6, ch - 6], radius=42, outline=(*c_accent, 230), width=5)

    # Píldora superior con estrellas
    dc.rounded_rectangle([130, 64, cw - 98, 142], radius=38, fill=(255, 255, 255, 245))
    _dibujar_estrella(dc, 178, 103, 22, 10, fill=c_accent, outline=c_dark)
    _dibujar_estrella(dc, cw - 146, 103, 22, 10, fill=c_accent, outline=c_dark)
    bb_e = dc.textbbox((0, 0), etiq, font=f_et)
    dc.text(((cw + 32 - (bb_e[2] - bb_e[0])) // 2, 82), etiq, font=f_et, fill=c_dark)

    # Valor central gigante
    bb_v = dc.textbbox((0, 0), valor, font=f_val)
    vx = (cw + 32 - (bb_v[2] - bb_v[0])) // 2
    vy = 235 - bb_v[1]
    dc.text((vx, vy), valor, font=f_val, fill=(255, 255, 255, 255), stroke_width=10, stroke_fill=(*c_dark, 255))

    # Subtexto en 1-2 líneas
    lineas_s = _envolver_lineas(subt, f_sub, cw - 110)[:2]
    sy = 455
    for ln in lineas_s:
        bb_s = dc.textbbox((0, 0), ln, font=f_sub)
        dc.text(((cw + 32 - (bb_s[2] - bb_s[0])) // 2, sy), ln, font=f_sub, fill=(*c_accent, 255), stroke_width=6, stroke_fill=(*c_dark, 255))
        sy += 58

    n_frames = max(24, int(round(dur * FPS)))
    tmp_fc = Path(out_mp4).with_suffix(".fc.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-vf", "setsar=1,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(tmp_fc)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    cw_t, ch_t = card.size
    try:
        for fi in range(n_frames):
            t = fi / float(FPS)
            if t < 0.22:
                p = t / 0.22
                scale = 0.72 + 0.34 * math.sin(p * math.pi * 0.65)
            else:
                scale = 1.0 + 0.03 * math.sin((t - 0.22) * 2.6)
            nw, nh = int(cw_t * scale), int(ch_t * scale)
            sc = card.resize((nw, nh), Image.Resampling.BILINEAR)
            fr = bg.copy()
            fr.paste(sc, ((W - nw) // 2, (H - nh) // 2 - 110), sc)
            proc.stdin.write(np.array(fr).tobytes())
        proc.stdin.close()
        proc.wait(timeout=60)
    finally:
        if proc.poll() is None:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
    D.safe_replace(tmp_fc, out_mp4)
    return out_mp4


def _crear_sticker_apertura_png(titulo, badge, out_png):
    """Sticker superior colorido (0.0s - 3.1s) en la parte alta limpia del Short."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f_b = _fuente(30)
    f_t = _fuente(52)

    b_txt = _limpiar_txt(badge or "LILO Y SU PANDILLA").upper()[:24]
    t_lines = _envolver_lineas(_limpiar_txt(titulo).upper(), f_t, 860)[:2]

    box_h = 135 + len(t_lines) * 64
    d.rounded_rectangle([64, 118, W - 64, 118 + box_h], radius=42, fill=(20, 62, 118, 228), outline=(255, 220, 62, 255), width=8)
    d.rounded_rectangle([240, 92, W - 240, 152], radius=30, fill=(255, 100, 72, 255), outline=(255, 255, 255, 255), width=5)
    bb = d.textbbox((0, 0), b_txt, font=f_b)
    d.text(((W - (bb[2] - bb[0])) // 2, 105), b_txt, font=f_b, fill=(255, 255, 255, 255))

    ty = 172
    for ln in t_lines:
        bb_l = d.textbbox((0, 0), ln, font=f_t)
        d.text(((W - (bb_l[2] - bb_l[0])) // 2, ty), ln, font=f_t, fill=(255, 232, 72, 255), stroke_width=6, stroke_fill=(12, 30, 58, 255))
        ty += 64
    img.save(out_png)


# ═════════════════════════════════════════════════════════════════════════════
# 5. BANDA SONORA INFANTIL 4 BUSES (-14 LUFS) + MINIATURAS 9:16 A/B/C
# ═════════════════════════════════════════════════════════════════════════════
def _mezclar_audio_short_kids(shots, turnos, voice_mp3, musica_wav, out_mp3, total_dur):
    SFX.asegurar_libreria_kids(usar_nube=False)
    fx_inputs, fx_delays, fx_vols = [], [], []

    # SFX 0: Campanita mágica alegre de apertura
    m_open = SFX.resolver_oneshot("magia")
    if m_open:
        fx_inputs.append(str(m_open))
        fx_delays.append(60)
        fx_vols.append(0.32)

    # Sincronización didáctica de efectos cartoon según la mecánica de interacción
    usados_t = [0.06]
    for sh, tr in zip(shots, turnos):
        if len(fx_inputs) >= 8:
            break
        mec = sh.get("mecanica_ui", "none")
        if mec == "toca_pantalla":
            t_fx = tr["start"] + 0.35
            nombre_fx = "pop"
            vol_fx = 0.36
        elif mec == "cuenta_3d":
            t_fx = tr["start"] + 0.22
            nombre_fx = "xilofono"
            vol_fx = 0.38
        elif mec == "celebracion":
            t_fx = tr["start"] + 0.15
            nombre_fx = "aplausos"
            vol_fx = 0.40
        elif mec == "choca_cinco":
            t_fx = tr["start"] + 0.25
            nombre_fx = "aplausos"
            vol_fx = 0.38
        else:
            t_fx = tr["start"] + 0.14
            nombre_fx = "xilofono" if sh.get("type") == "flashcard_kids" else (sh.get("sfx") or "pop")
            vol_fx = 0.36

        if any(abs(t_fx - prev) < 0.75 for prev in usados_t):
            continue

        f_p = SFX.resolver_oneshot(nombre_fx)
        if not (f_p and f_p.exists()):
            f_p = SFX.resolver_oneshot("pop")
        if f_p and f_p.exists():
            fx_inputs.append(str(f_p))
            fx_delays.append(int(t_fx * 1000))
            fx_vols.append(vol_fx)
            usados_t.append(t_fx)

    # Efectos del quiz EN EL MOMENTO EXACTO: tick alegre ('pop') en cada número 3-2-1 y campanita mágica al revelar
    for sh, tr in zip(shots, turnos):
        tq = sh.get("quiz_timing")
        if sh.get("mecanica_ui") != "quiz_opciones" or not tq:
            continue
        base_t = float(sh.get("video_start", tr["start"]))
        for clave, nombre_fx, vol_fx in (("t_tres", "pop", 0.28), ("t_dos", "pop", 0.28), ("t_uno", "pop", 0.30),
                                         ("t_reveal", "magia", 0.38)):
            f_p = SFX.resolver_oneshot(nombre_fx) or SFX.resolver_oneshot("pop")
            if tq.get(clave) is not None and f_p and Path(f_p).exists():
                fx_inputs.append(str(f_p))
                fx_delays.append(int((base_t + float(tq[clave])) * 1000))
                fx_vols.append(vol_fx)

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_mp3), "-stream_loop", "-1", "-i", str(musica_wav)]
    for fp in fx_inputs:
        cmd += ["-i", fp]

    fst = max(0.8, total_dur - 1.1)
    filters = [
        f"[0:a]apad=whole_dur={total_dur:.2f},asplit=2[voz][sc]",
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,equalizer=f=1850:t=q:w=1.3:g=-4.5,volume=0.30,afade=t=in:st=0:d=0.4,afade=t=out:st={fst:.2f}:d=1.1[mraw]",
        "[mraw][sc]sidechaincompress=threshold=0.04:ratio=2.6:attack=35:release=480[bgm]",
    ]
    labels = ["[voz]", "[bgm]"]
    for idx_f, (dms, vol) in enumerate(zip(fx_delays, fx_vols)):
        in_i = 2 + idx_f
        lbl = f"[fx{idx_f}]"
        dms_safe = max(1, int(dms))
        filters.append(f"[{in_i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={dms_safe}|{dms_safe},volume={vol:.2f}{lbl}")
        labels.append(lbl)

    tmp_out = Path(out_mp3).with_suffix(".mix.mp3")
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95,loudnorm=I=-14:TP=-1.2:LRA=8[aout]")
    subprocess.run(cmd + ["-filter_complex", ";".join(filters), "-map", "[aout]", "-t", f"{total_dur:.2f}", "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_out)], check=True)
    D.safe_replace(tmp_out, out_mp3)


def generar_miniaturas_short_kids_916(imgs_916, short_data, output_dir):
    """Genera 3 Pósters Verticales 1080x1920 distintos:
    - MINIATURA_SHORT.jpg / MINIATURA_A.jpg: Gancho Curioso Infantil
    - MINIATURA_B_SIN_TEXTO.jpg: 100% Visual Sin Texto (3-8 años)
    - MINIATURA_C.jpg: Enseñanza / Padres"""
    fuentes = [p for p in imgs_916 if p and Path(p).exists()]
    while len(fuentes) < 3:
        fuentes.append(fuentes[0] if fuentes else None)

    def _base(p):
        if p and Path(p).exists():
            im = Image.open(p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        else:
            im = Image.new("RGB", (W, H), (110, 198, 255))
        # Marco soleado redondeado infantil
        # Draw sunny frame directly on RGB (no RGBA conversion needed)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W - 1, H - 1], outline=(255, 222, 58), width=18)
        return im

    f_big = _fuente(86)
    f_pill = _fuente(36)
    gancho = _limpiar_txt(short_data.get("gancho_portada") or short_data.get("titulo", "APRENDE JUGANDO")).upper()
    badge = _limpiar_txt(short_data.get("badge_portada") or "LILO Y SU PANDILLA").upper()[:22]

    # A) MINIATURA PRINCIPAL / A
    ca = _base(fuentes[0])
    da = ImageDraw.Draw(ca)
    da.rounded_rectangle([150, 74, W - 150, 148], radius=36, fill=(255, 96, 68, 248), outline=(255, 255, 255, 255), width=6)
    bb = da.textbbox((0, 0), badge, font=f_pill)
    da.text(((W - (bb[2] - bb[0])) // 2, 92), badge, font=f_pill, fill=(255, 255, 255, 255))
    lines_a = _envolver_lineas(gancho, f_big, 920)[:2]
    ya = 1480 - (len(lines_a) - 1) * 95
    for ln in lines_a:
        bbl = da.textbbox((0, 0), ln, font=f_big)
        da.text(((W - (bbl[2] - bbl[0])) // 2, ya), ln, font=f_big, fill=(255, 232, 64, 255), stroke_width=11, stroke_fill=(16, 38, 72, 255))
        ya += 98
    ca.convert("RGB").save(output_dir / "MINIATURA_SHORT.jpg", quality=95)
    ca.convert("RGB").save(output_dir / "MINIATURA_A.jpg", quality=95)

    # B) MINIATURA B 100% VISUAL SIN TEXTO (Niños de 1 a 4 años que aún no leen)
    cb = _base(fuentes[min(1, len(fuentes) - 1)])
    db = ImageDraw.Draw(cb)
    _dibujar_estrella(db, 108, 112, 46, 20, fill=(255, 226, 60, 255), outline=(255, 255, 255, 255))
    _dibujar_estrella(db, W - 108, 112, 46, 20, fill=(255, 226, 60, 255), outline=(255, 255, 255, 255))
    cb.convert("RGB").save(output_dir / "MINIATURA_B_SIN_TEXTO.jpg", quality=95)

    # C) MINIATURA C ENFOQUE EDUCATIVO / PADRES
    cc = _base(fuentes[min(2, len(fuentes) - 1)])
    dc = ImageDraw.Draw(cc)
    fmt_label = (short_data.get("formato") or "cuento").replace("_", " ").upper()[:16]
    p_txt = f"{fmt_label} · 3-8 AÑOS"
    bbp = dc.textbbox((0, 0), p_txt, font=f_pill)
    pw_c = bbp[2] - bbp[0]
    pad_x = max(70, min(140, (W - pw_c - 72) // 2))
    dc.rounded_rectangle([pad_x, 74, W - pad_x, 148], radius=36, fill=(22, 184, 119, 248), outline=(255, 255, 255, 255), width=6)
    dc.text(((W - pw_c) // 2, 92), p_txt, font=f_pill, fill=(255, 255, 255, 255))
    for i_l, ln in enumerate(lines_a):
        bbl = dc.textbbox((0, 0), ln, font=f_big)
        dc.text(((W - (bbl[2] - bbl[0])) // 2, 1480 + i_l * 96), ln, font=f_big, fill=(255, 255, 255, 255), stroke_width=11, stroke_fill=(18, 68, 128, 255))
    cc.convert("RGB").save(output_dir / "MINIATURA_C.jpg", quality=95)


def exportar_kit_youtube_short_kids(output_dir, short_data, dur_final):
    tit = short_data.get("titulo", "Aventura Infantil")
    opts = short_data.get("titulos_youtube") or []
    t_a = (opts[0] if len(opts) > 0 else f"{tit} | Aprende Jugando para Niños #Shorts")[:100]
    t_b = (opts[1] if len(opts) > 1 else f"¡Juega con Zuku! {tit} · Video Educativo Infantil #Shorts")[:100]
    t_c = (opts[2] if len(opts) > 2 else f"{tit} · Cuentos y Valores para Preescolar #Shorts")[:100]
    valor = short_data.get("valor_principal") or "Estimulación temprana, valores positivos y aprendizaje activo en familia."

    desc = (
        f"🌈 {tit} — Short educativo e interactivo en español para niños y niñas de 3 a 8 años.\n"
        f"📚 Enseñanza para ver en familia: {valor}\n\n"
        f"🦊 En Zuku y la Pandilla Arcoíris creamos cuentos cortos, canciones, colores, números y hábitos positivos "
        f"100% seguros, luminosos y diseñados bajo los principios de calidad de YouTube Kids.\n\n"
        f"#Shorts #YouTubeKids #VideosParaNiños #EducacionInfantil #Preescolar #AprendeJugando #CuentosInfantiles"
    )
    tags = "videos para niños, shorts infantiles, cuentos cortos para niños, aprende jugando, preescolar, colores y numeros, valores para niños, youtube kids español, lilo y la pandilla arcoiris, dibujos animados educativos"

    ficha = f"""================================================================================
FICHA DE SUBIDA ANTI-BLOQUEO COPPA — YOUTUBE SHORTS KIDS [ES]
SHORT: {tit}
DURACIÓN: {dur_final:.1f} segundos (1080x1920 Vertical 9:16 · 24fps · -14 LUFS)
================================================================================

[1] TÍTULO (Elige una de estas 3 opciones optimizadas para padres y YouTube Shorts):
Opción A: {t_a}
Opción B: {t_b}
Opción C: {t_c}

--------------------------------------------------------------------------------
[2] DESCRIPCIÓN COMPLETA (Copiar y pegar en YouTube Studio):
{desc}

--------------------------------------------------------------------------------
[3] ETIQUETAS / TAGS (Copiar en bloque):
{tags}

--------------------------------------------------------------------------------
[4] CONFIGURACIÓN OBLIGATORIA YOUTUBE KIDS / LEY COPPA (¡MUY IMPORTANTE!):
- Audiencia: Marca OBLIGATORIAMENTE [X] "Sí, está creado para niños".
- Restricción de edad: "No restringir mi video a mayores de 18 años".
- Contenido alterado/sintético: Marca "No" (es animación infantil estilizada, no simula eventos ni personas reales).
- Categoría: Educación (o Cine y animación).
- Portada del Short: En YouTube Studio PC elige el fotograma 0:00 (MINIATURA_SHORT.jpg ya viene incrustada en el primer fotograma), o desde el móvil elige MINIATURA_B_SIN_TEXTO.jpg para niños de 3 a 8 años.
================================================================================
"""
    D.wtext(output_dir / "FICHA_YOUTUBE_SHORTS_KIDS_COPIAR.txt", ficha)
    D.wtext(output_dir / "SUBIR_SHORT_KIDS.md", f"# 📱 Guía de Subida — {tit}\n\n- **Duración:** `{dur_final:.1f}s` (`1080x1920` Vertical)\n- **Audiencia COPPA:** `Sí, está creado para niños`\n\n## Título Recomendado\n`{t_a}`\n\n## Descripción\n```text\n{desc}\n```\n")
    guion_plano = "\n".join(f"[{s['i']:02d}] ({s.get('quien','narrador').upper()}): {s.get('texto','')}" for s in short_data.get("shots", []))
    D.wtext(output_dir / "GUION_SHORT.txt", guion_plano)


# ═════════════════════════════════════════════════════════════════════════════
# 6. ORQUESTADOR MAESTRO DE SHORT INFANTIL INDEPENDIENTE
# ═════════════════════════════════════════════════════════════════════════════
def producir_short_kids_independiente(
    titulo_tema,
    output_dir,
    pilar="valores_corazon",
    categoria="🌈 Short Educativo",
    estilo_visual="3d_pixar",
    modo="wan_ia",
    personaje_voz="auto",
    log_cb=None,
    check_cancel=None,
    formato="auto",
):
    output_dir = Path(output_dir)
    shots_dir = output_dir / "shots_916"
    shots_dir.mkdir(parents=True, exist_ok=True)

    def _chk():
        if check_cancel and check_cancel():
            raise RuntimeError("Producción detenida por el usuario.")

    if log_cb:
        log_cb(f"🌈 Escribiendo guion interactivo y 10 micro-cortes 9:16 para «{titulo_tema}»…", 6)

    sd_file = output_dir / "short_data.json"
    short_data = D.rjson(sd_file) if sd_file.exists() else None
    es_valido_sd = (
        isinstance(short_data, dict)
        and isinstance(short_data.get("shots"), list)
        and len(short_data["shots"]) >= 3
        and (formato == "auto" or short_data.get("formato") == formato)
    )
    if not es_valido_sd:
        short_data = generar_guion_short_kids(titulo_tema, pilar=pilar, estilo_visual=estilo_visual, personaje_voz=personaje_voz, formato=formato)
        short_data["pilar"] = pilar
        short_data["categoria"] = categoria
        D.wjson(sd_file, short_data)
    elif estilo_visual and short_data.get("estilo_visual") != estilo_visual:
        short_data["estilo_visual"] = estilo_visual
        D.wjson(sd_file, short_data)
    _chk()

    # 2. Locución Multi-Personaje en ElevenLabs (con caché para reanudar sin gastar créditos)
    voice_mp3 = output_dir / "voice_short.mp3"
    dur_voz, turnos = generar_voz_short_kids(short_data, voice_mp3, log_cb=log_cb)
    short_data["voz_cache"] = {"hash": _hash_voz(short_data["shots"]), "turnos": turnos}
    D.wjson(sd_file, short_data)
    _chk()

    # 3. Subtítulos Karaoke Palabra por Palabra en la Safe Zone (texto exacto del guion)
    if log_cb:
        log_cb("💬 Generando subtítulos Karaoke infantiles palabra por palabra en la Safe Zone…", 28)
    ass_file = output_dir / "subtitles_safe_zone.ass"
    srt_file = output_dir / "SUBTITULOS_SHORT.srt"
    words = generar_subtitulos_karaoke_kids(voice_mp3, turnos, ass_file, srt_file)

    # 4. Duraciones al FOTOGRAMA EXACTO: cada plano empieza y termina donde empieza y termina su voz.
    #    (Se redondean los bordes acumulados, no cada plano: el error nunca se suma de plano en plano.)
    CUSHION = 0.75
    shots = short_data["shots"]
    n_sh = len(shots)
    bordes = [0] + [int(round(tr["end"] * FPS)) for tr in turnos[:n_sh]]
    bordes[-1] += int(round((CUSHION + 0.10) * FPS))  # colchón final para el bucle
    for idx_s, sh in enumerate(shots):
        n_fr = max(1, bordes[idx_s + 1] - bordes[idx_s])
        sh["duration"] = round(n_fr / FPS, 4)
        sh["voz_start"], sh["voz_end"] = turnos[idx_s]["start"], turnos[idx_s]["end"]
    total_video_dur = min(57.5, round(bordes[-1] / FPS, 3))

    # 5. Renderizar los 10 micro-cortes verticales 9:16
    est_cat = D.estilos()["estilos"]
    est_obj = est_cat.get(estilo_visual) or est_cat["3d_pixar"]
    pers_map = D.personajes()

    rendered_clips = []
    imgs_916 = []
    seen_hashes = set()

    for idx, sh in enumerate(shots):
        _chk()
        pct = 32 + int(((idx + 1) / n_sh) * 42)
        dur_sh = sh["duration"]
        clip_f = shots_dir / f"shot_{idx+1:02d}.mp4"
        if log_cb:
            log_cb(f"🎨 Animando corte vertical {idx+1}/{n_sh} ({sh.get('type','escena_916')} · {dur_sh:.1f}s)…", pct)

        chars_validos = [cid for cid in (sh.get("chars") or []) if cid in pers_map and pers_map[cid].get("prompt")]
        chars_desc = ", ".join(pers_map[cid]["prompt"] for cid in chars_validos)
        habla_char = sh.get("quien") in chars_validos
        boca_tok = (
            "character speaking joyfully with cute expressive mouth movement and bright warm smile"
            if habla_char else ("cute closed-mouth happy smile, expressive sparkling eyes" if chars_validos else "")
        )
        tok_pos = est_obj.get("token_positivo") or est_obj.get("prefijo", "")
        tok_neg = est_obj.get("negative") or est_obj.get("negativo", "dark, scary, horror, text, watermark")
        if not habla_char:
            tok_neg = f"{tok_neg}, open mouth talking, screaming"

        _cam_angles = [
            "wide establishing shot in a colorful 3D Pixar world",
            "expressive close-up portrait with joyful reaction",
            "dynamic low-angle action shot jumping and celebrating",
            "vibrant medium shot with playful props and colorful background",
            "cheerful side-angle storytelling scene with rich depth",
            "magical sparkling celebration shot with confetti and stars",
        ]
        cam_tok = _cam_angles[idx % len(_cam_angles)]
        # Calidad cine 3D Pixar genuina (sin recortar rasgos del personaje ni shaders RenderMan/Octane)
        pr_full = ", ".join(x for x in [
            "Disney Pixar 3D theatrical animated feature film still, ultra-detailed RenderMan CGI, subsurface scattering, soft volumetric sunny lighting, glossy expressive big 3D eyes, rich tactile 3D fur and smooth rounded toy-like geometry",
            sh.get("prompt_916", "colorful playful 3D Pixar kids adventure scene"),
            cam_tok,
            chars_desc[:420],
            boca_tok,
            tok_pos[:260],
            "vertical 9:16 cinema composition, vibrant saturated colors, shallow depth of field, masterpiece 8K 3D render, no text, no watermark, not 2D flat",
        ] if x)

        topic_seed = int(hashlib.md5(f"{titulo_tema}|{idx}|{time.time_ns()}".encode("utf-8", errors="ignore")).hexdigest()[:8], 16) % 900000
        if sh.get("type") == "flashcard_kids":
            bg_ref = imgs_916[-1] if imgs_916 else _generar_imagen_916(pr_full, shots_dir / f"bg_{idx+1:02d}.jpg", seed=topic_seed + 5000 + idx * 37)
            render_flashcard_educativa_916(sh, clip_f, dur_sh, bg_jpg=bg_ref, color_idx=idx)
        else:
            img_f = shots_dir / f"img_916_{idx+1:02d}.jpg"
            _generar_imagen_916(pr_full, img_f, seed=topic_seed + 7000 + idx * 53)
            # Auditoría cero duplicados
            h_img = hashlib.md5(img_f.read_bytes()[:32768]).hexdigest()
            if h_img in seen_hashes:
                img_f.unlink(missing_ok=True)
                _generar_imagen_916(pr_full + f", completely different background setting {idx+1}", img_f, seed=topic_seed + 9100 + idx * 97)
            seen_hashes.add(hashlib.md5(img_f.read_bytes()[:32768]).hexdigest())
            imgs_916.append(img_f)
            params_sh = {k: sh.get(k) for k in ("valor_grande", "subtexto", "pregunta", "opciones", "correcta")}
            if sh.get("mecanica_ui") == "quiz_opciones":
                tr = dict(turnos[idx]) if idx < len(turnos) else {"start": 0.0, "end": dur_sh}
                tr["_idx"] = idx
                # El plano arranca en el fotograma bordes[idx]; los tiempos de voz se miden desde ahí
                tr["start"] = bordes[idx] / FPS
                sh["video_start"] = tr["start"]
                params_sh["timing"] = _timing_quiz(words, tr, dur_sh, sh.get("opciones"))
                sh["quiz_timing"] = params_sh["timing"]
                if log_cb:
                    tq = params_sh["timing"]
                    log_cb(f"⏱️ Quiz sincronizado con la voz: aro {tq['t_cd_start']:.2f}s · 3→{tq['t_tres']:.2f}s · "
                           f"2→{tq['t_dos']:.2f}s · 1→{tq['t_uno']:.2f}s · respuesta {tq['t_reveal']:.2f}s", pct)

            motor_sh = _animar_vertical_916(
                img_f,
                clip_f,
                dur_sh,
                idx,
                prompt_en=pr_full,
                neg_en=tok_neg,
                modo=modo,
                mecanica_ui=sh.get("mecanica_ui", "none"),
                valor_grande=sh.get("valor_grande", "") or "",
                subtexto=sh.get("subtexto", "") or "",
                motion_en=sh.get("motion_916", "") or "",
                params=params_sh,
                log=(lambda m: log_cb(m, pct)) if log_cb else None,
            )
            sh["motor_video"] = motor_sh
            if log_cb:
                log_cb(f"🎬 Corte {idx+1}/{n_sh} animado con {motor_sh}", pct)

        rendered_clips.append(clip_f)

    _chk()
    # 6. Unir con cortes limpios (Hard-Cut profesional preescolar estilo Bluey/Pocoyó, 0 rostros fantasma)
    raw_vert = output_dir / "_raw_vert.mp4"
    clist = output_dir / "_clist.txt"
    clist.write_text("\n".join(f"file 'shots_916/{c.name}'" for c in rendered_clips), encoding="utf-8")
    MK._run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "_clist.txt", "-c", "copy", "_raw_vert.mp4"], output_dir)
    clist.unlink(missing_ok=True)

    # 7. Música Infantil Alegre + Mezcla 4 Buses (-14 LUFS)
    if log_cb:
        log_cb("🎵 Componiendo y mezclando música infantil alegre, Voice-Pocket EQ y efectos Cartoon (-14 LUFS)…", 82)
    musica_wav = output_dir / "musica_short.wav"
    SFX.generar_musica_short_kids(
        musica_wav,
        musica_prompt=short_data.get("musica_prompt", ""),
        dur_objetivo=total_video_dur,
        usar_ia=(modo == "wan_ia"),
    )

    master_mp3 = output_dir / "master_audio.mp3"
    _mezclar_audio_short_kids(shots, turnos, voice_mp3, musica_wav, master_mp3, total_video_dur)

    # 8. Sticker de Apertura (0 - 3.1s) + Subtítulos Karaoke Safe Zone + 3 Miniaturas 9:16 + Frame 0 Cover
    if log_cb:
        log_cb("🖼️ Quemando Karaoke en Safe Zone y creando 3 Miniaturas 9:16 + Kit COPPA…", 92)
    sticker_png = output_dir / "_sticker_open.png"
    _crear_sticker_apertura_png(short_data["titulo"], short_data.get("badge_portada"), sticker_png)

    generar_miniaturas_short_kids_916(imgs_916, short_data, output_dir)
    thumb_main = output_dir / "MINIATURA_SHORT.jpg"
    final_mp4 = output_dir / "SHORT.mp4"

    # Ejecutamos desde cwd=output_dir para que ass=subtitles_safe_zone.ass jamás falle por ':' de Windows
    fc_final = (
        f"[0:v]null[vbase];"
        f"[1:v]format=rgba,fade=t=in:st=0.05:d=0.22:alpha=1,fade=t=out:st=2.75:d=0.35:alpha=1[stk];"
        f"[vbase][stk]overlay=0:0:enable='between(t,0.05,3.15)',ass=subtitles_safe_zone.ass[vsub];"
        f"[2:v]scale={W}:{H},setsar=1,format=yuv420p[th];"
        f"[vsub][th]overlay=0:0:enable='between(t,0,0.04)',setsar=1,format=yuv420p[vout]"
    )
    tmp_short = output_dir / "_SHORT.tmp.mp4"
    MK._run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", "_raw_vert.mp4",
        "-loop", "1", "-t", "3.3", "-i", "_sticker_open.png",
        "-loop", "1", "-t", "0.06", "-i", "MINIATURA_SHORT.jpg",
        "-i", "master_audio.mp3",
        "-filter_complex", fc_final,
        "-map", "[vout]", "-map", "3:a",
        "-c:v", "libx264", "-preset", "faster", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-t", f"{total_video_dur:.2f}",
        "_SHORT.tmp.mp4",
    ], output_dir)
    D.safe_replace(tmp_short, final_mp4)

    raw_vert.unlink(missing_ok=True)
    sticker_png.unlink(missing_ok=True)

    short_data["duracion_final"] = round(total_video_dur, 1)
    D.wjson(sd_file, short_data)
    exportar_kit_youtube_short_kids(output_dir, short_data, total_video_dur)

    PLANNER.registrar_short_completado({
        "titulo": short_data["titulo"],
        "pilar": pilar,
        "categoria": categoria,
        "formato": short_data.get("formato", "auto"),
        "slug": output_dir.name,
        "duracion": round(total_video_dur, 1),
    })
    if log_cb:
        log_cb(f"🎉 ¡Short Infantil 9:16 LISTO! ({total_video_dur:.1f}s) → {output_dir.name}", 100)
    return final_mp4

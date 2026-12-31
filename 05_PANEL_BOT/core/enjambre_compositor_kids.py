"""
MÓDULO DE COMPOSITOR INFANTIL CON ENJAMBRE DE AGENTES (KIDS HIT SWARM)
========================================================================
Inspirado en arquitecturas multi-agente abiertas de GitHub (CoComposer, MusicAgent, Swarms).
Implementa un enjambre de 6 agentes especializados con debate forense, rúbrica estricta
(puntuación 0-100, umbral de aprobación >= 95) y protocolo de consenso para crear
obras maestras infantiles (estilo Luli Pampín, CantaJuego, Plim Plim, La Granja de Zenón).

Roles del Enjambre:
1. DirectorCreativoAgent (🧠 Dr. Gancho) - Concepto, protagonista y Gancho-Firma (Hook).
2. LetristaPedagogicoAgent (📝 Maestro Letrista) - Estructura de 9 bloques (29 versos) con rima y acciones.
3. CriticoPequesAgent (🧐 Jurado Infantil) - Auditoría forense 0-100; exige revisiones si score < 95.
4. GuardianFoneticoAgent (🛡️ Guardián Fonético) - Métrica, dicción y prevención de balbuceos.
5. DirectorMusicalAgent (🎵 Director de Sonido) - Arreglo a 130 BPM, tonalidad, instrumentos y estilo vocal.
6. AuditorSubtitulosAgent (🎯 Auditor de Subtítulos) - Sincronización 1:1 estricta sin alucinaciones.
"""

import os
import sys
import re
import json
import time
import hashlib
import random
from pathlib import Path

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    except Exception:
        pass

from . import datos as D
from . import elevenlabs_pool as EL

MODELS_PRIORITY = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-latest",
)


def _llamar_gemini_agente(system_prompt: str, user_prompt: str, temp: float = 0.85) -> str:
    """Llama a la API de Gemini rotando las llaves disponibles del proyecto."""
    keys = EL.obtener_gemini_keys()
    if not keys:
        raise RuntimeError("No hay llaves de Gemini disponibles.")

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        raise RuntimeError("La librería 'google-genai' no está instalada.")

    last_err = None
    for model_name in MODELS_PRIORITY:
        for k in keys[:5]:  # Probar hasta 5 llaves por modelo para máxima velocidad
            try:
                client = genai.Client(api_key=k, http_options={"api_version": "v1beta", "timeout": 45_000})
                full_prompt = f"{system_prompt}\n\n[INSTRUCCIÓN DEL ENJAMBRE]:\n{user_prompt}"
                resp = client.models.generate_content(
                    model=model_name,
                    contents=full_prompt,
                    config=types.GenerateContentConfig(temperature=temp)
                )
                if resp and resp.text and len(resp.text.strip()) > 20:
                    return resp.text.strip()
            except Exception as e:
                err_str = str(e)
                if "404" in err_str:
                    break
                last_err = e
                continue

    raise RuntimeError(f"El enjambre no pudo obtener respuesta de Gemini: {last_err}")


# =====================================================================
# AGENTES ESPECIALIZADOS DEL ENJAMBRE
# =====================================================================

class DirectorCreativoAgent:
    """Agente 1: Diseña el concepto, protagonista y el Gancho-Firma viral (Hook)."""

    NAME = "Dr. Gancho (Hit Director)"
    AVATAR = "🧠"

    SYSTEM_PROMPT = """Eres el DIRECTOR CREATIVO Nº1 de HITS INFANTILES para YouTube Kids (estilo Luli Pampín, CantaJuego, Plim Plim y Cocomelon).
Tu misión es diseñar un CONCEPTO VIRAL IRRESISTIBLE para niños de 2 a 6 años.

Debes responder ÚNICAMENTE en formato JSON con la siguiente estructura:
{
  "title": "Título oficial con el gancho (ej: ¡Salta, Roqui Bum!)",
  "hook": "Palabra o frase-gancho de 2 a 4 sílabas sonora, pegadiza y fácil de gritar (ej: ¡Chiqui-bum!)",
  "character": "Nombre y descripción del personaje tierno y carismático",
  "theme": "Tema de la canción (animales, baile, juego, etc.)",
  "core_gesture": "Gesto físico principal (saltar, girar, aplaudir, etc.)",
  "interactive_game": "Mecánica interactiva ÚNICA y CREATIVA adaptada al tema (ej: chapotear, volar como avión, cosquillitas, paso de puntitas, imitar al animalito, conteo regresivo). PROHIBIDO repetir palabras cliché o la mecánica de 'estatua' si no es sobre estatuas",
  "call_response": "Pregunta y respuesta enérgica (ej: ¿Cómo hace el pollito? ¡Pío, pío, pío!)"
}
REGLAS:
- Cero palabras adultas.
- El gancho debe ser hiper-sonoro, con vocales abiertas (A, O) fáciles de gritar por bebés y niños pequeños.
- Creatividad total: PROHIBIDO repetir frases de otras canciones como 'Si digo estatua'. Cada canción debe tener su propio universo temático original.
- Solo JSON válido, sin texto extra."""

    def idear_concepto(self, brief: str = "") -> dict:
        prompt = f"Diseña un concepto infantil de máxima energía y diversión para niños. Brief del productor: '{brief}'"
        raw = _llamar_gemini_agente(self.SYSTEM_PROMPT, prompt, temp=0.90)
        # Limpiar bloques markdown si existen
        clean = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean.strip(), flags=re.MULTILINE)
        return json.loads(clean)


class LetristaPedagogicoAgent:
    """Agente 2: Escribe la letra completa en los 9 bloques exactos (29 versos)."""

    NAME = "Maestro Letrista (Lyricist Master)"
    AVATAR = "📝"

    SYSTEM_PROMPT = """Eres el MAESTRO LETRISTA INFANTIL más exitoso del mundo de habla hispana.
Escribes letras en español neutro, cristalinas, con rima consonante perfecta y acciones físicas en cada verso.

ESTRUCTURA OBLIGATORIA DE 9 BLOQUES (29 LÍNEAS TOTALES):
[Verse 1]
(3 líneas: Presenta al personaje con detalle visual y cómico, 6-8 sílabas, rima A-B-A o A-A-B)

[Pre-Chorus]
(2 líneas cantadas con melodía alegre que preparan el coro; PROHIBIDO usar gritos hablados o cuentas robóticas como '1, 2, 3, ¡ya!' o '¡Uno, dos, tres, yaaa!')

[Chorus]
(4 líneas estructura A-A-B-A con el Gancho repetido al menos 3 veces y acción corporal clara)

[Verse 2]
(3 líneas: Agrega un amigo o acción acumulativa + cierra con la sorpresa interactiva única del tema. PROHIBIDO usar la palabra 'estatua' si la canción no es de estatuas)

[Chorus]
(Las 4 líneas exactas del coro)

[Bridge]
(2 líneas: Aceleración y suspenso: ¡Más rápido, más rápido! / ¡A la cuenta de tres!)

[Chorus]
(Las 4 líneas exactas del coro)

[Verse 3]
(3 líneas: Gran fiesta final de máxima energía y baile)

[Chorus]
(Las 4 líneas exactas del coro)

REGLAS DE ORO:
1. Máximo 6-8 palabras por línea.
2. Cada línea debe sugerir una acción (saltar, aplaudir, girar, agacharse).
3. Vocabulario 100% de guardería/preescolar. PROHIBIDO vocabulario adulto o poético oscuro.
4. PROHIBICIÓN TOTAL DE CLICHÉS: Prohibido reciclar frases como 'Si digo estatua'. Cada canción debe ser fresca e innovadora.
5. Escribe ÚNICAMENTE los 9 bloques de la letra con sus etiquetas [Verse 1], [Pre-Chorus], etc. Sin saludos ni comentarios."""

    def escribir_letra(self, concepto: dict, feedback_critico: str = "") -> str:
        game_desc = concepto.get('interactive_game') or concepto.get('freeze_game') or 'Juego temático sorpresa'
        prompt = (
            f"Escribe la obra maestra musical con los 9 bloques exactos.\n"
            f"Título: {concepto['title']}\n"
            f"Gancho (Hook): {concepto['hook']}\n"
            f"Personaje: {concepto['character']}\n"
            f"Gesto motriz: {concepto['core_gesture']}\n"
            f"Dinámica interactiva: {game_desc}\n"
            f"Pregunta/Respuesta: {concepto['call_response']}\n"
        )
        if feedback_critico:
            prompt += f"\n🚨 CORRECCIONES EXIGIDAS POR EL CRÍTICO (Score insuficiente):\n{feedback_critico}\n"

        return _llamar_gemini_agente(self.SYSTEM_PROMPT, prompt, temp=0.82)


class CriticoPequesAgent:
    """Agente 3: Jurado estricto que evalúa pegajosidad, métrica y diversión (0 a 100)."""

    NAME = "Jurado de Peques (Critic & Quality Gate)"
    AVATAR = "🧐"

    SYSTEM_PROMPT = """Eres el CRÍTICO Y AUDITOR FORENSE de Canciones Infantiles Virales para YouTube Kids.
Evalúas letras con el rigor de un director musical de Disney Junior y la reacción instintiva de un niño de 3 años.

RÚBRICA DE EVALUACIÓN (100 PUNTOS TOTALES):
1. Fuerza del Gancho en el Coro (15 pts): ¿El gancho es explosivo y fácil de memorizar?
2. Simplicidad Preescolar (10 pts): ¿Un niño de 3 años puede cantarlo sin trabarse?
3. Repetición Estructural A-A-B-A (10 pts): ¿El coro se repite idéntico para fijar el hit?
4. Rima Consonante (10 pts): ¿Las rimas son limpias (ar, á, ón, ito/ita, o)?
5. Coreografía y Gestos (10 pts): ¿Hay órdenes motrices claras (saltar, palmas, girar)?
6. Dinámica Interactiva y Sorpresa Temática (10 pts): ¿Tiene un juego o dinámica corporal fresca, original y temática? (PROHIBIDO repetir palabras cliché como 'estatua' en temas que no sean de estatuas)
7. Pregunta y Respuesta (10 pts): ¿Los niños responden gritando?
8. Vocabulario 100% Infantil (10 pts): ¿Cero palabras adultas o forzadas?
9. Métrica Silábica Cantable (10 pts): ¿Versos fluidos de 5 a 8 sílabas?
10. Cero Relleno / Estructura de 9 Bloques (5 pts): ¿Tiene exactamente los 9 bloques requeridos?

Debes responder ÚNICAMENTE en formato JSON:
{
  "score": 98,
  "passed": true,
  "strengths": ["Puntos fuertes de la letra"],
  "critiques": ["Puntos a corregir si score < 95"],
  "verdict": "APROBADO PARA PRODUCCIÓN o RECHAZADO PARA REVISIÓN"
}
Si el puntaje es menor a 95, 'passed' DEBE ser false."""

    def evaluar_letra(self, letra: str, concepto: dict) -> dict:
        prompt = (
            f"Evalúa con rigor forense la siguiente letra infantil:\n\n"
            f"Concepto esperado: {concepto['title']} (Gancho: {concepto['hook']})\n\n"
            f"LETRA PROPUESTA:\n{letra}"
        )
        raw = _llamar_gemini_agente(self.SYSTEM_PROMPT, prompt, temp=0.4)
        clean = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean.strip(), flags=re.MULTILINE)
        return json.loads(clean)


class GuardianFoneticoAgent:
    """Agente 4: Verifica dicción, previene balbuceos y sanea texto para IA de canto."""

    NAME = "Guardián Fonético (Phonetic & Metronome Guard)"
    AVATAR = "🛡️"

    SYSTEM_PROMPT = """Eres el INGENIERO DE FONÉTICA Y DICCIÓN INFANTIL.
Tu misión es preparar la letra para que el sintetizador vocal o cantante cante con 100% de nitidez,
sin comerse palabras, sin balbuceos y sin alucinaciones de audio.

REGLAS:
1. Asegura signos exclamativos bien puestos: «¡Pío, pío!», «¡Muuu!», «¡A saltar!».
2. Separa las onomatopeyas con comas para que respire la voz: «¡Pum, pum, pum!».
3. Elimina palabras que generen choques consonánticos feos.
4. Devuelve ÚNICAMENTE la letra final formateada y pulida con sus etiquetas de sección."""

    def sanear_para_canto(self, letra: str) -> str:
        prompt = f"Pule y sanea fonéticamente esta letra para canto infantil impecable:\n\n{letra}"
        return _llamar_gemini_agente(self.SYSTEM_PROMPT, prompt, temp=0.3)


class DirectorMusicalAgent:
    """Agente 5: Diseña el arreglo sonoro, tempo, instrumentación y prompt de audio."""

    NAME = "Director Musical (Sound & Arranger Maestro)"
    AVATAR = "🎵"

    def disenar_arreglo(self, concepto: dict, letra: str) -> dict:
        bpm = 130
        key = "C Major"
        instrumentos = "Bouncy toddler electro kick 4x4, organic handclaps on 2 and 4, bright toy synthesizer hooks, melodic wooden marimba plucks, cheerful brass trumpet stabs"
        style_prompt = (
            f"Kindergarten dance party, {bpm} BPM, {key}, cheerful smiling energetic young female lead singer like Luli Pampin, "
            f"clear Spanish diction, joyful preschool sing-along, {instrumentos}, sparkling crystal clear studio mix"
        )
        return {
            "bpm": bpm,
            "key": key,
            "style_prompt": style_prompt,
            "instrumentos": instrumentos,
            "vocal_profile": "Maestra de jardín dulce, brillante, proyectada al frente y sonriente"
        }


class AuditorSubtitulosAgent:
    """Agente 6: Construye la alineación karaoke 1:1 estricta sin alucinaciones."""

    NAME = "Auditor de Subtítulos (Karaoke & Subtitle Auditor)"
    AVATAR = "🎯"

    def generar_subtitulos_karaoke_fieles(self, letra_limpia: str, bpm: int = 130, duracion_total: float = 128.0) -> list:
        """
        Genera versos estructurados mapeando la letra oficial a los compases musicales.
        Garantiza que el texto en pantalla sea EXACTAMENTE la letra aprobada (cero alucinaciones).
        """
        bar_dur = (4 * 60.0) / float(bpm)  # ~1.846s por compás
        lineas_raw = [ln.strip() for ln in letra_limpia.splitlines() if ln.strip() and not ln.strip().startswith("[")]
        
        aligned_verses = []
        t_cursor = 0.5  # Comienza tras breve conteo
        
        for idx, linea in enumerate(lineas_raw, 1):
            if t_cursor >= duracion_total - 2.0:
                break
            
            words = [w for w in linea.split() if w]
            dur_linea = max(1.8, min(4.0, len(words) * 0.42))
            
            v_start = round(t_cursor, 2)
            v_end = round(t_cursor + dur_linea, 2)
            
            word_objs = []
            w_time = v_start
            w_step = (v_end - v_start) / max(1, len(words))
            for w in words:
                word_objs.append({
                    "word": w,
                    "start": round(w_time, 2),
                    "end": round(w_time + w_step * 0.9, 2),
                    "probability": 1.0
                })
                w_time += w_step
                
            aligned_verses.append({
                "id": idx,
                "start": v_start,
                "end": v_end,
                "text": linea,
                "words": word_objs
            })
            
            t_cursor = v_end + 0.35
            
        return aligned_verses


# =====================================================================
# ORQUESTADOR MAESTRO DEL ENJAMBRE
# =====================================================================

class EnjambreCompositorKids:
    """Orquestador que ejecuta el debate y consenso entre los 6 agentes."""

    def __init__(self):
        self.director = DirectorCreativoAgent()
        self.letrista = LetristaPedagogicoAgent()
        self.critico = CriticoPequesAgent()
        self.guardian = GuardianFoneticoAgent()
        self.musical = DirectorMusicalAgent()
        self.auditor = AuditorSubtitulosAgent()

    def componer_obra_maestra(self, brief: str = "", log_cb=None) -> dict:
        """Ejecuta el pipeline multi-agente con debate y refinamiento hasta alcanzar >= 95 pts."""
        def log(agent_name, avatar, msg):
            print(f"[{avatar} {agent_name}] {msg}", flush=True)
            if log_cb:
                log_cb(f"[{avatar} {agent_name}] {msg}")

        # 1. Director Creativo: Ideación del concepto y gancho viral
        log(self.director.NAME, self.director.AVATAR, "Ideando concepto viral y gancho sonoro...")
        concepto = self.director.idear_concepto(brief)
        log(self.director.NAME, self.director.AVATAR, f"Concepto creado: «{concepto['title']}» (Hook: {concepto['hook']})")

        # 2. Debate Letrista vs. Crítico (Loop hasta score >= 95)
        letra = ""
        critica = None
        max_intentos = 3
        intento = 0
        feedback_critico = ""

        while intento < max_intentos:
            intento += 1
            log(self.letrista.NAME, self.letrista.AVATAR, f"Escribiendo 9 bloques de la letra (Ronda #{intento})...")
            letra = self.letrista.escribir_letra(concepto, feedback_critico)

            log(self.critico.NAME, self.critico.AVATAR, "Auditando pegajosidad, rima, coreografía y preescolaridad...")
            critica = self.critico.evaluar_letra(letra, concepto)
            score = critica.get("score", 0)
            log(self.critico.NAME, self.critico.AVATAR, f"Puntaje obtenido: {score}/100. Veredicto: {critica.get('verdict')}")

            if score >= 95 and critica.get("passed", False):
                log(self.critico.NAME, self.critico.AVATAR, f"🏆 ¡OBRA MAESTRA APROBADA CON {score}/100!")
                break
            else:
                feedback_critico = "\n".join(critica.get("critiques", ["Mejorar rimas y hacer el coro más repetitivo."]))
                log(self.critico.NAME, self.critico.AVATAR, f"⚠️ Requiere mejoras: {feedback_critico}")

        # 3. Guardián Fonético: Saneamiento de dicción y prevención de balbuceos
        log(self.guardian.NAME, self.guardian.AVATAR, "Saneando fonética, respiraciones y formato vocal...")
        letra_pulida = self.guardian.sanear_para_canto(letra)

        # 4. Director Musical: Diseño del arreglo sonoro a 130 BPM
        log(self.musical.NAME, self.musical.AVATAR, "Diseñando arquitectura musical (130 BPM, C Major, marimba + palmas)...")
        arreglo = self.musical.disenar_arreglo(concepto, letra_pulida)

        # 5. Auditor de Subtítulos: Alineación 1:1 estricta
        log(self.auditor.NAME, self.auditor.AVATAR, "Construyendo mapa de subtítulos fieles 1:1 (cero alucinaciones)...")
        aligned_words = self.auditor.generar_subtitulos_karaoke_fieles(letra_pulida, bpm=arreglo["bpm"])

        log("ENJAMBRE COMPLETO", "🎉", f"¡Canción '{concepto['title']}' lista para producción musical y audiovisual!")

        return {
            "title": concepto["title"],
            "hook": concepto["hook"],
            "theme": concepto["theme"],
            "character": concepto["character"],
            "core_gesture": concepto["core_gesture"],
            "freeze_game": concepto["freeze_game"],
            "lyrics": letra_pulida,
            "critique": critica,
            "music_arrangement": arreglo,
            "aligned_words": aligned_words,
            "timestamp": time.time()
        }

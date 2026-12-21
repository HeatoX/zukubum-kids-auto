"""Guionista Pedagógico Infantil IA: combina la narrativa emocional de Bluey, los hábitos de Plim Plim,
la interacción directa de Pocoyó y las canciones alegres de La Granja de Zenón / CoComelon."""
import json, re, time, urllib.request
from . import datos as D, validador_kids

GEMINI_MODELS_CHAIN = (
    "gemini-2.5-flash",
    "gemini-3-flash-preview",
    "gemini-flash-latest",
)

_DANGLING_ES = {
    "al", "del", "el", "la", "los", "las", "un", "una", "de", "en", "a", "con",
    "por", "para", "sin", "que", "qué", "como", "cómo", "y", "e", "o", "pero",
    "porque", "mi", "tu", "su", "muy", "más",
}


_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U0001FB00-\U0001FFFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\u20E3\uFE0F\u200D]"
)


def pulir_texto_espanol(texto):
    """Pule redacción, quita emojis para TTS, suaviza pistas secas, balancea ¿? ¡! y evita frases cortadas."""
    t = _EMOJI_RE.sub("", str(texto or "")).strip()
    t = re.sub(r"\.{3,}", "…", t)
    t = re.sub(r"\s+", " ", t)
    # Suavizar pistas robóticas si el LLM escribió 'Pista 1: ...' o '¡Pista 1! ...'
    t = re.sub(r"^(?:¡?Pista\s+(?:1|uno|primera)[:\.\-!]?\s*)", "¡Primera pista! ", t, flags=re.IGNORECASE)
    t = re.sub(r"^(?:¡?Pista\s+(?:2|dos|segunda)[:\.\-!]?\s*)", "¿Ya sabes cuál es? ¡Aquí viene la pista dos! ", t, flags=re.IGNORECASE)
    t = re.sub(r"^(?:¡?Pista\s+(?:3|tres|tercera)[:\.\-!]?\s*)", "¡Y la última súper pista es! ", t, flags=re.IGNORECASE)
    t = re.sub(r"([!?]\s+)([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), t)
    # Eliminar palabras colgantes al final si la IA cortó una oración
    base = re.sub(r"[\s\,\;\:\-]+$", "", t)
    for _ in range(3):
        palabras = re.findall(r"[a-záéíóúñüA-ZÁÉÍÓÚÑÜ0-9]+", base)
        if not palabras or palabras[-1].lower() not in _DANGLING_ES:
            break
        partes = [s.strip() for s in re.split(r"(?<=[.!?])\s+", base) if s.strip()]
        if len(partes) > 1:
            partes.pop()
            base = " ".join(partes)
        else:
            ws = base.split()
            if len(ws) > 2:
                ws.pop()
                base = " ".join(ws)
            else:
                break
    t = re.sub(r"[\s\,\;\:\-]+$", "", base).strip()
    if not t:
        return "¡Qué divertido es aprender jugando juntos!"
    # Balancear signos finales
    if t.count("¿") > t.count("?") and t[-1] not in "?!":
        t += "?"
    elif t.count("¡") > t.count("!") and t[-1] not in "!?":
        t += "!"
    elif t[-1] not in ".!?…":
        t += "?" if "¿" in t and "?" not in t else "."
    t = re.sub(r"([!?…])\s+\.$", r"\1", t)
    return re.sub(r"\s+([,.!?;:])", r"\1", t)


def pulir_guion_kids(g):
    """Sanea estructura, ids secuenciales y ortografía española de todas las escenas."""
    if not isinstance(g, dict):
        return g
    planos = g.get("planos") or []
    pers = set(D.personajes().keys())
    for idx, s in enumerate(planos, 1):
        s["id"] = idx
        s["dur"] = round(max(3.6, min(8.5, float(s.get("dur") or 4.8))), 1)
        if s.get("tipo") not in D.TIPOS_PLANO:
            s["tipo"] = "INTERACTIVO" if "¿" in str((s.get("dlg") or {}).get("texto", "")) else "ALEGRE"
        s["chars"] = [c for c in (s.get("chars") or []) if c in pers and c != "narrador"]
        dlg = s.get("dlg") or {}
        if dlg.get("quien") not in pers:
            dlg["quien"] = "narrador"
        dlg["texto"] = pulir_texto_espanol(dlg.get("texto", ""))
        if not dlg.get("emocion"):
            if s["tipo"] == "CELEBRACION":
                dlg["emocion"] = "celebracion"
            elif "¿" in dlg["texto"]:
                dlg["emocion"] = "interactiva"
            else:
                dlg["emocion"] = "entusiasta"
        s["dlg"] = dlg
    g["planos"] = planos
    return g

ESQUEMA_KIDS = """{
  "episodio": N,
  "titulo": "Título alegre y claro",
  "formato": "cuento_valores|habitos_rutinas|aprende_jugando|aventura_musical",
  "estilo_visual": "3d_pixar|2d_bluey|claymation",
  "edad_objetivo": "2 a 6 años",
  "valor_principal": "Qué hábito, emoción o concepto aprende el niño hoy",
  "musica_prompt": "english cheerful kids music prompt (ukulele, marimba, xylophone, pizzicato strings, 108 BPM, sunny major key)",
  "cancion_letra": "SOLO si formato es aventura_musical: letra corta en español con [verse] y [chorus] súper pegadiza; vacío '' en otros formatos",
  "planos": [
    {
      "id": 1, "dur": 4.8,
      "tipo": "ALEGRE|DIVERTIDO|INTERACTIVO|TIERNO|EMOCION|CELEBRACION",
      "cam": "gentle sunny camera movement in english",
      "escena_es": "Descripción tierna y clara en ESPAÑOL de la acción alegre",
      "prompt": "bright cheerful visual scene in ENGLISH, NO character names, NO dark or scary elements, NO text inside prompt",
      "chars": ["lilo", "mimi", "toto", "pipa", "bubu"],
      "badge": "Etiqueta educativa corta opcional con emoji (ej. '🍎 ROJO', '1 · 2 · 3', '💛 COMPARTIR', '✨ GRACIAS')",
      "titulo_pantalla": "OPCIONAL solo en escena 1 y última escena",
      "subtitulo_pantalla": "OPCIONAL subtítulo en escena 1 y última escena",
      "sfx": "magia|boing|xilofono|risa|pop|aplausos|silbato|patito|perrito|gatito|tambor",
      "amb": "pajaritos|parque|agua",
      "dlg": {
        "quien": "narrador|lilo|mimi|toto|pipa|bubu",
        "emocion": "celebracion|euforica|entusiasta|curiosa|interactiva|dulce|feliz|divertida|tierna|sabio|dudoso",
        "texto": "Frase corta, cálida y musical en español impecable SIN emojis (8 a 16 palabras). Usa '? …' para dejar pausa real donde el niño responde."
      }
    }
  ]
}"""


def prompt_guionista_kids(n):
    e = D.episodio(n)
    univ = D.rjson(D.UNIVERSO / "personajes_kids.json")
    ped = D.pedagogia()
    fmt_key = e.get("formato", "cuento_valores")
    fmt_info = ped["formatos"].get(fmt_key, ped["formatos"]["cuento_valores"])
    estilo_key = e.get("estilo_visual") or D.config().get("estilo_default", "3d_pixar")

    pers_txt = "\n".join(
        f"- {c['id']}: {c['nombre']} ({c['especie']}) — {c['personalidad']}"
        for c in univ["personajes"]
    )

    regla_musical = (
        "- Como el formato es 'aventura_musical', incluye en 'cancion_letra' una canción infantil en español alegre y rimada ([verse] + [chorus]) sobre la enseñanza del episodio, y haz que los diálogos tengan ritmo musical y baile."
        if fmt_key == "aventura_musical"
        else "- Deja 'cancion_letra' vacío ('') y usa música instrumental alegre de acompañamiento."
    )

    return f"""Eres el director creativo y pedagogo principal de un canal infantil líder de YouTube Kids (inspirado en lo mejor de Bluey, Plim Plim, Pocoyó y CoComelon).
Escribe el guion completo del VIDEO INFANTIL #{int(n)}: "{e['titulo']}".
ENSEÑANZA Y AVENTURA: {e['trama']}
FORMATO PEDAGÓGICO: {fmt_key} — {fmt_info['objetivo']}
ESTILO VISUAL: {estilo_key}
EDAD OBJETIVO: {e.get('edad_objetivo', '2 a 6 años')}

PERSONAJES DISPONIBLES (usa SOLO estos ids en 'chars' y 'dlg.quien'; 'narrador' nunca va en 'chars'):
{pers_txt}

REGLAS DE ORO PARA ÉXITO EN YOUTUBE KIDS:
1. ESTRUCTURA Y RITMO IDEAL: Entre 16 y 20 escenas de 4.5 a 5.2 segundos (~85–110 s base, ~2 a 2.5 minutos hablados). Gancho alegre y colorido desde el segundo 0.
2. 100% HABLADO, CÁLIDO Y FLUIDO: TODAS las escenas (100%) deben tener 'dlg' con frases sencillas, tiernas, positivas y expresivas (SIN emojis en 'dlg.texto' y SIN fórmulas robóticas secas como 'Pista 1: ... Pista 2: ...'; usa conectores conversacionales cálidos).
3. INTERACCIÓN REAL CON OPCIONES HABLADAS Y CELEBRACIÓN: Incluye al menos 3 escenas de tipo 'INTERACTIVO' donde el 'narrador' o un personaje invite al niño a participar diciendo las opciones en voz alta (los niños pequeños aún no leen) y poniendo SIEMPRE '…' justo después del signo '?' para darle tiempo real de pensar antes de celebrar con euforia la respuesta (ej. «¿De qué color es la pelota: roja, azul o amarilla? … ¡Sííí, es amarilla! ¡Felicidades, qué bien lo hiciste!»).
4. BADGES VISUALES DE APRENDIZAJE: Pon un 'badge' corto y alegre (máx 16 caracteres con emoji, ej. '⭐ COMPARTIR', '1 · 2 · 3', '🪥 CEPILLAR') en al menos el 65% de las escenas para reforzar la asociación visual.
5. CERO MIEDO / 100% SEGURO: Todo ocurre en lugares luminosos, acogedores y seguros. Jamás uses violencia, insultos, oscuridad aterradora ni peligros. Los pequeños conflictos se resuelven con empatía, respiración, ayuda mutua y alegría.
6. SINCRONÍA LABIAL: Si en la escena habla un personaje en primer plano, pon en 'prompt' 'speaking happily with warm smile'; si habla 'narrador', pon en 'prompt' 'mouth closed, smiling expressively'.
{regla_musical}
Responde ÚNICAMENTE con JSON válido siguiendo este esquema:
{ESQUEMA_KIDS}"""


def _llm_gemini(prompt, cfg):
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['gemini_model']}:generateContent"
           f"?key={cfg['gemini_api_key']}")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.78, "responseMimeType": "application/json"}}
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=240) as r:
        out = json.loads(r.read().decode("utf-8"))
    return out["candidates"][0]["content"]["parts"][0]["text"]


def _llm_gratis(prompt):
    ultimo_err = None
    sys_msg = "Eres un guionista experto en series infantiles educativas (Bluey, Plim Plim, Pocoyó). Responde ÚNICAMENTE con JSON válido sin markdown."
    for intento, mod in enumerate(("openai", "openai-large", "mistral")):
        try:
            payload = {
                "model": mod,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}],
                "temperature": 0.72,
            }
            req = urllib.request.Request(
                "https://text.pollinations.ai/openai",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(req, timeout=240) as r:
                raw = json.loads(r.read().decode("utf-8"))
            txt = raw["choices"][0]["message"]["content"].strip()
            json.loads(D.extraer_json(txt))
            return txt
        except Exception as e:
            ultimo_err = e
            time.sleep(2 * (intento + 1))
    # Last resort: try once more with longer timeout
    for mod2 in ("openai", "mistral"):
        try:
            payload = {
                "model": mod2,
                "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}],
                "temperature": 0.7,
            }
            req = urllib.request.Request(
                "https://text.pollinations.ai/openai",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "KidsBot/2.0"},
            )
            with urllib.request.urlopen(req, timeout=300) as r:
                raw = json.loads(r.read().decode("utf-8"))
            txt = raw["choices"][0]["message"]["content"].strip()
            json.loads(D.extraer_json(txt))
            return txt
        except Exception:
            time.sleep(5)
    raise RuntimeError(f"IA de guion ocupada ({ultimo_err}). Reintenta en unos segundos.")


def llm(prompt):
    import os
    from . import elevenlabs_pool as EL
    cfg = D.config()
    modelos = ["gemini-flash-latest", "gemini-flash-lite-latest"]
    keys = []
    for ek in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"):
        v = (os.environ.get(ek) or "").strip()
        if v and v not in keys:
            keys.append(v)
    for k in (EL.obtener_gemini_keys() or []):
        ks = (k or "").strip()
        if ks and ks not in keys:
            keys.append(ks)
    last_err = None
    for round_idx in range(3):
        for mod in modelos:
            for gkey in keys:
                try:
                    return _llm_gemini(prompt, {**cfg, "gemini_model": mod, "gemini_api_key": gkey})
                except Exception as e:
                    last_err = e
                    if "404" in str(e):
                        break
                    continue
        if round_idx < 2:
            time.sleep(15 * (round_idx + 1))
    raise RuntimeError(f"Gemini Kids agotado tras 3 rondas: {last_err}")


def generar_guion(n):
    p_base = prompt_guionista_kids(n)
    raw_obj = pulir_guion_kids(json.loads(D.extraer_json(llm(p_base))))
    g = D.guardar_guion(n, raw_obj)
    v = validador_kids.validar(n)
    if not v["ok"]:
        corr = (f"{p_base}\n\nCORRIGE OBLIGATORIAMENTE ESTOS ERRORES: {'; '.join(v['errores'])}\n"
                f"Devuelve SOLO el JSON completo corregido:\n{json.dumps(g, ensure_ascii=False)}")
        raw_corr = pulir_guion_kids(json.loads(D.extraer_json(llm(corr))))
        g = D.guardar_guion(n, raw_corr)
        validador_kids.validar(n)
    return g

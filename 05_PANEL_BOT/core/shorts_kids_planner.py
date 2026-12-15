"""Planificador Semanal (7 Días), Catálogo Pedagógico Anti-Repetición y Cola Secuencial 1 a 1 de Shorts Infantiles 9:16.
Inspirado en la arquitectura de Monopolio Cero y adaptado 100% a YouTube Kids (COPPA)."""
import json, random, re, threading, time, unicodedata
from datetime import datetime
from pathlib import Path
from . import datos as D, cerebro_kids

SHORTS_SALIDA_DIR = D.SALIDA / "SHORTS_LISTOS_YOUTUBE_KIDS"
HISTORIAL_SHORTS = D.UNIVERSO / "shorts_kids_history.json"
TEMAS_IA_CACHE = D.UNIVERSO / "shorts_kids_ia_topics.json"

PILARES_SHORTS = [
    ("Lunes",     "numeros_contar",      "🔢 Contar Jugando"),
    ("Martes",    "colores_formas",      "🎨 Colores y Frutas"),
    ("Miércoles", "animales_sonidos",    "🐾 Animales y Sonidos"),
    ("Jueves",    "valores_corazon",     "💛 Valores y Amistad"),
    ("Viernes",   "habitos_superheroes", "🪥 Hábitos Superhéroes"),
    ("Sábado",    "calma_emociones",     "🎈 Calma y Emociones"),
    ("Domingo",   "mini_canciones",      "🎵 Mini-Canción y Rima"),
]

CATALOGO_SHORTS_KIDS = [
    # 1. Números y Contar
    {"titulo": "¡Contemos 5 Ranitas Saltarinas en el Charco!", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "¿Cuántas ranitas verdes van a saltar al agua? ¡Cuenta conmigo!"},
    {"titulo": "3, 2, 1… ¡Despega el Cohete de Colores de Lilo!", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "¡Ayuda a Lilo a contar hacia atrás para lanzar su cohete!"},
    {"titulo": "¿Cuántas Manzanas Rojas Lleva Toto en su Canasta?", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "¡Se cayeron las manzanas! ¿Las contamos juntos del 1 al 4?"},
    {"titulo": "Las 3 Estrellitas Dormilonas del Abuelo Bubú", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "Mira el cielo mágico… ¿cuántas estrellitas brillan hoy?"},
    {"titulo": "1, 2, 3, 4 y 5 Globos Gigantes en el Parque", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "¡Pop! ¡Vamos a contar los globos antes de que vuelen alto!"},
    {"titulo": "¿Dónde Hay Más? El Juego de los Bloques de Mimí", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "¿Cuál torre tiene más bloques: la azul o la amarilla?"},

    # 2. Colores y Formas
    {"titulo": "¡Encuentra las 3 Frutas de Color ROJO Brillante!", "pilar": "colores_formas", "formato": "adivinanza", "categoria": "🎨 Colores y Frutas", "gancho": "¿Ves cuál de estas frutas es roja como un camión de bomberos?"},
    {"titulo": "Magia de Pintura: ¿Qué Pasa si Mezclas Azul y Amarillo?", "pilar": "colores_formas", "formato": "adivinanza", "categoria": "🎨 Colores y Frutas", "gancho": "Mimí mezcla dos colores mágicos… ¡adivina qué color aparece!"},
    {"titulo": "El Tesoro AMARILLO Escondido en el Jardín Soleado", "pilar": "colores_formas", "formato": "adivinanza", "categoria": "🎨 Colores y Frutas", "gancho": "Brilla como el sol… ¿puedes señalar todo lo que es amarillo?"},
    {"titulo": "Círculo, Cuadrado y Triángulo: ¡La Casita de Bloques!", "pilar": "colores_formas", "formato": "adivinanza", "categoria": "🎨 Colores y Frutas", "gancho": "¿Qué forma tiene la rueda del tren y el techo de la casita?"},
    {"titulo": "El Desfile del Arcoíris: 4 Colores Felices con Pipa", "pilar": "colores_formas", "formato": "mini_cuento", "categoria": "🎨 Colores y Frutas", "gancho": "Después de la lluvia suave salió un arcoíris gigante, ¡mira!"},
    {"titulo": "¿De Qué Color Es la Pelota Perdida de Toto?", "pilar": "colores_formas", "formato": "adivinanza", "categoria": "🎨 Colores y Frutas", "gancho": "¡Pista mágica: es del mismo color que el cielo soleado!"},

    # 3. Animales y Sonidos
    {"titulo": "¿Quién Hace CUAC CUAC Detrás del Arbusto Florido?", "pilar": "animales_sonidos", "formato": "adivinanza", "categoria": "🐾 Animales y Sonidos", "gancho": "¡Escucha bien este sonido! ¿Sabes quién se esconde ahí?"},
    {"titulo": "Adivina los 3 Animalitos Amigables por su Voz", "pilar": "animales_sonidos", "formato": "adivinanza", "categoria": "🐾 Animales y Sonidos", "gancho": "Uno dice Guau, otro dice Miau… ¿y el tercero quién será?"},
    {"titulo": "¿Quién Salta Así con Orejas Largas y Suaves?", "pilar": "animales_sonidos", "formato": "adivinanza", "categoria": "🐾 Animales y Sonidos", "gancho": "¡Boing, boing! Le encantan las zanahorias naranjas… ¿quién es?"},
    {"titulo": "Los Amigos del Bosque: ¿Dónde Vive Cada Animalito?", "pilar": "animales_sonidos", "formato": "sabias_que", "categoria": "🐾 Animales y Sonidos", "gancho": "El pajarito en el nido, el pececito en el agua… ¿y el búho?"},
    {"titulo": "Grande como Elefante, Pequeñito como Hormiguita", "pilar": "animales_sonidos", "formato": "sabias_que", "categoria": "🐾 Animales y Sonidos", "gancho": "¡Jugamos a los opuestos gigantes y chiquititos con animales!"},
    {"titulo": "El Perrito Juguetón y el Gatito Dormilón", "pilar": "animales_sonidos", "formato": "sabias_que", "categoria": "🐾 Animales y Sonidos", "gancho": "¿Cómo saluda el perrito feliz cuando mueve su colita?"},

    # 4. Valores y Amistad
    {"titulo": "Las 2 Palabras Mágicas: ¡Por Favor y Gracias!", "pilar": "valores_corazon", "formato": "mini_cuento", "categoria": "💛 Valores y Amistad", "gancho": "Abuelo Bubú tiene una llave mágica hecha de dos palabras dulces."},
    {"titulo": "Cuando Comparto mi Juguete, ¡Jugamos el Doble de Feliz!", "pilar": "valores_corazon", "formato": "mini_cuento", "categoria": "💛 Valores y Amistad", "gancho": "Solo hay un balón en el parque… ¿qué harán Lilo y Toto?"},
    {"titulo": "Esperar Mi Turno en el Tobogán con una Sonrisa", "pilar": "valores_corazon", "formato": "mini_cuento", "categoria": "💛 Valores y Amistad", "gancho": "Uno por uno todos bajamos seguros y contentos por el tobogán."},
    {"titulo": "Ayudar a un Amigo que Se Tropezó en la Pradera", "pilar": "valores_corazon", "formato": "mini_cuento", "categoria": "💛 Valores y Amistad", "gancho": "A Pipa se le cayeron sus pinturas… ¡mira cómo ayuda la pandilla!"},
    {"titulo": "Decir «Lo Siento» y Dar un Abrazo Cura el Corazón", "pilar": "valores_corazon", "formato": "mini_cuento", "categoria": "💛 Valores y Amistad", "gancho": "Lilo derribó sin querer la torre de Mimí… ¿cómo lo arreglamos?"},
    {"titulo": "Todos Somos Especiales y Diferentes en la Pandilla", "pilar": "valores_corazon", "formato": "mini_cuento", "categoria": "💛 Valores y Amistad", "gancho": "Uno corre rápido, otra pinta lindo y otro toca música alegre."},

    # 5. Hábitos Superhéroes
    {"titulo": "¡Misión Cepillo Mágico! Dientes Brillantes Arriba y Abajo", "pilar": "habitos_superheroes", "formato": "mini_cuento", "categoria": "🪥 Hábitos Superhéroes", "gancho": "Chaca-chaca arriba y en circulitos… ¡dientes súper brillantes!"},
    {"titulo": "Burbujas Felices: ¡A Lavarse las Manitas Antes de Comer!", "pilar": "habitos_superheroes", "formato": "mini_cuento", "categoria": "🪥 Hábitos Superhéroes", "gancho": "Agua tibia, jabón con espuma y adiós a la tierra del parque."},
    {"titulo": "El Reto Rápido de Guardar los Juguetes en su Caja", "pilar": "habitos_superheroes", "formato": "mini_cuento", "categoria": "🪥 Hábitos Superhéroes", "gancho": "¿Podemos guardar todos los bloques antes de que suene la campana?"},
    {"titulo": "Frutas y Verduras de Colores para Tener Súper Energía", "pilar": "habitos_superheroes", "formato": "mini_cuento", "categoria": "🪥 Hábitos Superhéroes", "gancho": "Naranja zanahoria, verde brócoli y roja fresa… ¡qué rico!"},
    {"titulo": "Beber Agüita Fresca Después de Correr y Jugar", "pilar": "habitos_superheroes", "formato": "mini_cuento", "categoria": "🪥 Hábitos Superhéroes", "gancho": "Glup, glup… ¡el agua cristalina recarga nuestras energías!"},
    {"titulo": "Bostezo Dulce: Mi Rutina Tranquila para Ir a Dormir", "pilar": "habitos_superheroes", "formato": "mini_cuento", "categoria": "🪥 Hábitos Superhéroes", "gancho": "Pijama suave, cuento cortito y dulces sueños bajo la luna."},

    # 6. Calma y Emociones
    {"titulo": "El Truco del Globo Mágico Cuando Me Siento Enojado", "pilar": "calma_emociones", "formato": "emociones", "categoria": "🎈 Calma y Emociones", "gancho": "Inhala grande como un globo… y sopla despacio como una pluma."},
    {"titulo": "¿Qué Carita Pongo Hoy? Alegría, Sorpresa y Calma", "pilar": "calma_emociones", "formato": "emociones", "categoria": "🎈 Calma y Emociones", "gancho": "¿Puedes hacer una cara de sorpresa gigante junto con Lilo?"},
    {"titulo": "Si No Me Sale a la Primera, ¡Respiro y Lo Intento Otra Vez!", "pilar": "calma_emociones", "formato": "emociones", "categoria": "🎈 Calma y Emociones", "gancho": "La torre se cayó, pero Toto sabe el secreto para no rendirse."},
    {"titulo": "La Linterna de Estrellas: La Sombra Es Solo Mi Amiga", "pilar": "calma_emociones", "formato": "emociones", "categoria": "🎈 Calma y Emociones", "gancho": "Con luz cálida descubrimos figuras divertidas con las manos."},
    {"titulo": "El Abrazo de Tortuga para Volver a Sentir Calma", "pilar": "calma_emociones", "formato": "emociones", "categoria": "🎈 Calma y Emociones", "gancho": "Abrázate suavecito y cuenta hasta tres con el Abuelo Bubú."},
    {"titulo": "Cuando Extraño a Mamá o Papá, Guardo un Beso en el Bolsillo", "pilar": "calma_emociones", "formato": "emociones", "categoria": "🎈 Calma y Emociones", "gancho": "Un corazón invisible que nos acompaña todo el día en el cole."},

    # 7. Mini-Canciones y Rimas
    {"titulo": "¡Salta, Gira y Aplaude al Ritmo de Pipa la Patita!", "pilar": "mini_canciones", "formato": "mini_cancion", "categoria": "🎵 Mini-Canción y Rima", "gancho": "¡Dos saltitos arriba, una vuelta y tres aplausos alegres!"},
    {"titulo": "Rima del Solcito: ¡Buenos Días, Qué Lindo Es Hoy!", "pilar": "mini_canciones", "formato": "mini_cancion", "categoria": "🎵 Mini-Canción y Rima", "gancho": "Sol, solecito, caliéntame un poquito hoy y toda la semana."},
    {"titulo": "Cabeza, Hombros, Pancita y Pies con Lilo y Mimí", "pilar": "mini_canciones", "formato": "mini_cancion", "categoria": "🎵 Mini-Canción y Rima", "gancho": "¿Qué tan rápido puedes tocar tu nariz y tus orejitas?"},
    {"titulo": "El Tren Musical de las Vocales: A · E · I · O · U", "pilar": "mini_canciones", "formato": "mini_cancion", "categoria": "🎵 Mini-Canción y Rima", "gancho": "¡Chu-chú! Sube al vagón de las cinco letras cantarinas."},
    {"titulo": "Cinco Patitos Salieron a Nadar por el Arroyo Azul", "pilar": "mini_canciones", "formato": "mini_cancion", "categoria": "🎵 Mini-Canción y Rima", "gancho": "Mamá pata llama Cuac-Cuac y todos vuelven nadando felices."},
    {"titulo": "Las Manitas Sube y Baja como Mariposas de Colores", "pilar": "mini_canciones", "formato": "mini_cancion", "categoria": "🎵 Mini-Canción y Rima", "gancho": "Mueve los deditos al ritmo del xilófono mágico de Toto."},
]


def _norm(s):
    s = "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def slug_short(titulo):
    s = "".join(c for c in unicodedata.normalize("NFD", str(titulo or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:38] or "short-kids"


def obtener_usados():
    usados = set()
    hist = D.rjson(HISTORIAL_SHORTS, []) or []
    for it in hist:
        usados.add(_norm(it.get("titulo", "")))
        usados.add(_norm(it.get("slug", "")))
        if it.get("titulo"):
            usados.add(_norm(slug_short(it["titulo"])))
    if SHORTS_SALIDA_DIR.exists():
        for folder in SHORTS_SALIDA_DIR.iterdir():
            if folder.is_dir() and (folder / "SHORT.mp4").exists():
                usados.add(_norm(folder.name))
                m_sl = re.sub(r"^\d{4}-\d{2}-\d{2}_short_kids_", "", folder.name)
                m_sl = re.sub(r"_\d{6}$", "", m_sl)
                usados.add(_norm(m_sl))
                sd = D.rjson(folder / "short_data.json", {}) or {}
                if sd.get("titulo"):
                    usados.add(_norm(sd["titulo"]))
                    usados.add(_norm(slug_short(sd["titulo"])))
    usados.discard("")
    return usados


def registrar_short_completado(item):
    hist = D.rjson(HISTORIAL_SHORTS, []) or []
    hist.append({**item, "fecha": datetime.now().isoformat(timespec="seconds")})
    D.wjson(HISTORIAL_SHORTS, hist[-250:])


def _catalogo_completo():
    extra = D.rjson(TEMAS_IA_CACHE, []) or []
    vistos = set()
    todos = []
    for it in list(extra) + list(CATALOGO_SHORTS_KIDS):
        k = _norm(it.get("titulo"))
        if k and k not in vistos:
            vistos.add(k)
            todos.append(it)
    return todos


def _es_usado(titulo, usados):
    return _norm(titulo) in usados or _norm(slug_short(titulo)) in usados


def obtener_ideas_shorts(pilar="todos", limite=12):
    todos = _catalogo_completo()
    usados = obtener_usados()
    if pilar and pilar not in ("todos", "all", ""):
        pool = [t for t in todos if t.get("pilar") == pilar] or todos
    else:
        pool = todos
    frescos = [t for t in pool if not _es_usado(t["titulo"], usados)]
    candidatos = frescos if frescos else pool
    return random.sample(candidatos, min(limite, len(candidatos)))


def generar_nuevas_ideas_ia(cantidad=8):
    prompt = f"""Eres el director pedagógico de un canal líder de YouTube Kids (estilo Bluey, Plim Plim, Pocoyó y Granja de Zenón).
Inventa {int(cantidad)} ideas NUEVAS, alegres, interactivas y 100% seguras para YouTube Shorts infantiles (duración 35-48s, niños de 3 a 8 años).
Usa los personajes Lilo (zorrito), Mimí (conejita), Toto (osito), Pipa (patita) o Abuelo Bubú (búho).
Distribúyelas entre estos pilares exactos: numeros_contar, colores_formas, animales_sonidos, valores_corazon, habitos_superheroes, calma_emociones, mini_canciones.
Formatos válidos: adivinanza, reto_numeros, mini_cuento, sabias_que, mini_cancion, juego_movimiento, emociones, chiste_risas.
Responde ÚNICAMENTE con JSON válido:
{{"ideas": [{{"titulo": "...", "pilar": "numeros_contar", "formato": "reto_numeros", "categoria": "🔢 Contar Jugando", "gancho": "Pregunta o sorpresa inicial..."}}]}}"""
    raw = json.loads(D.extraer_json(cerebro_kids.llm(prompt)))
    nuevas = raw.get("ideas", [])
    mapa_cat = {p[1]: p[2] for p in PILARES_SHORTS}
    formatos_validos = {"mini_cuento", "reto_numeros", "adivinanza", "sabias_que", "mini_cancion", "chiste_risas", "juego_movimiento", "emociones"}
    limpias = []
    for it in nuevas:
        if it.get("titulo"):
            p = it.get("pilar") if it.get("pilar") in mapa_cat else "valores_corazon"
            fmt = it.get("formato") if it.get("formato") in formatos_validos else "auto"
            limpias.append({
                "titulo": str(it["titulo"]).strip(),
                "pilar": p,
                "formato": fmt,
                "categoria": mapa_cat[p],
                "gancho": str(it.get("gancho") or "¡Mira qué sorpresa tan divertida para aprender jugando!").strip(),
                "es_ia": True,
            })
    prev = D.rjson(TEMAS_IA_CACHE, []) or []
    D.wjson(TEMAS_IA_CACHE, (limpias + prev)[:60])
    return limpias


def generar_plan_semanal():
    todos = _catalogo_completo()
    usados = obtener_usados()
    elegidos_hoy = set()
    plan = []
    for idx, (dia, pilar_id, cat_lbl) in enumerate(PILARES_SHORTS, 1):
        cands = [t for t in todos if t.get("pilar") == pilar_id and not _es_usado(t["titulo"], usados) and _norm(t["titulo"]) not in elegidos_hoy]
        if not cands:
            cands = [t for t in todos if t.get("pilar") == pilar_id and _norm(t["titulo"]) not in elegidos_hoy] or todos
        sel = random.choice(cands)
        elegidos_hoy.add(_norm(sel["titulo"]))
        plan.append({
            "day_index": idx,
            "dia": dia,
            "pilar": pilar_id,
            "formato": sel.get("formato", "auto"),
            "categoria": cat_lbl,
            "titulo": sel["titulo"],
            "gancho": sel.get("gancho", ""),
            "estado": "pendiente",
        })
    return plan


def alternativa_dia(day_index, excluir_titulos=None):
    excluir = {_norm(x) for x in (excluir_titulos or [])} | obtener_usados()
    idx = max(0, min(len(PILARES_SHORTS) - 1, int(day_index) - 1))
    dia, pilar_id, cat_lbl = PILARES_SHORTS[idx]
    todos = _catalogo_completo()
    cands = [t for t in todos if t.get("pilar") == pilar_id and not _es_usado(t["titulo"], excluir)]
    if not cands:
        cands = [t for t in todos if _norm(t["titulo"]) not in {_norm(x) for x in (excluir_titulos or [])}] or todos
    sel = random.choice(cands)
    return {
        "day_index": int(day_index),
        "dia": dia,
        "pilar": pilar_id,
        "formato": sel.get("formato", "auto"),
        "categoria": cat_lbl,
        "titulo": sel["titulo"],
        "gancho": sel.get("gancho", ""),
        "estado": "pendiente",
    }


def _safe_mtime(p: Path) -> float:
    try:
        mp4 = p / "SHORT.mp4"
        return mp4.stat().st_mtime if mp4.exists() else p.stat().st_mtime
    except OSError:
        return 0.0


def listar_shorts_listos():
    SHORTS_SALIDA_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    carpetas = sorted(list(SHORTS_SALIDA_DIR.iterdir()), key=_safe_mtime, reverse=True)
    for folder in carpetas:
        mp4 = folder / "SHORT.mp4"
        try:
            if not (folder.is_dir() and mp4.exists() and mp4.stat().st_size > 15000):
                continue
            ts = int(mp4.stat().st_mtime)
        except OSError:
            continue
        sd = D.rjson(folder / "short_data.json", {}) or {}
        thumb = folder / "MINIATURA_SHORT.jpg"
        ficha = D.rtext(folder / "FICHA_YOUTUBE_SHORTS_KIDS_COPIAR.txt")
        slug_enc = folder.name
        thumbs_extra = [
            f"/media/SHORTS_LISTOS_YOUTUBE_KIDS/{slug_enc}/{fn}?t={ts}"
            for fn in ("MINIATURA_A.jpg", "MINIATURA_B_SIN_TEXTO.jpg", "MINIATURA_C.jpg")
            if (folder / fn).exists()
        ]
        items.append({
            "slug": folder.name,
            "titulo": sd.get("titulo") or folder.name,
            "categoria": sd.get("categoria") or "🌈 Short Educativo",
            "formato": sd.get("formato") or "auto",
            "estilo_visual": sd.get("estilo_visual") or "3d_pixar",
            "duracion": sd.get("duracion_final") or 45.0,
            "video_url": f"/media/SHORTS_LISTOS_YOUTUBE_KIDS/{slug_enc}/SHORT.mp4?t={ts}",
            "thumb_url": f"/media/SHORTS_LISTOS_YOUTUBE_KIDS/{slug_enc}/MINIATURA_SHORT.jpg?t={ts}" if thumb.exists() else None,
            "thumbs_ab": thumbs_extra,
            "ficha_txt": ficha,
            "carpeta": str(folder),
        })
    return items


class GestorColaShortsKids:
    """Cola secuencial 1 a 1 para producir 1 Short individual o el Lote Semanal de 7 Shorts Infantiles."""

    def __init__(self):
        self._lock = threading.Lock()
        self.activo = False
        self.reset()

    def reset(self):
        with self._lock:
            if self.activo:
                raise RuntimeError("No puedes reiniciar el monitor mientras se está produciendo un Short. Detén la cola primero.")
            self.activo = False
            self.cancelado = False
            self.terminado = False
            self.pct = 0
            self.encabezado = "Listo para crear Shorts infantiles"
            self.logs = []
            self.t0 = 0.0
            self.plan = []
            self.ultimo_slug = ""

    def log(self, msg, pct=None):
        with self._lock:
            ln = f"[{time.strftime('%H:%M:%S')}] {msg}"
            if not self.logs or self.logs[-1] != ln:
                self.logs.append(ln)
                self.logs = self.logs[-45:]
            if pct is not None:
                self.pct = max(1, min(100, int(pct)))

    def cancelar(self):
        with self._lock:
            if self.activo:
                self.cancelado = True
                self.logs.append(f"[{time.strftime('%H:%M:%S')}] ⏹ Deteniendo cola al finalizar el paso actual…")
                return True
            return False

    def estado(self):
        with self._lock:
            seg = int(time.time() - self.t0) if (self.activo and self.t0) else 0
            return {
                "activo": self.activo,
                "terminado": self.terminado,
                "pct": self.pct,
                "encabezado": self.encabezado,
                "segundos": seg,
                "logs": list(self.logs[-20:]),
                "plan": list(self.plan),
                "ultimo_slug": self.ultimo_slug,
            }

    def iniciar_individual(self, titulo, pilar="valores_corazon", estilo_visual="3d_pixar", modo="wan_ia", personaje_voz="auto", formato="auto"):
        item = {
            "day_index": 1,
            "dia": "Individual",
            "pilar": pilar,
            "categoria": dict((p[1], p[2]) for p in PILARES_SHORTS).get(pilar, "🌈 Short Infantil"),
            "titulo": titulo,
            "formato": formato,
            "estado": "pendiente",
        }
        return self.iniciar_lote([item], estilo_visual=estilo_visual, modo=modo, personaje_voz=personaje_voz, formato=formato)

    def iniciar_lote(self, plan, estilo_visual="3d_pixar", modo="wan_ia", personaje_voz="auto", target_day_index=None, formato="auto"):
        from . import progreso as P, musica_kids_engine as MKE
        busy, motivo = P.estudio_ocupado(None, MKE.KIDS_MUSIC_MANAGER)
        if busy:
            raise RuntimeError(motivo)
        items = [dict(x) for x in plan if target_day_index is None or int(x.get("day_index", 0)) == int(target_day_index)]
        if not items:
            raise ValueError("No hay Shorts seleccionados para producir.")

        with self._lock:
            if self.activo:
                raise RuntimeError("Ya hay una producción de Shorts infantiles ejecutándose.")
            self.activo = True
            self.cancelado = False
            self.terminado = False
            self.pct = 2
            self.t0 = time.time()
            self.logs = []
            self.plan = [dict(x) for x in plan]
            self.encabezado = f"Preparando {len(items)} Short(s) Infantil(es) 9:16…"

        hilo = threading.Thread(
            target=self._worker,
            args=(items, estilo_visual, modo, personaje_voz, formato),
            daemon=True,
        )
        hilo.start()
        return {"iniciado": True, "cantidad": len(items)}

    def _worker(self, items, estilo_visual, modo, personaje_voz, formato="auto"):
        from . import shorts_kids_engine as ENGINE
        total = len(items)
        completados, errores = 0, 0
        ultimo_err = ""
        try:
            for idx, it in enumerate(items, 1):
                if self.cancelado:
                    break
                tit = it["titulo"]
                with self._lock:
                    for p_it in self.plan:
                        if p_it.get("day_index") == it.get("day_index"):
                            p_it["estado"] = "produciendo"
                    self.encabezado = f"📱 Short Infantil {idx} de {total}: «{tit[:46]}»"

                hoy = datetime.now().strftime("%Y-%m-%d")
                folder_slug = f"{hoy}_short_kids_{slug_short(tit)}"
                out_dir = SHORTS_SALIDA_DIR / folder_slug
                if (out_dir / "SHORT.mp4").exists():
                    folder_slug = f"{folder_slug}_{datetime.now().strftime('%H%M%S')}"
                    out_dir = SHORTS_SALIDA_DIR / folder_slug

                def _cb(msg, sub_pct=None):
                    if sub_pct is not None:
                        global_pct = int(((idx - 1) * 100 + sub_pct) / total)
                        self.log(msg, global_pct)
                    else:
                        self.log(msg)

                try:
                    fmt_item = formato if (formato and formato != "auto") else (it.get("formato") or "auto")
                    ENGINE.producir_short_kids_independiente(
                        titulo_tema=tit,
                        output_dir=out_dir,
                        pilar=it.get("pilar", "valores_corazon"),
                        categoria=it.get("categoria", "🌈 Short Educativo"),
                        estilo_visual=estilo_visual,
                        modo=modo,
                        personaje_voz=personaje_voz,
                        log_cb=_cb,
                        check_cancel=lambda: self.cancelado,
                        formato=fmt_item,
                    )
                    completados += 1
                    with self._lock:
                        self.ultimo_slug = folder_slug
                        for p_it in self.plan:
                            if p_it.get("day_index") == it.get("day_index"):
                                p_it["estado"] = "listo"
                                p_it["slug"] = folder_slug
                except Exception as item_err:
                    errores += 1
                    ultimo_err = str(item_err)
                    self.log(f"⚠️ Error en «{tit[:36]}»: {item_err}")
                    with self._lock:
                        for p_it in self.plan:
                            if p_it.get("day_index") == it.get("day_index"):
                                p_it["estado"] = "cancelado" if self.cancelado else "error"
                    if self.cancelado or total == 1:
                        break

            with self._lock:
                self.activo = False
                self.terminado = (completados > 0 and not self.cancelado)
                if completados == total and not self.cancelado:
                    self.pct = 100
                    self.encabezado = f"🎉 ¡{completados} Short(s) Infantil(es) 9:16 listos en SHORTS_LISTOS_YOUTUBE_KIDS!"
                elif self.cancelado:
                    self.encabezado = "⏹ Cola detenida por el usuario."
                elif completados > 0:
                    self.pct = 100
                    self.encabezado = f"✅ {completados}/{total} Shorts listos ({errores} con error: {ultimo_err[:60]})"
                else:
                    self.encabezado = f"⚠️ Pausado: {ultimo_err}"
        except Exception as e:
            self.log(f"⚠️ Error crítico en cola de Shorts: {e}")
            with self._lock:
                self.activo = False
                self.encabezado = f"⚠️ Pausado: {e}"


KIDS_WEEKLY_MANAGER = GestorColaShortsKids()

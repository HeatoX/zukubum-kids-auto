"""Compositor Maestro IA y Cancionero Infantil Viral v3.0 (Show Musical Junior Express / La Pandilla de Drilo):

- Arquitectura Unificada de Hit Infantil Viral (29 versos cantados en 9 bloques para >= 2m 15s sin rellenos):

  [Verse 1] (3) + [Pre-Chorus] (2) + [Chorus] (4 con repetición rítmica, acción física y onomatopeya) +

  [Verse 2] (3 con coreografía corporal y juego sorpresa: ¡estatua!, cámara lenta o cosquillas) +

  [Chorus] (4 idénticas) + [Bridge] (2 mágicas/luminosas) + [Chorus] (4 idénticas) +

  [Verse 3] (3 de baile final) + [Chorus] (4 de gran cierre).

- 6 Modos de Juego y Diversión Infantil (Estatua Congelada, Tortuga vs. Cohete, Sonidos Locos,

  Cosquillas y Risa, Magia y Superpoderes, Sorpresa Automática).

- Evaluador de Diversión y Pegajosidad Infantil (Score 0-100: gancho coral, onomatopeyas, coreografía,

  vocabulario 100% preescolar sin palabras acartonadas y métrica cantable).

- 16 Canciones Infantiles Originales 100% pulidas + Compositor y Mejorador Gemini IA."""

import hashlib, json, random, re

from pathlib import Path

from . import datos as D, elevenlabs_pool as EL, cerebro_kids as CK



CANCIONERO_FILE = D.UNIVERSO / "cancionero_kids.json"

HISTORIAL_CANCIONES_FILE = D.UNIVERSO / "canciones_kids_history.json"

CANCIONES_SALIDA_DIR = D.VIDEOS_PARA_SUBIR



def cargar_historial_canciones() -> list:

    """Cerebro persistente: Carga el registro inmutable de todas las canciones producidas o descartadas."""

    return D.rjson(HISTORIAL_CANCIONES_FILE, []) or []



def registrar_en_historial(cid: str, title: str, theme: str, folder_name: str = "", status: str = "completado_oficial"):

    """Registra una canción en el historial inmutable para que nunca se repita."""

    import time

    hist = cargar_historial_canciones()

    norm_t = _norm_simple(title)

    for item in hist:

        if _norm_simple(item.get("titulo", "")) == norm_t or item.get("id") == cid:

            item["estado"] = status

            item["fecha"] = time.strftime("%Y-%m-%dT%H:%M:%S")

            if folder_name:

                item["lanzamiento"] = folder_name

            D.wjson(HISTORIAL_CANCIONES_FILE, hist)

            return item

    new_item = {

        "id": cid,

        "titulo": title,

        "tema": theme,

        "lanzamiento": folder_name,

        "estado": status,

        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S")

    }

    hist.append(new_item)

    D.wjson(HISTORIAL_CANCIONES_FILE, hist)

    return new_item



def esta_en_historial_o_producida(title: str) -> bool:

    """Verifica contra el cerebro si una canción ya fue creada o propuesta en el pasado."""

    norm_t = _norm_simple(title)

    for item in cargar_historial_canciones():

        if _norm_simple(item.get("titulo", "")) == norm_t:

            return True

    return False



ESTILOS_MUSICALES_KIDS = {
    "fiesta_plim_plim": {
        "id": "fiesta_plim_plim",
        "nombre": "🎪 Fiesta Infantil Plim Plim — Ritmo Alegre, Palmas y Xilófono (140 BPM)",
        "bpm": 140,
        "key": "C Major",
        "color_hex": "0xFFDE59",
        "accent_ass": "&H0059DEFF&",
        "instrumentos": "Bombo alegre infantil a tierra, palmas en 2 y 4, xilófono de madera saltarín, marimba, ukelele acústico, trompetitas de circo y coro de niños",
        "style_prompt": (
            "Toddler dance action nursery rhyme, lively cheerful preschool sing-along song, cancion infantil tradicional super alegre y ritmica estilo Plim Plim y Cantajuego, 140 BPM, C Major, "
            "bouncy acoustic drums with energetic kids handclaps on 2 and 4, bright brass trumpet fanfare like El Payaso Plim Plim, "
            "playful wooden xylophone melody, bouncy bassline, warm acoustic ukulele strumming, slide whistle cartoon sound effects, "
            "sweet charismatic smiling youthful Spanish female teacher lead singer and enthusiastic kids choir singing together in joyful unison, "
            "immediate vocal singing hook from beat 1, instant singing entry with zero long instrumental intro, pure happiness and preschool dance energy, zero adult pop, zero electronic synth"
        ),
    },
    "ronda_luli": {
        "id": "ronda_luli",
        "nombre": "🌸 Baile de Juegos y Coreografía — Voz Femenina Dulce y Alegre (Estilo Luli Pampín / Cantajuego · 132 BPM)",
        "bpm": 132,
        "key": "C Major",
        "color_hex": "0xFFDE59",
        "accent_ass": "&H0059DEFF&",
        "instrumentos": "Acordeón alegre, xilófono saltarín, glockenspiel, ukelele brillante, pandereta, bombo alegre y coro de niños",
        "style_prompt": (
            "preschool action dance nursery rhyme, cancion infantil alegre y bailable para niños pequeños estilo Luli Pampin y Cantajuego, "
            "bright expressive smiling young female kindergarten teacher lead vocal, joyful children choir backing vocals, "
            "crystal clear Spanish pronunciation, 132 BPM, C Major, upbeat acoustic drums with crisp handclaps on 2 and 4, bouncy wooden xylophone, sparkling glockenspiel bells, cheerful accordion, "
            "bouncy bassline, bright acoustic ukulele strumming, tambourine, slide whistle, immediate singing from beat 1, zero long intro, zero adult pop"
        ),
    },
    "granja_zenon": {
        "id": "granja_zenon",
        "nombre": "🐮 Fiesta de Animalitos de la Granja — Canción Infantil con Acordeón (Estilo Reino Infantil · 130 BPM)",
        "bpm": 130,
        "key": "G Major",
        "color_hex": "0xFFD147",
        "accent_ass": "&H0047D1FF&",
        "instrumentos": "Acordeón campesino alegre, trompetita de fiesta, xilófono, bajo saltarín, ukelele, cencerro, pandereta y coro infantil",
        "style_prompt": (
            "festive preschool animal nursery rhyme song, toddler animal dance-along, cancion infantil tradicional muy alegre de animalitos, "
            "bright energetic young female teacher lead vocal, enthusiastic children choir call-and-response shouts, "
            "crystal clear Spanish pronunciation, 130 BPM, G Major, driving upbeat acoustic drum groove with handclaps, cheerful accordion melody, brass fanfare stabs, bouncy bassline, bright acoustic guitar and ukulele, "
            "wooden xylophone, cowbell, tambourine and joyful kids claps, immediate vocal start from second 0, zero adult pop"
        ),
    },
    "vitamina_kids": {
        "id": "vitamina_kids",
        "nombre": "☀️ Ronda Infantil del Jardín — Marimba y Campanitas (Estilo Preescolar Luminoso · 130 BPM)",
        "bpm": 130,
        "key": "D Major",
        "color_hex": "0xFFE066",
        "accent_ass": "&H0066E0FF&",
        "instrumentos": "Marimba de madera, glockenspiel mágico, bombo alegre, ukelele acústico, bongós y palmas infantiles",
        "style_prompt": (
            "sunny cheerful preschool nursery rhyme, cancion infantil luminosa y ritmica para aprender y jugar, "
            "smiling energetic young female lead vocal, happy children choir harmonies and cheers, "
            "crystal clear Spanish pronunciation, 130 BPM, D Major, punchy acoustic drums with kids claps, wooden marimba hook, glockenspiel bells, bright rhythmic ukulele, "
            "bouncy bass, bongo, tambourine and rhythmic kids handclaps, immediate singing entry from beat 1, zero long intro, zero adult pop"
        ),
    },
    "baile_energia": {
        "id": "baile_energia",
        "nombre": "🐸 Super Baile de Acciones y Saltos — Juegos de Movimiento (Estilo Plim Plim / Luli Pampín · 140 BPM)",
        "bpm": 140,
        "key": "C Major",
        "color_hex": "0x47E5BC",
        "accent_ass": "&H00BCE547&",
        "instrumentos": "Batería acústica infantil alegre, trompetas de circo, marimba de madera, ukelele saltarín, palmas y coro de niños",
        "style_prompt": (
            "Toddler exercise action dance nursery rhyme, 140 BPM, C Major, cheerful smiling energetic young female lead singer like Luli Pampin, "
            "crystal clear Spanish diction, joyful preschool sing-along, bouncy acoustic kick drum with loud organic handclaps on 2 and 4, "
            "wooden marimba and xylophone melodies, cheerful brass trumpet stabs, slide whistle cartoon sound effects, immediate vocal hook from second 0, zero adult pop, zero electronic synth"
        ),
    },
    "rock_escolar": {
        "id": "rock_escolar",
        "nombre": "🎸 Circo Alegre y Desfile Infantil — Trompetas y Xilófono Rápido (Estilo Show Infantil · 134 BPM)",
        "bpm": 134,
        "key": "E Major",
        "color_hex": "0xFF758F",
        "accent_ass": "&H008F75FF&",
        "instrumentos": "Batería rápida de fiesta, trompetita de circo, xilófono, ukelele acústico alegre, bajo saltarín y palmas",
        "style_prompt": (
            "fast joyful kids circus nursery rhyme song, playful cartoon brass and wooden xylophone dance hit, cancion infantil tradicional muy divertida y rapida, "
            "bright expressive energetic young female singer, joyful kids choir backing vocals, "
            "crystal clear Spanish pronunciation, 134 BPM, E Major, upbeat driving drums with clapping, cheerful brass trumpet fanfare, bouncy xylophone, playful acoustic ukulele, walking bouncy bass, "
            "tambourine and enthusiastic kids handclaps, immediate vocal singing hook from beat 1, zero adult pop"
        ),
    },
    "cuna_estrellita": {
        "id": "cuna_estrellita",
        "nombre": "🌙 Nana Infantil de Cajita Musical — Voz Femenina Angelical (Hora de Dormir · 78 BPM)",
        "bpm": 78,
        "key": "F Major",
        "color_hex": "0xA8D8FF",
        "accent_ass": "&H00FFD8A8&",
        "instrumentos": "Cajita musical (celesta/glockenspiel), flauta dulce de madera, arpa suave y guitarra de nylon",
        "style_prompt": (
            "traditional children's lullaby, gentle nursery rhyme, nana infantil de cuna, "
            "tender angelic young female voice singing softly and clearly in crisp Latin Spanish, "
            "no male vocals, 78 BPM, F Major, sparkling celesta music-box chimes, glockenspiel, "
            "soft wooden flute, gentle fingerpicked nylon harp-guitar, cozy fairytale bedtime warmth"
        ),
    },
}



MODOS_DIVERSION_KIDS = {

    "aceleron_plim_plim": {

        "id": "aceleron_plim_plim",

        "nombre": "🚀 ¡Más Rápido! Fiesta, Palmas y Acelerón (Estilo Plim Plim)",

        "instruccion": (

            "Usa versos cortos, rítmicos y explosivos con gritos alegres ('¡Un, dos, tres, YA!', '¡Eh, eh!', '¡Manos arriba!'), "

            "invita a aplaudir fuerte al compás y en el [Bridge] anuncia '¡Ahora más rápido, vamos a saltar!' para un gran cierre de fiesta."

        ),

    },

    "auto": {

        "id": "auto",

        "nombre": "🎲 Fiesta Interactiva Automática (Juegos, Palmas y Sorpresa)",

        "instruccion": (

            "Combina ritmo rápido y alegre estilo Plim Plim con llamadas a aplaudir ('¡Un, dos, tres!'), un juego interactivo súper divertido en el [Verse 2] "

            "(estatua congelada, girar dando saltitos o mover la pancita) y muchas onomatopeyas pegadizas en el [Chorus]."

        ),

    },

    "estatua_congelada": {

        "id": "estatua_congelada",

        "nombre": "🗿 Juego de la Estatua Congelada (Bailar rápido y congelarse en pose cómica)",

        "instruccion": (

            "En el [Verse 2] incluye el juego rítmico de saltar al frente, girar con alegría y decir "

            "'¡Si digo estatua nadie se puede mover!' para que los niños se queden congelados en una pose cómica antes de volver a explotar en el coro."

        ),

    },

    "camara_lenta_rapida": {

        "id": "camara_lenta_rapida",

        "nombre": "🐢⚡ Tortuga Lenta vs. Cohete Turbo (Cambio de velocidad divertido)",

        "instruccion": (

            "En el [Verse 2] juega con el contraste cómico de dar un pasito suave como tortuguita "

            "y enseguida despegar rapidísimo como un cohete espacial diciendo '¡Zuum, zuum, a volar!'."

        ),

    },

    "imitacion_animales": {

        "id": "imitacion_animales",

        "nombre": "🐸🐮 Festival de Sonidos Locos y Pasos de Animales",

        "instruccion": (

            "Llena el [Chorus] y las estrofas de sonidos onomatopéyicos súper expresivos y rítmicos (¡croac, croac!, ¡cuac, cuac!, "

            "¡pío, pío!, ¡muuu!, ¡roar!) e invita a saltar e imitar a los animalitos sin parar."

        ),

    },

    "cosquillas_risa": {

        "id": "cosquillas_risa",

        "nombre": "🤭🎉 Pancita, Cosquillas y Ataque de Risa (¡Ja, ja, ja!)",

        "instruccion": (

            "Incluye una coreografía rápida y muy cómica de tocarse la cabeza, los hombros, mover la pancita y hacer cosquillas "

            "terminando con carcajadas cantadas al ritmo ('¡Ja, ja, ja, qué risa me da!')."

        ),

    },

    "magia_superpoder": {

        "id": "magia_superpoder",

        "nombre": "✨🦸‍♂️ Magia, Chispas y Superpoderes del Jardín",

        "instruccion": (

            "Convierte la enseñanza o rutina de la canción en un superpoder mágico lleno de brillos, saltos altos, "

            "estrellas doradas y palabras mágicas cantadas con muchísima emoción."

        ),

    },

}



VARIACIONES_ARREGLO_KIDS = [
    {"key": "C Major", "bpm_delta": 0, "intro": "immediate vocal singing from beat 1, cheerful brass fanfare and wooden marimba with bouncy kick drum and kids handclaps, zero long instrumental intro"},
    {"key": "C Major", "bpm_delta": +2, "intro": "instant singing entry on second 0 with wooden xylophone hook, acoustic ukulele, and happy children cheering, zero long instrumental intro"},
    {"key": "D Major", "bpm_delta": 0, "intro": "instant vocal entry from beat 1, wooden marimba, cheerful accordion, bouncy bassline and rhythmic handclaps, zero long intro"},
    {"key": "C Major", "bpm_delta": +1, "intro": "bright circus Plim Plim style fanfare with immediate spoken vocal hook, glockenspiel, handclaps and cheerful singing from beat 1"},
    {"key": "D Major", "bpm_delta": +1, "intro": "playful slide whistle and xylophone launching straight into immediate singing on beat 1 with kids claps"},
    {"key": "C Major", "bpm_delta": 0, "intro": "lively upbeat kids band with immediate vocal entry, acoustic ukulele, brass stabs, tambourine and bouncy rhythm"},
]



CHISPAS_MUSICALES_KIDS = [

    ("fiesta_plim_plim", "¡Un, Dos, Tres, Fiesta con Plim y Zuku!", "Zuku el Dinobebé con sombrero de colores y silbato mágico arma una fiesta súper rápida de palmas, saltos y vueltas diciendo ¡eh, eh, yupi!"),

    ("fiesta_plim_plim", "Chu-Chu-Uá del Trencito Bailarín", "Toda la pandilla forma un trencito veloz con pasos locos de manos arriba, pulgares afuera, dar una vueltita y saltar diciendo ¡chu-chu-uá!"),

    ("fiesta_plim_plim", "Si Tienes Muchas Ganas de Aplaudir ¡Clap, Clap!", "Juego musical explosivo de aplaudir dos veces, zapatear fuerte, reír a carcajadas y gritar ¡sí, sí! todos juntos en el jardín"),

    ("baile_energia", "El Baile del Sapito Saltarín", "Un sapito verde con botas rojas en la laguna soleada que enseña a saltar, dar una vueltita, aplaudir y quedarse congelado como estatua"),

    ("ronda_luli", "Cepilla, Cepilla con Bumba", "Bumba la Elefantita se hace una barba cómica de espuma brillante y enseña a cepillarse los dientes arriba y abajo diciendo ¡chiqui, chiqui!"),

    ("granja_zenon", "La Orquesta Loca de la Granja", "Los animalitos del Isla Melodía arman una fiesta donde la vaca toca el ukelele, el pollito la marimba y el pato el tambor"),

    ("vitamina_kids", "El Trencito Chu-Chú de Compartir", "Zuku el Dinobebé invita a todos sus amigos a formar una fila de trencito diciendo ¡chu-chuuu! para compartir los juguetes con alegría"),

    ("fiesta_plim_plim", "Uno, Dos y Tres, ¡Brinca Otra Vez!", "Contar del uno al diez saltando rapidito sobre charquitos arcoíris con botas amarillas y congelándose en el diez"),

    ("vitamina_kids", "Las Llaves Mágicas: Por Favor y Gracias", "El abuelo Tortu enseña dos palabras mágicas que hacen ¡tilín, tilín! y abren cofres de estrellas, abrazos y sonrisas"),

    ("baile_energia", "El Desfile Loco de las Vocales", "Las cinco vocales A, E, I, O, U salen de la mochila para bailar una coreografía cómica con brazos de avión y trompa de elefante"),

    ("rock_escolar", "El Ska-Rock del Dino Bailarín", "Un dinosaurio T-Rex bebé con gafas de estrella que toca la trompetita y el ukelele a toda velocidad haciendo saltar a toda la selva diciendo ¡roar, roar!"),

    ("vitamina_kids", "La Fiesta Ñam-Ñam de las Frutas", "Lula con gorro de chef prepara un baile de frutas arcoíris con manzana roja, plátano amarillo y fresa dulce que dan superpoder para saltar"),

    ("fiesta_plim_plim", "¡Turbo Equipo a Guardar y Ordenar!", "Convertir la hora de recoger los juguetes en una carrera musical súper rápida y alegre donde los bloques saltan a su caja azul"),

    ("vitamina_kids", "Huelo una Florcita y Soplo la Velita", "Kiki el Monito enseña su juego alegre para sentirse genial oliendo una florcita mágica y soplando burbujas doradas"),

    ("granja_zenon", "El Chapuzón Cuac-Cuac de Lula", "Lula la Koala con flotador y gafas de sol salta al arroyito, sacude las plumitas diciendo ¡cuac, cuac! y explota burbujas de colores"),

    ("rock_escolar", "El Fiesta-Plash de las Manitas", "Lavarse las manos haciendo guantes gigantes de espuma y aplaudiendo burbujas saltarinas al ritmo rápido del tambor"),

    ("ronda_luli", "Pinta, Pinta el Mundo de Colores", "Bumba abre su mochila de crayones mágicos para pintar bailando un sol amarillo, un mar azul y un sapito verde"),

    ("baile_energia", "¡Baila, Gira y Estatua de Verdad!", "El juego musical definitivo de caminar como cangrejito, saltar como conejito y quedarse quietos en una pose graciosa"),

    ("cuna_estrellita", "Nana Dulce de la Estrellita de Algodón", "Una estrellita suave de algodón baja del cielo nocturno para arropar a los animalitos del bosque entre nubes tibias"),

    ("baile_energia", "El Baile del Cangrejito Patas Locas", "Un cangrejito rojo con sombrero de fiesta que camina rapidito, toca las maracas con sus pinzas diciendo ¡clac, clac! y juega a las cosquillas"),

    ("granja_zenon", "El Monito Tito y su Banana Maraca", "Un monito travieso que usa una banana amarilla como micrófono y maraca, salta en un pie y hace bailar a todos los niños"),

]



# Palabras acartonadas o impropias para preescolar que el compositor jamás debe usar

PALABRAS_RARAS_PROHIBIDAS = {

    "desparpajo", "quijada", "aquietita", "grisacea", "grisácea", "abedul",

    "trigal", "robledal", "anaquel", "carmesi", "carmesí", "nostalgia",

    "melancolia", "melancolía", "incertidumbre", "efimero", "efímero",

}



ONOMATOPEYAS_KIDS = (

    "croac", "cuac", "pio", "pío", "muuu", "roar", "chu-chu", "chuchu", "chu-chú",

    "chiqui", "ñam", "nam", "plash", "splash", "boing", "ja, ja", "jaja",

    "achis", "achís", "glu", "tilin", "tilín", "pom", "bip", "clac",

    "shhh", "fuuu", "plop", "guau", "miau", "bum", "clap", "bzz", "yupi",

    "eh, eh", "epa", "zuum", "zum", "pum", "taca",

)



ACCIONES_BAILE_KIDS = (

    "salta", "saltarin", "baila", "bailar", "brinca", "brincar", "gira",

    "vueltita", "palmadas", "aplaudir", "aplaude", "manos", "manitas", "rodillas",

    "pancita", "pies", "pasito", "estatua", "mover", "sonreir", "sonrisita",

    "colita", "orejas", "hombros", "cabeza", "deditos", "cielo", "estrella",

    "botas", "zapatear", "chapotear", "cepilla", "frota", "arriba", "rapido", "rápido", "fiesta",

)





# ═════════════════════════════════════════════════════════════════════════════

# CANCIONERO INFANTIL OFICIAL (16 ÉXITOS CON ESTRUCTURA UNIFICADA DE 29 VERSOS)

# ═════════════════════════════════════════════════════════════════════════════

CANON_SONGBOOK_KIDS = [

    {

        "id": "song_001",

        "title": "El Baile del Sapito Saltarín",

        "theme": "Coordinación motora, alegría y ritmo saltando con el sapito de botas rojas, dando palmadas y chapoteando en la laguna",

        "estilo_musical": "baile_energia",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "lilo",

        "bpm": 135,

        "key": "B Major",

        "lyrics": """[Verse 1]

En la laguna brilla el sol temprano

Sale un sapito saludando con la mano

Se pone botas rojas para zapatear



[Pre-Chorus]

Prepara las rodillas que vamos a brincar

Con el sapito verde vamos a bailar



[Chorus]

¡Salta, salta, como el sapito saltarín!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Croac, croac, qué divertido es compartir!



[Verse 2]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Salta, salta, como el sapito saltarín!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Croac, croac, qué divertido es compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con nuestro sapito la tarde es más bella



[Chorus]

¡Salta, salta, como el sapito saltarín!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Croac, croac, qué divertido es compartir!



[Verse 3]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Salta, salta, como el sapito saltarín!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Croac, croac, qué divertido es compartir!"""

    },

    {

        "id": "song_002",

        "title": "Cepilla, Cepilla con Bumba",

        "theme": "Rutina divertida para cepillarse los dientes arriba y abajo con espuma brillante y sonreír frente al espejo",

        "estilo_musical": "ronda_luli",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "mimi",

        "bpm": 122,

        "key": "D Major",

        "lyrics": """[Verse 1]

Bumba la Elefantita frente al espejo está

Con su cepillo azul que pronto brillará

Se pone una barbita de espuma de limón



[Pre-Chorus]

Prepara la boquita con mucha ilusión

Que los dientecitos quieren su chapuzón



[Chorus]

¡Chiqui, chiqui, cepilla hoy con Bumba!

De arriba hacia abajo brillando por aquí

Dos palmadas fuertes y a sonreír

¡Plash, plash, qué divertido es relucir!



[Verse 2]

Un pasito al frente limpiando la muelita

Otro hacia atrás con una sonrisita

Con mucha espuma tus dientes van a brillar



[Chorus]

¡Chiqui, chiqui, cepilla hoy con Bumba!

De arriba hacia abajo brillando por aquí

Dos palmadas fuertes y a sonreír

¡Plash, plash, qué divertido es relucir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con dientes limpitos la risa es más bella



[Chorus]

¡Chiqui, chiqui, cepilla hoy con Bumba!

De arriba hacia abajo brillando por aquí

Dos palmadas fuertes y a sonreír

¡Plash, plash, qué divertido es relucir!



[Verse 3]

Un pasito al frente limpiando la muelita

Otro hacia atrás con una sonrisita

Con mucha espuma tus dientes van a brillar



[Chorus]

¡Chiqui, chiqui, cepilla hoy con Bumba!

De arriba hacia abajo brillando por aquí

Dos palmadas fuertes y a sonreír

¡Plash, plash, qué divertido es relucir!"""

    },

    {

        "id": "song_003",

        "title": "La Orquesta Loca de la Granja",

        "theme": "Los animalitos del valle tocan marimba, ukelele y tambor enseñando sus sonidos onomatopéyicos",

        "estilo_musical": "granja_zenon",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "toto",

        "bpm": 125,

        "key": "G Major",

        "lyrics": """[Verse 1]

En el granero verde brilla el sol temprano

Sale el pollito saludando con la mano

La vaca con sombrero se pone a zapatear



[Pre-Chorus]

Prepara las orejas que vamos a escuchar

Con toda la pandilla vamos a tocar



[Chorus]

¡Pío, pío, canta el pollito saltarín!

Muuu hace la vaca bailando en el jardín

Dos palmadas fuertes y a sonreír

¡Cuac, cuac, qué divertido es compartir!



[Verse 2]

Un pasito al frente tocando la marimba

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Pío, pío, canta el pollito saltarín!

Muuu hace la vaca bailando en el jardín

Dos palmadas fuertes y a sonreír

¡Cuac, cuac, qué divertido es compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con nuestra granjita la tarde es más bella



[Chorus]

¡Pío, pío, canta el pollito saltarín!

Muuu hace la vaca bailando en el jardín

Dos palmadas fuertes y a sonreír

¡Cuac, cuac, qué divertido es compartir!



[Verse 3]

Un pasito al frente tocando la marimba

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Pío, pío, canta el pollito saltarín!

Muuu hace la vaca bailando en el jardín

Dos palmadas fuertes y a sonreír

¡Cuac, cuac, qué divertido es compartir!"""

    },

    {

        "id": "song_004",

        "title": "El Trencito Chu-Chú de Compartir",

        "theme": "Canción luminosa sobre formar un trencito de amigos y la alegría de compartir los juguetes",

        "estilo_musical": "vitamina_kids",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "lilo",

        "bpm": 124,

        "key": "C Major",

        "lyrics": """[Verse 1]

Por la pradera verde brilla el sol temprano

Zuku trae un trencito saludando con la mano

Bumba pone vagones de rojo y de color



[Pre-Chorus]

Prepara los piecitos que suena el silbador

Subimos al trencito llenos de ilusión



[Chorus]

¡Chu-chú, chu-chú, qué lindo es compartir!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Un turno para ti y otro para mí!



[Verse 2]

Un pasito al frente moviendo la pancita

Otro hacia atrás en nuestra filita

Si frena el trencito nadie se puede mover



[Chorus]

¡Chu-chú, chu-chú, qué lindo es compartir!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Un turno para ti y otro para mí!



[Bridge]

Manos hacia el cielo tocando una estrella

Jugando entre amigos la tarde es más bella



[Chorus]

¡Chu-chú, chu-chú, qué lindo es compartir!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Un turno para ti y otro para mí!



[Verse 3]

Un pasito al frente moviendo la pancita

Otro hacia atrás en nuestra filita

Si frena el trencito nadie se puede mover



[Chorus]

¡Chu-chú, chu-chú, qué lindo es compartir!

Dando una vueltita por todo el jardín

Dos palmadas fuertes y a sonreír

¡Un turno para ti y otro para mí!"""

    },

    {

        "id": "song_005",

        "title": "Uno, Dos y Tres, ¡Brinca Otra Vez!",

        "theme": "Canción interactiva para aprender a contar del 1 al 10 con los deditos y saltando charquitos",

        "estilo_musical": "ronda_luli",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "mimi",

        "bpm": 125,

        "key": "G Major",

        "lyrics": """[Verse 1]

En el jardín florido brilla el sol temprano

Diez deditos listos saludan con la mano

Se ponen botas rojas para zapatear



[Pre-Chorus]

Prepara las rodillas que vamos a contar

Sobre los charquitos vamos a brincar



[Chorus]

¡Salta, salta, uno, dos y tres!

Cuatro, cinco y seis brincando con los pies

Siete, ocho y nueve vamos a sonreír

¡Ja, ja, ja, al diez nos ponemos a aplaudir!



[Verse 2]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Salta, salta, uno, dos y tres!

Cuatro, cinco y seis brincando con los pies

Siete, ocho y nueve vamos a sonreír

¡Ja, ja, ja, al diez nos ponemos a aplaudir!



[Bridge]

Manos hacia el cielo tocando una estrella

Contando juntitos la tarde es más bella



[Chorus]

¡Salta, salta, uno, dos y tres!

Cuatro, cinco y seis brincando con los pies

Siete, ocho y nueve vamos a sonreír

¡Ja, ja, ja, al diez nos ponemos a aplaudir!



[Verse 3]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Salta, salta, uno, dos y tres!

Cuatro, cinco y seis brincando con los pies

Siete, ocho y nueve vamos a sonreír

¡Ja, ja, ja, al diez nos ponemos a aplaudir!"""

    },

    {

        "id": "song_006",

        "title": "Por Favor y Muchas Gracias",

        "theme": "Canción cálida sobre la cortesía, la empatía y las palabras mágicas que abren corazones",

        "estilo_musical": "vitamina_kids",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "bubu",

        "bpm": 120,

        "key": "D Major",

        "lyrics": """[Verse 1]

El abuelo Tortu sale muy temprano

Con dos llaves de oro saludando con la mano

Brillan como el sol y saben a pastel



[Pre-Chorus]

Prepara tu sonrisa para el amigo fiel

Que las palabras mágicas suenan súper bien



[Chorus]

¡Por favor y gracias, palabras de luz!

Dando una vueltita las cantas hoy tú

Dos palmadas fuertes y a sonreír

¡Tilín, tilín, qué bonito es compartir!



[Verse 2]

Un pasito al frente pidiendo con amor

Otro hacia atrás diciendo por favor

Diciendo gracias late más fuerte el corazón



[Chorus]

¡Por favor y gracias, palabras de luz!

Dando una vueltita las cantas hoy tú

Dos palmadas fuertes y a sonreír

¡Tilín, tilín, qué bonito es compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con buenos modales la tarde es más bella



[Chorus]

¡Por favor y gracias, palabras de luz!

Dando una vueltita las cantas hoy tú

Dos palmadas fuertes y a sonreír

¡Tilín, tilín, qué bonito es compartir!



[Verse 3]

Un pasito al frente pidiendo con amor

Otro hacia atrás diciendo por favor

Diciendo gracias late más fuerte el corazón



[Chorus]

¡Por favor y gracias, palabras de luz!

Dando una vueltita las cantas hoy tú

Dos palmadas fuertes y a sonreír

¡Tilín, tilín, qué bonito es compartir!"""

    },

    {

        "id": "song_007",

        "title": "Las Vocales Salen a Bailar",

        "theme": "Canción rítmica para aprender las 5 vocales A-E-I-O-U con gestos cómicos y coreografía",

        "estilo_musical": "baile_energia",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "lilo",

        "bpm": 126,

        "key": "C Major",

        "lyrics": """[Verse 1]

Se abrió la mochila cuando salió el sol

Cinco letras lindas saltan al salón

La A abre los brazos como un gran avión



[Pre-Chorus]

Prepara las rodillas con mucha emoción

Que las cinco vocales bailan su canción



[Chorus]

¡Baila, baila, A, E, I, O, U!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, la O y la U te hacen reír!



[Verse 2]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Baila, baila, A, E, I, O, U!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, la O y la U te hacen reír!



[Bridge]

Manos hacia el cielo tocando una estrella

Cantando las letras la tarde es más bella



[Chorus]

¡Baila, baila, A, E, I, O, U!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, la O y la U te hacen reír!



[Verse 3]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Baila, baila, A, E, I, O, U!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, la O y la U te hacen reír!"""

    },

    {

        "id": "song_008",

        "title": "El Dinosaurio del Ukelele",

        "theme": "Comedia musical infantil sobre un T-Rex de bracitos cortos que toca el ukelele con sus amigos",

        "estilo_musical": "rock_escolar",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "toto",

        "bpm": 128,

        "key": "E Major",

        "lyrics": """[Verse 1]

Dino tiene brazos cortitos de verdad

Sale saludando por toda la ciudad

Se pone botas rojas y lentes de color



[Pre-Chorus]

Prepara las rodillas que empieza el tambor

Con su ukelele verde toca una canción



[Chorus]

¡Roar, roar, baila el dinosaurio rock!

Dando una vueltita al ritmo del reloj

Dos palmadas fuertes y a sonreír

¡Con práctica y risa qué lindo es compartir!



[Verse 2]

Un pasito al frente moviendo la colita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Roar, roar, baila el dinosaurio rock!

Dando una vueltita al ritmo del reloj

Dos palmadas fuertes y a sonreír

¡Con práctica y risa qué lindo es compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con nuestro amiguito la tarde es más bella



[Chorus]

¡Roar, roar, baila el dinosaurio rock!

Dando una vueltita al ritmo del reloj

Dos palmadas fuertes y a sonreír

¡Con práctica y risa qué lindo es compartir!



[Verse 3]

Un pasito al frente moviendo la colita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Roar, roar, baila el dinosaurio rock!

Dando una vueltita al ritmo del reloj

Dos palmadas fuertes y a sonreír

¡Con práctica y risa qué lindo es compartir!"""

    },

    {

        "id": "song_009",

        "title": "Arcoíris de Frutas Ricas",

        "theme": "Canción alegre para aprender los colores y comer frutas saludables que dan energía para saltar",

        "estilo_musical": "vitamina_kids",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "pipa",

        "bpm": 122,

        "key": "G Major",

        "lyrics": """[Verse 1]

En la mesa grande brilla el sol temprano

Lula con su gorro saluda con la mano

Roja es la manzana y amarillo el melón



[Pre-Chorus]

Prepara la pancita con mucha ilusión

Que las frutas ricas nos dan superacción



[Chorus]

¡Ñam, ñam, qué rico el arcoíris de sabor!

Dando una vueltita llenos de color

Dos palmadas fuertes y a sonreír

¡Banana, fresa y uva vamos a compartir!



[Verse 2]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Ñam, ñam, qué rico el arcoíris de sabor!

Dando una vueltita llenos de color

Dos palmadas fuertes y a sonreír

¡Banana, fresa y uva vamos a compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Comiendo frutitas la tarde es más bella



[Chorus]

¡Ñam, ñam, qué rico el arcoíris de sabor!

Dando una vueltita llenos de color

Dos palmadas fuertes y a sonreír

¡Banana, fresa y uva vamos a compartir!



[Verse 3]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Ñam, ñam, qué rico el arcoíris de sabor!

Dando una vueltita llenos de color

Dos palmadas fuertes y a sonreír

¡Banana, fresa y uva vamos a compartir!"""

    },

    {

        "id": "song_010",

        "title": "A Guardar Cada Cosa en su Lugar",

        "theme": "Canción súper pegadiza para recoger y ordenar los juguetes en equipo como superhéroes",

        "estilo_musical": "ronda_luli",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "lilo",

        "bpm": 124,

        "key": "D Major",

        "lyrics": """[Verse 1]

Terminó la tarde de tanto jugar

Bloques y pelotas vamos a juntar

Zuku trae el cesto de color azul



[Pre-Chorus]

Prepara las manitas con mucha actitud

Que ordenando juntos brilla el cuarto azul



[Chorus]

¡A guardar, a guardar cada cosa en su lugar!

Dando una vueltita vamos a ordenar

Dos palmadas fuertes y a sonreír

¡Bip, bip, en equipo qué lindo es compartir!



[Verse 2]

Un pasito al frente llevando el osito

Otro hacia atrás guardando el trencito

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡A guardar, a guardar cada cosa en su lugar!

Dando una vueltita vamos a ordenar

Dos palmadas fuertes y a sonreír

¡Bip, bip, en equipo qué lindo es compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con todo ordenado la tarde es más bella



[Chorus]

¡A guardar, a guardar cada cosa en su lugar!

Dando una vueltita vamos a ordenar

Dos palmadas fuertes y a sonreír

¡Bip, bip, en equipo qué lindo es compartir!



[Verse 3]

Un pasito al frente llevando el osito

Otro hacia atrás guardando el trencito

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡A guardar, a guardar cada cosa en su lugar!

Dando una vueltita vamos a ordenar

Dos palmadas fuertes y a sonreír

¡Bip, bip, en equipo qué lindo es compartir!"""

    },

    {

        "id": "song_011",

        "title": "Respiro Como el Osito Kiki",

        "theme": "Canción de educación emocional para calmar el enojo oliendo una florcita y soplando una velita",

        "estilo_musical": "vitamina_kids",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "toto",

        "bpm": 114,

        "key": "F Major",

        "lyrics": """[Verse 1]

Cuando los bloquecitos se vuelven a caer

Kiki pone suave las manos en su ser

Me enseña un secreto dulce como miel



[Pre-Chorus]

Prepara la pancita que todo va a estar bien

La calma bonita regresa también



[Chorus]

¡Huelo una florcita y soplo una velita!

Dando una vueltita vuelve la risita

Dos palmadas suaves y a sonreír

¡Fuuu, fuuu, qué bonito es volver a compartir!



[Verse 2]

Un pasito al frente respirando amor

Otro hacia atrás soltando el mal humor

Diciendo gracias late más fuerte el corazón



[Chorus]

¡Huelo una florcita y soplo una velita!

Dando una vueltita vuelve la risita

Dos palmadas suaves y a sonreír

¡Fuuu, fuuu, qué bonito es volver a compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con calma en el pecho la tarde es más bella



[Chorus]

¡Huelo una florcita y soplo una velita!

Dando una vueltita vuelve la risita

Dos palmadas suaves y a sonreír

¡Fuuu, fuuu, qué bonito es volver a compartir!



[Verse 3]

Un pasito al frente respirando amor

Otro hacia atrás soltando el mal humor

Diciendo gracias late más fuerte el corazón



[Chorus]

¡Huelo una florcita y soplo una velita!

Dando una vueltita vuelve la risita

Dos palmadas suaves y a sonreír

¡Fuuu, fuuu, qué bonito es volver a compartir!"""

    },

    {

        "id": "song_012",

        "title": "El Patito Lula Va al Agua",

        "theme": "Canción alegre de laguna y chapoteo con burbujas, baile de plumitas y chapoteo en el agua",

        "estilo_musical": "granja_zenon",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "pipa",

        "bpm": 125,

        "key": "G Major",

        "lyrics": """[Verse 1]

En la laguna clara brilla el sol temprano

Sale la patita saludando con la mano

Se pone su gorrita para chapotear



[Pre-Chorus]

Prepara las alitas que vamos a brincar

Con las burbujitas vamos a bailar



[Chorus]

¡Cuac, cuac, cuac, qué lindo es chapotear!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Plop, plop, qué divertido es compartir!



[Verse 2]

Un pasito al frente moviendo la colita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Cuac, cuac, cuac, qué lindo es chapotear!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Plop, plop, qué divertido es compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

En nuestra laguna la tarde es más bella



[Chorus]

¡Cuac, cuac, cuac, qué lindo es chapotear!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Plop, plop, qué divertido es compartir!



[Verse 3]

Un pasito al frente moviendo la colita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Cuac, cuac, cuac, qué lindo es chapotear!

Dando una vueltita sin parar de saltar

Dos palmadas fuertes y a sonreír

¡Plop, plop, qué divertido es compartir!"""

    },

    {

        "id": "song_013",

        "title": "El Rock de las Manitas Limpias",

        "theme": "Canción enérgica para lavarse las manos antes de comer haciendo guantes de espuma y burbujas",

        "estilo_musical": "rock_escolar",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "lilo",

        "bpm": 126,

        "key": "E Major",

        "lyrics": """[Verse 1]

Después de jugar con tierra en el jardín

Zuku abre el agüita cantando por aquí

Con jabón de coco hace un guante de algodón



[Pre-Chorus]

Prepara los deditos al ritmo del tambor

Que las burbujitas suben al salón



[Chorus]

¡Frota, frota, con el rock del jabón!

Dando una vueltita llenos de ilusión

Dos palmadas limpias y a sonreír

¡Plash, plash, qué divertido es relucir!



[Verse 2]

Un pasito al frente mostrando las manitas

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Frota, frota, con el rock del jabón!

Dando una vueltita llenos de ilusión

Dos palmadas limpias y a sonreír

¡Plash, plash, qué divertido es relucir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con manitas limpias la tarde es más bella



[Chorus]

¡Frota, frota, con el rock del jabón!

Dando una vueltita llenos de ilusión

Dos palmadas limpias y a sonreír

¡Plash, plash, qué divertido es relucir!



[Verse 3]

Un pasito al frente mostrando las manitas

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Frota, frota, con el rock del jabón!

Dando una vueltita llenos de ilusión

Dos palmadas limpias y a sonreír

¡Plash, plash, qué divertido es relucir!"""

    },

    {

        "id": "song_014",

        "title": "Los Colores de Mi Mochila",

        "theme": "Canción preescolar para aprender los colores pintando en el aire un sol amarillo, mar azul y jardín verde",

        "estilo_musical": "ronda_luli",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "mimi",

        "bpm": 122,

        "key": "C Major",

        "lyrics": """[Verse 1]

Abro mi mochila llena de color

Salen los crayones bailando alrededor

Con el amarillo pinto el sol brillar



[Pre-Chorus]

Prepara las manitas que vamos a pintar

Con el azul cielo pinto todo el mar



[Chorus]

¡Pinta, pinta, rojo y azul!

Dando una vueltita pintas ahora tú

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, cuántos colores a compartir!



[Verse 2]

Un pasito al frente pintando un corazón

Otro hacia atrás con mucha diversión

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Pinta, pinta, rojo y azul!

Dando una vueltita pintas ahora tú

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, cuántos colores a compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Bajo el arcoíris la tarde es más bella



[Chorus]

¡Pinta, pinta, rojo y azul!

Dando una vueltita pintas ahora tú

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, cuántos colores a compartir!



[Verse 3]

Un pasito al frente pintando un corazón

Otro hacia atrás con mucha diversión

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Pinta, pinta, rojo y azul!

Dando una vueltita pintas ahora tú

Dos palmadas fuertes y a sonreír

¡Yupi, yupi, cuántos colores a compartir!"""

    },

    {

        "id": "song_015",

        "title": "¡Estatua! El Juego de Congelarse",

        "theme": "El juego musical de bailar como cangrejito, saltar como conejito y congelarse en una pose cómica",

        "estilo_musical": "baile_energia",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "lilo",

        "bpm": 128,

        "key": "A Major",

        "lyrics": """[Verse 1]

En el jardín verde suena el acordeón

La pandilla entera baila su canción

Se ponen botas rojas para zapatear



[Pre-Chorus]

Prepara las rodillas que vamos a brincar

Pero cuando pare te vas a congelar



[Chorus]

¡Baila, baila, gira en el jardín!

Salta bien arriba como un saltarín

Dos palmadas fuertes y a sonreír

¡Boing, boing, uno, dos y estatua por aquí!



[Verse 2]

Un pasito al frente como un cangrejito

Otro hacia atrás dando un buen brinquito

Si digo estatua nadie se puede mover



[Chorus]

¡Baila, baila, gira en el jardín!

Salta bien arriba como un saltarín

Dos palmadas fuertes y a sonreír

¡Boing, boing, uno, dos y estatua por aquí!



[Bridge]

Manos hacia el cielo tocando una estrella

Jugando a la estatua la tarde es más bella



[Chorus]

¡Baila, baila, gira en el jardín!

Salta bien arriba como un saltarín

Dos palmadas fuertes y a sonreír

¡Boing, boing, uno, dos y estatua por aquí!



[Verse 3]

Un pasito al frente como un cangrejito

Otro hacia atrás dando un buen brinquito

Si digo estatua nadie se puede mover



[Chorus]

¡Baila, baila, gira en el jardín!

Salta bien arriba como un saltarín

Dos palmadas fuertes y a sonreír

¡Boing, boing, uno, dos y estatua por aquí!"""

    },

    {

        "id": "song_016",

        "title": "Estrellita de Algodón",

        "theme": "Canción de cuna acústica luminosa para relajar y arropar a los pequeños a la hora de dormir",

        "estilo_musical": "cuna_estrellita",

        "estilo_visual": "acuarela_cuento",

        "personaje_lider": "bubu",

        "bpm": 96,

        "key": "F Major",

        "lyrics": """[Verse 1]

En el cielo tibio sale una canción

Baja despacito la nube de algodón

Zuku se acomoda sobre su cojín



[Pre-Chorus]

Prepara los ojitos para descansar

Que la luna dulce empieza a brillar



[Chorus]

¡Duerme, pequeñito, estrellita de algodón!

Que el abuelo Tortu te canta con amor

Dos suspiros suaves y a sonreír

¡Shhh, shhh, qué bonito es irse a dormir!



[Verse 2]

Bumba abraza tierna su osito marrón

Kiki sueña alegre con una canción

Todo el bosque quieto se pone a soñar



[Chorus]

¡Duerme, pequeñito, estrellita de algodón!

Que el abuelo Tortu te canta con amor

Dos suspiros suaves y a sonreír

¡Shhh, shhh, qué bonito es irse a dormir!



[Bridge]

Manos hacia el cielo tocando una estrella

Entre dulces sueños la noche es más bella



[Chorus]

¡Duerme, pequeñito, estrellita de algodón!

Que el abuelo Tortu te canta con amor

Dos suspiros suaves y a sonreír

¡Shhh, shhh, qué bonito es irse a dormir!



[Verse 3]

Bumba abraza tierna su osito marrón

Kiki sueña alegre con una canción

Todo el bosque quieto se pone a soñar



[Chorus]

¡Duerme, pequeñito, estrellita de algodón!

Que el abuelo Tortu te canta con amor

Dos suspiros suaves y a sonreír

¡Shhh, shhh, qué bonito es irse a dormir!"""

    },

    {

        "id": "song_017",

        "title": "La Abejita de la Miel Dorada",

        "theme": "Una abejita alegre que vuela de flor en flor diciendo ¡bzz, bzz!, baila la danza del polen y comparte miel con sus amigos",

        "estilo_musical": "ronda_luli",

        "estilo_visual": "3d_pixar",

        "personaje_lider": "mimi",

        "bpm": 124,

        "key": "C Major",

        "lyrics": """[Verse 1]

En el jardín florido brilla el sol temprano

Sale la abejita saludando con la mano

Se pone lentes rojos para revolotear



[Pre-Chorus]

Prepara las alitas que vamos a brincar

De florcita en florcita vamos a bailar



[Chorus]

¡Bzz, bzz, vuela la abejita en el jardín!

Dando una vueltita como un saltarín

Dos palmadas fuertes y a sonreír

¡Bzz, bzz, qué dulce es la miel al compartir!



[Verse 2]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Bzz, bzz, vuela la abejita en el jardín!

Dando una vueltita como un saltarín

Dos palmadas fuertes y a sonreír

¡Bzz, bzz, qué dulce es la miel al compartir!



[Bridge]

Manos hacia el cielo tocando una estrella

Con nuestra abejita la tarde es más bella



[Chorus]

¡Bzz, bzz, vuela la abejita en el jardín!

Dando una vueltita como un saltarín

Dos palmadas fuertes y a sonreír

¡Bzz, bzz, qué dulce es la miel al compartir!



[Verse 3]

Un pasito al frente moviendo la pancita

Otro hacia atrás con una sonrisita

¡Damos una vuelta y gritamos un fiestón!



[Chorus]

¡Bzz, bzz, vuela la abejita en el jardín!

Dando una vueltita como un saltarín

Dos palmadas fuertes y a sonreír

¡Bzz, bzz, qué dulce es la miel al compartir!"""

    },

]





# ═════════════════════════════════════════════════════════════════════════════

# EVALUADOR DE DIVERSIÓN, PEGAJOSIDAD Y CALIDAD MÉTRICA INFANTIL (0-100 PTS)

# ═════════════════════════════════════════════════════════════════════════════

def _norm_simple(s: str) -> str:

    low = str(s or "").lower()

    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):

        low = low.replace(a, b)

    return low





def evaluar_diversion_letra_kids(lyrics_text: str, title: str = "") -> dict:

    """

    Evalúa objetivamente qué tan divertida, interactiva, pegadiza y apta para preescolar (2-6 años)

    es la letra de una canción infantil en una escala de 0 a 100 puntos.

    """

    clean = limpiar_letra_para_canto_ia(lyrics_text)

    low = _norm_simple(clean)

    lines = [l.strip() for l in clean.splitlines() if l.strip() and not l.strip().startswith("[")]



    # 1. Onomatopeyas y sonidos divertidos (20 pts)

    ono_found = []

    ono_total_hits = 0

    for o in ONOMATOPEYAS_KIDS:

        o_n = _norm_simple(o).strip()

        if o_n and o_n in low:

            if o.strip() not in ono_found:

                ono_found.append(o.strip())

            ono_total_hits += low.count(o_n)

    pts_ono = 20 if (len(ono_found) >= 2 or ono_total_hits >= 3) else (15 if ono_found else 10)



    # 2. Acciones físicas y coreografía corporal (25 pts)

    acc_found = []

    for a in ACCIONES_BAILE_KIDS:

        a_n = _norm_simple(a)

        if a_n in low and a not in acc_found:

            acc_found.append(a)

    pts_acc = min(25, len(acc_found) * 4)



    # 3. Juego interactivo sorpresa (estatua / cámara lenta / cosquillas / esconderse) (20 pts)

    tiene_juego = any(w in low for w in ("estatua", "congelar", "nadie se puede mover", "camara lenta", "cosquilla", "abrazon", "soñar"))

    pts_juego = 20 if tiene_juego else 10



    # 4. Gancho coral repetitivo y exclamativo (20 pts)

    exclam_count = sum(1 for l in lines if "!" in l or "¡" in l)

    has_double_hook = bool(re.search(r"\b(\w{3,})[,\s]+\1\b", low))

    pts_coro = min(20, (12 if exclam_count >= 6 else 6) + (8 if has_double_hook else 4))



    # 5. Vocabulario 100% infantil sin palabras raras de adulto (15 pts)

    raras = [w for w in PALABRAS_RARAS_PROHIBIDAS if w in low]

    pts_vocab = max(0, 15 - len(raras) * 8)



    total_div = int(min(100, pts_ono + pts_acc + pts_juego + pts_coro + pts_vocab))

    viral = analizar_gancho_viral_kids(lyrics_text, title)

    total_score = int(round(total_div * 0.45 + viral["viral_score"] * 0.55))

    if total_score >= 92:

        nivel = "🏆 Hit Viral (coro para cantar mil veces)"

    elif total_score >= 82:

        nivel = "🌟 Súper Pegadiza y Bailable"

    else:

        nivel = "✨ Alegre (Puedes potenciarla aún más)"



    badges = [

        f"🎯 Hit Score: {total_score}/100 ({nivel})",

        f"🔁 Gancho «{viral['hook'] or '—'}» ×{viral['hook_reps']}",

        f"🎤 Coro: {viral['chorus_avg_syl']} sílabas/línea",

        f"🕺 {len(acc_found)} acciones de baile",

        f"🔊 Onomatopeyas: {', '.join(ono_found[:4]) if ono_found else 'ninguna'}",

    ]

    if viral["call_response"]:

        badges.append("🙋 Pregunta-Respuesta (los niños contestan)")

    if tiene_juego:

        badges.append("🗿 Incluye Juego Interactivo")



    return {

        "score": total_score,

        "score_diversion": total_div,

        "viral": viral,

        "nivel": nivel,

        "onomatopeyas": ono_found[:6],

        "acciones_baile": acc_found[:10],

        "tiene_juego_sorpresa": tiene_juego,

        "total_versos": len(lines),

        "palabras_raras": raras,

        "badges": badges,

    }





def _contar_silabas_es(linea: str) -> int:

    """Estimación rápida de sílabas en español (grupos vocálicos)."""

    s = _norm_simple(linea)

    return max(1, len(re.findall(r"[aeiouy]+", s))) if s.strip() else 0





def analizar_gancho_viral_kids(lyrics_text: str, title: str = "") -> dict:

    """

    Analiza la «pegajosidad» de una canción infantil según la fórmula de los hits virales de YouTube Kids

    (Baby Shark, Chu Chu Ua, La Vaca Lola, Plim Plim, Cocomelon):

    - Gancho-firma (palabra/frase de 1-3 palabras) repetido >= 12 veces en toda la canción.

    - Coro corto (<= 8 sílabas por línea) con líneas repetidas dentro del propio coro (AABA / AAAB).

    - El título aparece dentro del coro (los niños buscan la canción por el coro).

    - Pregunta-respuesta para que el niño conteste en voz alta.

    - Coro idéntico 4 veces (memorización por repetición).

    Devuelve viral_score 0-100 y diagnóstico.

    """

    clean = limpiar_letra_para_canto_ia(lyrics_text)

    bloques = []

    cur_tag, cur_lines = None, []

    for raw in clean.splitlines():

        s = raw.strip()

        if not s:

            continue

        if s.startswith("[") and s.endswith("]"):

            if cur_tag is not None:

                bloques.append((cur_tag, cur_lines))

            cur_tag, cur_lines = s.strip("[]").lower(), []

        else:

            cur_lines.append(s)

    if cur_tag is not None:

        bloques.append((cur_tag, cur_lines))



    coros = [ls for tg, ls in bloques if "chorus" in tg and "pre" not in tg and ls]

    chorus = coros[0] if coros else []

    all_lines = [l for _, ls in bloques for l in ls]

    low_all = " ".join(_norm_simple(l) for l in all_lines)



    # Gancho-firma: n-grama (1-3 palabras) más repetido del coro

    stop = {"el", "la", "los", "las", "un", "una", "y", "a", "de", "en", "con", "que", "es", "mi", "tu", "se", "al", "del", "por", "ya", "eh", "oh"}

    ch_words = [w for w in re.findall(r"[a-zñ]+", " ".join(_norm_simple(l) for l in chorus))]

    best_hook, best_cnt, best_sc = "", 0, 0.0

    for n in (3, 2, 1):

        for i in range(len(ch_words) - n + 1):

            gram = ch_words[i:i + n]

            if all(g in stop for g in gram) or (n == 1 and (len(gram[0]) < 3 or gram[0] in stop)):

                continue

            phrase = " ".join(gram)

            cnt = len(re.findall(rf"\b{re.escape(phrase)}\b", low_all))

            score_g = cnt * (1.0 + 0.35 * (n - 1))

            if cnt >= 2 and score_g > best_sc:

                best_hook, best_cnt, best_sc = phrase, cnt, score_g

    hook_reps = best_cnt



    syl = [_contar_silabas_es(l) for l in chorus] or [12]

    avg_syl = round(sum(syl) / len(syl), 1)

    norm_ch = [_norm_simple(l).strip(" !¡?¿,.") for l in chorus]

    repeated_in_chorus = len(norm_ch) - len(set(norm_ch)) if norm_ch else 0

    starts_same = len({" ".join(l.split()[:2]) for l in norm_ch if l}) < len(norm_ch) if norm_ch else False

    title_words = [w for w in re.findall(r"[a-zñ]+", _norm_simple(title)) if len(w) >= 4 and w not in stop]

    title_in_chorus = bool(title_words) and any(w in " ".join(norm_ch) for w in title_words)

    call_response = any(("?" in all_lines[i]) and i + 1 < len(all_lines) and ("!" in all_lines[i + 1]) for i in range(len(all_lines)))

    identical_choruses = sum(1 for c in coros if [_norm_simple(x) for x in c] == [_norm_simple(x) for x in chorus])



    pts = 0

    pts += 30 if hook_reps >= 12 else (22 if hook_reps >= 8 else (12 if hook_reps >= 4 else 4))

    pts += 20 if avg_syl <= 9 else (14 if avg_syl <= 10.5 else (6 if avg_syl <= 12 else 0))

    pts += 15 if repeated_in_chorus >= 1 else (9 if starts_same else 0)

    pts += 12 if title_in_chorus else 0

    pts += 13 if call_response else 0

    pts += 10 if identical_choruses >= 4 else (6 if identical_choruses >= 3 else 2)

    viral_score = int(min(100, pts))



    consejos = []

    if hook_reps < 8:

        consejos.append("Repite más el gancho-firma del coro (meta: 12+ veces en la canción).")

    if avg_syl > 9:

        consejos.append("Acorta las líneas del coro a 5-9 sílabas.")

    if repeated_in_chorus < 1:

        consejos.append("Repite una línea dentro del coro (estructura A-A-B-A).")

    if not title_in_chorus:

        consejos.append("El título debe cantarse dentro del coro.")

    if not call_response:

        consejos.append("Agrega una pregunta-respuesta para que los niños contesten gritando.")



    return {

        "viral_score": viral_score,

        "hook": best_hook,

        "hook_reps": hook_reps,

        "chorus_avg_syl": avg_syl,

        "chorus_lineas_repetidas": repeated_in_chorus,

        "titulo_en_coro": title_in_chorus,

        "call_response": call_response,

        "coros_identicos": identical_choruses,

        "consejos": consejos,

    }





# ═════════════════════════════════════════════════════════════════════════════

# GESTIÓN DEL CANCIONERO Y FORMATEADOR UNIFICADO DE 29 VERSOS

# ═════════════════════════════════════════════════════════════════════════════

def limpiar_letra_para_canto_ia(lyrics_text: str) -> str:
    """Elimina ad-libs, encabezados de estilo/ritmo y metadatos tecnicos que afectan la fonetica vocal IA y subtitulos."""
    out_lines = []
    meta_prefixes = (
        "lilo y la pandilla", "pandilla arcoíris", "pandilla arcoiris",
        "estilo:", "estilo ", "ritmo:", "ritmo ", "duración:", "duracion:",
        "bpm:", "título:", "titulo:", "tema:", "track:", "tempo:",
        "tonalidad:", "versión:", "version:", "género:", "genero:",
        "letra completa", "single oficial", "edición", "edicion", "canal:"
    )
    forbidden_tokens = ("bpm", "c major", "do mayor", "luli pampín", "luli pampin", "cantajuego", "plim plim", "segundos (", "segundos •", "segundos -")
    for raw in str(lyrics_text or "").splitlines():
        s = raw.strip()
        if not s:
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
            continue
        s_clean = re.sub(r"^[#*\-=>\s]+", "", s).strip()
        if not s_clean:
            continue
        if (s_clean.startswith("(") and s_clean.endswith(")")) and not any(k in s_clean.lower() for k in ("coro", "verso", "estatua", "salta", "baila", "pip", "rum")):
            continue
        low = s_clean.lower()
        if any(low.startswith(p) for p in meta_prefixes):
            continue
        if any(k in low for k in forbidden_tokens) and len(s_clean.split()) > 3:
            continue
        if s_clean.startswith("[") and s_clean.endswith("]"):
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
        out_lines.append(s_clean)
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()
    return cleaned

def cargar_cancionero():

    data = D.rjson(CANCIONERO_FILE)

    if not data or not isinstance(data.get("canciones"), list) or len(data["canciones"]) < 10:

        data = {"canciones": CANON_SONGBOOK_KIDS}

        D.wjson(CANCIONERO_FILE, data)

        return data["canciones"]

    changed = False

    merged = []

    seen_ids = set()

    for item in data["canciones"]:

        cid = item.get("id", "")

        merged.append(item)

        if cid:

            seen_ids.add(cid)

    for c in CANON_SONGBOOK_KIDS:

        if c["id"] not in seen_ids:

            merged.append(c)

            changed = True

    if changed:

        D.wjson(CANCIONERO_FILE, {"canciones": merged})

    return merged





def guardar_cancion_en_catalogo(title, theme, lyrics, estilo_musical="fiesta_plim_plim", estilo_visual="3d_pixar", personaje_lider="lilo"):

    canciones = cargar_cancionero()

    if estilo_musical not in ESTILOS_MUSICALES_KIDS:

        estilo_musical = "fiesta_plim_plim"

    est_cfg = ESTILOS_MUSICALES_KIDS[estilo_musical]

    clean_title = re.sub(r"\.+$", "", CK.pulir_texto_espanol(title.strip())).strip() or "Fiesta en el Jardín"

    t_norm = clean_title.lower()

    existing_idx = next((i for i, c in enumerate(canciones) if c["title"].strip().lower() == t_norm), None)

    full_norm, _, _ = estructurar_letra_2_minutos_actos(formatear_letra_yue2(lyrics, max_chars=2800), clean_title)

    max_id = max(

        [int(m.group(1)) for c in canciones if (m := re.search(r"(\d+)$", str(c.get("id", ""))))] or [len(canciones)]

    )

    nueva = {

        "id": canciones[existing_idx]["id"] if existing_idx is not None else f"song_{max_id + 1:03d}",

        "title": clean_title,

        "theme": CK.pulir_texto_espanol(theme.strip()),

        "estilo_musical": estilo_musical,

        "estilo_visual": estilo_visual or "3d_pixar",

        "personaje_lider": personaje_lider or "lilo",

        "bpm": est_cfg["bpm"],

        "key": est_cfg["key"],

        "lyrics": full_norm,

    }

    if existing_idx is not None:

        canciones[existing_idx] = nueva

    else:

        canciones.insert(0, nueva)

    D.wjson(CANCIONERO_FILE, {"canciones": canciones})

    return nueva





def formatear_letra_yue2(lyrics_text: str, max_chars: int = 2600) -> str:

    """

    Formateador de canciones infantiles completas (>= 2 minutos, 29 líneas cantadas cuando max_chars >= 1200)

    y modo compacto de cuota (< 575 chars) cuando se invoca explícitamente para YuE 2:

    - Limpia comas y puntos finales artificiales al final de cada verso para fraseo fluido.

    """

    txt = str(lyrics_text or "").strip()

    txt = re.sub(r"\(VERSE\s*1\)", "[Verse 1]", txt, flags=re.I)

    txt = re.sub(r"\(PRE[- ]?CHORUS\)", "[Pre-Chorus]", txt, flags=re.I)

    txt = re.sub(r"\(CHORUS.*?\)", "[Chorus]", txt, flags=re.I)

    txt = re.sub(r"\(VERSE\s*2\)", "[Verse 2]", txt, flags=re.I)

    txt = re.sub(r"\(VERSE\s*3\)", "[Verse 3]", txt, flags=re.I)

    txt = re.sub(r"\(BRIDGE.*?\)", "[Bridge]", txt, flags=re.I)

    txt = re.sub(r"\(OUTRO.*?\)", "[Outro]", txt, flags=re.I)



    def _limpiar_verso(line_s, max_len=78):

        s = line_s.strip()

        if s.startswith("(") and s.endswith(")"):

            return ""

        s = re.sub(r"[,.;:]+$", "", s).strip()

        if len(s) > max_len:

            cut = s[:max_len].rfind(" ")

            s = s[:cut] if cut > 24 else s[:max_len]

            s = re.sub(r"[,.;:]+$", "", s).strip()

        return s



    if max_chars >= 1200:

        out_lines = []

        for raw_l in txt.splitlines():

            l = raw_l.strip()

            if not l:

                out_lines.append("")

            elif l.startswith("[") and l.endswith("]"):
                if out_lines and out_lines[-1] != "":
                    out_lines.append("")
                out_lines.append(l)

            else:

                cl_v = _limpiar_verso(l)

                if cl_v:

                    out_lines.append(cl_v)

        res_full = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()

        return res_full[:max_chars]



    # Modo compacto estricto para YuE 2 (< 575 chars)

    clean_lines = []

    for raw_l in txt.splitlines():

        l = raw_l.strip()

        if not l:

            clean_lines.append("")

        elif l.lower() in ("[solo]", "[guitar solo]", "[ukulele solo]", "[ukelele solo]", "[marimba solo]", "[instrumental]"):

            clean_lines.append("[guitar solo]")

        elif l.lower() in ("[intro]", "[instrumental intro]"):

            clean_lines.append("[intro]")

        else:

            clean_lines.append(l)



    full_text = "\n".join(clean_lines).strip()

    blocks = [b.strip() for b in re.split(r"\n\s*\n", full_text) if b.strip()]

    v1, pc, ch, v2, br, ou = None, None, None, None, None, None



    for b in blocks:

        hdr = b.splitlines()[0].strip().lower()

        if hdr.startswith("[verse 1") or (hdr.startswith("[verse") and not v1):

            v1 = b

        elif hdr.startswith("[verse 2") or (hdr.startswith("[verse") and v1 and not v2):

            v2 = b

        elif hdr.startswith("[pre-chorus") and not pc:

            pc = b

        elif hdr.startswith("[chorus") and not ch:

            ch = b

        elif hdr.startswith("[bridge") and not br:

            br = b

        elif hdr.startswith("[outro") and not ou:

            ou = b



    def _limpiar_bloque(blk, max_main=4):

        if not blk:

            return ""

        ls = [x.strip() for x in blk.splitlines() if x.strip()]

        if not ls:

            return ""

        hdr = ls[0] if ls[0].startswith("[") else ""

        body = ls[1:] if hdr else ls

        principales = [x for x in body if not (x.startswith("(") and x.endswith(")"))]

        elegidas = principales[:max_main]

        limpias = [_limpiar_verso(x) for x in elegidas if x.strip()]

        return ((hdr + "\n") if hdr else "") + "\n".join(limpias)



    v1_c = _limpiar_bloque(v1, 3)

    pc_c = _limpiar_bloque(pc, 2)

    ch_c = _limpiar_bloque(ch, 4)

    v2_c = _limpiar_bloque(v2, 3)

    br_c = _limpiar_bloque(br, 2)

    ou_c = _limpiar_bloque(ou, 2)



    if not ou_c:

        ou_c = "[outro]\nCantando juntitos con el corazón\nNos vemos muy pronto en otra canción"



    orden = ["[intro]", v1_c, pc_c, ch_c, v2_c, ch_c, "[guitar solo]", br_c, ou_c]

    ensamblada = "\n\n".join(x for x in orden if x).strip()



    if len(ensamblada) > max_chars:

        orden_compacto = ["[intro]", v1_c, ch_c, v2_c, ch_c, "[guitar solo]", ou_c]

        ensamblada = "\n\n".join(x for x in orden_compacto if x).strip()



    return ensamblada





def _generar_intro_tematica_dinamica(title: str = "", theme: str = "") -> list[str]:
    """
    Genera una apertura musical corta y exacta de 1 sola línea rítmica (estilo Plim Plim / La Granja de Zenón)
    para que YuE 2 arranque con riff instrumental limpio y caiga directo al ritmo del Verso 1 sin locución desconectada.
    """
    import random
    c = f"{title} {theme}".lower()
    if any(k in c for k in ("dormir", "noche", "estrella", "luna", "cuna", "sueño")):
        return [random.choice(["Shhh… a soñar…", "La, la, la… a dormir…"])]
    return [random.choice([
        "¡Un, dos, tres, ya!",
        "¡La, la, la, la, la!",
        "¡Un, dos, tres, a cantar!",
        "¡Hey, hey, vamos ya!",
    ])]


def estructurar_letra_2_minutos_actos(lyrics_text: str, title: str = "") -> tuple[str, str, str]:
    """
    Garantiza que cualquier cancion infantil tenga la Arquitectura de Hit Infantil (Plim Plim / Cantajuego / Luli Pampin):
    - [Intro] cantado/hablado INMEDIATAMENTE desde el segundo 0 para enganchar a los ninos al instante.
    - [Verse 1] + [Pre-Chorus] + [Chorus] + [Verse 2] + [Chorus] + [Bridge] + [Chorus] + [Verse 3] + [Chorus].
    Preserva intactas las letras creativas compuestas por la IA sin sustituirlas por templates genericos.
    """
    clean_txt = limpiar_letra_para_canto_ia(lyrics_text)
    if "[" in clean_txt and "]" in clean_txt:
        raw_blocks = re.split(r"(?=(?:^|\n)\s*\[[^\]\n]+\])", clean_txt)
        blocks = [b.strip() for b in raw_blocks if b.strip()]
    else:
        blocks = [b.strip() for b in re.split(r"\n\s*\n", clean_txt) if b.strip()]

    intro_lines, chorus_lines, verses_list, pre_lines, bridge_lines = [], [], [], [], []
    for b in blocks:
        ls = [x.strip() for x in b.splitlines() if x.strip()]
        if not ls:
            continue
        hdr = ls[0].lower() if ls[0].startswith("[") else ""
        body = [x for x in (ls[1:] if hdr else ls) if not x.startswith("[")]
        if not body:
            continue
        if any(k in hdr for k in ("outro", "solo", "final")):
            continue
        elif any(k in hdr for k in ("intro", "entrada", "inicio", "apertura", "comienzo")):
            if not intro_lines:
                joined_intro = " ".join(body).lower()
                if "hola amiguitos" in joined_intro or "vamos todos a cantar" in joined_intro:
                    intro_lines.extend(_generar_intro_tematica_dinamica(title))
                else:
                    intro_lines.extend(body[:3])
        elif any(k in hdr for k in ("chorus", "coro", "estribillo")) and not any(k in hdr for k in ("pre", "ante")):
            if not chorus_lines:
                chorus_lines.extend(body[:4])
        elif any(k in hdr for k in ("pre-chorus", "prechorus", "pre-coro", "precoro", "pre")):
            if not pre_lines:
                pre_lines.extend(body[:2])
        elif any(k in hdr for k in ("bridge", "puente")):
            if not bridge_lines:
                bridge_lines.extend(body[:2])
        else:
            verses_list.append(body[:4])

    # Si no se detecto coro por etiqueta, buscar el bloque que mas coincida con el titulo o gancho
    if not chorus_lines and verses_list and title:
        t_words = [w for w in re.sub(r"[^\w\s]", "", title.lower()).split() if len(w) > 2]
        best_idx, best_score = -1, 0
        for idx, v in enumerate(verses_list):
            v_text = " ".join(v).lower()
            score = sum(2 for w in t_words if w in v_text)
            if "!" in v_text or "¡" in v_text:
                score += 1
            if score > best_score:
                best_score = score
                best_idx = idx
        if best_idx >= 0 and best_score >= 1:
            chorus_lines = list(verses_list[best_idx])
            verses_list.pop(best_idx)

    # Blindaje de [Intro]: máximo 1 línea corta y rítmica para entrada musical directa al Verso 1
    if not intro_lines or len(intro_lines[0].split()) > 6:
        intro_lines = _generar_intro_tematica_dinamica(title)
    else:
        intro_lines = [intro_lines[0]]

    # Verso 1
    if verses_list:
        v1 = list(verses_list[0])[:4]
    else:
        t_clean = re.sub(r"[¡!¿?,\.]", "", title).strip() or "la música"
        v1 = [
            f"Todos preparados con {t_clean}",
            "Salen los amigos saludando con la mano",
            "Dando saltitos para comenzar",
        ]
    while len(v1) < 3:
        v1.append(v1[-1] if v1 else "Dando saltitos para comenzar")

    # Pre-Chorus
    if pre_lines:
        pc = list(pre_lines)[:2]
    else:
        pc = [
            "Prepara las palmitas que vamos a jugar",
            "Con toda la pandilla vamos a cantar",
        ]
    while len(pc) < 2:
        pc.append(pc[-1] if pc else "Con toda la pandilla vamos a cantar")

    # Coro
    if chorus_lines:
        ch = list(chorus_lines)[:4]
        while len(ch) < 4:
            ch.append(ch[len(ch) % len(chorus_lines)])
    else:
        t_clean = re.sub(r"[¡!¿?,\.]", "", title).strip() or "la música"
        ch = [
            f"¡Baila, baila, al ritmo de {t_clean}!",
            "Dando una vueltita como un saltarín",
            "Dos palmadas fuertes y a sonreír",
            f"¡Qué divertido es cantar {t_clean}!",
        ]

    # Verso 2
    if len(verses_list) >= 2:
        v2 = list(verses_list[1])[:4]
    elif len(verses_list) == 1 and verses_list[0] != v1:
        v2 = list(verses_list[0])[:4]
    else:
        v2 = [
            "Un pasito al frente con mucha emoción",
            "Dando palmaditas con el corazón",
            "¡Damos una vuelta y gritamos un fiestón!",
        ]
    while len(v2) < 3:
        v2.append(v2[-1] if v2 else "¡Damos una vuelta y gritamos un fiestón!")

    # Puente
    if bridge_lines:
        br = list(bridge_lines)[:2]
    else:
        br = [
            "¡Atención, atención, todos preparados!",
            "¡Ahora más rápido, vamos a cantar con energía!",
        ]
    while len(br) < 2:
        br.append(br[-1] if br else "¡Ahora más rápido, vamos a cantar con energía!")

    # Verso 3 (PROHIBIDO duplicar Verso 2: si falta o es idéntico, crea un Verso 3 original de gran fiesta final)
    v2_norm = " ".join(v2).strip().lower()
    if len(verses_list) >= 3:
        cand_v3 = list(verses_list[2])[:4]
        if " ".join(cand_v3).strip().lower() != v2_norm and len(cand_v3) >= 2:
            v3 = cand_v3
        else:
            v3 = [
                "Bumba, Kiki y Lula ya vienen a cantar",
                "Con Zuku y sus amigos la fiesta va a brillar",
                "¡Todos en la ronda felices al compás!",
            ]
    else:
        v3 = [
            "Bumba, Kiki y Lula ya vienen a cantar",
            "Con Zuku y sus amigos la fiesta va a brillar",
            "¡Todos en la ronda felices al compás!",
        ]

    single_pass_blocks = [
        "[Intro]\n" + "\n".join(intro_lines),
        "[Verse 1]\n" + "\n".join(v1),
        "[Pre-Chorus]\n" + "\n".join(pc),
        "[Chorus]\n" + "\n".join(ch),
        "[Verse 2]\n" + "\n".join(v2),
        "[Chorus]\n" + "\n".join(ch),
        "[Bridge]\n" + "\n".join(br),
        "[Chorus]\n" + "\n".join(ch),
    ]
    encore_blocks = [
        "[Verse 3]\n" + "\n".join(v3),
        "[Chorus]\n" + "\n".join(ch),
    ]
    act1_str = "\n\n".join(single_pass_blocks)
    act2_str = "\n\n".join(encore_blocks)
    full_str = act1_str + "\n\n" + act2_str
    return full_str, act1_str, act2_str

def construir_prompt_musical_variado(title: str, lyrics_text: str, estilo_musical: str = "fiesta_plim_plim", song_num: int = 1):

    """Genera un prompt musical vibrante con arreglo festivo e intro inmediata estilo Plim Plim para cada canción."""

    est = ESTILOS_MUSICALES_KIDS.get(estilo_musical, ESTILOS_MUSICALES_KIDS["fiesta_plim_plim"])

    h_val = int(hashlib.md5(f"{title.lower().strip()}::{lyrics_text[:140]}".encode("utf-8")).hexdigest()[:8], 16)

    seed = (h_val % 89999) + 1000

    if estilo_musical == "cuna_estrellita":

        bpm = int(est["bpm"])

        key = "F Major"

        intro = "gentle celesta music-box chimes and warm wooden flute lullaby opening"

    else:

        var = VARIACIONES_ARREGLO_KIDS[(h_val + int(song_num)) % len(VARIACIONES_ARREGLO_KIDS)]

        bpm = min(140, max(138, int(est.get("bpm", 140)) + int(var.get("bpm_delta", 0))))

        key = var["key"]

        intro = var["intro"]

    vocal_dry_spec = (
        "intimate dry lead vocal, zero echo, zero reverb, close-mic direct condenser microphone, "
        "crisp centered dry female vocals, tight clean unison kids backing vocals on chorus only, "
        "no muddy crowd chatter, no delay"
    )

    base_prompt = est['style_prompt']

    # Evitar duplicaciones de BPM y Tonalidad en el prompt

    if f"{bpm} BPM" not in base_prompt:

        style_prompt = f"{base_prompt}, {vocal_dry_spec}, {bpm} BPM, {key}, {intro}"

    else:

        style_prompt = f"{base_prompt}, {vocal_dry_spec}, {intro}"

    if len(style_prompt) > 780:

        style_prompt = style_prompt[:760].rsplit(",", 1)[0]

    return style_prompt, bpm, key, seed





# ═════════════════════════════════════════════════════════════════════════════

# COMPOSITOR MAESTRO GEMINI IA v4.0 (ESTILO EL PAYASO PLIM PLIM · FIESTA RÁPIDA)

# ═════════════════════════════════════════════════════════════════════════════

SYSTEM_COMPOSER_KIDS = """Eres el COMPOSITOR Nº1 de HITS VIRALES infantiles en español para YouTube Kids. Tu meta es igualar o superar a «La Vaca Lola», «El Payaso Plim Plim», «Cantajuego», «Luli Pampín» y «CoComelon»: canciones memorables, melódicas, con rima perfecta y 100% buscables por padres y niños de 2 a 8 años.

═══ FÓRMULA HIT VIRAL v6.0 (OBLIGATORIA) ═══

REGLA #1 — CORO TEMÁTICO DE ALTO IMPACTO (CERO CLICHÉS):
- PROHIBIDO reciclar frases genéricas de plantilla como «a saltar / manos arriba y a girar» en todas las canciones.
- El [Chorus] debe nacer 100% del TEMA y PROTAGONISTA de la canción (su sonido real, su objeto, su rutina o su movimiento único).
- Estructura A-A-B-A de exactamente 4 líneas, CADA LÍNEA de **7 a 8 sílabas exactas** (métrica binaria perfecta para cantar afinado a 140 BPM sin tropezar).
- RIMA CONSONANTE LIMPIA y vocales abiertas (a, o, e) al final de línea.
- Incluye una onomatopeya real o llamada-y-respuesta coral breve dentro del coro (ej. «¡Muuu!», «¡Pío, pío!», «¡Grrr!», «¡Plas, plas!», «¡Sí, sí, sí!»).
- El [Chorus] se repite IDÉNTICO las 4 veces para memorización instantánea.

REGLA #2 — PROGRESIÓN NARRATIVA EN 3 VERSOS DISTINTOS (PROHIBIDO REPETIR VERSOS):
- [Verse 1] (3 líneas, 7-9 sílabas, con rima): presenta al protagonista, su detalle visual divertido y su primera acción.
- [Pre-Chorus] (2 líneas): pregunta interactiva directa al niño + respuesta gritada en coro («¿Cómo hace…? ¡…!» / «¿Están listos para empezar? ¡Sííí!»).
- [Verse 2] (3 líneas, 7-9 sílabas, con rima): suma una acción nueva o un amigo (Zuku el Dinobebé) + un giro cómico 100% propio del tema. PROHIBIDO usar 'estatua' si el tema no es de estatuas.
- [Bridge] (2 líneas): juego de contraste dinámico (ej. «¡Muy despacito, sin hacer ruido… / ¡Y ahora muy fuerte, todos unidos!» o pregunta-respuesta con el sonido del protagonista). PROHIBIDO repetir siempre «¡Más rápido, más rápido!».
- [Verse 3] (3 líneas, 7-9 sílabas, 100% DISTINTO de Verse 1 y Verse 2): gran clímax festivo donde se suman Bumba la Elefantita, Kiki el Monito y Lula la Koala junto al protagonista celebrando el aprendizaje o baile final.

REGLA #3 — DICCIONARIO 100% PREESCOLAR Y CANTABLE:
- Palabras cortas, alegres, visuales y fáciles de pronunciar por niños de 2 a 6 años.
- Cero palabras rebuscadas, cero frases largas de más de 9 sílabas, cero anglicismos innecesarios.

REGLA #4 — ESTRUCTURA OBLIGATORIA DE 9 BLOQUES (NUNCA OMITAS [Verse 3]):
[Verse 1], [Pre-Chorus], [Chorus], [Verse 2], [Chorus], [Bridge], [Chorus], [Verse 3], [Chorus].

REGLA #5 — PROHIBICIÓN TOTAL DE FRASES REPETIDAS:

- PROHIBIDO repetir palabras cliché de otras canciones (como 'estatua'). Cada canción debe tener su propio universo temático original y fresco.



REGLA #5 — LENGUAJE:

- Palabras de preescolar, concretas, alegres y cantables. PROHIBIDO vocabulario adulto o raro (desparpajo, quijada, grisácea, abedul, trigal, anaquel, carmesí, etc.).

- NO uses paréntesis. NO pidas suscribirse, comentar ni dar like (COPPA).

- Máximo 7 palabras por línea.



ESTRUCTURA EXACTA DE 9 BLOQUES (29 LÍNEAS):

[Verse 1]

(3 líneas)



[Pre-Chorus]

(2 líneas: pregunta + respuesta o cuenta ¡un, dos, tres!)



[Chorus]

(4 líneas A-A-B-A con el gancho 3+ veces)



[Verse 2]

(3 líneas acumulativas + juego sorpresa)



[Chorus]

(Las mismas 4 líneas exactas del Chorus)



[Bridge]

(2 líneas: ¡más rápido! / ¡todos a gritar!)



[Chorus]

(Las mismas 4 líneas exactas del Chorus)



[Verse 3]

(Las mismas 3 líneas del Verse 2 a toda energía)



[Chorus]

(Las mismas 4 líneas exactas del Chorus)"""





def _llamar_gemini_compositor(prompt_txt, temperature=0.88):

    keys = EL.obtener_gemini_keys()

    if not keys:

        return None

    try:

        from google import genai

        from google.genai import types

    except Exception:

        return None



    for mod_name in CK.GEMINI_MODELS_CHAIN:

        for k in keys[:10]:

            try:

                client = genai.Client(api_key=k, http_options={"api_version": "v1beta", "timeout": 45_000})

                resp = client.models.generate_content(

                    model=mod_name,

                    contents=f"{SYSTEM_COMPOSER_KIDS}\n\n{prompt_txt}",

                    config=types.GenerateContentConfig(temperature=temperature),

                )

                if resp and resp.text and len(resp.text.strip()) > 60:

                    return resp.text.strip()

            except Exception as e:

                if "404" in str(e) or "NOT_FOUND" in str(e):

                    break

                continue

    return None





def _componer_semilla_tematica_inteligente(title: str, idea: str, personaje_nombre: str = "Zuku") -> str:

    """

    Compositor temático determinista de alta diversión para respaldo instantáneo si no hay red,

    adaptando protagonista, accesorio cómico, onomatopeya y coreografía al tema pedido.

    """

    corpus = _norm_simple(f"{title} {idea}")

    if any(k in corpus for k in ("diente", "cepill", "muela", "espuma")):

        return CANON_SONGBOOK_KIDS[1]["lyrics"]

    if any(k in corpus for k in ("granja", "vaca", "pollito", "orquesta")):

        return CANON_SONGBOOK_KIDS[2]["lyrics"]

    if any(k in corpus for k in ("tren", "chu-chu", "compartir")):

        return CANON_SONGBOOK_KIDS[3]["lyrics"]

    if any(k in corpus for k in ("contar", "numero", "uno, dos", "diez")):

        return CANON_SONGBOOK_KIDS[4]["lyrics"]

    if any(k in corpus for k in ("por favor", "gracias", "magica")):

        return CANON_SONGBOOK_KIDS[5]["lyrics"]

    if any(k in corpus for k in ("vocal", "a, e, i", "mochila")):

        return CANON_SONGBOOK_KIDS[6]["lyrics"]

    if any(k in corpus for k in ("dino", "ukelele", "rock")):

        return CANON_SONGBOOK_KIDS[7]["lyrics"]

    if any(k in corpus for k in ("fruta", "manzana", "banana", "plátano", "platano", "fresa")):

        return CANON_SONGBOOK_KIDS[8]["lyrics"]

    if any(k in corpus for k in ("guardar", "ordenar", "juguete")):

        return CANON_SONGBOOK_KIDS[9]["lyrics"]

    if any(k in corpus for k in ("respir", "flor", "velita", "calma", "enojo")):

        return CANON_SONGBOOK_KIDS[10]["lyrics"]

    if any(k in corpus for k in ("pato", "patit", "pipa", "agua", "chapot")):

        return CANON_SONGBOOK_KIDS[11]["lyrics"]

    if any(k in corpus for k in ("mano", "jabon", "burbuja", "limpi")):

        return CANON_SONGBOOK_KIDS[12]["lyrics"]

    if any(k in corpus for k in ("color", "pintar", "crayon")):

        return CANON_SONGBOOK_KIDS[13]["lyrics"]

    if any(k in corpus for k in ("dormir", "cuna", "noche", "algodon")):

        return CANON_SONGBOOK_KIDS[15]["lyrics"]

    if any(k in corpus for k in ("sapo", "sapito", "rana", "ranita", "croac")):

        return CANON_SONGBOOK_KIDS[0]["lyrics"]



    # Protagonista personalizado a partir del título o idea

    protag = personaje_nombre.split()[0] if personaje_nombre else "Zuku"

    ono = "¡Yupi, yupi"

    if "perr" in corpus:

        protag, ono = "el perrito saltarín", "¡Guau, guau"

    elif "gat" in corpus:

        protag, ono = "el gatito bailarín", "¡Miau, miau"

    elif "mon" in corpus:

        protag, ono = "el monito saltarín", "¡Uah, uah"

    elif "cangrej" in corpus:

        protag, ono = "el cangrejito bailarín", "¡Clac, clac"



    hook = ono.replace("¡", "").strip() or "Yupi, yupi"

    return f"""[Verse 1]

Brilla el sol en el jardín

Sale {protag} feliz

Con sus botas a bailar



[Pre-Chorus]

¿Están listos para saltar?

¡Sííí, un, dos, tres, ya!



[Chorus]

¡{hook}, a saltar!

¡{hook}, a saltar!

¡Manos arriba y a girar!

¡{hook}, sin parar!



[Verse 2]

Llega el pato a jugar

Y la vaca quiere entrar

¡Si digo estatua, quieto estás!



[Chorus]

¡{hook}, a saltar!

¡{hook}, a saltar!

¡Manos arriba y a girar!

¡{hook}, sin parar!



[Bridge]

¡Más rápido, más rápido!

¡Ahora todos a gritar!



[Chorus]

¡{hook}, a saltar!

¡{hook}, a saltar!

¡Manos arriba y a girar!

¡{hook}, sin parar!



[Verse 3]

Llega el pato a jugar

Y la vaca quiere entrar

¡Si digo estatua, quieto estás!



[Chorus]

¡{hook}, a saltar!

¡{hook}, a saltar!

¡Manos arriba y a girar!

¡{hook}, sin parar!"""





def inventar_idea_cancion_ia(estilo_musical="fiesta_plim_plim", modo_diversion="aceleron_plim_plim"):

    existentes = ", ".join(c["title"] for c in cargar_cancionero()[:18])

    est_obj = ESTILOS_MUSICALES_KIDS.get(estilo_musical, ESTILOS_MUSICALES_KIDS["fiesta_plim_plim"])

    modo_obj = MODOS_DIVERSION_KIDS.get(modo_diversion, MODOS_DIVERSION_KIDS["aceleron_plim_plim"])

    prompt = (

        f"Inventa una IDEA 100% ORIGINAL, SÚPER RÁPIDA, ALEGRE, FESTIVA, INTERACTIVA y viral en YouTube Kids y un TÍTULO explosivo (3 a 6 palabras) "

        f"para una canción infantil bailable al estilo de «El Payaso Plim Plim» y «Chu Chu Ua» dentro del estilo: {est_obj['nombre']}.\n"

        f"MODO DE JUEGO / DIVERSIÓN: {modo_obj['nombre']} — {modo_obj['instruccion']}\n"

        f"TÍTULOS YA EXISTENTES (NO REPETIR): {existentes}\n\n"

        f"La idea debe basarse en una TEMÁTICA CON ALTA BÚSQUEDA REAL DE PADRES en YouTube Kids (animales populares, sonidos de la granja/selva, colores, números, partes del cuerpo, vehículos o rutinas diarias como bañarse, comer, dormir o jugar).\n"

        f"PROHIBIDO inventar palabras sin sentido al inicio del título (nada de 'Poki-pán', 'Jupa-jupa' ni 'Tiki-tán'). El TÍTULO debe ser claro, buscable, adorable y de 3 a 6 palabras (ej. 'El Baile del Elefante Alegre', 'Los Sonidos de los Animales', 'El Conejito y los Colores').\n"

        f"Incluye una onomatopeya real y divertida dentro de la canción, una pregunta-respuesta para que los niños contesten gritando y una coreografía clara.\n"

        f"Responde EXACTAMENTE en 2 líneas con este formato:\n"

        f"TITULO: [Título original súper alegre y pegadizo en español]\n"

        f"IDEA: [Descripción festiva y concreta del protagonista, su accesorio cómico, onomatopeya y baile rápido en 1 frase de 18 a 30 palabras]"

    )

    raw = _llamar_gemini_compositor(prompt, temperature=0.92)

    if raw:

        tit, idea = "", ""

        for ln in raw.splitlines():

            cl = ln.replace("**", "").strip()

            if cl.upper().startswith("TITULO:") or cl.upper().startswith("TÍTULO:"):

                tit = re.sub(r"\.+$", "", cl.split(":", 1)[1].strip().strip('"').strip("'")).strip()

            elif cl.upper().startswith("IDEA:"):

                idea = cl.split(":", 1)[1].strip().strip('"').strip("'")

        if idea:

            return {

                "title": tit or "¡Fiesta Saltarina con la Pandilla!",

                "idea": idea,

                "estilo_musical": estilo_musical,

                "modo_diversion": modo_diversion,

            }



    candidatos = [c for c in CHISPAS_MUSICALES_KIDS if c[0] == estilo_musical] or CHISPAS_MUSICALES_KIDS

    est_rnd, tit_rnd, idea_rnd = random.choice(candidatos)

    return {

        "title": tit_rnd,

        "idea": idea_rnd,

        "estilo_musical": estilo_musical or est_rnd,

        "modo_diversion": modo_diversion,

    }





def _extraer_titulo_tema_letra_raw(raw_txt: str, default_title: str, default_theme: str) -> tuple[str, str, str]:

    title_out = default_title

    theme_out = default_theme

    lyric_lines = []

    in_lyrics = False

    for ln in str(raw_txt or "").splitlines():

        cl = ln.replace("**", "").strip()

        if cl.upper().startswith(("TITULO:", "TÍTULO:")) and not in_lyrics:

            t_cand = re.sub(r"\.+$", "", cl.split(":", 1)[1].strip().strip('"').strip("'")).strip()

            if t_cand:

                title_out = t_cand

        elif cl.upper().startswith("TEMA:") and not in_lyrics:

            th_cand = cl.split(":", 1)[1].strip()

            if th_cand:

                theme_out = th_cand

        elif cl.upper().startswith("LETRA:"):

            in_lyrics = True

        elif cl.startswith("[") or in_lyrics:

            in_lyrics = True

            if not cl.startswith("```"):

                lyric_lines.append(ln)

    lyrics_raw = formatear_letra_yue2("\n".join(lyric_lines), max_chars=2800)

    full_norm, _, _ = estructurar_letra_2_minutos_actos(lyrics_raw, title_out)

    return title_out, theme_out, full_norm





def componer_cancion_ia(

    idea="",

    title="",

    estilo_musical="fiesta_plim_plim",

    estilo_visual="3d_pixar",

    personaje_lider="lilo",

    modo_diversion="aceleron_plim_plim",

    auto_save=True,

):

    idea = (idea or "").strip()

    title = re.sub(r"\.+$", "", (title or "").strip()).strip()

    if estilo_musical not in ESTILOS_MUSICALES_KIDS:

        estilo_musical = "fiesta_plim_plim"

    if not idea and not title:

        insp = inventar_idea_cancion_ia(estilo_musical, modo_diversion=modo_diversion)

        idea = insp["idea"]

        title = insp["title"]

    elif not idea and title:

        idea = f"Fiesta musical infantil súper rápida, alegre, bailable e interactiva estilo Plim Plim sobre: {title}"



    est_obj = ESTILOS_MUSICALES_KIDS.get(estilo_musical, ESTILOS_MUSICALES_KIDS["fiesta_plim_plim"])

    modo_obj = MODOS_DIVERSION_KIDS.get(modo_diversion, MODOS_DIVERSION_KIDS["aceleron_plim_plim"])

    pers_map = D.personajes()

    p_obj = pers_map.get(personaje_lider) or pers_map.get("lilo") or {"nombre": "Zuku el Dinobebé"}



    prompt = (
        f"Compón una CANCIÓN INFANTIL TRADICIONAL Y SÚPER ALEGRE PARA PREESCOLAR (estilo exacto de 'El Payaso Plim Plim', 'Luli Pampín', 'Cantajuego' y 'La Granja de Zenón').\n\n"
        f"TÍTULO SUGERIDO: {title or '(Invéntalo en la primera línea como TITULO: ...)'}\n"
        f"TEMA / ACCIONES / PERSONAJES: {idea}\n"
        f"MODO DE DIVERSIÓN: {modo_obj['nombre']} — {modo_obj['instruccion']}\n"
        f"ESTILO MUSICAL: {est_obj['nombre']} ({est_obj['bpm']} BPM, {est_obj['key']})\n"
        f"PERSONAJE AMIGO: {p_obj['nombre']}\n\n"
        f"REGLAS OBLIGATORIAS DE HIT INFANTIL:\n"
        f"1. LA VOZ DEBE EMPEZAR EN EL SEGUNDO 0: Incluye la sección [Intro] con entrada cantada/hablada de inmediato (2-3 líneas cortas y enérgicas). REGLA ESTRICTA: PROHIBIDO usar la frase cliché y repetitiva '¡Hola amiguitos! Vamos todos a cantar'. La apertura DEBE SER 100% TEMÁTICA Y FRESCA según el tema o personaje (ej: onomatopeyas del animalito, pregunta divertida, llamada de juego o conteo rítmico: '¡Chu-chu, pasajeros al tren!', '¿Quién tiene sueño en la granja?', '¡Música arriba, palmas al compás!').\n"
        f"2. CERO POP ADULTO, CERO SYNTH: Es música infantil acústica, festiva, con bombo infantil, palmas en 2 y 4, xilófono de madera, marimba y trompetitas alegres.\n"
        f"3. CERO FÓRMULAS REPETIDAS: PROHIBIDO poner 'tocando una estrella' o 'la tarde es más bella'. Cada verso debe hablar específicamente del tema real de la canción con palabras divertidas, onomatopeyas y movimientos.\n\n"
        f"Formato de respuesta obligatorio:\n"
        f"TITULO: [Título súper pegadizo]\n"
        f"TEMA: [Resumen de 1 frase del juego y enseñanza]\n"
        f"LETRA:\n"
        f"[Intro]\n"
        f"(2 o 3 líneas originales, enérgicas y temáticas desde el segundo 0, NUNCA 'hola amiguitos vamos a cantar')\n\n"
        f"[Verse 1]\n"
        f"(3 líneas rítmicas describiendo los personajes y el tema)\n\n"
        f"[Pre-Chorus]\n"
        f"(2 líneas con preparativos o palmas: ¡clap, clap!)\n\n"
        f"[Chorus]\n"
        f"(4 líneas súper pegadizas y alegres de cantar y bailar)\n\n"
        f"[Verse 2]\n"
        f"(3 líneas con coreografía, pasos de animales o juego divertido)\n\n"
        f"[Chorus]\n"
        f"(las mismas 4 líneas del coro)\n\n"
        f"[Bridge]\n"
        f"(2 líneas de acelerón o pausa cómica: ¡Atención amiguitos! ¡Ahora más rápido a saltar!)\n\n"
        f"[Chorus]\n"
        f"(las mismas 4 líneas del coro)\n\n"
        f"[Outro]\n"
        f"¡Qué divertido bailar juntos!\n"
        f"¡Hasta la próxima amiguitos, adiós!\n"
    )



    best_lyrics = ""

    best_title = title

    best_theme = idea

    best_eval = None



    for take in range(3):

        raw = _llamar_gemini_compositor(prompt, temperature=0.86 + take * 0.05)

        if raw and "[verse" in raw.lower() and "[chorus" in raw.lower():

            t_cand, th_cand, lyr_cand = _extraer_titulo_tema_letra_raw(raw, title, idea)

            ev = evaluar_diversion_letra_kids(lyr_cand, t_cand)

            if best_eval is None or ev["score"] > best_eval["score"]:

                best_lyrics, best_title, best_theme, best_eval = lyr_cand, t_cand, th_cand, ev

            if ev["score"] >= 90 and not ev["palabras_raras"]:

                break



    # Pulido viral automático: si el coro aún no es «para cantar mil veces», se reescribe con los consejos del analizador

    if best_lyrics and best_eval and best_eval.get("viral", {}).get("viral_score", 100) < 85:

        consejos = "\n".join(f"- {c}" for c in best_eval["viral"].get("consejos", []))

        prompt_fix = (

            f"Esta canción infantil está bien pero su CORO aún no es lo bastante pegadizo para volverse viral.\n"

            f"TÍTULO: {best_title}\nTEMA: {best_theme}\n\nLETRA ACTUAL:\n{best_lyrics}\n\n"

            f"CORRIGE EXACTAMENTE ESTO aplicando la FÓRMULA HIT VIRAL v5:\n{consejos}\n"

            f"Mantén la historia y los 9 bloques. Puedes ajustar el título para que contenga el gancho.\n\n"

            f"Formato de respuesta:\nTITULO: ...\nTEMA: ...\nLETRA:\n[Verse 1]..."

        )

        raw_fix = _llamar_gemini_compositor(prompt_fix, temperature=0.8)

        if raw_fix and "[verse" in raw_fix.lower() and "[chorus" in raw_fix.lower():

            t_fx, th_fx, lyr_fx = _extraer_titulo_tema_letra_raw(raw_fix, best_title, best_theme)

            ev_fx = evaluar_diversion_letra_kids(lyr_fx, t_fx)

            if ev_fx["score"] > best_eval["score"] and not ev_fx["palabras_raras"]:

                best_lyrics, best_title, best_theme, best_eval = lyr_fx, t_fx, th_fx, ev_fx



    if not best_lyrics or len(best_lyrics) < 180:

        best_title = best_title or f"¡Fiesta Bailarina con {p_obj['nombre']}!"

        best_lyrics = _componer_semilla_tematica_inteligente(best_title, best_theme, p_obj["nombre"])

        best_eval = evaluar_diversion_letra_kids(best_lyrics, best_title)



    best_title = re.sub(r"\.+$", "", best_title or "La Fiesta del Isla Melodía").strip()

    saved_entry = None

    if auto_save:

        saved_entry = guardar_cancion_en_catalogo(

            title=best_title,

            theme=best_theme,

            lyrics=best_lyrics,

            estilo_musical=estilo_musical,

            estilo_visual=estilo_visual,

            personaje_lider=personaje_lider,

        )

        best_title = saved_entry["title"]

    return {

        "title": best_title,

        "theme": best_theme,

        "lyrics": best_lyrics,

        "chars": len(best_lyrics),

        "estilo_musical": estilo_musical,

        "estilo_visual": estilo_visual,

        "personaje_lider": personaje_lider,

        "modo_diversion": modo_diversion,

        "evaluacion": best_eval,

        "song": saved_entry,

    }





def mejorar_letra_ia(

    lyrics_text: str,

    title: str = "",

    theme: str = "",

    estilo_musical: str = "fiesta_plim_plim",

    personaje_lider: str = "lilo",

    modo_diversion: str = "aceleron_plim_plim",

) -> dict:

    """

    Toma una letra existente (o borrador del usuario) y la transforma en un Hit Infantil

    súper rápido, alegre, festivo y pegadizo estilo El Payaso Plim Plim.

    """

    modo_obj = MODOS_DIVERSION_KIDS.get(modo_diversion, MODOS_DIVERSION_KIDS["aceleron_plim_plim"])

    pers_map = D.personajes()

    p_obj = pers_map.get(personaje_lider) or pers_map.get("lilo") or {"nombre": "Zuku el Dinobebé"}



    prompt = (

        f"Mejora y potencia al máximo esta letra de canción infantil en español para que sea 10 VECES MÁS RÁPIDA, ALEGRE, "

        f"FESTIVA, BAILABLE y EMOCIONANTE para niños de 2 a 6 años (estilo El Payaso Plim Plim / Chu Chu Ua).\n\n"

        f"TÍTULO ACTUAL: {title}\n"

        f"TEMA: {theme or title}\n"

        f"MODO DE DIVERSIÓN A INYECTAR: {modo_obj['nombre']} — {modo_obj['instruccion']}\n"

        f"PERSONAJE AMIGO: {p_obj['nombre']}\n\n"

        f"LETRA BORRADOR A MEJORAR:\n{lyrics_text}\n\n"

        f"INSTRUCCIONES DE MEJORA OBLIGATORIAS:\n"

        f"1. Acorta las líneas a versos ágiles de 5 a 8 sílabas llenos de acción y alegría.\n"

        f"2. Crea un GANCHO-FIRMA nuevo de 2-4 sílabas que aparezca 3+ veces en cada [Chorus] y dentro del TÍTULO; coro A-A-B-A (línea 2 idéntica a la 1).\n"

        f"3. Agrega una pregunta-respuesta para que los niños contesten gritando; en [Verse 2] suma un nuevo amigo o acción (acumulativo) y un juego sorpresa ('¡Si digo estatua, quieto estás!'); en [Bridge] sube la emoción ('¡Más rápido, más rápido!').\n"

        f"4. Devuelve la letra en la estructura exacta de 9 bloques ([Verse 1], [Pre-Chorus], [Chorus], [Verse 2], [Chorus], [Bridge], [Chorus], [Verse 3], [Chorus]).\n\n"

        f"Formato de respuesta:\n"

        f"TITULO: {title or '[Título mejorado]'}\n"

        f"TEMA: {theme or '[Tema mejorado]'}\n"

        f"LETRA:\n[Verse 1]..."

    )



    raw = _llamar_gemini_compositor(prompt, temperature=0.88)

    if raw and "[verse" in raw.lower() and "[chorus" in raw.lower():

        t_out, th_out, lyr_out = _extraer_titulo_tema_letra_raw(raw, title, theme or title)

    else:

        lyr_out = _componer_semilla_tematica_inteligente(title, f"{theme} {lyrics_text}", p_obj["nombre"])

        t_out, th_out = title or "Fiesta Divertida", theme or title



    t_out = re.sub(r"\.+$", "", t_out).strip()

    ev = evaluar_diversion_letra_kids(lyr_out, t_out)

    return {

        "title": t_out,

        "theme": th_out,

        "lyrics": lyr_out,

        "evaluacion": ev,

    }





def _mtime_seguro(p: Path) -> int:

    try:

        return int(p.stat().st_mtime) if p and p.exists() else 1

    except Exception:

        return 1





def listar_canciones_producidas():

    CANCIONES_SALIDA_DIR.mkdir(parents=True, exist_ok=True)

    items = []

    dirs_cand = []

    for d in CANCIONES_SALIDA_DIR.iterdir():

        if not d.is_dir() or d.name.upper() == "IMAGENES" or d.name.startswith("_"):

            continue

        v16_chk = (d / "video_youtube_16_9.mp4") if (d / "video_youtube_16_9.mp4").exists() else (d / "1_VIDEOCLIP_OFICIAL_16_9.mp4")

        if not v16_chk.exists():

            continue

        dirs_cand.append((d, _mtime_seguro(v16_chk)))



    for d, ts_v16 in sorted(dirs_cand, key=lambda x: x[1], reverse=True):

        meta_f = (d / "metadata_release.json") if (d / "metadata_release.json").exists() else (d / "metadata_cancion_kids.json")

        meta = D.rjson(meta_f, {}) or {}

        if meta.get("tipo_contenido") == "episodio_largo":

            continue

        rel_info = meta.get("release_info", {}) or {}

        v16 = (d / "video_youtube_16_9.mp4") if (d / "video_youtube_16_9.mp4").exists() else (d / "1_VIDEOCLIP_OFICIAL_16_9.mp4")

        v916 = (d / "video_shorts_9_16.mp4") if (d / "video_shorts_9_16.mp4").exists() else (d / "2_SHORT_MUSICAL_9_16.mp4")

        th16 = (d / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg") if (d / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg").exists() else (d / "3_MINIATURA_YOUTUBE_16_9.jpg")

        cd11 = (d / "PORTADA_ALBUM_CD_KIDS.jpg") if (d / "PORTADA_ALBUM_CD_KIDS.jpg").exists() else (d / "5_PORTADA_ALBUM_CD_1_1.jpg")

        aud_wav = (d / "4_AUDIO_MASTER_ESTUDIO.wav") if (d / "4_AUDIO_MASTER_ESTUDIO.wav").exists() else (d / "6_AUDIO_MASTER_ESTUDIO.wav")

        ficha_f = (d / "FICHA_PUBLICACION_YOUTUBE_REDES.txt") if (d / "FICHA_PUBLICACION_YOUTUBE_REDES.txt").exists() else (d / "8_FICHA_YOUTUBE_KIDS_Y_REDES.txt")

        copiar_f = d / "6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt"

        letra_f = (d / "5_LETRA_COMPLETA.txt") if (d / "5_LETRA_COMPLETA.txt").exists() else (d / "7_LETRA_CANTADA_COMPLETA.txt")



        slug = d.name

        th916_vertical = D.IMAGENES_PARA_SUBIR / slug / "PORTADA_SHORT_9_16.jpg"

        if th916_vertical.exists():

            thumb_9_16_url = f"/videos_para_subir/IMAGENES/{slug}/PORTADA_SHORT_9_16.jpg?t={_mtime_seguro(th916_vertical)}"

        elif cd11.exists():

            thumb_9_16_url = f"/videos_para_subir/{slug}/{cd11.name}?t={_mtime_seguro(cd11)}"

        elif th16.exists():

            thumb_9_16_url = f"/videos_para_subir/{slug}/{th16.name}?t={_mtime_seguro(th16)}"

        else:

            thumb_9_16_url = None



        title_val = meta.get("title") or meta.get("titulo") or rel_info.get("track_title") or slug.replace("_", " ")

        dur_val = meta.get("duration") or meta.get("duracion_segundos") or rel_info.get("duration_seconds") or 0

        if (not dur_val or float(dur_val) <= 0) and aud_wav.exists():

            try:

                import wave

                with wave.open(str(aud_wav), 'rb') as _wf:

                    dur_val = _wf.getnframes() / float(_wf.getframerate())

            except Exception:

                pass

        items.append({

            "slug": slug,

            "title": title_val,

            "theme": meta.get("theme") or rel_info.get("theme", ""),

            "estilo_musical": meta.get("estilo_musical", "fiesta_plim_plim"),

            "estilo_nombre": meta.get("estilo_nombre") or rel_info.get("genre", "Fiesta Infantil Plim Plim"),

            "estilo_visual": meta.get("estilo_visual", "3d_pixar"),

            "personaje_lider": meta.get("personaje_lider", "lilo"),

            "modo_diversion": meta.get("modo_diversion", "aceleron_plim_plim"),

            "bpm": meta.get("bpm") or rel_info.get("bpm", 134),

            "key": meta.get("key") or rel_info.get("key", "C Major"),

            "duration": round(float(dur_val), 1),

            "motor_audio": meta.get("motor_audio") or rel_info.get("ai_disclosure", {}).get("composition_tools", "Hugging Face Studio IA"),

            "video_16_9": f"/videos_para_subir/{slug}/{v16.name}?t={ts_v16}" if v16.exists() else None,

            "video_9_16": f"/videos_para_subir/{slug}/{v916.name}?t={_mtime_seguro(v916)}" if v916.exists() else None,

            "thumb_16_9": f"/videos_para_subir/{slug}/{th16.name}?t={_mtime_seguro(th16)}" if th16.exists() else None,

            "thumb_9_16": thumb_9_16_url,

            "cover_cd": f"/videos_para_subir/{slug}/{cd11.name}?t={_mtime_seguro(cd11)}" if cd11.exists() else None,

            "audio_url": f"/videos_para_subir/{slug}/{aud_wav.name}?t={_mtime_seguro(aud_wav)}" if aud_wav.exists() else None,

            "lyrics": meta.get("lyrics") or D.rtext(letra_f),

            "ficha_youtube": D.rtext(copiar_f) or D.rtext(ficha_f),

            "carpeta": str(d),

        })

    return items





def _es_cancion_producida(c: dict, producidas: list) -> tuple[bool, str]:

    """Determina con alta robustez si una canción del catálogo ya fue producida y entregada en videos para subir."""

    import unicodedata

    def _norm_s(s):

        if not s:

            return ""

        norm = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode('ascii').lower()

        return re.sub(r"[^a-z0-9]", "", norm)



    cn = _norm_s(c.get("title", ""))

    c_clean = unicodedata.normalize('NFKD', str(c.get("title", ""))).encode('ascii', 'ignore').decode('ascii').lower()

    c_words = set(re.findall(r"[a-z]{4,}", c_clean))

    distintivas = (

        "roqui", "trencito", "chucu", "granja", "vocales", "cochecito",

        "orquesta", "sapito", "cepilla", "ukelele", "frutas", "mochila",

        "estatua", "estrellita", "patito", "manitas", "abejita"

    )

    for p in producidas:

        pn = _norm_s(p.get("title", ""))

        ps = _norm_s(p.get("slug", ""))

        if cn and len(cn) >= 6 and (cn == pn or cn in pn or pn in cn or cn in ps):

            return True, p.get("slug", "")

        p_clean = unicodedata.normalize('NFKD', str(p.get("title", "")) + " " + str(p.get("slug", ""))).encode('ascii', 'ignore').decode('ascii').lower()

        p_words = set(re.findall(r"[a-z]{4,}", p_clean))

        if any(k in c_words and k in p_words for k in distintivas):

            return True, p.get("slug", "")

    return False, ""





def estado_catalogo_completo():

    catalogo = cargar_cancionero()

    producidas = listar_canciones_producidas()

    out_cat = []

    for c in catalogo:

        es_prod, slug_prod = _es_cancion_producida(c, producidas)

        est_info = ESTILOS_MUSICALES_KIDS.get(c.get("estilo_musical", "fiesta_plim_plim"), ESTILOS_MUSICALES_KIDS["fiesta_plim_plim"])

        ev = evaluar_diversion_letra_kids(c.get("lyrics", ""), c.get("title", ""))

        out_cat.append({

            **c,

            "estilo_nombre": est_info["nombre"],

            "produced": bool(es_prod),

            "slug_producido": slug_prod,

            "lyrics_length": len(c.get("lyrics", "")),

            "evaluacion": ev,

        })

    pendientes = [x for x in out_cat if not x["produced"]]

    listas = [x for x in out_cat if x["produced"]]

    return {

        "total_catalog": len(out_cat),

        "total_produced": len(producidas),

        "total_pending": len(pendientes),

        "catalog": out_cat,

        "pending_catalog": pendientes,

        "produced_catalog": listas,

        "produced_songs": producidas,

        "estilos_musicales": ESTILOS_MUSICALES_KIDS,

        "modos_diversion": MODOS_DIVERSION_KIDS,

    }


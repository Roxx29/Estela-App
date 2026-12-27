"""Latido: letra en tipografía cinética, una línea grande que se mueve con la música (sin Qt).

Todo sale de la posición de la canción (tiempo desde la palabra y desde la línea): pausa,
saltos y desfase no dan tirones. Los desplazamientos van en "em" (fracción del tamaño de letra).
"""
import math

# "ribbon" con ribbon.py, "nyc" con nyc.py, "neon" con neon.py; los demás desde "terminal", con módulo propio
# (lógica sin Qt en <estilo>.py y pintura en <estilo>_view.py, registrada en vistas.py)
STYLES = ("constellation", "kinetic", "ribbon", "nyc", "neon", "terminal", "ink", "vinyl", "aurora", "poster", "dust",
          "tide", "glass", "chalk", "origami", "lava",
          "cubes", "fireworks", "marquee", "arcade", "comic", "hologram", "flap", "garden", "storm", "stitch",
          "eclipse", "lantern", "laser", "ransom", "frost", "noir", "prism", "blueprint", "tunnel", "chrome")
STYLE_NAMES = {"constellation": "Constelación", "kinetic": "Latido", "ribbon": "Cinta", "nyc": "Nueva York",
               "neon": "Neón", "terminal": "Terminal", "ink": "Tinta", "vinyl": "Vinilo", "aurora": "Aurora",
               "poster": "Cartel", "dust": "Polvo", "tide": "Marea", "glass": "Vitral", "chalk": "Pizarra",
               "origami": "Origami", "lava": "Lava", "cubes": "Cubos", "fireworks": "Fuegos",
               "marquee": "Marquesina", "arcade": "Arcade", "comic": "Cómic", "hologram": "Holograma", "flap": "Tablero",
               "garden": "Jardín", "storm": "Tormenta", "stitch": "Bordado",
               "eclipse": "Eclipse", "lantern": "Farolillos", "laser": "Láser", "ransom": "Recortes",
               "frost": "Escarcha", "noir": "Cine negro", "prism": "Prisma", "blueprint": "Plano", "tunnel": "Túnel",
               "chrome": "Cromo"}
PAPER = {"ribbon", "ink"}  # fondo claro: acabado, dock y avisos en modo papel
FLAT = PAPER | {"poster", "chalk", "origami", "arcade", "comic", "marquee", "flap", "stitch",
                 "ransom", "blueprint", "noir"}  # sin resplandor de luz (papel o color plano)
# dos efectos por ambiente; cada línea elige uno con su semilla
EFFECTS = {"calm": ("rise", "sweep"), "normal": ("pop", "wave"), "intense": ("zoom", "fall")}
LINE_IN = 0.25  # entrada de la línea
PENDING_ALPHA = 0.30  # suena 100 %, cantadas ~55 %, pendientes 30 %
BEAT = 0.10  # tope del golpe en la palabra que suena (un solo canal)


# publicados: los únicos que ven el menú, la tecla L, el mando, Automático y Loco. Los demás siguen en el código
# y salen poco a poco: añadir su clave aquí.
PUBLISHED = STYLES  # rama estela-todos: todos visibles
# "auto": el estilo lo decide el género; "loco": salta entre los publicados según la música (loco.py)
SETTINGS = ("auto",) + PUBLISHED + ("loco",)
SETTING_NAMES = {"auto": "Automático (según el género)", **STYLE_NAMES, "loco": "Loco (cambia con la música)"}
# géneros de iTunes (tienda de EE. UU., en inglés) → estilo; gana el primero que coincide: lo más concreto
# primero ("k-pop" antes que "pop", "synth" antes que "pop", "indie pop" antes que "indie")
GENRES = (("tunnel", ("hardstyle", "eurodance", "psytrance")),  # antes que "dance" y "trance"
          ("laser", ("rave", "big room", "electro house")),  # antes que "house"
          ("prism", ("synthwave", "nu-disco")),  # antes que "synth" y "disco"
          ("chrome", ("y2k", "electroclash")),
          ("eclipse", ("darkwave", "gothic")),
          ("lantern", ("mandopop", "cantopop", "c-pop")),  # antes que "pop"
          ("ransom", ("garage", "post-punk", "noise")),  # antes que "punk"
          ("frost", ("shoegaze", "nordic", "winter")),
          ("noir", ("trip-hop", "lounge", "torch")),
          ("blueprint", ("math rock", "post-rock", "instrumental")),  # antes que "rock"
          ("nyc", ("hip-hop", "rap")),
          ("arcade", ("video game", "chiptune", "hyperpop")),  # antes que "pop" y que las bandas sonoras
          ("hologram", ("trance", "future", "vaporwave", "chillwave")),  # "chillwave" antes que "chill"
          ("comic", ("punk", "ska", "novelty")),
          ("storm", ("metal", "hard rock", "thrash")),
          ("marquee", ("musical", "show tunes", "cabaret", "swing", "big band", "rockabilly", "rock & roll")),
          ("fireworks", ("holiday", "christmas", "salsa", "merengue", "samba")),
          ("cubes", ("house", "breakbeat", "minimal")),
          ("flap", ("britpop", "new wave", "soft rock", "adult contemporary")),
          ("garden", ("classical crossover", "romantic", "ballad", "balada")),
          ("stitch", ("country", "regional", "americana", "bluegrass", "ranchera", "corrido")),
          ("kinetic", ("reggaeton",)),  # antes que "reggae" (Marea), que es subcadena
          ("origami", ("j-pop", "french pop", "anime")),
          ("poster", ("k-pop", "indie pop", "electropop", "art pop", "dance pop")),
          ("glass", ("christian", "gospel", "opera")),
          ("chalk", ("children", "singer/songwriter", "acoustic")),
          ("dust", ("soundtrack", "score", "trap", "dubstep", "drum", "experimental", "idm")),
          ("lava", ("psychedelic", "funk", "disco")),
          ("terminal", ("industrial", "grunge", "emo", "alternative")),
          ("ribbon", ("r&b", "indie", "lo-fi")),  # "R&B/Soul": Cinta; "lo-fi chill" es lo-fi antes que chill
          ("tide", ("reggae", "tropical", "surf", "chill", "bossa")),
          ("vinyl", ("jazz", "blues", "motown")),
          ("neon", ("electronic", "dance", "edm", "synth", "techno")),
          ("ink", ("folk", "vocal", "flamenco", "bolero")),
          ("aurora", ("ambient", "new age", "meditation", "easy listening")),
          ("kinetic", ("pop", "latin", "urbano", "rock")),
          ("constellation", ("classical", "world")))


def next_style(s):
    return SETTINGS[(SETTINGS.index(s) + 1) % len(SETTINGS)] if s in SETTINGS else SETTINGS[0]


def style_for(genre, pool=PUBLISHED):
    """Estilo (de `pool`) para un género de iTunes; None si no hay género o no se reconoce."""
    g = (genre or "").lower()
    return next((style for style, words in GENRES if style in pool and any(w in g for w in words)), None) if g else None


def pick(seed, mood):
    group = EFFECTS.get(mood, EFFECTS["normal"])
    return group[seed % len(group)]


def wrap(widths, space, max_w):
    """Reparte palabras en filas que no pasen de max_w; [[índices], …]. Una palabra larga va sola."""
    rows, row, x = [], [], 0.0
    for i, w in enumerate(widths):
        need = w if not row else x + space + w
        if row and need > max_w:
            rows.append(row)
            row, need = [], w
        row.append(i)
        x = need
    if row:
        rows.append(row)
    return rows


def _clamp(v):
    return max(0.0, min(1.0, v))


def _out_cubic(t):
    return 1 - (1 - t) ** 3


def _smooth(t):
    return t * t * (3 - 2 * t)


def _out_back(t, c=1.70158):
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def word_state(effect, i, tw, dur, line_age, energy=0.0, beat=0.0, now=0.0):
    """(dy en em, escala, opacidad, relleno) de la palabra i.

    tw: segundos desde que empieza la palabra (negativo = aún no cantada). dur: lo que dura.
    relleno: 0..1 del barrido (solo "sweep"; None en los demás).
    """
    k = _clamp(line_age / LINE_IN)  # la línea entra subiendo y apareciendo
    dy, scale = 0.35 * (1 - _out_cubic(k)), 1.0
    alpha = k * (1.0 if tw >= 0 else PENDING_ALPHA)
    fill = None
    a = _clamp(tw / 0.4) if tw >= 0 else 0.0
    if effect == "rise":  # las pendientes esperan un poco más abajo y suben al cantarse
        dy += 0.15 * (1 - _out_cubic(a))
    elif effect == "sweep":  # karaoke: se rellena de izquierda a derecha durante la palabra
        fill = _clamp(tw / max(dur, 0.15)) if tw >= 0 else 0.0
        alpha = k
    elif effect == "pop" and tw >= 0:  # anticipación 0,94 (50 ms), salto a 1,12 y asiento suave a 1
        if tw < 0.05:
            scale = 1 - 0.06 * _smooth(tw / 0.05)
        elif tw < 0.13:
            scale = 0.94 + 0.18 * _out_cubic((tw - 0.05) / 0.08)
        else:
            scale = 1.12 - 0.12 * _smooth(_clamp((tw - 0.13) / 0.14))
    elif effect == "wave":  # vaivén suave de toda la línea; más amplio con más energía
        dy -= (0.03 + 0.08 * energy) * math.sin(2 * math.pi * 0.5 * now - 0.6 * i)
    elif effect == "zoom" and tw >= 0:  # impacto: llega de 1,25, se pasa un poco (0,98) y asienta
        scale = 1.25 - 0.25 * _out_back(_clamp(tw / 0.22), 1.4)
        alpha *= _clamp(tw / 0.06)
    elif effect == "fall":  # cascada: cada palabra cae a su sitio, escalonadas (como mucho 0,35 s de espera)
        f = _clamp((line_age - min(0.06 * i, 0.35)) / 0.35)
        dy -= 0.6 * (1 - _out_back(f))
        alpha *= _clamp(f * 3)
    if 0 <= tw < dur + 0.1:  # la palabra que suena late con los golpes (único golpe de escala)
        scale *= 1 + min(BEAT, 0.07 * beat * (0.5 + energy))
    return dy, scale, alpha, fill

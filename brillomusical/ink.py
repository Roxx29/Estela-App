"""Tinta: caligrafía a pincel sobre papel washi; la palabra que suena se escribe de izquierda a derecha (sin Qt).

Todo sale de la posición de la canción (tiempo desde la palabra, desde la línea) o del reloj del drop:
pausar o saltar da siempre el mismo dibujo. El color de la portada solo es acento: el sello y la voz 2.
"""
import colorsys
import math
import zlib

from . import color

PAPER = (243, 238, 228)  # washi claro y cálido
INK = (26, 23, 20)  # casi negro, algo pardo
VERMILION = (196, 58, 38)  # sello de siempre si la portada es gris
SIZE, CENTER_Y, MAX_ROWS = 0.16, 0.48, 2  # cuerpo de Gabriola (·alto; su ojo es pequeño: se ve ~10 %), centro, filas
LINE_H = 0.86  # alto de fila (·cuerpo)
GHOST, DRY = 0.26, 0.70  # pendiente (lápiz guía) y tinta ya seca; la que suena va al 100 %
BLEED = 0.3  # opacidad de la tinta corrida bajo la palabra que suena
PREV_SCALE, PREV_ALPHA = 0.5, 0.32  # línea anterior: pequeña y aclarada arriba
SEAL = 0.075  # lado del sello (·alto)


def _clamp(v):
    return max(0.0, min(1.0, v))


def in_out_cubic(t):
    t = _clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def out_cubic(t):
    return 1 - (1 - _clamp(t)) ** 3


def in_cubic(t):
    return _clamp(t) ** 3


def out_expo(t):
    t = _clamp(t)
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def out_back(t, c=1.4):
    t = _clamp(t) - 1
    return 1 + (c + 1) * t ** 3 + c * t ** 2


def write(tw, dur):
    """Cuánto de la palabra está escrito (0..1). tw: segundos desde que empieza; dur: lo que dura."""
    if tw <= 0:
        return 0.0
    return in_out_cubic(tw / max(0.12, min(0.8, 0.9 * dur)))


def bleed(tw):
    """Tinta corrida (0..1): llega con retraso y se queda mientras la palabra suena."""
    return out_cubic((tw - 0.08) / 0.5)


def word_alpha(tw, dur):
    """Opacidad de una palabra: guía (sin cantar), plena (sonando) y se seca a DRY en 0,5 s al acabar."""
    if tw < 0:
        return GHOST
    if tw < dur:
        return 1.0
    return 1.0 + (DRY - 1.0) * out_cubic((tw - dur) / 0.5)


def enter(age, i, short=False):
    """Entrada de la línea (0..1): las guías aparecen escalonadas 0,04 s (tope 0,4 s); rap: tiempos ×0,6."""
    k = 0.6 if short else 1.0
    return out_cubic((age - min(0.04 * i, 0.4) * k) / (0.3 * k))


def splash(tw):
    """Gota al empezar la palabra: (radio 0..1, opacidad). Crece con out_expo en 0,3 s y queda como mancha tenue."""
    if tw < 0:
        return 0.0, 0.0
    return out_expo(tw / 0.3), 0.24 + 0.56 * (1 - out_cubic((tw - 0.3) / 1.2))


def splash_shape(seed):
    """Gota y salpicaduras, deterministas: ((u, dy, r), [(dx, dy, r)]).

    u: punto de la palabra (fracción de su ancho); dy y r en tamaños de letra (dy desde la línea base).
    Las salpicaduras van en tamaños de letra respecto a la gota.
    """
    rnd = [((seed * 2654435761 + k * 40503) >> 7 & 1023) / 1023 for k in range(12)]
    up = rnd[0] < 0.55  # encima de la palabra o bajo la línea base
    r0 = 0.045 + 0.03 * rnd[3]
    main = (0.15 + 0.7 * rnd[1], -0.62 - 0.1 * rnd[2] if up else 0.22 + 0.08 * rnd[2], r0)
    a0, out = rnd[4] * 2 * math.pi, []
    for k in range(3 + int(rnd[5] * 2.99)):  # 3 a 5 salpicaduras alrededor
        a = a0 + k * 2.1 + rnd[6 + k % 5]
        d = r0 * (1.8 + 1.4 * rnd[(7 + k) % 12])
        out.append((d * math.cos(a), d * math.sin(a) * 0.7, r0 * (0.2 + 0.25 * rnd[(8 + k) % 12])))
    return main, out


def stamp(age):
    """Sello al empezar cada línea: (escala, opacidad). Se estampa 1,15 → 1 con out_back en 0,3 s."""
    if age < 0:
        return 1.0, 1.0
    return 1.0 + 0.15 * (1 - out_back(age / 0.3, 1.3)), 0.55 + 0.45 * out_cubic(age / 0.06)


def prev_move(age):
    """La línea que acaba sube y se reduce (0 = en su sitio, 1 = arriba): out_cubic en 0,28 s, deja sitio enseguida."""
    return out_cubic(age / 0.28)


def prev_fade(age):
    """Y se aclara hacia PREV_ALPHA (0 → 1) con in_cubic en 0,26 s."""
    return in_cubic(age / 0.26)


def older_fade(age):
    """La de dos líneas atrás se va de arriba: 1 → 0 con in_cubic en 0,2 s."""
    return 1 - in_cubic(age / 0.2)


def brush(dt):
    """Pincelada del drop: (barrido 0..1, opacidad). Cruza en 0,4 s, se queda 3 s y se va en 1,2 s."""
    if dt < 0 or dt >= 4.6:
        return 0.0, 0.0
    return out_expo(dt / 0.4), 0.11 * (1 - out_cubic((dt - 3.4) / 1.2))


def accent(rgb):
    """Color del sello y de la voz 2: el de la portada, vivo y legible sobre el papel; gris → bermellón."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.12 or l < 0.06 or l > 0.97:
        base = VERMILION
    else:
        r, g, b = colorsys.hls_to_rgb(h, min(max(l, 0.35), 0.5), max(s, 0.6))
        base = round(r * 255), round(g * 255), round(b * 255)
    return color.legible(base, PAPER, 5.5)  # con margen: la tinta seca va al 70 %


def voice_ink(agent, rgb):
    """Tinta de cada voz: v2 del color del acento, las dos a la vez a medias, el resto negra."""
    if agent == "v2":
        return accent(rgb)
    if agent == "v1000":
        return color.mix(INK, accent(rgb), 0.5)
    return INK


def seal_char(artist):
    """Letra del sello: la inicial del artista (o una nota si no empieza por letra o número)."""
    c = next((ch for ch in (artist or "") if ch.isalnum()), "")
    return c.upper() if c else "♪"


def seed(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode())

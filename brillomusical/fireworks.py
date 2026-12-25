"""Fuegos: noche de fiesta; un cohete por palabra que estalla justo cuando empieza (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). Las chispas van en radios R.
"""
import colorsys
import math
import random
from functools import lru_cache

LINE_Y = 0.44  # centro de la letra (·alto)
SIZE, SIZE_MIN = 0.128, 0.058  # cuerpo de letra (·alto)
GHOST, SUNG = 0.55, 0.88  # pendiente y cantada
RISE = 0.6  # el cohete sale RISE segundos antes de la palabra
LIFE = 1.5  # vida de un estallido
GRAVITY = 0.34  # caída de las chispas (R/s²)
FALL = 0.12  # el texto viejo se apaga casi al instante, para no pisar la línea nueva
EMBERS = 0.6  # sus brasas siguen cayendo
BEAT_LIFE = 1.3
DROP_DELAYS = (0.0, 0.22, 0.44)
DROP_AT = ((0.18, 0.24), (0.83, 0.20), (0.52, 0.12))  # (x·ancho útil, y·alto) de los 3 estallidos del drop
MAX_SPARKS, MAX_LIGHT = 600, 150


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """4 colores de pólvora: el de la portada, dos vecinos y oro. Portada gris o negra: magenta de feria."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h = 0.91
    return [_rgb(h, 0.66, 0.95), _rgb(h + 0.13, 0.66, 0.95), _rgb(0.11, 0.64, 1.0), _rgb(h - 0.17, 0.70, 0.95)]


@lru_cache(maxsize=256)
def spray(seed, n):
    """n chispas (dx, dy, tamaño 0..2) de un estallido: corona exterior y unas pocas dentro."""
    rnd = random.Random(seed)
    out = []
    for k in range(n):
        a = 2 * math.pi * (k + rnd.uniform(-0.35, 0.35)) / n
        inner = k % 4 == 3
        v = rnd.uniform(0.40, 0.66) if inner else rnd.uniform(0.86, 1.06)
        out.append((math.cos(a) * v, math.sin(a) * v, 0 if inner else 1 + (rnd.random() < 0.3)))
    return tuple(out)


def spark(dx, dy, t):
    """Posición (en R) de una chispa t segundos después: sale disparada, se frena y cae."""
    k = 1 - math.exp(-4.2 * t)
    return dx * k, dy * k + GRAVITY * t * t


def fade(t, life=LIFE):
    """Opacidad de un estallido de edad t (0 fuera de su vida)."""
    if not 0 <= t < life:
        return 0.0
    return min(1.0, (1 - t / life) * 1.7)


def rocket(tw, rise=RISE):
    """Avance 0..1 del cohete de una palabra que empieza dentro de -tw segundos; None si no vuela."""
    if not -rise <= tw < 0:
        return None
    u = 1 + tw / rise
    return 1 - (1 - u) ** 2.2


def word(tw, dur):
    """(opacidad del texto, calor blanco 0..1, escala) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return GHOST, 0.0, 1.0
    a = 1.0 if tw <= dur else 1 + (SUNG - 1) * _clamp((tw - dur) / 0.35)
    heat = _clamp(1 - (tw - 0.08) / 0.5)
    return a, heat, 1 + 0.16 * (1 - _clamp(tw / 0.28)) ** 2


def fall(age):
    """(caída en ·alto, opacidad) de la línea que se va; None si ya se apagó."""
    if age < 0:
        return None
    t = age / FALL
    if t >= 1:
        return None
    return 0.14 * (1 - (1 - t) ** 2), (1 - t) ** 4

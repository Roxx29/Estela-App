"""Jardín: anochecer; bajo cada palabra crece un tallo y se abre una flor (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys
import math
import random

from . import tide
from .tide import out_back

SOIL = 0.865  # donde nacen los tallos (·alto)
BASE = 0.54  # base de la última fila de letra (·alto)
SIZE, SIZE_MIN = 0.108, 0.058  # cuerpo de letra (·alto)
GROW = 0.30  # el tallo crece en 300 ms
PENDING, SUNG = 0.60, 0.80
LEAVE = 0.6  # la línea vieja: pétalos al viento
DROP_LIFE = 4.5
ROSE = (228, 92, 148)  # portada gris o negra


def _clamp(v):
    return max(0.0, min(1.0, v))


def tones(rgb):
    """(color de la carátula para los pétalos, segundo tono). Portada sin color: rosa de jardín."""
    _, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return tide.tones(rgb if s >= 0.18 and 0.04 < l < 0.97 else ROSE)


def stem(tw):
    """Cuánto ha crecido el tallo (0..1) de una palabra que empezó hace tw segundos."""
    t = _clamp(tw / GROW)
    return 1 - (1 - t) ** 2


def bloom(tw, dur):
    """(apertura 0..1, tamaño) de la flor: se abre al llegar el tallo; la que suena es más grande."""
    if tw < GROW * 0.6:
        return 0.0, 0.0
    a = tw - GROW * 0.6
    size = out_back(a / 0.34)
    big = 1.0 + 0.32 * _clamp(a / 0.2) * (1 - _clamp((tw - max(dur, 0.55)) / 0.35))
    return _clamp(a / 0.34), size * big


def word(tw, dur):
    """(dy en em, opacidad, escala): pendiente tenue y algo hundida, brota hacia arriba al sonar."""
    if tw < 0:
        return 0.16, PENDING, 0.96
    k = out_back(tw / GROW)
    past = _clamp((tw - dur) / 0.3)
    alpha = PENDING + (1 - PENDING) * _clamp(tw / 0.08)
    return 0.16 * (1 - k), alpha + (SUNG - 1) * past, 0.96 + 0.04 * k + 0.06 * _clamp(tw / 0.1) * (1 - past)


def sway(now, beat_age, phase):
    """Vaivén horizontal (-1..1 aprox.): brisa suave más el balanceo amortiguado del golpe."""
    breeze = 0.22 * math.sin(1.1 * now + phase) + 0.10 * math.sin(2.3 * now + 2 * phase)
    if 0 <= beat_age < 1.5:
        breeze += math.exp(-3.2 * beat_age) * math.sin(2 * math.pi * 1.8 * beat_age)
    return breeze


def petal(age, k, seed):
    """(dx, dy) en px de referencia, giro 0..1 y opacidad del pétalo k de una flor `age` s tras soltarse."""
    if not 0 <= age < LEAVE:
        return None
    r = random.Random(seed * 31 + k)
    ang = r.uniform(0, 6.283)
    t = age / LEAVE
    dx = math.cos(ang) * 26 * (0.3 + t) + (150 + 170 * r.random()) * t * t + 14 * math.sin(7 * t + ang)
    dy = math.sin(ang) * 20 * (1 - t) + (-30 * r.random()) * t + (90 + 80 * r.random()) * t * t
    return dx, dy, (r.random() + t * r.uniform(0.8, 1.8)) % 1.0, 1 - t ** 2


def pollen(tw, k):
    """(dx, dy) en radios de flor y opacidad de la mota k de polen de la palabra que suena."""
    a = tw - GROW - 0.07 * k
    if a < 0:
        return None
    t = (a / 1.1) % 1.0
    side = 1 if k % 2 else -1
    dx = side * (0.5 + (0.37 * k % 1.0) * 1.3 * t + 0.25 * math.sin(5 * t + k))
    return dx, 0.2 - 2.1 * t, math.sin(math.pi * t)


def margin_flowers(n, seed=5):
    """Flores del drop: [(x 0..1, y 0..1, tamaño, retardo s, color 0/1)] por los márgenes y el borde de abajo."""
    r = random.Random(seed)
    out = []
    for i in range(n):
        side = i % 3  # izquierda, derecha, abajo
        if side == 2:
            x, y = r.uniform(0.04, 0.96), r.uniform(0.78, 0.855)
        else:
            x = r.uniform(0.015, 0.11) if side == 0 else r.uniform(0.89, 0.985)
            y = r.uniform(0.60, 0.84)
        out.append((x, y, r.uniform(0.55, 1.1), r.uniform(0, 0.55), i % 2))
    return out


def drop_bloom(age, delay):
    """(apertura, tamaño, opacidad) de una flor del drop, o None."""
    a = age - delay
    if not 0 <= a < DROP_LIFE - delay:
        return None
    return _clamp(a / 0.45), out_back(a / 0.45), _clamp((DROP_LIFE - age) / 0.9)

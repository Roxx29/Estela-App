"""Holograma: un proyector en la base lanza un cono de luz y la letra flota dentro (lógica, sin Qt).

Lo de la letra y el polvo sale de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys
import math
import random

HORIZON, EMITTER, TEXT_Y = 0.63, 0.855, 0.42  # suelo, boca del proyector y centro de la letra (·alto)
SIZE, SIZE_MIN = 0.155, 0.081  # cuerpo de letra (·alto)
BUILD, BANDS = 0.30, 9  # la palabra se materializa por franjas, de abajo arriba
COLLAPSE = 0.14  # la línea vieja se aplasta en una raya
GHOST, SUNG = 0.50, 0.82  # pendiente en blanco
CONE_BACK = 0.35  # el haz, atenuado detrás de la letra  # pendiente y cantada
SPLIT, SPLIT_PX = 0.08, 2.0  # golpe: separación de color
RING_LIFE, RING_GAP = 1.3, 0.18  # drop: anillos que se expanden
_rnd = random.Random(5)
MOTES = [(_rnd.random(), _rnd.random(), 0.015 + 0.035 * _rnd.random(), _rnd.random() * math.tau) for _ in range(90)]


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb, second=None):
    """(tono de la portada, segundo tono, franja izquierda, franja derecha). Portada gris o negra: cian."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.52, 0.85
    s = max(0.70, min(0.95, s))
    c2 = _rgb(h + 0.14, 0.64, s)
    if second:  # segundo color de la carátula, llevado a la luz del holograma
        h2, _, s2 = colorsys.rgb_to_hls(*(c / 255 for c in second))
        if s2 >= 0.18:
            c2 = _rgb(h2, 0.64, max(0.70, min(0.95, s2)))
    return _rgb(h, 0.60, s), c2, _rgb(h - 0.22, 0.55, 1.0), _rgb(h + 0.30, 0.55, 1.0)


def bands(tw):
    """Franjas visibles de una palabra que empezó hace tw s: [(k desde abajo, opacidad, desvío -1..1)]."""
    out = []
    for k in range(BANDS):
        a = (tw - k * (BUILD * 0.72 / BANDS)) / (BUILD * 0.28)
        if tw >= 0 and a > 0:
            a = _clamp(a)
            out.append((k, a, (1 - a) * (1 if k % 2 else -1)))
    return out


def lit(tw, dur):
    """1 mientras suena; baja a SUNG en 0,3 s al terminar."""
    return 1.0 if tw <= dur else 1.0 + (SUNG - 1.0) * _clamp((tw - dur) / 0.3)


def collapse(age):
    """(escala vertical, escala horizontal, opacidad del texto, opacidad de la raya) o None si ya no queda nada."""
    if not 0 <= age < COLLAPSE:
        return None
    t = age / COLLAPSE
    beam = _clamp((t - 0.35) / 0.3) * _clamp((1 - t) / 0.3)
    return max(0.03, (1 - t) ** 2), 1 + 0.10 * t, 1 - t, beam  # aplastado ease-out desde el primer instante


def split(age):
    """Separación de color en px tras un golpe (0 pasados 80 ms)."""
    return SPLIT_PX if 0 <= age < SPLIT else 0.0


def rings(age):
    """Anillos del drop: [(avance 0..1, opacidad)]."""
    out = []
    for i in range(3):
        a = (age - RING_GAP * i) / RING_LIFE
        if 0 <= a < 1:
            out.append((1 - (1 - a) ** 2, _clamp(a / 0.08) * (1 - a)))
    return out


def mote(i, pos):
    """Partícula i: (x 0..1, y 0..1, brillo 0..1). Suben despacio y titilan."""
    x, y, speed, ph = MOTES[i]
    y = (y - speed * pos) % 1.0
    return ((x + 0.015 * math.sin(0.6 * pos + ph)) % 1.0, y,
            (0.55 + 0.45 * math.sin(1.4 * pos + ph * 3)) * _clamp(y / 0.1) * _clamp((1 - y) / 0.1))


def bob(pos, i=0):
    """Vaivén -1..1 de lo que flota."""
    return math.sin(1.7 * pos + 0.7 * i)

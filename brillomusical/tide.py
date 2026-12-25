"""Marea: noche sobre agua en calma; la palabra emerge de la superficie y abre anillos (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). Desplazamientos en "em".
"""
import colorsys
import math

SURFACE = 0.62  # línea de agua (·alto)
SIZE, SIZE_MIN = 0.115, 0.06  # cuerpo de letra (·alto)
EMERGE, DEPTH = 0.38, 1.05  # la palabra sube 1,05 em desde debajo del agua, con rebote
GHOST, SUNG = 0.20, 0.55  # pendiente (apenas una bruma) y cantada
SPLASH, RING_GAP, RING_LIFE = 0.27, 0.17, 1.1  # los anillos se abren cuando la palabra vuelve a caer
SINK, STAGGER, STAGGER_MAX = 0.26, 0.015, 0.08  # la línea vieja se hunde, palabra tras palabra
BEAT_WAVE, DROP_WAVE = 0.8, 1.5  # duración de la onda del golpe y del drop


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(tono de la portada, segundo tono). Una portada gris o negra da luz de luna azulada."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.59, 0.55
    s = min(0.90, max(0.55, s))
    return _rgb(h, 0.60, s), _rgb(h + 45 / 360, 0.62, s)


def out_back(t):
    """0→1 pasándose un 10 % y volviendo."""
    t = _clamp(t) - 1
    return 1 + 2.70158 * t ** 3 + 1.70158 * t ** 2


def word(tw, dur):
    """(dy en em, opacidad, opacidad de la bruma que la anunciaba) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return DEPTH, 0.0, GHOST
    a = _clamp(tw / 0.10)
    if tw > dur:
        a *= 1 + (SUNG - 1) * _clamp((tw - dur) / 0.3)
    return DEPTH * (1 - out_back(tw / EMERGE)), a, GHOST * (1 - _clamp(tw / 0.12))


def sink(age, i, fast=False):
    """(dy en em, opacidad relativa) de la palabra i de la línea que se va; None si ya está bajo el agua."""
    f = 0.6 if fast else 1.0
    if age < 0:
        return None
    t = (age - min(STAGGER * i, STAGGER_MAX) * f) / (SINK * f)
    if t >= 1:
        return None
    t = max(0.0, t)
    return DEPTH * t ** 1.3, (1 - t) ** 2


def rings(tw):
    """Anillos en el agua de una palabra: [(radio en em, opacidad 0..1)]."""
    out = []
    for k in range(2):
        a = (tw - SPLASH - RING_GAP * k) / RING_LIFE
        if 0 <= a < 1:
            out.append((0.25 + 1.5 * (1 - (1 - a) ** 3), (1 - a) ** 2 * (1.0, 0.6)[k]))
    return out


def wave(age, drop=False):
    """Onda desde el centro: (frente 0..1 hasta el borde, fuerza 0..1) o None."""
    d = DROP_WAVE if drop else BEAT_WAVE
    if not 0 <= age < d:
        return None
    t = age / d
    return 1.15 * t, _clamp(t / 0.08) * (1 - t)


def bump(dist, front):
    """Desplazamiento -1..1 del agua a `dist` (0..1) del centro cuando el frente va por `front`."""
    u = (dist - front) / 0.09
    return math.exp(-u * u) * math.sin(3.2 * u + 0.8)


def shimmer(row, now):
    """Vaivén horizontal -1,5..1,5 de la franja `row` del reflejo."""
    return math.sin(1.7 * now + 0.85 * row) + 0.5 * math.sin(1.1 * now - 2.1 * row)

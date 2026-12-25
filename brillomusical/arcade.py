"""Arcade: pantalla de 8 bits; los bloques arman la letra y un personajito salta de palabra en palabra (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). Distancias en píxeles de la
pantalla pequeña (la que luego se amplía sin suavizado).
"""
import bisect
import colorsys

from . import color

SIZE, SIZE_MIN = 0.115, 0.065  # cuerpo de letra (·alto)
FLOOR = 0.82  # línea del suelo (·alto)
FALL, SPREAD, FALL_H = 0.15, 0.10, 34  # cada columna cae en 0,15 s; la línea entera se arma en 0,25 s
HOP, HOP_H = 0.20, 16  # duración y altura del salto del personaje
JUMP = 2  # la palabra que suena sube 2 px
COIN_LIFE, COIN_H = 0.55, 26
DISSOLVE = 0.32  # la línea vieja se va en damero
INVERT = 0.10  # paleta invertida en el drop
BONUS_LIFE = 1.0


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def palette(rgb, inverted=False):
    """Paleta de 8 bits sacada de la portada (gris o negra: noche azul-violeta). `inverted`: tonos opuestos."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h = 0.70
    if inverted:
        h += 0.5
    return {
        "sky": [_rgb(h + d, l_, 0.55) for d, l_ in ((-0.06, 0.055), (-0.04, 0.085), (-0.02, 0.12),
                                                    (0.0, 0.155), (0.03, 0.20), (0.07, 0.26))],
        "moon": _rgb(h + 0.12, 0.82, 0.70),
        "far": _rgb(h - 0.02, 0.17, 0.45), "snow": _rgb(h + 0.02, 0.40, 0.35),
        "city": _rgb(h - 0.08, 0.085, 0.45), "window": _rgb(h + 0.13, 0.64, 0.85),
        "brick": _rgb(h + 0.04, 0.34, 0.60), "brick_hi": _rgb(h + 0.05, 0.50, 0.65),
        "mortar": _rgb(h, 0.10, 0.50), "grass": _rgb(h + 0.36, 0.55, 0.75),
        "eq": [_rgb(h + d, 0.52, 0.80) for d in (0.0, 0.07, 0.14, 0.45)],
        "hi": color.legible(_rgb(h + 0.47, 0.64, 1.0), _rgb(h + 0.07, 0.26, 0.55)),  # el tono opuesto, muy vivo
        "sung": _rgb(h, 0.88, 0.55), "ghost": _rgb(h, 0.74, 0.45),
        "v2_sung": _rgb(h + 0.33, 0.83, 0.75), "v2_ghost": _rgb(h + 0.33, 0.70, 0.40),
        "hero": _rgb(h + 0.14, 0.60, 0.95),
        "outline": _rgb(h - 0.05, 0.04, 0.60),
    }


def fall(age, x, fast=False):
    """Cuánto le falta por caer (px, negativo = arriba) al bloque en la columna x (0..1); None si aún no salió."""
    f = 0.6 if fast else 1.0
    t = (age - SPREAD * _clamp(x) * f) / (FALL * f)
    if t < 0:
        return None
    if t < 1:
        return -round(FALL_H * (1 - t * t))
    return -2 if t < 1.3 else 0  # pequeño rebote al asentarse


def dissolve(age, fast=False):
    """Nivel de damero de la línea que se va: 1, 2, 3 (cada vez más huecos) o None cuando ya no queda."""
    d = DISSOLVE * (0.6 if fast else 1.0)
    if not 0 <= age < d:
        return None
    return 1 + int(3 * age / d)


def hero(times, pos):
    """(palabra de partida, palabra de destino, avance 0..1) del personaje; partida -1 = venía de la línea anterior."""
    if not times:
        return -1, 0, 0.0
    i = bisect.bisect_right(times, pos) - 1
    if i <= 0 and pos < times[0] + HOP:  # entra a la primera palabra
        return -1, 0, _clamp((pos - times[0]) / HOP)
    n = i + 1
    if n < len(times):  # salta antes, para caer justo cuando se canta
        dur = max(0.05, min(HOP, times[n] - times[i]))
        if pos > times[n] - dur:
            return i, n, _clamp((pos - (times[n] - dur)) / dur)
    return i, i, 1.0


def arc(u):
    """Altura del salto (0..1) al avance u."""
    return 4 * u * (1 - u)


def coin(tw):
    """(altura en px, cara 0..3) de la moneda de una palabra que empezó hace tw segundos; None si no hay."""
    if not 0 <= tw < COIN_LIFE:
        return None
    t = tw / COIN_LIFE
    return round(COIN_H * (1 - (1 - 1.45 * t) ** 2) + 2), int(tw * 14) % 4


def score(starts, pos, drops):
    """(puntos, monedas): 100 por palabra cantada y 1000 por cada drop."""
    n = bisect.bisect_right(starts, pos)
    return 100 * n + 1000 * drops, n

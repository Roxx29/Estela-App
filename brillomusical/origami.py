"""Origami: cada palabra es una tarjeta de papel que se despliega; la línea que se va se pliega en grullas (sin Qt).

Todo lo de la letra sale de la posición de la canción (edad desde la línea y desde la palabra): pausa y saltos
dan siempre el mismo dibujo. Las grullas de fondo son ambiente (reloj). Medidas en "px" = cuerpo de la letra.
"""
import colorsys
import math
import random

from . import color

SIZE, MIN_SIZE, CENTER = 0.11, 0.05, 0.575  # letra (·alto) y centro vertical del bloque
UNFOLD, STRIP_LAG, STRIPS = 0.22, 0.03, 3  # despliegue de cada franja y desfase entre ellas
STAGGER, STAGGER_MAX = 0.06, 0.45  # escalonado en diagonal (tarjeta + fila)
ENTER_DELAY = 0.05  # la línea nueva espera a que la vieja empiece a plegarse
FLIP = 0.16  # la tarjeta que empieza a sonar gira a su cara de color
FOLD, LEAVE = 0.17, 0.62  # salida: plegado a grulla y final del vuelo (~550 ms de vuelo desde que se pliega)
INKS = ((14, 11, 16), (255, 255, 255))
FLOCK, FLOCK_LIGHT, BURST = 7, 2, 1.6  # grullas de fondo y segundos de la bandada del drop


def _clamp(v):
    return max(0.0, min(1.0, v))


def _out_cubic(t):
    return 1 - (1 - t) ** 3


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def ink(face):
    """Tinta (casi negra o blanca) con más contraste sobre el papel `face`."""
    return max(INKS, key=lambda c: color.contrast(c, face))


def palette(rgb):
    """Colores del papel a partir de la portada. Portadas grises/negras: papel crema y carbón, sin tono inventado."""
    h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    gray = s < 0.12 or max(rgb) < 30
    s = 0.0 if gray else s
    vivid = max(s, 0.7)
    return {
        "bg": _rgb(h, 0.10, min(s, 0.5)),
        "pending": _rgb(h, 0.27, min(s, 0.4)),
        "sung": _rgb(h, 0.83, min(s, 0.45)),
        "v1": (238, 228, 205) if gray else _rgb(h, 0.60, vivid),
        "v2": (176, 196, 214) if gray else _rgb(h + 0.45, 0.66, 0.65),
        "v1000": (222, 208, 228) if gray else _rgb(h + 0.11, 0.66, vivid),
    }


def delay(i, row, lead):
    """Retraso del despliegue de la tarjeta i (fila row): en diagonal, pero nunca después de que suene (lead)."""
    return ENTER_DELAY + min(STAGGER * (i + row), STAGGER_MAX, max(0.0, lead - ENTER_DELAY))


def unfold(age, strip):
    """Ángulo (grados, -90 plegada .. 0 abierta) de la franja `strip` a los `age` s de empezar su tarjeta."""
    return -90.0 * (1 - _out_cubic(_clamp((age - STRIP_LAG * strip) / UNFOLD)))


def flip(tw):
    """(escala vertical, ya enseña la cara de color) del giro de la tarjeta a los tw s de empezar su palabra."""
    if tw < 0:
        return 1.0, False
    k = _clamp(tw / FLIP)
    return max(0.08, abs(math.cos(math.pi * k))), k >= 0.5


def lift(tw, dur):
    """0..1: cuánto está levantada del fondo (sube al sonar, vuelve a apoyarse al terminar)."""
    if tw < 0:
        return 0.0
    return _out_cubic(_clamp(tw / 0.2)) * (1 - _clamp((tw - dur) / 0.25))


def leave(age, fast=False):
    """(plegado 0..1, vuelo 0..1) de la línea vieja; None cuando las grullas ya se han ido."""
    f = 0.6 if fast else 1.0
    if age < 0 or age >= LEAVE * f:
        return None
    return _clamp(age / (FOLD * f)), _clamp((age - 0.7 * FOLD * f) / ((LEAVE - 0.7 * FOLD) * f))


def arc(fly, i, side):
    """Vuelo en arco: (dx, dy en fracción del alto, escala, giro en grados). side: -1 izquierda, 1 derecha."""
    spread = 0.75 + 0.25 * ((i * 37) % 5) / 4
    x = side * 0.62 * fly ** 1.3 * spread
    y = -0.62 * _out_cubic(fly) * spread + 0.16 * fly * fly
    return x, y, 1.0 - 0.45 * fly, side * (-24 + 34 * fly)


def flap(t, i):
    """Posición de las alas (-0.45 abajo .. 1 arriba)."""
    return 0.27 + 0.73 * math.sin(2 * math.pi * t + 1.9 * i)


def crane(f):
    """Grulla mirando a la derecha, ~2 de envergadura: [(tono -1..1, puntos)] de atrás adelante. f: aleteo."""
    return [
        (-0.45, ((-0.22, 0.0), (-0.42, -0.92 * f - 0.05), (0.22, 0.0))),  # ala del fondo
        (-0.15, ((-0.18, 0.04), (-1.05, -0.45), (-0.02, 0.17))),  # cola
        (0.05, ((0.14, 0.03), (0.78, -0.52), (0.36, 0.13))),  # cuello
        (0.30, ((0.78, -0.52), (1.10, -0.34), (0.70, -0.38))),  # cabeza
        (-0.25, ((-0.38, 0.02), (0.0, 0.30), (0.38, 0.02))),  # vientre
        (0.12, ((-0.38, 0.02), (0.0, -0.10), (0.38, 0.02))),  # lomo
        (0.45, ((-0.28, 0.03), (0.04, -1.0 * f), (0.30, 0.03))),  # ala de delante
    ]


def accordion(beat_age, drop_age, envelope):
    """Fuerza del pliegue en acordeón (0..1): golpe corto; el drop lo abre más y dura más."""
    return min(1.0, 0.6 * envelope(beat_age, 0.04, 0.22) + envelope(drop_age, 0.05, 0.7))


_RND = random.Random(41)
_BIRDS = [(_RND.random(), _RND.random(), _RND.random(), _RND.random()) for _ in range(FLOCK)]


def flock(i, t):
    """Grulla de fondo i a la hora t: (x ·ancho, y ·alto, tamaño ·alto, sentido). Cruza y vuelve a entrar."""
    a, b, c, d = _BIRDS[i % FLOCK]
    side = 1 if i % 2 else -1
    u = (a + t * (0.012 + 0.016 * c)) % 1.0
    x = -0.08 + 1.16 * u if side > 0 else 1.08 - 1.16 * u
    y = 0.07 + 0.30 * ((i + b) / FLOCK) + 0.018 * math.sin(2 * math.pi * (0.11 * t + d))
    return x, y, 0.024 + 0.028 * c, side


def burst(dt, i):
    """Bandada del drop: grulla i que sube desde abajo: (x ·ancho, y ·alto) o None."""
    u = dt / BURST - 0.035 * i
    if dt < 0 or not 0 < u < 1:
        return None
    x = (0.08 + 0.84 * ((i * 0.618) % 1.0)) + 0.10 * (u - 0.5) * (1 if i % 2 else -1)
    return x, 1.08 - 1.25 * _out_cubic(u)

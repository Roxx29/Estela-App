"""Vitral: vidriera gótica emplomada; cada palabra es un panel de vidrio que se enciende al cantarse (sin Qt).

La letra sale de la posición de la canción (tiempo desde la palabra y desde la línea): pausa y saltos dan
siempre el mismo dibujo. El golpe y el drop solo suman luz sobre la vidriera horneada.
"""
import colorsys
import math
import random

from .color import FALLBACK
from .effects import env

STONE = (9, 7, 11)  # piedra en penumbra
LEAD = (6, 5, 8)  # plomo casi negro
INK = (14, 9, 16)  # letra pintada sobre vidrio encendido
SIZE, CENTER = 0.135, 0.615  # tamaño de letra y centro del bloque (·alto); Gabriola tiene ojo pequeño
ROSE_Y, ROSE_R = 0.245, 0.215  # rosetón (·alto)
SILL = 0.83  # alféizar: debajo empieza el suelo (·alto)
RINGS = 3  # anillos del rosetón (de dentro hacia fuera)
IGNITE, SUNG = 0.14, 0.45  # la palabra se enciende en 0,14 s; cantada queda al 45 %
LINE_IN, STAGGER, STAGGER_MAX, ENTER_DELAY = 0.18, 0.05, 0.40, 0.02
LINE_OUT = 0.16
SWEEP = 1.9  # el sol tarda 1,9 s en cruzar la vidriera


def _clamp(v):
    return max(0.0, min(1.0, v))


def _out_cubic(t):
    return 1 - (1 - t) ** 3


def palette(rgb):
    """Los cuatro vidrios: dominante, análogo -35°, análogo +35° y complementario, todos saturados."""
    h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.15 or max(rgb) < 30 or min(rgb) > 235:  # gris, negro o blanco: ámbar
        h = colorsys.rgb_to_hls(*(c / 255 for c in FALLBACK))[0]
    out = []
    for dh, lum in ((0, 0.48), (-35 / 360, 0.44), (35 / 360, 0.50), (0.5, 0.48)):
        r, g, b = colorsys.hls_to_rgb((h + dh) % 1.0, lum, 0.9)
        out.append((round(r * 255), round(g * 255), round(b * 255)))
    return out


def lit(tw, dur):
    """0..1: cuánto está encendido el panel. tw: segundos desde que empieza la palabra; dur: lo que dura."""
    if tw < 0:
        return 0.0
    if tw >= dur:
        return 1 - (1 - SUNG) * _clamp((tw - dur) / 0.12)
    return _out_cubic(_clamp(tw / IGNITE))


def beam(tw, dur):
    """Fuerza del haz hacia el suelo: nace con la palabra y se apaga 0,45 s después de cantada."""
    if tw < 0:
        return 0.0
    return _clamp(tw / 0.2) * (1 - _clamp((tw - dur) / 0.45))


def enter(line_age, i, fast=False):
    """(dy en em, opacidad) del panel i al entrar su línea: cae un poco, escalonado."""
    f = 0.6 if fast else 1.0
    k = _out_cubic(_clamp((line_age - (ENTER_DELAY + min(STAGGER * i, STAGGER_MAX)) * f) / (LINE_IN * f)))
    return -0.25 * (1 - k), k


def leave(age, fast=False):
    """(dy en em, opacidad) de la línea vieja: se hunde y se apaga. None si ya se fue."""
    d = LINE_OUT * (0.6 if fast else 1.0)
    if age < 0 or age >= d:
        return None
    t = age / d
    return 0.3 * _out_cubic(t), (1 - t) ** 2


def ring(dt, i):
    """Golpe en onda: brillo 0..1 del anillo i del rosetón, del centro hacia fuera."""
    return env(dt - 0.09 * i, 0.05, 0.4)


def sweep(dt):
    """Sol del drop: (x en fracción del ancho, fuerza 0..1), de izquierda a derecha. None fuera del barrido."""
    if dt < 0 or dt >= SWEEP:
        return None
    t = dt / SWEEP
    return -0.15 + 1.3 * t * t * (3 - 2 * t), math.sin(math.pi * t) ** 0.6


def grid(x0, y0, x1, y1, cols, rows, jitter, seed):
    """Piezas irregulares: cuadrícula de cuadriláteros con vértices compartidos y movidos (bordes rectos)."""
    rnd = random.Random(seed)
    dx, dy = (x1 - x0) / cols, (y1 - y0) / rows
    pts = [[(x0 + i * dx + (rnd.uniform(-jitter, jitter) * dx if 0 < i < cols else 0),
             y0 + j * dy + (rnd.uniform(-jitter, jitter) * dy if 0 < j < rows else 0))
            for i in range(cols + 1)] for j in range(rows + 1)]
    return [(pts[j][i], pts[j][i + 1], pts[j + 1][i + 1], pts[j + 1][i]) for j in range(rows) for i in range(cols)]

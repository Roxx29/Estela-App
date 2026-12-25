"""Cubos: cada palabra es un bloque que rueda al cantarse, sobre un suelo isométrico que ondea (lógica, sin Qt).

Lo de la letra sale de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys

from .tide import out_back

SIZE, SIZE_MIN = 0.108, 0.056  # cuerpo de letra (·alto)
ROLL = 0.32  # la palabra rueda 90° al cantarse
COOL = 0.25  # la cantada se enfría
LEAVE = 0.22  # la línea vieja gira y sube toda a la vez, para no tapar a la nueva
STAGGER, STAGGER_MAX = 0.03, 0.12  # entrada escalonada de la nueva
ENTER = 0.22
BEAT, DROP = 0.55, 0.6  # ola del golpe y derrumbe del drop


def _clamp(v):
    return max(0.0, min(1.0, v))


def tones(rgb):
    """(color de la voz principal, color de la v2). Portada gris o negra: violeta eléctrico."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.72, 0.75
    s = min(0.90, max(0.60, s))
    return tuple(tuple(round(c * 255) for c in colorsys.hls_to_rgb(hh % 1.0, 0.60, s)) for hh in (h, h + 0.42))


def roll(tw):
    """Ángulo en grados (0 = cara pendiente, 90 = cara cantada; se pasa un poco y vuelve)."""
    return 90 * out_back(tw / ROLL) if tw > 0 else 0.0


def cooled(tw, dur):
    """0 = sonando, 1 = ya cantada."""
    return _clamp((tw - dur) / COOL)


def enter(age, i):
    """0→1: los bloques de la línea nueva van apareciendo uno tras otro."""
    return _clamp((age - 0.04 - min(STAGGER * i, STAGGER_MAX)) / ENTER)


def leave(age, fast=False):
    """0→1 de la salida de la línea vieja; None si ya se fue."""
    t = age / (LEAVE * (0.6 if fast else 1.0))
    return None if age < 0 or t >= 1 else t


def wave(dist, age):
    """Altura 0..1 de un cubo a `dist` (0..1) del centro, `age` s después del golpe."""
    if not 0 <= age < BEAT:
        return 0.0
    u = (dist - 1.25 * age / BEAT) / 0.16
    return max(0.0, 1 - u * u) * (1 - age / BEAT)


def collapse(age, delay):
    """Caída 0..1 (1 = hundido) de un cubo con retraso 0..1; None fuera del drop."""
    if not 0 <= age < DROP:
        return None
    t = age / DROP
    fall = _clamp((t - 0.15 * delay) / 0.3) ** 2
    back = out_back((t - 0.5 - 0.15 * delay) / 0.35) if t > 0.5 + 0.15 * delay else 0.0
    return fall - back

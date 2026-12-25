"""Pizarra: la letra se escribe con tiza sobre una pizarra teñida por la carátula (sin Qt).

Todo sale de la posición de la canción (escritura, tiza, polvo, borrador y garabatos): pausa y saltos dan
siempre el mismo dibujo. Los golpes solo deciden cuándo nace un garabato.
"""
import colorsys
import math

from . import color

SIZE, CENTER = 0.14, 0.46  # tamaño de letra y centro vertical del bloque (·alto)
FRAME, LEDGE = 0.032, 0.875  # grosor del marco de madera y borde superior de la repisa (·alto)
CHALK = (240, 238, 230)  # tiza blanca
PENDING, SUNG, CURRENT = 0.30, 0.65, 1.0  # guía tenue, ya escrita, escribiéndose
ERASE = 0.28  # el borrador cruza la línea vieja (s); rap: ×0,6
RESIDUE = 0.5  # lo que tardan en irse los restos (s)
MAX_DUST, DUST_LIFE, DUST_STEP = 80, 0.9, 1 / 45
MAX_DOODLES, MAX_DOODLES_LIGHT = 6, 3
DOODLE_DRAW, DOODLE_LIFE, DOODLE_GAP = 0.45, 6.0, 0.45
# huecos para garabatos (x ·ancho libre, y ·alto): márgenes, nunca sobre la letra ni bajo el dock
SLOTS = ((0.11, 0.19), (0.89, 0.72), (0.83, 0.17), (0.13, 0.74), (0.33, 0.14), (0.68, 0.76), (0.63, 0.15), (0.36, 0.77))
KINDS = ("star", "note", "circle", "spiral", "heart", "bolt")


def _clamp(v):
    return max(0.0, min(1.0, v))


def smooth(t):
    t = _clamp(t)
    return t * t * (3 - 2 * t)


def tones(rgb):
    """(pizarra, tiza pastel del color de la portada, tiza de la 2.ª voz)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    gray = s < 0.12 or max(rgb) - min(rgb) < 24
    if gray:  # portada gris o negra: pizarra verde clásica y tiza amarilla
        board, hue = (27, 36, 33), 48 / 360
    else:
        tint = tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, 0.13, 0.55))
        board, hue = color.mix((27, 34, 33), tint, 0.65), h
    pastel = [tuple(round(c * 255) for c in colorsys.hls_to_rgb((hue + d) % 1.0, 0.74, 0.85)) for d in (0, 150 / 360)]
    return (board, *(color.legible(c, board) for c in pastel))


def write_time(dur):
    """Lo que tarda la tiza en escribir una palabra que dura `dur`."""
    return max(0.12, min(1.4, dur * 0.92))


def written(tw, dur):
    """Fracción escrita (0..1) de una palabra; tw: segundos desde que empieza."""
    return _clamp(tw / write_time(dur))


def tip(frac, chars):
    """Trazo de la tiza dentro de la palabra: (x 0..1, y -1..1); sube y baja una vez por letra, más o menos."""
    return frac, math.sin(frac * max(1.5, chars * 0.9) * 2 * math.pi) * (1.0 if 0 < frac < 1 else 0.0)


def chalk_at(pos, times, durs, line_start):
    """Dónde está la tiza: (palabra, fracción, salto 0..1, opacidad). None: no se ve.

    Entre palabras viaja de la anterior a la siguiente: devuelve la siguiente con fracción 0 y salto = avance.
    """
    for i, (t, d) in enumerate(zip(times, durs)):
        end = t + write_time(d)
        if pos < t:
            since = times[i - 1] + write_time(durs[i - 1]) if i else line_start
            if pos < since:
                continue
            if t - since > 1.2:  # pausa larga: se va y vuelve
                out, back = 1 - _clamp((pos - since) / 0.3), _clamp((pos - t + 0.35) / 0.3)
                if back > 0:
                    return i, 0.0, back, back
                return (i - 1, 1.0, 1.0, out) if i and out > 0 else None
            k = _clamp((pos - since) / max(1e-6, t - since))
            return i, 0.0, k, 1.0 if i else k
        if pos < end:
            return i, written(pos - t, d), 1.0, 1.0
        if i == len(times) - 1:
            a = 1 - _clamp((pos - end) / 0.35)
            return (i, 1.0, 1.0, a) if a > 0 else None
    return None


def dust(pos, times, durs):
    """Motas vivas: (palabra, fracción donde nació, edad, semilla), como mucho MAX_DUST (las más nuevas)."""
    out = []
    for i, (t, d) in enumerate(zip(times, durs)):
        end = t + write_time(d)
        if t > pos or end < pos - DUST_LIFE:
            continue
        k0 = max(0, math.ceil((pos - DUST_LIFE - t) / DUST_STEP))
        k1 = int((min(pos, end) - t) / DUST_STEP)
        for k in range(k0, k1 + 1):
            born = t + k * DUST_STEP
            out.append((born, i, written(born - t, d), pos - born, (i * 131 + k * 37) % 256))
    out.sort()
    return [m[1:] for m in out[-MAX_DUST:]]


def erase(age, fast=False):
    """Avance del borrador (0..1) a los `age` segundos de entrar la línea nueva; None si ya terminó."""
    d = ERASE * (0.6 if fast else 1.0)
    return smooth(age / d) if 0 <= age < d else None


def residue(age):
    """Opacidad de los restos que deja el borrador."""
    return 0.06 * (1 - _clamp(age / RESIDUE)) ** 1.5 if age >= 0 else 0.0


class Doodles:
    """Garabatos vivos: (posición en la que nació, figura, hueco)."""

    def __init__(self):
        self.items, self.n = [], 0

    def alive(self, pos):
        """Los que tocan en `pos` (un salto atrás o adelante los borra)."""
        self.items = [d for d in self.items if 0 <= pos - d[0] < DOODLE_LIFE]
        return self.items

    def hit(self, pos, light=False, burst=1):
        """Un golpe (burst=1) o el drop (varios): nacen garabatos, con separación mínima y tope."""
        items = self.alive(pos)
        if burst == 1 and items and pos - items[-1][0] < DOODLE_GAP:
            return
        for k in range(burst):
            used = {d[2] for d in items}
            slot = next((s % len(SLOTS) for s in range(self.n, self.n + len(SLOTS)) if s % len(SLOTS) not in used),
                        self.n % len(SLOTS))
            items.append((pos + 0.07 * k, KINDS[self.n % len(KINDS)], slot))
            self.n += 1
        del items[:-(MAX_DOODLES_LIGHT if light else MAX_DOODLES)]


def fade(age):
    """(fracción dibujada, opacidad) de un garabato."""
    return smooth(age / DOODLE_DRAW), 0.85 * _clamp((DOODLE_LIFE - age) / 1.5)


def shape(kind):
    """Trazos de cada figura: listas de puntos en -1..1."""
    def arc(cx, cy, rx, ry, a0, a1, n=20):
        return [(cx + rx * math.cos(a0 + (a1 - a0) * k / n), cy + ry * math.sin(a0 + (a1 - a0) * k / n))
                for k in range(n + 1)]

    if kind == "star":  # de un solo trazo
        return [[(math.cos(-math.pi / 2 + k * 4 * math.pi / 5), math.sin(-math.pi / 2 + k * 4 * math.pi / 5))
                 for k in range(6)]]
    if kind == "note":  # dos corcheas unidas
        return [arc(-0.6, 0.7, 0.28, 0.2, 0, 2 * math.pi), [(-0.32, 0.7), (-0.32, -0.6), (0.82, -0.85), (0.82, 0.45)],
                arc(0.54, 0.45, 0.28, 0.2, 0, 2 * math.pi), [(-0.32, -0.38), (0.82, -0.63)]]
    if kind == "circle":  # dos vueltas que no cierran bien, con rayitos
        ring = [(r * x, r * y) for k, (x, y) in enumerate(arc(0, 0, 1, 1, -2.0, 9.6, 48)) for r in (0.62 + k * 0.002,)]
        rays = [[(0.82 * math.cos(a), 0.82 * math.sin(a)), (1.1 * math.cos(a), 1.1 * math.sin(a))]
                for a in (-2.4, -1.57, -0.7)]
        return [ring, *rays]
    if kind == "spiral":
        return [[(k / 60 * math.cos(k / 60 * 14), k / 60 * math.sin(k / 60 * 14)) for k in range(4, 61)]]
    if kind == "heart":
        pts = []
        for k in range(41):
            a = math.pi + 2 * math.pi * k / 40
            pts.append((math.sin(a) ** 3, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a)
                                             - math.cos(4 * a)) / 16))
        return [pts]
    return [[(0.25, -1.0), (-0.45, 0.1), (0.05, 0.1), (-0.25, 1.0), (0.5, -0.2), (0.0, -0.2), (0.25, -1.0)]]  # rayo

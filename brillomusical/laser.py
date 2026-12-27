"""Láser: espectáculo láser en una sala con humo. Dos proyectores al pie lanzan haces del color de la carátula
y la palabra que suena se traza con un contorno de luz (lógica, sin Qt).

Todo lo de la letra, el humo y el vaivén de los haces sale de la posición de la canción (pausa y saltos sin
tirones); golpe y drop usan el reloj, pero su efecto se apaga solo.
Momento firma, «Abanico Jarre» (drop): los haces se cierran en uno vertical, se abren en un abanico de 120° con
16 haces que barre a los lados y convergen en un punto por encima de la letra.
"""
import colorsys
import math
import random

from . import color
from .effects import bump, clamp, out_cubic, out_quint, smooth, stagger

NIGHT = (3, 3, 7)
COLD = (5, 12, 14)  # oscuro frío: los verdes y amarillos se oscurecen hacia aquí (con NIGHT saldrían oliva)
RESERVE = (0, 255, 106)  # #00FF6A: láser verde para carátulas grises, negras o blancas
TEXT_Y = 0.42  # centro de la letra (·alto)
SIZE, SIZE_MIN = 0.15, 0.075  # cuerpo de letra (·alto)
LEADING = 1.10  # interlineado (em)
FLOOR = 0.90  # y de los proyectores (·alto): detrás de las cabezas del público
EMITTERS = (0.17, 0.83)  # x de los dos proyectores (·ancho libre)
SPREAD = (-0.22, 0.64)  # rad desde la vertical (+ hacia fuera): del haz que cruza hacia dentro al más abierto
SWAY = 0.07  # vaivén lento de los haces (rad)
SIDE, SIDE_LIGHT = 6, 3  # haces por proyector (Alta / Ligera): la mitad en la estrofa, todos en el estribillo
KICK, KICK_T = math.radians(4), 0.25  # golpe: los haces saltan 4° y vuelven
FAN, FAN_LIGHT = 16, 8  # haces del abanico del drop
FAN_T = 1.4  # duración del momento firma (s)
GATHER, OPENED = 0.12, 0.40  # 0-0,12 s se cierran en uno; hasta 0,40 s se abren
FAN_HALF = math.radians(60)  # medio abanico: 120° en total
IMPACT = (0.12, 0.034)  # fogonazo del drop: inicio y duración (≤ 2 fotogramas)
FLASH = 0.15  # opacidad del fogonazo (≤ 0,18: fotosensibilidad)
TRACE, FILL = 0.15, 0.08  # la que suena se traza y después se rellena
ANTICIP = 0.12  # gesto previo a la palabra (s)
ENTER, ENTER_SPAN = 0.22, 0.28  # entrada de cada palabra y escalonado de la línea entera
SUNG, COOL = 0.55, 0.25  # opacidad de la cantada y tiempo de enfriado
_rnd = random.Random(11)
SMOKE = [(_rnd.random(), 0.25 + 0.8 * _rnd.random(), 0.10 + 0.16 * _rnd.random(), 0.5 + 0.5 * _rnd.random())
         for _ in range(42)]  # bocanadas: (x, y, radio ·alto, fuerza)


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _rgb(h, l, s):
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(h % 1, l, s))


def beam_tone(rgb):
    """Color de láser de la carátula (L 0,6 y S 0,9) o None si es gris, negra o blanca."""
    h, l, s = _hls(rgb)
    if s < 0.18 or not 0.04 < l < 0.97:
        return None
    return _rgb(h, 0.6, 0.9)


def tones(rgb, palette=()):
    """(haz 1, haz 2 (2.º proyector), luz caliente, letra que suena, letra de la 2.ª voz)."""
    c1 = beam_tone(rgb) or RESERVE
    h1 = _hls(c1)[0]
    c2 = None
    for x in palette:  # 2.º proyector: el primer color de la paleta con un matiz ≥ 60° distinto
        t = beam_tone(x)
        if t and min(abs(_hls(t)[0] - h1), 1 - abs(_hls(t)[0] - h1)) >= 1 / 6:
            c2 = t
            break
    c2 = c2 or _rgb(h1 + 150 / 360, 0.6, 0.9)
    warm = color.mix(c1, (255, 255, 255), 0.55)
    back = veil_tone(c1)
    live = color.legible(color.mix(c1, (255, 255, 255), 0.18), back, 4.5)
    duo = color.legible(color.mix(c2, (255, 255, 255), 0.18), back, 4.5)
    return c1, c2, warm, live, duo


def dark_of(c1):
    """Oscuro con el que se mezclan las superficies: frío para verdes y amarillos (sin oliva)."""
    return COLD if 40 / 360 <= _hls(c1)[0] <= 160 / 360 else NIGHT


def surface(c1, f):
    """Superficie grande teñida como mucho al 22 % del acento."""
    return color.mix(dark_of(c1), c1, min(0.22, f))


def veil_tone(c1):
    """Lo más claro que puede quedar detrás de la letra."""
    return surface(c1, 0.22)


# --- haces ---

def lit_count(m, lift, chorus, outro):
    """Haces encendidos por proyector (fraccionario): la mitad en la estrofa, todos en el estribillo, uno al final."""
    full = max(clamp(chorus), smooth((lift - 0.55) / 0.25))
    n = m / 2 + m / 2 * full
    return n + (1 - n) * clamp(outro)


def gains(m, lit):
    """Brillo 0..1 de cada haz de un proyector: se encienden del centro hacia fuera."""
    order = sorted(range(m), key=lambda k: (abs(k - (m - 1) / 2), k))
    rank = {k: r for r, k in enumerate(order)}
    return [clamp(lit - rank[k]) for k in range(m)]


def kick(beat_age, beat_t):
    """Golpe: salto de 4° de todos los haces (alterna el lado sin guardar estado), se apaga en 0,25 s."""
    if not 0 <= beat_age < KICK_T:
        return 0.0
    side = 1 if int(beat_t * 7.3) % 2 else -1
    return side * KICK * (1 - beat_age / KICK_T) ** 2


def side_beams(pos, avail, h, m, lit, tilt=0.0, gather=0.0, close=0.0, sway=1.0):
    """Haces de los dos proyectores: [(x0, y0, ángulo desde la vertical (+ derecha), brillo 0..1, proyector)].

    tilt: desvío común (golpe). gather: drop, todos se cierran en vertical. close: el abanico se cierra (final)."""
    g = gains(m, lit)
    out = []
    for e, ex in enumerate(EMITTERS):
        s = -1 if e == 0 else 1  # hacia fuera: el proyector izquierdo abre a la izquierda
        x0, y0 = ex * avail, FLOOR * h
        for k in range(m):
            if g[k] <= 0.01:
                continue
            t = k / (m - 1) if m > 1 else 0.5
            a = s * (SPREAD[0] + (SPREAD[1] - SPREAD[0]) * t) * (1 - 0.85 * close)
            a += SWAY * sway * math.sin(0.55 * pos + 1.7 * k + 2.1 * e)
            a = a * (1 - gather) + tilt
            b = g[k] * (0.78 + 0.22 * math.sin(1.3 * pos + 2.4 * k + e))
            out.append((x0, y0, a, clamp(b), e))
    return out


def jarre(age):
    """Fases del «Abanico Jarre» (drop): (cierre de los laterales 0..1, apertura 0..1, barrido rad,
    convergencia 0..1, alfa del abanico 0..1). Ceros fuera del momento firma."""
    if not 0 <= age < FAN_T:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    gather = smooth(age / GATHER) * (1 - smooth((age - 0.9) / 0.5))
    opening = out_quint((age - GATHER) / (OPENED - GATHER))
    u = clamp((age - GATHER) / 0.8)
    swing = 0.22 * math.sin(2 * math.pi * (age - GATHER) / 0.55) * (1 - u) if age > GATHER else 0.0
    conv = smooth((age - 0.45) / 0.4)
    alpha = clamp(age / 0.04) * (1 - smooth((age - 0.95) / 0.45))
    return gather, opening, swing, conv, alpha


def fan(age, avail, h, n, px, py):
    """Haces del abanico del drop, desde el centro del suelo: [(x0, y0, ángulo, brillo, nº de color)].

    En la cola los orígenes se reparten por el suelo y todos apuntan a (px, py), por encima de la letra."""
    _, opening, swing, conv, alpha = jarre(age)
    if alpha <= 0:
        return []
    cx, y0 = avail / 2, FLOOR * h
    out = []
    for j in range(n):
        u = j / (n - 1) - 0.5 if n > 1 else 0.0
        ox = cx + u * 0.92 * avail * out_cubic(conv)
        a = 2 * u * FAN_HALF * opening + swing
        a += (math.atan2(px - ox, y0 - py) - a) * conv
        out.append((ox, y0, a, alpha, j % 2))
    return out


def flash(age):
    """Fogonazo del impacto: FLASH durante ≤ 2 fotogramas, o nada."""
    return FLASH if IMPACT[0] <= age < IMPACT[0] + IMPACT[1] else 0.0


def glow_at(age):
    """Luz del humo donde convergen los haces del drop (0..1)."""
    _, _, _, conv, alpha = jarre(age)
    return conv * alpha


# --- letra ---

def squash(a_old):
    """Salida de la línea vieja con el alfa del cruce común: (alto 0..1, ancho de la raya 0..1, alfa de la raya)."""
    k = 1 - math.sqrt(clamp(a_old))
    return max(0.05, (1 - k) ** 1.5), out_quint(1.6 * k), clamp(3 * k)


def enter(pos, t_in, i, n):
    """Entrada de la palabra i de n (0..1): escalonado que se acorta (ola), out_quint."""
    return out_quint((pos - t_in - stagger(i, n, ENTER_SPAN)) / ENTER)


def word(tw, dur, light=False):
    """Estado de la palabra que empezó hace tw s y dura dur s:
    (escala, trazado 0..1, relleno 0..1, enfriado a cantada 0..1). Anticipación: encoge un 4 % antes."""
    if tw < 0:
        ant = smooth((tw + ANTICIP) / ANTICIP)
        return 1 - 0.04 * ant, 0.0, 0.0, 0.0
    grow = out_quint(tw / 0.2)
    scale = 0.96 + 0.06 * grow - 0.02 * smooth((tw - dur) / COOL)
    if light:  # Ligera: sin trazado, solo relleno
        stroke, fill = 1.0, clamp(tw / FILL)
    else:
        t = min(TRACE, max(0.06, 0.7 * dur))
        stroke, fill = clamp(tw / t), clamp((tw - 0.6 * t) / FILL)
    return scale, stroke, fill, smooth((tw - dur) / COOL)


def smoke(pos, layer, w):
    """Desplazamiento (px, 0..w) del humo de la capa `layer`: se desliza despacio con la canción."""
    return (pos * (7.0 + 5.0 * layer) * (1 if layer % 2 == 0 else -1)) % w if w > 0 else 0.0


def heads(pos):
    """Puntos (x, y en 0..1) de las dos cabezas móviles que dibujan círculos en el humo."""
    return [(0.5 + s * 0.22 + 0.12 * math.cos(0.7 * pos + s), 0.2 + 0.08 * math.sin(0.7 * pos * (1.3 if s > 0 else 1)))
            for s in (-1, 1)]


def sheet_y(pos):
    """Altura (·alto) de la lámina horizontal del estribillo: sube y baja despacio por encima de la letra."""
    return 0.13 + 0.03 * bump((pos * 0.25) % 1)

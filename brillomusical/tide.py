"""Marea nocturna: luna sobre una bahía en calma; la letra se posa en la línea de agua (lógica, sin Qt).

Todo lo de la letra y la escena sale de la posición de la canción (pausa y saltos sin tirones); golpe y drop, de
su instante. Desplazamientos de la letra en "em" (positivo = hacia abajo, hacia el agua).
"""
import colorsys
import math

from . import arc
from .effects import bump, clamp, in_out, jit, out_quint, smooth, spring, stagger

SURFACE = 0.62  # línea de agua (·alto)
SIZE, SIZE_MIN = 0.115, 0.06  # cuerpo de letra (·alto)
FALLBACK_HUE, FALLBACK_SAT = 195 / 360, 0.62  # luna fría #6FC3DF para carátulas grises, negras o blancas
NIGHT = (4, 7, 16)  # noche azul
COLD = (5, 12, 14)  # oscuro frío para verdes y amarillos (con NIGHT saldría oliva)

PENDING, SUNG, LIVE_SCALE = 0.45, 0.55, 1.02  # opacidades de pendiente y cantada; escala de la que suena
REF_PENDING, REF_LIVE, REF_SUNG = 0.20, 0.42, 0.35  # peso del reflejo: las cantadas se "mojan"
ANTICIP, LIFT, DIP = 0.12, 0.07, 0.04  # anticipación (s), subida de la que suena y su amago hacia el agua (em)
ACTIVATE, COOL = 0.22, 0.25  # al sitio en 0,22 s; vuelve a reposo como cantada en 0,25 s
LINE_IN, DESCEND = 0.26, 0.25  # cada palabra baja 0,25 em hasta el agua en 0,26 s
STEP, SPAN = 0.07, 0.30  # escalonado: 70 ms por palabra y como mucho 0,30 s la línea
SINK_EM = 0.20  # la línea vieja se hunde 0,2 em (y su reflejo sube a su encuentro)
RING_LIFE, RING_GAP = 1.1, 0.17  # anillos de la palabra que suena
BEAT_RING = 0.9  # anillo del golpe (el único canal fuerte del golpe)

DROP_LEN = 1.6  # Ola Hokusai: recogida 0-0,12 s, la cresta cruza 0,12-1,02 s, el reflejo ondula hasta 1,6 s
CREST_IN, CREST_CROSS = 0.12, 0.9
RETREAT_PX = 8  # px que se retira el agua en la recogida (a 720 de alto)
SPRAY = 30  # gotas de espuma
METEORS = 3  # estrellas fugaces del estribillo
SPARKS = 40  # destellos del camino de la luna


# --- color ---

def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def hue_of(rgb):
    """Matiz con el que trabaja el estilo: gris/negro/blanco → luna fría; amarillo → dorado; verde → esmeralda."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        return FALLBACK_HUE, FALLBACK_SAT
    deg = h * 360
    if 40 <= deg < 70:
        deg -= 15  # amarillo: gira hacia el oro, nunca oliva
    elif 70 <= deg < 160:
        deg = 140 + (deg - 70) * 20 / 90  # verde-amarillo y verde: esmeralda (140-160°)
    return deg / 360, s


def tones(rgb):
    """Versión anterior (la usan garden.py): (tono de la portada, +45°); gris o negro → luz de luna azulada."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.59, 0.55
    s = min(0.90, max(0.55, s))
    return _rgb(h, 0.60, s), _rgb(h + 45 / 360, 0.62, s)


def out_back(t):
    """0→1 pasándose un 10 % (la usan cubes.py y garden.py)."""
    t = clamp(t) - 1
    return 1 + 2.70158 * t ** 3 + 1.70158 * t ** 2


def palette(rgb):
    """(acento, segundo tono +40°) de Marea: L 0,60-0,62 y S 0,62-0,85."""
    h, s = hue_of(rgb)
    s = min(0.85, max(0.62, s))
    return _rgb(h, 0.60, s), _rgb(h + 40 / 360, 0.62, s)


def dark(rgb):
    """Oscuro de base para mezclar con el acento: frío con verdes y amarillos, noche azul con el resto."""
    deg = hue_of(rgb)[0] * 360
    return COLD if 70 <= deg < 175 else NIGHT


# --- palabra y línea ---

def word(tw, dur):
    """(dy en em, escala, opacidad, brillo de la que suena 0..1, peso del reflejo) de una palabra en tw = pos − inicio.

    Antes de sonar: amago hacia el agua (anticipación de 0,12 s); al sonar sube 0,07 em y crece a 1,02; al acabar
    vuelve a reposo como cantada en 0,25 s.
    """
    if tw < -ANTICIP:
        return 0.0, 1.0, PENDING, 0.0, REF_PENDING
    if tw < 0:
        k = smooth((tw + ANTICIP) / ANTICIP)
        return DIP * k, 1.0 - 0.02 * k, PENDING + (1 - PENDING) * 0.5 * k, 0.0, REF_PENDING
    k = out_quint(tw / ACTIVATE)
    dy, s, a, g, ref = DIP * (1 - k) - LIFT * k, 1 + (LIVE_SCALE - 1) * k, 1.0, clamp(tw / 0.10), \
        REF_PENDING + (REF_LIVE - REF_PENDING) * k
    if tw > dur:
        c = smooth((tw - dur) / COOL)
        dy, s, a, g, ref = dy * (1 - c), s + (1 - s) * c, a + (SUNG - a) * c, g * (1 - c), ref + (REF_SUNG - ref) * c
    return dy, s, a, g, ref


def is_current(tw, dur):
    return 0 <= tw < dur


def enter(age, i, n, fast=False):
    """(dy en em, opacidad) de la palabra i de n al entrar su línea: baja 0,25 em hasta el agua, en ola."""
    f = 0.6 if fast else 1.0
    delay = stagger(i, n, min(SPAN, STEP * max(0, n - 1))) * f
    k = out_quint((age - delay) / (LINE_IN * f))
    return -DESCEND * (1 - k), k


def leave(a_old):
    """dy en em de la línea vieja según su opacidad de cruce: se hunde toda a la vez."""
    return SINK_EM * out_quint(1 - a_old)


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común de arc; la última línea se
    queda y se funde en 1,8 s. Índices −1 = ninguna."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) + 0.06 if new > 0 else times[new] - 0.06
    return old, new, a_old, a_new, t_in


def split(widths, space, max_w):
    """Filas: una si cabe; si no, dos partidas cerca del 55 % y con ≥ 2 palabras abajo (sin huérfana)."""
    total = sum(widths) + space * (len(widths) - 1)
    if total <= max_w or len(widths) < 2:
        return [list(range(len(widths)))]
    best, cut, acc = None, 1, 0.0
    for j in range(1, len(widths)):
        acc += widths[j - 1] + (space if j > 1 else 0)
        if len(widths) - j < 2 and len(widths) > 2:
            break
        d = abs(acc - 0.55 * total)
        if best is None or d < best:
            best, cut = d, j
    return [list(range(cut)), list(range(cut, len(widths)))]


def rings(tw):
    """Anillos en el agua de la palabra que suena, nacen al activarse: [(radio relativo, opacidad 0..1)]."""
    out = []
    for k in range(2):
        a = (tw - RING_GAP * k) / RING_LIFE
        if 0 <= a < 1:
            out.append((0.4 + 1.5 * (1 - (1 - a) ** 3), (1 - a) ** 2 * (1.0, 0.6)[k]))
    return out


def beat_ring(age):
    """(radio relativo, opacidad) del anillo grande que abre el golpe bajo la palabra que suena, o None."""
    if not 0 <= age < BEAT_RING:
        return None
    t = age / BEAT_RING
    return 0.5 + 2.6 * out_quint(t), clamp(t / 0.06) * (1 - t) ** 1.5


# --- escena ---

def advance(phase, dpos, v):
    """Fase acumulada: avanza solo en reproducción normal (0 < dpos < 0,1), quieta en pausa y saltos."""
    return phase + dpos * v if 0 < dpos < 0.1 else phase


def speed(energy, chorus, outro):
    """Velocidad del oleaje: más energía y estribillo, más rápido; el final casi quieto."""
    return (0.5 + 0.6 * energy + 0.5 * chorus) * (1 - 0.7 * outro)


def swell(chorus, outro):
    """Amplitud del oleaje: ×2 en el estribillo; el final deja el agua lisa."""
    return (1 + chorus) * (1 - 0.85 * outro)


def drop(age, k=1.0):
    """(retirada 0..1, x del pico de la cresta en fracción del ancho o None, alto de la cresta 0..1, ondulado −1..1).

    Recogida 0-0,12 s: el agua se retira. Impacto 0,12-0,40 s: la cresta se alza por la izquierda y cruza bajo la
    línea hasta 1,02 s. Cola: el reflejo ondula con un muelle (z = 0,5) que se apaga a los 1,6 s.
    """
    if not 0 <= age < DROP_LEN:
        return 0.0, None, 0.0, 0.0
    retreat = smooth(age / CREST_IN) * (1 - smooth((age - CREST_IN) / 0.5))
    x, height = None, 0.0
    t = (age - CREST_IN) / CREST_CROSS
    if 0 <= t < 1.12:
        x = 0.08 + 1.30 * (0.4 * min(t, 1.12) + 0.6 * in_out(t))
        height = smooth((age - CREST_IN) / 0.2) * (1 - smooth((t - 0.85) / 0.27)) * k
    wob = smooth((age - 0.2) / 0.2) * (1 - spring(max(0.0, age - 0.4), 0.45, 0.5)) * k
    return retreat * k, x, height, wob


def spray(j, age, n=SPRAY):
    """(x en fracción del ancho, alto sobre la cresta en fracción del alto, opacidad, radio relativo) o None.

    Cada gota sale de la cresta cuando pasa por su sitio y cae en parábola en 0,7 s.
    """
    tr = CREST_IN + 0.08 + 0.8 * (j / max(1, n - 1)) * 0.9 + 0.05 * jit(j)
    life = 0.55 + 0.25 * jit(j, 1)
    u = age - tr
    if not 0 <= u < life:
        return None
    _, x0, _, _ = drop(tr)
    if x0 is None:
        return None
    vx, vy, g = 0.06 + 0.10 * jit(j, 2), 0.20 + 0.18 * jit(j, 3), 0.9
    up = vy * u - 0.5 * g * u * u
    return x0 - 0.02 + vx * u, min(0.045, up), (1 - u / life) ** 1.4 * 0.9, 0.6 + 0.8 * jit(j, 4)


def sparkle(i, pos):
    """(x relativo −1..1 en radios de luna, profundidad 0..1, opacidad, largo relativo) de un destello del camino."""
    d = jit(i) ** 0.8
    spread = 0.6 + 2.6 * d
    sway = 0.15 * math.sin(0.7 * pos + 6.28 * jit(i, 5))
    tw = 0.5 + 0.5 * math.sin(2 * math.pi * (0.5 + 1.1 * jit(i, 2)) * pos + 6.28 * jit(i, 3))
    return (2 * jit(i, 1) - 1) * spread + sway, d, (0.15 + 0.85 * tw ** 3) * (1 - 0.55 * d), 0.3 + 1.3 * d


def meteor(k, pos, chorus):
    """(x, y, dx, dy, opacidad) en fracción de la pantalla de una estrella fugaz del estribillo, o None."""
    if chorus < 0.05:
        return None
    period = 3.1 + 1.3 * k
    c = (pos + 1.7 * k) / period
    n, u = math.floor(c), c % 1.0
    if u >= 0.2:
        return None
    t = u / 0.2
    x0, y0 = 0.15 + 0.55 * jit(n + 7 * k), 0.05 + 0.22 * jit(n + 7 * k, 1)
    ln = 0.10 + 0.06 * jit(n, 2)
    head = out_quint(t)
    return x0 - 0.9 * ln * head, y0 + 0.35 * ln * head, ln, 0.35 * ln, bump(t) * chorus


def mote(k, pos, lift):
    """(x, y en fracción, radio relativo, opacidad ≤ 0,35) de una mota de bruma de primer plano sobre el agua."""
    x = (jit(k) + pos * (0.004 + 0.006 * jit(k, 1))) % 1.2 - 0.1
    y = 0.80 + 0.17 * jit(k, 2) + 0.01 * math.sin(0.5 * pos + 6.28 * jit(k, 3))
    return x, y, 0.5 + jit(k, 4), min(0.35, (0.10 + 0.12 * lift) * (0.5 + 0.5 * math.sin(0.3 * pos + 6.28 * jit(k))))


def shimmer(row, pos):
    """Vaivén horizontal −1,5..1,5 de la franja `row` del reflejo: onda continua (sin rayas)."""
    return math.sin(1.7 * pos + 0.55 * row) + 0.5 * math.sin(1.1 * pos - 1.3 * row)

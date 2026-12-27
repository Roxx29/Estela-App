"""Fuegos: noche de fiesta; un cohete por palabra que estalla por encima de la letra (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). Las chispas van en radios R.
Momento firma del drop: «Palmera dorada» (un cohete grande, 40 ramas de oro que caen como un sauce).
"""
import colorsys
import math
import random
from functools import lru_cache

from .effects import clamp, out_back, out_quint, smooth, stagger

LINE_Y = 0.44  # centro de la letra (·alto)
SIZE, SIZE_MIN = 0.128, 0.058  # cuerpo de letra (·alto)
GHOST, SUNG = 0.55, 0.82  # pendiente y cantada
ANTI = 0.10  # anticipación: la pendiente encoge un 4 % y se aviva antes de encenderse
SWEEP = 0.15  # la bengala recorre la palabra de izquierda a derecha en SWEEP segundos
RISE = 0.6  # el cohete sale RISE segundos antes de la palabra
LIFE = 1.5  # vida de un estallido
GRAVITY = 0.34  # caída de las chispas (R/s²)
EMBERS = 0.45  # chispas que caen de la línea que se va
BEAT_LIFE = 1.3
GOLD = (255, 201, 74)  # #FFC94A: el oro siempre presente y tono de reserva
# palmera dorada (drop): cohete 0-PALM_RISE s, estallido y sauce durante PALM_LIFE s
PALM_RISE, PALM_LIFE, PALM_N, PALM_N_LIGHT = 0.12, 1.5, 40, 16
PALM_Y, PALM_G, PALM_GAP = 0.20, 1.1, 0.05  # centro (·alto), gravedad (R/s²), paso del historial de la estela
PALM_R = 1.6 * 0.26  # radio de cada carcasa (·alto): 1,6 veces la palmera sola de antes
# tres carcasas (x·ancho útil, y·alto, retraso s, tamaño, semilla): centro, izquierda y derecha; acaba en 1,8 s
SHELLS = ((0.50, PALM_Y, 0.0, 1.0, 11), (0.20, 0.16, 0.10, 0.78, 23), (0.80, 0.16, 0.18, 0.78, 37))
PALM_SPAN = max(d for _, _, d, _, _ in SHELLS) + PALM_RISE + PALM_LIFE
SLOT = 0.4  # fondo: cada 0,4 s de canción puede salir un estallido lejano (más cuanto más fuerte va la canción)
MAX_SPARKS, MAX_LIGHT = 300, 100


_clamp = clamp


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """4 colores de pólvora (S 0,85): portada, vecino, oro y segunda voz. Gris o negra: oro; verdes: esmeralda."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:  # reserva: oro con un vecino ámbar y la segunda voz magenta
        return [_rgb(0.118, 0.62, 0.9), _rgb(0.07, 0.62, 0.85), GOLD, _rgb(0.91, 0.64, 0.85)]
    deg = h * 360
    if 60 <= deg < 160:  # verde-amarillo y verde → esmeralda (sin oliva); el vecino, hacia el turquesa
        h = (135 + 15 * (deg - 60) / 100) / 360
    elif 40 <= deg < 60:  # amarillo: hacia naranja, para no confundirse con el oro
        h = (deg - 12) / 360
    n = h + 0.11 if not 0.15 < (h + 0.11) % 1.0 < 0.36 else h - 0.08  # el vecino nunca cae en verde-amarillo
    return [_rgb(h, 0.62, 0.85), _rgb(n, 0.64, 0.85), GOLD, _rgb(h - 0.17, 0.66, 0.85)]


@lru_cache(maxsize=256)
def spray(seed, n):
    """n chispas (dx, dy, tamaño 0..2) de un estallido: corona exterior y unas pocas dentro."""
    rnd = random.Random(seed)
    out = []
    for k in range(n):
        a = 2 * math.pi * (k + rnd.uniform(-0.35, 0.35)) / n
        inner = k % 4 == 3
        v = rnd.uniform(0.40, 0.66) if inner else rnd.uniform(0.86, 1.06)
        out.append((math.cos(a) * v, math.sin(a) * v, 0 if inner else 1 + (rnd.random() < 0.3)))
    return tuple(out)


def spark(dx, dy, t):
    """Posición (en R) de una chispa t segundos después: sale disparada, se frena y cae."""
    k = 1 - math.exp(-4.2 * t)
    return dx * k, dy * k + GRAVITY * t * t


def fade(t, life=LIFE):
    """Opacidad de un estallido de edad t (0 fuera de su vida)."""
    if not 0 <= t < life:
        return 0.0
    return min(1.0, (1 - t / life) * 1.7)


def rocket(tw, rise=RISE):
    """Avance 0..1 del cohete de una palabra que empieza dentro de -tw segundos; None si no vuela."""
    if not -rise <= tw < 0:
        return None
    u = 1 + tw / rise
    return 1 - (1 - u) ** 2.2


def word(tw, dur):
    """(opacidad, calor blanco 0..1, escala) de una palabra que empieza dentro de -tw segundos (o empezó hace tw).

    Anticipación en [-ANTI, 0): se aviva y encoge a 0,96; al encenderse llega a 1,02 con una pasada leve.
    """
    if tw < -ANTI:
        return GHOST, 0.0, 1.0
    if tw < 0:
        k = smooth((tw + ANTI) / ANTI)
        return GHOST + (0.92 - GHOST) * k, 0.0, 1 - 0.04 * k
    if tw <= dur:
        a, scale = 1.0, 0.96 + 0.06 * out_back(tw / 0.25, 1.7)
    else:
        k = smooth((tw - dur) / 0.25)
        a, scale = 1 + (SUNG - 1) * k, 1.02 - 0.02 * k
    return a, _clamp(1 - (tw - 0.06) / 0.5), scale


def sweep(tw):
    """Avance 0..1 de la bengala que enciende la palabra (1 = ya encendida entera)."""
    return 1.0 if tw >= SWEEP else _clamp(tw / SWEEP) ** 0.8


def enter(age, i, n):
    """Entrada de la palabra i de n de la línea: 0..1, ola de 70 ms por palabra (≤ 0,22 s) con huecos que se acortan."""
    return out_quint((age - stagger(i, n, min(0.22, 0.07 * max(0, n - 1)))) / 0.18)


def palm(seed=11, n=PALM_N):
    """Ramas de la palmera: (dx, dy) en R. Abanico hacia arriba y a los lados (el sauce cae fuera de la letra)."""
    rnd = random.Random(seed)
    out = []
    for k in range(n):
        a = -math.pi / 2 + (k / (n - 1) - 0.5) * 2 * 0.80 * math.pi + rnd.uniform(-0.05, 0.05)
        v = rnd.uniform(0.80, 1.06)
        out.append((math.cos(a) * v, math.sin(a) * v))
    return tuple(out)


def branch(dx, dy, t):
    """Punta de una rama t segundos después del estallido: se abre rápido, flota y cae como un sauce."""
    if t <= 0:
        return 0.0, 0.0
    k = 1 - math.exp(-3.6 * t)
    return dx * k, dy * k + PALM_G * t * t * (0.25 + 0.75 * min(1.0, t / 0.5))


def palm_phase(dt):
    """Fases del momento firma: ("rise", 0..1) · ("burst", t desde el estallido) · None fuera."""
    if 0 <= dt < PALM_RISE:
        return "rise", dt / PALM_RISE
    if PALM_RISE <= dt < PALM_RISE + PALM_LIFE:
        return "burst", dt - PALM_RISE
    return None


def palm_fade(t):
    """Opacidad de las ramas: llenas hasta 0,7 s y luego se apagan con chisporroteo hasta PALM_LIFE."""
    return 1.0 if t < 0.7 else _clamp(1 - (t - 0.7) / (PALM_LIFE - 0.7)) ** 1.4


def arms(dt):
    """El público levanta los brazos con la palmera (0..1)."""
    return smooth((dt - 0.05) / 0.2) * (1 - smooth((dt - 1.4) / 0.5)) if dt >= 0 else 0.0


def density(lift, outro=0.0):
    """Probabilidad de estallido lejano por hueco: estrofa ~1 cada 3 s, estribillo ~1 cada 0,8 s, final casi nada."""
    return _clamp(0.10 + 0.55 * lift) * (1 - 0.9 * outro)


def ambient(pos, lift, outro=0.0, life=LIFE):
    """Estallidos lejanos vivos en pos: [(edad, hueco k, peso 0..1)]; solo de la posición.

    El peso sube suave al cruzar el umbral: si la canción se anima a mitad de un estallido, no aparece de golpe.
    """
    out = []
    d = density(lift, outro)
    for k in range(max(0, int((pos - life) / SLOT)), int(pos / SLOT) + 1):
        age = pos - k * SLOT
        weight = _clamp((d - (k * 0.6180339 + 0.31) % 1.0) / 0.08)
        if 0 <= age < life and weight > 0:
            out.append((age, k, weight))
    return out

"""Cromo (Kung Fury): letra de metal pulido en un plató synthwave con suelo de espejo (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones); golpe y drop usan el reloj,
pero son envolventes cortas que se apagan solas. El cruce entre líneas es el común de `arc`.
"""
import colorsys
import math

from .effects import bump, clamp, in_out, jit, out_back, out_cubic, out_quint, smooth, stagger

FLOOR = 0.63  # horizonte y suelo de espejo (·alto): la letra se apoya encima y se refleja debajo
SIZE, SIZE_MIN = 0.2, 0.09  # cuerpo de letra (·alto)
PENDING, SUNG = 1.0, 0.62  # opacidad del metal cepillado (pendiente) y del metal mate (cantada)
BRUSHED = ((178, 182, 192), (112, 116, 126))  # metal cepillado al ~60 % de luz: legible (≥ 3:1) sobre el velo
VEIL = (13, 12, 18)  # color real detrás de la letra (velo horneado sobre el plató)
REFLECT, FOG = 0.25, 0.17  # opacidad del reflejo y alto (·alto) en que se funde con el suelo
SETTLE = 0.25  # lo que tarda la que suena en pasar a mate
SHEEN, SHEEN_EVERY = 0.25, 1.6  # la franja cruza la palabra al activarse y vuelve cada SHEEN_EVERY
ENTER, SPAN = 0.18, 0.12  # entrada de cada palabra y escalonado máximo de la línea (línea entera ≤ 0,30 s)
RESERVE = (90, 200, 250)  # #5AC8FA, cromo azul: carátula gris, negra o blanca
SPOTS = (0.2, 0.5, 0.8)  # focos de la estrofa (fracción del ancho libre); el estribillo añade EXTRA
EXTRA = (0.35, 0.65)
SIG = 1.4  # duración del momento firma del drop


def tint(rgb):
    """Acento de la carátula con L 0,6 y S ≥ 0,6; verdes hacia esmeralda; sin color: cromo azul."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    if 75 / 360 <= h <= 160 / 360:  # verde-amarillo → esmeralda (nunca oliva)
        h = (140 + (h * 360 - 140) * 0.4) / 360
    r, g, b = colorsys.hls_to_rgb(h, 0.6, max(0.6, min(0.85, s)))
    return round(r * 255), round(g * 255), round(b * 255)


# --- palabra ---

def lit(tw, dur):
    """Peso del metal brillante: sube en la anticipación (desde −0,06 s) y en 0,10 s está entero; al terminar
    baja a mate en SETTLE."""
    if tw < -0.06:
        return 0.0
    if tw <= dur:
        return smooth((tw + 0.06) / 0.10)
    return 1.0 - smooth((tw - dur) / SETTLE)


def scale(tw, dur):
    """Escala de la palabra: encoge a 0,96 antes de sonar (anticipación), salta a 1,02 con una pasada pequeña
    (out_back c=1) y vuelve a 1 al pasar a cantada."""
    if tw < -0.12:
        return 1.0
    if tw < 0:
        return 1.0 - 0.04 * smooth((tw + 0.12) / 0.12)
    if tw <= dur:
        return 0.96 + 0.06 * out_back(tw / 0.22, 1.0)
    return 1.02 - 0.02 * smooth((tw - dur) / SETTLE)


def flash(tw):
    """Destello blanco de la palabra al activarse: 0,3 s, como mucho 0,18."""
    if not 0 <= tw < 0.3:
        return 0.0
    return 0.18 * smooth(tw / 0.04) * (1 - tw / 0.3) ** 2


def sheen(tw):
    """Centro de la franja de brillo en la palabra (−0,25..1,25), o None si no pasa ahora."""
    if tw < 0:
        return None
    t = tw % SHEEN_EVERY
    return -0.25 + 1.5 * t / SHEEN if t < SHEEN else None


def enter(i, n, t):
    """Entrada de la palabra i de n, t = segundos desde que la línea empieza a entrar.
    (opacidad, escala, desvío en cuerpos: negativo = arriba): baja del techo, 0,92 → 1 con out_back c=0,9."""
    u = clamp((t - stagger(i, n, min(SPAN, 0.07 * (n - 1)))) / ENTER)
    if u <= 0:
        return 0.0, 0.92, -0.3
    return out_quint(u), 0.92 + 0.08 * out_back(u, 0.9), -0.3 * (1 - out_quint(u))


def rise(a_old):
    """Subida (en cuerpos) de la línea que se va según su opacidad: toda a la vez, out_quint."""
    return 0.28 * out_quint(1 - a_old)


# --- escena ---

def grid_speed(energy, chorus, outro):
    """Filas de rejilla por segundo de canción: la energía y el estribillo aceleran; el final frena."""
    return (0.35 + 0.5 * energy + 0.9 * chorus) * (1 - 0.7 * outro)


def grid_rows(phase, n=12):
    """[(y 0..1 bajo el horizonte, opacidad)] de las filas de la rejilla que avanza hacia la cámara."""
    out = []
    for i in range(n):
        u = ((i + phase) % n) / n
        out.append((u ** 2.2, smooth(u / 0.25) * (0.35 + 0.65 * u)))
    return out


def spots(pos, chorus, outro):
    """[(x fracción del ancho libre, opacidad base, extra)] de los focos de izquierda a derecha.
    En el estribillo entran 2 más; en el final se apagan de uno en uno (de fuera a dentro)."""
    xs = sorted([(x, False) for x in SPOTS] + [(x, True) for x in EXTRA])
    order = sorted(range(len(xs)), key=lambda k: -abs(xs[k][0] - 0.5))  # primero los de fuera
    out = []
    for k, (x, extra) in enumerate(xs):
        off = order.index(k) / len(xs)
        a = (chorus if extra else 1.0) * (1 - smooth((outro - off) / 0.2))
        out.append((x + 0.012 * math.sin(0.4 * pos + 2.1 * k), a, extra))
    return out


def motes(pos, n):
    """[(x 0..1, y 0..1, tamaño 0..1, opacidad)] del polvo que flota en los haces (determinista por índice)."""
    out = []
    for i in range(n):
        j, k = jit(i, 1), jit(i, 2)
        y = (k - 0.018 * pos * (0.5 + j)) % 1.0
        x = (j + 0.02 * math.sin(0.5 * pos + 6 * k)) % 1.0
        out.append((x, 0.05 + 0.55 * y, 0.4 + 0.6 * jit(i, 3), bump(y) * (0.5 + 0.5 * jit(i, 4))))
    return out


# --- momento firma del drop: «barrido especular y estrella» ---

def gather(age):
    """Recogida (0-0,12 s) y vuelta: oscuridad añadida a la escena 0..0,15."""
    if not 0 <= age < 0.5:
        return 0.0
    return 0.15 * (smooth(age / 0.12) if age < 0.12 else 1 - smooth((age - 0.12) / 0.38))


def spot_power(k, age):
    """Multiplicador del foco k (de izquierda a derecha) en el drop: se apagan (0-0,12 s), se encienden en
    secuencia cada 60 ms con un fogonazo de lámpara y vuelven a su luz en la cola."""
    if not 0 <= age < SIG:
        return 1.0
    if age < 0.12:
        return 1.0 - 0.9 * smooth(age / 0.12)
    on = age - 0.12 - 0.06 * k
    if on < 0:
        return 0.1
    return 0.1 + 0.9 * smooth(on / 0.05) + 0.9 * (1 - clamp(on / 0.6)) ** 2 * smooth(on / 0.05)


def band(age):
    """Franja especular que cruza toda la línea entre 0,12 y 0,52 s: centro 0..1 (−0,15..1,15) o None."""
    if not 0.12 <= age < 0.52:
        return None
    return -0.15 + 1.3 * in_out((age - 0.12) / 0.4)


def star(age):
    """Estrella de 4 puntas sobre la última letra (0,45-1,25 s): (opacidad, escala, giro en grados) o None."""
    t = age - 0.45
    if not 0 <= t < 0.8:
        return None
    u = t / 0.8
    return smooth(t / 0.06) * (1 - u) ** 1.5, 0.6 + 0.4 * out_back(clamp(t / 0.25), 1.4), 45 * out_cubic(u)


def mirror(age):
    """Brillo extra del suelo de espejo cuando nace la estrella: 0..1."""
    t = age - 0.45
    if not 0 <= t < 0.9:
        return 0.0
    return smooth(t / 0.08) * (1 - t / 0.9) ** 2

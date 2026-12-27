"""Túnel: anillos que vienen hacia la cámara desde un punto de fuga y palabras que salen de él (lógica, sin Qt).

Todo lo de la letra y el avance de los anillos sale de la posición de la canción: pausa y saltos sin tirones.
Momento firma del drop: «salto al hiperespacio» (recogida, estelas radiales y anillos a ×4, cola de 1,2 s).
"""
import colorsys
import math

from . import arc
from .effects import bump, clamp, jit, out_back, out_cubic, out_quint, smooth


RINGS, RINGS_LIGHT = 12, 6
VP_Y, TEXT_Y = 0.40, 0.50  # punto de fuga (algo por encima de la letra) y centro de la letra (·alto)
SIZE, SIZE_MIN = 0.18, 0.08  # cuerpo de letra (·alto)
DEPTH = 14.0  # el anillo más lejano está DEPTH+1 veces más lejos que el más cercano
SPEED_MIN, SPEED_MAX = 0.35, 1.2  # anillos por segundo según la energía
KICK, KICK_T = 0.4, 0.25  # golpe (único canal fuerte): acelerón del 40 % que vuelve en 250 ms
LEAD, FLY, START = 0.10, 0.26, 0.6  # la palabra sale del punto de fuga 0,10 s antes; vuelo; escala inicial
BEHIND = 0.85  # hasta esta escala la palabra viaja por detrás del velo
PEND, SUNG = 0.42, 0.55  # opacidad de pendientes y cantadas
EXIT_GROW = 0.22  # la línea vieja crece un 22 % al pasar junto a la cámara (no más: se cortaba)
BAND, BAND_A = 30, 0.35  # los anillos, a 0,35 dentro de la caja de la letra + 30 px
WARP_T, STREAKS = 1.6, 40  # drop: duración del salto y estelas radiales
FLASH = 0.15  # fogonazo del impacto (≤ 0,18, 2 fotogramas)
RESERVE = (124, 77, 255)  # #7C4DFF: carátula gris, negra o blanca
COLD = (5, 12, 14)  # oscuro frío para verdes (con el NIGHT violeta salen oliva)


def tone(rgb):
    """Acento vivo (L 0,52-0,65, S ≥ 0,7). Gris → violeta propio; verde-amarillo → esmeralda; verde L ≥ 0,58."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in RESERVE))
    deg = h * 360
    if 70 <= deg < 100:
        deg += 25
    lo = 0.58 if 40 <= deg <= 160 else 0.52
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(deg / 360, min(0.62, max(lo, l)), max(0.7, s)))


def base(accent):
    """Oscuro de las superficies grandes: frío para verdes y amarillos (sin oliva), violeta noche para el resto."""
    h = colorsys.rgb_to_hls(*(v / 255 for v in accent))[0] * 360
    return COLD if 40 <= h <= 160 else (3, 3, 8)


# --- velocidad de los anillos ---

def warp(age):
    """Multiplicador de velocidad del drop: recogida (×0,4), impacto (×4) y cola que vuelve a ×1 en 1,2 s."""
    if not 0 <= age < WARP_T:
        return 1.0
    if age < 0.12:
        return 1 - 0.6 * smooth(age / 0.12)
    if age < 0.40:
        return 0.4 + 3.6 * out_quint((age - 0.12) / 0.28)
    return 4 - 3 * out_cubic((age - 0.40) / 1.2)


def squeeze(age):
    """Radio de los anillos en el drop: se cierran un 10 % en la recogida y se abren de golpe en el impacto."""
    if not 0 <= age < 0.40:
        return 1.0
    return 1 - 0.1 * smooth(age / 0.12) if age < 0.12 else 0.9 + 0.1 * out_back((age - 0.12) / 0.28, 1.4)


def speed(energy, beat_age, drop_age):
    """Anillos por segundo: energía, acelerón del golpe y salto del drop."""
    v = SPEED_MIN + (SPEED_MAX - SPEED_MIN) * clamp(energy)
    if 0 <= beat_age < KICK_T:
        v *= 1 + KICK * (1 - beat_age / KICK_T)
    return v * warp(drop_age)


def advance(phase, dpos, v):
    """Fase nueva tras avanzar dpos s de canción. Pausa (0), saltos y vueltas atrás no la mueven. (Lo usa ink_view.)"""
    return phase + dpos * v if 0 < dpos < 0.1 else phase


def rings(phase, n):
    """[(profundidad 0 lejos..1 cerca, opacidad, índice del anillo)] de lejos a cerca."""
    out = []
    for i in range(n):  # n par: los anillos vecinos alternan de color (estribillo a dos tonos)
        z = ((i + phase) % n) / n
        out.append((z, clamp(z / 0.25) * clamp((1 - z) / 0.08), i % 2))
    return sorted(out)


def radius(z, near):
    """Radio en perspectiva de un anillo a profundidad z (near = radio del más cercano)."""
    return near / (1 + (1 - z) * DEPTH)


# --- palabra ---

def fly(tw):
    """Vuelo de la palabra desde el punto de fuga, tw = pos − inicio: (avance 0..1, escala, opacidad) o None.

    Sale LEAD s antes (anticipación), con escala 0,6 y alfa 0; se hace visible al acercarse a su sitio (no cruza
    a sus vecinas a la vista) y llega con una pasada del 4 %.
    """
    u = (tw + LEAD) / FLY
    if u < 0:
        return None
    k = out_quint(u)
    return k, START + (1 - START) * out_back(u, 1.0), smooth((k - 0.62) / 0.33)


def pending(tw):
    """(opacidad, escala) de la pendiente en su sitio. Anticipación: 0,16-0,08 s antes se aviva y encoge a 0,96
    («coge aire»); después se apaga mientras llega la que vuela (una sola copia legible)."""
    pre = smooth((tw + 0.16) / 0.08)
    u = (tw + LEAD) / FLY
    out = smooth((out_quint(u) - 0.6) / 0.2) if u > 0 else 0.0
    return (PEND + 0.28 * pre) * (1 - out), 1 - 0.04 * pre


def lit(tw, dur):
    """Encendido de la palabra: 1 mientras suena; se apaga en 0,25 s al terminar."""
    return 1.0 if tw <= dur else 1 - clamp((tw - dur) / 0.25)


def grow(a_old):
    """Escala de la línea vieja (pasa junto a la cámara) a partir de su alfa de cruce."""
    return 1 + EXIT_GROW * out_cubic(1 - max(0.0, a_old) ** 0.5)


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva) con el cruce común; la última línea se funde en 1,8 s."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    return old, new, a_old, a_new


# --- drop: salto al hiperespacio ---

def hyper(age, n=STREAKS):
    """Estelas radiales: [(ángulo, cola, cabeza, opacidad)], cola y cabeza en fracción del ancho.

    0-0,12 s nada (recogida); 0,12-0,40 s se estiran desde el centro hasta 0,5·w (out_quint);
    0,40-1,6 s se encogen hacia fuera y se apagan.
    """
    if not 0.12 <= age < WARP_T:
        return []
    out = []
    for i in range(n):
        k = jit(i, 5)
        r0 = 0.02 + 0.03 * k
        ln = 0.5 * (0.55 + 0.45 * jit(i, 9))
        if age < 0.40:
            tail, head = r0, r0 + ln * out_quint((age - 0.12) / 0.28 * (1.1 - 0.2 * k))
            a = smooth((age - 0.12) / 0.08)
        else:
            v = out_cubic((age - 0.40) / 1.2)
            tail, head = r0 + (ln + 0.25) * v, r0 + ln + 0.3 * v
            a = (1 - v) ** 1.5
        out.append((i * 2.39996 + k, tail, head, a * (0.55 + 0.45 * k)))
    return out


def flash(age):
    """Fogonazo del impacto: 0,15 durante 2 fotogramas (fotosensibilidad: ≤ 0,18)."""
    return FLASH if 0.12 <= age < 0.153 else 0.0


def flare(age):
    """Estallido de luz en el punto de fuga durante el salto (0..1)."""
    if not 0.08 <= age < 1.2:
        return 0.0
    return smooth((age - 0.08) / 0.1) if age < 0.18 else (1 - out_cubic((age - 0.18) / 1.02))


def motes(phase, n):
    """Motas que vienen hacia la cámara: [(ángulo, fracción del radio del anillo, profundidad, opacidad)]."""
    out = []
    for k in range(n):
        z = (phase * 0.45 + jit(k, 3)) % 1.0
        out.append((jit(k, 1) * math.tau, 0.35 + 0.6 * jit(k, 2), z, clamp(z / 0.3) * clamp((1 - z) / 0.15)))
    return out


# --- escena por partes de la canción ---

LIGHTS = 4  # luces de servicio por anillo de pared
SPIN = 15.0  # grados por segundo de canción a tope (estribillo)
BURST, BURST_K = 0.3, 1.2  # cambio de línea: un acelerón corto (el ×4 queda para el drop)


def pace(lift, outro=0.0):
    """Multiplicador de velocidad por la parte de la canción: estrofa lenta, estribillo rápido, final que frena."""
    return (0.6 + 1.2 * clamp(lift)) * (1 - 0.7 * clamp(outro))


def burst(age):
    """Acelerón del cambio de línea (1..1+BURST_K) a los age s de empezar la línea."""
    return 1 + BURST_K * bump(age / BURST) if 0 <= age < BURST else 1.0


def spin_rate(lift, chorus):
    """Giro de las paredes (grados por segundo de canción): casi quieto en la estrofa, 15°/s en el estribillo."""
    return SPIN * (0.15 * clamp(lift) + 0.85 * clamp(chorus))


def turn(drop_age):
    """Giro extra del drop: 90° en 1 s con entrada y salida suaves."""
    return 90.0 * smooth(drop_age / 1.0) if drop_age >= 0 else 0.0


def lights(phase, n, spin):
    """[(profundidad, opacidad, ángulo en grados)] de las luces de las paredes, entre anillo y anillo."""
    out = []
    for z, a, _ in rings(phase + 0.5, n):
        for k in range(LIGHTS):
            out.append((z, a, spin + k * 360.0 / LIGHTS))
    return out

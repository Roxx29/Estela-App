"""Escarcha: cristal empañado de noche; la palabra que suena se desempaña como escrita con el dedo (lógica, sin Qt).

Todo lo de la letra y de la escena sale de la posición de la canción: pausa y saltos sin tirones.
Lo que depende del reloj (gotas del golpe y la cristalización del drop) se apaga solo en poco tiempo.
"""
import colorsys
import math

from . import color
from .effects import clamp, out_cubic, out_quint, smooth, stagger

RESERVE = (154, 217, 255)  # #9AD9FF: tono propio con carátulas grises, negras o blancas
ICE = (232, 242, 255)  # escarcha y dendritas: blanco azulado, nunca teñidas
FOG = (30, 40, 54)  # vaho: azul pizarra oscuro (con alfa variable en el horneado)
NIGHT = (5, 9, 16)  # la calle de noche tras el cristal
SIZE, SIZE_MIN = 0.15, 0.08  # cuerpo de letra (·alto)
TEXT_Y = 0.45  # centro de la letra (·alto)
WIPE = 0.22  # el dedo recorre la palabra (activación ≤ 0,25 s)
ANTIC = 0.10  # anticipación: el vaho de la palabra se aviva justo antes
REFOG, SUNG = 0.8, 0.5  # la cantada se vuelve a empañar despacio hasta el 50 %
PEND = 0.55  # opacidad de las pendientes (blanco, con escarcha al 25 %)
WORD_IN, LINE_SPAN = 0.14, 0.16  # entrada por palabra y escalonado máximo: la línea entera en ≤ 0,30 s
DRIP_LIFE = 1.6  # gotas del golpe
GATHER, IMPACT, TAIL = 0.12, 0.40, 1.6  # drop: recogida, impacto, fin de la cola (s)
HOLE_REFOG = 1.2  # el círculo desempañado se vuelve a empañar en 1,2 s
FOG_REF = (96, 108, 124)  # el vaho más claro sobre el que puede caer una letra (zona de escarcha)


def _turn(deg):
    """Giro de matiz sin oliva: amarillo (40-60°) → ámbar; verde-amarillo (60-100°) → esmeralda (130-145°)."""
    if 40 <= deg < 60:
        return deg - 15
    if 60 <= deg < 100:
        return 130 + 15 * (deg - 60) / 40
    return deg


def tone(rgb):
    """Acento: L 0,55-0,65 y S ≥ 0,6; gris, negro o blanco → RESERVE; verde-amarillo gira a esmeralda (sin oliva)."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in RESERVE))
    deg = _turn(h * 360)
    s = min(0.85, max(0.6, s))
    l = min(0.65, max(0.55, l))
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(deg / 360 % 1, l, s))


def far_rgb(rgb):
    """Píxel de la carátula como luz de ciudad tras el vaho: S ≤ 0,35 y L ≤ 0,25, mezclado con la noche fría."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    deg = _turn(h * 360)
    out = colorsys.hls_to_rgb(deg / 360 % 1, min(0.25, 0.08 + 0.28 * l), min(0.35, s))
    return color.mix(tuple(round(v * 255) for v in out), NIGHT, 0.3)


def lift(mean, bg, min_contrast=5.0):
    """Cuánto blanco (0..1) mezclar con el color medio de la carátula para leerse sobre el vaho."""
    for k in range(21):
        if color.contrast(color.mix(mean, (255, 255, 255), k / 20), bg) >= min_contrast:
            return k / 20
    return 1.0


def wipe(tw):
    """Avance 0..1 del dedo sobre la palabra (arranque inmediato, frenada larga)."""
    return out_quint(tw / WIPE) if tw > 0 else 0.0


def antic(tw):
    """Anticipación 0..1 en los ANTIC s previos: el vaho de la palabra se aviva y ella encoge un poco."""
    return smooth((tw + ANTIC) / ANTIC) if -ANTIC <= tw < 0 else 0.0


def clarity(tw, dur):
    """Opacidad de lo desempañado: 1 mientras suena; luego baja a SUNG en REFOG s."""
    if tw < 0:
        return 0.0
    if tw <= dur:
        return 1.0
    return 1.0 + (SUNG - 1.0) * smooth((tw - dur) / REFOG)


def word_in(age, i, n):
    """Entrada 0..1 de la palabra i de n (condensa en el vaho): escalonado que se acorta, línea en ≤ 0,30 s."""
    span = min(LINE_SPAN, 0.075 * max(0, n - 1))
    return out_quint((age - stagger(i, n, span)) / WORD_IN)


def _rand(seed, k):
    x = math.sin(seed * 12.9898 + k * 78.233) * 43758.5453
    return x - math.floor(x)


def drips(beats, now, n=1):
    """Gotas que resbalan tras los golpes: [(x 0..1, y 0..1, tamaño 0.6..1.2, opacidad, estela 0..1)]."""
    out = []
    for t in beats:
        age = now - t
        if not 0 <= age < DRIP_LIFE:
            continue
        seed = int(t * 1000) % 100003
        for k in range(n):
            x = 0.05 + 0.9 * _rand(seed, k)
            y0 = 0.03 + 0.4 * _rand(seed, k + 7)
            g = 0.22 + 0.3 * _rand(seed, k + 13)  # cada gota baja a su ritmo, acelerando
            stall = 0.12 * _rand(seed, k + 19)  # se queda quieta un instante antes de soltarse
            a = max(0.0, age - stall)
            y = y0 + g * a * a + 0.02 * a
            x += 0.004 * math.sin(9 * a + k)
            alpha = clamp(age / 0.06) * clamp((DRIP_LIFE - age) / 0.4)
            if y < 1.05 and alpha > 0:
                out.append((x, y, 0.6 + 0.6 * _rand(seed, k + 3), alpha, clamp((y - y0) / 0.25)))
    return out


def crystal(d, strength=1.0):
    """Momento firma «Cristalización» a los d s del drop: (recogida, grietas, dendritas, círculo, fogonazo), 0..1.

    0-0,12 s el cristal cruje y la escena se recoge; 0,12-0,40 s las dendritas crecen desde los 4 bordes y un
    círculo detrás de la línea se desempaña; cola hasta 1,6 s: todo vuelve a su sitio."""
    if d < 0 or d >= TAIL:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    gather = smooth(d / GATHER) * (1 - smooth((d - GATHER) / 0.12))
    crack = smooth(d / GATHER) * (1 - smooth((d - 0.9) / (TAIL - 0.9)))
    k = (d - GATHER) / (IMPACT - GATHER)
    reach = out_quint(k) * (1 - smooth((d - IMPACT) / (TAIL - IMPACT))) if d > GATHER else 0.0
    hole = out_cubic(k) * (1 - smooth((d - IMPACT) / HOLE_REFOG)) if d > GATHER else 0.0
    flash = 0.14 if GATHER <= d < GATHER + 0.034 else 0.0  # ≤ 0,18 y ≤ 2 fotogramas
    return tuple(v * strength for v in (gather, crack, reach, hole, flash))


CAR_EVERY = 11.0  # s de canción entre coche y coche


def headlights(pos):
    """(x 0..1 del coche, opacidad) de los faros que cruzan la calle tras el cristal; None entre coches."""
    u = (max(0.0, pos) % CAR_EVERY) / 3.0  # cruza en 3 s
    if u >= 1:
        return None
    return -0.15 + 1.3 * u, math.sin(math.pi * u) ** 0.5


def scene(lift, chorus, outro):
    """(vaho, alcance del hielo ·ancho, farolas, ventisca, velocidad, oscurecer) según la parte de la canción.

    Estrofa: vaho 0,35, hielo en las esquinas. Estribillo: vaho 0,25, el hielo avanza y entra la ventisca.
    Final: el vaho se cierra, la calle se apaga y todo va más despacio."""
    lift, chorus, outro = clamp(lift), clamp(chorus), clamp(outro)
    return (0.35 - 0.10 * chorus + 0.55 * outro, min(0.42, 0.07 + 0.13 * chorus + 0.22 * outro),
            (0.5 + 0.4 * lift) * (1 - 0.6 * outro), 0.8 * chorus * (1 - outro), 1 - 0.7 * outro, 0.3 * outro)

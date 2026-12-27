"""Marquesina: letrero de teatro de bombillas (lógica, sin Qt).

La letra y el recorrido de las luces salen de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys
import math

from . import arc
from .effects import bump, clamp, out_back, out_cubic, out_quint, smooth, stagger

LETTER = 0.025  # s por letra: la palabra se enciende letra a letra de izquierda a derecha
IGNITE = 0.18  # tope del barrido de encendido de una palabra
COOL = 0.30  # de encendida a "cantada"
PRE = 0.10  # anticipación: el filamento se calienta antes de encenderse
POP = 1.04  # escala de la que suena; el hueco entre palabras ya la reserva (no se pierde el espacio)
PERIOD = 5  # una luz viva cada 5 bombillas
TAIL = (1.0, 0.62, 0.22, 0.0, 0.0)  # brillo según la distancia a la cabeza
RESERVE = (255, 179, 71)  # #FFB347: bombilla cálida para carátulas grises
THEATER = (132, 16, 30)  # rojo de teatro del telón (el acento solo lo tiñe ≤ 22 %)
# momento firma «persecución que acaba en todo encendido»: apagón, aceleración a 40 pasos/s y cola
GATHER, IMPACT, DROP = 0.12, 0.40, 1.6
WAVE, WAVE_WIDTH = 0.45, 0.13
THRESHOLD = 120  # alfa mínimo del texto para poner una bombilla


def _clamp(v):
    return clamp(v)


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(acento del marco, segundo tono). Gris o negra: bombilla cálida #FFB347 y dorado.

    Amarillos giran hacia naranja y verde-amarillos hacia esmeralda, para que al oscurecer no salga oliva."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        return RESERVE, _rgb(0.12, 0.60, 0.85)
    deg = h * 360
    if 40 <= deg < 70:
        h -= 15 / 360
    elif 70 <= deg < 100:
        h += 25 / 360
    green = 70 <= deg < 160
    return _rgb(h, 0.58 if green else 0.55, min(0.85, max(0.62, s))), _rgb(h + 0.45, 0.60, 0.85)


def sweep_time(n, dur):
    """Duración del encendido letra a letra (25 ms por letra, como mucho min(0,18, 0,5·dur))."""
    return max(0.04, min(LETTER * max(1, n), IGNITE, 0.5 * max(dur, 0.08)))


def ignite(tw, dur, n=6):
    """(fracción encendida de izquierda a derecha, opacidad de la luz plena, ya cantada) a tw s de empezar."""
    if tw < 0:
        return 0.0, 0.0, False
    sw = sweep_time(n, dur)
    done = tw > max(dur, sw)
    a = 1 - _clamp((tw - max(dur, sw)) / COOL) if done else 1.0
    return _clamp(tw / sw), a, done


def warm(tw):
    """Anticipación 0..1: el filamento de la palabra siguiente se calienta en los PRE s previos."""
    return smooth((tw + PRE) / PRE) if -PRE <= tw < 0 else 0.0


def pop(tw, dur):
    """Escala de la palabra: encoge un pelo al calentarse, crece a POP con sobrepaso y vuelve al enfriarse."""
    if tw < 0:
        return 1 - 0.015 * warm(tw)
    grow = (POP - 1) * min(1.0, out_back(_clamp(tw / 0.22), 1.3))
    if tw > dur:
        grow *= 1 - smooth((tw - dur) / COOL)
    return 1 + grow


def entry(age, i, n):
    """Alfa de la palabra i al entrar la línea: se encienden en ola (60-90 ms, huecos que se acortan)."""
    return out_quint((age - stagger(i, n, min(0.27, 0.075 * max(1, n - 1)))) / 0.12)


def rate(lift, drop_age):
    """Pasos por segundo de la persecución: 4 en calma, ~10 con fuerza; en el drop acelera hasta 40 y vuelve."""
    base = 4 + 6 * lift
    if GATHER <= drop_age < IMPACT:
        return base + (40 - base) * ((drop_age - GATHER) / (IMPACT - GATHER)) ** 2
    if IMPACT <= drop_age < DROP:
        return 40 + (base - 40) * out_cubic((drop_age - IMPACT) / (DROP - IMPACT))
    return base


def allon(age):
    """Luz plena de todas las bombillas en el drop: 0 en el apagón, sube hasta 1 en el impacto y baja en la cola."""
    if not GATHER <= age < DROP:
        return 0.0
    if age < IMPACT:
        return smooth((age - GATHER) / (IMPACT - GATHER))
    return 1 - smooth((age - IMPACT) / (DROP - IMPACT))


def chase(i, phase, drop_age=-1.0):
    """Brillo 0..1 de la bombilla i del marco; phase en pasos (avanza con rate() y un paso por golpe)."""
    if 0 <= drop_age < GATHER:
        return 0.0  # recogida: el marco se apaga
    lit = TAIL[(int(phase) - i) % PERIOD]
    return max(lit, allon(drop_age))


def counter(i, phase):
    """Luz del acento que corre en sentido contrario en el estribillo."""
    return TAIL[(int(phase) + i + 2) % PERIOD]


def curtain_gap(chorus, drop_age):
    """Apertura del telón por cada lado (fracción del ancho): 8 % en el estribillo y +3 % en la cola del drop."""
    tail = bump((drop_age - IMPACT) / (DROP - IMPACT)) if IMPACT <= drop_age < DROP else 0.0
    return 0.08 * chorus + 0.03 * tail


def burnt(i, outro):
    """¿La bombilla i ya se fundió? En el final se van apagando al azar (siempre las mismas), hasta el 70 %."""
    return (i * 0.6180339 + 0.17) % 1.0 < 0.7 * outro


def wave(dist, age):
    """Luz extra 0..1 a `dist` (0..1) del origen, `age` segundos después del golpe."""
    if not 0 <= age < WAVE:
        return 0.0
    t = age / WAVE
    u = abs(dist - 1.1 * t) / WAVE_WIDTH
    return (1 - u) * (1 - 0.5 * t) if u < 1 else 0.0


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común de arc; la última línea
    se queda y se funde en 1,8 s. Índices −1 = ninguna."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) + 0.06 if new > 0 else times[new]
    t_in = min(t_in, times[new] - 0.15)  # la ola de entrada empieza antes de la primera palabra
    return old, new, a_old, a_new, t_in


def frame_points(x, y, w, h, gap):
    """Bombillas alrededor de un rectángulo: [(x, y, distancia 0..1 desde el centro de abajo)], número par."""
    total = 2 * (w + h)
    n = max(4, 2 * round(total / gap / 2))
    out = []
    for i in range(n):
        d = i * total / n
        if d < w:
            px, py = x + d, y
        elif d < w + h:
            px, py = x + w, y + d - w
        elif d < 2 * w + h:
            px, py = x + w - (d - w - h), y + h
        else:
            px, py = x, y + h - (d - 2 * w - h)
        low = abs(d - (1.5 * w + h))  # recorrido hasta el centro de abajo
        out.append((px, py, min(low, total - low) / (total / 2)))
    return out


def sample(mask, stride, width, height, pitch, baseline):
    """Puntos (x, y) de una rejilla de paso `pitch`, anclada a la línea base, que caen dentro de las letras.

    mask: bytes de alfa, `stride` bytes por fila.
    """
    out = []
    y = (baseline - pitch / 2) % pitch
    while y < height - 0.5:
        row = int(y) * stride
        for k in range(math.ceil((width - pitch / 2) / pitch)):
            x = pitch / 2 + k * pitch
            if x < width and mask[row + int(x)] > THRESHOLD:
                out.append((x, y))
        y += pitch
    return out

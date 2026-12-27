"""Holograma: un proyector en la base lanza un cono de luz y la letra se materializa dentro (lógica, sin Qt).

Todo sale de la posición de la canción (pausa y saltos sin tirones); golpe y drop, de su instante.
Momento firma (drop): «Pérdida de señal»: el cono parpadea, colapsa en una raya y se reconstruye de abajo
arriba mientras la rejilla del suelo sube y se ilumina en ola.
"""
import colorsys
import math
import random

from . import arc
from .effects import bump, clamp, jit, out_cubic, out_quint, smooth, stagger

HORIZON, EMITTER, TEXT_Y = 0.63, 0.855, 0.40  # suelo, boca del proyector y centro de la letra (·alto)
SIZE, SIZE_MIN = 0.135, 0.075  # cuerpo de letra (·alto)
LH = 1.10  # interlineado (em)
BUILD = 0.20  # la palabra se construye de abajo arriba con una línea de barrido
ANTIC = 0.12  # anticipación antes de sonar
ENTER, SPAN = 0.18, 0.12  # entrada de las pendientes: cada una y escalonado total (línea ≤ 0,30 s)
GHOST, SUNG = 0.70, 0.70  # opacidad de pendientes y cantadas (se leen con cualquier carátula)
COOL_T = 0.25  # la que suena se enfría a cantada en 0,25 s
SQUASH = 0.10  # la línea saliente se aplasta hasta 0,1 en y
CONE_BACK = 0.35  # el haz, atenuado detrás de la letra
BEAT_RING = 0.60  # golpe: un anillo sale del proyector
SIGNAL = 1.60  # drop: duración de la pérdida de señal
RESERVE = (0x4D, 0xD8, 0xFF)  # cian holográfico para carátulas grises
COOL = (168, 226, 244)  # cian frío del holograma: pendientes y escena
_rnd = random.Random(5)
MOTES = [(_rnd.random(), _rnd.random(), 0.015 + 0.035 * _rnd.random(), _rnd.random() * math.tau) for _ in range(90)]
BOKEH = [(_rnd.random(), 0.15 + 0.7 * _rnd.random(), 0.6 + 0.8 * _rnd.random()) for _ in range(8)]


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def _hue(rgb):
    """(matiz, saturación) del acento; gris → reserva; amarillo → ámbar; verde → esmeralda (sin oliva)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    deg = h * 360
    if 40 <= deg < 75:
        deg = 41  # ámbar #FFB000
    elif 75 <= deg < 160:
        deg = 140 + 15 * (deg - 75) / 85
    return deg / 360, max(0.70, min(0.90, s))


def tones(rgb, second=None):
    """(acento del cono, acento claro de la activa, segundo tono del estribillo, azul frío de las pendientes)."""
    h, s = _hue(rgb)
    c2 = _rgb(h + 0.14, 0.62, s)
    if second:
        h2, _, s2 = colorsys.rgb_to_hls(*(c / 255 for c in second))
        if s2 >= 0.18 and min(abs(h2 - h), 1 - abs(h2 - h)) > 0.08:
            h2, s2 = _hue(second)
            c2 = _rgb(h2, 0.62, s2)
    cool = tuple(round(a + (b - a) * 0.06) for a, b in zip(COOL, _rgb(h, 0.6, s)))  # casi sin acento: frío siempre
    return _rgb(h, 0.58, s), _rgb(h, 0.75, s), c2, cool


# --- coreografía de palabra y línea ---

def appear(age, i, n):
    """Opacidad 0..1 de la pendiente i de n, `age` s después de que la línea empezara a entrar (escalonado)."""
    return out_quint((age - stagger(i, n, SPAN)) / ENTER)


def antic(tw):
    """Anticipación 0..1 en los ANTIC s previos a sonar (0 en reposo y mientras suena)."""
    return smooth((tw + ANTIC) / ANTIC) if -ANTIC <= tw < 0 else 0.0


def build(tw):
    """Fracción construida 0..1 de la palabra (de abajo arriba)."""
    return out_quint(tw / BUILD) if tw > 0 else 0.0


def scale(tw, dur):
    """Escala de la palabra: encoge un 4 % antes de sonar, crece a 1,03 al sonar y vuelve al enfriarse."""
    if tw < 0:
        return 1 - 0.04 * antic(tw)
    return 0.96 + 0.07 * out_quint(tw / 0.22) - 0.03 * cooled(tw, dur)


def cooled(tw, dur):
    """0 mientras suena; 1 cuando ya es cantada (rampa de COOL_T s)."""
    return smooth((tw - dur) / COOL_T)


def squash(a_old):
    """Escala vertical de la línea saliente según su alfa de cruce: de 1 a SQUASH."""
    k = 1 - math.sqrt(clamp(a_old))
    return 1 - (1 - SQUASH) * out_quint(k / 0.8)


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común de arc; −1 = ninguna.

    La última línea se queda y se funde en 1,8 s.
    """
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) + 0.06 if new > 0 else times[new] - 0.30
    return old, new, a_old, a_new, t_in


# --- reacción a la música ---

def beat_ring(age):
    """Golpe: (avance 0..1, opacidad) del anillo que sale del proyector, o None."""
    if not 0 <= age < BEAT_RING:
        return None
    t = age / BEAT_RING
    return out_cubic(t), clamp(t / 0.06) * (1 - t) ** 1.5


def signal(age):
    """Drop «Pérdida de señal»: (luz del cono, escala y del cono, reconstruido 0..1, desvío de la letra en px,
    ola del suelo 0..1 o None). None fuera del drop.

    0-0,12 s recogida: el cono parpadea 1 → 0,3 → 1. 0,12-0,40 impacto: cono y anillos colapsan a una raya
    (escala y 0,03) y la letra se desplaza ±4 px en franjas 2 fotogramas. 0,40-1,6 cola: el cono se reconstruye
    de abajo arriba y la rejilla del suelo sube y se ilumina en ola.
    """
    if not 0 <= age < SIGNAL:
        return None
    shift = 4.0 if 0.12 <= age < 0.12 + 2 / 60 else 0.0
    if age < 0.12:
        return 1 - 0.7 * bump(age / 0.12), 1.0, 1.0, 0.0, None
    if age < 0.40:
        return 1.0, 1 - 0.97 * out_quint((age - 0.12) / 0.12), 1.0, shift, None
    u = (age - 0.40) / (SIGNAL - 0.40)
    return 1.0, 1.0, out_cubic((age - 0.40) / 0.75), 0.0, u


def collapsed(age):
    """Brillo 0..1 de la raya en la que queda el cono durante el impacto."""
    if not 0.12 <= age < 0.55:
        return 0.0
    return smooth((age - 0.12) / 0.08) * (1 - smooth((age - 0.40) / 0.15))


def mote(i, pos):
    """Partícula i: (x 0..1, y 0..1, brillo 0..1). Suben despacio y titilan."""
    x, y, speed, ph = MOTES[i]
    y = (y - speed * pos) % 1.0
    return ((x + 0.015 * math.sin(0.6 * pos + ph)) % 1.0, y,
            (0.55 + 0.45 * math.sin(1.4 * pos + ph * 3)) * clamp(y / 0.1) * clamp((1 - y) / 0.1))


def bokeh(i, pos):
    """Polvo grande desenfocado en primer plano: (x 0..1, y 0..1, tamaño, opacidad 0..1)."""
    x, y, s = BOKEH[i]
    return (x + 0.004 * pos * (1 + jit(i))) % 1.0, y + 0.02 * math.sin(0.4 * pos + 3 * i), s, \
        0.5 + 0.5 * math.sin(0.7 * pos + 5 * i)


def bob(pos, i=0):
    """Vaivén -1..1 de lo que flota."""
    return math.sin(1.7 * pos + 0.7 * i)


# --- escena que evoluciona con la canción ---

SCAN = 3.0  # una línea de escaneo sube por el cono cada 3 s


def cone_width(lift, outro):
    """Anchura relativa del cono: estrecho en la estrofa, abierto en el estribillo, se cierra en el final."""
    return max(0.35, 0.78 + 0.40 * clamp(lift) - 0.40 * clamp(outro))


def crossbars(pos, n=10):
    """Traviesas del suelo que avanzan hacia la cámara: [(y 0..1 desde el horizonte, brillo 0..1)]."""
    f = (0.6 * pos) % 1.0
    return [(((k + f) / n) ** 2, (k + f) / n) for k in range(n)]


def floor_rings(pos, n=4):
    """Estribillo: anillos del suelo que se abren despacio desde el proyector: [(radio 0..1, opacidad 0..1)]."""
    out = []
    for k in range(n):
        t = (0.18 * pos + k / n) % 1.0
        out.append((t, clamp(t / 0.15) * (1 - t)))
    return out


def scan(pos):
    """Altura 0..1 (desde la boca hasta arriba) de la línea de escaneo."""
    return (pos / SCAN) % 1.0


def flicker(pos, outro):
    """Final: la señal se debilita a tirones y se apaga (1 = entera). Determinista por posición."""
    if outro <= 0:
        return 1.0
    v = math.sin(23.0 * pos) * math.sin(7.3 * pos + 1.1)
    return (1.0 - 0.55 * clamp(outro) * (v > 0.55)) * (1 - 0.6 * smooth((outro - 0.5) / 0.5))

"""Aurora: noche polar con cortinas de aurora boreal sobre un lago; la palabra que suena se enciende (sin Qt).

Todo sale de la posición de la canción: las cortinas ondulan por una fase acumulada (pausa = quietas) y la letra
por el tiempo desde la palabra y la línea. Golpe y drop salen de su instante y se apagan solos.
Desplazamientos de letra en "em". Curvas comunes de effects.py.
"""
import colorsys
import math

from . import arc

from .effects import _NOISE, clamp, jit, noise, out_cubic, out_quint, smooth, stagger

SKY = (5, 8, 15)  # #05080F: el cielo siempre frío y oscuro (nada de oliva al mezclar verdes con él)
FALLBACK = (61, 255, 176)  # #3DFFB0, verde aurora: carátula gris, negra o blanca
SIZE, CENTER = 0.12, 0.58  # tamaño de letra (·alto) y centro vertical de la letra (·alto)
HORIZON, SHORE = 0.80, 0.885  # orilla lejana (pie de la cordillera) y orilla cercana del lago (·alto)
HEMS = (0.40, 0.47, 0.43)  # borde inferior de cada cortina (·alto): atrás, delante, estribillo
PEAK = 0.85  # opacidad máxima de la cortina delantera
CURRENT, SUNG, PENDING = 1.0, 0.58, 0.45  # opacidad de los tres niveles de palabra
ANTIC, ACTIVATE, COOL = 0.10, 0.22, 0.25  # anticipación, activación y enfriado de la palabra (s)
LIVE_SCALE = 1.02
LINE_IN, RISE = 0.26, 0.30  # entrada de cada palabra de la línea (s) y su subida (em)
STEP, SPAN = 0.07, 0.30  # escalonado: 70 ms por palabra, como mucho 0,30 s la línea
OUT_RISE = 0.28  # la línea vieja sube como luz que se disuelve (em)
BEAT_GLOW = 0.20  # golpe (único canal fuerte): brillo de la cortina delantera
DROP_LEN = 1.8
FLAKES = 22  # copos del primer plano en Alta (Ligera ×0,3)


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(borde, cresta, estribillo) de la aurora: el tono de la carátula vivo, +40° y el complementario (+150°).

    Gris/negra/blanca → verde aurora. Amarillos y verde-amarillos giran hacia verde lima/esmeralda (nunca oliva).
    """
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in FALLBACK))
    deg = h * 360
    if 40 <= deg < 70 or (l > 0.8 and 20 <= deg < 70):
        h = 96 / 360  # amarillo o crema → #9BFF6A
    elif 70 <= deg < 100:
        h += 25 / 360  # verde-amarillo → hacia esmeralda
    l, s = min(max(l, 0.56), 0.65), min(max(s, 0.70), 0.85)
    return _rgb(h, l, s), _rgb(h + 40 / 360, l, s), _rgb(h + 150 / 360, 0.60, 0.80)


# --- letra ---

def word(tw, dur):
    """(dy en em, escala, opacidad, halo 0..1) de una palabra; tw: s desde que empieza; dur: lo que dura.

    Anticipación (100 ms antes): encoge a 0,96 y baja 0,04 em mientras sube la luz. Activación: crece a 1,02
    y sube con out_quint; el halo llega en 0,1 s. Cantada: se enfría al 58 % en 0,25 s. Sin estirar nunca.
    """
    if tw < -ANTIC:
        return 0.0, 1.0, PENDING, 0.0
    if tw < 0:
        k = smooth((tw + ANTIC) / ANTIC)
        return 0.04 * k, 1 - 0.04 * k, PENDING + 0.3 * (CURRENT - PENDING) * k, 0.0
    k = out_quint(tw / ACTIVATE)
    dy, s = 0.04 - 0.10 * k, 0.96 + (LIVE_SCALE - 0.96) * k
    a = PENDING + 0.3 * (CURRENT - PENDING) + 0.7 * (CURRENT - PENDING) * clamp(tw / 0.10)
    glow = clamp(tw / 0.10)
    if tw >= dur:
        c = smooth((tw - dur) / COOL)
        dy, s = dy * (1 - c), s + (1 - s) * c
        a, glow = a + (SUNG - a) * c, glow * (1 - c)
    return dy, s, a, glow


def is_current(tw, dur):
    return 0 <= tw < dur


def enter(age, i, n, fast=False):
    """(dy en em, opacidad) de la palabra i de n al entrar su línea: sube 0,3 em, escalonado que se acorta."""
    f = 0.6 if fast else 1.0
    delay = stagger(i, n, min(SPAN, STEP * max(0, n - 1))) * f
    k = out_quint((age - delay) / (LINE_IN * f))
    return RISE * (1 - k), k


def leave(a_old):
    """(dy en em, escala) de la línea vieja según su opacidad de cruce: sube y se abre un poco, toda a la vez."""
    k = 1 - a_old
    return -OUT_RISE * out_quint(k), 1 + 0.03 * k


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común de arc; la última línea
    se queda y se funde en 1,8 s. Índices −1 = ninguna."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) + 0.06 if new > 0 else times[new] - 0.06
    return old, new, a_old, a_new, t_in


def split(widths, space, max_w):
    """Filas de la línea: una si cabe; si no, dos partidas cerca del 55 % y con ≥ 2 palabras abajo."""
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


# --- escena ---

def speed(energy, chorus, outro):
    """Velocidad de la fase de las cortinas: más energía y estribillo, más rápido; el final casi quietas."""
    return (0.6 + 0.7 * energy + 0.5 * chorus) * (1 - 0.7 * outro)


def advance(phase, dpos, v):
    """Fase tras dpos s de canción. Pausa, saltos y vueltas atrás no la mueven."""
    return phase + dpos * v if 0 < dpos < 0.1 else phase


def curtain(i, ph):
    """(desplazamiento ·ancho, escala vertical, opacidad) de la cortina i con la fase ph: ondulación lenta."""
    p = 1.7 * i + 0.4
    dx = (0.040 - 0.008 * i) * math.sin(2 * math.pi * (0.031 + 0.011 * i) * ph + p)
    sy = 1 + 0.07 * math.sin(2 * math.pi * (0.047 - 0.008 * i) * ph + 2 * p)
    a = PEAK * (0.55, 1.0, 0.75)[i % 3] * (0.80 + 0.20 * math.sin(2 * math.pi * (0.063 + 0.017 * i) * ph + 3 * p))
    return dx, sy, a


def drop(dt, strength=1.0):
    """Momento firma «cortina que barre»: (luz de las cortinas ×, centro de la banda ·ancho o None, alfa banda).

    0-0,12 s recogida (cortinas al 60 %); 0,12-0,40 s nace en el borde izquierdo una banda vertical que cruza la
    pantalla en 0,9 s mientras las cortinas suben al 120 %; cola: vuelven a su sitio en 0,8 s.
    """
    if dt < 0 or dt >= DROP_LEN:
        return 1.0, None, 0.0
    if dt < 0.12:
        g = 1 - 0.4 * smooth(dt / 0.12)
    elif dt < 0.40:
        g = 0.6 + 0.6 * smooth((dt - 0.12) / 0.28)
    elif dt < 1.0:
        g = 1.2
    else:
        g = 1.2 - 0.2 * out_cubic((dt - 1.0) / 0.8)
    band, ba = None, 0.0
    if 0.12 <= dt < 1.2:
        band = 0.02 + 1.07 * smooth((dt - 0.12) / 0.9)  # nace en el borde izquierdo y cruza en 0,9 s
        ba = 0.5 * smooth((dt - 0.12) / 0.10) * (1 - smooth((dt - 1.0) / 0.2)) * strength
    return 1 + (g - 1) * strength, band, ba


def lit(band, ba, x):
    """Luz extra (≤ 0,3) de una palabra en x (·ancho) cuando la banda del drop la toca."""
    if band is None or ba <= 0:
        return 0.0
    return 0.3 * smooth(1 - abs(x - band) / 0.11) * ba / 0.5


def flake(k, pos, n):
    """(x, y ·lado, radio 0..1, alfa) del copo k: cae despacio por posición, con vaivén; sin estado."""
    sp = 0.025 + 0.03 * jit(k, 3)
    y = (jit(k, 1) + sp * pos) % 1.15 - 0.08
    x = (jit(k) + 0.012 * math.sin(0.7 * pos + 6.28 * jit(k, 2))) % 1.0
    return x, y, 0.4 + 0.6 * jit(k, 4), 0.10 + 0.18 * jit(k, 5)


# --- formas horneadas (una vez por tamaño y color) ---

def edge(x, i):
    """Borde inferior de la cortina i en x (0..1 del ancho de la capa), en fracción del alto de la capa: cinta en S."""
    return (0.74 + 0.11 * math.sin(2 * math.pi * (0.7 + 0.25 * i) * x + 1.9 * i)
            + 0.06 * math.sin(2 * math.pi * (2.6 + 0.6 * i) * x + 2.3 * i) + 0.03 * (noise(x * 9 + 31 * i) - 0.5))


def rays(x, i):
    """Intensidad de los rayos de la cortina i en x (0..1): cinta continua con estrías finas, nunca postes."""
    f = 2.0 if i == 1 else 1.0  # la delantera, con estrías más finas
    n = 0.5 * noise(x * 45 * f + 17 * i) + 0.3 * noise(x * 130 * f + 53 * i) + 0.2 * noise(x * 300 * f + 5 * i)
    body = 0.30 + 0.70 * clamp((noise(x * 3.0 + 37.3 * i) - 0.18) * 1.8)  # cintas más y menos densas
    d = (edge(min(1.0, x + 0.004), i) - edge(max(0.0, x - 0.004), i)) / 0.008  # pliegue de canto: más brillo
    return clamp((0.40 + 0.60 * clamp((n - 0.25) * 2.0)) * body * (0.75 + 0.45 * min(1.0, abs(d))))


def length(x, i):
    """Largo de los rayos en x (·alto de la capa): muy distinto de un tramo a otro (picos y valles de luz)."""
    return 0.22 + 0.42 * noise(x * 4.0 + 7 * i) + 0.12 * noise(x * 13 + 3 * i)


def ridge(x, far):
    """Altura de la silueta en x (0..1), en fracción del alto: cordillera al fondo, orilla con abetos delante."""
    if far:
        return HORIZON - 0.095 * noise(x * 3.2 + 5) ** 1.5 - 0.035 * noise(x * 11 + 9) - 0.01 * noise(x * 40)
    u = x * 90 + 1.5 * noise(x * 40)  # abetos de ancho variable: coordenada deformada, siempre creciente
    tree = u % 1.0
    tall = (0.6 + 0.8 * _NOISE[int(u) % 256]) * (0.5 + 0.9 * abs(2 * x - 1) ** 1.5)  # más altos en los lados
    return SHORE - 0.012 * noise(x * 6 + 2) - 0.05 * tall * (1 - abs(2 * tree - 1))


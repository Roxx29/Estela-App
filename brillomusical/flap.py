"""Tablero Solari: fichas giratorias en rejilla dentro de una estación (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción: pausa y saltos sin tirones.
"""
import math

from . import kinetic
from .effects import clamp, jit, smooth, stagger

GRIDS = ((16, 4), (20, 4), (25, 5), (32, 6))  # (columnas, filas) del tablero, de fichas grandes a pequeñas
TEXT_ROWS = 3  # como mucho, filas de letra
ASPECT, GAP = 1.45, 0.07  # alto/ancho de la ficha y hueco (en anchos)
BOARD_W, BOARD_H, BOARD_Y = 0.62, 0.38, 0.40  # tablero como mucho 0,62·w × 0,38·h, centrado algo arriba
HALF = 0.04  # s: media vuelta (cae la aleta de arriba; baja la nueva)
STEP = 2 * HALF  # vuelta completa de una letra a la siguiente
LETTER, LETTER_MAX = 0.022, 0.12  # escalonado por ficha al formarse la línea (ola, no metrónomo)
OUT_SPREAD = 0.05  # la línea vieja se vacía de izquierda a derecha en este tiempo
NEW_AT = 0.08  # la nueva empieza a voltear cuando la vieja va por la mitad: nunca un tablero vacío
LAST = 1.0  # la última línea se vacía este tiempo después de acabar
ALPHABET = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZÁÉÍÓÚ0123456789"
CUE = 0.12  # anticipación: la palabra se prepara antes de sonar
ONSET, ONSET_LETTER = 0.13, 0.025  # al sonar, sus fichas voltean y se encienden letra a letra
FLUTTER = 0.30  # golpe: aleteo de unas pocas fichas vacías
# Momento firma «Onda Solari» (drop): recogida, ola diagonal de las fichas vacías y rebote a media fuerza
ONDA_DARK, ONDA_START, ONDA_PX, ONDA_FLIP = 0.12, 0.12, 0.0006, 0.11
ONDA_BACK = 0.05  # pausa antes del rebote
ONDA_GLOW = 3  # tras voltear, la ficha sigue encendida y se apaga en 3 volteos de tiempo (la ola se ve ancha)
ONDA_END = 1.6


def layout(words):
    """Palabras → (columnas, filas, {(col, fila): (carácter, palabra, nº de letra)}). No parte palabras."""
    words = [w.upper() for w in words]
    lens = [len(w) for w in words]
    longest = max(lens, default=0)
    for cols, nrows in GRIDS:
        rows = kinetic.wrap(lens, 1, cols)
        if longest <= cols and len(rows) <= TEXT_ROWS:
            break
    else:  # línea o palabra enorme: fichas tan pequeñas como haga falta
        cols = max(GRIDS[-1][0], longest)
        while len(rows := kinetic.wrap(lens, 1, cols)) > TEXT_ROWS:
            cols = math.ceil(cols * 1.15)
        nrows = max(GRIDS[-1][1], cols // 5)
    first = (nrows - len(rows)) // 2
    if len(rows) == 2 and nrows % 2:
        first = nrows // 2 - 1
    cells, k = {}, 0
    for r, row in enumerate(rows):
        c = (cols - sum(lens[i] for i in row) - len(row) + 1) // 2
        for i in row:
            for ch in words[i]:
                cells[c, first + r] = (ch, i, k)
                c, k = c + 1, k + 1
            c += 1
    return cols, nrows, cells


def geometry(cols, nrows, w, h, reserved):
    """(x0, y0, ancho, alto, hueco) de las fichas: el tablero deja ver la bóveda, los relojes y el suelo."""
    avail = w - reserved
    tw = min(BOARD_W * avail / (cols * (1 + GAP)), BOARD_H * h / (nrows * (ASPECT + GAP)))
    th, gap = ASPECT * tw, GAP * tw
    x0 = (avail - cols * (tw + gap) + gap) / 2
    y0 = BOARD_Y * h - (nrows * (th + gap) - gap) / 2
    return x0, y0, tw, th, gap


def ghost(c, r):
    """Letra tenue (8 %) de una ficha vacía: el tablero nunca queda negro del todo."""
    return ALPHABET[(c * 7 + r * 13 + c * r * 3) % len(ALPHABET)]


def sequence(old, new, seed, light=False):
    """Caracteres por los que pasa una ficha: del viejo al nuevo con 1 intermedio, 2 en una de cada 3 (ninguno en
    Ligera)."""
    mids = 0 if light else 1 + (seed % 3 == 0)
    n = len(ALPHABET)
    return [old] + [ALPHABET[(seed * 7 + 13 * j + ord(new[0])) % n] for j in range(mids)] + [new]


def delays(n):
    """Retraso de llegada de cada letra de una línea de n: huecos que se acortan, como mucho LETTER_MAX."""
    span = min(LETTER_MAX, LETTER * max(0, n - 1))
    return [stagger(k, n, span) for k in range(n)]


def flip(age, steps):
    """(tramo, avance 0..1) de una ficha que empieza a voltear tras `age` s; None si ya se posó."""
    u = age / STEP
    if u >= steps:
        return None
    if u <= 0:
        return 0, 0.0
    return int(u), u - int(u)


def leave(pos, t0, col, cols):
    """Avance 0..1 de la ficha de la línea vieja que vuelve a su letra tenue (empieza en t0, de izquierda a derecha)."""
    return clamp((pos - t0 - OUT_SPREAD * col / max(1, cols - 1)) / STEP)


def cue(tw):
    """Anticipación 0..1 en los CUE s antes de que suene la palabra (tw = pos − inicio)."""
    return smooth((tw + CUE) / CUE) if -CUE <= tw < 0 else 0.0


def onset(tw, k, dur):
    """Avance 0..1 del volteo «se enciende» de la letra k de la palabra que suena (20-40 ms por letra)."""
    return clamp((tw - min(ONSET_LETTER * k, 0.18, 0.5 * dur)) / ONSET)


def onda(age, x, y, bw, bh, k, scale=1.0):
    """Ola del drop sobre una ficha vacía a (x, y) px del borde del tablero (bw × bh px).

    (volteo en curso 0..n, n volteos, fuerza) o None. Ida en diagonal de izquierda a derecha (0,6 ms por px a 1280 px de
    ancho; 1 o 2 volteos por ficha) y rebote de derecha a izquierda a media fuerza, la mitad de las fichas.
    """
    d = ONDA_PX * scale * (x + 0.5 * y)
    dmax = ONDA_PX * scale * (bw + 0.5 * bh)
    u = (age - ONDA_START - d) / ONDA_FLIP
    n = 1 + (jit(k, 3) > 0.5)
    if 0 < u < n + ONDA_GLOW:
        return min(u, n), n, 1.0 if u < n else 1 - (u - n) / ONDA_GLOW
    back = ONDA_START + dmax + ONDA_BACK
    u = (age - back - (dmax - d)) / ONDA_FLIP
    if 0 < u < 3 and jit(k, 7) < 0.5:
        return min(u, 1), 1, 0.5 if u < 1 else 0.5 * (1 - (u - 1) / 2)
    return None


def onda_dark(age):
    """Recogida: las fichas vacías se oscurecen hasta un 15 % en 0,12 s y vuelven en la cola."""
    if not 0 <= age < ONDA_END:
        return 0.0
    return 0.15 * smooth(age / ONDA_DARK) * (1 - smooth((age - 0.9) / 0.5))


def flutters(free, lift, chorus):
    """Fichas vacías que aletean con cada golpe: un 4 % en calma, más en el estribillo."""
    return max(1, round(free * (0.04 + 0.03 * clamp(lift) + 0.03 * clamp(chorus))))


def shaken(beat, cols, nrows, taken, n):
    """Hasta n fichas libres que aletean con el golpe número/instante `beat` (deterministas)."""
    seed = int(beat * 1000)
    out = []
    for j in range(n * 3):
        x = (seed * 2654435761 + j * 40503 + j * j * 977) % 1000003
        cell = x % cols, (x // cols) % nrows
        if cell not in taken and cell not in out:
            out.append(cell)
            if len(out) == n:
                break
    return out


# --- escena que evoluciona con la canción (arc.py) ---

WALKERS = 12  # viajeros que cruzan el vestíbulo, en dos profundidades
PUFFS = 10  # humo de tren en el estribillo


def walker(i, pos):
    """Viajero i: (x 0..1, profundidad 0 lejos / 1 cerca, sentido ±1, paso 0..1). Solo de la posición."""
    near = i % 3 == 0
    side = 1 if (i * 5) % 2 else -1
    speed = (0.035 if near else 0.022) * (0.7 + 0.6 * jit(i))
    x = ((i * 0.381) % 1.0 + side * speed * pos) % 1.3 - 0.15
    return x, 1.0 if near else 0.0, side, (pos * (1.9 if near else 1.5) + i * 0.37) % 1.0


def walkers(chorus, outro, light):
    """Viajeros que se ven: 6 en la estrofa, 12 en el estribillo; el final vacía el vestíbulo."""
    return 0 if light else round((6 + 6 * clamp(chorus)) * (1 - clamp(outro)))


def puff(j, pos):
    """Bocanada j de humo: (lado 0 izq. / 1 der., subida 0..1, deriva −1..1)."""
    life = 5.0 + 3.0 * jit(j, 1)
    return j % 2, (pos / life + jit(j)) % 1.0, 2 * jit(j, 2) - 1


def hands(pos, jumps=0.0):
    """(segundero, minutero, horario) en grados (0 = arriba). `jumps`: minutos que el reloj salta con los drops."""
    m = pos * 0.1 + 6.0 * jumps + 50.0
    return (pos * 6.0) % 360, m % 360, (m / 12 + 300) % 360

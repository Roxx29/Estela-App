"""Tablero: fichas giratorias en rejilla (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción: pausa y saltos sin tirones.
"""
import math

from . import kinetic

GRIDS = ((16, 5), (20, 6), (25, 7), (32, 8))  # (columnas, filas) del tablero, de fichas grandes a pequeñas
TEXT_ROWS = 3  # como mucho, filas de letra
ASPECT, GAP = 1.45, 0.07  # alto/ancho de la ficha y hueco (en anchos)
STEP = 0.04  # duración de medio giro + medio giro
EXIT = 0.06  # la línea vieja se vacía antes de que la nueva encienda casillas
STAGGER, STAGGER_MAX = 0.012, 0.12  # la línea se forma letra a letra
ALPHABET = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZÁÉÍÓÚ0123456789"
WAVE, WAVE_FLIP = 0.75, 0.32  # drop: la ola cruza el tablero y cada ficha da la vuelta
SHAKE = 0.3  # sacudida de las fichas libres con el golpe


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
        nrows = max(GRIDS[-1][1], cols // 4)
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
    """(x0, y0, ancho, alto, hueco) de las fichas: centrado en la zona libre y con aire abajo."""
    avail = w - reserved
    tw = min(0.92 * avail / (cols * (1 + GAP)), 0.78 * h / (nrows * (ASPECT + GAP)))
    th, gap = ASPECT * tw, GAP * tw
    x0 = (avail - cols * (tw + gap) + gap) / 2
    y0 = 0.445 * h - (nrows * (th + gap) - gap) / 2
    return x0, y0, tw, th, gap


def sequence(old, new, seed, light=False):
    """Caracteres por los que pasa una ficha: del viejo al nuevo con 1-2 intermedios (ninguno en Ligera)."""
    mids = 0 if light else (1 if new == " " else 1 + seed % 2)
    n = len(ALPHABET)
    return [old] + [ALPHABET[(seed * 7 + 13 * j + ord(new[0])) % n] for j in range(mids)] + [new]


def flip(age, k, steps):
    """(tramo, avance 0..1) del giro de la letra k de una línea que empezó hace `age` s; None si ya se posó."""
    u = (age - min(STAGGER * k, STAGGER_MAX)) / STEP
    if u >= steps:
        return None
    if u <= 0:
        return 0, 0.0
    return int(u), u - int(u)


def wave(age, col, row, cols, nrows):
    """Avance 0..1 de la vuelta de la ficha (col, row) durante la ola del drop; None si no le toca."""
    t = (age - WAVE * (col / cols + 0.3 * row / nrows) / 1.3) / WAVE_FLIP
    return t if 0 < t < 1 else None


def shaken(beat, cols, nrows, taken, n):
    """Hasta n fichas libres que sacude el golpe número/instante `beat` (deterministas)."""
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

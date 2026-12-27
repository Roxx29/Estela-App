"""Recortes: palabras como recortes de revista pegados en un tablero de corcho (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción: pausa y saltos sin tirones. El drop y el golpe usan el reloj,
pero son envolventes cortas que se apagan solas.
"""
import colorsys
import functools
import math

from . import kinetic, vinyl
from .effects import clamp, in_out, out_back, out_cubic, out_quint, smooth, stagger

FONTS = (("Impact", 400, False), ("Arial Black", 900, False), ("Georgia", 700, False), ("Bahnschrift", 700, False))
TEXT_ROWS = 3  # como mucho, filas de recortes (2 casi siempre; 3 solo con líneas larguísimas)
SIZE = 0.125  # alto de la letra (·alto de la ventana) antes de encoger
GAP = 0.32  # hueco entre recortes (·tamaño de letra)
ROW = 1.5  # paso entre filas (·tamaño de letra; el papel ya da aire)
TILT = 5.0  # giro máximo de cada recorte (grados)
RESERVE = (0xD7, 0x26, 0x3D)  # acento propio con carátula gris, negra o blanca
CREAM, WHITE, BLACK = (236, 230, 214), (248, 247, 242), (26, 25, 28)
ENTER, SPAN = 0.16, 0.14  # cada recorte se pega en 0,16 s; la línea entera escalona en ≤ 0,14 s
PEEL = 0.22  # la que suena se despega con out_back c=1,4
GROW, SPIN = 1.15, 4.0  # despegada: escala y giro (grados) que la distinguen a la primera
COOL = 0.25  # y vuelve a pegarse (cantada) en este tiempo
CLIPS, CLIPS_LIGHT = 14, 8  # recortes del tablero (los k % 3 == 2 solo con el estribillo)
SIG = 1.6  # drop «tablero que se reordena»: duración total
TREMBLE, FLY_OUT = 0.12, 0.30  # tiemblan hasta 0,12 s y salen volando hasta 0,30 s
REACH = 0.07  # cuánto salen (·lado mayor): medio fuera, grandes y girando (vuelan hacia la cámara)
BACK, SLAP = 0.12, 0.08  # vuelven de golpe en 0,12 s y se pegan (1,1 → 1,0) en 80 ms
FLASH = 0.034  # fotocopia del impacto: 2 fotogramas, ≤ 0,16


def _hash(k, salt=0):
    """Ruido determinista 0..1 por número de palabra."""
    x = math.sin(k * 12.9898 + salt * 78.233) * 43758.5453
    return x - math.floor(x)


def look(k):
    """(fuente, giro en grados, semilla) del recorte número k: alterna fuentes sin repetir la anterior."""
    f = (k + k // len(FONTS)) % len(FONTS)  # avanza 1 o 2 cada vez: nunca repite
    return f, (_hash(k, 2) * 2 - 1) * TILT, int(_hash(k, 3) * 1000)


def accent(rgb):
    """Acento de la carátula: L 0,52-0,62 y S 0,62-0,85; gris → rojo propio; verde → esmeralda; amarillo → naranja."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        return RESERVE
    deg = h * 360
    if 40 <= deg < 70:
        deg -= 15  # amarillo: oscurecido sale caqui, se gira a naranja
    elif 70 <= deg < 165:
        deg, l = 140 + 10 * (deg - 70) / 95, 0.55  # verde: esmeralda, nunca oliva
    l = clamp(l, 0.52, 0.62)
    r, g, b = colorsys.hls_to_rgb(deg / 360, l, clamp(s, 0.62, 0.85))
    return round(r * 255), round(g * 255), round(b * 255)


def desat(rgb, f):
    """El color con la saturación bajada una fracción f (las que no suenan: 60 %)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, l, s * (1 - f)))


def paper(k, acc):
    """Papel del recorte k: crema, blanco y negro de revista, y uno del acento cada 4."""
    return acc if k % 4 == 3 else (CREAM, WHITE, BLACK)[(k + k // 4) % 3]


def layout(widths, size, avail, h):
    """Filas de recortes: [(fila, x centro, y centro)] por palabra y la escala de letra final.

    Parte por el hueco más cercano al 55 % con ≥ 2 palabras abajo (vinyl.split_rows); si no cabe, encoge un 8 %.
    Solo con líneas larguísimas pasa a 3 filas.
    """
    scale, max_w = 1.0, 0.88 * avail
    while True:
        ws = [w * scale for w in widths]
        rows = vinyl.split_rows(ws, GAP * size * scale, max_w)
        if rows is None and scale < 0.6:
            rows = kinetic.wrap(ws, GAP * size * scale, max_w)
            if len(rows) > TEXT_ROWS or max(ws, default=0) > max_w:
                rows = None
        if rows is not None or scale < 0.12:
            rows = rows or kinetic.wrap(ws, GAP * size * scale, max_w)
            break
        scale *= 0.92
    s = size * scale
    step = ROW * s
    top = 0.45 * h - step * (len(rows) - 1) / 2
    out = [None] * len(widths)
    for r, row in enumerate(rows):
        total = sum(ws[i] for i in row) + GAP * s * (len(row) - 1)
        x = (avail - total) / 2
        for i in row:
            out[i] = (r, x + ws[i] / 2, top + r * step)
            x += ws[i] + GAP * s
    return out, scale


def enter(age, i, n):
    """0..1 del pegado del recorte i de n, `age` s después de que empiece a entrar la línea (escalonado en ola)."""
    span = min(0.075 * max(0, n - 1), SPAN)
    return clamp((age - stagger(i, n, span)) / ENTER)


def peel(tw, dur):
    """Despegue de la palabra (tw = pos − inicio): < 0 aprieta (anticipación), ~1 despegada (pasada 7 %), 0 pegada."""
    if tw < 0:
        a = 0.06 if dur < 0.15 else 0.10
        return -0.5 * smooth((tw + a) / a)
    return out_back(tw / PEEL, 1.4) * (1 - smooth((tw - dur) / COOL))


def word_alpha(tw, dur):
    """Pendiente 0,9 (papel claro), la que suena 1, cantada pegada al 60 %."""
    return 0.9 if tw < 0 else 1 - 0.4 * smooth((tw - dur) / COOL)


def leave(a_old):
    """0..1 del arrancado de la línea vieja a partir de su alfa de cruce ((1 − k)²): toda a la vez."""
    return 1 - math.sqrt(clamp(a_old))


@functools.lru_cache(maxsize=16)
def clip_spots(seed, n, aspect):
    """[(x, y)] en fracción de la ventana de los n recortes del tablero, por el contorno y fuera de la franja de la letra.

    Cada `seed` (uno por drop) da otro orden: el tablero se reordena. El índice sigue el contorno, así el hilo no se cruza.
    """
    per = 2 * (0.94 * aspect + 0.88)
    out = []
    for k in range(n):
        u = ((k + 0.55 * _hash(k, 11 + seed) + 0.37 * seed) / n % 1.0) * per
        d = 0.08 * _hash(k, 23 + seed)  # hacia dentro, sin llegar a la letra
        top, side = 0.94 * aspect, 0.88
        if u < top:
            x, y = 0.03 + u / aspect, 0.06 + d
        elif u < top + side:
            x, y = 0.97 - d, 0.06 + (u - top)
        elif u < 2 * top + side:
            x, y = 0.97 - (u - top - side) / aspect, 0.94 - d
        else:
            x, y = 0.03 + d, 0.94 - (u - 2 * top - side)
        out.append((x, y))
    return tuple(out)


def reorder(d, k, n):
    """Drop, recorte k de n, d s tras el drop: (tablero 'old'/'new', fuera 0..1, giro extra, escala)."""
    side = 1 if _hash(k, 31) > 0.5 else -1
    if not 0 <= d < SIG:
        return "new", 0.0, 0.0, 1.0
    if d < TREMBLE:  # recogida: tiemblan 2°
        return "old", 0.0, 2.0 * math.sin(2 * math.pi * d / 0.05 + k), 1.0
    if d < FLY_OUT:  # impacto: salen volando hacia fuera
        e = out_quint((d - TREMBLE) / (FLY_OUT - TREMBLE))
        return "old", e, side * 120 * e, 1 + 0.5 * e
    v = (d - FLY_OUT - stagger(k, n, 0.30)) / BACK
    if v < 0:
        return "new", 1.0, side * 60, 1.5
    if v < 1:  # vuelven de golpe (acelerando contra el corcho)
        return "new", 1 - v * v, side * 60 * (1 - v * v), 1.1 + 0.4 * (1 - v * v)
    return "new", 0.0, 0.0, 1.1 - 0.1 * out_cubic((v - 1) * BACK / SLAP)


def thread(d):
    """(opacidad, parte trazada 0..1) del hilo rojo durante el drop: se suelta y se vuelve a trazar en 1 s."""
    if not 0 <= d < SIG or d < TREMBLE:
        return 1.0, 1.0
    if d < TREMBLE + 0.08:
        return 1 - (d - TREMBLE) / 0.08, 1.0
    if d < 0.45:
        return 0.0, 0.0
    return 1.0, in_out((d - 0.45) / 1.05)


def dim(d):
    """Oscurecido de la recogida del drop (≤ 0,15)."""
    if 0 <= d < TREMBLE:
        return 0.15 * smooth(d / TREMBLE)
    if TREMBLE <= d < TREMBLE + 0.08:
        return 0.15 * (1 - (d - TREMBLE) / 0.08)
    return 0.0


def flash(d):
    """Fotocopia del impacto: 0,16 durante 2 fotogramas."""
    return 0.16 if TREMBLE <= d < TREMBLE + FLASH else 0.0


def fall(outro, k):
    """Final: 0..1 de caída del recorte k del tablero (se caen uno a uno)."""
    return smooth((1.6 * outro - 0.6 * _hash(k, 41)) / 0.45)


def chorus_clip(chorus, k):
    """Opacidad de los recortes que solo pega el estribillo (k % 3 == 2), escalonados."""
    return 1.0 if k % 3 != 2 else smooth((chorus - 0.5 * _hash(k, 43)) / 0.5)

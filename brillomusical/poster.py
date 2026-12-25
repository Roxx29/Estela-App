"""Cartel: la letra como un cartel tipográfico de estilo internacional (suizo), plano y sin brillos (sin Qt).

Fondo liso del color de la portada, rejilla de 12 columnas, la palabra que suena enorme a la izquierda y
un círculo de acento que el «maquetador» recoloca en cada palabra. Todo sale de la posición de la canción y
de semillas de cada palabra: pausar o saltar da siempre el mismo fotograma.
"""
import bisect
import colorsys
import zlib

from brillomusical import color

COLS, MARGIN, GUTTER = 12, 0.065, 0.014  # rejilla: columnas, margen (·ancho/alto) y medianil (·ancho)
WORD, LINE, FOOT, NUM = 0.36, 0.029, 0.024, 0.12  # tamaños (·alto): palabra, línea, pie y número
BASE, RULE, TOP, CLEAR = 0.68, 0.795, 0.2, 0.05  # línea base, filete del pie, techo del círculo, aire con la palabra
MOVE, WIPE_IN, WIPE_OUT, LINE_IN = 0.2, 0.18, 0.13, 0.3  # duraciones (s)
DROP_IN, DROP_OUT = 0.08, 0.18  # cambio de tono del fondo tras una subida fuerte
PENDING = 0.55  # opacidad de lo que falta por cantar (en la línea pequeña)
TRACKING = 97  # interletraje de la palabra grande (%)


def _clamp(v):
    return max(0.0, min(1.0, v))


def out_expo(t):
    t = _clamp(t)
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def in_cubic(t):
    return _clamp(t) ** 3


def _hsv(rgb, h=None, s=None, v=None):
    h0, s0, v0 = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    r, g, b = colorsys.hsv_to_rgb(h0 if h is None else h, s0 if s is None else s, v0 if v is None else v)
    return round(r * 255), round(g * 255), round(b * 255)


def rotate(rgb, deg=180):
    """Mismo color con el tono girado."""
    h = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0]
    return _hsv(rgb, h=(h + deg / 360) % 1)


def lstar(rgb):
    """Luminosidad perceptual L* (0..100)."""
    y = color.contrast(rgb, (0, 0, 0)) * 0.05 - 0.05  # luminancia relativa a partir del contraste con el negro
    return 116 * y ** (1 / 3) - 16 if y > 0.008856 else 903.3 * y


def palette(rgb):
    """(fondo, tinta, acento): fondo saturado de la portada, tinta negra o blanca (la de más contraste) y acento
    complementario que se lee con la tinta encima (3:1) y se separa del fondo ≥30 de L* (sin vibrar)."""
    _, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    grey = s <= 0.04
    bg = _hsv(rgb, s=0.0 if grey else min(max(s, 0.62), 0.95), v=min(max(v, 0.5), 0.93))
    ink = (0, 0, 0) if color.contrast(bg, (0, 0, 0)) >= color.contrast(bg, (255, 255, 255)) else (255, 255, 255)
    # complementario (o ±30°): el más vivo una vez legible bajo la tinta; así un fondo marino no da un ocre apagado
    cands = [color.legible(_hsv(rotate(bg, d), s=0.0 if grey else 0.8, v=0.95), ink, 3.0) for d in (180, 150, 210)]
    acc = max(cands, key=lambda c: (max(c) - min(c)) - 0.5 * abs(cands.index(c)))  # empate: el complementario
    away = (255, 255, 255) if ink == (0, 0, 0) else (0, 0, 0)  # alejarse de la tinta sube también su contraste
    for k in range(11):
        c = color.mix(acc, away, k / 20)
        if abs(lstar(c) - lstar(bg)) >= 30:
            acc = c
            break
    return bg, ink, acc


def drop_palette(pal):
    """Paleta del drop: el fondo pasa a su complementario con la MISMA luminancia (solo cambia el tono: nada de
    destello) y el círculo toma el color del fondo de antes. La tinta no cambia."""
    bg, ink, acc = pal
    target = lstar(bg)
    rot, s0 = rotate(bg), colorsys.rgb_to_hsv(*(c / 255 for c in bg))[1]
    if s0 < 0.05:  # gris: no hay tono que girar; el drop solo cambia el círculo
        return bg, ink, ink
    # el tono contrario más cercano en L*; si para igualarlo hay que desaturar (amarillo → azul), lo justo
    cands = [(max(0.0, abs(lstar(c) - target) - 8) + 3 * (1 - s / s0), c)  # ±8 de L*: sigue sin destello
             for s in (s0 * k / 10 for k in range(10, 1, -1)) for c in (_hsv(rot, s=s, v=v / 80) for v in range(8, 81))]
    comp = min(cands)[1]
    return comp, ink, bg


def drop_k(dt):
    """Fuerza del drop 0..1: sube en 0,08 s (out_cubic) y baja en 0,18 s; una vez, sin parpadeo."""
    if dt < 0 or dt >= DROP_IN + DROP_OUT:
        return 0.0
    if dt < DROP_IN:
        return 1 - (1 - dt / DROP_IN) ** 3
    return (1 - (dt - DROP_IN) / DROP_OUT) ** 2


def seed(line, i, text):
    return zlib.crc32(f"{line}|{i}|{text}".encode())


def circle(sd):
    """Círculo de acento de una palabra: (columna del centro 0..12, y del centro ·alto, diámetro ·alto)."""
    x = sd & 0xFFFFFFFF
    r = []
    for _ in range(3):  # 3 bytes pseudoaleatorios de la semilla (congruencial: determinista)
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        r.append(x >> 16 & 255)
    return 2 + 8 * r[0] / 255, 0.25 + 0.3 * r[1] / 255, 0.17 + 0.05 * r[2] / 255


def place(c, box, left, right, h):
    """Círculo en px (cx, cy, radio) que no toca la caja de la palabra (x0, y0, x1, y1) a menos de CLEAR·alto:
    si choca, se va a la derecha de la palabra; si no cabe, encima (más pequeño si hace falta)."""
    col, cy, d = c
    r = d * h / 2
    cx = min(max(left + (right - left) * col / COLS, left + r), right - r)
    cy *= h
    gap = CLEAR * h
    x0, y0, x1, y1 = box[0] - gap, box[1] - gap, box[2] + gap, box[3] + gap
    if cx + r <= x0 or cx - r >= x1 or cy + r <= y0 or cy - r >= y1:
        return cx, cy, r
    if x1 + 2 * r <= right:
        return x1 + r, cy, r
    r = max(4.0, min(r, (y0 - TOP * h) / 2))
    return min(max(cx, left + r), right - r), y0 - r, r


def wipe(age, sd, light=False):
    """(dirección, visible de la nueva 0..1, visible de la anterior 0..1). Dirección: "up" (desde abajo) o "right".

    La anterior sale cortada (in_cubic, más corta) y nunca pisa lo que ya ocupa la nueva.
    En Ligera no hay máscara: (None, opacidad de la nueva, opacidad de la anterior) con un fundido corto.
    """
    if light:  # la anterior se va de golpe y la nueva sube del 40 % al 100 % en 0,08 s (sin hueco ni dos palabras)
        return None, 0.4 + 0.6 * _clamp(age / 0.08), 0.0
    new = out_expo(age / WIPE_IN)
    return ("up" if sd & 1 else "right"), new, min(1 - in_cubic(age / WIPE_OUT), 1 - new)


def flatten(lines):
    """[(inicio, línea, i)] de las palabras principales de toda la canción, por orden de inicio.

    lines: [[(inicio, texto, coro), …], …]. Los coros (entre paréntesis) no van en grande. En un dúo las
    líneas se solapan: el orden es el de lo que se canta, no el de las líneas."""
    return sorted((x[0], li, i) for li, ws in enumerate(lines) for i, x in enumerate(ws) if not x[2])


def cursor(flat, pos):
    """(palabra grande que suena, la anterior) como (línea, i); None si aún no hay."""
    n = bisect.bisect_right(flat, (pos, float("inf"), 0))
    cur = flat[n - 1][1:] if n > 0 else None
    return cur, (flat[n - 2][1:] if n > 1 else None)


def progress(flat, pos):
    """0..1 de la palabra grande que suena: hasta que empieza la siguiente (entre 0,15 y 3 s; la última, 1 s)."""
    n = bisect.bisect_right(flat, (pos, float("inf"), 0))
    if n == 0:
        return 0.0
    t = flat[n - 1][0]
    dur = min(max((flat[n][0] if n < len(flat) else t + 1.0) - t, 0.15), 3.0)
    return _clamp((pos - t) / dur)


def grid(w, h, reserved=0):
    """(x de cada columna, ancho de columna, medianil, x izquierda, x derecha) de la rejilla."""
    avail = w - reserved
    left, right = MARGIN * avail, avail - MARGIN * avail
    gut = GUTTER * w
    cw = (right - left - gut * (COLS - 1)) / COLS
    return [left + k * (cw + gut) for k in range(COLS + 1)], cw, gut, left, right

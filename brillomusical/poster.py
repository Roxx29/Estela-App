"""Cartel: la letra como un cartel tipográfico de estilo internacional (suizo), plano y sin brillos (sin Qt).

Fondo del color de la portada, formas planas por capas de tono (profundidad sin sombras), la palabra que suena
enorme a la izquierda y un círculo de acento que el «maquetador» recoloca en cada palabra. En el drop, cuatro
bloques entran en diagonal y componen un cartel nuevo (Saul Bass). Todo sale de la posición de la canción, de
semillas de cada palabra y del instante del drop: pausar o saltar da siempre el mismo fotograma.
"""
import bisect
import colorsys
import math
import zlib

from brillomusical import color, effects

COLS, MARGIN, GUTTER = 12, 0.065, 0.014  # rejilla: columnas, margen (·ancho/alto) y medianil (·ancho)
WORD, LINE, FOOT, NUM, GIANT = 0.36, 0.029, 0.024, 0.12, 0.95  # tamaños (·alto): palabra, línea, pie, número, cifra
BASE, RULE, TOP, CLEAR = 0.68, 0.795, 0.2, 0.05  # línea base, filete del pie, techo del círculo, aire con la palabra
MOVE, BLOCKS_MOVE = 0.2, 0.4  # s: el círculo se recoloca en cada palabra; las formas, en cada línea
ENTER, EXIT, LETTER = 0.22, 0.14, 0.025  # s: máscara de entrada y de salida; retraso por letra (como mucho 0,18 s)
ANTIC, NUDGE = 0.10, 0.05  # anticipación: la palabra baja NUDGE em antes de salir hacia arriba
LINE_ENTER, WORD_GAP = 0.22, 0.075  # s: entrada de la línea pequeña y escalonado por palabra
PENDING = 0.6  # opacidad de lo que falta por cantar (en la línea pequeña)
TRACKING = 97  # interletraje de la palabra grande (%)
RESERVE = (0xF2, 0x3A, 0x1D)  # tono propio con portada gris, negra o blanca
ANGLE = 30  # grados de los bloques del drop
GATHER, BAR_IN, HOLD, BAR_OUT = 0.12, 0.28, 1.40, 0.30  # drop: recogida, entrada, salida (desde el drop) y su duración
# bloques del drop: (color, centro x ·ancho útil, centro y ·alto, largo ·diagonal, grosor ·alto)
BARS = (("ink", 0.62, 0.36, 1.4, 0.085), ("sec", 0.86, 0.70, 1.4, 0.17),
        ("acc", 0.40, 0.17, 1.4, 0.045), ("tone", 0.22, 0.95, 1.4, 0.06))


def _hsv(rgb, h=None, s=None, v=None):
    h0, s0, v0 = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    r, g, b = colorsys.hsv_to_rgb(h0 if h is None else h, s0 if s is None else s, v0 if v is None else v)
    return round(r * 255), round(g * 255), round(b * 255)


def _hls(rgb, dh=0.0, l=None, s=None):
    h0, l0, s0 = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    r, g, b = colorsys.hls_to_rgb((h0 + dh / 360) % 1, l0 if l is None else l, s0 if s is None else s)
    return round(r * 255), round(g * 255), round(b * 255)


def rotate(rgb, deg=180):
    """Mismo color con el tono girado."""
    h = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0]
    return _hsv(rgb, h=(h + deg / 360) % 1)


def lstar(rgb):
    """Luminosidad perceptual L* (0..100)."""
    y = color.contrast(rgb, (0, 0, 0)) * 0.05 - 0.05  # luminancia relativa a partir del contraste con el negro
    return 116 * y ** (1 / 3) - 16 if y > 0.008856 else 903.3 * y


def base(rgb):
    """Color de la portada o, si es gris, negra o blanca, el rojo propio del cartel."""
    _, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return RESERVE if s < 0.18 or not 0.04 < l < 0.97 else tuple(rgb)


def palette(rgb):
    """(fondo, tinta, acento, segunda): fondo saturado de la portada, tinta negra o blanca (la de más contraste),
    acento a +150° (complementario partido: no vibra) y segunda forma a +210° (L 0,70 con tinta negra), legibles bajo la tinta."""
    rgb = base(rgb)
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    floor = 0.78 if 40 / 360 <= h <= 160 / 360 else 0.5  # verdes y amarillos oscuros dan oliva: más claros
    bg = _hsv(rgb, s=min(max(s, 0.62), 0.95), v=min(max(v, floor), 0.93))
    ink = (0, 0, 0) if color.contrast(bg, (0, 0, 0)) >= color.contrast(bg, (255, 255, 255)) else (255, 255, 255)
    acc = _hls(bg, 150, l=0.55, s=0.70)
    acc = _apart(acc, bg)
    white = ink == (255, 255, 255)  # con tinta blanca la segunda va oscura: un verde o amarillo oscuro sería oliva
    h0 = colorsys.rgb_to_hls(*(c / 255 for c in bg))[0] * 360
    turn = next((d for d in (210, 240, 180, 120) if not (white and 40 <= (h0 + d) % 360 <= 160)), 210)
    sec = color.legible(_hls(bg, turn, l=0.40 if white else 0.70, s=0.65), ink, 3.0)
    return bg, ink, acc, sec


def _apart(acc, bg):
    """El acento separado del fondo ≥30 de L* (no vibra con él), por el camino más corto: hacia el blanco o hacia
    un oscuro (frío con verdes y amarillos, que oscurecidos dan oliva; si así queda muy oscuro, mejor aclarar)."""
    hue = colorsys.rgb_to_hls(*(c / 255 for c in acc))[0] * 360
    green = 40 <= hue <= 160
    best = None
    for away in ((255, 255, 255), (5, 12, 14) if green else (0, 0, 0)):
        for k in range(17):
            c = color.mix(acc, away, k / 20)
            if abs(lstar(c) - lstar(bg)) >= 30:
                dark = away != (255, 255, 255)
                cost = k + (8 if dark and green else 0) + (0 if not dark else 1)
                if best is None or cost < best[0]:
                    best = (cost, c)
                break
    return best[1] if best else acc


def tones(bg, ink):
    """(tono oscuro, tono claro) de las formas de la capa media: el fondo un 13 % hacia la tinta y hacia su contrario."""
    away = (255, 255, 255) if ink == (0, 0, 0) else (0, 0, 0)
    return color.mix(bg, ink, 0.13), color.mix(bg, away, 0.16)


def seed(line, i, text):
    return zlib.crc32(f"{line}|{i}|{text}".encode())


def _rand(sd, n):
    """n bytes pseudoaleatorios 0..1 de la semilla (congruencial: determinista)."""
    x, r = sd & 0xFFFFFFFF, []
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        r.append((x >> 16 & 255) / 255)
    return r


def circle(sd):
    """Círculo de acento de una palabra: (columna del centro 0..12, y del centro ·alto, diámetro ·alto)."""
    r = _rand(sd, 3)
    return 2 + 8 * r[0], 0.25 + 0.3 * r[1], 0.17 + 0.05 * r[2]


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


CORNERS = ((0.0, 1.0, 0), (1.0, 0.0, 180), (1.0, 1.0, 90), (0.0, 0.0, 270))  # esquina (x, y) y ángulo hacia dentro


def blocks(k):
    """Formas planas de la línea k (capa media): rectángulo (x0 ·ancho, y0 ·alto, ancho, alto) y cuarto de
    círculo (centro x, centro y, radio ·alto, ángulo inicial en grados) anclado en una esquina."""
    r = _rand(zlib.crc32(f"blk{k}".encode()), 6)
    cx, cy, ang = CORNERS[int(r[4] * 3.999)]
    return (0.44 + 0.30 * r[0], 0.10 + 0.36 * r[1], 0.10 + 0.16 * r[2], 0.12 + 0.30 * r[3]), (cx, cy, 0.24 + 0.16 * r[5], ang)


def blend_blocks(a, b, k):
    """Formas a mitad de camino entre dos líneas (in_out ya aplicado en k); el ángulo por el lado corto."""
    (ra, pa), (rb, pb) = a, b
    rect = tuple(x + (y - x) * k for x, y in zip(ra, rb))
    d = (pb[3] - pa[3] + 180) % 360 - 180
    return rect, (pa[0] + (pb[0] - pa[0]) * k, pa[1] + (pb[1] - pa[1]) * k, pa[2] + (pb[2] - pa[2]) * k, pa[3] + d * k)


def enter(age, delay=0.0):
    """0..1: cuánto ha subido la palabra (o una letra con su retraso) dentro de su máscara."""
    return effects.out_quint((age - delay) / ENTER)


def leave(age):
    """0..1: cuánto ha salido hacia arriba la palabra anterior (más corto que la entrada: nunca la pisa)."""
    return effects.out_quint(age / EXIT)


def letter_delays(n, dur):
    """Retraso de cada columna de letras: 25 ms por letra con huecos que se acortan, como mucho 0,18 s o media palabra."""
    span = min(0.18, 0.5 * max(dur, 0.0), LETTER * max(n - 1, 0))
    return [effects.stagger(i, n, span) for i in range(n)]


def antic(pos, t_next):
    """0..1 en los ANTIC s antes de la siguiente palabra: la que suena baja un poco antes de salir hacia arriba."""
    if t_next is None or pos >= t_next:
        return 0.0
    return effects.smooth((pos - t_next + ANTIC) / ANTIC)


def word_delays(n):
    """Escalonado de la línea pequeña: ~75 ms por palabra con huecos que se acortan (como mucho 0,24 s)."""
    span = min(0.24, WORD_GAP * max(n - 1, 0))
    return [effects.stagger(i, n, span) for i in range(n)]


def circle_drop(dt, strength=1.0):
    """Escala del círculo en el drop: se encoge a 0,85 en la recogida y vuelve con un muelle que se pasa."""
    if dt < 0 or dt > 2.0:
        return 1.0
    if dt < GATHER:
        return 1 - 0.15 * strength * effects.smooth(dt / GATHER)
    t = dt - GATHER  # muelle: vuelve pasándose ~6 % y se asienta
    return 1 - 0.15 * strength * math.cos(2 * math.pi * t / 0.45) * math.exp(-t / 0.25)


def bar(dt, i, n):
    """Posición del bloque i de n del drop a lo largo de su eje: −1 fuera (entra), 0 en su sitio, 1 fuera (sale
    por el lado contrario). None si no está en pantalla."""
    d = effects.stagger(i, n, 0.18)
    if dt < GATHER + d or dt > HOLD + 0.5 * d + BAR_OUT:
        return None
    f = effects.out_quint((dt - GATHER - d) / BAR_IN) - 1 + effects.in_out((dt - HOLD - 0.5 * d) / BAR_OUT)
    return f if -1 < f < 1 else None


def bars_on(dt):
    """¿Hay bloques del drop en pantalla? (para recortar los huecos de la letra solo entonces)."""
    return GATHER <= dt <= HOLD + 0.09 + BAR_OUT


def gather(dt):
    """0..1: oscurecido breve de la recogida del drop (−15 % de luz), sube y baja en 0,3 s."""
    return effects.bump(dt / 0.3) if 0 <= dt < 0.3 else 0.0


def bar_dir():
    c, s = math.cos(math.radians(ANGLE)), math.sin(math.radians(ANGLE))
    return c, -s  # hacia arriba a la derecha (y de pantalla hacia abajo)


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


def next_start(flat, pos):
    """Inicio de la siguiente palabra grande (None si no hay)."""
    n = bisect.bisect_right(flat, (pos, float("inf"), 0))
    return flat[n][0] if n < len(flat) else None


def progress(flat, pos):
    """0..1 de la palabra grande que suena: hasta que empieza la siguiente (entre 0,15 y 3 s; la última, 1 s)."""
    n = bisect.bisect_right(flat, (pos, float("inf"), 0))
    if n == 0:
        return 0.0
    t = flat[n - 1][0]
    dur = min(max((flat[n][0] if n < len(flat) else t + 1.0) - t, 0.15), 3.0)
    return effects.clamp((pos - t) / dur)


def last_fade(pos, end):
    """Opacidad de la última línea: se queda 1 s y se funde en 1,8 s."""
    return 1 - effects.smooth((pos - end - 1.0) / 1.8)


def grid(w, h, reserved=0):
    """(x de cada columna, ancho de columna, medianil, x izquierda, x derecha) de la rejilla."""
    avail = w - reserved
    left, right = MARGIN * avail, avail - MARGIN * avail
    gut = GUTTER * w
    cw = (right - left - gut * (COLS - 1)) / COLS
    return [left + k * (cw + gut) for k in range(COLS + 1)], cw, gut, left, right

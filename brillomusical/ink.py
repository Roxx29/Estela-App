"""Tinta: caligrafía sumi sobre papel washi (lógica sin Qt).

Escena: papel con fibras (lejos), montañas a la acuarela y rama de ciruelo (medio), pincelada bajo la línea
(cerca) y motas de tinta que caen (delante). En el estribillo entra una segunda cordillera, el sol y las flores
del ciruelo; en el final la tinta se desvanece y solo queda el sello. Momento firma del drop: «mancha que
florece» (una gota cae y una mancha de sumi se abre detrás de la línea con salpicaduras radiales).

Todo sale de la posición de la canción (tiempo desde la palabra o la línea) o del reloj del golpe y el drop:
pausar o saltar da siempre el mismo dibujo. El color de la portada solo es acento: sello, pincelada y flores.
"""
import colorsys
import math
import zlib

from . import arc, color
from .effects import bump, jit, out_back, out_cubic, out_quint, smooth, stagger

PAPER = (243, 238, 228)  # washi claro y cálido
INK = (26, 23, 20)  # casi negro, algo pardo
VERMILION = (200, 16, 46)  # #C8102E: sello si la portada es gris
SIZE, CENTER_Y = 0.16, 0.48  # cuerpo de Gabriola (·alto), centro de la línea (·alto)
LINE_H = 0.86  # alto de fila (·cuerpo; Gabriola tiene mucho interlineado propio)
FIT = 0.84  # ancho útil de la línea (·ancho libre)
GHOST, WET, SUNG = 0.5, 0.92, 0.62  # pendiente (≥ 3:1), recién escrita y ya seca
BLEED = 0.3  # tinta corrida bajo la palabra que suena
SEAL = 0.075  # lado del sello (·alto)
MOTES, MOTES_LIGHT = 5, 2  # motas de tinta delante
PETALS, PETALS_LIGHT = 7, 2  # pétalos del ciruelo en el estribillo


# --- palabra ---

def anticip(tw):
    """Anticipación 0..1 en los 0,1 s previos a la palabra (se forma la gota y la guía se oscurece)."""
    return smooth((tw + 0.1) / 0.1) if -0.1 <= tw < 0 else 0.0


def write_span(n, dur):
    """Lo que tarda el pincel en escribir una palabra de n letras: 30 ms por letra, ≤ 0,18 s y ≤ media palabra."""
    return max(0.05, min(0.03 * max(1, n), 0.18, 0.5 * dur if dur > 0 else 0.18))


def write(tw, n, dur):
    """Cuánto de la palabra está escrito (0..1)."""
    return 0.0 if tw <= 0 else out_cubic(tw / write_span(n, dur))


def word_alpha(tw, dur, n=4):
    """Opacidad: guía (sube en la anticipación), 1 en la cabeza húmeda que asienta a WET y se seca a SUNG."""
    if tw < 0:
        return GHOST + (0.68 - GHOST) * anticip(tw)
    if tw < dur:
        return 1.0 + (WET - 1.0) * smooth((tw - write_span(n, dur)) / 0.3)
    wet = 1.0 + (WET - 1.0) * smooth((dur - write_span(n, dur)) / 0.3)
    return wet + (SUNG - wet) * smooth((tw - dur) / 0.25)


def press(tw, dur):
    """Escala de la palabra que suena: el pincel apoya (1,02 con muelle) y vuelve a 1 al secarse."""
    if tw < 0:
        return 1.0 - 0.03 * anticip(tw)  # anticipación: encoge un poco antes de crecer
    on = out_back(tw / 0.25, 1.0)
    off = smooth((tw - dur) / 0.25) if tw >= dur else 0.0
    return 1.0 + 0.02 * on * (1 - off)


def enter(age, i, n, short=False):
    """Entrada de la palabra i de n (0..1): ola con huecos que se acortan, la línea entera en ≤ 0,32 s."""
    k = 0.6 if short else 1.0
    span = min(0.07 * max(0, n - 1), 0.16) * k
    return out_quint((age - stagger(i, n, span)) / (0.16 * k))


def bleed(tw):
    """Tinta corrida (0..1): llega con retraso y se queda mientras la palabra suena."""
    return out_cubic((tw - 0.08) / 0.5)


def splash(tw):
    """Gota de la palabra: (radio 0..1, opacidad). En la anticipación se forma (radio ≤ 0,45); al sonar se abre."""
    if tw < -0.1:
        return 0.0, 0.0
    if tw < 0:
        a = anticip(tw)
        return 0.45 * a, 0.7 * a
    return 0.45 + 0.55 * out_quint(tw / 0.3), 0.24 + 0.46 * (1 - out_cubic((tw - 0.3) / 1.2))


def splash_shape(seed):
    """Gota y salpicaduras, deterministas: ((u, dy, r), [(dx, dy, r)]) en tamaños de letra."""
    rnd = [((seed * 2654435761 + k * 40503) >> 7 & 1023) / 1023 for k in range(12)]
    up = rnd[0] < 0.55  # encima de la palabra o bajo la línea base
    r0 = 0.04 + 0.025 * rnd[3]
    main = (0.15 + 0.7 * rnd[1], -0.62 - 0.1 * rnd[2] if up else 0.22 + 0.08 * rnd[2], r0)
    a0, out = rnd[4] * 2 * math.pi, []
    for k in range(3 + int(rnd[5] * 2.99)):  # 3 a 5 salpicaduras alrededor
        a = a0 + k * 2.1 + rnd[6 + k % 5]
        d = r0 * (1.8 + 1.4 * rnd[(7 + k) % 12])
        out.append((d * math.cos(a), d * math.sin(a) * 0.7, r0 * (0.2 + 0.25 * rnd[(8 + k) % 12])))
    return main, out


def spray(bt, salt):
    """Golpe (único canal fuerte): 2 a 4 motas que saltan de la palabra que suena.

    bt: segundos desde el golpe. [(u, lado ±1, distancia, radio, opacidad)] en tamaños de letra; vacío fuera.
    """
    if not 0 <= bt < 0.5:
        return []
    fly, fade = out_quint(bt / 0.3), 1 - smooth((bt - 0.15) / 0.35)
    n = 2 + int(jit(salt, 3) * 2.99)
    return [(0.1 + 0.8 * jit(salt + k, 1), 1 if jit(salt + k, 2) < 0.5 else -1,
             (0.25 + 0.3 * jit(salt + k, 4)) * fly, 0.018 + 0.02 * jit(salt + k, 5), 0.85 * fade) for k in range(n)]


# --- línea ---

def split(widths, space, maxw):
    """Filas de la línea (2 como mucho): corte en el hueco más cercano al 55 % del ancho, sin palabra huérfana.

    None si no cabe en 2 filas (la vista baja la letra y lo vuelve a intentar).
    """
    n = len(widths)
    total = sum(widths) + space * (n - 1)
    if total <= maxw:
        return [list(range(n))]
    best = None
    for b in range(1, n):
        if n >= 3 and n - b < 2:
            continue  # la última fila con 2 palabras al menos
        a = sum(widths[:b]) + space * (b - 1)
        c = total - a - space
        if a <= maxw and c <= maxw:
            d = abs(a + space / 2 - 0.55 * total)
            if best is None or d < best[0]:
                best = (d, b)
    return None if best is None else [list(range(best[1])), list(range(best[1], n))]


def cross(times, ends, pos):
    """Líneas a la vista con el cruce común (arc): (vieja, alfa, nueva, alfa, cuándo empezó a verse la nueva).

    Índices sobre las líneas con palabras (−1 = ninguna). La primera asoma como guía 1,5 s antes; la última se
    funde al acabar (last_fade).
    """
    if not times:
        return -1, 0.0, -1, 0.0, 0.0
    o, n = arc.pair(times, ends, pos)
    if n < 0 and pos > times[0] - 1.5:
        n = 0
    if n < 0:
        return -1, 0.0, -1, 0.0, 0.0
    if o >= 0:
        a_old, a_new = arc.crossfade(pos, ends[o], times[n])
        show = arc.cross_start(ends[o], times[n]) + arc.SHOW * arc.OUT
    else:
        show = times[0] - 1.5
        a_old, a_new = 0.0, smooth((pos - show) / 0.3)
    if n == len(times) - 1:
        a_new *= last_fade(pos, ends[n])
    return o, a_old, n, a_new, show


def exit_drift(a):
    """La línea que se va sube un poco mientras se apaga (0 → 1 em·0,15)."""
    return 0.15 * out_quint(1 - a)


def last_fade(pos, end):
    """Última línea: se queda y se funde en 1,8 s, empezando 1 s después de acabar."""
    return 1 - smooth((pos - end - 1.0) / 1.8)


def stamp(age):
    """Sello: (escala, opacidad). Se estampa 1,15 → 1 con out_back (c = 1,4) en 0,3 s."""
    if age < 0:
        return 1.0, 1.0
    return 1.0 + 0.15 * (1 - out_back(age / 0.3, 1.4)), 0.55 + 0.45 * out_cubic(age / 0.06)


def brush(age):
    """Pincelada bajo la línea: barrido 0..1 que acompaña la entrada (0,35 s)."""
    return out_quint(age / 0.35)


# --- drop: mancha que florece ---

FALL, IMPACT, BLOT_END = 0.12, 0.40, 3.2


def drop_fall(dt):
    """Gota que cae (0..1 del recorrido, con gravedad) en la recogida; None fuera."""
    return (dt / FALL) ** 2 if 0 <= dt < FALL else None


def blot(dt):
    """Mancha de sumi: (escala, opacidad) o None. Se abre 0,6 → 1 en el impacto (0,12-0,40 s, out_quint),
    baja de 0,55 a 0,12 en la cola (hasta 1,6 s) y se seca despacio."""
    if dt < FALL or dt >= BLOT_END:
        return None
    t = dt - FALL
    s = 0.6 + 0.4 * out_quint(t / (IMPACT - FALL)) + 0.04 * smooth((dt - IMPACT) / 1.2)  # sigue empapando
    if dt < IMPACT:
        a = 0.55 * smooth(t / 0.05)
    elif dt < 1.6:
        a = 0.55 + (0.12 - 0.55) * smooth((dt - IMPACT) / 1.2)
    else:
        a = 0.12 * (1 - smooth((dt - 1.6) / (BLOT_END - 1.6)))
    return s, a


def gather(dt):
    """Recogida antes del impacto (0..1..0): la escena se encoge un 1,5 % y pierde algo de luz."""
    return bump(dt / FALL) if 0 <= dt < FALL + 0.06 else 0.0


def splatter(dt, n=12):
    """Salpicaduras radiales del impacto: [(ángulo, distancia 0..1, radio 0..1, opacidad)]; vacío fuera."""
    t = dt - FALL
    if t < 0 or dt >= 2.4:
        return []
    fly = out_quint(t / 0.35)
    fade = 1 - smooth((dt - 1.2) / 1.2)
    out = []
    for k in range(n):
        ang = (k + 0.6 * jit(k, 1)) * 2 * math.pi / n
        d = (0.75 + 0.5 * jit(k, 2)) * fly
        out.append((ang, d, 0.5 + 0.5 * jit(k, 3), 0.8 * fade))
    return out


def restamp(dt):
    """El sello vuelve a estamparse en la cola del drop; edad del estampado o −1."""
    return dt - IMPACT if IMPACT <= dt < IMPACT + 0.6 else -1.0


# --- escena ---

def motes(phase, n, salt=0):
    """Motas (o pétalos) que caen lentas: [(x 0..1, y 0..1, radio 0..1, giro)] por índice y fase acumulada."""
    out = []
    for k in range(n):
        sp = 0.5 + 0.5 * jit(k, salt + 1)
        y = (jit(k, salt + 2) + phase * sp * 0.06) % 1.15 - 0.075
        x = (jit(k, salt + 3) + 0.03 * math.sin(phase * 0.7 + 6 * jit(k, salt + 4))) % 1.0
        out.append((x, y, 0.5 + 0.5 * jit(k, salt + 5), phase * (0.6 + jit(k, salt + 6)) + k))
    return out


def scene_light(lift, outro):
    """Fuerza de la tinta del fondo: estrofa en penumbra, estribillo lleno, final casi vacío."""
    return (0.6 + 0.4 * lift) * (1 - 0.85 * outro)


# --- color ---

def tone(rgb):
    """Acento de la escena (sello, pincelada, sol, flores): el de la portada, vivo; gris → bermellón.

    Verdes y amarillos no oscurecen hacia oliva: amarillo gira hacia ocre, verde-amarillo hacia esmeralda.
    """
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or l < 0.04 or l > 0.97:
        return VERMILION
    deg = h * 360
    if 40 <= deg < 70:  # amarillo → ocre (#D08A2E)
        deg = 30 + (deg - 40) * 0.25
    elif 70 <= deg < 100:
        deg += 25
    r, g, b = colorsys.hls_to_rgb(deg / 360, min(max(l, 0.45), 0.55), max(s, 0.65))
    return round(r * 255), round(g * 255), round(b * 255)


def accent(rgb):
    """Tinta de la voz 2: el acento llevado hacia negro hasta leerse bien sobre el papel, también ya seca."""
    return color.legible(tone(rgb), PAPER, 7.5)


def seal_rgb(rgb):
    """Rojo del sello: el acento, oscurecido lo justo para que la letra en color papel se lea (≥ 3:1)."""
    return color.legible(tone(rgb), PAPER, 3.0)


def voice_ink(agent, rgb):
    """Tinta de cada voz: v2 del color del acento, las dos a la vez a medias, el resto negra."""
    if agent == "v2":
        return accent(rgb)
    if agent == "v1000":
        return color.mix(INK, accent(rgb), 0.5)
    return INK


def seal_char(artist):
    """Letra del sello: la inicial del artista (o una nota si no empieza por letra o número)."""
    c = next((ch for ch in (artist or "") if ch.isalnum()), "")
    return c.upper() if c else "♪"


def seed(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode())


def pad(px):
    """Margen del pixmap de la palabra: tildes de mayúscula y tinta corrida caben enteras."""
    return max(6, math.ceil(0.22 * px))


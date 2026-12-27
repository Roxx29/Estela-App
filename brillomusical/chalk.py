"""Pizarra: la letra se escribe con tiza sobre una pizarra verde o negra según la carátula (sin Qt).

Todo sale de la posición de la canción (escritura, tiza, polvo, borrador y garabatos): pausa y saltos dan
siempre el mismo dibujo. El golpe (soplo de polvo en la punta) y el drop («Círculo de tiza») salen de su
instante y se apagan solos.
"""
import colorsys
import math

from . import color
from .effects import bump, clamp, jit, out_cubic, out_quint, smooth

SIZE, CENTER, LEADING = 0.14, 0.46, 1.1  # tamaño de letra, centro vertical del bloque (·alto), interlineado (em)
FRAME, LEDGE = 0.032, 0.875  # grosor del marco de madera y borde superior de la repisa (·alto)
CHALK = (240, 238, 230)  # tiza blanca
GREEN_BOARD, BLACK_BOARD = (30, 58, 46), (26, 29, 30)  # #1E3A2E y #1A1D1E
RESERVE = (245, 230, 99)  # #F5E663: tiza de color con carátulas grises, negras o blancas
PENDING, SUNG, CURRENT = 0.45, 0.62, 1.0  # guía de lo que viene, ya escrita, escribiéndose
LETTER = 0.03  # s por letra al escribir
ANTIC = 0.12  # anticipación: la palabra encoge un 4 % antes de escribirse
UNDER = 0.2  # el subrayado doble se dibuja en 0,2 s
COOL = 0.25  # de escribiéndose a ya escrita
TIP_LIFT = 6  # px: la punta va por encima de la línea base, por delante de la última letra
MAX_DUST, DUST_LIFE, DUST_STEP = 80, 0.9, 1 / 45
PUFF_N, PUFF_LIFE = 6, 0.45  # golpe: soplo de 6 motas desde la punta
CLOUD_N, CLOUD_LIFE, WIPE = 20, 0.6, 0.18  # salida: nube de 20 motas tras el borrador (que cruza en 0,18 s)
FRONT_N = 26  # motas de primer plano (estribillo: todas)
DOODLE_EVERY, DOODLE_DRAW, DOODLE_LIFE = 4.0, 0.6, 6.0
# huecos para garabatos (x ·ancho libre, y ·alto): márgenes, nunca sobre la letra ni bajo el dock
SLOTS = ((0.11, 0.19), (0.89, 0.72), (0.83, 0.17), (0.13, 0.74), (0.33, 0.14), (0.68, 0.76), (0.63, 0.15), (0.36, 0.77))
KINDS = ("star", "note", "circle", "spiral", "heart", "bolt")
# drop «Círculo de tiza»: recogida, óvalo, chispas y marcas; dura DROP s
RETREAT, OVAL_T, MARKS_T, DROP = 0.12, 0.30, 0.30, 1.7


def split_rows(widths, space, maxw):
    """1 o 2 filas: se parte por el hueco más cercano al 55 % del ancho, con ≥ 2 palabras abajo.

    None si no cabe en 2 filas (la vista baja la letra un 8 % y vuelve a probar).
    """
    n = len(widths)
    total = sum(widths) + space * max(0, n - 1)
    if total <= maxw or n < 2:
        return [list(range(n))] if not widths or max(widths) <= maxw else None
    best = None
    for k in range(1, n):
        if n >= 3 and n - k < 2:
            continue
        a, b = sum(widths[:k]) + space * (k - 1), sum(widths[k:]) + space * (n - k - 1)
        if a <= maxw and b <= maxw and (best is None or abs(a - 0.55 * total) < best[0]):
            best = (abs(a - 0.55 * total), k)
    return None if best is None else [list(range(best[1])), list(range(best[1], n))]


def tones(rgb):
    """(pizarra, tiza de color, tiza de la 2.ª voz). Pizarra verde con carátula clara, negra con oscura o verde."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    gray = s < 0.18 or not 0.04 < l < 0.97
    green = not gray and 70 <= h * 360 <= 170
    if gray:
        h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    elif h * 360 < 100 and green:  # verde-amarillo → esmeralda (sin oliva)
        h += 25 / 360
    base = BLACK_BOARD if green or (not gray and l < 0.55) else GREEN_BOARD  # verde sobre verde, nunca
    acc, acc2 = (tuple(round(c * 255) for c in colorsys.hls_to_rgb((h + d) % 1.0, 0.72, min(0.85, max(0.65, s))))
                 for d in (0, 150 / 360))
    board = base if gray else color.mix(base, acc, 0.04 if green else 0.10)
    return board, color.legible(acc, board), color.legible(acc2, board)


def write_time(dur, chars=6):
    """Lo que tarda la tiza en escribir una palabra: 30 ms por letra, sin pasarse de lo que dura."""
    return max(0.08, min(LETTER * chars + 0.04, max(0.08, 0.92 * dur)))


def written(tw, dur, chars=6):
    """Fracción escrita (0..1) de una palabra; tw: segundos desde que empieza."""
    return clamp(tw / write_time(dur, chars))


def look(tw, dur, chars=6):
    """(escala, alfa de lo escrito, alfa de la guía) de una palabra en tw = pos − inicio.

    Antes de su turno encoge un 4 % y la guía se aviva (anticipación); al escribirse crece a 1,02 con out_quint;
    al acabar vuelve a 1 y se enfría a «ya escrita».
    """
    if tw < -ANTIC:
        return 1.0, 0.0, PENDING
    if tw < 0:
        k = smooth((tw + ANTIC) / ANTIC)
        return 1.0 - 0.04 * k, 0.0, PENDING + (0.7 - PENDING) * k
    over = tw - max(dur, write_time(dur, chars))
    if over < 0:
        return 0.96 + 0.06 * out_quint(tw / 0.2), CURRENT, 0.7
    k = smooth(over / COOL)
    return 1.02 - 0.02 * k, CURRENT + (SUNG - CURRENT) * k, 0.7


def underline(tw, dur, chars=6):
    """(avance 1.ª pasada, avance 2.ª pasada, opacidad) del subrayado doble; None si no toca."""
    if tw < 0:
        return None
    over = tw - max(dur, write_time(dur, chars))
    a = 1.0 - clamp(over / 0.3)
    if a <= 0:
        return None
    return out_quint(tw / UNDER), out_quint((tw - 0.06) / UNDER), a


def chalk_at(pos, times, durs, line_start, chars=None):
    """Dónde está la tiza: (palabra, fracción, salto 0..1, opacidad). None: no se ve.

    Entre palabras viaja de la anterior a la siguiente: devuelve la siguiente con fracción 0 y salto = avance.
    """
    chars = chars or [6] * len(times)
    for i, (t, d) in enumerate(zip(times, durs)):
        end = t + write_time(d, chars[i])
        if pos < t:
            since = times[i - 1] + write_time(durs[i - 1], chars[i - 1]) if i else line_start
            if pos < since:
                continue
            if t - since > 1.2:  # pausa larga: se va y vuelve
                out, back = 1 - clamp((pos - since) / 0.3), clamp((pos - t + 0.35) / 0.3)
                if back > 0:
                    return i, 0.0, back, back
                return (i - 1, 1.0, 1.0, out) if i and out > 0 else None
            k = clamp((pos - since) / max(1e-6, t - since))
            return i, 0.0, k, 1.0 if i else k
        if pos < end:
            return i, written(pos - t, d, chars[i]), 1.0, 1.0
        if i == len(times) - 1:
            a = 1 - clamp((pos - end) / 0.35)
            return (i, 1.0, 1.0, a) if a > 0 else None
    return None


def tip_y(frac, chars):
    """Altura de la punta sobre la línea base (·px de letra, ≥ 0): pequeño vaivén por letra, nunca baja de ella."""
    return 0.10 * abs(math.sin(frac * max(1.5, chars * 0.9) * math.pi)) if 0 < frac < 1 else 0.0


def dust(pos, times, durs, chars=None, step=1):
    """Motas de la escritura: (palabra, fracción donde nació, edad, semilla), como mucho MAX_DUST (las más nuevas)."""
    chars = chars or [6] * len(times)
    out = []
    for i, (t, d) in enumerate(zip(times, durs)):
        end = t + write_time(d, chars[i])
        if t > pos or end < pos - DUST_LIFE:
            continue
        k0 = max(0, math.ceil((pos - DUST_LIFE - t) / DUST_STEP))
        k1 = int((min(pos, end) - t) / DUST_STEP)
        for k in range(k0, k1 + 1):
            if k % step:
                continue
            born = t + k * DUST_STEP
            out.append((born, i, written(born - t, d, chars[i]), pos - born, (i * 131 + k * 37) % 256))
    out.sort()
    return [m[1:] for m in out[-MAX_DUST:]]


def puff(age):
    """Golpe: soplo de PUFF_N motas desde la punta: [(dx, dy, tamaño, alfa)] en ·px de letra."""
    if not 0 <= age < PUFF_LIFE:
        return []
    u = age / PUFF_LIFE
    out = []
    for k in range(PUFF_N):
        a = -2.6 + 2.2 * jit(k, 3)  # hacia arriba y a los lados
        r = 0.08 + 0.45 * out_cubic(u) * (0.6 + 0.4 * jit(k, 5))
        out.append((r * math.cos(a), r * math.sin(a) + 0.25 * u * u, 0.03 + 0.03 * jit(k, 7), (1 - u) ** 1.5))
    return out


def wipe(ao):
    """Avance del borrador (0..1) sobre la línea vieja a partir de su alfa de cruce (1 → 0)."""
    return 1.0 - math.sqrt(max(0.0, ao))


def cloud(age):
    """Nube de la salida: [(x 0..1 a lo largo de la línea, dy ·alto de línea, tamaño, alfa)]."""
    out = []
    for j in range(CLOUD_N):
        a = age - WIPE * j / CLOUD_N
        if not 0 <= a < CLOUD_LIFE:
            continue
        u = a / CLOUD_LIFE
        out.append((j / (CLOUD_N - 1) + (jit(j, 1) - 0.5) * 0.06,
                    (jit(j, 2) - 0.5) * 0.9 - 0.25 * out_cubic(u) + 0.9 * u * u,
                    0.6 + 1.4 * jit(j, 4), 0.8 * (1 - u) ** 1.6))
    return out


def front(pos, chorus=0.0, outro=0.0):
    """Motas de tiza de primer plano: [(x 0..1, y 0..1, tamaño 0..1, alfa ≤ 0,35)], suben despacio."""
    n = round(FRONT_N * (0.5 + 0.5 * chorus) * (1 - 0.7 * outro))
    out = []
    for k in range(n):
        speed = 0.012 + 0.02 * jit(k, 1)
        y = 1.0 - (jit(k, 2) + speed * pos) % 1.0
        x = (jit(k, 3) + 0.03 * math.sin(0.4 * pos + 6.28 * jit(k, 4))) % 1.0
        out.append((x, y, jit(k, 5), 0.35 * bump(1 - y) * (0.4 + 0.6 * jit(k, 6))))
    return out


def doodles(pos, chorus=0.0):
    """Garabatos vivos por posición: [(nacimiento, figura, hueco, voz 0/1/2, opacidad extra)].

    Uno cada DOODLE_EVERY s (blanco o color); en el estribillo, otra serie desfasada con la 2.ª voz.
    Los huecos de las dos series no coinciden nunca (pares e impares).
    """
    out = []
    k = math.floor(pos / DOODLE_EVERY)
    for j in range(k - 1, k + 1):
        born = j * DOODLE_EVERY + 0.4 * jit(j, 9)
        if 0 <= pos - born < DOODLE_LIFE:
            out.append((born, KINDS[j % len(KINDS)], (2 * j) % len(SLOTS), j % 2, 1.0))
        born2 = j * DOODLE_EVERY + DOODLE_EVERY / 2
        if chorus > 0.01 and 0 <= pos - born2 < DOODLE_LIFE:
            out.append((born2, KINDS[(j + 3) % len(KINDS)], (2 * j + 1) % len(SLOTS), 2, chorus))
    return out


def fade(age):
    """(fracción dibujada, opacidad) de un garabato."""
    return smooth(age / DOODLE_DRAW), 0.85 * clamp((DOODLE_LIFE - age) / 1.5)


def scrubbed(sx, outro):
    """Final: el borrador limpia la pizarra despacio de izquierda a derecha; opacidad que le queda a algo en sx."""
    return 1.0 - smooth((1.25 * outro - sx) / 0.15)


def drop_phase(t):
    """Fases del «Círculo de tiza» a los t s del drop, o None fuera.

    retreat: la tiza se separa y vuelve atrás (0..1). oval: trazo revelado (0..1). sparks: edad de las chispas.
    marks: flechas y «!!» de los márgenes (0..1). fall: polvo que cae (0..1). alpha: todo el dibujo (se borra al final).
    """
    if not 0 <= t < DROP:
        return None
    return {"retreat": bump(clamp(t / (2 * RETREAT))) if t < RETREAT else 0.0,
            "oval": smooth((t - RETREAT) / OVAL_T),
            "sparks": t - RETREAT - OVAL_T * 0.15,
            "marks": smooth((t - MARKS_T) / 0.25),
            "fall": clamp((t - MARKS_T) / 1.2),
            "alpha": 1.0 - smooth((t - (DROP - 0.35)) / 0.35),
            "dim": 0.15 * bump(clamp(t / (2 * RETREAT))) if t < RETREAT else 0.0}


def oval(n=72, seed=0):
    """Óvalo a mano: 2 vueltas que no cierran, radio irregular (unidad); la 2.ª vuelta deriva hacia fuera."""
    pts = []
    for k in range(n + 1):
        u = k / n
        a = -2.3 + 2 * math.pi * 2.08 * u
        r = 1.0 + 0.05 * math.sin(3 * a + seed) + 0.03 * math.sin(5 * a + 2 * seed) + 0.06 * u
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def sparks(age):
    """3 chispas que saltan desde el arranque del óvalo: [(dx, dy, largo, alfa)] en ·radio."""
    if not 0 <= age < 0.45:
        return []
    u = age / 0.45
    out = []
    for k, a in enumerate((-2.0, -1.3, -0.6)):
        r = 0.08 + 0.35 * out_cubic(u)
        out.append((r * math.cos(a + 0.2 * jit(k)), r * math.sin(a) + 0.1 * u * u, 0.12 * (1 - u), 1 - u))
    return out


def falling(fall, n=18):
    """Polvo que cae del óvalo: [(x −1..1, dy ·radio, alfa)]."""
    if not 0 < fall < 1:
        return []
    return [(2 * jit(k, 11) - 1, 1.0 + (0.4 + 1.6 * jit(k, 12)) * fall * fall, (1 - fall) * (0.5 + 0.5 * jit(k, 13)))
            for k in range(n)]


def arrow(side):
    """Flecha garabateada (de fuera hacia el óvalo): [trazo, punta]; origen en el lado del óvalo, unidad = radio
    vertical. side −1 izquierda, 1 derecha."""
    shaft = [(side * (2.1 - 1.7 * k / 8), -1.6 + 0.9 * k / 8 - 0.25 * math.sin(math.pi * k / 8)) for k in range(9)]
    x, y = shaft[-1]
    head = [(x + side * 0.42, y - 0.04), (x, y), (x + side * 0.14, y - 0.4)]
    return [shaft, head]


def bangs():
    """«!!» sobre el óvalo: dos palitos y dos puntos; unidad = radio vertical."""
    return [[(0.0, -2.0), (-0.06, -1.35)], [(0.34, -2.05), (0.28, -1.4)],
            [(-0.08, -1.14), (-0.07, -1.08)], [(0.26, -1.19), (0.27, -1.13)]]


def shape(kind):
    """Trazos de cada figura: listas de puntos en -1..1."""
    def arc(cx, cy, rx, ry, a0, a1, n=20):
        return [(cx + rx * math.cos(a0 + (a1 - a0) * k / n), cy + ry * math.sin(a0 + (a1 - a0) * k / n))
                for k in range(n + 1)]

    if kind == "star":  # de un solo trazo
        return [[(math.cos(-math.pi / 2 + k * 4 * math.pi / 5), math.sin(-math.pi / 2 + k * 4 * math.pi / 5))
                 for k in range(6)]]
    if kind == "note":  # dos corcheas unidas
        return [arc(-0.6, 0.7, 0.28, 0.2, 0, 2 * math.pi), [(-0.32, 0.7), (-0.32, -0.6), (0.82, -0.85), (0.82, 0.45)],
                arc(0.54, 0.45, 0.28, 0.2, 0, 2 * math.pi), [(-0.32, -0.38), (0.82, -0.63)]]
    if kind == "circle":  # sol: dos vueltas que no cierran bien, con rayitos
        ring = [(r * x, r * y) for k, (x, y) in enumerate(arc(0, 0, 1, 1, -2.0, 9.6, 48)) for r in (0.62 + k * 0.002,)]
        rays = [[(0.82 * math.cos(a), 0.82 * math.sin(a)), (1.1 * math.cos(a), 1.1 * math.sin(a))]
                for a in (-2.4, -1.57, -0.7)]
        return [ring, *rays]
    if kind == "spiral":
        return [[(k / 60 * math.cos(k / 60 * 14), k / 60 * math.sin(k / 60 * 14)) for k in range(4, 61)]]
    if kind == "heart":
        pts = []
        for k in range(41):
            a = math.pi + 2 * math.pi * k / 40
            pts.append((math.sin(a) ** 3, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a)
                                             - math.cos(4 * a)) / 16))
        return [pts]
    return [[(0.25, -1.0), (-0.45, 0.1), (0.05, 0.1), (-0.25, 1.0), (0.5, -0.2), (0.0, -0.2), (0.25, -1.0)]]  # rayo


def partial(strokes, frac):
    """Los trazos revelados hasta `frac` (0..1) del total de segmentos, con el último a medias."""
    left = frac * sum(len(s) - 1 for s in strokes)
    out = []
    for s in strokes:
        if left <= 0:
            break
        n = min(len(s) - 1, left)
        pts = s[:int(n) + 1]
        if n < len(s) - 1:
            (x0, y0), (x1, y1), f = s[int(n)], s[int(n) + 1], n - int(n)
            pts = pts + [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)]
        out.append(pts)
        left -= n
    return out

"""Cómic (Spider-Verse): cada línea es un bocadillo que se estampa sobre una página nocturna (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). La animación de palabra y el
momento firma van «a doses», a 12 poses por segundo, como la animación de Spider-Verse.
"""
import colorsys
import math
import random
from collections import namedtuple

from . import arc, color
from .effects import bump, clamp, out_cubic, stagger

POSE = 1 / 12  # 12 fps: cada pose dura 2 fotogramas de cine
SIZE, SIZE_MIN, SIZE_FLOOR = 0.148, 0.09, 0.035  # cuerpo de letra (·alto)
ONOMATOPEIAS = ("¡PUM!", "¡ZAS!", "¡BUM!", "¡PLAS!")
YELLOW = (255, 214, 0)  # #FFD600: la palabra que suena y tono de reserva
INK, COLD = (7, 6, 14), (5, 12, 14)
FADE = 0.25  # la viva se enfría a «cantada»
ANTIC = 0.08  # anticipación de la palabra (s antes de su inicio)
JUMP = ((1.08, 0.13), (1.05, 0.05), (1.02, 0.0))  # (escala, salto em) de la activa en sus 3 poses
STAMP = ((1.20, 3.0), (0.96, -1.0), (1.0, 0.0))  # (escala, giro extra) del bocadillo que se estampa
ENTER = 0.22  # escalonado de aparición de las palabras del bocadillo nuevo

Tones = namedtuple("Tones", "bubble bubble2 pop page1 page2 accent")


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def turn_hue(h):
    """Matiz para superficies oscuras sin oliva ni ocre: amarillo → azul de cómic, naranja −15°, lima → esmeralda."""
    deg = (h % 1.0) * 360
    if 40 <= deg < 75:
        return (h + 0.58) % 1.0
    if 25 <= deg < 40:
        return (h - 15 / 360) % 1.0
    if 75 <= deg < 100:
        return 140 / 360
    return h % 1.0


def _dark(h, s):
    """Superficie del bocadillo: L ≤ 0,31, más oscura si hace falta para que el amarillo se lea (≥ 4,8:1)."""
    l = 0.31
    while l > 0.12 and color.contrast(YELLOW, _rgb(h, l, s)) < 4.8:
        l -= 0.01
    return _rgb(h, l, s)



def tones(rgb):
    """Colores del estilo a partir de la carátula: bocadillo (y el de la 2.ª voz), amarillo de la activa, tonos
    apagados de la página (S ≤ 0,45) y acento para luces (L 0,52-0,65, S ≥ 0,6)."""
    h, l, s = _hls(rgb)
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = _hls(YELLOW)[0], 1.0  # carátula gris, negra o blanca: amarillo cómic
    s = min(0.88, max(0.62, s))
    hb = turn_hue(h)
    h2 = turn_hue(hb + 0.5)
    return Tones(_dark(hb, 0.72), _dark(h2, 0.62), YELLOW, _rgb(hb, 0.42, 0.40), _rgb(h2, 0.42, 0.36),
                 _rgb(h, 0.58, s))


def tilt(idx):
    """Giro final del bocadillo en grados: alterna de lado, nunca más de 3."""
    return (1 if idx % 2 else -1) * (1.2 + 1.6 * random.Random(idx * 7 + 1).random())


def poses(t):
    """Número de pose (0, 1, 2…) a 12 fps, o −1 antes de empezar."""
    return int(t / POSE) if t >= 0 else -1


def word(tw, dur):
    """(relleno 0..1, fuerza del color vivo 0..1, salto en em, escala) de una palabra que empezó hace tw segundos.

    Antes: se agacha y encoge (anticipación). Al sonar: salta a 1,08 y vuelve en 3 poses a 1,02.
    """
    ant = min(ANTIC, max(0.06, 0.5 * dur))
    if tw < -ant:
        return 0.0, 0.0, 0.0, 1.0
    if tw < 0:
        return 0.0, 0.0, -0.04, 0.96
    live = 1 - clamp((tw - dur) / FADE)
    fill = clamp(tw / max(0.10, 0.9 * dur))
    k = poses(tw)
    s, j = JUMP[k] if k < len(JUMP) else JUMP[-1]
    return fill, live, j * live, 1 + (s - 1) * live


def stamp(age):
    """(escala, giro extra en grados) del bocadillo que entra, a 12 fps; (1, 0) asentado."""
    k = poses(age)
    if k < 0:
        return STAMP[0]
    return STAMP[k] if k < len(STAMP) else (1.0, 0.0)


def enter(i, n, age):
    """(alfa, escala) de la palabra i de n del bocadillo nuevo: aparecen en ola, una pose a 0,88."""
    k = poses(age - stagger(i, n, ENTER))
    if k < 0:
        return 0.0, 0.88
    return (0.6, 0.88) if k == 0 else (1.0, 1.0)


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común de arc; la última línea se
    queda y se funde en 1,8 s. Índices −1 = ninguna."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - clamp((pos - ends[new] - 1.0) / 1.8) ** 2
    t_in = arc.cross_start(ends[new - 1], times[new]) + 0.08 if new > 0 else times[new] - 0.30
    return old, new, a_old, a_new, t_in


def star(spikes, inner, seed):
    """Puntos (x, y) de una estrella irregular de radio ~1."""
    rnd = random.Random(seed)
    out = []
    for k in range(2 * spikes):
        a = math.pi * k / spikes
        r = rnd.uniform(0.84, 1.0) if k % 2 == 0 else inner * rnd.uniform(0.92, 1.08)
        out.append((r * math.cos(a), r * math.sin(a)))
    return out


def beacon(pos, lift):
    """Ángulo (grados, 0 = vertical) del reflector que barre el cielo: más amplio con la música."""
    return (14 + 16 * clamp(lift)) * math.sin(0.55 * pos) - 8


# --- momento firma: «página que se recompone» (now − drop_t) ---
FREEZE, SNAP, HOLD, DROP = 0.12, 0.40, 1.0, 1.45
SLIDE = (0.62, 0.22, 0.0)  # 3 poses de las 4 viñetas nuevas al colocarse
ONO = (0.55, 1.14, 1.0)  # escala de la onomatopeya en sus poses


def gray(age):
    """La escena congelada en blanco y negro: de 0 a SNAP (la letra sigue en color)."""
    return 1.0 if 0 <= age < SNAP else 0.0


def slide(age):
    """(desplazamiento 0..1 hacia fuera, alfa) de las 4 viñetas del drop, a 12 fps; None si no se ven."""
    if not FREEZE <= age < DROP - 0.2:
        return None
    k = poses(age - FREEZE)
    off = SLIDE[k] if k < len(SLIDE) else 0.0
    a = 1.0 if age < HOLD else max(0.0, 1 - (poses(age - HOLD) + 1) / 3)  # se van en 3 poses
    return (off, a) if a > 0 else None


def kinetic_lines(age):
    """Fuerza 0..1 de las líneas cinéticas radiales desde la palabra activa (a 12 fps)."""
    if not FREEZE <= age < 0.95:
        return 0.0
    return 1.0 if age < SNAP else 1 - poses(age - SNAP) / poses(0.95 - SNAP + 1e-6)


def wave(age):
    """(escala 0..1, alfa) de la trama que se expande desde la palabra activa y vuelve; None fuera de la cola."""
    if not SNAP <= age < DROP:
        return None
    u = (age - SNAP) / (DROP - SNAP)
    return 0.25 + 0.95 * bump(u), 0.42 * bump(min(1.0, 1.4 * u))


def flash(age):
    """Fogonazo del impacto: ≤ 0,16 y 2 fotogramas."""
    return 0.16 if FREEZE <= age < FREEZE + 0.034 else 0.0


def ono(age):
    """(escala, alfa) de la onomatopeya del drop, o None."""
    if not FREEZE <= age < HOLD + 0.25:
        return None
    k = poses(age - FREEZE)
    s = ONO[k] if k < len(ONO) else 1.0
    return s, 1.0 if age < HOLD else 1 - out_cubic((age - HOLD) / 0.25)


def drop_panels(w, h):
    """4 viñetas (polígonos) y su dirección de llegada que recomponen la página en el drop; medianil ~1,4 %."""
    g = 0.014 * h
    mx, my = 0.54 * w, 0.48 * h
    tl = [(g, g), (mx + 0.03 * w - g, g), (mx - 0.02 * w - g, my - 0.02 * h - g), (g, my + 0.03 * h - g)]
    tr = [(mx + 0.03 * w + g, g), (w - g, g), (w - g, my - 0.06 * h - g), (mx - 0.02 * w + g, my - 0.02 * h - g)]
    bl = [(g, my + 0.03 * h + g), (mx - 0.02 * w - g, my - 0.02 * h + g), (mx + 0.04 * w - g, h - g), (g, h - g)]
    br = [(mx - 0.02 * w + g, my - 0.02 * h + g), (w - g, my - 0.06 * h + g), (w - g, h - g), (mx + 0.04 * w + g, h - g)]
    return [(tl, (-1, -1)), (tr, (1, -1)), (bl, (-1, 1)), (br, (1, 1))]


def ono_spot(text_box, r, w, h):
    """(x, y, r) de la onomatopeya: dentro de la ventana y sin tocar la caja de la letra (x0, y0, x1, y1).

    Prueba a la derecha y a la izquierda de la letra; si no cabe, encima, encogiéndola si hace falta.
    """
    x0, y0, x1, y1 = text_box
    m = 8
    ry = 0.82  # la estrella va achatada
    for x in (x1 + r + m, x0 - r - m):
        if m + r <= x <= w - r - m:
            return x, max(m + ry * r, y0 + 0.2 * r), r
    room = y0 - 2 * m
    r = max(0.05 * h, min(r, room / (2 * ry)))
    x = min(w - r - m, max(m + r, x1 - r))
    return x, max(m + ry * r, y0 - m - ry * r), r

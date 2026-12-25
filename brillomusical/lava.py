"""Lava: lámpara de lava a pantalla completa; la palabra que suena nace dentro de una gota central (sin Qt).

Las gotas salen de la posición de la canción (pausa y saltos dan siempre el mismo dibujo). El "metaball"
es vectorial: círculos y puentes bezier entre los cercanos, sin ningún umbral por píxel.
"""
import colorsys
import math

from . import color
from .effects import noise

BLOBS, LIGHT_BLOBS, BACK_BLOBS = 11, 5, 5
BIRTH = 0.42  # la palabra cuaja: gotas pequeñas convergen en la central
SEEDS, LIGHT_SEEDS, SEED_R = 6, 3, 0.035  # gotas de nacimiento (radio ·alto)
MELT, LIGHT_MELT = 0.40, 0.20  # la línea saliente se derrite y gotea (en Ligera solo cae y se apaga)
LINE_DELAY, LINE_IN = 0.05, 0.18  # la nueva entra enseguida, con la vieja ya cayendo
CALM = 0.4  # al entrar o salir de un instrumental la gota central cambia de tamaño sin saltos
DROP, DROPLETS, LIGHT_DROPLETS = 1.4, 9, 5  # el drop suelta gotas que vuelven
REACH = 1.55  # hay puente mientras d < (r1 + r2) · REACH
HERO_Y, HERO_R = 0.43, 0.21  # centro y radio mínimo de la gota central (·alto)
LINE_Y = 0.79  # centro de la línea de letra (·alto); el dock tapa la franja de abajo
WHITE, DARK = (255, 255, 255), (18, 8, 20)


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(abajo, arriba, tinta): los dos tonos de la lava y el color de la palabra central, que contrasta con ambos
    (≥3,5:1: es texto Black enorme; con 4,5 la lava quedaba apagada)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    s = max(s, 0.82)  # una portada gris o negra no da lava muerta
    turn = -45 if 35 <= (h * 360 + 45) % 360 <= 100 else 45  # hacia el amarillo oscurecido saldría verde oliva
    low, high = _rgb(h, min(max(l, 0.46), 0.60), s), _rgb(h + turn / 360, 0.56, s)
    # tinta clara u oscura según el tono de la portada; los dos tonos se empujan hasta que contraste
    ink = WHITE if color.contrast(low, WHITE) >= 2.9 else DARK
    to = (0, 0, 0) if ink == WHITE else WHITE

    def push(c):
        for k in range(21):
            m = color.mix(c, to, k / 20)
            if color.contrast(m, ink) >= 3.5:
                return m
        return to

    return push(low), push(high), ink


def background(rgb):
    """Vidrio de la lámpara: (arriba, abajo), muy oscuros y teñidos con la portada."""
    h = colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0]
    return _rgb(h + 45 / 360, 0.045, 0.6), _rgb(h, 0.10, 0.65)


def ambient(pos, n, w, h, back=False):
    """[(x, y, r)] de las gotas que suben. w: ancho útil (sin la franja reservada)."""
    out = []
    for i in range(n):
        a, b, c = noise(i * 7.3 + (90 if back else 1)), noise(i * 3.7 + 40), noise(i * 5.1 + 17)
        r = h * ((0.09 + 0.09 * a) if back else (0.035 + 0.075 * a))
        u = (pos / ((34 if back else 17) + 14 * b) + i * 0.618) % 1.0  # 0 abajo → 1 arriba
        u = u + 0.035 * math.sin(2 * math.pi * 2 * u + 6 * c)  # viscosa: avanza a tirones suaves
        side = (i * 0.381966 + 0.13 * c) % 1.0  # repartidas por todo el ancho
        x = w * (0.04 + 0.92 * side) + 0.045 * h * math.sin(pos * (0.25 + 0.2 * c) + 9 * a)
        out.append((x, h + 2 * r - u * (h + 4 * r), r * (1 + 0.08 * math.sin(pos * 0.9 + 11 * b))))
    return out


def bridge(x1, y1, r1, x2, y2, r2):
    """Cuello viscoso entre dos círculos: (p1a, c1, c2, p2a, p2b, c3, c4, p1b) o None si no toca.

    Al separarse, el cuello se afina hasta desaparecer (algoritmo metaball de Sato / paper.js).
    """
    d = math.hypot(x2 - x1, y2 - y1)
    s = r1 + r2
    if r1 <= 0 or r2 <= 0 or d >= s * REACH or d <= max(r1, r2):  # muy metidas una en otra: no hace falta cuello
        return None
    u1 = u2 = 0.0
    if d < s:
        u1 = math.acos(max(-1.0, min(1.0, (r1 * r1 + d * d - r2 * r2) / (2 * r1 * d))))
        u2 = math.acos(max(-1.0, min(1.0, (r2 * r2 + d * d - r1 * r1) / (2 * r2 * d))))
    v = 0.55 * _clamp(1 - max(0.0, d - s) / (s * (REACH - 1)))
    a = math.atan2(y2 - y1, x2 - x1)
    m = math.acos(max(-1.0, min(1.0, (r1 - r2) / d)))
    a1a, a1b = a + u1 + (m - u1) * v, a - u1 - (m - u1) * v
    a2a, a2b = a + math.pi - u2 - (math.pi - u2 - m) * v, a - math.pi + u2 + (math.pi - u2 - m) * v

    def pt(x, y, r, t):
        return x + r * math.cos(t), y + r * math.sin(t)

    p1a, p1b = pt(x1, y1, r1, a1a), pt(x1, y1, r1, a1b)
    p2a, p2b = pt(x2, y2, r2, a2a), pt(x2, y2, r2, a2b)
    k = min(v * 2.4, math.dist(p1a, p2a) / s) * min(1.0, 2 * d / s)
    h1, h2, q = r1 * k, r2 * k, math.pi / 2
    return (p1a, pt(*p1a, h1, a1a - q), pt(*p2a, h2, a2a + q), p2a,
            p2b, pt(*p2b, h2, a2b - q), pt(*p1b, h1, a1b + q), p1b)


def birth(tw, length=BIRTH):
    """(avance 0..1, escala de la gota central, opacidad de la palabra) a tw segundos de empezar la palabra."""
    t = _clamp(tw / length)
    k = 1 - (1 - t) ** 3
    scale = 1 - 0.10 * math.sin(math.pi * min(1.0, t * 1.6)) * (1 - t) + 0.05 * math.sin(math.pi * t) * t
    return k, scale, _clamp(0.35 + tw / 0.15)


def birth_time(dur):
    """Lo que tarda en cuajar una palabra que dura `dur`: en las cortas, menos."""
    return max(0.05, min(BIRTH, 0.8 * dur))


def calm(pos, gaps):
    """0 cantando … 1 en un instrumental [(a, b)], con 0,4 s de transición al entrar y al salir."""
    for a, b in gaps:
        if a <= pos <= b:
            return _clamp((pos - a) / CALM)
        if b < pos < b + CALM:
            return 1 - (pos - b) / CALM
    return 0.0


def squash(dt):
    """(sx, sy) del golpe: se estira 1,08 × 0,94 y rebota hasta quedarse quieta."""
    if dt < 0 or dt > 0.6:
        return 1.0, 1.0
    k = min(1.0, dt / 0.05) * math.exp(-6 * max(0.0, dt - 0.05)) * math.cos(19 * max(0.0, dt - 0.05))
    k *= _clamp((0.6 - dt) / 0.1)
    return 1 + 0.08 * k, 1 - 0.06 * k


def droplets(dt, n):
    """[(ángulo, alcance 0..1, tamaño 0..1)] de las gotas que suelta el drop y vuelven; [] fuera de él."""
    if dt < 0 or dt >= DROP:
        return []
    out = []
    for i in range(n):
        a = noise(i * 2.9 + 3)
        t = _clamp(dt / (DROP * (0.75 + 0.25 * a)))
        out.append((2 * math.pi * (i + 0.6 * a) / n, math.sin(math.pi * t ** 0.7) * (0.6 + 0.4 * a), 0.45 + 0.55 * a))
    return out


def melt(age, col):
    """(caída en em, estirado vertical, opacidad) de la columna `col` de la línea que se derrite; None si ya no está."""
    if age < 0 or age >= MELT:
        return None
    t = age / MELT
    d = _clamp((noise(col * 0.13 + 5) - 0.2) * 1.5) ** 2  # unas columnas gotean mucho y otras casi nada
    return (1.8 + 1.5 * d) * t * t, 1 + 1.6 * d * t, (1 - t) ** 1.4

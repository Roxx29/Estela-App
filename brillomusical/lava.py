"""Lava: lámpara de lava a pantalla completa; la palabra que suena vive dentro de una gota central (sin Qt).

Las gotas salen de una fase acumulada por posición (pausa y saltos dan siempre el mismo dibujo). El "metaball"
es vectorial: círculos y puentes bezier entre los cercanos, sin ningún umbral por píxel.
Momento firma (drop): las gotas se espesan, se abre una grieta incandescente bajo la línea, se ramifica,
suben gotas nuevas desde ella y se enfría de blanco a rojo oscuro.
"""
import colorsys
import math

from . import color
from .effects import clamp, noise, out_cubic, out_quint, smooth, spring, stagger

BLOBS, LIGHT_BLOBS, BACK_BLOBS = 11, 4, 5
CHORUS_BLOBS, LIGHT_CHORUS = 7, 2  # el estribillo suma gotas (×1,6) de un segundo color
FRONT = 4  # gotas grandes desenfocadas por delante (×1,3), en los lados
BIRTH = 0.42  # la palabra cuaja: gotas pequeñas convergen en la central
ANT = 0.12  # anticipación: la burbuja cambia de palabra 120 ms antes de que suene
SEEDS, LIGHT_SEEDS, SEED_R = 6, 3, 0.035  # gotas de nacimiento (radio ·alto)
MELT, LIGHT_MELT = 0.22, 0.18  # la línea saliente gotea (la opacidad la da el cruce común: < 0,2 a los 0,12 s)
CALM = 0.4  # al entrar o salir de un instrumental la gota central cambia de tamaño sin saltos
REACH = 1.55  # hay puente mientras d < (r1 + r2) · REACH
HERO_Y, HERO_R = 0.42, 0.20  # centro y radio mínimo de la gota central (·alto)
LINE_Y = 0.765  # centro de la línea de letra (·alto)
CRACK_Y = 0.885  # la grieta del drop, bajo la línea
BEAT = 0.06  # golpe: la burbuja central crece un 6 % (único canal fuerte)
DROP = 1.6  # recogida 0-0,12 · grieta 0,12-0,37 · gotas y enfriado hasta 1,6
VENTS = 5
WHITE, DARK = (255, 255, 255), (18, 8, 20)
NIGHT, COLD = (10, 5, 7), (5, 12, 14)  # vidrio de la lámpara; con verdes, el oscuro frío (sin oliva)
EMBER = (96, 12, 8)  # la lava enfriada del final
RESERVE = (255, 106, 0)  # carátula gris, negra o blanca: lava naranja


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def _hls(rgb):
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 <= l <= 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    deg = h * 360
    if 40 <= deg < 70:  # amarillo: gira hacia naranja al oscurecer
        deg -= 15
    elif 70 <= deg < 100:  # verde-amarillo: hacia esmeralda
        deg += 50
    return deg / 360, min(max(l, 0.54), 0.62), min(max(s, 0.72), 0.88)


def is_green(rgb):
    """Matiz de 70° a 170° (tras el giro): se mezcla con el oscuro frío, nunca con el violeta."""
    return 70 <= _hls(rgb)[0] * 360 < 170


def tones(rgb):
    """(abajo, arriba, tinta): los dos tonos de la lava y el color de la palabra central, que contrasta con ambos
    (≥3,5:1: es texto Black enorme; con 4,5 la lava quedaba apagada)."""
    h, l, s = _hls(rgb)
    turn = -40 if 25 <= (h * 360 + 40) % 360 <= 170 else 40  # el segundo tono nunca cae en oliva
    low, high = _rgb(h, l, s), _rgb(h + turn / 360, 0.58, s)
    ink = WHITE if color.contrast(low, WHITE) >= 2.9 else DARK
    to = (0, 0, 0) if ink == WHITE else WHITE

    def push(c):
        for k in range(21):
            m = color.mix(c, to, k / 20)
            if color.contrast(m, ink) >= 3.5:
                return m
        return to

    return push(low), push(high), ink


def second(rgb):
    """(abajo, arriba) del segundo color del estribillo: el matiz girado ~150°, fuera de la franja oliva."""
    h = _hls(rgb)[0] * 360 + 150
    if 40 <= h % 360 < 100:
        h += 60
    return _rgb(h / 360, 0.50, 0.80), _rgb((h + 30) / 360, 0.60, 0.80)


def background(rgb):
    """Vidrio de la lámpara: (arriba, abajo), casi negros y apenas teñidos con el acento (sin marrón)."""
    acc = _rgb(*_hls(rgb))
    base = COLD if is_green(rgb) else NIGHT
    return color.mix(base, acc, 0.05), color.mix(base, acc, 0.12)


def speed(lift, chorus, outro, gap=0.0, drop_dt=-1.0):
    """Velocidad de subida (fase por segundo de canción): estribillo más rápido, final y hueco más lentos;
    en la recogida del drop las gotas se espesan y casi se paran."""
    v = (0.75 + 0.5 * lift) * (1 + 0.6 * chorus) * (1 - 0.7 * outro) * (1 - 0.4 * gap)
    if 0 <= drop_dt < 0.6:
        v *= 1 - 0.85 * (smooth(drop_dt / 0.12) if drop_dt < 0.12 else 1 - smooth((drop_dt - 0.12) / 0.48))
    return v


def advance(phase, dpos, v):
    """Fase tras avanzar dpos s: pausa, saltos y vueltas atrás no la mueven (docs/animacion.md §9)."""
    return phase + dpos * v if 0 < dpos < 0.1 else phase


def ambient(phase, n, w, h, kind=0, settle=0.0):
    """[(x, y, r)] de las gotas que suben. w: ancho útil. kind: 0 delante, 1 atrás, 2 estribillo.
    settle 0..1: el final las posa abajo."""
    out = []
    salt = (1, 90, 51)[kind]
    for i in range(n):
        a, b, c = noise(i * 7.3 + salt), noise(i * 3.7 + 40 + salt), noise(i * 5.1 + 17 + salt)
        r = h * ((0.06 + 0.07 * a) if kind == 1 else (0.035 + 0.075 * a))
        u = (phase / ((30 if kind == 1 else 17) + 14 * b) + i * 0.618) % 1.0  # 0 abajo → 1 arriba
        u = u + 0.035 * math.sin(2 * math.pi * 2 * u + 6 * c)  # viscosa: avanza a tirones suaves
        side = (i * 0.381966 + 0.13 * c + 0.29 * (kind == 2)) % 1.0  # repartidas por todo el ancho
        x = w * (0.04 + 0.92 * side) + 0.045 * h * math.sin(phase * (0.25 + 0.2 * c) + 9 * a)
        y = h + 2 * r - u * (h + 4 * r)
        y += (h * (0.93 + 0.05 * a) - y) * settle
        out.append((x, y, r * (1 + 0.08 * math.sin(phase * 0.9 + 11 * b))))
    return out


def front(phase, w, h):
    """[(x, y, r)] de las gotas grandes desenfocadas de primer plano: solo en los lados (nunca sobre la letra)."""
    out = []
    for i in range(FRONT):
        a = noise(i * 4.7 + 300)
        u = (phase / (40 + 20 * a) + i * 0.37) % 1.0
        r = h * (0.09 + 0.06 * a)
        x = w * ((0.02 + 0.09 * a) if i % 2 == 0 else (0.89 + 0.09 * a))
        out.append((x, h + 2 * r - u * (h + 4 * r), r))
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
    v = 0.55 * clamp(1 - max(0.0, d - s) / (s * (REACH - 1)))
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


# --- burbuja central ---

def bubble(tw):
    """(morfología 0..~1,16, palabra nueva 0..1, escala de la palabra) a tw s del inicio de la palabra.

    Desde tw = −ANT: la palabra nueva entra en blanco (escala 0,96 → 1) y la burbuja cambia de tamaño con un
    muelle juguetón (z = 0,5: respira y se asienta)."""
    t = tw + ANT
    if t < 0:
        return 0.0, 0.0, 0.96
    return spring(t, 0.45, 0.5), smooth(t / 0.07), 0.96 + 0.04 * out_quint(t / 0.25)


def seeds(tw, length=BIRTH):
    """Avance 0..1 de las gotas pequeñas que convergen en la central al nacer una palabra."""
    return out_cubic((tw + ANT) / (length + ANT))


def birth_time(dur):
    """Lo que tarda en cuajar una palabra que dura `dur`: en las cortas, menos."""
    return max(0.05, min(BIRTH, 0.8 * dur))


def beat_scale(beat):
    """(sx, sy) del golpe (beat = envolvente 0..1 de arc): crece un 6 % y un poco menos en alto (es líquida)."""
    return 1 + BEAT * beat, 1 + 0.75 * BEAT * beat


def calm(pos, gaps):
    """0 cantando … 1 en un instrumental [(a, b)], con 0,4 s de transición al entrar y al salir."""
    for a, b in gaps:
        if a <= pos <= b:
            return clamp((pos - a) / CALM)
        if b < pos < b + CALM:
            return 1 - (pos - b) / CALM
    return 0.0


# --- línea ---

def enter(age, i, n):
    """(desplazamiento en em hacia abajo, opacidad) de la palabra i de n al entrar la línea: sube como la lava,
    escalonada en ola (huecos que se acortan, ~60-90 ms), cada palabra en 0,2 s."""
    k = out_quint((age - stagger(i, n, min(0.075 * max(0, n - 1), 0.36))) / 0.2)
    return 0.32 * (1 - k), k


def slot(tw, dur):
    """(opacidad, marca 0..1, escala) de la palabra en la línea de contexto. La que suena NO se repite en
    grande: se queda tenue y marcada solo con su color (la marca de lava fundida debajo); la burbuja la lleva.
    Pendiente 0,5 · anticipación (encoge a 0,96) · sonando 0,42 con marca · cantada 0,9 (enfriado en 0,25 s)."""
    if tw < -ANT:
        return 0.5, 0.0, 1.0
    if tw < 0:
        k = smooth((tw + ANT) / ANT)
        return 0.5 - 0.08 * k, k, 1 - 0.04 * k
    end = max(dur - ANT, 0.5 * dur)  # la marca pasa a la siguiente cuando la burbuja cambia: una sola a la vez
    c = smooth((tw - end) / 0.25)  # enfriado a cantada
    return 0.42 + 0.48 * c, 1 - smooth((tw - end) / 0.08), 0.96 + 0.04 * out_quint(tw / 0.2)


def melt(age, col):
    """(caída en em, estirado vertical) de la columna `col` de la línea que se derrite; None si ya no está."""
    if age < 0 or age >= MELT:
        return None
    t = age / MELT
    d = clamp((noise(col * 0.13 + 5) - 0.2) * 1.5) ** 2  # unas columnas gotean mucho y otras casi nada
    return (0.9 + 1.4 * d) * t * t, 1 + 1.4 * d * t


# --- momento firma: grieta incandescente ---

def crack_shape(n=26):
    """(grieta, vetas) en coordenadas unidad: x en −1..1 (desde el centro), y en −1..1 (alto de la grieta).

    La grieta es una polilínea quebrada de lado a lado; 6 vetas salen de ella hacia arriba y abajo."""
    main = []
    for k in range(n + 1):
        x = -1 + 2 * k / n
        y = 0.28 * (noise(k * 1.7 + 11) - 0.5) + 0.10 * math.sin(k * 2.3)
        main.append((x, y * (0.3 + 0.7 * min(1.0, abs(x) * 3))))  # en el centro, más recta
    veins = []
    for j in range(6):
        k = round(n * (0.14 + 0.72 * (j + 0.5 * noise(j * 3.1 + 2)) / 6))
        x, y = main[k]
        up = -1 if j % 2 == 0 else 1
        side = 1 if x >= 0 else -1
        pts = [(x, y)]
        for s in range(3):
            x += side * (0.05 + 0.04 * noise(j * 5 + s))
            y += up * (0.22 + 0.12 * noise(j * 7 + s + 1))
            pts.append((x, max(-1.0, min(1.0, y))))
        veins.append(pts)
    return main, veins


def crack(dt):
    """(apertura 0..1 desde el centro, calor 1 blanco → 0 rojo oscuro, opacidad) o None fuera del drop."""
    if dt < 0 or dt >= DROP:
        return None
    reveal = out_quint((dt - 0.12) / 0.25)
    heat = 1 - clamp((dt - 0.40) / 1.2)
    return reveal, heat, 1 - smooth((dt - (DROP - 0.3)) / 0.3)


def gather(dt):
    """Oscurecimiento de la escena (0..0,15): recogida de 0 a 0,12 s antes del impacto y vuelta en 0,3 s."""
    if dt < 0 or dt >= 0.42:
        return 0.0
    return 0.15 * (smooth(dt / 0.12) if dt < 0.12 else 1 - smooth((dt - 0.12) / 0.3))


def vents(dt, n=VENTS):
    """[(x unidad −1..1, subida 0..1, tamaño 0..1, opacidad)] de las gotas que suben desde la grieta."""
    if dt < 0.36 or dt >= DROP:
        return []
    out = []
    for i in range(n):
        a = noise(i * 6.1 + 77)
        t = clamp((dt - 0.36 - 0.09 * i) / 1.05)
        if t <= 0:
            continue
        x = (-0.62 + 1.24 * (i + 0.4 * a) / n) * 0.9
        out.append((x, out_cubic(t), 0.6 + 0.4 * min(1.0, t * 2.5) * (0.7 + 0.3 * a), 1 - smooth((t - 0.7) / 0.3)))
    return out


def cool(rgb, outro):
    """La lava se enfría hacia rojo oscuro en el final."""
    return color.mix(rgb, EMBER, 0.65 * outro)

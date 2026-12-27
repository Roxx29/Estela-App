"""Prisma: un haz blanco entra por la izquierda, cruza un prisma y sale abierto en espectro (lógica, sin Qt).

El espectro empieza por el tono de la carátula (siempre arcoíris); el acento solo tiñe el brillo del prisma.
Todo lo de la letra sale de la posición de la canción; golpe y drop, de su instante.
Momento firma «Abanico espectral»: el espectro se cierra a una raya blanca, se abre a 3× y rebota con muelle.
"""
import colorsys
import math

from .effects import clamp, out_quint, smooth, spring, stagger

TEXT_Y, SIZE, SIZE_MIN = 0.62, 0.15, 0.075  # centro de la letra y cuerpo (·alto)
LH = 1.10  # interlineado (em)
PENDING, SUNG = 0.44, 0.66  # opacidad de pendientes y de cantadas (las cantadas toman el color de su banda)
ACTIVE = 1.04  # escala de la que suena
ANT, RISE, COOL = 0.12, 0.22, 0.25  # anticipación, llegada al sitio y enfriado a «cantada» (s)
SPLIT, SPLIT_T = 0.035, 0.15  # copias RGB al activarse: desfase (·px) que vuelve a 0 en SPLIT_T s
ENTER, LEAVE_DY = 0.22, 0.18  # entrada de cada palabra (s) y subida de la línea que se va (·px)
BANDS = 7  # colores del espectro
RESERVE = (179, 136, 255)  # #B388FF: acento con carátula gris
PRISM_X, PRISM_Y, PRISM_SIDE = 0.24, 0.30, 0.24  # centro del prisma (·ancho libre, ·alto) y lado (·alto)
NARROW = (0.06, 0.30)  # espectro de la estrofa en el borde derecho (·alto)
PIVOT = 0.24  # al abrirse, el espectro crece en torno a esta altura del borde derecho (·alto)
CHORUS_OPEN = 2.0  # apertura del estribillo (× la de la estrofa)
PEAK, RAYA = 3.0, 0.04  # firma: apertura máxima y la raya a la que se cierra antes
DROP = 1.6  # duración del momento firma (s)
MOTES = 30  # motas de polvo en el aire con la escena a tope (se encienden al cruzar el espectro)


def spectrum(rgb, n=BANDS):
    """n colores vivos del arcoíris, empezando por el tono de la carátula (gris o negra: rojo)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h = 0.0
    out = []
    for k in range(n):
        r, g, b = colorsys.hls_to_rgb((h + 0.8 * k / max(1, n - 1)) % 1.0, 0.56, 0.95)
        out.append((round(r * 255), round(g * 255), round(b * 255)))
    return out


def accent(rgb):
    """Acento del brillo del prisma: L 0,55-0,65 y S ≥ 0,6; carátula gris, el lila de reserva."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        return RESERVE
    if 40 / 360 <= h <= 70 / 360:  # amarillo: hacia naranja (nunca oliva)
        h -= 15 / 360
    elif 70 / 360 < h <= 100 / 360:  # verde amarillo: hacia esmeralda
        h += 25 / 360
    lo = 0.58 if 40 / 360 <= h % 1.0 <= 160 / 360 else 0.55  # verdes y amarillos más claros: nunca oliva
    r, g, b = colorsys.hls_to_rgb(h % 1.0, min(0.65, max(lo, l)), max(0.6, min(0.85, s)))
    return round(r * 255), round(g * 255), round(b * 255)


def geometry(avail, h):
    """Prisma (3 vértices), entrada del haz, punto donde entra y segmento por donde sale el espectro."""
    cx, cy, side = PRISM_X * avail, PRISM_Y * h, PRISM_SIDE * h
    hh = side * math.sqrt(3) / 2
    top, left, right = (cx, cy - 2 * hh / 3), (cx - side / 2, cy + hh / 3), (cx + side / 2, cy + hh / 3)
    hit = (left[0] + (top[0] - left[0]) * 0.55, left[1] + (top[1] - left[1]) * 0.55)
    out0 = (right[0] + (top[0] - right[0]) * 0.62, right[1] + (top[1] - right[1]) * 0.62)
    out1 = (right[0] + (top[0] - right[0]) * 0.36, right[1] + (top[1] - right[1]) * 0.36)
    source = (-0.02 * avail, hit[1] + 0.16 * h)
    return (top, left, right), source, hit, (out0, out1)


def edges(avail, w, h, s=1.0):
    """(p0, p1, r0, r1): salida del prisma (arriba, abajo) y llegada al borde derecho con apertura s.

    s < 1 cierra también la salida (la raya blanca); s > 1 solo abre la llegada.
    """
    _, _, _, (a, b) = geometry(avail, h)
    k = min(1.0, s)
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    p0 = (m[0] + (a[0] - m[0]) * k, m[1] + (a[1] - m[1]) * k)
    p1 = (m[0] + (b[0] - m[0]) * k, m[1] + (b[1] - m[1]) * k)
    x, c = w * 1.02, PIVOT * h
    return p0, p1, (x, c + (NARROW[0] * h - c) * s), (x, c + (NARROW[1] * h - c) * s)


def fan(avail, w, h, n=BANDS, s=1.0):
    """Polígonos [(4 puntos)] de las n bandas del espectro, del prisma al borde derecho, con apertura s."""
    p0, p1, r0, r1 = edges(avail, w, h, s)
    out = []
    for k in range(n):
        f0, f1 = k / n, (k + 1) / n
        out.append((_lerp(p0, p1, f0), _lerp(p0, p1, f1), _lerp(r0, r1, f1), _lerp(r0, r1, f0)))
    return out


def _lerp(a, b, f):
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f


def mirror(avail, w, h, n=BANDS):
    """Estribillo: el espectro rebota en el borde derecho y vuelve arriba a la izquierda (por encima de todo)."""
    x = w + 0.02 * w
    y0, y1 = NARROW[0] * h, NARROW[1] * h
    out = []
    for k in range(n):
        f0, f1 = k / n, (k + 1) / n
        out.append(((x, y0 + (y1 - y0) * f0), (x, y0 + (y1 - y0) * f1),
                    ((0.40 + 0.30 * f1) * avail, -0.03 * h), ((0.40 + 0.30 * f0) * avail, -0.03 * h)))
    return out


def band_at(x, y, avail, w, h, s=1.0):
    """Banda del espectro (0..BANDS-1) que pasa por (x, y) en px con apertura s, o None si está fuera."""
    p0, p1, r0, r1 = edges(avail, w, h, s)
    if not p0[0] < x <= r0[0]:
        return None
    f = (x - p0[0]) / (r0[0] - p0[0])
    y0, y1 = p0[1] + (r0[1] - p0[1]) * f, p1[1] + (r1[1] - p1[1]) * f
    if not y0 <= y <= y1 or y1 - y0 < 1e-6:
        return None
    return min(BANDS - 1, int((y - y0) / (y1 - y0) * BANDS))


# --- momento firma: Abanico espectral ---

def base_open(chorus):
    """Apertura fuera del drop: 1 en la estrofa y CHORUS_OPEN en el estribillo, con un rebote del 10 % al entrar."""
    t = clamp(chorus) - 1
    return 1.0 + (CHORUS_OPEN - 1.0) * (1 + 2.7 * t ** 3 + 1.7 * t * t)  # out_back c=1,7 sobre la rampa


def opening(drop_age, base, strength=1.0):
    """Apertura del espectro en el drop: recogida a una raya (0-0,12 s), se abre a 3× (0,12-0,40) y rebota."""
    if not 0 <= drop_age < DROP:
        return base
    if drop_age < 0.12:
        v = base + (RAYA - base) * smooth(drop_age / 0.12)
    elif drop_age < 0.40:
        v = RAYA + (PEAK - RAYA) * out_quint((drop_age - 0.12) / 0.28)
    else:
        v = PEAK + (base - PEAK) * spring(drop_age - 0.40, 0.5, 0.5)
    return base + (v - base) * strength


def white(drop_age):
    """Intensidad 0..1 de la raya blanca y del haz reforzado en el drop."""
    if not 0 <= drop_age < 0.7:
        return 0.0
    if drop_age < 0.12:
        return 0.75 * smooth(drop_age / 0.12)
    if drop_age < 0.22:
        return 0.75 + 0.25 * smooth((drop_age - 0.12) / 0.10)
    return 1.0 - smooth((drop_age - 0.22) / 0.48)


def rainbow(drop_age):
    """0..1: las motas se encienden en arcoíris tras el impacto y se apagan en 1,2 s."""
    if not 0.12 <= drop_age < DROP:
        return 0.0
    return smooth((drop_age - 0.12) / 0.2) * (1 - smooth((drop_age - 0.40) / 1.2))


# --- letra ---

def word(tw, dur):
    """(alfa del blanco, alfa de la cantada en color, escala) de una palabra a tw s de su inicio."""
    if tw < -ANT:
        return PENDING, 0.0, 1.0
    if tw < 0:  # anticipación: se enciende y encoge un poco antes de crecer
        k = smooth((tw + ANT) / ANT)
        return PENDING + (1 - PENDING) * k, 0.0, 1 - 0.04 * k
    if tw < dur:
        return 1.0, 0.0, 0.96 + (ACTIVE - 0.96) * out_quint(tw / RISE)
    k = smooth((tw - dur) / COOL)
    s = 0.96 + (ACTIVE - 0.96) * out_quint(dur / RISE)  # sigue desde donde se quedó (palabras cortas)
    return 1 - k, SUNG * k, s + (1 - s) * k


def split(tw):
    """Desfase 0..1 de las copias RGB: solo en los SPLIT_T s tras activarse; luego la palabra limpia."""
    if not 0 <= tw < SPLIT_T:
        return 0.0
    return (1 - tw / SPLIT_T) ** 2


def enter(age, i, n):
    """(alfa 0..1, subida pendiente en em) de la palabra i de n al entrar la línea: ola de huecos que se acortan."""
    t = out_quint((age - stagger(i, n, min(0.15, 0.065 * max(0, n - 1)))) / ENTER)
    return t, 0.30 * (1 - t)


def motes(pos, n):
    """[(x, y 0..1, tamaño 0..1)] de n motas que derivan despacio con la canción (en pausa quietas)."""
    out = []
    for i in range(n):
        k = (i * 0.618034) % 1.0
        j = (i * 0.414214 + 0.3) % 1.0
        x = (k + pos * (0.004 + 0.006 * j)) % 1.0
        y = (j * 0.9 + 0.02 * math.sin(pos * (0.3 + 0.2 * k) + i)) % 1.0
        out.append((x, y, 0.4 + 0.6 * ((i * 0.7548) % 1.0)))
    return out

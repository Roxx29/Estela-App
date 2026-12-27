"""Nueva York: palabras en blanco y negro que se enganchan unas a otras como un crucigrama (sin Qt).

Cada palabra cantada se pega a la anterior a la derecha, debajo o en vertical. Al acabar la línea,
zoom a la última palabra, que es la primera del bloque siguiente. Todo sale de la posición de la
canción: pausa y saltos dan siempre el mismo plano. Las medidas van en "unidades" (alto de letra).
"""
import bisect
import colorsys
import math
import random

BGS = ("asphalt", "cover", "city")
BG_NAMES = {"asphalt": "Asfalto", "cover": "Portada en blanco y negro", "city": "Ciudad"}
GREYS = (255, 138, 92, 58)  # la que suena y las anteriores, cada vez más apagadas
GAP = 0.08
MOVE, ZOOM_MIN, ZOOM_LEAD, FADE = 0.35, 0.3, 0.4, 0.15
FILL = 0.85  # una palabra sola llena el 85 % del ancho
ASPECT = 16 / 9
VERTICAL = 0.35  # probabilidad de girar una palabra que cabe en vertical
HERO = 1.8  # la última palabra de la línea, la protagonista (unas 3 veces las demás)
DIVE, DIVE_MAX = 0.35, 8.0  # entre líneas la cámara atraviesa la placa: 0,35 s hasta ×8 y sale igual
# colores de las líneas del metro de Nueva York: el acento es el más parecido a la portada
MTA = ((238, 53, 46), (255, 99, 25), (252, 204, 10), (0, 147, 60), (0, 57, 166), (185, 51, 173), (108, 190, 69))


def next_bg(b):
    return BGS[(BGS.index(b) + 1) % len(BGS)] if b in BGS else BGS[0]


def size(letters, dur):
    """Alto de una palabra en tres escalones, como un cartel: las cortas (me, por, la) pequeñas y finas,
    el resto medianas según lo que duran; la protagonista (la última) se multiplica después."""
    return 0.45 if letters <= 3 else min(1.25, 0.85 + 0.25 * min(dur, 1.5))


def paren(word):
    """Coro entre paréntesis: «(oh)», «(yeah»…"""
    return word.startswith("(") or word.endswith(")")


def hero(flags):
    """Índice de la protagonista (recibe el zoom final y abre el bloque siguiente): la última que no es coro
    entre paréntesis, sin contar la 0 (la que llega de la línea anterior); si todas lo son, la última."""
    return next((i for i in range(len(flags) - 1, 0, -1) if not flags[i]), len(flags) - 1)


def _free(r, rects):
    x, y, w, h = r[:4]
    return all(x + w + GAP <= a or a + c + GAP <= x or y + h + GAP <= b or b + d + GAP <= y
               for a, b, c, d, _ in rects)


def _shape(rects):
    """Lo lejos que queda el bloque de 16:9 (en escala logarítmica)."""
    w = max(r[0] + r[2] for r in rects) - min(r[0] for r in rects)
    h = max(r[1] + r[3] for r in rects) - min(r[1] for r in rects)
    return abs(math.log(w / h / ASPECT))


def place(words, seed, first=None):
    """[(x, y, ancho, alto, vertical)] para words = [(ancho/alto, duración, letras[, entre paréntesis])], sin solapes.

    first: alto fijo de la palabra 0 (la que llega de la línea anterior). La última es 1,4 veces mayor
    y nunca vertical (es la que recibe el zoom).
    """
    rnd = random.Random(seed)
    rects, n = [], len(words)
    top = hero([len(x) > 3 and x[3] for x in words])
    for i, word in enumerate(words):
        asp, dur, letters = word[:3]
        paren = len(word) > 3 and word[3]  # coro entre paréntesis: como mucho 0,6 de una normal y nunca protagonista
        s = first if i == 0 and first else size(letters, dur) * (0.6 if paren else HERO if i == top and i else 1.0)
        if i == 0:
            rects.append((0.0, 0.0, asp * s, s, False))
            continue
        spot = None
        for j in range(len(rects) - 1, -1, -1):  # pegada a la anterior; si no cabe, a las de antes
            px, py, pw, ph, pv = rects[j]
            opts = [(px + pw + GAP, py + ph - s, asp * s, s, False), (px, py + ph + GAP, asp * s, s, False)]
            if letters >= 4 and i != top and i < n - 1 and not pv:
                opts.append((px, py + ph + GAP, s, asp * s, True))  # vertical, leyendo hacia arriba
            rnd.shuffle(opts)  # entre las libres, la que deja el bloque más apaisado (como la pantalla)
            free = [r for r in opts if _free(r, rects)]
            vert = [r for r in free if r[4]]
            # a veces una vertical, como "GUSTAR" en la referencia; si no, la que deja el bloque más apaisado
            spot = vert[0] if vert and rnd.random() < VERTICAL else min(free, key=lambda r: _shape(rects + [r]),
                                                                       default=None)
            if spot:
                break
        if spot is None:  # debajo de todo el bloque: ahí siempre cabe
            spot = (min(r[0] for r in rects), max(r[1] + r[3] for r in rects) + GAP, asp * s, s, False)
        rects.append(spot)
    return rects


def mta(rgb):
    """Color de línea de metro más cercano en tono al de la portada (gris → amarillo, el del taxi)."""
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    if mx - mn < 0.12:
        return MTA[2]

    def hue(c):
        cr, cg, cb = (v / 255 for v in c)
        a, z = max(cr, cg, cb), min(cr, cg, cb)
        d = a - z or 1e-9
        hh = ((cg - cb) / d) % 6 if a == cr else (cb - cr) / d + 2 if a == cg else (cr - cg) / d + 4
        return hh / 6
    h0 = hue(rgb)
    return min(MTA, key=lambda c: min(abs(hue(c) - h0), 1 - abs(hue(c) - h0)))


def dive(pos, line_start, t_next):
    """Multiplicador de zoom del paso entre líneas: entra en la placa antes de t_next y sale del negro al empezar."""
    m = 1.0
    if t_next is not None:
        d = min(DIVE, 0.25 * (t_next - line_start))  # líneas cortas (rap): más corto, no brusco
        if d > 0 and t_next - d < pos <= t_next:
            m *= DIVE_MAX ** (((pos - (t_next - d)) / d) ** 3)
    d = DIVE if t_next is None else min(DIVE, 0.25 * (t_next - line_start))
    if d > 0 and line_start <= pos < line_start + d:
        m *= DIVE_MAX ** ((1 - (pos - line_start) / d) ** 3)
    return m


def frame(rects, w, h):
    """(centro x, centro y, px por unidad) que encuadra esos rectángulos en una ventana w×h."""
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
    return (x0 + x1) / 2, (y0 + y1) / 2, min(FILL * w / (x1 - x0), 0.8 * h / (y1 - y0))


def _mix(a, b, f, fs=None):
    """Mezcla de dos planos: centro en línea recta y escala en logarítmico (el zoom se siente uniforme).
    fs: avance propio de la escala (si no, el mismo f)."""
    fs = f if fs is None else fs
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * fs))


def _out_back(t, c=1.2):
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def camera(pos, starts, rects, t_next, w, h, top=None):
    """(cx, cy, escala, opacidad de las demás) en `pos`; starts: inicio de cada palabra (la 0, la que llega).
    top: la protagonista, destino del zoom final (por defecto, la última)."""
    top = len(rects) - 1 if top is None else top
    k = max(0, min(len(rects) - 1, bisect.bisect_right(starts, pos) - 1))
    cam = frame(rects[:1], w, h)
    for j in range(1, k + 1):  # cada palabra mueve la cámara desde donde estaba (aunque no hubiera llegado)
        t = min(1.0, max(0.0, (min(pos, starts[j + 1] if j < k else pos) - starts[j]) / MOVE))
        cam = _mix(cam, frame(rects[:j + 1], w, h), 1 - (1 - t) ** 3, _out_back(t))  # la escala se asienta pasándose un poco
    others = 1.0
    if t_next is not None and k == len(rects) - 1 and len(rects) > 1:
        # siempre hay zoom, aunque la última palabra llegue justo antes de la línea siguiente (rap)
        z0 = max(starts[-1], min(max(starts[-1] + ZOOM_MIN, t_next - ZOOM_LEAD), t_next - 0.08))
        if pos >= z0 and t_next > z0:
            f = min(1.0, (pos - z0) / (t_next - z0))
            cam = _mix(cam, frame(rects[top:top + 1], w, h), 4 * f ** 3 if f < 0.5 else 1 - (-2 * f + 2) ** 3 / 2)
            others = min(1.0, max(0.0, (t_next - pos) / FADE))
    return cam[0], cam[1], cam[2], others


# --- graffiti nocturno (nyc_view): color, cruce entre bloques y momento firma; todo función de pos o dt ---
FALLBACK = (255, 90, 60)  # rojo spray: portada gris, negra o blanca
SODIUM = (255, 179, 90)  # ventanas y niebla: siempre sodio, aunque la portada sea verde
TAIL, GAP_LONG = 1.8, 12.0  # instrumental largo o última línea: el bloque se apaga en 1,8 s
LINK_GAP = 1.0  # tras un hueco de más de 1 s la línea entra sin enlace


def tone(rgb):
    """Acento del spray (contorno, chorretones, nube): L 0,55-0,65 y S ≥ 0,6. Amarillos giran a naranja y
    verde-amarillos a esmeralda (oscurecerlos da oliva); portada sin color: rojo spray."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in FALLBACK))
    deg = h * 360
    if 40 <= deg < 70:
        deg -= 15
    elif 70 <= deg < 100:
        deg += 25
    lo = 0.58 if l < 0.35 else 0.55  # portada oscura: contorno con L ≥ 0,58
    r, g, b = colorsys.hls_to_rgb((deg % 360) / 360, min(0.65, max(lo, l)), 0.85 if s > 0.85 else max(0.7, s))
    return round(r * 255), round(g * 255), round(b * 255)


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def block_alpha(pos, line_start, end, t_next, gap_before=False):
    """Opacidad del bloque entero (la protagonista incluida): entra en 0,2 s tras un instrumental largo y se
    apaga en TAIL s después de la última línea o antes de un instrumental de ≥ 12 s."""
    a = 1.0
    if gap_before:
        a = 1 - (1 - max(0.0, min(1.0, (pos - line_start) / 0.2))) ** 5
    if t_next is None or t_next - end >= GAP_LONG:
        a *= 1 - _smooth((pos - end - 1.0) / TAIL)
    return a


def gather(dt):
    """Luz de las ventanas en el drop: recogida (al 40 % en 0,12 s) y vuelta en 0,15 s."""
    if dt < 0 or dt >= 0.27:
        return 1.0
    return 1 - 0.6 * (_smooth(dt / 0.12) if dt < 0.12 else 1 - _smooth((dt - 0.12) / 0.15))


def spray(dt):
    """Nube de spray tras la palabra: (apertura 0..1, opacidad 0..1); estalla a los 0,12 s y se posa en 1,4 s."""
    if dt < 0.12 or dt >= 1.6:
        return 0.0, 0.0
    t = dt - 0.12
    return 1 - (1 - min(1.0, t / 0.3)) ** 5, min(1.0, t / 0.05) * (1 - _smooth((t - 0.3) / 1.1))


def drip(dt, i):
    """Largo 0..1 del chorretón i (cinco, escalonados 45 ms): bajan con out_cubic en 1,1 s y se quedan."""
    t = (dt - 0.12 - 0.045 * i) / 1.1
    return 0.0 if t <= 0 else 1 - (1 - min(1.0, t)) ** 3


def drip_alpha(dt):
    """Los chorretones se secan (se apagan) entre 2,2 y 3 s."""
    return 0.0 if dt < 0.12 else 1 - _smooth((dt - 2.2) / 0.8)


def wave(dt, speed=2500.0):
    """Radio (px) de la ola de ventanas que se encienden desde el centro: empieza a los 0,40 s (0,4 ms por px)."""
    return max(0.0, (dt - 0.40) * speed)


def hold(dt):
    """Las ventanas encendidas por el drop se quedan al 35 % y vuelven a la estrofa entre 2,6 y 3,6 s."""
    return 0.0 if dt < 0.40 else 1 - _smooth((dt - 2.6) / 1.0)



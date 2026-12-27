"""Origami: cada palabra es una tarjeta de papel que se despliega; la línea que se va se pliega y suelta grullas (sin Qt).

Escena: hoja con pliegues (lejos), bandada de grullas en dos alturas (medio y cerca) y tiras de papel que caen
girando (delante). En el estribillo la bandada se dobla y entra el segundo color; en el final las grullas se
alejan y empequeñecen. Momento firma del drop: «pliegue en ola + bandada»: las grullas se recogen al centro,
las facetas del fondo se voltean en una ola diagonal enseñando el dorso de color y la bandada sale en V.

Todo lo de la letra sale de la posición de la canción; la bandada avanza con una fase acumulada por posición
(pausa = escena quieta). Golpe y drop salen de su instante y se apagan solos. Medidas en "px" = cuerpo de letra.
"""
import colorsys
import math

from . import arc, color
from .effects import clamp, jit, out_back, out_cubic, out_quint, smooth, stagger

NIGHT, COLD = (12, 9, 18), (5, 12, 14)  # fondo base; oscuro frío para verdes y amarillos (sin oliva)
CREAM = (242, 235, 222)  # papel crema de las tarjetas cantadas
CORAL = (232, 93, 117)  # #E85D75: tono propio si la portada es gris, negra o blanca
INKS = ((14, 11, 16), (255, 255, 255))

SIZE, MIN_SIZE, CENTER = 0.105, 0.05, 0.56  # letra (·alto) y centro vertical del bloque (·alto)
FIT = 0.84  # ancho útil de la línea (·ancho libre)
UNFOLD = 0.26  # despliegue de cada tarjeta (bisagra)
SPAN = 0.24  # escalonado de toda la línea como mucho (≤ 0,30 s con el despliegue de la primera)
TEXT_AT = 0.6  # la letra se pinta desde que la tarjeta llega al 60 % del pliegue; por debajo no se pinta nada
PRE = 0.12  # anticipación antes de sonar
WIPE, LIFT, COOL = 0.11, 0.22, 0.25  # cara de color, levantado y enfriado a cantada
FLOCK, FLOCK_LIGHT = 12, 4  # grullas en la estrofa (el estribillo dobla con una capa lejana)
STRIPS, STRIPS_LIGHT = 5, 2  # papelitos plegados delante (el estribillo añade 4)
VEE, VEE_LIGHT = 11, 5  # grullas de la V del drop
GATHER, IMPACT, DROP_END = 0.12, 0.40, 1.7  # fases del drop (s)
FLIP_MS, FLIP_DUR = 0.0004, 0.5  # ola de facetas: retraso por px de diagonal y vuelta de cada faceta


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb, second=None):
    """(acento, segunda voz): L 0,52-0,65 y S ≥ 0,6. Amarillo gira hacia naranja y verde-amarillo hacia esmeralda."""
    out = []
    for c in (rgb, second or rgb):
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
        if s < 0.18 or not 0.04 < l < 0.97:
            h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in CORAL))
        deg = h * 360
        if 40 <= deg < 70:
            deg -= 15
        elif 70 <= deg < 100:
            deg += 25
        lo = 0.56  # verdes con L ≥ 0,55; carátulas oscuras sin acento apagado
        out.append(_rgb(deg / 360, min(0.65, max(lo, l)), min(0.85, max(0.6, s))))
    h = colorsys.rgb_to_hls(*(v / 255 for v in out[0]))[0]
    h2 = colorsys.rgb_to_hls(*(v / 255 for v in out[1]))[0]
    if min(abs(h - h2), 1 - abs(h - h2)) < 40 / 360:  # sin segunda voz distinta: complementario girado
        s = colorsys.rgb_to_hls(*(v / 255 for v in out[0]))[2]
        out[1] = _rgb(h + 0.42, 0.62, s)
    return out[0], out[1]


def _dark(acc):
    """Oscuro de las superficies grandes: frío para matices 40°-160° (evita el oliva), noche para el resto."""
    deg = colorsys.rgb_to_hls(*(v / 255 for v in acc))[0] * 360
    return COLD if 40 <= deg < 160 else NIGHT


def palette(acc, second):
    """Papel de cada cosa. Las superficies grandes solo llevan un 12-18 % del acento (nunca se tiñe todo)."""
    dark = _dark(acc)
    return {
        "bg": color.mix(dark, acc, 0.12),
        "back": color.mix(dark, acc, 0.50),  # dorso de color de las facetas (se ve en la ola del drop)
        "pending": color.mix(color.mix(dark, (60, 58, 66), 0.6), acc, 0.18),
        "sung": color.mix(CREAM, acc, 0.10),
        "v1": acc, "v2": second, "v1000": color.mix(acc, second, 0.5),
    }


def ink(face):
    """Tinta (casi negra o blanca) con más contraste sobre el papel `face`."""
    return max(INKS, key=lambda c: color.contrast(c, face))


# --- línea ---

def split(widths, space, maxw):
    """Filas (2 como mucho): corte en el hueco más cercano al 55 % del ancho, con 2 palabras al menos en la última.

    None si no cabe así (la vista baja la letra y lo vuelve a intentar).
    """
    n = len(widths)
    total = sum(widths) + space * max(0, n - 1)
    if total <= maxw:
        return [list(range(n))]
    best = None
    for b in range(1, n):
        if n >= 3 and n - b < 2:
            continue
        a = sum(widths[:b]) + space * (b - 1)
        c = total - a - space
        if a <= maxw and c <= maxw:
            d = abs(a + space / 2 - 0.55 * total)
            if best is None or d < best[0]:
                best = (d, b)
    return None if best is None else [list(range(best[1])), list(range(best[1], n))]


def cross(times, ends, pos):
    """(vieja, alfa, nueva, alfa) con el cruce común (arc); índices sobre las líneas con palabras, −1 = ninguna.

    La última se queda y se funde en 1,8 s, empezando 1 s después de acabar.
    """
    if not times:
        return -1, 0.0, -1, 0.0
    o, n = arc.pair(times, ends, pos)
    if n < 0:
        return -1, 0.0, -1, 0.0
    a_old, a_new = arc.crossfade(pos, ends[o], times[n]) if o >= 0 else (0.0, 1.0)
    if n == len(times) - 1:
        a_new *= 1 - smooth((pos - ends[n] - 1.0) / 1.8)
    return o, a_old, n, a_new


def delay(k, n):
    """Retraso del despliegue de la tarjeta k de n: ola de huecos que se acortan (60-90 ms entre las primeras)."""
    return stagger(k, n, min(SPAN, 0.085 * max(0, n - 1)))


def hinge(age):
    """Alto relativo de la tarjeta al desplegarse como una bisagra: 0,6 → 1 con pasada del 4 %; None si aún no."""
    if age < 0:
        return None
    return 0.6 + 0.4 * out_back(age / UNFOLD, 1.0)


def anticipate(tw):
    """Antes de sonar (tw en −0,12..0): (bajada en em, escala). Primero baja y encoge; luego sube y crece."""
    if not -PRE <= tw < 0:
        return 0.0, 1.0
    k = smooth((tw + PRE) / PRE)
    return 0.05 * k, 1.0 - 0.03 * k


def activate(tw, dur):
    """(cara de color 0..1 que se despliega desde la esquina, levantado 0..~1,04, enfriado a cantada 0..1)."""
    if tw < 0:
        return 0.0, 0.0, 0.0
    wipe = out_quint(tw / WIPE)
    up = out_back(tw / LIFT, 1.0) * (1 - smooth((tw - dur) / COOL))
    return wipe, up, smooth((tw - dur) / COOL)


def fold_out(a):
    """Salida (alfa de la línea vieja 1 → 0): alto relativo de la tarjeta que se pliega hacia arriba (1 → 0,6)."""
    k = 1 - math.sqrt(clamp(a))
    return 1 - (1 - TEXT_AT) * out_quint(k)


def released(a):
    """0..1: cuánto se ha plegado ya la tarjeta vieja (la grulla sale de ella a partir de 0,35)."""
    return clamp((1 - math.sqrt(clamp(a)) - 0.35) / 0.65)


def leave_fly(age):
    """Vuelo 0..1 de la grulla que suelta una tarjeta vieja (0,8 s); None fuera."""
    return age / 0.8 if 0 <= age < 0.8 else None


def arc_path(fly, i, side):
    """Vuelo en arco: (dx, dy en fracción del alto, escala, giro en grados). side: -1 izquierda, 1 derecha."""
    spread = 0.75 + 0.25 * jit(i, 3)
    x = side * 0.55 * fly ** 1.3 * spread
    y = -0.55 * out_cubic(fly) * spread + 0.12 * fly * fly
    return x, y, 1.0 - 0.4 * fly, side * (-24 + 34 * fly)


# --- grullas ---

FRAMES, F_LO, F_HI = 12, -0.6, 1.25  # aleteos horneados


def flap(t, i):
    """Posición de las alas (-0.45 abajo .. 1 arriba)."""
    return 0.27 + 0.73 * math.sin(2 * math.pi * t + 1.9 * i)


def frame(f):
    """Índice del aleteo horneado más cercano a f."""
    return round((clamp((f - F_LO) / (F_HI - F_LO))) * (FRAMES - 1))


def crane(f):
    """Grulla mirando a la derecha, ~2 de envergadura: [(tono -1..1, puntos)] de atrás adelante. f: aleteo."""
    return [
        (-0.45, ((-0.22, 0.0), (-0.42, -0.92 * f - 0.05), (0.22, 0.0))),  # ala del fondo
        (-0.15, ((-0.18, 0.04), (-1.05, -0.45), (-0.02, 0.17))),  # cola
        (0.05, ((0.14, 0.03), (0.78, -0.52), (0.36, 0.13))),  # cuello
        (0.30, ((0.78, -0.52), (1.10, -0.34), (0.70, -0.38))),  # cabeza
        (-0.25, ((-0.38, 0.02), (0.0, 0.30), (0.38, 0.02))),  # vientre
        (0.12, ((-0.38, 0.02), (0.0, -0.10), (0.38, 0.02))),  # lomo
        (0.45, ((-0.28, 0.03), (0.04, -1.0 * f), (0.30, 0.03))),  # ala de delante
    ]


def flock(i, phase, layer):
    """Grulla i de la bandada (layer 0 cerca, 1 lejos): (x ·ancho, y ·alto, tamaño ·alto, sentido).

    Cruza la pantalla por encima de la letra y vuelve a entrar; la capa lejana va a ×0,5 y es más pequeña.
    """
    side = 1 if (i + layer) % 2 else -1
    sp = (0.010 + 0.014 * jit(i, 1)) * (0.5 if layer else 1.0)
    u = (jit(i, 2 + layer) + phase * sp) % 1.0
    x = -0.08 + 1.16 * u if side > 0 else 1.08 - 1.16 * u
    band = 0.30 if layer else 0.34
    y = 0.05 + band * jit(i, 5 + layer) + 0.02 * math.sin(2 * math.pi * (0.11 * phase + jit(i, 7)))
    size = (0.016 + 0.012 * jit(i, 9)) if layer else (0.030 + 0.026 * jit(i, 9))
    return x, y, size, side


def flock_count(lift, chorus, outro, light):
    """(cerca, lejos): 12 en la estrofa; el estribillo suma 12 lejanas; el final deja un 30 %."""
    if light:
        return round(FLOCK_LIGHT * (1 - 0.6 * outro)), 0
    near = round(FLOCK * (0.75 + 0.25 * lift) * (1 - 0.7 * outro))
    return near, round(FLOCK * chorus * (1 - 0.7 * outro))


def gather(dt):
    """Recogida del drop: cuánto se acerca la bandada al centro (0..0,35) y cuánto se apaga (para dejar la V)."""
    if not 0 <= dt < DROP_END:
        return 0.0, 1.0
    pull = 0.35 * smooth(dt / GATHER) * (1 - smooth((dt - GATHER) / 0.5))
    hide = 0.8 * smooth((dt - 0.08) / 0.12) * (1 - smooth((dt - 1.0) / 0.7))
    return pull, 1 - hide


def flip(dt, d):
    """Escala x (1 → −1 → 1) de una faceta a d px de la esquina de abajo a la izquierda; negativa = dorso."""
    u = (dt - GATHER - FLIP_MS * d) / FLIP_DUR
    if not 0 < u < 1:
        return 1.0
    return math.cos(2 * math.pi * smooth(u))


def vee(dt, i, n):
    """Grulla i de la V del drop: (x, y en fracción de (ancho libre, alto), escala, alfa) o None.

    Sale del centro en el impacto, abre la formación hacia arriba a la derecha y se aleja y dispersa en la cola.
    """
    t = dt - GATHER
    if t < 0 or dt >= DROP_END:
        return None
    rank, side = (i + 1) // 2, (1 if i % 2 else -1)
    form = 0.3 + 0.7 * out_quint(t / 0.3)  # la V se abre (nada nace de cero)
    go = (t / (DROP_END - GATHER)) ** 1.6
    cx, cy = 0.32 + 0.9 * go, 0.86 - 1.05 * go  # de debajo de la letra hacia arriba a la derecha
    ux, uy = 0.79, -0.61  # dirección de vuelo (arriba a la derecha)
    back, lat = 0.055 * rank * form, 0.05 * rank * side * form
    spread = smooth((t - 0.5) / 1.0)
    x = cx - ux * back - uy * lat + 0.08 * spread * (jit(i, 11) - 0.5)
    y = cy - uy * back + ux * lat + 0.10 * spread * (jit(i, 13) - 0.5)
    scale = (0.6 + 0.4 * out_cubic(t / 0.25)) * (1 - 0.45 * go) * (1.15 if i == 0 else 1.0)
    alpha = min(1.0, t / 0.06) * (1 - smooth((dt - DROP_END + 0.35) / 0.35))
    return x, y, scale, alpha


def strip(k, phase):
    """Papelito k que cae girando: (x 0..1, y 0..1, giro en grados, ancho aparente -1..1)."""
    x = 0.04 + 0.92 * jit(k, 1)
    y = (phase * (0.045 + 0.03 * jit(k, 2)) + jit(k, 3)) % 1.3 - 0.15
    x += 0.03 * math.sin(phase * 0.9 + 6 * jit(k, 4))
    return x, y, 35 * math.sin(phase * 0.6 + k) + 20, math.cos(phase * (1.6 + jit(k, 5)) + k)

"""Plano: lógica sin Qt (tiempos del dibujo de cada palabra, contorno, cruce con goma, extrusión del drop y escena).

Todo lo de la letra sale de la posición de la canción: pausa y saltos sin tirones.
"""
import colorsys
import math

from . import arc
from .effects import bump, clamp, in_out, out_cubic, out_quint, smooth, stagger

BG = (14, 42, 71)  # azul de plano #0E2A47
INK = (232, 241, 250)  # tiza blanca #E8F1FA
RESERVE = (255, 94, 58)  # #FF5E3A: cotas con carátulas grises, negras o blancas
FINE, BOLD = 8, 40  # cuadrícula: finas cada 8 px, gruesas cada 40 px
FINE_A, BOLD_A = 0.08, 0.16

SIZE, SIZE_MIN = 0.108, 0.045  # alto de la letra (fracción del alto de ventana)
LINE_H = 1.3  # alto de fila en tamaños de letra (la cota de la 2.ª fila va debajo)
TEXT_Y = 0.41  # centro vertical de la letra
SUNG = 0.6  # opacidad de las cantadas
GHOST_FILL, GHOST_HATCH = 0.45, 0.20  # pendientes: relleno sólido al 45 % y rayado al 20 % encima
ANTIC = 0.12  # s: las marcas de registro de la palabra aparecen antes de que suene
ENTER, ENTER_SPAN = 0.22, 0.24
PEEK = 0.4  # tope de la nueva mientras la goma aún no ha acabado con la vieja  # entrada de cada pendiente y escalonado de la línea

SCAN = 0.30  # drop: la línea de luz recorre la cuadrícula
EX_IN, EX_HOLD, EX_OUT, COTA_TAIL = 0.12, 0.55, 1.45, 0.4  # extrusión: sube, se sostiene, vuelve; las cotas, después
DEPTH = 0.40  # profundidad de la extrusión (·tamaño de letra)
COTA_EVERY = 4.0  # s: una cota nueva se dibuja sola sobre el plano del fondo


def tone(rgb):
    """Color de las cotas: L 0,55-0,64 y S ≥ 0,62; gris/negro/blanco → #FF5E3A; verdes → esmeralda (L 0,58)."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in RESERVE))
    deg = h * 360
    if 60 <= deg <= 160:  # verde-amarillo y verde: esmeralda, nunca oliva
        deg, l = max(140.0, deg), 0.58
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(deg / 360, min(0.64, max(0.55, l)),
                                                             min(0.85, max(0.62, s))))


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común; la última se funde."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) - 0.04 if new > 0 else times[new] - 0.30  # entra tras la goma
    return old, new, a_old, a_new, t_in


def wipe(a_old):
    """Frente de la goma 0..1 (izquierda → derecha) a partir del alfa de la vieja: acaba justo cuando la nueva
    empieza a verse (arc.SHOW), así nunca hay dos líneas legibles a la vez."""
    return min(1.0, (1 - math.sqrt(clamp(a_old))) / arc.SHOW)


def shown(times, ends, pos):
    """(alfa de lo que queda de la vieja, alfa de la nueva) tal como se ven con la goma (para el test de cruce)."""
    old, new, a_old, a_new, _ = lines_at(times, ends, pos)
    if old < 0 or a_old <= 0.004:
        return 0.0, a_new
    k = wipe(a_old)
    return (SUNG if k < 1 else 0.0), peek(a_new, k)


def peek(a_new, k):
    """Alfa de la nueva mientras barre la goma: asoma a su izquierda (≤ 0,4) hasta que la vieja se ha ido."""
    return max(a_new, PEEK * k) if k < 1 else a_new


def enter(i, n, age):
    """(alfa, bajada en em) de la pendiente i de n a los `age` s de la entrada: ola escalonada desde abajo."""
    u = out_quint((age - stagger(i, n, ENTER_SPAN)) / ENTER)
    return u, 0.25 * (1 - u)


def antic(tw):
    """Marcas de registro 0..1 en las esquinas justo antes de sonar (tw ∈ [−0,12, 0)); 1 mientras suena."""
    if tw >= 0:
        return 1.0
    return smooth((tw + ANTIC) / ANTIC)


def stages(tw, dur, light=False):
    """(caja, cota, relleno) 0..1 de la palabra que suena desde hace tw s: contorno → cota → relleno."""
    if tw < 0:
        return 0.0, 0.0, 0.0
    if light:
        return 1.0, 1.0, 1.0
    span = min(0.30, max(0.12, 0.8 * dur))  # palabras cortas: el dibujo se comprime

    def part(a, b):
        return out_cubic((tw / span - a) / (b - a))
    return part(0.0, 0.40), part(0.25, 0.70), part(0.55, 1.0)


def perimeter(x, y, w, h, u):
    """Puntos del contorno de la caja (desde arriba-izquierda, en el sentido del reloj) hasta la fracción u."""
    u = clamp(u)
    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    left, pts = u * 2 * (w + h), [corners[0]]
    for (ax, ay), (bx, by) in zip(corners, corners[1:]):
        side = abs(bx - ax) + abs(by - ay)
        if left >= side:
            pts.append((bx, by))
            left -= side
            continue
        if left > 0 and side:
            f = left / side
            pts.append((ax + (bx - ax) * f, ay + (by - ay) * f))
        break
    return pts


def settle(after):
    """Opacidad extra (0..1) del relleno y de la cota justo al acabar la palabra: se posa en 0,25 s."""
    return 1 - smooth(after / 0.25) if after >= 0 else 1.0


def scan(age):
    """Altura 0..1 de la línea de luz que recorre la cuadrícula al empezar el drop; None fuera."""
    if not 0 <= age < SCAN:
        return None
    return in_out(age / SCAN)


def gather(age):
    """Recogida del drop (0..1): la escena se apaga un poco en los primeros 0,12 s."""
    return bump(age / EX_IN) if 0 <= age < EX_IN else 0.0


def extrude(age):
    """(profundidad 0..1, opacidad 0..1 de las cotas de profundidad) del momento firma del drop."""
    if age < EX_IN:
        return 0.0, 0.0
    if age < EX_HOLD:
        e = out_quint((age - EX_IN) / (EX_HOLD - EX_IN - 0.1))
    else:
        e = 1 - in_out((age - EX_HOLD) / (EX_OUT - EX_HOLD))
    c = out_cubic((age - EX_IN) / 0.2) * (1 - smooth((age - EX_OUT) / COTA_TAIL))
    return e, c


def construct(age):
    """Opacidad de las líneas de construcción a toda pantalla que salen de las cajas en el impacto."""
    if not EX_IN <= age < 0.7:
        return 0.0
    return 1 - smooth((age - EX_IN) / (0.7 - EX_IN))


def auto_cota(pos):
    """(cuál, crecimiento 0..1, opacidad 0..1) de la cota que se dibuja sola en el fondo cada 4 s."""
    k, u = divmod(max(0.0, pos), COTA_EVERY)
    return int(k), out_cubic(u / 0.9), 1 - smooth((u - 3.0) / 0.9)


def block(avail, h):
    """(x, y, ancho, alto) del cajetín, abajo a la derecha dentro de la zona libre."""
    m = margin(h)
    bw, bh = min(0.36 * avail, 0.62 * h), 0.14 * h
    return avail - m - bw, h - m - bh, bw, bh


def margin(h):
    """Margen del marco del plano."""
    return round(0.045 * h)


def reveal(progress):
    """Parte dibujada (0..1, de izquierda a derecha) del plano grande del fondo: crece con la canción."""
    return 0.25 + 0.75 * clamp(progress)


def reframe(age):
    """Zoom extra al cambiar de línea: el plano se reencuadra (1 → 1,02 → 1 en 0,4 s)."""
    if not 0 <= age < 0.4:
        return 1.0
    u = age / 0.4
    return 1.0 + 0.02 * 4 * u * (1 - u)


def lamp(pos):
    """Centro (x, y en fracción) del cono de la lámpara: oscila despacio sobre el papel (en pausa quieto)."""
    return 0.62 + 0.10 * math.sin(0.11 * pos), 0.30 + 0.05 * math.sin(0.07 * pos + 1.0)


def pencil(pos):
    """Sombra del lápiz en la esquina de abajo a la izquierda: (x, y en fracción, giro en grados)."""
    return 0.12 + 0.05 * math.sin(0.23 * pos), 0.80 + 0.03 * math.sin(0.31 * pos + 0.5), -32 + 6 * math.sin(0.19 * pos)

"""Cubos: cada palabra es un bloque que rueda al cantarse, sobre un suelo isométrico que ondea (lógica, sin Qt).

Lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). El cambio de línea usa el cruce
común de arc. Momento firma del drop: «line clear», una franja del suelo se ilumina, se vacía y entra otra.
"""
import colorsys

from . import arc
from .effects import clamp, jit, out_back, out_quint, smooth, spring, stagger

SIZE, SIZE_MIN = 0.108, 0.056  # cuerpo de letra (·alto)
LH = 1.72  # interlineado de las filas de bloques (·cuerpo): el bloque mide 1,34 y rueda
ROLL = 0.32  # la palabra rueda 90° al cantarse
ANTIC = 0.10  # anticipación: el bloque se agacha antes de rodar
COOL = 0.20  # la cantada se enfría
ENTER, SPAN = 0.18, 0.12  # caída de cada bloque y escalonado de la línea (≤ 0,30 s en total)
DROP_IN = 0.35  # los bloques caen desde 0,35 em
BEAT = 0.55  # ola del golpe
RING = 1.2  # estribillo: una ola continua desde el centro cada 1,2 s
IDLE = 2.0  # instrumental: una ola lenta cada 2 s (velocidad ×0,6)
CLEAR = 1.6  # duración del line clear
FALL = 0.055  # caída de los cubos que se borran (·alto ≈ 40 px a 720)
COLD = (5, 12, 14)  # oscuro frío para verdes y amarillos (sin oliva)
NIGHT = (9, 8, 18)


def tones(rgb):
    """(color de la voz principal, color de la v2). Portada gris, negra o blanca: turquesa #4FD1C5."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 175 / 360, 0.60
    s = min(0.85, max(0.80 if 25 <= h * 360 < 70 else 0.60, s))  # dorados y no caqui
    return tuple(tuple(round(c * 255) for c in colorsys.hls_to_rgb(hh % 1.0, 0.60, s)) for hh in (h, h + 0.42))


def ground(rgb):
    """(oscuro de base, tinte de las superficies grandes): amarillos giran a naranja y verde-amarillos a esmeralda,
    y amarillos verdosos a esmeralda; se mezclan con un oscuro frío. Así el suelo nunca sale caqui ni oliva."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    deg = h * 360
    if 30 <= deg < 55:  # amarillo → naranja vivo (apagado sería marrón caqui)
        deg, s = deg - 15, max(s, 0.85)
    elif 55 <= deg < 100:
        deg = 140
    tint = tuple(round(c * 255) for c in colorsys.hls_to_rgb(deg / 360 % 1.0, l, s))
    return (COLD if 40 <= deg < 175 else NIGHT), tint


def roll(tw):
    """Ángulo en grados (0 = cara pendiente, 90 = cara cantada; se pasa un 10 % y vuelve)."""
    return 90 * out_back(tw / ROLL, 1.7) if tw > 0 else 0.0


def anticip(tw):
    """0..1: el bloque se agacha en los ANTIC s antes de sonar (0 fuera de esa ventana)."""
    return smooth((tw + ANTIC) / ANTIC) if -ANTIC <= tw < 0 else 0.0


def cooled(tw, dur):
    """0 = sonando, 1 = ya cantada."""
    return smooth((tw - dur) / COOL)


def enter(age, i, n):
    """0→1: los bloques de la línea nueva caen uno tras otro, con huecos que se acortan."""
    return clamp((age - stagger(i, n, SPAN)) / ENTER)


def land(u):
    """Altura en cuerpos (negativo = arriba) al avance u de la entrada: cae desde DROP_IN y rebota ~3 px."""
    return -DROP_IN * (1 - out_back(u, 1.4)) if u < 1 else 0.0


def leave(a_old):
    """Progreso 0..1 de la salida a partir del alfa de cruce de la vieja ((1 − k)² en arc.crossfade)."""
    return 1 - max(0.0, a_old) ** 0.5


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común; la última línea se queda
    y se funde en 1,8 s. Índices −1 = ninguna."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) + 0.06 if new > 0 else times[new] - 0.30
    return old, new, a_old, a_new, t_in


def wave(dist, age):
    """Altura 0..1 de un cubo a `dist` (0..1) del centro, `age` s después del golpe."""
    if not 0 <= age < BEAT:
        return 0.0
    u = (dist - 1.25 * age / BEAT) / 0.16
    return max(0.0, 1 - u * u) * (1 - age / BEAT)


def ring(pos, chorus, gap=False):
    """Edad de la ola continua (estribillo, o lenta en un instrumental) o None si no toca."""
    if gap:
        age = (pos % IDLE) * 0.6
        return age if age < BEAT else None
    if chorus <= 0.05:
        return None
    age = pos % RING
    return age if age < BEAT else None


# --- momento firma: line clear (por reloj del drop) ---

def clear(age, d):
    """Estado de un cubo de la franja a distancia d (0 centro .. 1 borde): (caída en FALL, alfa, blanco) o None.

    0-0,12 s: la franja se ilumina (blanco 0,4). 0,12-0,40 s: los cubos caen y se borran del centro hacia fuera.
    0,62-1,6 s: entra una franja nueva desde abajo con muelle (z = 0,6).
    """
    if not 0 <= age < CLEAR:
        return None
    if age < 0.12:
        return 0.0, 1.0, 0.4 * smooth(age / 0.12)
    start = 0.12 + 0.16 * d
    if age < start:
        return 0.0, 1.0, 0.4 + 0.3 * smooth((age - 0.12) / 0.06)
    u = (age - start) / 0.12
    if u < 1:
        return u * u, 1 - u, 0.7
    v = age - 0.62 - 0.12 * d
    if v <= 0:
        return 0.0, 0.0, 0.0
    return 1.6 * (1 - spring(v, 0.5, 0.6)), smooth(v / 0.18), 0.35 * (1 - smooth(v / 0.5))


def pit(age):
    """0..1: la franja vacía se ve como un hueco oscuro hasta que entra la nueva."""
    if not 0.14 <= age < 1.2:
        return 0.0
    return smooth((age - 0.14) / 0.2) * (1 - smooth((age - 0.62) / 0.45))


def sweep(age):
    """(medio ancho 0..1, alfa) del barrido blanco de 6 px que recorre la franja; None fuera."""
    if not 0.12 <= age < 1.0:
        return None
    return out_quint((age - 0.12) / 0.22), 1 - smooth((age - 0.55) / 0.45)


def flash(age):
    """Fogonazo del impacto: 0,16 durante 2 fotogramas (≤ 0,18, fotosensibilidad)."""
    return 0.16 if 0.12 <= age < 0.152 else 0.0


def gather(age):
    """Recogida antes del impacto (0..1): la escena se apaga un 15 % y la cámara se aleja un poco."""
    if not 0 <= age < 0.25:
        return 0.0
    return smooth(age / 0.12) if age < 0.12 else 1 - smooth((age - 0.12) / 0.13)


def shard(k, age):
    """Esquirla k del borrado: (dx, dy en ·alto, alfa) o None. Saltan hacia arriba y caen con gravedad."""
    t = age - 0.14 - 0.14 * jit(k, 3)
    if not 0 <= t < 0.9:
        return None
    vx = (jit(k) - 0.5) * 0.30
    vy = -0.16 - 0.14 * jit(k, 1)
    return vx * t, vy * t + 0.42 * t * t, 1 - smooth((t - 0.45) / 0.45)


def debris(k, pos, lift, drop):
    """Cubo suelto k de primer plano: (x 0..1, y 0..1, tamaño ·alto) o None si no sale con esta fuerza.

    En calma 2, en el estribillo ~8 y en el drop una lluvia de hasta 26; caen despacio por los lados.
    """
    n = round(2 + 6 * lift + 18 * drop)
    if k >= n:
        return None
    seed = jit(k)
    side = k % 2
    x = (0.015 + 0.10 * seed) if side == 0 else (0.985 - 0.10 * seed)
    if k >= 8:  # lluvia del drop: por todo el ancho
        x = (k * 0.381966 + 0.07) % 1.0
    y = (pos * (0.05 + 0.06 * seed) + (k * 0.7548777) % 1.0) % 1.25 - 0.15
    return x, y, 0.022 + 0.03 * ((k * 0.4142) % 1.0)

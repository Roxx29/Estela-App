"""Jardín nocturno: bajo cada palabra crece un tallo y se abre una flor (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones); el drop y el golpe, de su
instante. Momento firma del drop: las flores se cierran, florecen en ola desde el centro y cruza un río de pétalos.
"""
import colorsys
import math

from .effects import bump, clamp, out_back, out_cubic, out_quint, smooth, stagger

SOIL = 0.865  # donde nacen los tallos (·alto)
BASE = 0.50  # base de la última fila de letra (·alto)
SIZE, SIZE_MIN = 0.100, 0.056  # cuerpo de letra (·alto)
LH = 1.12  # interlineado (em)
FLOWER_Y = 0.115  # centro de la flor bajo la base de la letra (·alto): los tallos nunca cruzan la letra
GROW = 0.30  # el tallo crece en 300 ms
PENDING, SUNG = 0.46, 0.55
RISE = 0.20  # la que suena sube 0,2 em
ENTER = 0.22  # entrada de cada palabra de la línea
LEAVE = 0.6  # la línea vieja: pétalos al viento
DROP_LIFE = 1.8
CLOSE, WAVE = 0.12, 0.0005  # drop: las flores se cierran en 0,12 s; la ola tarda 0,5 ms por px
RIVER = 60  # pétalos del río del drop (Ligera: 18)
RESERVE = (255, 143, 177)  # carátula gris, negra o blanca: rosa jardín #FF8FB1


def jit(i, salt=0):
    """Aleatorio determinista 0..1 por índice y sal, sin correlación entre sales (effects.jit sí la tiene)."""
    v = math.sin(i * 12.9898 + salt * 78.233) * 43758.5453
    return v - math.floor(v)


def _hue(deg):
    """Matiz para pétalos: ocres y amarillos giran a naranja; los verdes, a menta (sin oliva ni verde sobre verde)."""
    deg %= 360
    if 20 <= deg < 50:
        return deg - 8
    if 50 <= deg < 70:
        return 38 + (deg - 50) * 0.5
    if 70 <= deg < 160:
        return 160 + (deg - 70) * 12 / 90
    return deg


def tones(rgb):
    """(color de los pétalos, segundo tono +40°): L 0,62-0,66, S 0,62-0,85."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    s = min(0.85, max(0.62, s))
    deg = h * 360
    out = []
    for d, light in ((_hue(deg), 0.62), (_hue(_hue(deg) + 40), 0.66)):
        out.append(tuple(round(255 * v) for v in colorsys.hls_to_rgb(d / 360, light, s)))
    return tuple(out)


def stem(tw):
    """Cuánto ha crecido el tallo (0..1) de una palabra que empezó hace tw segundos."""
    return out_cubic(tw / GROW)


def bloom(tw, dur):
    """(apertura 0..1, tamaño) de la flor: se abre al llegar el tallo; la que suena es más grande."""
    if tw < GROW * 0.6:
        return 0.0, 0.0
    a = tw - GROW * 0.6
    big = 1.0 + 0.32 * clamp(a / 0.2) * (1 - clamp((tw - max(dur, 0.55)) / 0.35))
    return clamp(a / 0.34), out_back(a / 0.34, 1.7) * big


def lead(dur):
    """Anticipación: 120 ms antes del inicio (60 ms si la palabra dura menos de 0,15 s)."""
    return 0.06 if dur < 0.15 else 0.12


def word(tw, dur):
    """(dy en em, opacidad, escala) de una palabra: antes de sonar se agacha (+0,04 em, 0,96), al sonar sube 0,2 em
    con out_quint y al acabar vuelve a la fila y se enfría a «cantada» en 0,25 s."""
    pre = lead(dur)
    if tw < -pre:
        return 0.0, PENDING, 1.0
    if tw < 0:
        k = smooth((tw + pre) / pre)
        return 0.04 * k, PENDING + (1 - PENDING) * 0.6 * k, 1 - 0.04 * k
    r = out_quint(tw / 0.22)
    c = smooth((tw - dur) / 0.25)
    a0 = PENDING + (1 - PENDING) * 0.6
    on = a0 + (1 - a0) * clamp(tw / 0.10)  # color de activa en 0,1 s
    dy = (0.04 - (0.04 + RISE) * r) * (1 - c)
    return dy, on * (1 - c) + SUNG * c, (0.96 + 0.06 * r) * (1 - c) + c


def entry(age, i, n):
    """(opacidad, dy en em) de la palabra i de n al entrar la línea: escalonado que se acorta, subiendo 0,3 em."""
    k = out_quint((age - stagger(i, n, min(0.075 * (n - 1), 0.30))) / ENTER)
    return k, 0.3 * (1 - k)


def leave(a_old):
    """dy en em de la línea vieja mientras se va (alfa del cruce común): sube 0,15 em."""
    return -0.15 * out_quint(1 - math.sqrt(max(0.0, a_old)))


def kiss(tw):
    """(avance 0..1, opacidad) del pétalo que sale de la flor hacia la palabra al cantarse, o None."""
    if not 0 <= tw < 0.5:
        return None
    u = tw / 0.5
    return out_cubic(u), bump(u) ** 0.5


def sway(now, beat_age, phase):
    """Vaivén horizontal (-1..1 aprox.): brisa suave y un balanceo pequeño con el golpe (el golpe es de la luz)."""
    breeze = 0.22 * math.sin(1.1 * now + phase) + 0.10 * math.sin(2.3 * now + 2 * phase)
    if 0 <= beat_age < 1.5:
        breeze += 0.3 * math.exp(-3.2 * beat_age) * math.sin(2 * math.pi * 1.8 * beat_age)
    return breeze


def petal(age, k, seed):
    """(dx, dy) en px de referencia, giro 0..1 y opacidad del pétalo k de una flor `age` s tras soltarse."""
    if not 0 <= age < LEAVE:
        return None
    j1, j2, j3 = jit(seed * 31 + k, 1), jit(seed * 31 + k, 2), jit(seed * 31 + k, 3)
    ang = 6.283 * j1
    t = age / LEAVE
    dx = math.cos(ang) * 26 * (0.3 + t) + (150 + 170 * j2) * t * t + 14 * math.sin(7 * t + ang)
    dy = math.sin(ang) * 20 * (1 - t) - 30 * j3 * t + (90 + 80 * j2) * t * t
    return dx, dy, (j3 + t * (0.8 + j1)) % 1.0, 1 - t ** 2


def pollen(tw, k):
    """(dx, dy) en radios de flor y opacidad de la mota k de polen de la palabra que suena."""
    a = tw - GROW - 0.07 * k
    if a < 0:
        return None
    t = (a / 1.1) % 1.0
    side = 1 if k % 2 else -1
    dx = side * (0.5 + (0.37 * k % 1.0) * 1.3 * t + 0.25 * math.sin(5 * t + k))
    return dx, 0.2 - 2.1 * t, math.sin(math.pi * t)


# --- momento firma del drop: floración en ola y río de pétalos ---

def drop_wave(age, dist):
    """(apertura ×, tamaño +) de una flor a `dist` px del centro, `age` s tras el drop. Fuera del drop: (1, 0).

    0-0,12 s: todas se cierran a capullo. Después florecen en ola desde el centro (0,5 ms por px) con un estirón.
    """
    if age is None or not 0 <= age < DROP_LIFE:
        return 1.0, 0.0
    if age < CLOSE:
        return 1 - smooth(age / CLOSE), 0.0
    a = age - CLOSE - WAVE * dist
    if a < 0:
        return 0.0, 0.0
    return out_quint(a / 0.28), 0.38 * bump(a / 0.6)


def waving(age, dist):
    """¿Está la flor a `dist` px cambiando de tamaño por la ola? (para escalarla al vuelo solo entonces)."""
    return age is not None and 0 <= age < CLOSE + WAVE * dist + 0.6


def drop_light(age):
    """(oscuro, destello) del escenario: recogida −15 % de luz y un destello de 2 fotogramas ≤ 0,16 al florecer."""
    if not 0 <= age < 0.5:
        return 0.0, 0.0
    dark = 0.15 * (smooth(age / CLOSE) if age < CLOSE else 1 - smooth((age - CLOSE) / 0.3))
    return dark, 0.16 if CLOSE <= age < CLOSE + 0.033 else 0.0


def river(k, age):
    """Pétalo k del río: (x 0..1, y ·alto, giro 0..1, opacidad) o None. Banda sinusoidal bajo la letra que cruza de
    izquierda a derecha entre 0,25 y 1,65 s del drop (los del centro de la banda, más visibles)."""
    life = 0.8 + 0.25 * jit(k, 5)
    a = (age - 0.25 - 0.45 * jit(k, 3)) / life
    if not 0 <= a < 1.0:
        return None
    x = -0.08 + 1.16 * a
    lane = jit(k, 1) - 0.5
    y = (0.70 + 0.05 * math.sin(2 * math.pi * (1.1 * x - 0.6 * age)) + 0.11 * lane
         + 0.012 * math.sin(9 * a + 6.28 * jit(k, 4)))
    return x, y, (jit(k, 2) + 2.2 * a) % 1.0, min(1.0, 6 * a, 6 * (1 - a)) * (1 - 0.8 * abs(lane))


def margin_flowers(n):
    """Flores del drop: [(x 0..1, y 0..1, tamaño, color 0/1)] por los márgenes y el borde de abajo."""
    out = []
    for i in range(n):
        side = i % 3  # izquierda, derecha, abajo
        if side == 2:
            x, y = 0.04 + 0.92 * jit(i, 1), 0.78 + 0.075 * jit(i, 2)
        else:
            x = 0.015 + 0.095 * jit(i, 1) if side == 0 else 0.89 + 0.095 * jit(i, 1)
            y = 0.62 + 0.22 * jit(i, 2)
        out.append((x, y, 0.55 + 0.55 * jit(i, 4), i % 2))
    return out


def drop_bloom(age, delay):
    """(crecimiento, opacidad) de una flor del drop que sale con la ola `delay` s tras el drop, o None."""
    a = age - delay
    if not 0 <= a < DROP_LIFE - delay:
        return None
    fade = clamp((DROP_LIFE - age) / 0.5)
    return out_back(a / 0.3, 1.4) * (0.4 + 0.6 * fade), fade  # al final se encoge y se apaga


# --- escena que evoluciona con la canción (arc.py) ---

MEADOW = [(0.03 + 0.94 * jit(i, 5), 0.80 + 0.045 * jit(i, 6), 0.7 + 0.5 * jit(i, 7), i % 2) for i in range(28)]
DAWN = 0.35  # tope del tinte de amanecer en el final


def meadow(chorus, outro):
    """Flores del prado visibles: pocas en la estrofa, el doble en el estribillo, se cierran en el final."""
    return round((8 + 20 * clamp(chorus)) * (1 - 0.5 * clamp(outro)))


def closing(outro):
    """Apertura de todas las flores en el final: vuelven a capullo."""
    return 1 - 0.85 * clamp(outro)


def drift(i, pos, wind=1.0):
    """Pétalo i llevado por el viento: (x 0..1.2 − 0,1, y 0..1, giro 0..1). Solo de la posición (en pausa, quieto)."""
    j1, j2, j3, j4 = jit(i, 1), jit(i, 2), jit(i, 3), jit(i, 4)
    speed = (0.05 + 0.07 * j1) * (0.6 + 0.8 * wind)
    x = (j2 + speed * pos) % 1.2 - 0.1
    y = 0.18 + 0.55 * j3 + 0.035 * math.sin(1.3 * pos + 6 * j4)
    return x, y, (j4 + 0.4 * pos * (0.5 + j1)) % 1.0


def fireflies(lift, light, outro=0.0):
    """Luciérnagas: pocas en la estrofa, muchas en el estribillo, casi ninguna en el final (Ligera, siempre 6)."""
    return 6 if light else round((8 + 22 * clamp(lift)) * (1 - 0.7 * clamp(outro)))


def petals(lift, light, gap=False):
    """Pétalos al viento: con el estribillo, y unos pocos en el instrumental para que el jardín siga vivo."""
    if light:
        return 0
    return max(6 if gap else 0, round(18 * clamp((lift - 0.45) / 0.4)))

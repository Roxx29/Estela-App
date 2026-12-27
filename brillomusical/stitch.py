"""Bordado: una aguja cose cada palabra sobre tela en un bastidor (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones); golpe y drop salen de su
instante y se apagan solos. Momento firma del drop: «pespunte dorado y tirón» (ver drop_*).
"""
import colorsys
import math

from .effects import clamp, out_quint, smooth, spring, stagger

SIZE, SIZE_MIN = 0.15, 0.07  # cuerpo de letra (·alto)
CY, RX, RY = 0.465, 0.43, 0.36  # bastidor: centro y radios (·alto, ·ancho libre, ·alto)
COOL = 0.25  # el hilo cantado pasa del color vivo al blanco
PER_LETTER, SEW_MAX = 0.03, 0.18  # la aguja cose 30 ms por letra, como mucho 0,18 s por palabra
HOP = 0.16  # vuelo de la aguja a la palabra siguiente
STAGES = 8  # fases de crecimiento de los ramos de las esquinas
CHALK, SUNG = 0.75, 0.80  # opacidad de las pendientes (hilo marfil sin bordar) y de las cantadas (hilo blanco)
CREAM = (246, 237, 216)
GOLD = (236, 190, 84)
RESERVE = (0x2E, 0xC4, 0xB6)  # tono propio para carátulas grises, negras o blancas
WINE, DENIM, COLD = (0x2A, 0x1A, 0x1E), (16, 24, 44), (5, 12, 14)
FLOWERS = 10  # flores del estribillo alrededor del bastidor (como mucho)
# drop (s desde el drop): la aguja se clava, el pespunte recorre el óvalo y el hilo se tensa
PRICK, SEW_RUN, DROP_LIFE = 0.12, 0.60, 1.7


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def _mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def accent(rgb):
    """Acento del hilo: L 0,55-0,64 y S 0,62-0,85; verde-amarillo gira a esmeralda (sin oliva)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    deg = h * 360
    if 40 <= deg < 70:
        deg -= 15  # amarillo → naranja
    elif 70 <= deg < 100:
        deg = 140
    return _rgb(deg / 360, min(0.62, max(0.56, l)), min(0.85, max(0.74, s)))


def tones(rgb):
    """Tela, madejas y vaquero a partir de la carátula.

    Las superficies grandes llevan como mucho un 15 % del acento: tela vino oscuro o, con tonos cálidos y verdes
    (que darían marrón u oliva), vaquero índigo. El color puro queda para el hilo, las flores y las luces.
    """
    hot = accent(rgb)
    h = colorsys.rgb_to_hls(*(c / 255 for c in hot))[0] * 360
    warm = 25 <= h < 170
    base = DENIM if warm else WINE
    second = _rgb((h + 150) / 360, 0.62, 0.70)  # duet para la 2.ª voz y la mitad de las flores
    return {
        "out": _mix(COLD if warm else DENIM, hot, 0.08),  # vaquero del fondo lejano
        "cloth": _mix(base, hot, 0.15 if not warm else 0.10),
        "hot": hot, "second": second,
        "flower": _rgb(h / 360, 0.6, 0.7), "done": _mix(CREAM, hot, 0.08),
        "leaf": _rgb(0.42 if 0.2 < h / 360 < 0.5 else 0.37, 0.42, 0.42),
    }


def stitches(width, px):
    """Puntadas que lleva una palabra de ese ancho."""
    return max(4, round(width / max(1.0, 0.09 * px)))


def sew_span(letters, dur):
    """Tiempo en coser la palabra: 30 ms por letra, ≤ 0,18 s y ≤ media palabra."""
    return max(0.05, min(PER_LETTER * max(1, letters), SEW_MAX, 0.5 * dur))


def sewn(tw, span, n):
    """Fracción bordada (a saltos, puntada a puntada) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return 0.0
    return min(1.0, math.floor(tw / span * n + 1) / n)


def heat(tw, dur):
    """1 mientras suena (hilo vivo), baja a 0 al terminar."""
    return 1.0 if tw <= dur else 1.0 - smooth((tw - dur) / COOL)


def anticip(tw, dur):
    """0..1 en los 120 ms previos a la palabra (60 ms si es corta): la tela se tensa antes de la puntada."""
    win = 0.06 if dur < 0.15 else 0.12
    return smooth((tw + win) / win) if -win <= tw < 0 else 0.0


def pose(tw, dur):
    """(escala, opacidad de la tiza) de una palabra: encoge un 3 % al anticipar y llega a 1,02 al coserse."""
    if tw < 0:
        k = anticip(tw, dur)
        return 1 - 0.03 * k, CHALK + (1.0 - CHALK) * k
    s = 0.97 + 0.05 * out_quint(tw / 0.2)
    if tw > dur:
        s -= 0.02 * smooth((tw - dur) / COOL)
    return s, 1.0


def enter(age, i, n):
    """(dy en em, opacidad) de la palabra i de n al entrar la línea: escalonado que se acorta, ≤ 0,30 s."""
    t = out_quint((age - stagger(i, n, min(0.09 * max(1, n - 1), 0.12))) / 0.18)
    return 0.3 * (1 - t), t


def unpick(a_old):
    """Fracción que sigue cosida de la línea que se va: se descose de derecha a izquierda con su alfa."""
    return math.sqrt(max(0.0, a_old))


def needle(pos, times, ends):
    """(palabra, salto 0..1 hacia la siguiente, opacidad) de la aguja; salto 0 = cosiendo o esperando."""
    if not times:
        return None
    if pos < times[0]:
        return 0, 0.0, 1.0
    i = max(k for k, t in enumerate(times) if t <= pos)
    if i + 1 < len(times):  # sale antes de que entre la siguiente, aunque la actual aún suene
        d = min(HOP, times[i + 1] - times[i])
        return i, clamp((pos - (times[i + 1] - d)) / d) if d > 0 else 0.0, 1.0
    a = 1.0 - clamp((pos - ends[i] - 0.5) / 0.4)
    return (i, 0.0, a) if a > 0 else None


def growth(pos, k):
    """Fase 0..STAGES del ramo k: brota a la mitad y crece mientras avanza la canción."""
    return round(STAGES * (0.5 + 0.5 * clamp((pos - 0.8 * k) / 6.0)))


def dip(age):
    """Puntada del golpe (único canal fuerte): la aguja baja y sube, 0..1."""
    if not 0 <= age < 0.22:
        return 0.0
    return age / 0.04 if age < 0.04 else (1 - (age - 0.04) / 0.18) ** 2


# --- momento firma: pespunte dorado y tirón ---

def drop_needle(age):
    """(vuelta 0..1 de la aguja por el óvalo desde arriba, bajada 0..1, opacidad) o None.

    0-0,12 s se clava en lo alto del bastidor; 0,12-0,72 s recorre el perímetro; luego se va.
    """
    if not 0 <= age < PRICK + SEW_RUN + 0.3:
        return None
    if age < PRICK:
        return 0.0, smooth(age / PRICK), smooth(age / 0.06)
    run = smooth((age - PRICK) / SEW_RUN)
    return run, 1.0, 1.0 - smooth((age - PRICK - SEW_RUN) / 0.3)


def drop_sewn(age):
    """Fracción del pespunte dorado ya cosida (sigue a la aguja)."""
    return 0.0 if age < PRICK else smooth((age - PRICK) / SEW_RUN)


def hoop_scale(age):
    """Bastidor: recoge a 0,98 al clavarse la aguja y, al tensarse el hilo, vuelve a 1 con muelle (z 0,6)."""
    if not 0 <= age < DROP_LIFE:
        return 1.0
    if age < PRICK + SEW_RUN:
        return 1 - 0.02 * smooth(age / PRICK)
    return 0.98 + 0.02 * spring(age - PRICK - SEW_RUN, 0.35, 0.6)


def drop_glow(age):
    """Brillo del pespunte dorado: pleno mientras se cose, se apaga en la cola."""
    if not 0 <= age < DROP_LIFE:
        return 0.0
    return 1.0 if age < PRICK + SEW_RUN else 1 - smooth((age - PRICK - SEW_RUN) / (DROP_LIFE - PRICK - SEW_RUN))


def drop_flash(age):
    """Destello dorado donde se clava la aguja: ≤ 0,18 y 2 fotogramas."""
    return 0.18 if PRICK <= age < PRICK + 0.034 else 0.0


def flower(k, chorus, drop_age, outro=0.0):
    """Escala 0..~1,1 de la flor k: brotan escalonadas al entrar el estribillo y tras el tirón del drop."""
    a = clamp((chorus - 0.3) / 0.7) * 0.9 - stagger(k, FLOWERS, 0.5)
    c = spring(a, 0.35, 0.65) if a > 0 else 0.0
    d = 0.0
    if 0 <= drop_age < DROP_LIFE + 1.5:
        t = drop_age - PRICK - SEW_RUN - stagger(k, FLOWERS, 0.45)
        d = spring(t, 0.35, 0.6) * (1 - smooth((drop_age - DROP_LIFE) / 1.5)) if t > 0 else 0.0
    return max(c, d) * (1 - 0.7 * outro)


def ring_alpha(chorus, drop_age):
    """Opacidad del pespunte dorado de reposo (sin el que se cose en el drop)."""
    base = 0.45 * chorus
    if 0 <= drop_age < PRICK + SEW_RUN:  # el pespunte nuevo tapa al viejo
        return base * (1 - smooth(drop_age / PRICK))
    return base


# --- escena: el taller evoluciona con la canción (arc.py) ---

def scene(lift, chorus, drop, kick, outro, gap=False):
    """Cómo está el taller según la parte de la canción (0..1).

    lamp: luz del flexo. warm: luz cálida del final. sway: vaivén de los hilos sueltos. shade: viñeta del final.
    dim: oscurece la escena (recogida del drop). Instrumental: luz al 70 %.
    """
    lamp = clamp(0.14 + 0.26 * lift + 0.2 * drop + 0.04 * kick) * (0.7 if gap else 1.0)
    return {"lamp": lamp, "warm": clamp(0.15 + 0.6 * outro), "sway": 0.4 + 0.6 * clamp(lift) + 0.2 * kick,
            "shade": clamp(0.18 + 0.45 * outro - 0.12 * chorus)}


def lamp(pos):
    """Centro de la luz del flexo (·ancho libre, ·alto): da una vuelta lenta en elipse."""
    a = 0.21 * pos
    return 0.5 + 0.3 * math.cos(a), 0.45 + 0.2 * math.sin(a * 1.3)


def sway(pos, i, k=1.0):
    """Desvío lateral (·alto) de la punta del hilo suelto i."""
    return k * 0.012 * math.sin(1.4 * pos + 2.1 * i) + 0.004 * math.sin(3.7 * pos + i)


def lint(k, pos):
    """(x, y en 0..1, giro en grados) de la pelusa k del primer plano: deriva lenta y determinista."""
    sx, sy = math.sin(k * 12.9898) * 43758.5453 % 1, math.sin(k * 78.233) * 12543.123 % 1
    x = (sx + 0.006 * pos * (0.5 + sy)) % 1.0
    y = (sy + 0.004 * pos + 0.02 * math.sin(0.5 * pos + k)) % 1.0
    return x, y, (k * 47 + 9 * pos) % 360

"""Aurora: cielo polar con cortinas de aurora boreal; la palabra que suena emerge de la luz (sin Qt).

La letra sale de la posición de la canción (tiempo desde la palabra y desde la línea): pausa y saltos dan
siempre el mismo dibujo. Las cortinas ondulan con el reloj (ambiente) y se hornean una vez: por fotograma
solo cambian desplazamiento horizontal, escala vertical y opacidad. Desplazamientos de letra en "em".
"""
import colorsys
import math

from .effects import _NOISE, noise

SKY = (6, 8, 15)  # noche polar
SIZE, CENTER = 0.12, 0.575  # Sitka tiene ojo pequeño: 0,12 da ~0,08 de cuerpo visible  # tamaño de letra (·alto) y centro vertical del bloque de letra (·alto)
GROUND = 0.86  # pie de las montañas (·alto); el dock tapa la franja de abajo
CURTAINS = 3  # capas de aurora en Alta (Ligera: 1, fija)
PEAK = 0.85  # opacidad de la cortina delantera en su borde (que queda por encima de la letra)
MAX_ALPHA = 0.35  # tope de lo que llega a quedar detrás del texto (cortinas de atrás)
CURRENT, SUNG, PENDING = 1.0, 0.70, 0.30  # opacidad de los tres niveles de palabra
EMERGE, RISE = 0.20, 0.15  # la palabra se condensa en 0,2 s subiendo 0,15 em
LINE_IN, STAGGER, STAGGER_MAX = 0.30, 0.045, 0.40  # entrada de línea y escalonado por palabra
ENTER_DELAY = 0.06  # la nueva espera a que la vieja se despegue (siguen solapadas ≥0,08 s)
LINE_OUT, OUT_RISE = 0.25, 0.55  # la línea vieja sube y se disuelve
WAVE = 0.8  # ola del drop, de izquierda a derecha
BEAT_GLOW, BEAT_SCALE = 0.08, 0.02  # golpe: brillo de la cortina delantera y escala del cielo


def _clamp(v):
    return max(0.0, min(1.0, v))


def _out_cubic(t):
    return 1 - (1 - t) ** 3


def _in_cubic(t):
    return t ** 3


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """Los dos tonos de la aurora: el de la portada forzado a vivo y ese mismo girado +40°."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    l, s = min(max(l, 0.52), 0.62), max(s, 0.85)  # una portada gris o negra no da una aurora muerta
    return _rgb(h, l, s), _rgb(h + 40 / 360, l, s)


def word(tw, dur):
    """(dy en em, desenfoque 0..1, opacidad) de una palabra. tw: segundos desde que empieza; dur: lo que dura.

    Pendiente: tenue. Al empezar emerge: sube 0,15 em y pasa de desenfocada a nítida. Cantada: baja al 70 %.
    """
    if tw < 0:
        return 0.0, 0.0, PENDING
    k = _out_cubic(_clamp(tw / EMERGE))
    alpha = PENDING + (CURRENT - PENDING) * _clamp(tw / (0.5 * EMERGE))  # la luz llega antes que la nitidez
    if tw >= dur:  # ya cantada: se apaga al 70 % en 0,25 s
        alpha = CURRENT + (SUNG - CURRENT) * _clamp((tw - dur) / 0.25)
    return RISE * (1 - k), 1 - k, alpha


def is_current(tw, dur):
    return 0 <= tw < dur


def enter(line_age, i, fast=False):
    """(dy en em, opacidad) de la palabra i al entrar su línea, escalonada; fast: líneas de rap (<1 s), ×0,6."""
    f = 0.6 if fast else 1.0
    k = _out_cubic(_clamp((line_age - (ENTER_DELAY + min(STAGGER * i, STAGGER_MAX)) * f) / (LINE_IN * f)))
    return 0.35 * (1 - k), k


def leave(age, fast=False):
    """(dy en em, opacidad relativa, desenfoque) de la línea vieja: sube y se desvanece como luz. None si ya se fue."""
    d = LINE_OUT * (0.6 if fast else 1.0)
    if age < 0 or age >= d:
        return None
    t = age / d
    k = _out_cubic(t)  # se despega enseguida (no se queda en su sitio mientras entra la nueva)
    return -OUT_RISE * k, (1 - t) ** 2, k


def curtain(i, t):
    """(desplazamiento horizontal ·ancho, escala vertical, opacidad) de la cortina i a la hora t (lento, <0,1 Hz)."""
    ph = 1.7 * i + 0.4
    dx = (0.045 - 0.01 * i) * math.sin(2 * math.pi * (0.031 + 0.011 * i) * t + ph)
    sy = 1 + 0.07 * math.sin(2 * math.pi * (0.047 - 0.008 * i) * t + 2 * ph)
    a = PEAK * (1.0, 0.55, 0.4)[i % 3] * (0.78 + 0.22 * math.sin(2 * math.pi * (0.063 + 0.017 * i) * t + 3 * ph))
    return dx, sy, a


def wave(dt):
    """Ola del drop: (frente ·ancho, fuerza 0..1). Recorre el cielo de izquierda a derecha en 0,8 s, sin destello."""
    if dt < 0 or dt >= WAVE + 0.4:
        return None
    x = -0.15 + 1.3 * _out_cubic(_clamp(dt / WAVE))
    rise = _clamp(dt / 0.15)
    fall = 1 - _clamp((dt - WAVE + 0.1) / 0.5)
    return x, rise * rise * (3 - 2 * rise) * fall


def fan(dt, i):
    """Abanico del drop: escala vertical extra de la cortina i (las de delante se abren antes)."""
    w = wave(dt - 0.08 * i)
    return 1 + 0.18 * w[1] if w else 1.0


# --- formas horneadas (una vez por tamaño y color) ---

def edge(x, i):
    """Borde inferior de la cortina i en x (0..1 del ancho de la capa), en fracción del alto de la capa: una cinta en S."""
    return (0.74 + 0.09 * math.sin(2 * math.pi * (0.8 + 0.25 * i) * x + 1.9 * i)
            + 0.07 * math.sin(2 * math.pi * (3.4 + 0.6 * i) * x + 2.3 * i) + 0.02 * (noise(x * 7 + 31 * i) - 0.5))


def rays(x, i):
    """Intensidad de los rayos verticales de la cortina i en x (0..1): estrías con huecos, en cintas separadas."""
    n = 0.5 * noise(x * 40 + 17 * i) + 0.3 * noise(x * 110 + 53 * i) + 0.2 * noise(x * 260 + 7 * i)
    body = 0.15 + 0.85 * _clamp((noise(x * 3.5 + 37.3 * i) - 0.25) * 2.2)  # cintas más y menos densas, sin cortes
    d = (edge(min(1.0, x + 0.004), i) - edge(max(0.0, x - 0.004), i)) / 0.008  # pliegue visto de canto: más brillo
    return _clamp((0.3 + 0.7 * _clamp((n - 0.25) * 2.0)) * body * (0.7 + 0.5 * min(1.0, abs(d))))


def ridge(x, far):
    """Altura de la silueta en x (0..1 del ancho), en fracción del alto: montañas al fondo, bosque delante."""
    if far:
        return GROUND - 0.10 * noise(x * 3.2 + 5) - 0.05 * noise(x * 11 + 9) - 0.02
    u = x * 120 + 1.5 * noise(x * 40)  # abetos de ancho variable (±40 %): coordenada deformada, siempre creciente
    tree = u % 1.0
    tall = 0.6 + 0.8 * _NOISE[int(u) % 256]  # y de alto variable (±40 %)
    return GROUND + 0.025 - 0.03 * noise(x * 6 + 2) - 0.035 * tall * (1 - abs(2 * tree - 1))

"""Bordado: una aguja cose cada palabra sobre tela en un bastidor (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys
import math

SIZE, SIZE_MIN = 0.165, 0.07  # cuerpo de letra (·alto)
CY, RX, RY = 0.465, 0.43, 0.36  # bastidor: centro y radios (·alto, ·ancho libre, ·alto)
COOL = 0.3  # el hilo cantado pasa del color vivo al crudo
SLIDE, ENTER = 0.17, 0.32  # la línea vieja se va con la tela; la nueva sube ya marcada en tiza
HOP = 0.16  # vuelo de la aguja a la palabra siguiente
STAGES = 8  # fases de crecimiento de los motivos de las esquinas
DROP_SEW, DROP_LIFE = 0.55, 3.0
CREAM = (246, 237, 216)


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """Tela y madejas a partir de la carátula. Portada gris o negra: vaquero índigo con hilo dorado."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h = 0.61
    warm = 0.11 if 0.45 < h < 0.8 else (h + 0.5) % 1.0  # sobre azules, dorado de pespunte vaquero
    return {
        "out": _rgb(h, 0.16, 0.42), "cloth": _rgb(h, 0.235, 0.44),
        "hot": _rgb(warm, 0.64, 0.95), "second": _rgb(warm + 0.13, 0.68, 0.85),
        "done": _rgb(h, 0.88, 0.70), "leaf": _rgb(0.36 if not 0.22 < h < 0.48 else 0.47, 0.46, 0.45),
    }


def stitches(width, px):
    """Puntadas que lleva una palabra de ese ancho."""
    return max(4, round(width / max(1.0, 0.09 * px)))


def sewn(tw, dur, n):
    """Fracción bordada (a saltos, puntada a puntada) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return 0.0
    return min(1.0, math.floor(tw / max(0.05, 0.92 * dur) * n + 1) / n)


def heat(tw, dur):
    """1 mientras suena (hilo vivo), baja a 0 al terminar."""
    return 1.0 if tw <= dur else 1.0 - _clamp((tw - dur) / COOL)


def needle(pos, times, ends):
    """(palabra, salto 0..1 hacia la siguiente, opacidad) de la aguja; salto 0 = cosiendo o esperando."""
    if not times:
        return None
    if pos < times[0]:
        return 0, 0.0, 1.0
    i = max(k for k, t in enumerate(times) if t <= pos)
    if i + 1 < len(times):  # sale antes de que entre la siguiente, aunque la actual aún suene
        d = min(HOP, times[i + 1] - times[i])
        return i, _clamp((pos - (times[i + 1] - d)) / d) if d > 0 else 0.0, 1.0
    a = 1.0 - _clamp((pos - ends[i] - 0.5) / 0.4)
    return (i, 0.0, a) if a > 0 else None


def slide(age):
    """(dy en ·alto, opacidad) de la línea que se va; None cuando ya no se ve."""
    if not 0 <= age < SLIDE:
        return None
    t = age / SLIDE
    return -0.14 * (1 - (1 - t) ** 3), (1 - t) ** 2


def enter(age):
    """(dy en ·alto, opacidad) de la línea nueva."""
    t = _clamp(age / ENTER)
    return 0.08 * (1 - t) ** 3, t


def growth(pos, k):
    """Fase 0..STAGES del motivo k: brota a la mitad y crece mientras avanza la canción."""
    return round(STAGES * (0.5 + 0.5 * _clamp((pos - 0.8 * k) / 6.0)))


def pulse(age):
    """Latido 0..1 del golpe."""
    return math.sin(math.pi * age / 0.28) if 0 <= age < 0.28 else 0.0


def drop(age):
    """(fracción de la guirnalda ya bordada, opacidad) o None."""
    if not 0 <= age < DROP_LIFE:
        return None
    return _clamp(age / DROP_SEW), _clamp((DROP_LIFE - age) / 0.7)

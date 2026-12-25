"""Marquesina: letrero de teatro de bombillas (lógica, sin Qt).

La letra y el recorrido de las luces salen de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys
import math

IGNITE = 0.18  # la palabra se enciende de izquierda a derecha
COOL = 0.30  # de encendida a "cantada"
STEP = 0.08  # un paso del recorrido del marco
PERIOD = 5  # una luz viva cada 5 bombillas: 2,5 encendidos por segundo en cada una
TAIL = (1.0, 0.62, 0.22, 0.0, 0.0)  # brillo según la distancia a la cabeza
DROP, DROP_HZ = 1.0, 3  # alterno par/impar
WAVE, WAVE_WIDTH = 0.45, 0.13
EXIT = 0.24  # la línea anterior sube y se apaga
THRESHOLD = 120  # alfa mínimo del texto para poner una bombilla


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(tono de la portada, segundo tono). Portada gris o negra: rojo de teatro y dorado."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    gray = s < 0.18 or not 0.04 < l < 0.97
    if gray:
        h, s = 0.985, 0.72
    s = min(0.85, max(0.55, s))
    return _rgb(h, 0.52, s), _rgb(0.12 if gray else h + 0.45, 0.60, 0.85)


def ignite(tw, dur):
    """(fracción encendida de izquierda a derecha, opacidad de la luz plena, ya cantada) a tw segundos de empezar."""
    if tw < 0:
        return 0.0, 0.0, False
    done = tw > max(dur, IGNITE)
    a = 1 - _clamp((tw - max(dur, IGNITE)) / COOL) if done else 1.0
    return _clamp(tw / IGNITE), a, done


def chase(i, pos, drop_age):
    """Brillo 0..1 de la bombilla i del marco."""
    if 0 <= drop_age < DROP:
        return 1.0 if (int(drop_age * DROP_HZ * 2) + i) % 2 == 0 else 0.0
    return TAIL[(int(pos / STEP) - i) % PERIOD]


def wave(dist, age):
    """Luz extra 0..1 a `dist` (0..1) del origen, `age` segundos después del golpe."""
    if not 0 <= age < WAVE:
        return 0.0
    t = age / WAVE
    u = abs(dist - 1.1 * t) / WAVE_WIDTH
    return (1 - u) * (1 - 0.5 * t) if u < 1 else 0.0


def leave(age):
    """(subida 0..1, opacidad) de la línea que se va; None si ya no se ve."""
    if not 0 <= age < EXIT:
        return None
    t = age / EXIT
    return t * t, (1 - t) ** 2


def frame_points(x, y, w, h, gap):
    """Bombillas alrededor de un rectángulo: [(x, y, distancia 0..1 desde el centro de abajo)], número par."""
    total = 2 * (w + h)
    n = max(4, 2 * round(total / gap / 2))
    out = []
    for i in range(n):
        d = i * total / n
        if d < w:
            px, py = x + d, y
        elif d < w + h:
            px, py = x + w, y + d - w
        elif d < 2 * w + h:
            px, py = x + w - (d - w - h), y + h
        else:
            px, py = x, y + h - (d - 2 * w - h)
        low = abs(d - (1.5 * w + h))  # recorrido hasta el centro de abajo
        out.append((px, py, min(low, total - low) / (total / 2)))
    return out


def sample(mask, stride, width, height, pitch, baseline):
    """Puntos (x, y) de una rejilla de paso `pitch`, anclada a la línea base, que caen dentro de las letras.

    mask: bytes de alfa, `stride` bytes por fila.
    """
    out = []
    y = (baseline - pitch / 2) % pitch
    while y < height - 0.5:
        row = int(y) * stride
        for k in range(math.ceil((width - pitch / 2) / pitch)):
            x = pitch / 2 + k * pitch
            if x < width and mask[row + int(x)] > THRESHOLD:
                out.append((x, y))
        y += pitch
    return out

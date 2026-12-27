"""Neón: rótulo sobre una pared de ladrillo con suelo mojado; cada palabra se enciende como un tubo (sin Qt).

Todo sale de la posición de la canción (tiempo desde la palabra) o del instante del drop: pausa y saltos dan
siempre el mismo dibujo. Los brillos van de OFF (tubo apagado, visible) a 1.
"""
import colorsys
import math

from . import arc

OFF, SUNG, FLASH = 0.0, 0.55, 0.6  # tubo apagado (solo el cristal), ya cantado y destellos de la anticipación
GAP = 0.35  # separación mínima entre dos tartamudeos (fotosensibilidad)
HORIZON, SIZE, SIZE_MIN = 0.64, 0.12, 0.05  # línea del suelo y tamaño de letra (·alto)
GLASS = 0.62  # opacidad del cristal apagado: ≥ 3:1 sobre la pared (test)
GHOST = 0.25  # cristal mínimo de la línea que se va mientras no se enciende la nueva
FALLBACK = (255, 61, 154)  # rosa neón: portada gris, negra o blanca
GAP_LONG = 12.0


def _clamp(v):
    return max(0.0, min(1.0, v))


def _smooth(t):
    t = _clamp(t)
    return t * t * (3 - 2 * t)


def _out_cubic(t):
    return 1 - (1 - _clamp(t)) ** 3


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _rgb(h, l, s):
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(h % 1.0, l, s))


def tube(rgb):
    """Color del tubo: el de la portada, vivo (S 0,86) y claro. Amarillos → ámbar; verde-amarillos → esmeralda
    (oscurecer verdes da oliva); portada sin color → rosa neón."""
    h, l, s = _hls(rgb)
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = _hls(FALLBACK)
    deg = h * 360
    if 44 <= deg < 72:
        deg = 41 + 0.15 * (deg - 44)  # amarillo pálido o chillón: ámbar de rótulo (#FFB000)
    elif 72 <= deg < 100:
        deg += 30
    lum = 0.58 if 72 <= deg < 175 else min(max(l, 0.56), 0.63)
    return _rgb(deg / 360, lum, 0.86)


def accent(rgb):
    """Segundo color (estribillos): el del tubo con el matiz girado 30° (hacia el rojo si caería en amarillo-verde)."""
    h, l, s = _hls(tube(rgb))
    deg = (h * 360 + 30) % 360
    if 50 <= deg < 100:
        deg = (h * 360 - 30) % 360
    return _rgb(deg / 360, l, s)


def stutters(starts, last=None):
    """Qué palabras se encienden con tartamudeo: como mucho una cada GAP segundos; las demás suben suave.

    last: inicio del último tartamudeo de las líneas anteriores (el límite vale también de una línea a otra).
    """
    out = []
    for t in starts:
        on = last is None or t - last >= GAP - 1e-9
        out.append(on)
        if on:
            last = t
    return out


def brightness(tw, dur, stutter=True):
    """Brillo del tubo de una palabra. tw: segundos desde que se canta (negativo = aún no). dur: lo que dura.

    Anticipación de 120 ms: dos destellos de 40 ms a 0,6 (o una subida suave si no tartamudea); al cantarse,
    plena luz en 0,1 s; ya cantada, baja a media luz en 0,25 s."""
    if tw < -0.12:
        return OFF
    if tw < 0:
        if stutter and dur >= 0.2:
            return FLASH if tw < -0.08 or tw >= -0.04 else OFF + 0.1
        return OFF + (FLASH - OFF) * _smooth((tw + 0.10) / 0.10)
    on = FLASH + (1 - FLASH) * (1 - (1 - _clamp(tw / 0.1)) ** 5)
    if tw < dur:
        return on
    return SUNG + (on - SUNG) * (1 - _smooth((tw - dur) / 0.25))


def blackout(dt, strength=1.0):
    """Multiplicador del rótulo y los tubos en el drop: apagón al 10 % (0-0,12 s), tres parpadeos de 60 ms
    (0,12-0,40 s) y vuelta a 1."""
    if dt < 0 or dt >= 0.40:
        return 1.0
    if dt < 0.12:
        v = 1 - 0.9 * _smooth(dt / 0.12)
    else:
        v = 0.7 if any(a <= dt < a + 0.06 for a in (0.14, 0.23, 0.32)) else 0.1
    return 1 - (1 - v) * strength


def relight(dt, strength=1.0):
    """Tras los parpadeos se encienden a la vez todas las palabras de la línea: 1 hasta 0,6 s y baja en 1,1 s."""
    if dt < 0.40:
        return 0.0
    return strength * (1 - _out_cubic((dt - 0.60) / 1.1))


def bloom_boost(dt, strength=1.0):
    """Resplandor del drop: ×1,6 durante 0,2 s y vuelta a ×1 con out_cubic en 1,1 s."""
    if dt < 0.40 or dt >= 1.70:
        return 1.0
    return 1 + 0.6 * strength * (1 - _out_cubic((dt - 0.60) / 1.1))


def sweep(dt):
    """Destello del suelo mojado que viaja de izquierda a derecha: (x 0..1, opacidad) o None."""
    if not 0.45 <= dt < 1.55:
        return None
    t = (dt - 0.45) / 1.1
    return _out_cubic(t), math.sin(math.pi * t)


def glass_out(a):
    """Salida de la línea vieja como un tubo que se apaga: de golpe a 0,1 y luego a 0 (a: alfa del cruce)."""
    k = 1 - math.sqrt(_clamp(a))
    return 1.0 if k < 0.35 else 0.1 * (1 - (k - 0.35) / 0.65)


def cross_ends(times, ends):
    """Fines para el cruce: con líneas seguidas la vieja se va 0,18 s antes de la nueva, para que se vea la
    anticipación de su primera palabra (las dos ocupan el mismo sitio)."""
    return [min(e, times[i + 1] - 0.28) if i + 1 < len(times) else e for i, e in enumerate(ends)]


def alphas(pos, old_end, new_start, last_end=None):
    """(vieja, nueva) con el cruce común; antes de un instrumental largo la nueva no aparece hasta 0,5 s antes.

    last_end: fin de la nueva si es la última línea (se apaga en 1,8 s, 1 s después de acabar)."""
    o, n = arc.crossfade(pos, old_end, new_start)
    if new_start - old_end >= GAP_LONG:
        n = 1 - (1 - _clamp((pos - (new_start - 0.5)) / 0.3)) ** 5
    if last_end is not None:
        n *= 1 - _smooth((pos - last_end - 1.0) / 1.8)
    return o, n


def rows(widths, space, max_w):
    """Una fila si cabe y son ≤ 5 palabras; si no, dos partidas cerca del 55 % con ≥ 2 palabras abajo.

    None si alguna fila no cabe en max_w (el que llama reduce la letra)."""
    n = len(widths)
    total = sum(widths) + space * max(0, n - 1)
    if n <= 5 and total <= max_w:
        return [list(range(n))]
    if n < 2:
        return None
    best, acc = None, 0.0
    for cut in range(1, n):
        acc += widths[cut - 1] + (space if cut > 1 else 0)
        if n >= 3 and n - cut < 2:
            continue
        d = abs(acc - 0.55 * total)
        if best is None or d < best[0]:
            best = (d, cut)
    cut = best[1]
    out = [list(range(cut)), list(range(cut, n))]
    for row in out:
        if sum(widths[i] for i in row) + space * (len(row) - 1) > max_w:
            return None
    return out


def ripple(y, pos, beat_age=1e9):
    """Desplazamiento horizontal (px) de la franja `y` del reflejo: ondulado de 2 px y, con el golpe, una onda que
    sale del horizonte y viaja hacia delante a 600 px/s, apagándose en 0,6 s."""
    calm = 2 * math.sin(2 * math.pi * (0.6 * pos + y / 38))
    if not 0 <= beat_age < 0.6:
        return calm
    amp = 4 * (1 - beat_age / 0.6) * math.exp(-((y - 600 * beat_age) / 40) ** 2)
    return calm + amp * math.sin(2 * math.pi * (y / 38 - 6 * beat_age))


def buzz(pos, outro, i=0):
    """Zumbido de los tubos decorativos en el final: parpadeo por ruido y apagado (0..1)."""
    if outro <= 0:
        return 1.0
    n = 0.5 + 0.5 * math.sin(pos * 23.0 + i * 1.7) * math.sin(pos * 7.3 + i)
    flick = 1.0 if n > 0.25 * outro else 0.35
    return flick * (1 - _smooth((outro - 0.3) / 0.7))

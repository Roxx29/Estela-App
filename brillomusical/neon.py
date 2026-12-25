"""Neón: cada palabra es un letrero que se enciende con tartamudeo al cantarse, reflejado en un suelo mojado (sin Qt).

Todo sale de la posición de la canción (tiempo desde la palabra, desde la línea, desde el drop): pausa y
saltos dan siempre el mismo dibujo. Los brillos van de 0 a 1 (1,3 en el sobrebrillo del drop).
"""
import colorsys
import math

OFF, SUNG, FLOOR = 0.22, 0.55, 0.3  # tubo apagado, ya cantado y mínimo de la palabra que suena
STUTTER, GAP = 0.2, 0.35  # duración del tartamudeo y separación mínima entre dos (fotosensibilidad)
HORIZON, SIZE = 0.62, 0.13  # línea del suelo y tamaño de letra (·alto)


def _clamp(v):
    return max(0.0, min(1.0, v))


def _out_cubic(t):
    return 1 - (1 - t) ** 3


def tube(rgb):
    """Color del tubo: el de la portada, forzado a vivo y claro (una portada gris no da un neón muerto)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    r, g, b = colorsys.hls_to_rgb(h, min(max(l, 0.56), 0.64), max(s, 0.88))
    return round(r * 255), round(g * 255), round(b * 255)


def accent(rgb):
    """Segundo color (estribillos): el del tubo con el matiz girado 30°."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in tube(rgb)))
    r, g, b = colorsys.hls_to_rgb((h + 30 / 360) % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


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


def _ignite(tw, seed, stutter):
    """Brillo del encendido, sin zumbido ni apagado: destello, caída, destello, caída y estable."""
    if not stutter:
        return FLOOR + (1 - FLOOR) * _clamp(tw / 0.06)
    r = ((seed * 2654435761) >> 8 & 255) / 255  # variación por palabra
    d = 0.13 + 0.07 * (0.7 + 0.6 * r)  # fin de la segunda caída (±30 %)
    if tw < 0.04:
        return 1.0
    if tw < 0.09:
        return FLOOR + 0.1 * r
    if tw < 0.13:
        return 0.8
    if tw < d:
        return FLOOR + 0.15 - 0.1 * r
    return 0.45 + 0.55 * _out_cubic(_clamp((tw - d) / 0.12))


def brightness(tw, dur, seed, stutter=True):
    """Brillo del tubo de una palabra. tw: segundos desde que empieza (negativo = sin cantar). dur: lo que dura."""
    if tw < 0:
        return OFF
    b = _ignite(tw, seed, stutter and dur >= 0.25)  # palabras muy cortas: sin tartamudeo
    if tw < dur:
        return max(FLOOR, b * (1 + 0.04 * math.sin(2 * math.pi * 9 * tw))) if tw > STUTTER + 0.12 else b
    return SUNG + (b - SUNG) * (1 - _clamp((tw - dur) / 0.4))  # ya cantada: baja a media luz


def drop(dt):
    """Multiplicador del brillo tras una subida fuerte: apagón breve y vuelta con sobrebrillo."""
    if dt < 0 or dt >= 0.43:
        return 1.0
    if dt < 0.08:
        return FLOOR
    return 1.3 - 0.3 * _out_cubic((dt - 0.08) / 0.35)


def prev_line(age):
    """Brillo de la línea anterior: se apaga en 0,6 s con un parpadeo hacia 0,25 s (no se suma a los destellos
    de la entrada de la nueva, que van en los primeros 0,2 s)."""
    b = SUNG + (OFF - SUNG) * _clamp(age / 0.6)
    return b * 0.55 if 0.25 <= age < 0.31 else b


def warm(tw):
    """Calor del tubo recién encendido (1 → 0 en 0,25 s): el halo sale blanco y se tiñe de su color."""
    return 1 - _out_cubic(_clamp(tw / 0.25)) if tw >= 0 else 0.0


def ripple(y, pos, beat_age=1e9):
    """Desplazamiento horizontal (px) de la franja `y` del reflejo. El golpe (hace beat_age s) es una onda que
    sale del horizonte y viaja hacia delante a 600 px/s, apagándose en 0,6 s."""
    calm = 3 * math.sin(2 * math.pi * (0.6 * pos + y / 38))
    if not 0 <= beat_age < 0.6:
        return calm
    amp = 4 * (1 - beat_age / 0.6) * math.exp(-((y - 600 * beat_age) / 40) ** 2)
    return calm + amp * math.sin(2 * math.pi * (y / 38 - 6 * beat_age))

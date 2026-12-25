"""Tormenta: rayos sobre cada palabra, nubes y agenda de destellos (lógica, sin Qt).

Lo de la letra sale de la posición de la canción (pausa y saltos sin tirones) y todo es determinista.
"""
import colorsys
import random

SIZE, SIZE_MIN = 0.125, 0.062  # cuerpo de letra (·alto)
MIDDLE, HORIZON = 0.52, 0.79  # centro de la letra y horizonte (·alto)
MIN_GAP = 0.34  # s entre rayos: nunca más de 3 destellos por segundo
GHOST, SUNG = 0.55, 0.74  # opacidad de la palabra pendiente y cantada
COOL = 0.9  # s que tarda en enfriarse del blanco al color de la carátula
BOLT_LIFE = 0.55
ARC_STEP = 0.07  # s entre semillas del arco eléctrico
WASH = 0.12  # la lluvia se lleva la línea vieja
DROP_AT = (0.0, 0.13, 0.27)  # los 3 rayos del drop
DROP_QUIET = 1.0  # s tras el drop sin rayos de palabra
BEAT_ALPHA = 0.15  # tope de la iluminación de las nubes


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(color de la voz principal, color de la 2.ª voz). Portada gris o negra: violeta eléctrico."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.64, 0.85
    s = min(0.95, max(0.65, s))
    return _rgb(h, 0.70, s), _rgb(h + 150 / 360, 0.70, s)


def strikes(words):
    """words = [(clave, t)] por orden de canción → claves que reciben rayo (separadas al menos MIN_GAP)."""
    out, last = set(), -1e9
    for key, t in words:
        if t - last >= MIN_GAP:
            out.add(key)
            last = t
    return out


def _jag(rnd, a, b, rough, depth):
    """Línea quebrada de a a b por desplazamiento del punto medio."""
    pts = [a, b]
    for _ in range(depth):
        nxt = [pts[0]]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            k = rnd.uniform(-rough, rough)
            nxt += [((x0 + x1) / 2 - (y1 - y0) * k, (y0 + y1) / 2 + (x1 - x0) * k), (x1, y1)]
        pts = nxt
        rough *= 0.85
    return pts


def bolt(seed, x0, y0, x1, y1):
    """Rayo ramificado de (x0, y0) a (x1, y1): [(puntos, grosor relativo)], el tronco primero."""
    rnd = random.Random(seed)
    trunk = _jag(rnd, (x0, y0), (x1, y1), 0.22, 6)
    out = [(trunk, 1.0)]
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    for _ in range(rnd.randint(3, 5)):
        i = rnd.randrange(6, len(trunk) - 14)
        x, y = trunk[i]
        ln = length * rnd.uniform(0.14, 0.34) * (1 - i / len(trunk) * 0.5)
        end = x + rnd.choice((-1, 1)) * ln * rnd.uniform(0.5, 0.95), y + ln * rnd.uniform(0.35, 0.8)
        out.append((_jag(rnd, (x, y), end, 0.24, 4), rnd.uniform(0.3, 0.5)))
    return out


def bolt_state(age):
    """(fracción ya caída 0..1, opacidad) del rayo, o None."""
    if not 0 <= age < BOLT_LIFE:
        return None
    return _clamp(0.35 + age / 0.07), 1.0 if age < 0.12 else (1 - (age - 0.12) / (BOLT_LIFE - 0.12)) ** 1.7


def word(tw, dur):
    """(opacidad, incandescencia 0..1) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return GHOST, 0.0
    heat = (1 - _clamp(tw / COOL)) ** 1.5
    a = 1.0
    if tw > dur:
        k = _clamp((tw - dur) / 0.3)
        a, heat = 1 + (SUNG - 1) * k, heat * (1 - k)
    return a, heat


def arc(seed, n=14):
    """Alturas -1..1 del arco bajo la palabra; los extremos quietos."""
    rnd = random.Random(seed)
    return [0.0] + [rnd.uniform(-1, 1) for _ in range(n - 1)] + [0.0]


def wash(age):
    """(caída en em, estirado, opacidad relativa) de la línea vieja; None si ya se la llevó."""
    if age < 0:
        return None
    t = _clamp(age / WASH)
    if t >= 1:
        return None
    return 1.6 * (1 - (1 - t) ** 2), 1 + 0.9 * t, (1 - t) ** 3


def glow(age):
    """Iluminación 0..1 de las nubes tras un golpe: sube suave y se apaga."""
    if not 0 <= age < 0.55:
        return 0.0
    return age / 0.09 if age < 0.09 else (1 - (age - 0.09) / 0.46) ** 2


def clouds(seed, cols, rows, cells):
    """Ruido fractal 0..1 (filas de columnas) que se repite en horizontal, para pintar nubes."""
    rnd = random.Random(seed)
    out = [[0.0] * cols for _ in range(rows)]
    amp, total = 1.0, 0.0
    for octave in range(5):
        nx = cells << octave
        ny = max(2, round(nx * rows / cols * 2.0))  # nubes más anchas que altas
        lat = [[rnd.random() for _ in range(nx)] for _ in range(ny + 1)]
        xs = []
        for c in range(cols):
            f = c * nx / cols
            i = int(f)
            u = f - i
            xs.append((i, (i + 1) % nx, u * u * (3 - 2 * u)))
        for r in range(rows):
            f = r * ny / rows
            j = int(f)
            v = f - j
            v = v * v * (3 - 2 * v)
            line = [a + (b - a) * v for a, b in zip(lat[j], lat[j + 1])]
            row = out[r]
            for c, (i, k, u) in enumerate(xs):
                row[c] += amp * (line[i] + (line[k] - line[i]) * u)
        total += amp
        amp *= 0.55
    return [[v / total for v in row] for row in out]

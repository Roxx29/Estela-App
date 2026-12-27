"""Tormenta: rayos sobre cada palabra, nubes y agenda de destellos (lógica, sin Qt).

Lo de la letra sale de la posición de la canción (pausa y saltos sin tirones) y todo es determinista.
"""
import colorsys
import math
import random

from .effects import bump, clamp, out_cubic, out_quint, smooth, stagger

SIZE, SIZE_MIN = 0.125, 0.062  # cuerpo de letra (·alto)
MIDDLE, HORIZON = 0.52, 0.79  # centro de la letra y horizonte (·alto)
MIN_GAP = 0.34  # s entre rayos: nunca más de 3 destellos por segundo
GHOST, SUNG = 0.50, 0.74  # opacidad de la palabra pendiente (gris frío) y cantada
PEND = (196, 206, 228)  # gris frío de las pendientes (no se tiñen con la carátula)
COOL = 0.9  # s que tarda en enfriarse del blanco al color de la carátula
BOLT_LIFE = 0.55
ARC_STEP = 0.07  # s entre semillas del arco eléctrico
DROP_AT = (0.0, 0.13, 0.27)  # los 3 rayos del drop
DROP_QUIET = 1.0  # s tras el drop sin rayos de palabra
BEAT_ALPHA = 0.15  # tope de la iluminación de las nubes


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(color de la voz principal, color de la 2.ª voz). Portada gris o negra: relámpago frío #9FB7FF."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.625, 0.85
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


PRE = 0.1  # s de anticipación: la pendiente se carga antes del rayo


def word(tw, dur):
    """(opacidad, incandescencia 0..1) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return GHOST + (0.8 - GHOST) * smooth((tw + PRE) / PRE), 0.0
    heat = (1 - _clamp(tw / COOL)) ** 1.5
    a = 1.0
    if tw > dur:
        k = _clamp((tw - dur) / 0.3)
        a, heat = 1 + (SUNG - 1) * k, heat * (1 - k)
    return a, heat


def scale(tw, dur):
    """Escala de la palabra: se encoge a 0,96 al cargarse (anticipación), salta a 1,02 al caer el rayo y asienta."""
    if tw < 0:
        return 1 - 0.04 * smooth((tw + PRE) / PRE)
    s = 0.96 + 0.06 * out_quint(tw / 0.2)
    return s - 0.02 * smooth((tw - dur) / 0.25) if tw > dur else s


def arc(seed, n=14):
    """Alturas -1..1 del arco bajo la palabra; los extremos quietos."""
    rnd = random.Random(seed)
    return [0.0] + [rnd.uniform(-1, 1) for _ in range(n - 1)] + [0.0]


def wash(a_old):
    """Línea vieja con su alfa de cruce (arc.crossfade = (1−k)²): (caída en em, estirado). La lluvia se la lleva."""
    k = 1 - math.sqrt(clamp(a_old))
    return 0.1 + 0.25 * out_quint(k), 1 + 0.35 * k


LEAVE = 0.2  # s: para el cruce, la línea vieja acaba como tarde esto antes de la nueva (ya se ha ido al entrar)
ENTER, SPAN = 0.16, 0.14  # entrada de cada palabra y escalonado total: la línea entera en ≤ 0,30 s


def enter(age, i, n):
    """(subida en em, alfa 0..1) de la palabra i de n en la entrada de la línea (age desde que empieza a verse)."""
    e = out_quint((age - stagger(i, n, min(SPAN, 0.07 * max(0, n - 1)))) / ENTER)
    return 0.2 * (1 - e), e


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


# --- escena: la tormenta crece y se aleja con la canción (arc.py) ---
FLASH, FLASH_TOP = 0.07, 0.16  # relámpago del cambio de línea: 70 ms, como mucho al 16 % (tope de la guía 0,18)
SHAKE = 0.3  # s que tarda en calmarse el trueno


def scene(lift, chorus, drop, kick, outro):
    """Cómo está la tormenta según la parte de la canción (0..1 salvo lo indicado).

    rain: lluvia lejana. pour: aguacero cercano (estribillo). speed: viento de las nubes (×). lit: luz de las nubes
    al golpe. far_bolts: rayos de fondo cada 4 golpes (estribillo). clear: claro con estrellas del final.
    beam: el faro lejano. veil: velo tras la letra.
    """
    return {"rain": _clamp(0.35 + 0.65 * lift - 0.4 * outro),
            "pour": _clamp(1.4 * max(chorus, drop) - 0.3 + 0.3 * lift - outro),
            "speed": 0.6 + 1.6 * _clamp(lift),
            "lit": BEAT_ALPHA * (0.6 + 0.8 * _clamp(lift + kick * 0.5)),
            "far_bolts": chorus > 0.5 and outro < 0.5,
            "clear": _clamp(outro),
            "beam": _clamp(0.5 + 0.5 * lift),
            "veil": 0.30 + 0.25 * _clamp(lift)}


def flash(age):
    """Relámpago a pantalla completa al cambiar de línea (opacidad, ≤ FLASH_TOP)."""
    if not 0 <= age < FLASH + 0.08:
        return 0.0
    return FLASH_TOP * (age / 0.015 if age < 0.015 else (1 - (age - 0.015) / (FLASH + 0.065)) ** 2)


def shake(age, amp):
    """Trueno: desplazamiento (·ancho) que tiembla y se amortigua en SHAKE s."""
    if not 0 <= age < SHAKE:
        return 0.0
    return amp * (1 - age / SHAKE) ** 2 * math.sin(age * 75)


def advance(phase, last, pos, speed):
    """Fase de deriva que avanza con la posición de la canción (en pausa quieta; un salto no la dispara)."""
    return phase + max(0.0, min(0.1, pos - last)) * speed


def beam(pos):
    """Ángulo (rad) del haz del faro lejano: gira despacio; 0 = hacia la derecha."""
    return (0.55 * pos) % math.tau


def sky(c1):
    """(noche, acero, panza, luz) del cielo: gris azulado fijo con ≤ 15 % del acento (los verdes, ≤ 6 %: nada oliva)."""
    h = colorsys.rgb_to_hls(*(c / 255 for c in c1))[0] * 360
    f = 0.06 if 40 <= h <= 160 else 0.15

    def m(rgb, k=1.0):
        return tuple(round(a + (b - a) * f * k) for a, b in zip(rgb, c1))
    return m((6, 8, 16), 0.6), m((30, 38, 58)), m((70, 84, 118)), m((196, 212, 255), 0.8)


SIGN = 1.6  # s que dura el momento firma


def signature(age):
    """Momento firma del drop, «Silueta contra el cielo», en función de los segundos desde el drop.

    rain: velocidad de la lluvia (×; se para en la recogida). lit: nubes iluminadas por dentro (≤ 0,5).
    sil: horizonte y faro en negro puro, a contraluz. back: claridad tras el horizonte. flash: fogonazo de pantalla
    (≤ 0,18, solo 2 fotogramas). gust: ráfaga lateral de la cola. gather: recogida (0..1).
    """
    z = {"rain": 1.0, "lit": 0.0, "sil": 0.0, "back": 0.0, "flash": 0.0, "gust": 0.0, "gather": 0.0}
    if not 0 <= age < SIGN:
        return z
    if age < 0.12:  # recogida: la lluvia se para y la escena contiene el aliento
        k = out_cubic(age / 0.07)
        z.update(rain=1 - 0.8 * k, gather=smooth(age / 0.12))
        return z
    t = age - 0.12
    # relámpago de nubes: dos fogonazos (2 fotogramas y un rebote más flojo a 0,1 s) y luego se apaga
    flick = 1.0 if t < 0.035 else 0.35 if t < 0.075 else 0.85 if t < 0.11 else 0.85 * (1 - smooth((t - 0.11) / 1.3))
    sil = 1.0 if t < 0.75 else 1 - smooth((t - 0.75) / 0.6)
    z.update(rain=0.2 + 0.8 * smooth(t / 0.25) + 0.6 * bump(t / 1.2), lit=0.5 * flick, sil=sil,
             back=0.75 * flick + 0.3 * sil, flash=0.18 if t < 0.035 else 0.0,
             gust=bump(clamp((t - 0.1) / 1.2)))
    return z

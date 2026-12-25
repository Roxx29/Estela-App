"""Cómic: cada línea es una viñeta que se estampa sobre una página nocturna (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones).
"""
import colorsys
import math
import random

STAMP, LEAVE = 0.16, 0.16  # la viñeta cae (1,3 → 1,0) y la anterior sale por la izquierda, ya transparente
HOP, FADE = 0.28, 0.25  # salto de la palabra y apagado del color vivo al terminar
BURST, DROP = 0.30, 0.95  # líneas de velocidad del golpe y estrella del drop
FLASH_GAP = 0.34  # como mucho 3 estallidos por segundo
SIZE, SIZE_MIN, SIZE_FLOOR = 0.148, 0.09, 0.035  # cuerpo de letra (·alto)
ONOMATOPEIAS = ("¡PUM!", "¡ZAS!", "¡BUM!", "¡PLAS!")
YELLOW, CYAN = (255, 222, 33), (70, 236, 255)


def _clamp(v):
    return max(0.0, min(1.0, v))


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def tones(rgb):
    """(color de la viñeta, color de la 2.ª voz, color vivo de la palabra) a partir de la carátula."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, s = 0.71, 0.70  # portada gris o negra: violeta eléctrico
    s = min(0.88, max(0.65, s))
    pop = CYAN if 30 <= (h % 1.0) * 360 <= 85 else YELLOW  # sobre viñeta amarilla el amarillo no destaca
    return _rgb(h, 0.36, s), _rgb(h + 0.62, 0.38, s), pop


def out_back(t):
    """0→1 pasándose un 10 % y volviendo."""
    t = _clamp(t) - 1
    return 1 + 2.70158 * t ** 3 + 1.70158 * t ** 2


def tilt(idx):
    """Giro final de la viñeta en grados: alterna de lado, nunca más de 3."""
    return (1 if idx % 2 else -1) * (1.2 + 1.6 * random.Random(idx * 7 + 1).random())


def stamp(age):
    """(escala, giro extra en grados, opacidad) de la viñeta que se estampa."""
    k = out_back(age / STAMP)
    return 1.3 - 0.3 * k, 3.0 * (1 - k), _clamp(0.35 + age / 0.06)


def leave(age):
    """(avance 0..1 hacia la izquierda, opacidad) de la viñeta que se va; None si ya salió."""
    if not 0 <= age < LEAVE:
        return None
    t = age / LEAVE
    return t * t, 1 - t


def word(tw, dur):
    """(relleno 0..1, fuerza del color vivo 0..1, salto en em, escala) de una palabra que empezó hace tw segundos."""
    if tw < 0:
        return 0.0, 0.0, 0.0, 1.0
    live = 1 - _clamp((tw - dur) / FADE)
    fill = _clamp(tw / max(0.12, 0.9 * dur))
    jump = 0.17 * math.sin(math.pi * tw / HOP) if tw < HOP else 0.0
    return fill, live, jump, 1 + (0.07 * min(1.0, tw / 0.08) + 0.10 * _clamp(1 - tw / HOP)) * live


def burst(age):
    """Fuerza 0..1 de las líneas de velocidad tras un golpe."""
    return (1 - age / BURST) ** 2 if 0 <= age < BURST else 0.0


def drop(age):
    """(escala, opacidad) de la estrella del drop, o None."""
    if not 0 <= age < DROP:
        return None
    return 0.3 + 0.7 * out_back(age / 0.2), _clamp((DROP - age) / 0.22)


def star(spikes, inner, seed):
    """Puntos (x, y) de una estrella irregular de radio ~1."""
    rnd = random.Random(seed)
    out = []
    for k in range(2 * spikes):
        a = math.pi * k / spikes
        r = rnd.uniform(0.84, 1.0) if k % 2 == 0 else inner * rnd.uniform(0.92, 1.08)
        out.append((r * math.cos(a), r * math.sin(a)))
    return out

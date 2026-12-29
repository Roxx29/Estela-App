"""Modo sin letra (canción sin letra e instrumentales largos), sin Qt.

El título y el artista entran en el modelo como líneas de letra: cada estilo los pinta con su tipografía, su
animación y su momento firma sin saber que no son letra. Cada estilo solo dibuja la carátula y el visualizador
(vistas.solo). Tramos "solo" = dónde está activo el modo.
"""
import math

from . import effects, layout, lyrics, ttml

CYCLE, ARTIST_AT, BLANK_AT = 8.0, 4.0, 7.95  # s: título, artista y fin de estrofa en cada vuelta
SHOW = 2.4  # s que tarda en cantarse cada línea
FADE = 0.8  # s: entrar y salir del modo
UNKNOWN = 900.0  # s: canción sin duración conocida


def _line(t, text):
    words = ttml.spread(t, t + SHOW, text.split())
    return {"t": t, "end": words[-1][1] if words else t, "agent": None, "words": words}


def _fill(a, b, title, artist, edge):
    """Líneas de relleno en [a, b); con edge, una línea vacía cierra la estrofa anterior."""
    out = [_line(a - 0.1, "")] if edge else []
    t = a
    while t + SHOW <= b:
        out.append(_line(t, title))
        if artist and t + ARTIST_AT + SHOW <= b:
            out.append(_line(t + ARTIST_AT, artist))
        out.append(_line(min(t + BLANK_AT, b), ""))
        t += CYCLE
    return out


def fill(model, title, artist, duration, allow_empty=True):
    """(modelo completado, tramos solo [(desde, hasta)]). Sin título o sin nada que rellenar: el mismo modelo.

    allow_empty=False mientras se busca la letra: sin letra no se rellena (evita el parpadeo).
    """
    title, artist = lyrics.clean(title or "", artist or "")
    if not title:
        return model, []
    sung = [line for line in model if line["words"]]
    if not sung:
        if not allow_empty:
            return model, []
        end = duration + CYCLE if duration else UNKNOWN
        return _fill(0.0, end, title, artist, False), [(-1e9, 1e9)]
    spans = [(a + 2.0 if a else 0.0, b - 1.5) for a, b in layout.breaks(model, 12.0)]
    last = max(line["end"] for line in sung)
    if duration and duration - last >= 12.0:  # final instrumental
        spans.append((last + 2.0, 1e9))
    extra = []
    for a, b in spans:
        extra += _fill(a, b if b < 1e9 else duration + CYCLE, title, artist, a > 0)
    if not extra:
        return model, []
    return sorted(model + extra, key=lambda line: line["t"]), spans


def level(spans, pos):
    """0..1: cuánto está puesto el modo en `pos` (rampa de FADE s en los bordes; solo depende de la posición)."""
    for a, b in spans:
        if a <= pos <= b:
            x = min(1.0, (b - pos) / FADE, 1.0 if a <= 0 else (pos - a) / FADE)
            return x * x * (3 - 2 * x)
    return 0.0


def levels(n, pos, energy, beat, drop=0.0):
    """n alturas 0..1 para el visualizador (graves a la izquierda), sin espectro: energía, golpes y posición.

    En pausa la posición no avanza y los golpes se apagan: queda quieto.
    """
    out = []
    for i in range(n):
        f = i / max(1, n - 1)
        wave = abs(math.sin(pos * (2.3 + 3.1 * effects.jit(i)) + 6.3 * effects.jit(i, 1)))
        v = (0.06 + 0.04 * wave + energy * (0.25 + 0.6 * wave) * (1 - 0.3 * f)
             + beat * 0.45 * (1 - f) ** 1.5 + drop * 0.3 * (0.5 + 0.5 * wave))
        out.append(max(0.0, min(1.0, v)))
    return out

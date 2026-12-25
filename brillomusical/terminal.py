"""Terminal: la letra se teclea en una consola de fósforo de un monitor CRT antiguo (sin Qt).

Todo sale de la posición de la canción (tiempo desde la línea, desde cada palabra, desde el drop):
pausar o saltar da siempre el mismo fotograma. Cada letra tiene su instante de tecleo, repartido a lo largo
de su palabra con una pequeña irregularidad determinista (como una persona escribiendo).
"""
import colorsys

BG = (10, 13, 11)  # cristal del tubo apagado (#0A0D0B)
SIZE, X, Y = 0.06, 0.07, 0.55  # letra (·alto), margen izquierdo (·ancho), centro de la línea que suena (·alto)
LEVELS = (1.0, 0.55, 0.36, 0.25)  # opacidad: la que suena y las tres anteriores (la siguiente no se ve)
TYPED = 0.75  # en la línea que suena: palabras ya escritas (la que se teclea va al 100 %)
HEAT = 0.4  # s que tarda una letra recién tecleada en pasar de blanco caliente al color del fósforo
SCROLL = 0.25  # s del scroll de consola (×0,6 en líneas cortas, rap)
STAGGER = 0.04  # s entre el apagado de una línea anterior y la siguiente
TYPE_FILL, TYPE_MAX = 0.8, 1.0  # el tecleo de una palabra ocupa el 80 % de lo que dura (contando como mucho 1 s)
PROMPT, PROMPT_V2 = "> ", "» "  # voz principal y segunda voz (dúo)
GREEN_HUE = 0.36  # portada gris: fósforo verde clásico


def _clamp(v):
    return max(0.0, min(1.0, v))


def _out_cubic(t):
    return 1 - (1 - t) ** 3


def _in_cubic(t):
    return t ** 3


def _rand(seed, k):
    """0..1 determinista por (semilla, índice)."""
    return (((seed * 31 + k) * 2654435761) >> 8 & 1023) / 1023


def phosphor(rgb):
    """Color del fósforo: la portada a luminosidad 0,70 y saturación 0,55 (más apagado que Neón)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.08:  # portada gris o en blanco y negro: el verde de los monitores de siempre
        h = GREEN_HUE
    r, g, b = colorsys.hls_to_rgb(h, 0.70, 0.55)
    return round(r * 255), round(g * 255), round(b * 255)


def hot(rgb):
    """Blanco caliente de una letra recién encendida: el fósforo casi saturado a blanco."""
    return tuple(round(c + (255 - c) * 0.72) for c in rgb)


def wrap(text, cols, indent=2):
    """Parte `text` en filas de como mucho `cols` caracteres, por espacios (palabras muy largas se cortan).

    Las filas de continuación van sangradas `indent` columnas (debajo del texto, no del prompt).
    Devuelve [(inicio, fin)] índices sobre `text`; el espacio del corte queda al final de la fila.
    """
    cols = max(4, cols)
    rows, i, n = [], 0, len(text)
    while i < n or not rows:
        room = cols - (indent if rows else 0)
        if n - i <= room:
            rows.append((i, n))
            break
        cut = text.rfind(" ", i, i + room + 1)
        end = cut + 1 if cut > i else i + room  # sin espacio: corte duro
        rows.append((i, end))
        i = end
    return rows


def char_times(start, end, times, words, seed, prefix=2):
    """Instante en que se teclea cada carácter de prefijo + " ".join(words).

    El prefijo ya está escrito al empezar la línea. Las letras de cada palabra (y el espacio que la sigue) se
    reparten en el 80 % de lo que dura la palabra, con pasos de ancho irregular: siempre crecientes.
    """
    out = [start - 1.0] * prefix
    k = 0
    for i, word in enumerate(words):
        t0 = times[i] if i < len(times) else end
        t1 = times[i + 1] if i + 1 < len(times) else end
        typ = TYPE_FILL * min(max(0.0, t1 - t0), TYPE_MAX)
        token = word + (" " if i + 1 < len(words) else "")
        steps = [0.55 + 0.9 * _rand(seed, k + j) for j in range(len(token))]
        total, acc = sum(steps), 0.0
        for st in steps:
            out.append(t0 + typ * acc / total)
            acc += st
        k += len(token)
    return out


def heat(age):
    """Cuánto blanco caliente le queda a una letra tecleada hace `age` s (persistencia del fósforo)."""
    if age < 0 or age >= HEAT:
        return 0.0
    return (1 - age / HEAT) ** 2


def cursor_on(pos, last, nxt):
    """¿Se ve el cursor? Fijo mientras teclea; si espera, parpadea a 1 Hz (encendido al empezar a esperar).

    last: instante de la última letra tecleada; nxt: el de la siguiente (None si ya no quedan).
    """
    if nxt is not None and nxt - pos < 0.3:
        return True
    return (pos - last) % 1.0 < 0.55


def scroll(age, short=False):
    """Avance del scroll de consola al entrar una línea (0 = recién entrada, 1 = asentada)."""
    return _out_cubic(_clamp(age / (SCROLL * (0.6 if short else 1.0))))


def level(j, age, short=False):
    """Opacidad de la línea que está `j` puestos por encima de la que suena (0 = la que suena)."""
    if j <= 0:
        return 1.0
    k = _out_cubic(_clamp((age - STAGGER * (j - 1)) / (SCROLL * (0.6 if short else 1.0))))
    a = LEVELS[j - 1] if j - 1 < len(LEVELS) else 0.0
    b = LEVELS[j] if j < len(LEVELS) else 0.0
    return a + (b - a) * k


def reset(dt):
    """Reinicio del CRT tras el drop: (alto de la imagen 0..1, brillo de la raya central 0..1). Dura 0,30 s.

    La imagen se encoge a una raya horizontal (0,07 s, in_cubic), la raya brilla 0,03 s y se vuelve a abrir
    (0,20 s, out_cubic): el texto queda oculto menos de 120 ms. Un solo destello fino, nunca a pantalla completa.
    """
    if dt < 0 or dt >= 0.30:
        return 1.0, 0.0
    if dt < 0.07:
        k = _in_cubic(dt / 0.07)
        return 1 - 0.985 * k, k
    if dt < 0.10:
        return 0.015, 1.0
    k = _out_cubic((dt - 0.10) / 0.20)
    return 0.015 + 0.985 * k, 1 - k


def word_span(prefix, words, times, pos):
    """(inicio, fin) en caracteres de la palabra que se está cantando en `pos`; None si aún no empezó ninguna."""
    i = sum(1 for t in times[:len(words)] if t <= pos) - 1
    if i < 0:
        return None
    start = prefix + sum(len(wd) + 1 for wd in words[:i])
    return start, start + len(words[i])


def band(pos):
    """Altura (·alto) de la banda de refresco, que baja despacio: una pasada cada 9 s."""
    return (pos / 9.0) % 1.0 * 1.3 - 0.15


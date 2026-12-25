"""Polvo: la letra es polvo de luz que se junta en cada palabra al cantarse y luego se deshace con el viento (sin Qt).

Todo sale de la posición de la canción (tiempo desde la palabra, desde el inicio y el fin de la línea, desde
el drop): pausar o saltar da siempre el mismo fotograma. Cada partícula guarda solo datos fijos (su sitio en
la palabra y unos números al azar); su posición en cada momento se calcula en forma cerrada, sin integrar.
"""
import colorsys
import math

from . import color

BG = (4, 4, 8)  # negro profundo con un punto de azul
SIZE, MIN_SIZE, ROWS = 0.125, 0.06, 2  # letra (·alto), mínimo si no cabe y filas como mucho
CENTER = 0.45  # centro vertical de la línea (·alto): deja libre la franja del dock
CAP, CAP_LIGHT, MOTES = 740, 200, 60  # partículas de letra (Alta / Ligera) y motas de fondo (solo Alta): ≤ 800
CLOUD = 0.12  # radio de la nube de una palabra pendiente (·tamaño de letra)
LINE_IN = 0.35  # la nube de la línea llega de lejos y se recoge
CONVERGE, STAGGER = 0.25, 0.08  # los puntos llegan a su sitio (out_expo) escalonados de izquierda a derecha
SHARP_DELAY, SHARP_IN, SHARP_OUT, SUNG_SHARP = 0.06, 0.12, 0.3, 0.3  # palabra nítida encima: entra, sale, resto
SUNG = 0.7  # brillo de los puntos de una palabra ya cantada (la que suena: 1)
SCATTER, WAVE = 1.2, 0.45  # vida del polvo al deshacerse y retraso de izquierda a derecha de la línea
WIND = 0.16  # recorrido del viento en la vida del polvo (·alto)
DROP = 0.6  # la línea estalla y se vuelve a formar
BEAT = 0.08  # empujón del golpe (escala de la palabra que suena)
LEVELS = 4  # tandas de dibujo por brillo
PHASES = 16  # fases de la deriva de la nube


def _clamp(v):
    return max(0.0, min(1.0, v))


def out_cubic(t):
    return 1 - (1 - t) ** 3


def in_cubic(t):
    return t ** 3


def out_expo(t):
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def vivid(rgb):
    """Color de los puntos: el de la portada vivo y claro; una portada gris da polvo plateado, no un rojo inventado."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.12:
        return (205, 210, 222)
    r, g, b = colorsys.hls_to_rgb(h, min(max(l, 0.58), 0.72), max(s, 0.75))
    return color.legible((round(r * 255), round(g * 255), round(b * 255)), BG, 4.5)  # azules: aclarados


def palette(rgb):
    """[(color, opacidad)] de cada tanda: del color de la portada (lejos de su sitio) a casi blanco (en su sitio)."""
    out = []
    for k, (f, a) in enumerate(((0.0, 0.45), (0.3, 0.65), (0.6, 0.85), (0.85, 1.0))[:LEVELS]):
        out.append((tuple(round(c + (255 - c) * f) for c in rgb), a))
    return out


def time_scale(line_dur):
    """Líneas de menos de 1 s (rap): todo un 40 % más rápido."""
    return 0.6 if line_dur < 1.0 else 1.0


def drop(dt):
    """Estallido del drop: sale rápido y vuelve despacio (0 → 1 en 0,2 s → 0 a los 0,6 s)."""
    if dt < 0 or dt >= DROP:
        return 0.0
    u = dt / DROP
    return 6.75 * u * (1 - u) ** 2  # máximo 1 en u = 1/3


def budget(counts, cap):
    """Cuántos puntos usa cada palabra para no pasar de `cap` entre todas (proporcional, al menos 1 si tiene)."""
    total = sum(counts)
    if total <= cap:
        return list(counts)
    f = cap / total
    return [min(n, max(1, int(n * f))) if n else 0 for n in counts]


def word_state(tw, dur, te, fd, beat, kt=1.0, chorus=False):
    """(brillo de sus puntos, escala del golpe, opacidad de la palabra nítida) de una palabra.

    tw: segundos desde que empieza (negativo = pendiente). dur: lo que dura. te: segundos desde el fin de la
    línea (negativo = aún no acaba). fd: estallido del drop (0..1). beat: golpe (0..1, 0 en Ligera).
    """
    if tw < 0:
        q, sharp = 1.0, 0.0
    elif tw < dur:
        q = 1.0
        sharp = out_cubic(_clamp((tw - SHARP_DELAY * kt) / (SHARP_IN * kt)))
    else:
        k = _clamp((tw - dur) / (SHARP_OUT * kt))
        q = 1 - (1 - SUNG) * k
        live = out_cubic(_clamp((tw - SHARP_DELAY * kt) / (SHARP_IN * kt)))  # muy corta: no salta a medio fundido
        sharp = live * (SUNG_SHARP + (1 - SUNG_SHARP) * (1 - in_cubic(k)))
    if te > 0:
        sharp *= 1 - in_cubic(_clamp(te / (0.7 * SHARP_OUT)))
    sharp *= 1 - (0.5 if 0 <= tw < dur else 1.0) * fd  # en el drop la que suena sigue legible
    push = 1 + BEAT * beat if 0 <= tw < dur else 1.0
    if chorus:  # coros entre paréntesis: a media luz
        q, sharp = 0.7 * q, 0.7 * sharp
    return q, push, sharp


def lift(te, dist):
    """Subida de la línea que se acaba: deja sitio a la nueva en 0,3 s (out_cubic) mientras se deshace."""
    return -dist * out_cubic(_clamp(te / 0.3)) if te > 0 else 0.0


def line_points(groups, words, line, out, mk, fixed=None):
    """Reparte los puntos visibles de una línea en `out[nivel]` (LEVELS listas) creados con mk(x, y).

    groups: por palabra, [(hx, hy, ox, oy, ph, r1, dc, dd, sx, sy, life)] — sitio en pantalla, desvío de la
    nube, fase, azar 0..1, retraso al juntarse y al deshacerse, viento (px) y vida del polvo.
    words: por palabra, (tw, brillo, escala del golpe, cx, cy). line: (age, te, fd, lcx, lcy, pos, drift, turb, kt, dy);
    dy: subida de toda la línea (lift). fixed: por palabra, sus puntos en su sitio ya creados con mk (atajo).
    Bucle caliente (~800 puntos por fotograma): todo en línea, sin llamadas a funciones propias.
    """
    age, te, fd, lcx, lcy, pos, drift, turb, kt, dy = line
    ain = _clamp(age / (LINE_IN * kt))
    spread = 1 + 6 * (1 - ain) ** 3  # la nube entra desde más lejos y se recoge
    conv = CONVERGE * kt
    top = LEVELS - 0.001
    sin = math.sin
    # deriva de la nube por fase (PHASES fases): 2 senos por fase y fotograma, no por partícula
    sx_tab = [drift * sin(0.7 * pos + j * 6.2832 / PHASES) for j in range(PHASES)]
    sy_tab = [0.6 * drift * sin(0.5 * pos + j * 12.566 / PHASES) for j in range(PHASES)]
    blow = 1.3 * fd
    settled = ain >= 1 and not fd and te <= 0  # la línea quieta: las palabras ya formadas no se recalculan
    for wi, (parts, (tw, qw, push, wcx, wcy)) in enumerate(zip(groups, words)):
        if fixed is not None and settled and push == 1.0 and tw - STAGGER >= conv:
            out[int(qw * top)].extend(fixed[wi])
            continue
        for hx, hy, ox, oy, ph, r1, dc, dd, sx, sy, life in parts:
            if r1 > ain:  # entrada de la línea: el polvo aparece grano a grano
                continue
            u = (tw - dc) / conv
            if u >= 1:  # ya en su sitio (lo más común): sin calcular la nube
                x, y, q = hx, hy, qw
            else:
                j = int(r1 * PHASES)
                cx = hx + ox * spread + sx_tab[j]
                cy = hy + oy * spread + sy_tab[j]
                if u <= 0:
                    x, y, q = cx, cy, 0.0
                else:
                    k = 1 - 2 ** (-10 * u)
                    x, y, q = cx + (hx - cx) * k, cy + (hy - cy) * k, k * qw
            if push != 1.0:
                x, y = wcx + (x - wcx) * push, wcy + (y - wcy) * push
            if fd:
                x += (x - lcx) * blow + 2.5 * ox * fd
                y += (y - lcy) * blow + 2.5 * oy * fd
            td = te - dd
            if td > 0:
                u = td / life
                if u >= 1 or r1 > 1 - u * u:  # se va apagando grano a grano
                    continue
                d = td * (0.35 + td)  # el viento arranca suave y acelera
                x += sx * d + turb * td * sin(5.0 * td + ph)
                y += sy * d + turb * td * sin(3.7 * td + 2 * ph)
                q *= 1 - u
            out[int(q * top)].append(mk(x, y + dy))


def motes(n, w, h, pos):
    """Motas de polvo de fondo: suben despacio y se mecen (forma cerrada, del tiempo de la canción)."""
    out = []
    for i in range(n):
        a = (i * 0.618034) % 1.0
        b = (i * 0.414214 + 0.3) % 1.0
        y = (b - pos * (0.004 + 0.006 * a)) % 1.0
        x = a + 0.01 * math.sin(0.4 * pos + 6.3 * b)
        out.append((x * w, y * h))
    return out

"""Polvo de estrellas: la letra es polvo de luz que llega con el viento, se junta en cada palabra al cantarse y
el viento se la lleva (sin Qt).

Todo sale de la posición de la canción (tiempo desde la palabra, desde la entrada y la salida de la línea) o de
fases acumuladas con la posición; el drop sale de su instante y se apaga solo. Cada partícula guarda solo datos
fijos (su sitio en la palabra y unos números al azar); su posición se calcula en forma cerrada, sin integrar.

Escena (dust_view): nebulosa de 2 colores (lejos) · banda de galaxia que gira (medio) · granos con el viento
(cerca) · motas desenfocadas (delante). Momento firma del drop: «implosión y anillo».
"""
import colorsys
import math

from . import color
from .effects import clamp, out_cubic, out_quint, smooth

BG = (4, 4, 8)  # negro profundo con un punto de azul
COOL = (5, 12, 14)  # oscuro frío para mezclar verdes (con el violeta saldrían oliva)
RESERVE = (233, 184, 114)  # #E9B872: polvo dorado si la carátula es gris, negra o blanca
WARM = (255, 244, 228)  # blanco cálido de los granos brillantes
SIZE, MIN_SIZE, ROWS = 0.125, 0.06, 2  # letra (·alto), mínimo si no cabe y filas como mucho
CENTER = 0.45  # centro vertical de la línea (·alto): deja libre la franja del dock
CAP, CAP_LIGHT = 620, 200  # partículas de letra (Alta / Ligera)
CLOUD = 0.12  # radio de la nube de una palabra pendiente (·tamaño de letra)
LINE_IN = 0.3  # la línea entra grano a grano
CONVERGE, STAGGER = 0.28, 0.08  # los granos llegan a su sitio (out_quint) escalonados de izquierda a derecha
ARRIVE, EXIT = 60.0, 40.0  # px: los granos llegan desde barlovento y el viento se lleva la línea
WIND = (0.88, -0.47)  # dirección del viento: arriba a la derecha (~28°)
PEND_SPREAD, ANTI_SPREAD = 0.8, 0.45  # nube de la pendiente y nube condensada en la anticipación
ANTI = 0.12  # s de anticipación antes de cada palabra
SHARP_DELAY, SHARP_IN, SHARP_OUT, SUNG_SHARP = 0.12, 0.1, 0.3, 0.55  # palabra nítida encima: entra, sale, resto
PEND_SHARP, ANTI_SHARP = 0.55, 0.72  # la pendiente se lee tenue bajo su polvo y se enciende al anticiparse
PENDING, SUNG = 0.22, 0.7  # brillo de los granos pendientes y de las cantadas (la que suena: 1)
ASH, ASH_LIFE = 0.12, 1.1  # fracción de granos que el viento arrastra como ceniza y su vida (s)
BEAT = 0.03  # escala de la palabra que suena con el golpe (el canal fuerte es el de los granos)
LEVELS = 4  # tandas de dibujo por brillo
PHASES = 16  # fases de la deriva de la nube
# escena
BAND, BAND2, BAND_LIGHT = 420, 200, 140  # puntos de la banda de galaxia, de la segunda (estribillo) y en Ligera
GRAINS, GRAINS_LIGHT = 120, 36  # pool de granos con el viento
RING, RING_LIGHT = 220, 70  # granos del anillo del drop
MOTES = 14  # motas grandes desenfocadas delante (solo Alta)
ORBIT, ORBIT_LIGHT = 40, 12  # motas que orbitan alrededor de la línea activa
DROP = 1.8  # s del momento firma


def _hls_rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return (round(r * 255), round(g * 255), round(b * 255))


def vivid(rgb):
    """Acento del polvo: L 0,62 y S 0,60-0,85; carátula sin color → dorado propio; verdes y amarillos girados."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 <= l <= 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
        return color.legible(_hls_rgb(h, 0.68, s), BG, 4.5)
    deg = h * 360
    if 40 <= deg < 70:
        deg -= 15  # amarillo → hacia naranja
    elif 70 <= deg < 100:
        deg += 25  # verde amarillento → hacia esmeralda (nunca oliva)
    if 70 <= deg < 170:
        deg = max(deg, 140)
    return color.legible(_hls_rgb(deg / 360, 0.62, min(0.85, max(0.6, s))), BG, 4.5)


def dark_of(accent):
    """Oscuro de mezcla de las superficies: frío para verdes y amarillos, el de fondo para el resto."""
    deg = colorsys.rgb_to_hls(*(c / 255 for c in accent))[0] * 360
    return COOL if 40 <= deg < 170 else BG


def palette(rgb):
    """[(color, opacidad)] de cada tanda: del acento (lejos de su sitio) al blanco cálido (en su sitio)."""
    return [(color.mix(rgb, WARM, f), a) for f, a in ((0.0, 0.45), (0.3, 0.65), (0.6, 0.85), (0.88, 1.0))][:LEVELS]


def time_scale(line_dur):
    """Líneas de menos de 1 s (rap): todo un 40 % más rápido."""
    return 0.6 if line_dur < 1.0 else 1.0


def budget(counts, cap):
    """Cuántos puntos usa cada palabra para no pasar de `cap` entre todas (proporcional, al menos 1 si tiene)."""
    total = sum(counts)
    if total <= cap:
        return list(counts)
    f = cap / total
    return [min(n, max(1, int(n * f))) if n else 0 for n in counts]


def split(widths, space, max_w):
    """Filas de la línea: una si cabe; si no, dos partidas en el hueco más cercano al 55 %, ≥ 2 palabras abajo."""
    n = len(widths)
    total = sum(widths) + space * (n - 1)
    if total <= max_w or n < 2:
        return [list(range(n))]
    best, cut, acc = None, 1, 0.0
    for j in range(1, n if n < 3 else n - 1):
        acc += widths[j - 1] + (space if j > 1 else 0)
        d = abs(acc - 0.55 * total)
        if best is None or d < best:
            best, cut = d, j
    return [list(range(cut)), list(range(cut, n))]


def word_state(tw, dur, beat, kt=1.0, chorus=False):
    """(brillo de sus granos, escala del golpe, opacidad de la palabra nítida, nube) de una palabra.

    tw: segundos desde que empieza (negativo = pendiente). dur: lo que dura. beat: golpe (0..1, 0 en Ligera).
    Anticipación (tw ∈ [−0,12, 0)): la nube se condensa y se enciende antes de llegar.
    """
    if tw < 0:
        a = smooth((tw + ANTI * kt) / (ANTI * kt))
        q, sharp = PENDING + (0.5 - PENDING) * a, PEND_SHARP + (ANTI_SHARP - PEND_SHARP) * a
        spread = PEND_SPREAD + (ANTI_SPREAD - PEND_SPREAD) * a
    else:
        spread = ANTI_SPREAD
        live = ANTI_SHARP + (1 - ANTI_SHARP) * out_cubic(clamp((tw - SHARP_DELAY * kt) / (SHARP_IN * kt)))
        if tw < dur:
            q, sharp = 1.0, live
        else:
            k = clamp((tw - dur) / (SHARP_OUT * kt))
            q = 1 - (1 - SUNG) * k
            sharp = live * (SUNG_SHARP + (1 - SUNG_SHARP) * (1 - k * k * k))  # muy corta: no salta a medio fundido
    push = 1 + BEAT * beat if 0 <= tw < dur else 1.0
    if chorus:  # coros entre paréntesis: a media luz
        q, sharp = 0.7 * q, 0.7 * sharp
    return q, push, sharp, spread


def exit_shift(te):
    """Lo que el viento ha llevado la línea que sale (px, en la dirección del viento): 0 → EXIT en 0,2 s."""
    return EXIT * out_quint(te / 0.2) if te > 0 else 0.0


def line_points(groups, words, line, out, mk, fixed=None, ash=None):
    """Reparte los puntos visibles de una línea en `out[nivel]` (LEVELS listas) creados con mk(x, y).

    groups: por palabra, [(hx, hy, ox, oy, ph, r1, dc, wv, sx, sy, life)]: sitio en pantalla, desvío de la
    nube, fase, azar 0..1, retraso al juntarse, peso de la estela a barlovento, viento (px/s) y vida de la ceniza.
    words: por palabra, (tw, brillo, escala del golpe, nube, cx, cy). line: (age, te, pos, drift, turb, kt);
    age: desde que la línea empieza a entrar; te: desde que empieza a salir (negativo = aún no sale).
    fixed: por palabra, sus puntos en su sitio ya creados con mk (atajo). ash: lista de la ceniza que se lleva
    el viento (una parte de los granos al salir), o None para no pintarla.
    Bucle caliente (~600 puntos por fotograma): todo en línea, sin llamadas a funciones propias.
    """
    age, te, pos, drift, turb, kt = line
    ain = clamp(age / (LINE_IN * kt))
    conv = CONVERGE * kt
    top = LEVELS - 0.001
    sin = math.sin
    wx, wy = WIND
    sx_tab = [drift * sin(0.7 * pos + j * 6.2832 / PHASES) for j in range(PHASES)]
    sy_tab = [0.6 * drift * sin(0.5 * pos + j * 12.566 / PHASES) for j in range(PHASES)]
    if te > 0:
        if te > 0.3 and ash is None:
            return
        gone = te > 0.3  # el cuerpo de la línea ya se ha ido: solo queda la ceniza
        es = EXIT * (1 - (1 - min(1.0, te / 0.2)) ** 5)
    settled = ain >= 1 and te <= 0  # la línea quieta: las palabras ya formadas no se recalculan
    for wi, (parts, (tw, qw, push, spread, wcx, wcy)) in enumerate(zip(groups, words)):
        if fixed is not None and settled and push == 1.0 and tw - STAGGER >= conv:
            out[int(qw * top)].extend(fixed[wi])
            continue
        for hx, hy, ox, oy, ph, r1, dc, wv, sx, sy, life in parts:
            if r1 > ain:  # entrada de la línea: el polvo aparece grano a grano
                continue
            u = (tw - dc) / conv
            if u >= 1:  # ya en su sitio (lo más común): sin calcular la nube
                x, y, q = hx, hy, qw
            else:
                j = int(r1 * PHASES)
                back = ARRIVE * wv  # estela a barlovento: de ahí llegan los granos
                cx = hx + ox * spread + sx_tab[j] - wx * back
                cy = hy + oy * spread + sy_tab[j] - wy * back
                if u <= 0:
                    x, y, q = cx, cy, qw
                else:
                    k = 1 - (1 - u) ** 5
                    x, y, q = cx + (hx - cx) * k, cy + (hy - cy) * k, qw
            if push != 1.0:
                x, y = wcx + (x - wcx) * push, wcy + (y - wcy) * push
            if te > 0:
                if r1 < ASH:  # ceniza: el viento la arrastra y se apaga grano a grano
                    v = te / life
                    if ash is None or v >= 1:
                        continue
                    d = te * (0.35 + te)
                    ash.append(mk(x + sx * d + turb * te * sin(5.0 * te + ph) + wx * es,
                                  y + sy * d + turb * te * sin(3.7 * te + 2 * ph) + wy * es))
                    continue
                if gone:
                    continue
                f = es * (0.7 + 0.6 * (ph / 6.2832))
                x, y = x + wx * f, y + wy * f
            out[int(q * top)].append(mk(x, y))


# --- escena ---------------------------------------------------------------------------------------------

def _h(i, k):
    """Azar determinista e independiente por (índice, canal): jit con otra sal sale correlado y alinea los puntos."""
    return (math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1.0


def drop_pull(dt):
    """Implosión y onda: fracción que se acercan (−) o se alejan (+) del centro de la línea los granos de la
    escena. 0-0,12 s recogida (−15 %), 0,12-0,40 s impacto (hasta +25 %), cola que vuelve a 0 en 1,6 s."""
    if dt < 0 or dt >= 1.6:
        return 0.0
    if dt < 0.12:
        return -0.15 * smooth(dt / 0.12)
    if dt < 0.4:
        return -0.15 + 0.4 * out_cubic((dt - 0.12) / 0.28)
    return 0.25 * (1 - out_cubic((dt - 0.4) / 1.2))


def drop_flash(dt):
    """Destello del impacto, alrededor de la línea (no a pantalla completa): ≤ 0,18 y 2 fotogramas."""
    return 0.18 if 0.12 <= dt < 0.153 else 0.0


def ring_state(dt, w):
    """(radio, achatado, opacidad, giro) del anillo del drop, o None fuera de él.

    Sale a ~900 px/s (out_cubic: 3·R/T) y frena; en la cola se achata en una galaxia elíptica que gira
    1 vuelta cada 20 s y se funde con la escena del estribillo."""
    if dt < 0.12 or dt >= DROP:
        return None
    u = (dt - 0.12) / (DROP - 0.12)
    r = 0.48 * w * out_cubic(u)
    flat = 1 - 0.66 * smooth((dt - 0.4) / 1.0)
    alpha = (smooth((dt - 0.12) / 0.05)) * (1 - smooth((dt - 1.0) / (DROP - 1.0)))
    return r, flat, alpha, 2 * math.pi * dt / 20


def ring_points(n, dt, cx, cy, w):
    """Granos del anillo del drop: [(x, y, brillante)]. Al frenar se reparten en radio (anillo → disco)."""
    s = ring_state(dt, w)
    if s is None:
        return []
    r, flat, _, rot = s
    disperse = smooth((dt - 0.35) / 1.0)
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n + 0.05 * _h(i, 1) + rot
        rr = r * (1 - disperse * 0.75 * _h(i, 3) ** 0.7) * (1 + 0.05 * _h(i, 5))
        ca, sa = math.cos(a), math.sin(a)
        out.append((cx + rr * ca, cy + rr * flat * sa, i % 3 != 0))
        if i % 2 == 0:  # eco por dentro: estela del anillo mientras corre
            re = rr * (0.9 - 0.08 * _h(i, 6))
            out.append((cx + re * ca, cy + re * flat * sa, False))
    return out


def band_points(n, phase, cx, cy, w, h, width=1.0, tilt=-0.38, salt=0):
    """Banda de galaxia: un disco muy achatado visto de canto, en diagonal, con rotación diferencial.

    phase: fase acumulada (gira con la música). width: grosor (×1,6 en el estribillo). Devuelve [(x, y, brillante)]."""
    R = 0.55 * math.hypot(w, h)
    ct, st = math.cos(tilt), math.sin(tilt)
    flat = 0.11 * width
    out = []
    for i in range(n):
        r = R * (0.03 + 0.97 * _h(i, salt + 1) ** 1.4)  # más densa en el centro
        a = 6.2832 * _h(i, salt) + phase * 0.9 / (0.35 + r / R)  # dentro gira más rápido
        x = r * math.cos(a)
        y = r * math.sin(a) * flat + (_h(i, salt + 2) - 0.5) * 0.06 * h * width
        out.append((cx + x * ct - y * st, cy + x * st + y * ct, i % 5 == 0))
    return out


def grains(n, phase, fall, w, h):
    """Granos que derivan con el viento (fase acumulada) y, en el final, caen como ceniza: [(x, y, brillante)]."""
    wx, wy = WIND
    out = []
    span = w + 60
    for i in range(n):
        a, b, c = _h(i, 21), _h(i, 22), _h(i, 23)
        sp = 0.5 + c  # unos van más deprisa (más cerca)
        x = (a * span + phase * sp * 60 * wx) % span - 30
        y = (b * (h + 60) + phase * sp * 60 * wy + fall * sp * 40 + 12 * math.sin(phase * 0.8 + 6.3 * c)) % (h + 60) - 30
        out.append((x, y, i % 4 == 0))
    return out


def orbit(n, phase, cx, cy, rx, ry):
    """Motas que orbitan alrededor de la línea (elipse rx × ry, cada una a su radio y velocidad): [(x, y, brillante)].

    phase: fase acumulada (solo avanza con la canción). Las de detrás (arriba de la elipse) van más tenues."""
    out = []
    for i in range(n):
        a, b, c = _h(i, 41), _h(i, 42), _h(i, 43)
        k = 0.85 + 0.45 * b  # radio propio: un anillo con grosor, no una línea
        ang = 6.2832 * a + phase * (0.35 + 0.5 * c) * (1 if i % 5 else -1)
        out.append((cx + rx * k * math.cos(ang), cy + ry * k * math.sin(ang) + 6 * math.sin(phase + 6.3 * c),
                    math.sin(ang) > -0.2))
    return out


def motes(n, phase, w, h):
    """Motas grandes desenfocadas de primer plano: [(x, y, tamaño 0..1)]."""
    out = []
    for i in range(n):
        a, b, c = _h(i, 31), _h(i, 32), _h(i, 33)
        x = (a * (w + 200) + phase * (20 + 30 * c)) % (w + 200) - 100
        y = b * h + 30 * math.sin(phase * 0.3 + 6.3 * a)
        out.append((x, y, c))
    return out

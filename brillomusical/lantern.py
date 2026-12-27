"""Farolillos: noche de festival junto al río; cada palabra va dentro de un farolillo de papel (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones); el cielo avanza por fase
acumulada (advance) y solo el golpe y la «suelta masiva» del drop dependen del reloj, y se apagan solos.
"""
import colorsys
import math

from . import kinetic
from .color import contrast
from .effects import bump, clamp, out_cubic, out_quint, smooth, stagger
from .vinyl import split_rows

WARM = (255, 168, 72)  # llama: siempre cálida, sea cual sea la carátula
RESERVE = (255, 154, 60)  # #FF9A3C: tono propio con carátula gris, negra o blanca
AMBER = (255, 132, 44)  # tinte del cielo en el drop (más rojo que la llama: sobre el cielo frío no da caqui)
NIGHT, COLD = (5, 6, 16), (5, 12, 14)  # oscuro violeta y oscuro frío (verdes y amarillos: sin oliva)
CREAM = (244, 230, 204)

SIZE, SIZE_MIN = 0.088, 0.05  # cuerpo de letra (·alto)
BODY_H, BODY_PAD, ASPECT = 2.15, 0.55, 1.3  # farolillo: alto y relleno (·cuerpo); las palabras cortas, 1:1,3 (más alto que ancho)
GAP, ROW_GAP = 0.40, 0.70  # hueco entre farolillos y entre filas (·cuerpo de letra)
TEXT_Y, MAX_W = 0.45, 0.86  # centro de la letra (·alto) y ancho útil (·ancho libre)

ANTICIP, IGNITE, RISE_T, COOL = 0.12, 0.12, 0.22, 0.25  # se agacha, prende, sube y se templa (s)
WAIT_A, SUNG_A = 0.72, 0.62  # opacidad del farolillo apagado y del ya cantado
DRIFT = 0.005  # la línea sube despacio mientras suena (·alto por segundo)
ENTER, ENTER_RISE, EXIT_RISE = 0.18, 0.35, 0.40  # entrada por palabra (s), bajada inicial y subida al salir (·em)
FLICKER, BEAT_FLAME = 0.32, 0.15  # golpe: parpadeo de todas las llamas (+15 %)

def hash01(i, salt=0):
    """Aleatorio determinista 0..1 sin patrones visibles (effects.jit en fila forma líneas con muchos elementos)."""
    return math.sin(i * 12.9898 + salt * 78.233) * 43758.5453 % 1.0


# capas del cielo: (cuántos, tamaño ·alto, velocidad ·alto/s, opacidad); de lejos a cerca. Estrofa ~30, estribillo 60.
LAYERS = ((34, 0.011, 0.010, 0.45), (17, 0.019, 0.018, 0.65), (9, 0.031, 0.028, 0.82))
SKY = [[(hash01(k * 97 + i, 1), hash01(k * 97 + i, 2), math.tau * hash01(i, 3)) for i in range(n)] for k, (n, *_) in enumerate(LAYERS)]

# drop, «suelta masiva»: 90 farolillos suben desde el río en 3 capas (velocidades 1, 0,6 y 0,35)
SWARM_N, SWARM_LIFE, SWARM_REACH = 90, 3.4, 0.62
SWARM_SPEED = (1.0, 0.6, 0.35)
SWARM_SIZE = (1.0, 0.62, 0.40)  # la capa rápida es la más cercana (más grande)
GATHER, IMPACT, TAIL = 0.12, 0.40, 1.6  # fases del drop (s desde drop_t)
BANK = 0.925  # orilla del río (·alto)


def hue(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0] * 360


def tones(rgb):
    """Acento: L 0,55-0,64 y S 0,65-0,85. Amarillo gira −15° a naranja; verde-amarillo, a esmeralda (sin oliva)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    deg = h * 360
    if 40 <= deg < 62:
        deg -= 15
    elif 62 <= deg < 100:
        deg = 130 + 15 * (deg - 62) / 38
    elif 100 <= deg <= 160:
        deg = max(deg, 130)
    r, g, b = colorsys.hls_to_rgb(deg / 360, min(0.64, max(0.55, l)), min(0.85, max(0.65, s)))
    return round(r * 255), round(g * 255), round(b * 255)


def _turn(deg):
    """Giro de matiz al oscurecer: amarillos y naranjas −15° (sin marrón), verde-amarillo a esmeralda (sin oliva)."""
    if 25 <= deg < 62:
        return deg - 15
    if 62 <= deg < 100:
        return 130 + 15 * (deg - 62) / 38
    return max(deg, 130) if 100 <= deg <= 160 else deg


def lit_paper(accent, ink=(255, 255, 255), need=4.6):
    """Papel encendido: el acento oscurecido en HLS (con giro de matiz y saturación alta) hasta que la letra blanca
    tenga ≥ 4,6:1. Oscurecer mezclando con negro daba marrón con las carátulas claras y oliva con las verdes."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in accent))
    h = _turn(h * 360) / 360
    for k in range(40):
        rgb = tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, l * (1 - k / 50), max(0.72, s)))
        if contrast(rgb, ink) >= need:
            return rgb
    return rgb


def shade(accent):
    """Oscuro de las superficies grandes: el frío con verdes y amarillos (40°-170°), el violeta con el resto."""
    return COLD if 40 <= hue(accent) <= 170 else NIGHT


def surface(accent, f):
    """Superficie grande: el oscuro con como mucho un 22 % del acento (no tiñe la escena)."""
    s, deg = shade(accent), hue(accent)
    if 25 <= deg < 62:  # amarillo sobre el oscuro frío da oliva: la superficie va girada hacia el ámbar
        accent = tuple(round(c * 255) for c in colorsys.hls_to_rgb(_turn(deg) / 360, 0.5, 0.8))
    return tuple(round(x + (y - x) * min(f, 0.22)) for x, y in zip(s, accent))


def haze(accent):
    """Resplandor del festival en el horizonte: cálido, salvo con verdes (esmeralda: cálido + verde = caqui)."""
    return accent if shade(accent) == COLD else WARM


def papers(accent):
    """(papel apagado, tinta apagada): papel del acento a L 0,30 poco saturado y letra crema."""
    h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in accent))
    r, g, b = colorsys.hls_to_rgb(_turn(h * 360) / 360, 0.30, min(0.45, s))
    paper = round(r * 255), round(g * 255), round(b * 255)
    return paper, tuple(round(x + (y - x) * 0.78) for x, y in zip(paper, CREAM))


def fit(unit_widths, bgs, avail, h):
    """Colocación de la línea: (cuerpo de letra, [(cx, cy, ancho, alto, escala) por palabra]).

    unit_widths: ancho de cada palabra con letra de 1 px. Dos filas como mucho, partidas cerca del 55 % y sin palabra
    sola abajo (vinyl.split_rows); si no cabe, la letra baja un 8 %. Coros más pequeños; una palabra enorme se encoge.
    """
    scale = [0.74 if b else 1.0 for b in bgs]
    maxw = MAX_W * avail
    px = SIZE * h
    while True:
        widths = [max(u * px + 2 * BODY_PAD * px, BODY_H * px / ASPECT) * s for u, s in zip(unit_widths, scale)]
        rows = split_rows(widths, GAP * px, maxw)
        if rows is not None or px <= SIZE_MIN * h:
            break
        px = max(SIZE_MIN * h, px * 0.92)
    shrink = [min(1.0, maxw / x) if x else 1.0 for x in widths]
    scale = [s * k for s, k in zip(scale, shrink)]
    widths = [x * k for x, k in zip(widths, shrink)]
    if rows is None:
        rows = kinetic.wrap(widths, GAP * px, maxw)
    row_h = (BODY_H + ROW_GAP) * px
    boxes = [None] * len(widths)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - GAP * px * (len(row) - 1)) / 2
        cy = TEXT_Y * h + (r - (len(rows) - 1) / 2) * row_h
        for i in row:
            boxes[i] = (x + widths[i] / 2, cy, widths[i], BODY_H * px * scale[i], scale[i])
            x += widths[i] + GAP * px
    return px, boxes


def word(tw, dur):
    """(encendido, templado, escala, desplazamiento ·em) de una palabra que empezó hace tw s y dura dur.

    Antes de sonar se agacha (escala 0,96 y baja 0,04 em: va a subir); prende en 0,12 s, sube 0,14 em y crece al
    4 % en 0,22 s; al acabar se templa en 0,25 s y vuelve a su sitio.
    """
    pre = 0.06 if dur < 0.15 else ANTICIP
    if tw < -pre:
        return 0.0, 0.0, 1.0, 0.0
    if tw < 0:
        k = smooth((tw + pre) / pre)
        return 0.0, 0.0, 1 - 0.04 * k, 0.04 * k
    cool = smooth((tw - dur) / COOL)
    up = out_quint(tw / RISE_T) * (1 - cool)
    return out_quint(tw / IGNITE), cool, 1 + 0.04 * up, -0.14 * up


def glow_scale(tw):
    """Resplandor de la llama, de dentro afuera: 0,4 → 1,15 en 0,12 s y asienta en 1 (0 antes de empezar)."""
    if tw < 0:
        return 0.0
    if tw < IGNITE:
        return 0.4 + 0.75 * out_quint(tw / IGNITE)
    return 1.15 - 0.15 * smooth((tw - IGNITE) / 0.2)


def enter(age, i, n):
    """Entrada de la palabra i de n, age s después de que la línea empiece a entrar: (alfa, bajada ·em).

    Ola con huecos que se acortan (stagger); la línea entera en ≤ 0,30 s.
    """
    u = (age - stagger(i, n, min(0.12, 0.07 * (n - 1)))) / ENTER
    return smooth(u / 0.6), ENTER_RISE * (1 - out_quint(u))


def exit_rise(old_a):
    """Subida (·em) de la línea que se va, según su alfa (arc.crossfade): sube 0,4 em mientras se funde."""
    return EXIT_RISE * out_quint(1 - math.sqrt(clamp(old_a)))


def drift(age):
    """Cuánto ha subido la línea (·alto) tras `age` s sonando."""
    return DRIFT * min(max(age, 0.0), 8.0)


def bob(pos, i):
    """(vaivén horizontal, vertical) -1..1 de cada farolillo."""
    return math.sin(0.9 * pos + 1.7 * i), math.sin(1.3 * pos + 0.9 * i)


def flicker(age, seed=0.0):
    """Golpe: brillo extra de las llamas (0..1), temblón y apagándose en FLICKER s."""
    if not 0 <= age < FLICKER:
        return 0.0
    return (1 - age / FLICKER) ** 2 * (0.65 + 0.35 * math.sin(age * 70 + seed))


def sky(layer, i, phase):
    """Farolillo i de la capa del cielo: (x 0..1, y 0..1, opacidad 0..1). phase = segundos de vuelo acumulados."""
    x, y, ph = SKY[layer][i]
    y = (y - LAYERS[layer][2] * phase * (0.8 + 0.4 * x)) % 1.15 - 0.05
    return ((x + 0.012 * math.sin(0.35 * phase + ph)) % 1.0, y,
            clamp((y + 0.05) / 0.25) * clamp((0.98 - y) / 0.12) * (0.78 + 0.22 * math.sin(2.1 * phase + ph)))


def swarm(i, age):
    """Farolillo i de la suelta masiva: (x 0..1, y 0..1, capa 0..2, opacidad) o None si aún no ha salido o ya se fue.

    Salen del río en la fase de impacto (0,12-0,40 s), suben con ráfaga out_cubic y siguen frenando hasta 1,6 s;
    luego flotan despacio y se apagan.
    """
    layer = i % 3
    t = age - GATHER - 0.22 * hash01(i, 2) ** 1.5
    if not 0 <= t < SWARM_LIFE:
        return None
    sp = SWARM_SPEED[layer]
    y = BANK + 0.01 - sp * (SWARM_REACH * out_cubic(t / (TAIL - GATHER)) + 0.035 * max(0.0, t - (TAIL - GATHER)))
    y -= 0.12 * hash01(i, 4) * sp * out_cubic(t / 0.6)  # no todos llegan igual de alto
    x = hash01(i, 1) + 0.02 * math.sin(1.3 * t + 6 * hash01(i, 3)) * sp
    a = clamp(t / 0.08) * clamp((SWARM_LIFE - t) / 1.1) * clamp((y + 0.04) / 0.15)
    return x % 1.0, y, layer, a


def drop_fx(age, strength=1.0):
    """Escenario del drop: (atenuado 0..1, ventanas ×, resplandor del río 0..1, tinte ámbar 0..1).

    Recogida (0-0,12 s): la escena pierde un 15 % de luz y las ventanas del pueblo parpadean. Impacto (0,12-0,40 s):
    el río se enciende y las ventanas se avivan. Cola (hasta 1,6 s y su fundido): el cielo se tiñe de ámbar al 15 %.
    """
    if not 0 <= age < 4.0:
        return 0.0, 1.0, 0.0, 0.0
    dim = 0.15 * strength * (1 - smooth((age - GATHER) / 0.08)) * smooth(age / 0.04)
    win = (0.25 if int(age * 40) % 2 else 1.0) if age < GATHER else 1 + 0.5 * bump((age - GATHER) / 0.6)
    river = strength * bump(clamp((age - GATHER) / 0.5) ** 0.5) * (1 - smooth((age - 1.0) / 1.0))
    amber = strength * smooth((age - GATHER) / 0.35) * (1 - smooth((age - TAIL) / 1.4))
    return dim, win, river, amber


def scene(lift, chorus, kick, outro, energy=0.0):
    """Cómo está el cielo según la parte de la canción (0..1 salvo lo indicado).

    count: fracción de farolillos del cielo (estrofa ~30, estribillo 60). warm: tinte ámbar del estribillo.
    windows: luces del pueblo (se apagan en el final). flame: brillo de las llamas (golpe +15 %). shrink: en el
    final se alejan (en el estribillo, más cerca). speed: velocidad de vuelo (energía; ×0,3 en el final). dark: oscurecido del final. veil: velo.
    """
    return {"count": clamp(0.4 + 0.45 * lift + 0.4 * chorus - 0.35 * outro),
            "warm": clamp(0.55 * chorus - 0.4 * outro),
            "windows": clamp(1 - outro),
            "flame": 1.0 + BEAT_FLAME * kick,
            "shrink": (1 + 0.25 * chorus) * (1 - 0.45 * clamp(outro)),
            "speed": (0.8 + 0.5 * energy + 0.3 * chorus) * (1 - 0.7 * clamp(outro)),
            "dark": 0.3 * clamp(outro),
            "veil": 0.32 + 0.2 * clamp(lift)}


def advance(phase, dpos, v):
    """Fase acumulada: avanza solo si 0 < dpos < 0,1 (pausa y saltos no la mueven)."""
    return phase + dpos * v if 0 < dpos < 0.1 else phase

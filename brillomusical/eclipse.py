"""Eclipse: una luna negra con corona solar se desliza detrás de la palabra que suena (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción: pausa y saltos sin tirones.
Momento firma del drop: «anillo de diamante» (la corona se recoge, un punto estalla a las 2 en punto del borde
de la luna y la corona se abre a 1,6× mientras el perfil del desierto se enciende de izquierda a derecha).
"""
import colorsys
import math

from . import color
from .effects import clamp, out_cubic, out_quint, smooth, spring, stagger

NIGHT = (3, 3, 5)
WHITE = (255, 255, 255)
RESERVE = (255, 215, 160)  # #FFD7A0: corona cálida cuando la carátula es gris, negra o blanca
SIZE, SIZE_MIN, TEXT_Y, ROW = 0.14, 0.07, 0.47, 1.12  # cuerpo de letra y centro (·alto), interlineado (·cuerpo)
DISC_MIN, DISC_MAX = 0.62, 0.80  # radio del disco lunar (·cuerpo): diámetro ≈ 1,15 × alto de la letra
CORONA = 2.25  # la corona llega hasta 2,25 radios del disco
FOLLOW_R, FOLLOW_Z = 0.30, 0.8  # muelle con que la luna sigue a la palabra que suena
SUNG, PENDING = 0.55, 0.50  # opacidad del blanco: cantada y pendiente
SUNG_FADE = 0.25
ANTICIP = 0.10  # gesto previo de la palabra (s)
ENTER_SPAN, ENTER_IN, ENTER_RISE = 0.24, 0.26, 0.30  # escalonado de la línea, entrada por palabra, subida (·cuerpo)
EXIT_RISE = 0.18  # la vieja sube un poco al irse (·cuerpo)
BEAT_GROW, BEAT_GLOW = 0.04, 0.15  # golpe: la corona crece un 4 % y destella un 15 %
DROP_LIFE = 1.6
POP = 0.26  # la palabra que empieza asoma a ~1,06 y asienta (out_back)
SPIN = 6.0  # grados por segundo de canción que giran los rayos
DIAMOND_ANG = -math.radians(30)  # las 2 en punto del borde de la luna


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _rgb(h, l, s):
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(h % 1.0, l, s))


def _tone(rgb):
    """Corona del acento: L 0,62 y S ≥ 0,7; verdes hacia esmeralda (nada de oliva); gris → reserva cálida."""
    h, l, s = _hls(rgb)
    if s < 0.18 or not 0.04 < l < 0.97:
        h, _, s = _hls(RESERVE)
    deg = h * 360
    if 70 <= deg <= 160:  # verde y verde-amarillo: esmeralda
        deg += (145 - deg) * 0.6
    elif 40 <= deg < 70:  # amarillo: algo más naranja, que no ensucie
        deg -= 12
    return _rgb(deg / 360, 0.62, min(0.9, max(0.7, s)))


def tones(rgb, second=None):
    """(color de la corona, color del halo de la 2.ª voz)."""
    c1 = _tone(rgb)
    if second and _hls(second)[2] >= 0.18 and abs(_hls(second)[0] - _hls(rgb)[0]) > 0.06:
        return c1, _tone(second)
    h, _, s = _hls(c1)
    return c1, _rgb(h + 150 / 360, 0.62, max(0.7, s))


def peak_alpha(rgb, bg=NIGHT, top=0.8):
    """Opacidad máxima de la corona para que el blanco encima siga a ≥ 4,5:1."""
    a = top
    while a > 0.2 and color.contrast(WHITE, color.mix(bg, color.mix(rgb, WHITE, 0.35), a)) < 4.5:
        a -= 0.05
    return round(a, 2)


def radius(word_w, px):
    """Radio del disco lunar para una palabra de ancho word_w con cuerpo px: nunca pasa de la palabra + 8 px."""
    return min(clamp(0.12 * word_w + 0.5 * px, DISC_MIN * px, DISC_MAX * px), word_w / 2 + 8)


def ridge_y(u):
    """Alto (·alto de la capa) del perfil del desierto en u ∈ 0..1: colinas bajas y tres mesetas."""
    y = 0.845 + 0.012 * math.sin(u * 9.1) + 0.008 * math.sin(u * 23 + 1)
    for c, half, top in ((0.22, 0.05, 0.065), (0.71, 0.035, 0.045), (0.8, 0.02, 0.025)):
        d = abs(u - c)
        if d < half + 0.015:
            y -= top * min(1.0, (half + 0.015 - d) / 0.015)
    return y


def far_ridge_y(u):
    """Sierra lejana (más alta, más suave) detrás del desierto."""
    return 0.80 + 0.03 * math.sin(u * 5.3 + 0.4) + 0.018 * math.sin(u * 13.7 + 2.0) + 0.008 * math.sin(u * 31 + 1)


def follow(pos, times, centers, radii, t0, prev=None):
    """(x, y, radio) de la luna: muelle (z 0,8, 0,3 s) de palabra en palabra, encadenado sin saltos.

    Empieza en prev (la última palabra de la línea vieja) en t0, o en la primera palabra si no hay vieja.
    """
    if not times:
        return None
    x, y, r = prev if prev else centers[0] + (radii[0],)
    s, (tx, ty), tr = t0, centers[0], radii[0]
    for j in range(1, len(times)):
        if times[j] > pos:
            break
        k = spring(times[j] - s, FOLLOW_R, FOLLOW_Z)  # dónde iba cuando empieza la palabra siguiente
        x, y, r = x + (tx - x) * k, y + (ty - y) * k, r + (tr - r) * k
        s, (tx, ty), tr = times[j], centers[j], radii[j]
    k = spring(pos - s, FOLLOW_R, FOLLOW_Z)
    return x + (tx - x) * k, y + (ty - y) * k, r + (tr - r) * k


def glow_of(pos, times, ends):
    """Brillo 0..1 de la corona: tenue antes de la primera palabra, lleno mientras suena una."""
    if not times or pos < times[0]:
        return 0.45
    k = max(i for i, t in enumerate(times) if t <= pos)
    if pos < ends[k]:
        return 0.45 + 0.55 * clamp((pos - times[k]) / 0.1)
    return 1.0 - 0.4 * clamp((pos - ends[k]) / 0.4)


def word_alpha(tw, dur):
    """Opacidad del blanco de una palabra que empezó hace tw s y dura dur (sube ya en la anticipación)."""
    if tw < -ANTICIP:
        return PENDING
    if tw < 0:
        return PENDING + (1 - PENDING) * smooth((tw + ANTICIP) / ANTICIP)
    if tw < dur:
        return 1.0
    return 1.0 + (SUNG - 1.0) * smooth((tw - dur) / SUNG_FADE)


def word_scale(tw):
    """Escala de la palabra: encoge a 0,96 justo antes (anticipación) y asoma con pasada (~6 %) al sonar."""
    if -ANTICIP <= tw < 0:
        return 1 - 0.04 * smooth((tw + ANTICIP) / ANTICIP)
    if 0 <= tw < POP:
        u = tw / POP
        return 1 - 0.04 * (1 - u) ** 3 + 0.4 * u * (1 - u) ** 2  # pico ~1,05 a 1/3 y asienta en 1
    return 1.0


def word_enter(age, i, n):
    """(opacidad, bajada en cuerpos) de la palabra i de n al entrar la línea: ola de 60-90 ms, out_quint."""
    k = out_quint((age - stagger(i, n, min(ENTER_SPAN, 0.075 * max(1, n - 1)))) / ENTER_IN)
    return k, ENTER_RISE * (1 - k)


def leave_rise(a_old):
    """Subida (·cuerpo) de la línea que se va, a partir de su alfa de cruce."""
    return EXIT_RISE * out_quint(1 - math.sqrt(clamp(a_old)))


def last_fade(pos, end):
    """Última línea: se queda y se funde en 1,8 s, 1 s después de acabar."""
    return 1 - smooth((pos - end - 1.0) / 1.8)


def pulse(age):
    """Golpe (un canal: la corona): (crecimiento, destello extra), sube en 0,04 s y baja en 0,3 s."""
    if not 0 <= age < 0.34:
        return 0.0, 0.0
    k = age / 0.04 if age < 0.04 else (1 - (age - 0.04) / 0.30) ** 2
    return BEAT_GROW * k, BEAT_GLOW * k


def drop(age, strength=1.0):
    """Anillo de diamante, 1,6 s en tres fases. Devuelve dict (todo 0 fuera del drop):

    scale: factor de la corona (recogida 0,7 → cola 1,6 → 1). flare: punto de diamante 0..1. flare_s: su escala
    (0,6 → 1). turn: giro extra de las serpentinas (°). sweep: frente del perfil encendido 0..1 (izq. → der.).
    dim: luz de la escena durante la recogida (0,85..1). rays: serpentinas encendidas 0..1.
    """
    z = {"scale": 1.0, "flare": 0.0, "flare_s": 0.6, "turn": 0.0, "sweep": 0.0, "dim": 1.0, "rays": 0.0}
    if not 0 <= age < DROP_LIFE or strength <= 0:
        return z
    s = strength
    if age < 0.12:  # recogida: la corona se contrae y la escena baja un 15 %
        k = smooth(age / 0.12)
        z["scale"] = 1 - 0.3 * k * s
        z["dim"] = 1 - 0.15 * k * s
        return z
    t = age - 0.12
    expand = out_cubic(t / 0.6)  # 0,7 → 1,6
    back = smooth((age - 0.75) / (DROP_LIFE - 0.75))  # y vuelve a su sitio
    z["scale"] = 1 + s * ((0.7 + 0.9 * expand) - 1) * (1 - back)
    if t < 0.28:
        z["flare"] = s * min(1.0, t / 0.04)
    else:
        z["flare"] = s * (1 - smooth((t - 0.28) / 0.55))
    z["flare_s"] = 0.6 + 0.4 * out_quint(t / 0.28)
    z["turn"] = 20 * out_cubic(t / 1.0) * s
    z["sweep"] = clamp(t / 1.4)
    z["rays"] = s * (1 - smooth((age - 1.0) / 0.6))
    return z


def scene(lift, chorus, drop_, kick, outro):
    """Opacidades de las capas de la escena según la parte de la canción (todo 0..1,2).

    stars: campo de estrellas (se apagan al amanecer del final). glow: crepúsculo del horizonte (sube con la
    fuerza, el golpe y el drop). rim: el perfil del paisaje encendido. dawn: cielo del final. rays: serpentinas de
    la corona (estribillo y drop). outer: segunda corona de serpentinas (estribillo). veil: velo tras la letra.
    scale: tamaño de la corona.
    """
    return {"stars": clamp(0.55 + 0.35 * lift + 0.3 * drop_ - 0.7 * outro),
            "glow": clamp(0.3 + 0.45 * lift + 0.2 * kick + 0.4 * drop_ - 0.3 * outro),
            "rim": clamp(0.12 + 0.25 * chorus + 0.15 * lift - 0.2 * outro),
            "dawn": clamp(outro),
            "rays": clamp(0.12 + 0.88 * max(chorus, drop_) - 0.6 * outro),
            "outer": clamp(chorus - 0.6 * outro),
            "veil": 0.32 + 0.23 * clamp(lift),
            "scale": 0.9 + 0.1 * clamp(lift) + 0.08 * chorus - 0.12 * outro}


def moon_away(outro, r):
    """En el final la luna se aparta de la palabra (desplazamiento en x, px)."""
    return 1.8 * r * smooth(outro)


def dust(n, w, h, pos, lift):
    """Motas de polvo solar en primer plano: [(x, y, radio, opacidad)], deterministas por posición (pausa quieta)."""
    out = []
    k = int(n * (0.35 + 0.65 * clamp(lift)))
    for i in range(k):
        sx = (i * 0.618034) % 1.0
        sy = (i * 0.754877 + 0.13) % 1.0
        speed = 0.006 + 0.01 * ((i * 0.37) % 1.0)
        x = ((sx + speed * pos * (0.6 + 0.8 * lift)) % 1.0) * w
        y = (sy * 0.9 + 0.05 + 0.01 * math.sin(pos * 0.7 + i)) * h
        if 0.33 * h < y < 0.62 * h:  # la franja de la letra queda limpia
            y = 0.62 * h + (y - 0.33 * h) * 0.5
        out.append((x, y, 1.0 + 1.6 * ((i * 0.53) % 1.0), 0.18 + 0.25 * ((i * 0.29) % 1.0)))
    return out

"""Arcade: pantalla de 8 bits; los bloques arman la letra y un personajito salta de palabra en palabra (lógica, sin Qt).

Todo lo de la letra sale de la posición de la canción (pausa y saltos sin tirones). Distancias en píxeles de la
pantalla pequeña (la que luego se amplía sin suavizado). Momento firma del drop: «COMBO ×8» (congelado de impacto,
cartel que entra de la derecha, temblor de la escena, estallido de bloques y lluvia de monedas).
"""
import bisect
import colorsys
import math

from . import arc, color, vinyl
from .effects import clamp, jit, out_back, out_cubic, smooth

SIZE, SIZE_MIN = 0.115, 0.065  # cuerpo de letra (·alto)
LEADING = 1.1  # interlineado (em)
TOP_MIN = 0.30  # el borde de arriba de la letra nunca sube de aquí (·alto): sitio para el personaje y el marcador
FLOOR = 0.82  # línea del suelo (·alto)
FALL, SPREAD, COL, FALL_H = 0.15, 0.08, 0.02, 22  # caída (menos que el interlineado), escalonado de palabras y de columnas
HOP, HOP_H = 0.20, 10  # duración y altura del salto del personaje
JUMP, PRE = 2, 0.12  # la palabra que suena sube 2 px; antes se agacha 1 px durante 0,12 s (anticipación)
COIN_LIFE, COIN_H = 0.55, 18
BONUS_LIFE = 1.0

RESERVE = (0, 229, 255)  # carátula gris, negra o blanca: cian (#00E5FF)
SKY = (26, 15, 46)  # noche fija (#1A0F2E): el acento no tiñe el cielo
COLD = (5, 12, 14)  # oscuro frío para mezclar verdes y amarillos (sin oliva)

# drop «COMBO ×8» (s desde el drop): recogida y congelado, impacto, cola
HITSTOP, IMPACT, DROP = 0.12, 0.40, 1.6
FLASH = 0.035  # fogonazo de ≤ 2 fotogramas
SHAKE_T, SHAKE_PX = 0.20, 2  # temblor de la escena (no de la letra): 2 px pequeños ≈ 6 px de pantalla
BURST, BURST_LIGHT, BURST_LIFE = 30, 10, 0.9
RAIN, RAIN_LIGHT, GRAVITY, BOUNCE = 20, 6, 1400.0, 0.4
COMBO_OUT = 1.35  # el cartel parpadea y se va


def _rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def tone(rgb):
    """Acento: L 0,55-0,64 y S ≥ 0,62 (verde-amarillo gira a esmeralda); gris, negra o blanca → cian."""
    h, l, s = _hls(rgb)
    return vinyl.tone(RESERVE if s < 0.18 or not 0.04 < l < 0.97 else rgb)


def palette(rgb):
    """Paleta limitada: noche fija y el acento solo en el ecualizador, la palabra que suena y los ladrillos de arriba."""
    acc = tone(rgb)
    h = _hls(acc)[0]
    dark = COLD if 40 / 360 <= h <= 160 / 360 else (30, 18, 50)  # superficies grandes: oscuro + ≤ 22 % de acento
    comp = _rgb(h + 150 / 360, 0.64, 0.90)  # segunda voz: el complementario, solo en acentos
    sky = [color.mix((8, 5, 18), (52, 30, 84), k / 5) for k in range(6)]
    pal = {
        "acc": acc, "comp": comp, "sky": sky,
        "moon": (246, 236, 200), "far": (44, 30, 76), "snow": (104, 92, 150), "city": (17, 10, 32),
        "window": (255, 210, 120),
        "brick": color.mix(dark, acc, 0.16), "brick_hi": color.mix(dark, acc, 0.28),
        "brick_top": color.mix(dark, acc, 0.62), "mortar": color.mix(dark, (0, 0, 0), 0.45),
        "eq": [color.mix(acc, SKY, 0.45), acc, color.mix(acc, (255, 255, 255), 0.4), comp],
        "ghost": (206, 198, 228), "sung": (138, 128, 172),
        "v2_ghost": color.mix((206, 198, 228), comp, 0.35), "v2_sung": color.mix((138, 128, 172), comp, 0.35),
        "hero": comp, "outline": (12, 6, 24),
    }
    behind = max(sky + [pal["far"]], key=lambda c: color.contrast(c, (0, 0, 0)))  # lo más claro tras la letra
    pal["hi"] = color.legible(acc, behind, 4.8)
    return pal


def fall(age, delay=0.0, fast=False):
    """Cuánto le falta por caer (px, negativo = arriba) a un bloque que sale `delay` s tarde; None si aún no salió."""
    f = 0.6 if fast else 1.0
    t = (age - delay * f) / (FALL * f)
    if t < 0:
        return None
    if t < 1:
        return -round(FALL_H * (1 - t * t))
    return -1 if t < 1.3 else 0  # rebote de 1 px al asentarse


def built(fast=False):
    """Tiempo hasta que toda la línea está armada (≤ 0,30 s)."""
    return ((SPREAD + COL) + FALL * 1.3) * (0.6 if fast else 1.0)


def dissolve(alpha):
    """Nivel de damero de la línea que se va según su alfa: 1, 2, 3 (cada vez más huecos) o None si ya no queda."""
    if alpha <= 0.02:
        return None
    return 1 + min(2, int(3 * (1 - alpha)))


def show_at(old_end, new_start):
    """Instante en que la línea nueva empieza a verse con arc.crossfade (ahí empieza a caer en bloques)."""
    t0 = arc.cross_start(old_end, new_start)
    ts = t0 + arc.SHOW * arc.OUT
    if ts > new_start:  # la nueva llega antes de que la vieja acabe: salida acelerada
        kn = (new_start - t0) / arc.OUT
        ts = new_start + arc.HURRY * (arc.SHOW - kn) / (1 - kn)
    return ts


def lift(tw, dur):
    """Desplazamiento vertical (px) de una palabra: se agacha 1 px antes de sonar, salta y rebota, y vuelve."""
    if -PRE <= tw < 0:
        return round(smooth((tw + PRE) / (PRE / 2)))  # anticipación: hacia abajo, al revés que el salto
    if 0 <= tw < dur:
        return -(JUMP + 1) if tw < 0.08 else -JUMP  # pasada de 1 px y asienta
    return 0


def hero(times, pos):
    """(palabra de partida, palabra de destino, avance 0..1) del personaje; partida -1 = venía de la línea anterior."""
    if not times:
        return -1, 0, 0.0
    i = bisect.bisect_right(times, pos) - 1
    if i <= 0 and pos < times[0] + HOP:  # entra a la primera palabra
        return -1, 0, clamp((pos - times[0]) / HOP)
    n = i + 1
    if n < len(times):  # salta antes, para caer justo cuando se canta
        dur = max(0.05, min(HOP, times[n] - times[i]))
        if pos > times[n] - dur:
            return i, n, clamp((pos - (times[n] - dur)) / dur)
    return i, i, 1.0


def arc_h(u):
    """Altura del salto (0..1) al avance u."""
    return 4 * u * (1 - u)


def coin(tw):
    """(altura en px, cara 0..3) de la moneda que sale de la cabeza del personaje; None si no hay."""
    if not 0 <= tw < COIN_LIFE:
        return None
    t = tw / COIN_LIFE
    return round(COIN_H * (1 - (1 - 1.45 * t) ** 2) + 2), int(tw * 14) % 4


def score(starts, pos, drops):
    """(puntos, monedas): 100 por palabra cantada y 1000 por cada drop."""
    n = bisect.bisect_right(starts, pos)
    return 100 * n + 1000 * drops, n


def speed(lift_, outro=0.0):
    """Avance del paisaje en px (pantalla pequeña) por segundo de canción: lento en la estrofa, doble en el
    estribillo, parado en el final."""
    return (4 + 14 * lift_) * (1 - outro)


def advance(st, pos, px_s):
    """Desplazamiento acumulado del paisaje: solo avanza cuando avanza la canción (en pausa quieto; un salto,
    ir hacia atrás o el congelado del drop no lo disparan)."""
    last = st.get("scroll_pos")
    st["scroll_pos"] = pos
    dpos = pos - last if last is not None else 0.0
    if 0 < dpos < 0.1:
        st["scroll"] = st.get("scroll", 0.0) + px_s * dpos
    return st.get("scroll", 0.0)


def phase(stanza):
    """Hora del día según la estrofa: 0 noche, 1 atardecer, 2 aurora (sin letra: noche)."""
    return stanza % 3 if stanza >= 0 else 0


def eq_amp(chorus):
    """Altura máxima del ecualizador (·alto): el doble en el estribillo."""
    return 0.17 * (1 + chorus)


# --- drop «COMBO ×8» (todo función de la edad del drop) ---

def shake(age):
    """Temblor vertical de la escena en px de la pantalla pequeña, justo tras el congelado (0 fuera)."""
    t = age - HITSTOP
    if not 0 <= t < SHAKE_T:
        return 0
    return round(SHAKE_PX * (1 - t / SHAKE_T) + 0.49) * (1 if int(t * 30) % 2 else -1)


def combo(age):
    """(entrada, escala) del cartel: entra de la derecha (entrada 0 → 1, con pasada) a 2× y asienta a 1×;
    None antes del impacto, en los apagados del parpadeo final y al acabar."""
    if not HITSTOP <= age < DROP or (age >= COMBO_OUT and int((age - COMBO_OUT) * 20) % 2):
        return None
    u = (age - HITSTOP) / (IMPACT - HITSTOP)
    return out_back(u, 1.7), 2.0 - out_cubic(u)


def burst(k, age):
    """(dx, dy, vida 0..1) del bloque k del estallido desde el personaje; None fuera. Sale hacia arriba y cae."""
    t = age - HITSTOP
    if not 0 <= t < BURST_LIFE:
        return None
    ang = math.pi * (0.08 + 0.84 * jit(k))
    v = 60 + 110 * jit(7 * k + 3)  # otro índice: jit(k, sal) va ligado a jit(k)
    return math.cos(ang) * v * t, -math.sin(ang) * v * t + 0.5 * 260 * t * t, t / BURST_LIFE


def rain(k, age, floor_y):
    """(x 0..1, y, cara, alfa) de la moneda k de la lluvia: cae, rebota en el suelo y se posa; None fuera."""
    t = age - (IMPACT + 0.3 * jit(5 * k + 1))
    if t < 0 or age >= DROP:
        return None
    y0 = -10 - 40 * jit(11 * k + 2)
    t1 = math.sqrt(2 * (floor_y - y0) / GRAVITY)
    if t < t1:
        y = y0 + 0.5 * GRAVITY * t * t
    else:
        v = BOUNCE * GRAVITY * t1
        tb = t - t1
        y = floor_y - max(0.0, v * tb - 0.5 * GRAVITY * tb * tb)
    return (0.04 + 0.92 * jit(k)), round(y), int(age * 14 + k) % 4, 1 - smooth((age - (DROP - 0.2)) / 0.2)

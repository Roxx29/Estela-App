"""Cine negro: lógica sin Qt (tono, persianas, grano, iris, cruce de líneas, drop y escena).

Todo lo de la letra sale de la posición de la canción (pos): en pausa la imagen se queda quieta.
"""
import colorsys
import math

from . import arc
from .effects import bump, clamp, out_cubic, out_quint, smooth, stagger

BONE = (238, 230, 214)  # blanco hueso de la letra
CHARCOAL = (34, 34, 36)
RESERVE = (193, 18, 31)  # #C1121F, rojo Sin City: carátula gris, negra o blanca
WAIT, SUNG, BG = 0.55, 0.35, 0.8  # pendientes, cantadas; los coros, un poco más tenues
LIVE_SCALE = 1.02
IRIS_MIN = 0.2  # el iris nunca se cierra del todo en un cambio de línea: siempre hay letra a la vista
SLAT_DEG, SLAT_CHORUS_DEG = 35.0, 25.0  # inclinación de las rayas de persiana: estrofa y estribillo
BEAT_SHIFT = 3.0  # px que mueve el golpe las lamas (único canal fuerte del golpe)
BLIND_SPEED = 7.0  # px/s que avanzan las persianas con la canción
GRAIN_N, GRAIN_HZ = 4, 9  # grano: 4 imágenes, se renueva 9 veces por segundo de canción
FILIGREE = 0.35  # la filigrana crece bajo la palabra que suena
SIZE, SIZE_MIN, ROWS = 0.15, 0.05, 3  # cuerpo de letra (·alto) y filas como mucho
DROP_LEN = 1.6  # momento firma: recogida 0-0,12, barrido 0,12-0,40, cola hasta 1,6 s
LIT, REST = 0.7, 0.5  # luz máxima entre lamas en el drop: 140 % del pico anterior (REST = 0,5)
SWEEP, SWEEP_END = 1.5, 2.0  # periodos de lama que barren en el impacto y al final de la cola (sin salto al acabar)


def tint(rgb):
    """Acento rojo-cine: L 0,55-0,65, S 0,6-0,85. Carátula gris: rojo Sin City. Amarillos y verde-lima giran."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in RESERVE))
    deg = h * 360
    if 40 <= deg < 70:
        h -= 15 / 360  # amarillo → naranja (sin oliva)
    elif 70 <= deg < 100:
        h += 25 / 360  # verde-lima → esmeralda
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.55, min(0.65, l)), max(0.6, min(0.85, s)))
    return round(r * 255), round(g * 255), round(b * 255)


def blinds(pos, beat_age, light):
    """Desplazamiento (px) de las sombras de persiana: avanzan con la canción y el golpe mueve las lamas 3 px."""
    if light:
        return 0.0
    kick = BEAT_SHIFT * (1 - beat_age / 0.3) ** 2 if 0 <= beat_age < 0.3 else 0.0
    return pos * BLIND_SPEED + kick


def grain(pos):
    """Índice de la imagen de grano: sale de la posición (en pausa no cambia)."""
    return int(max(0.0, pos) * GRAIN_HZ) % GRAIN_N


def drop(age, power=1.0):
    """Barrido de persianas: (oscurecido 0..0,2, barrido en periodos de lama, luz entre lamas 0..0,7, solo 0..1).

    Recogida: la pantalla baja un 20 %. Impacto: las lamas barren 1,5 periodos de arriba abajo (out_quint) y la luz
    entre ellas sube a 0,7 (140 %). Cola: las lamas se posan (hasta 2 periodos, sin salto al acabar) y solo la palabra que
    suena sigue en rojo: el resto de la línea baja durante 1 s y luego vuelve. Único destello: flash().
    """
    if not 0 <= age < DROP_LEN:
        return 0.0, 0.0, 0.0, 0.0
    dark = 0.2 * (smooth(age / 0.12) - smooth((age - 0.4) / 0.8))
    if age < 0.12:
        sweep = 0.0
    elif age < 0.4:
        sweep = SWEEP * out_quint((age - 0.12) / 0.28)
    else:
        sweep = SWEEP + (SWEEP_END - SWEEP) * out_cubic((age - 0.4) / (DROP_LEN - 0.4))
    lit = LIT * (smooth((age - 0.12) / 0.28) - smooth((age - 0.4) / 1.1))
    solo = smooth((age - 0.3) / 0.1) - smooth((age - 1.3) / 0.3)
    return dark * power, sweep, lit * power, solo * power


def flash(age, power=1.0):
    """Destello del impacto, detrás de la letra: 0,1 s y alfa ≤ 0,16 (tope de la guía: 0,18)."""
    return 0.16 * power * bump((age - 0.12) / 0.1) if 0.12 <= age < 0.22 else 0.0


def lines_at(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, inicio de la entrada) con el cruce común de arc; la última línea se
    queda y se funde en 1,8 s. Índices −1 = ninguna."""
    old, new = arc.pair(times, ends, pos)
    if new < 0:
        return -1, -1, 0.0, 0.0, 0.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    t_in = arc.cross_start(ends[new - 1], times[new]) + arc.SHOW * arc.OUT if new > 0 else times[new] - 0.3
    return old, new, a_old, a_new, t_in


def aperture(a_old, a_new, last=False):
    """Apertura del iris 0..1 (1 = abierto): se cierra con la línea que sale y se abre con la que entra.

    En el cambio no baja de IRIS_MIN (siempre se ve letra); tras la última línea sí se cierra del todo (fin)."""
    a = max(a_old, a_new)
    return a if last else IRIS_MIN + (1 - IRIS_MIN) * a


def word_in(age, i, n):
    """(alfa 0..1, desplazamiento en em) de la palabra i de n al entrar la línea: fundido subiendo 0,15 em en 0,25 s,
    con retrasos que se acortan (ola)."""
    k = out_quint((age - stagger(i, n, min(0.24, 0.075 * (n - 1)))) / 0.25)
    return k, 0.15 * (1 - k)


def live(tw):
    """(escala, color 0..1, alfa extra 0..1) de la palabra que suena a `tw` s de su inicio.

    Anticipación 0,1 s antes: encoge a 0,96 y gana luz; al sonar crece a 1,02 (out_quint, 0,22 s) y toma el rojo
    en 0,1 s."""
    if tw < -0.1:
        return 1.0, 0.0, 0.0
    if tw < 0:
        u = smooth((tw + 0.1) / 0.1)
        return 1 - 0.04 * u, 0.0, u
    return 0.96 + (LIVE_SCALE - 0.96) * out_quint(tw / 0.22), smooth(tw / 0.1), 1.0


def state(pos, t, end):
    """('wait' | 'live' | 'sung', avance 0..1 de la filigrana, alfa del color que se apaga)."""
    if pos < t:
        return "wait", 0.0, 0.0
    if pos < end:
        return "live", smooth((pos - t) / FILIGREE), 1.0
    return "sung", 1.0, clamp(1 - (pos - end) / 0.22)


def opacity(kind, bg):
    a = {"wait": WAIT, "live": 1.0, "sung": SUNG}[kind]
    return a * (BG if bg else 1.0)


def cues(words, gap=0.34):
    """Palabras (instante, nº, ...) que encienden la marca de bobina: como mucho una cada `gap` s (< 3/s)."""
    out, last = [], -1e9
    for e in words:
        if e[0] - last >= gap:
            out.append(e)
            last = e[0]
    return out


def film(n_beats, beat_age, light, step=2):
    """Perforaciones que corren a saltos: `step` perforaciones por golpe (tirón de la grifa del proyector)."""
    if beat_age is None:
        return float(n_beats * step)
    u = 1.0 if light else smooth(beat_age / 0.16)
    return (n_beats - 1 + u) * step


# --- escena (despacho): pared con persiana, ventana con ciudad lluviosa, humo, ventilador y quemado del final ---
FAN_PERIOD = 3.2  # vuelta del ventilador de 4 aspas
RAIN_SPEED = 0.9  # alto de ventana por segundo de canción
SMOKE_RISE = 0.035  # alto de pantalla por segundo que sube el humo


def fan_angle(pos):
    """Giro (grados) del ventilador del techo: sale de la posición (en pausa quieto)."""
    return (pos / FAN_PERIOD * 360.0) % 360.0


def neon(pos, stanza, chorus):
    """Brillo 0..1 del neón de la ventana: en la estrofa parpadea de vez en cuando; en el estribillo, fijo."""
    k = int(max(0.0, pos) * 6) + 13 * max(0, stanza)  # cada estrofa parpadea con su propio ritmo
    off = (k * 2654435761) % 97 < 9  # ~9 % de las sextas de segundo, apagado
    base = 0.35 if off else 0.8
    return base + (1.0 - base) * clamp(chorus)


def slat_angle(chorus):
    """Inclinación (grados) de las rayas: 35° en la estrofa, 25° en el estribillo."""
    return SLAT_DEG + (SLAT_CHORUS_DEG - SLAT_DEG) * clamp(chorus)


def scene_alpha(lift, chorus, outro):
    """(persianas, humo, ventilador, grano extra, quemado) según la parte de la canción."""
    return (0.45 + 0.3 * clamp(lift) + 0.25 * clamp(chorus), 0.06 + 0.12 * clamp(chorus) + 0.05 * clamp(lift),
            (0.2 + 0.15 * clamp(lift)) * (1 - 0.5 * clamp(outro)), 0.9 * clamp(outro), 0.6 * clamp(outro))


def bolt(age):
    """Relámpago en el cristal de la ventana con el drop (solo dentro de la ventana, ≤ 0,5)."""
    return 0.5 * bump(age / 0.16) if 0 <= age < 0.16 else 0.0


def slat_vector(deg):
    """Normal unitaria (x, y) de las rayas a `deg` grados: las rayas suben hacia la derecha."""
    r = math.radians(deg)
    return math.sin(r), math.cos(r)

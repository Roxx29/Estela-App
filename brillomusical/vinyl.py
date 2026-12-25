"""Vinilo: un disco que gira a 33⅓ rpm reales; cada palabra cantada «cae» al surco y gira con él (sin Qt).

Todo sale de la posición de la canción (pos) y de tiempos cerrados: pausar o saltar da el mismo fotograma.
Ángulos en grados de pantalla (y hacia abajo: crecer = sentido horario). Radios en fracción del radio del disco.
"""
import math

RPM_DEG = 360 * (100 / 3) / 60  # 33⅓ rpm = 200 °/s
SPIN_UP = 0.35  # arranque del plato (s): el disco coge velocidad al empezar
KICK_DEG, KICK_TAU = 3.5, 0.07  # golpe: micro-acelerón (adelanta y vuelve), pico a los 70 ms
SCRATCH_DEG, SCRATCH_BACK, SCRATCH_T = 30.0, 0.14, 0.4  # drop: retrocede 30° en 0,14 s y vuelve (0,4 s en total)
FALL, HOLD = 0.32, 1.6  # vuelo de la palabra al surco; lo más que se queda una palabra recta
OUTER, INNER, PITCH = 0.885, 0.44, 0.085  # espiral de letra: del borde a la etiqueta, PITCH por vuelta
LABEL = 0.33  # radio de la etiqueta
LIGHT_DEG = -52.0  # eje del reflejo fijo (arriba a la derecha ↔ abajo a la izquierda)
MAX_ARC = 330.0  # una línea larga se aprieta para no pisarse en su propio surco


def _clamp(v):
    return max(0.0, min(1.0, v))


def out_cubic(t):
    return 1 - (1 - _clamp(t)) ** 3


def in_out_cubic(t):
    t = _clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def spin(pos):
    """Giro base: 200 °/s con arranque suave (forma cerrada de una velocidad que sube con 1-e^(-t/τ))."""
    if pos <= 0:
        return 0.0
    return RPM_DEG * (pos - SPIN_UP * (1 - math.exp(-pos / SPIN_UP)))


def kick(dts):
    """Suma de micro-acelerones de los golpes recientes (dts: segundos desde cada golpe). Sube y vuelve a 0."""
    out = 0.0
    for dt in dts:
        if 0 <= dt < 12 * KICK_TAU:
            x = dt / KICK_TAU
            out += KICK_DEG * x * math.exp(1 - x)
    return out


def scratch(dt):
    """Drop: el disco frena y retrocede ~30° y vuelve a su sitio (grados, ≤ 0)."""
    if dt < 0 or dt >= SCRATCH_T:
        return 0.0
    if dt < SCRATCH_BACK:
        return -SCRATCH_DEG * out_cubic(dt / SCRATCH_BACK)
    return -SCRATCH_DEG * (1 - in_out_cubic((dt - SCRATCH_BACK) / (SCRATCH_T - SCRATCH_BACK)))


def rotation(pos, beat_dts=(), drop_dt=-1.0, light=False):
    """Ángulo del disco: giro base + golpes (no en Ligera) + scratch del drop."""
    return spin(pos) + (0.0 if light else kick(beat_dts)) + scratch(drop_dt)


def spiral(t):
    """Radio (fracción) del surco que se graba en el instante t: una espiral hacia dentro, como un disco de verdad.

    Al llegar a la etiqueta vuelve al borde (para entonces las letras de esa vuelta ya se apagaron).
    """
    return OUTER - (PITCH * spin(t) / 360) % (OUTER - INNER)


def fall_times(starts, line_end):
    """Cuándo cae cada palabra al surco: al empezar la siguiente (la última, al acabar la línea o a los HOLD s)."""
    out = []
    for i, t in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else line_end
        out.append(max(t, min(nxt, t + HOLD)))
    return out


def fall(dt, short=False):
    """Progreso del vuelo de una palabra (0..1); en líneas rápidas (rap) dura un 60 %."""
    return _clamp(dt / (FALL * (0.6 if short else 1.0)))


def landing(t):
    """Ángulo en el disco donde queda una palabra que cae en t: justo a las 9 en punto (180°) de la pantalla."""
    return 180.0 - spin(t)


def word_centers(falls, halves, radii, gap_px):
    """Centro (grados de disco) de cada palabra de una línea: donde aterriza, empujada atrás si pisa la anterior.

    halves: medio arco de cada palabra en px; radii: radio de su surco en px.
    """
    out = []
    for i, f in enumerate(falls):
        c = landing(f)
        if out and radii[i] > 0:
            c = min(c, out[-1] - math.degrees((halves[i - 1] + halves[i] + gap_px) / radii[i]))
        out.append(c)
    return out


def arc_layout(advances, radius_px, start_deg):
    """Centro angular (grados de disco) de cada letra a lo largo del surco, leyendo en sentido antihorario.

    advances: avance de cada letra en px (los espacios también cuentan). Si no cabe en MAX_ARC, se aprieta.
    """
    if radius_px <= 0 or not advances:
        return []
    total = math.degrees(sum(advances) / radius_px)
    k = min(1.0, MAX_ARC / total) if total > 0 else 1.0
    out, acc = [], 0.0
    for a in advances:
        out.append(start_deg - math.degrees((acc + a / 2) / radius_px) * k)
        acc += a
    return out


def letter_alpha(rank, cap):
    """Opacidad de una letra del surco por antigüedad (0 = la más nueva): baja a 0,35 y se apaga al final."""
    if rank >= cap:
        return 0.0
    a = 1.0 - 0.65 * rank / cap
    tail = cap - rank
    return a * _clamp(tail / 8)


def glint(phi_deg):
    """Destello de una letra al pasar por el reflejo fijo (pajarita de dos lados): 0..1."""
    c = math.cos(math.radians(2 * (phi_deg - LIGHT_DEG)))
    return max(0.0, c) ** 10


def arm_reach(d, length, r):
    """Ángulo (grados) entre pivote→centro y pivote→aguja para que la aguja quede a r px del centro."""
    c = (d * d + length * length - r * r) / (2 * d * length) if d > 0 and length > 0 else 1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def needle(pos, duration):
    """Radio (fracción) de la aguja: del borde hacia la etiqueta según avanza la canción."""
    prog = _clamp(pos / duration) if duration and duration > 0 else 0.0
    return 0.93 - 0.50 * prog


def arm_in(pos, duration):
    """Brazo: 0 = en reposo fuera del disco, 1 = tocando. Entra al empezar y se levanta en los 1,5 s finales."""
    k = out_cubic((pos - 0.05) / 1.1)
    if duration and duration > 3:
        k *= 1 - in_out_cubic((pos - (duration - 1.5)) / 1.2)
    return k

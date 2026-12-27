"""Vinilo: un disco que gira a 33⅓ rpm reales; cada palabra cantada «cae» al surco y gira con él (sin Qt).

Todo sale de la posición de la canción (pos) y de tiempos cerrados: pausar o saltar da el mismo fotograma.
Ángulos en grados de pantalla (y hacia abajo: crecer = sentido horario). Radios en fracción del radio del disco.
Momento firma (drop): «scratch y caída de aguja» — el disco retrocede 90°, el brazo salta y cae, un anillo de luz
recorre los surcos hacia dentro y el disco recupera los 33⅓ con un tirón (sin perder la fase).
"""
import colorsys
import math

from .effects import bump, clamp, in_out, jit, out_cubic, out_quint, smooth, spring

RPM_DEG = 360 * (100 / 3) / 60  # 33⅓ rpm = 200 °/s
SPIN_UP = 0.35  # arranque del plato (s): el disco coge velocidad al empezar
SCRATCH_DEG, SCRATCH_BACK, SCRATCH_REC = 90.0, 0.12, 1.2  # drop: atrás 90° en 0,12 s; recupera la marcha en 1,2 s
SCRATCH_T = SCRATCH_BACK + SCRATCH_REC
SURGE = 8.5  # forma del tirón de recuperación (con este valor la fase perdida se recupera justo al acabar)
SLOW, SLOW_RAMP, SLOW_FROM = 0.7, 4.0, 0.9  # final: el plato baja a ×0,3 en 4 s a partir del 90 % de la canción
FALL, HOLD = 0.35, 1.6  # vuelo de la palabra al surco; lo más que se queda una palabra recta
OUTER, INNER, PITCH = 0.885, 0.44, 0.085  # espiral de letra: del borde a la etiqueta, PITCH por vuelta
LABEL = 0.33  # radio de la etiqueta
LIGHT_DEG = -52.0  # eje del reflejo fijo (arriba a la derecha ↔ abajo a la izquierda)
SHEEN_KICK = 3.0  # golpe: el reflejo cónico gira +3° y vuelve (el único canal fuerte del golpe)
MAX_ARC = 330.0  # una línea larga se aprieta para no pisarse en su propio surco
RESERVE = (224, 160, 80)  # #E0A050: etiqueta ámbar con carátulas grises, negras o blancas
ENTER, ANTIC = 0.22, 0.10  # entrada de la palabra grande; anticipación de su vuelo
RINGS, RING_GAP, RING_RUN = 3, 0.07, 0.75  # drop: anillos de luz que recorren los surcos


def spin(pos):
    """Giro base: 200 °/s con arranque suave (forma cerrada de una velocidad que sube con 1-e^(-t/τ))."""
    if pos <= 0:
        return 0.0
    return RPM_DEG * (pos - SPIN_UP * (1 - math.exp(-pos / SPIN_UP)))


def lag(pos, duration):
    """Grados que pierde el plato al frenar en el final (velocidad ×0,3): forma cerrada de ∫ smooth."""
    if not duration or duration <= 0:
        return 0.0
    t = pos - SLOW_FROM * duration
    if t <= 0:
        return 0.0
    u = min(1.0, t / SLOW_RAMP)
    return RPM_DEG * SLOW * (SLOW_RAMP * (u ** 3 - u ** 4 / 2) + max(0.0, t - SLOW_RAMP))


def base(pos, duration=0):
    """Ángulo del plato sin drop: giro a 33⅓ menos lo que frena al final."""
    return spin(pos) - lag(pos, duration)


def scratch(dt):
    """Drop: atrás 90° en 0,12 s; después el disco, parado, arranca con un tirón (hasta ~2×) y recupera la fase.

    v(u) = 1 − (1 − u)²(1 − a·u) (relativa a 33⅓); su integral cierra exactamente los 90° perdidos.
    """
    if dt < 0 or dt >= SCRATCH_T:
        return 0.0
    if dt < SCRATCH_BACK:
        return -SCRATCH_DEG * out_cubic(dt / SCRATCH_BACK)
    u, a = (dt - SCRATCH_BACK) / SCRATCH_REC, SURGE
    f = u - (2 + a) * u ** 2 / 2 + (1 + 2 * a) * u ** 3 / 3 - a * u ** 4 / 4
    return -SCRATCH_DEG - RPM_DEG * SCRATCH_REC * f


def rotation(pos, duration=0, drop_dt=-1.0):
    """Ángulo del disco: plato + scratch del drop."""
    return base(pos, duration) + scratch(drop_dt)


def sheen_turn(beat):
    """Giro del reflejo cónico con el golpe (beat: envolvente 0..1)."""
    return SHEEN_KICK * beat


# --- momento firma: el resto del drop (dt = segundos desde el drop) ---

def collect(dt):
    """Recogida 0..1 (0-0,12 s): la escena se oscurece y encoge un poco antes del impacto."""
    if dt < 0:
        return 0.0
    return smooth(dt / SCRATCH_BACK) if dt < SCRATCH_BACK else 1 - smooth((dt - SCRATCH_BACK) / 0.06)


def flash(dt):
    """Fogonazo del impacto: ≤ 0,16 durante 2 fotogramas (fotosensibilidad)."""
    return 0.16 if SCRATCH_BACK <= dt < SCRATCH_BACK + 0.035 else 0.0


def arm_kick(dt):
    """Brazo: se levanta 4° en la recogida y cae con muelle (z=0,6) desde el impacto (grados hacia fuera)."""
    if dt < 0:
        return 0.0
    if dt < SCRATCH_BACK:
        return 4.0 * smooth(dt / SCRATCH_BACK)
    return 4.0 * (1 - spring(dt - SCRATCH_BACK, 0.3, 0.6)) if dt < 1.5 else 0.0


def tape(dt):
    """Estirón de cinta de la palabra grande en el impacto: escala x 1,06 → 1 en dos fotogramas."""
    return 1.0 + 0.06 * (1 - clamp((dt - SCRATCH_BACK) / 0.035)) if SCRATCH_BACK <= dt < SCRATCH_BACK + 0.035 else 1.0


def rings(dt):
    """Anillos de luz que recorren los surcos de fuera adentro: [(escala 1 → 0,35, alfa)]."""
    out = []
    for k in range(RINGS):
        u = (dt - SCRATCH_BACK - k * RING_GAP) / RING_RUN
        if 0 <= u < 1:
            out.append((1 - 0.65 * in_out(u), bump(u) ** 0.6 * (1 - 0.28 * k)))
    return out


def burst(k, dt):
    """Chispa k de la aguja en el impacto: (desvío en rad, distancia ·R, alfa, tamaño 0..1) o None."""
    life = 0.8 + 0.5 * jit(k, 1)
    u = (dt - SCRATCH_BACK) / life
    if not 0 <= u < 1:
        return None
    return (jit(k) - 0.5) * 2.6, (0.06 + 0.55 * jit(k, 2)) * out_cubic(u), (1 - u) ** 2, jit(k, 3)


# --- partículas de la escena ---

def dust(k, pos, n):
    """Mota k (de n) de polvo flotando en la luz: (x, y) en 0..1 de su caja, alfa base. Solo depende de pos."""
    sp = 0.012 + 0.02 * jit(k, 4)
    y = (jit(k, 5) - sp * pos) % 1.0  # suben despacio (aire caliente de la lámpara)
    x = (jit(k, 6) + 0.035 * math.sin(0.4 * pos + 6.28 * jit(k, 7))) % 1.0
    tw = 0.55 + 0.45 * math.sin(1.3 * pos + 6.28 * jit(k, 8))  # parpadean al cruzar la luz
    return x, y, tw * (0.5 + 0.5 * jit(k, 9)) * (1.0 if k < n else 0.0)


# --- letra ---

def big_word(tw, tf, short=False):
    """Palabra grande: (desplazamiento x en em, escala, alfa). tw = pos − inicio; tf = pos − caída (vuelo).

    Entra desde +0,3 em a la derecha (viene del disco) con out_quint en 0,22 s; 0,10 s antes de volar al surco
    se recoge (−0,05 em y −3 %): anticipación del vuelo.
    """
    if tw < 0:
        return 0.3, 1.0, 0.0
    d = ENTER * (0.65 if short else 1.0)
    e = out_quint(tw / d)
    k = smooth((tf + ANTIC) / ANTIC) if tf < 0 else 1.0
    return 0.3 * (1 - e) - 0.05 * k, 1.0 - 0.03 * k, out_quint(tw / 0.10)


def row_alpha(tw, tf):
    """Opacidad de una palabra de la línea pequeña: pendiente 0,5 (sube 0,12 s antes), activa 1, cantada 0,38."""
    if tw < 0:
        return 0.5 + 0.5 * smooth((tw + 0.12) / 0.12)
    if tf < 0:
        return 1.0
    return 1.0 - 0.62 * smooth(tf / 0.25)


def split_rows(widths, space, maxw):
    """Parte la línea en 1 o 2 filas: por el hueco más cercano al 55 % del ancho, con ≥ 2 palabras abajo.

    Devuelve None si no cabe en 2 filas (la vista baja la letra un 8 % y vuelve a probar).
    """
    n = len(widths)
    total = sum(widths) + space * max(0, n - 1)
    if total <= maxw or n < 2:
        return [list(range(n))] if (widths and max(widths) <= maxw) or not widths else None
    best = None
    for k in range(1, n):
        if n >= 3 and n - k < 2:
            continue
        a = sum(widths[:k]) + space * (k - 1)
        b = sum(widths[k:]) + space * (n - k - 1)
        if a <= maxw and b <= maxw:
            score = abs(a - 0.55 * total)
            if best is None or score < best[0]:
                best = (score, k)
    return None if best is None else [list(range(best[1])), list(range(best[1], n))]


def tone(rgb):
    """Acento del estilo: L 0,55-0,64 y S 0,62-0,85; gris/negro/blanco → ámbar; verde-amarillo gira a esmeralda."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in RESERVE))
    deg = h * 360
    if 60 <= deg < 100:
        deg = 130 + 15 * (deg - 60) / 40  # verde-amarillo → esmeralda (130-145°): sin oliva
    elif 100 <= deg <= 160:
        deg = max(deg, 130)
    l = min(0.64, max(0.55, l))
    s = min(0.85, max(0.62, s))
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb((deg % 360) / 360, l, s))


# --- surco ---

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
    return clamp(dt / (FALL * (0.6 if short else 1.0)))


def landing(t, duration=0):
    """Ángulo en el disco donde queda una palabra que cae en t: justo a las 9 en punto (180°) de la pantalla."""
    return 180.0 - base(t, duration)


def word_centers(falls, halves, radii, gap_px, duration=0):
    """Centro (grados de disco) de cada palabra de una línea: donde aterriza, empujada atrás si pisa la anterior.

    halves: medio arco de cada palabra en px; radii: radio de su surco en px.
    """
    out = []
    for i, f in enumerate(falls):
        c = landing(f, duration)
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
    return a * clamp(tail / 8)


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
    prog = clamp(pos / duration) if duration and duration > 0 else 0.0
    return 0.93 - 0.50 * prog


def arm_in(pos, duration):
    """Brazo: 0 = en reposo fuera del disco, 1 = tocando. Entra al empezar y se levanta en los 1,5 s finales."""
    k = out_cubic((pos - 0.05) / 1.1)
    if duration and duration > 3:
        k *= 1 - in_out((pos - (duration - 1.5)) / 1.2)
    return k

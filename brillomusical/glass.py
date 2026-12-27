"""Vitral: catedral en penumbra; cada palabra es un panel de vidrio que se enciende desde atrás al cantarse (sin Qt).

Todo sale de la posición de la canción (pausa y saltos dan el mismo dibujo); golpe y drop, de su instante.
Momento firma del drop: el sol aparece tras el rosetón, que gira un paso de su simetría y proyecta manchas
de color sobre el suelo y la banda de la letra.
"""
import colorsys
import math
import random

from .effects import bump, clamp, env, jit, out_back, out_cubic, out_quint, smooth, stagger

STONE = (9, 8, 12)  # piedra en penumbra
LEAD = (6, 5, 8)  # plomo casi negro
INK = (14, 9, 16)  # letra pintada sobre el vidrio encendido
RESERVE = (46, 123, 255)  # azul de Chartres: carátula gris, negra o blanca
COBALT, RUBY, AMBER, VERDIGRIS = (30, 66, 176), (164, 24, 44), (206, 132, 26), (26, 122, 70)  # vidrios de catedral
CATHEDRAL = (COBALT, RUBY, AMBER, VERDIGRIS)
ACCENT_SHARE = 0.20  # solo uno de cada cinco vidrios lleva el color de la carátula
SIZE, CENTER = 0.118, 0.615  # tamaño de letra y centro del bloque (·alto)
ROSE_Y, ROSE_R = 0.245, 0.215  # rosetón (·alto)
SILL = 0.83  # alféizar: debajo empieza el suelo (·alto)
RINGS = 3  # anillos del rosetón (de dentro hacia fuera)
ANTIC, IGNITE, SETTLE, COOL, SUNG = 0.12, 0.10, 0.24, 0.25, 0.45
DROP = 1.6  # s: recogida 0-0,12, impacto 0,12-0,40, cola hasta 1,6
SPOTS = 8  # manchas de color que proyecta el rosetón


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _rgb(h, l, s):
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h % 1.0, l, s))


def accent(rgb):
    """Acento de la carátula con L 0,55-0,63 y S 0,65-0,85; amarillos hacia naranja y verde-amarillo hacia
    esmeralda (nunca oliva). Gris, negro o blanco: azul de Chartres."""
    h, l, s = _hls(rgb)
    if s < 0.18 or not 0.04 <= l <= 0.97:
        return RESERVE
    deg = h * 360
    if 40 <= deg < 70:
        deg -= 15
    elif 70 <= deg < 100:
        deg += 25
    return _rgb(deg / 360, min(0.63, max(0.55, l)), min(0.85, max(0.65, s)))


def second(acc):
    """Segunda voz (v2): el acento girado 150°, con las mismas reglas."""
    h, l, s = _hls(acc)
    return accent(_rgb(h + 150 / 360, l, s))


def glass_color(rnd, acc):
    """Color de un vidrio de la vidriera: de catedral, y el acento solo en ACCENT_SHARE de ellos."""
    return acc if rnd.random() < ACCENT_SHARE else rnd.choice(CATHEDRAL)


# --- palabra ---

def _antic(dur):
    return 0.06 if dur < 0.15 else ANTIC


def glow(tw, dur):
    """Opacidad del panel encendido: 0 → 1 en IGNITE (casi de golpe: las letras clara y oscura apenas se cruzan)
    y se enfría en COOL al acabar (la cantada lleva la misma letra oscura)."""
    if tw < 0:
        return 0.0
    if tw < dur:
        return out_quint(tw / IGNITE)
    return 1 - smooth((tw - dur) / COOL)


def halo(tw, dur):
    """Luz de detrás del panel (resplandor y haz al suelo): anticipa a 0,6 en los 120 ms previos."""
    a = _antic(dur)
    if tw < -a:
        return 0.0
    if tw < 0:
        return 0.6 * smooth((tw + a) / a)
    return glow(tw, dur) if tw >= dur else 0.6 + 0.4 * out_quint(tw / IGNITE)


def scale(tw, dur):
    """Escala del panel: encoge a 0,95 antes de encenderse, llega a ~1,04 con sobrepaso y asienta en 1,03."""
    a = _antic(dur)
    if tw < -a:
        return 1.0
    if tw < 0:
        return 1 - 0.05 * smooth((tw + a) / a)
    if tw < dur:
        return 0.95 + 0.08 * out_back(clamp(tw / SETTLE), 1.7)
    return 1 + 0.03 * (1 - smooth((tw - dur) / COOL))


def enter(pos, t0, i, n):
    """(dy en em, alfa) del panel i de n al entrar su línea (t0 = cuándo empieza el cruce): sube un poco,
    escalonado en ola; la línea entera en 0,30 s."""
    span = min(0.075 * max(0, n - 1), 0.14)
    k = out_quint((pos - t0 - 0.04 - stagger(i, n, span)) / 0.12)
    return 0.22 * (1 - k), k


# --- escena ---

def ring(dt, i):
    """Golpe en onda: brillo 0..1 del anillo i del rosetón, del centro hacia fuera."""
    return env(dt - 0.07 * i, 0.04, 0.35)


def chorus_ring(pos, i):
    """En el estribillo los anillos se encienden por turnos (0..1), por posición."""
    return 0.5 + 0.5 * math.sin(2 * math.pi * (0.45 * pos - i / RINGS))


def gather(dt):
    """Recogida del drop: la sala baja hasta un 15 % de luz en 0,12 s y la recupera en 0,25 s."""
    if dt < 0 or dt >= 0.37:
        return 0.0
    return 0.15 * (smooth(dt / 0.12) if dt < 0.12 else 1 - smooth((dt - 0.12) / 0.25))


def sun(dt):
    """Alfa del sol tras el rosetón: 0 → 0,45 en el impacto y se apaga en la cola."""
    if dt < 0.12 or dt >= DROP:
        return 0.0
    return 0.45 * out_quint((dt - 0.12) / 0.28) * (1 - smooth((dt - 0.40) / 1.2))


def spin(dt, period):
    """Giro del rosetón (grados): medio paso de su simetría en el impacto y el otro medio en la cola, así acaba
    igual que empezó (period = 360 / pétalos)."""
    if dt < 0.12 or dt >= DROP:
        return 0.0
    if dt < 0.40:
        return 0.5 * period * out_quint((dt - 0.12) / 0.28)
    return 0.5 * period * (1 + out_cubic((dt - 0.40) / 1.2))


def spot(dt, k, period):
    """Mancha k proyectada: (ángulo en grados desde la vertical, recorrido 0..1, alfa) o None.

    Salen del rosetón en abanico hacia abajo, caen en el impacto y se desplazan con el giro en la cola."""
    t = out_quint((dt - 0.12 - 0.05 * jit(k)) / 0.26)
    if dt < 0.12 or dt >= DROP or t <= 0:
        return None
    a = (k - (SPOTS - 1) / 2) * 13 + 4 * (jit(k, 3) - 0.5) + spin(dt, period)
    return a, t, t * (1 - smooth((dt - 0.40) / 1.2))


def chorus_spot(pos, k):
    """Estribillo: el rosetón proyecta su abanico de color, tenue y oscilando despacio (por posición)."""
    a = (k - (SPOTS - 1) / 2) * 13 + 6 * math.sin(0.35 * pos + jit(k, 3))
    return a, 1.0, 0.28 + 0.1 * math.sin(0.8 * pos + 6.28 * jit(k, 9))


def dusk(outro):
    """(oscuro 0..0,3, tinte ámbar 0..1) del final: atardece."""
    return 0.3 * outro, outro


def motes(k, pos, n):
    """Mota de polvo k en los haces: (x, y en 0..1 del haz, alfa) por posición (sube y deriva despacio)."""
    speed = 0.012 + 0.02 * jit(k, 1)
    y = 1 - (jit(k, 2) + speed * pos) % 1.0
    x = jit(k) + 0.04 * math.sin(0.4 * pos + 6.28 * jit(k, 4))
    return x % 1.0, y, (0.35 + 0.65 * jit(k, 5)) * bump(y)


def grid(x0, y0, x1, y1, cols, rows, jitter, seed):
    """Piezas irregulares: cuadrícula de cuadriláteros con vértices compartidos y movidos (bordes rectos)."""
    rnd = random.Random(seed)
    dx, dy = (x1 - x0) / cols, (y1 - y0) / rows
    pts = [[(x0 + i * dx + (rnd.uniform(-jitter, jitter) * dx if 0 < i < cols else 0),
             y0 + j * dy + (rnd.uniform(-jitter, jitter) * dy if 0 < j < rows else 0))
            for i in range(cols + 1)] for j in range(rows + 1)]
    return [(pts[j][i], pts[j][i + 1], pts[j + 1][i + 1], pts[j + 1][i]) for j in range(rows) for i in range(cols)]

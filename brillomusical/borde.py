"""Borde «Según el estilo»: eventos de la música y la letra, y geometría del contorno (sin Qt).

El contorno se dibuja como una cinta: s = distancia a lo largo del perímetro (empieza arriba a la
izquierda, sentido horario) y d = profundidad hacia dentro (0..grosor).
"""
import math
from collections import deque

from . import effects

MIN_FLASH_GAP = 0.34  # fotosensibilidad: nunca más de 3 subidas de brillo por segundo
GOLDEN = 0.6180339887


class Events:
    """Lo que ha pasado hace poco. Cada entrada de beats y words es (instante, número de orden[, duración])."""

    def __init__(self):
        self.beats, self.words = deque(maxlen=8), deque(maxlen=8)
        self.lines, self.drops, self.flashes = deque(maxlen=3), deque(maxlen=2), deque(maxlen=2)
        self.n_beats = self.n_words = self.n_lines = 0

    def _flash(self, now):
        if not self.flashes or now - self.flashes[-1] >= MIN_FLASH_GAP:
            self.flashes.append(now)

    def beat(self, now):
        self.n_beats += 1
        self.beats.append((now, self.n_beats))
        self._flash(now)

    def word(self, now, dur=0.3):
        self.n_words += 1
        self.words.append((now, self.n_words, max(0.05, dur)))

    def line(self, now):
        if self.lines and now - self.lines[-1][0] < 0.7:  # drop + verso seguidos: el barrido no salta a medias
            return
        self.n_lines += 1
        self.lines.append((now, self.n_lines))

    def drop(self, now):
        self.drops.append(now)
        self._flash(now)

    def flash(self, now):
        """Golpe 0..1 ya limitado: lo único que puede subir el brillo de todo el borde."""
        return max((effects.env(now - t, 0.06, 0.26) for t in self.flashes), default=0.0)

    def busy(self, now):
        """¿Queda alguna reacción en marcha (para seguir animando en pausa)?"""
        last = [q[-1][0] for q in (self.beats, self.words, self.lines) if q] + list(self.drops)[-1:]
        return bool(last) and now - max(last) < 2.1


def spot(k):
    """Sitio (0..1 del perímetro) para la cosa número k: repartidos sin amontonarse."""
    return (k * GOLDEN) % 1.0


def noise(i, k=0):
    """Azar fijo 0..1 para el elemento i (k elige otra tirada)."""
    x = math.sin(i * 12.9898 + k * 78.233) * 43758.5453
    return x - math.floor(x)


def dist(a, b, length):
    """Distancia con signo de b a a por el contorno cerrado, en (-length/2, length/2]."""
    return (a - b + length / 2) % length - length / 2


def items(spacing, s0, s1, length, margin=0.0):
    """(i, s) de elementos repartidos cada ~spacing px, cerrando sin costura, que caen en [s0, s1] ± margin."""
    n = max(1, round(length / spacing))
    step = length / n
    for i in range(math.floor((s0 - margin) / step), math.ceil((s1 + margin) / step) + 1):
        if s0 - margin <= i * step <= s1 + margin:
            yield i % n, i * step


def passes(strip, w, h, t):
    """Trozos de contorno que pinta una franja (0 arriba, 1 abajo, 2 izq., 3 der.):
    [(lado, s0, s1, recorte en coordenadas de pantalla)]. Las esquinas van a inglete (45°)."""
    top, right, bottom, left = 0, 3, 1, 2
    if strip == 0:
        return [(top, 0, w, [(0, 0), (w, 0), (w - t, t), (t, t)]),
                (right, w, w + t, [(w, 0), (w, t), (w - t, t)]),
                (left, 2 * (w + h) - t, 2 * (w + h), [(0, 0), (t, t), (0, t)])]
    if strip == 1:
        return [(bottom, w + h, 2 * w + h, [(0, h), (t, h - t), (w - t, h - t), (w, h)]),
                (right, w + h - t, w + h, [(w, h), (w - t, h - t), (w, h - t)]),
                (left, 2 * w + h, 2 * w + h + t, [(0, h), (0, h - t), (t, h - t)])]
    if strip == 3:
        return [(right, w + t, w + h - t, [(w - t, t), (w, t), (w, h - t), (w - t, h - t)])]
    return [(left, 2 * w + h + t, 2 * (w + h) - t, [(0, t), (t, t), (t, h - t), (0, h - t)])]


def to_screen(edge, s, d, w, h):
    """(x, y) de pantalla del punto (s, d) del contorno en el lado `edge` (misma numeración que las franjas)."""
    if edge == 0:
        return s, d
    if edge == 3:
        return w - d, s - w
    if edge == 1:
        return w - (s - w - h), h - d
    return d, h - (s - 2 * w - h)

"""Efectos del borde sin Qt: perímetro, partículas, ondas, fuego y envolventes de tiempo.

u es la posición en el perímetro (0..1), empezando arriba a la izquierda y en el sentido
de las agujas del reloj. depth es la distancia hacia dentro, en fracción del grosor del borde.
"""
import math
import random

MAX_SPARKS = 80
N_MOTES = 40
WAVE_TIME, WAVE_SIGMA, MAX_WAVES = 1.5, 0.04, 6


def perimeter_u(edge, a, w, h):
    """u del punto a (x en arriba/abajo, y en izquierda/derecha). edge: 0 arriba, 1 abajo, 2 izq., 3 der."""
    d = (a if edge == 0 else w + a if edge == 3 else w + h + (w - a) if edge == 1 else 2 * w + h + (h - a))
    return (d / (2 * (w + h))) % 1.0


def edge_point(u, w, h):
    """(x, y, nx, ny): punto del borde en u y la normal hacia dentro."""
    d = (u % 1.0) * 2 * (w + h)
    if d < w:
        return d, 0.0, 0.0, 1.0
    d -= w
    if d < h:
        return float(w), d, -1.0, 0.0
    d -= h
    if d < w:
        return w - d, float(h), 0.0, -1.0
    return 0.0, h - (d - w), 1.0, 0.0


def env(dt, rise, fall):
    """Envolvente de un golpe: sube lineal en `rise`, baja cuadrática en `fall`."""
    if dt < 0 or dt >= rise + fall:
        return 0.0
    if dt < rise:
        return dt / rise
    return (1 - (dt - rise) / fall) ** 2


# --- curvas comunes de los estilos de letra (docs/animacion.md §1): t en 0..1 salvo spring (segundos) ---
def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def out_cubic(t):
    return 1 - (1 - clamp(t)) ** 3


def out_quint(t):
    """Entrada fuerte (≈ cubic-bezier(0.23, 1, 0.32, 1)): arranca ya y frena largo."""
    return 1 - (1 - clamp(t)) ** 5


def in_out(t):
    """De A a B en pantalla (≈ cubic-bezier(0.77, 0, 0.175, 1))."""
    t = clamp(t)
    return 8 * t ** 4 if t < 0.5 else 1 - (2 - 2 * t) ** 4 / 2


def out_back(t, c=1.2):
    """Llegada con pasada: c=0,9 → 3 %, 1,0 → 4 %, 1,4 → 7 %, 1,7 → 10 %."""
    t = clamp(t) - 1
    return 1 + (c + 1) * t ** 3 + c * t * t


def spring(t, r=0.35, z=0.6):
    """Muelle amortiguado por respuesta r (s) y amortiguación z (<1); t en segundos. z=0,6 pasa 9,5 %, z=0,8 1,5 %."""
    if t <= 0:
        return 0.0
    w, s = 2 * math.pi / r, math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * t) * (math.cos(w * s * t) + z / s * math.sin(w * s * t))


def bump(t):
    """Ida y vuelta 0 → 1 → 0."""
    return math.sin(math.pi * clamp(t))


def jit(i, salt=0):
    """Aleatorio determinista 0..1 por índice."""
    return (i * 0.6180339 + salt * 0.7548777 + i * salt * 0.5698403) % 1.0  # el término cruzado separa las sales


def stagger(i, n, span=0.3):
    """Retraso del elemento i de n con huecos que se acortan (ola, no metrónomo)."""
    k = max(0.0, i - 0.35 * jit(i)) if 0 < i < n - 1 else i  # un poco de azar sin romper el orden
    return span * (1 - (1 - min(1.0, k / max(1, n - 1))) ** 2)


def circ(a, b):
    d = abs(a - b) % 1.0
    return min(d, 1 - d)


class Particles:
    """Motas que recorren el borde y chispas que saltan hacia dentro con los golpes."""

    def __init__(self, seed):
        self.rnd = random.Random(seed)
        r = self.rnd
        self.motes = [{"u": r.random(), "speed": r.uniform(0.01, 0.04) * r.choice((-1, 1)),
                       "phase": r.uniform(0, 6.28), "freq": r.uniform(0.15, 0.45)} for _ in range(N_MOTES)]
        self.sparks = []

    def update(self, now, dt, energy):
        k = 0.4 + 1.6 * energy  # con más energía, más rápido
        for m in self.motes:
            m["u"] = (m["u"] + m["speed"] * k * dt) % 1.0
        self.sparks = [s for s in self.sparks if now - s["t0"] < s["life"]]

    def burst(self, now, n=10, life=(0.6, 0.6), centers=2):
        r = self.rnd
        cs = [r.random() for _ in range(centers)]
        for i in range(n):
            self.sparks.append({"u": (cs[i % centers] + r.gauss(0, 0.012)) % 1.0, "drift": r.uniform(-0.015, 0.015),
                                "depth": r.uniform(0.4, 1.0), "t0": now, "life": r.uniform(*life)})
        del self.sparks[:-MAX_SPARKS]

    def positions(self, now):
        """(u, depth, alfa, tipo) de cada partícula viva."""
        for m in self.motes:
            s = 0.5 + 0.5 * math.sin(m["phase"] + now * 2 * math.pi * m["freq"])
            yield m["u"], 0.6 * s, 0.35 + 0.4 * (1 - s), "mote"
        for s in self.sparks:
            t = min(1.0, max(0.0, (now - s["t0"]) / s["life"]))
            yield ((s["u"] + s["drift"] * t) % 1.0, s["depth"] * (1 - (1 - t) ** 2), 1 - t, "spark")


class Waves:
    """Pulsos que salen del centro de abajo hacia los dos lados y se encuentran arriba en 1,5 s."""

    def __init__(self):
        self.pulses = []

    def launch(self, now):
        self.pulses = (self.pulses + [now])[-MAX_WAVES:]

    def prune(self, now):
        self.pulses = [t for t in self.pulses if now - t < WAVE_TIME]

    def value(self, u, now, uc):
        total = 0.0
        for t0 in self.pulses:
            age = now - t0
            if 0 <= age < WAVE_TIME:
                d, amp = 0.5 * age / WAVE_TIME, 1 - age / WAVE_TIME
                for c in (uc + d, uc - d):
                    total += amp * math.exp(-circ(u, c) ** 2 / (2 * WAVE_SIGMA ** 2))
        return min(1.0, total)


_rnd = random.Random(9)
_NOISE = [_rnd.random() for _ in range(256)]


def noise(x):
    """Ruido 1D suave y periódico (256)."""
    i = math.floor(x)
    f = x - i
    a, b = _NOISE[i % 256], _NOISE[(i + 1) % 256]
    return a + (b - a) * f * f * (3 - 2 * f)


def fire(u, now):
    """Intensidad 0..1 de las llamas en u: dos ruidos que se desplazan y un parpadeo suave de ~6 Hz
    (10 Hz caía en la banda fotosensible)."""
    n = 0.6 * noise(u * 40 + now * 1.6) + 0.4 * noise(u * 97 - now * 3.3)
    flicker = 0.9 + 0.1 * math.sin(2 * math.pi * 6 * now + u * 60)
    return max(0.0, min(1.0, (n - 0.3) * 2.2)) * flicker  # contraste alto: lenguas de fuego y huecos

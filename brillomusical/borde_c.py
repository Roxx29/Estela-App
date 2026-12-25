"""Bordes por estilo, grupo C: marquee, arcade, comic, hologram, flap, garden, storm, stitch (ver el contrato en borde_view.py).

Coordenadas: x = s (a lo largo del contorno), y = d (hacia dentro). Lo fijo va horneado en c.cache.
"""
import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from . import borde, effects


# --- comunes ---

def _blit(p):
    """Pegar sprites ya suavizados: con antialias el motor raster tarda bastante más."""
    p.setRenderHint(QPainter.Antialiasing, False)


def _vector(p, c):
    p.setRenderHint(QPainter.Antialiasing, not c.light)

def _bake(c, key, w, h, draw, smooth=True):
    """Pixmap de w×h px lógicos pintado una vez por draw(q)."""
    pm = c.cache.get(key)
    if pm is None:
        pm = QPixmap(max(1, math.ceil(w * c.dpr)), max(1, math.ceil(h * c.dpr)))
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.scale(pm.width() / w, pm.height() / h)
        q.setRenderHint(QPainter.Antialiasing, smooth and not c.light)
        q.setPen(Qt.NoPen)
        draw(q)
        q.end()
        c.cache[key] = pm
    return pm


def _period(c, nominal):
    """Periodo cercano a `nominal` que cabe un número entero de veces en el contorno (sin costura)."""
    return c.P / max(1, round(c.P / nominal))


def _tile(p, c, pm, L, h, off=0.0, y=0.0, arc=None):
    """Repite la tesela (periodo L) por el tramo visible, desplazada `off`; arc=(centro, medio) la limita."""
    spans = [(c.s0, c.s1)]
    if arc and arc[1] < c.P / 2:
        mid, half = arc
        spans = [(max(c.s0, mid - half + k), min(c.s1, mid + half + k)) for k in (-c.P, 0, c.P)]
    off %= L
    pw, ph = pm.width(), pm.height()
    for lo, hi in spans:
        if hi <= lo:
            continue
        x = math.floor((lo - off) / L) * L + off
        while x < hi:
            x0, x1 = max(lo, x), min(hi, x + L)
            p.drawPixmap(QRectF(x0, y, x1 - x0, h), pm, QRectF((x0 - x) / L * pw, 0, (x1 - x0) / L * pw, ph))
            x += L


def _put(p, pm, x, y, w, h, alpha=1.0):
    """Sprite centrado en (x, y)."""
    if alpha < 0.99:
        p.setOpacity(max(0.0, alpha))
    p.drawPixmap(QRectF(x - w / 2, y - h / 2, w, h), pm, QRectF(0, 0, pm.width(), pm.height()))
    if alpha < 0.99:
        p.setOpacity(1.0)


def _recent(c, events, life, margin):
    """(n, edad, s) de las palabras o versos recientes que se ven en este tramo."""
    for e in events:
        age = c.now - e[0]
        if 0 <= age < life:
            x = c.visible(borde.spot(e[1]) * c.P, margin)
            if x is not None:
                yield e[1], age, x


def _from_top(c, s):
    """Distancia a lo largo del contorno desde arriba-centro (de ahí salen los frentes del momento fuerte)."""
    return abs(borde.dist(s, c.w / 2, c.P))


def _front(c, secs=1.2, age=None):
    """Hasta dónde han llegado los dos frentes del momento fuerte (abajo-centro = P/2)."""
    u = min(1.0, max(0.0, (c.drop_age if age is None else age) / secs))
    return u * (2 - u * 0.5) / 1.5 * c.P / 2


def _drop_a(c):
    """Opacidad de lo que trae el momento fuerte: dura hasta que los frentes se juntan abajo."""
    return max(0.0, min(1.0, c.drop_age / 0.15, (1.8 - c.drop_age) / 0.5))


def _ease(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


def _pen(col, width, cap=Qt.RoundCap):
    return QPen(col, width, Qt.SolidLine, cap, Qt.RoundJoin)


# --- marquesina: riel oscuro con bombillas en persecución ---

def _bulb(c, i, level):
    """Bombilla r4 con nivel de encendido 0..4."""
    def draw(q):
        k = level / 4
        if k and not c.light:  # halo
            q.setBrush(c.color(i, 0.22 * k, white=0.2))
            q.drawEllipse(QPointF(12, 12), 11, 11)
            q.drawEllipse(QPointF(12, 12), 7.5, 7.5)
        q.setPen(_pen(QColor(0, 0, 0, 200), 1.2))
        q.setBrush(c.color(i, 0.75 + 0.25 * k, white=0.4 * k, black=0.6 * (1 - k)))
        q.drawEllipse(QPointF(12, 12), 4.5, 4.5)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor(255, 255, 255, round(60 + 180 * k)))
        q.drawEllipse(QPointF(10.6, 10.4), 1.4 + 0.5 * k, 1.4 + 0.5 * k)
    return _bake(c, ("bulb", i, level), 24, 24, draw)


def marquee(p, c):
    _blit(p)
    sp = 38 if c.light else 28
    n = 12 * max(1, round(c.P / sp / 12))  # múltiplo de 12: la persecución y la tesela cierran
    step = c.P / n
    L = 12 * step
    dark = [_bulb(c, k, 0) for k in range(3)]

    def rail(q):
        q.fillRect(QRectF(0, 1, L, 16), QColor(0, 0, 0, 120))
        q.fillRect(QRectF(0, 1, L, 2), c.color(0, 0.7))
        q.fillRect(QRectF(0, 16, L, 2), c.color(0, 0.6))
        for k in range(13):
            q.drawPixmap(QRectF(k * step - 12, -2.5, 24, 24), dark[k % 12 // 3 % 3], QRectF(dark[0].rect()))
    _tile(p, c, _bake(c, "rail", L, 24, rail), L, 24)
    words = [(x, effects.env(a, 0.05, 0.55)) for _, a, x in _recent(c, c.ev.words, 0.6, 90)]
    sweep = None
    if c.line:  # verso: barrido de luz
        t, k = c.ev.lines[-1]
        sweep = borde.spot(k) * c.P + 900 * (c.now - t)
    grow = 24 + 9 * c.beat

    def extra(s):
        v = 0.0
        for x, e in words:
            if abs(borde.dist(s, x, c.P)) < 3 * step:
                v = max(v, e)
        if sweep is not None and abs(borde.dist(s, sweep, c.P)) < 130:
            v = max(v, c.line)
        return v

    for i in range(math.floor(c.s0 / step) - 1, math.ceil(c.s1 / step) + 2):
        s = i * step
        lit = max(0.0, math.cos(2 * math.pi * ((i % 3) / 3 - c.now))) ** 1.5  # 1 vuelta por segundo
        lit = max(lit, extra(s))
        level = round(4 * lit)
        if not level:
            continue  # la apagada ya está en el riel
        size = grow if level > 1 else 24
        _put(p, _bulb(c, i % 12 // 3 % 3, level), s, 9.5, size, size)
    a = _drop_a(c)
    if a:  # segunda fila, en sentido contrario, que se abre desde arriba-centro
        front = _front(c)

        def row(q):
            for k in range(13):
                q.drawPixmap(QRectF(k * step - 14, -2, 28, 28), _bulb(c, 1 + k % 12 // 3 % 2, 0), QRectF(dark[0].rect()))
        p.setOpacity(a)
        _tile(p, c, _bake(c, "row2", L, 24, row), L, 24, y=17, arc=(c.w / 2, front))
        p.setOpacity(1.0)
        for i in range(math.floor(c.s0 / step) - 1, math.ceil(c.s1 / step) + 2):
            s = i * step
            if _from_top(c, s) <= front:
                lit = max(0.0, math.cos(2 * math.pi * ((i % 3) / 3 + 2 * c.now)))
                if lit > 0.2:
                    _put(p, _bulb(c, 1 + i % 12 // 3 % 2, round(4 * lit)), s, 29, 28, 28, a)


# --- arcade: píxeles gordos, ladrillos, monedas y marcianos ---

INVADER = (("..x.....x..", "...x...x...", "..xxxxxxx..", ".xx.xxx.xx.", "xxxxxxxxxxx", "x.xxxxxxx.x", "x.x.....x.x",
            "...xx.xx..."),
           ("..x.....x..", "x..x...x..x", "x.xxxxxxx.x", "xxx.xxx.xxx", "xxxxxxxxxxx", ".xxxxxxxxx.", "..x.....x..",
            ".x.......x."))
RUNNER = (("...xxxx...", "..xxxxxx..", "..x.xx.x..", "..xxxxxx..", "xxxxxxxxxx", "...xxxx...", "..xx..xx..",
           ".xx....xx."),
          ("...xxxx...", "..xxxxxx..", "..x.xx.x..", "..xxxxxx..", "..xxxxxx..", "x..xxxx..x", "....xx....",
           "...xxxx..."))


def _pixels(c, key, rows, col, px):
    """Sprite de píxeles con sombra negra."""
    w, h = len(rows[0]) * px + px, len(rows) * px + px

    def draw(q):
        for off, color in ((px, QColor(0, 0, 0, 170)), (0, col)):
            for y, row in enumerate(rows):
                for x, ch in enumerate(row):
                    if ch == "x":
                        q.fillRect(QRectF(x * px + off, y * px + off, px, px), color)
    return _bake(c, key, w, h, draw, smooth=False), w, h


def _coin(c, k):
    """Moneda de 3 anchos (gira)."""
    rows = (("..xxx..", ".xxxxx.", "xxx.xxx", "xxx.xxx", "xxx.xxx", ".xxxxx.", "..xxx.."),
            ("..xxx..", "..xxx..", ".xx.xx.", ".xx.xx.", ".xx.xx.", "..xxx..", "..xxx.."),
            ("...x...", "..xxx..", "..xxx..", "..xxx..", "..xxx..", "..xxx..", "...x..."))[k]
    return _pixels(c, ("coin", k), rows, c.color(2, 0.95, white=0.45), 2)


def arcade(p, c):
    p.setRenderHint(QPainter.Antialiasing, False)
    L = _period(c, 240)

    def floor(q):
        bw = L / 10
        for row in range(2):
            for k in range(-1, 11):
                x = k * bw + row * bw / 2
                q.fillRect(QRectF(x, row * 6, bw, 6), QColor(0, 0, 0, 180))
                q.fillRect(QRectF(x + 1, row * 6 + 1, bw - 3, 4), c.color(0, 0.75, black=0.15 * row))
                q.fillRect(QRectF(x + 1, row * 6 + 1, bw - 3, 1), c.color(0, 0.8, white=0.45))
    _tile(p, c, _bake(c, "floor", L, 12, floor, smooth=False), L, 12)

    coins = c.cache.get("coins")
    if coins is None:
        coins = c.cache["coins"] = [_coin(c, k) for k in (0, 1, 2, 1)]
    for i, s in c.items(180 if c.light else 110):  # monedas flotando
        pm, w, h = coins[int(c.now * 5 + i) % 4]
        bob = round(math.sin(c.now * 3 + i * 1.7)) * 2
        _put(p, pm, s, 23 + bob, w, h, 0.85)

    if c.beat:  # ecualizador de columnas de bloques
        k = c.ev.n_beats
        blocks = [c.color(1 if j < 2 else 2, 0.8 - 0.14 * j) for j in range(5)]
        for i, s in c.items(60 if c.light else 30):
            for j in range(round(c.beat * (1 + 3.5 * borde.noise(i, k)))):
                p.fillRect(QRectF(s - 6, 13 + j * 6, 12, 5), blocks[j])

    if c.ev.lines:  # el personaje avanza un trecho por verso
        t, k = c.ev.lines[-1]
        age = c.now - t
        pos = (k - 1 + _ease(age / 0.6)) * 190
    else:
        age, pos = 9, 0
    x = c.visible(pos % c.P)
    if x is not None:
        f = int(c.now * 8) % 2 if age < 0.6 else 0
        pm, w, h = _pixels(c, ("run", f), RUNNER[f], c.color(1, 0.95, white=0.25), 3)
        jump = 8 * math.sin(math.pi * age / 0.6) if age < 0.6 else 0
        _put(p, pm, round(x / 3) * 3, 25 + jump, w, h)

    a = _drop_a(c)
    if a:  # desfile de marcianos desde arriba-centro
        front = _front(c)
        march = int(c.drop_age * 12) * 6
        for i, s in c.items(130 if c.light else 76, 200):  # margen: se desplazan
            side = 1 if borde.dist(s, c.w / 2, c.P) >= 0 else -1
            x = s + side * march
            if _from_top(c, x) <= front:
                f = int(c.drop_age * 6 + i) % 2
                pm, w, h = _pixels(c, ("inv", f, i % 3), INVADER[f], c.color(i, 0.95, white=0.2), 3)
                _put(p, pm, x, 30, w, h, a)

    for _, a, x in _recent(c, c.ev.words, 0.65, 60):  # moneda que salta
        u = a / 0.65
        d = 16 + 30 * math.sin(math.pi * min(1.0, u * 1.1))
        alpha = min(1.0, a / 0.05) * min(1.0, (1 - u) * 3)
        pm, w, h = _coin(c, (0, 1, 2, 1)[int(a * 14) % 4])
        _put(p, pm, x, d, w * 1.7, h * 1.7, alpha)
        r = 8 + 26 * _ease(u)
        for dx, dy in ((-1, 0), (1, 0), (-0.7, 0.6), (0.7, 0.6)):
            p.fillRect(QRectF(x + dx * r - 3, 18 + dy * r - 3, 6, 6), c.color(2, alpha, white=0.5))


# --- cómic: trama, líneas de velocidad y bocadillos de estallido ---

def _streak(c, i):
    """Línea de velocidad horizontal: punta a la izquierda, gorda a la derecha."""
    def draw(q):
        q.setPen(_pen(c.color(i, 0.85, black=0.7), 0.8))
        q.setBrush(c.color(i, 0.9, white=0.35))
        q.drawPolygon(QPolygonF([QPointF(127, 1), QPointF(1, 4), QPointF(127, 7)]))
    return _bake(c, ("streak", i % 3), 128, 8, draw)


def _spike(c):
    """Línea radial: ancha en el borde de la pantalla, en punta hacia dentro."""
    def draw(q):
        q.setPen(_pen(c.color(2, 0.85, black=0.7), 0.8))
        q.setBrush(c.color(2, 0.9, white=0.35))
        q.drawPolygon(QPolygonF([QPointF(0.5, 0), QPointF(4, 43), QPointF(7.5, 0)]))
    return _bake(c, "spike", 8, 44, draw)


def _burst(c, i):
    """Estallido de 10 puntas con contorno negro."""
    def draw(q):
        for scale, col, pen in ((1.0, c.color(i, 0.95, white=0.15), 3.0), (0.55, c.color(i + 1, 0.95, white=0.5), 1.2)):
            pts = []
            for k in range(20):
                r = scale * (26 if k % 2 == 0 else 13) * (0.85 + 0.3 * borde.noise(k, i))
                a = math.pi * k / 10
                pts.append(QPointF(32 + r * math.cos(a) * 1.05, 32 + r * math.sin(a) * 0.85))
            q.setPen(QPen(QColor(8, 6, 14), pen, Qt.SolidLine, Qt.RoundCap, Qt.MiterJoin))
            q.setBrush(col)
            q.drawPolygon(QPolygonF(pts))
    return _bake(c, ("burst", i % 3), 64, 64, draw)


def comic(p, c):
    _blit(p)
    L = _period(c, 192)

    def tone(q):
        step = L / (12 if c.light else 24)
        for row, (d, r) in enumerate(((5, 3.6), (11.5, 2.8), (18, 1.9), (23.5, 1.1))):
            if c.light:
                r *= 1.3
            for k in range(-1, round(L / step) + 1):
                x = k * step + (step / 2 if row % 2 else 0)
                q.setBrush(c.color(0, 0.8 - 0.08 * row))
                q.drawEllipse(QPointF(x, d), r, r)
        q.fillRect(QRectF(0, 0, L, 3), QColor(8, 6, 14, 230))
        q.fillRect(QRectF(0, 3, L, 1.5), c.color(1, 0.8, white=0.4))
    _tile(p, c, _bake(c, "tone", L, 28, tone), L, 28)

    V = _period(c, 420)

    def speed(q):
        streak = _streak(c, 2)
        for k in range(-1, 2 if c.light else 3):
            s = k * V / (1 if c.light else 2)
            for j, (d, ln) in enumerate(((12, 110), (22, 70), (30, 44))):
                q.drawPixmap(QRectF(s + 37 * j - ln, d - (5.5 - j) / 2, ln, 5.5 - j), streak, QRectF(streak.rect()))
    a = _drop_a(c)
    p.setOpacity(1 - a)  # en el momento fuerte las sustituyen las del frente
    _tile(p, c, _bake(c, "speed", V, 34, speed), V, 34, c.now * 170)
    p.setOpacity(1.0)
    if c.beat:  # líneas radiales
        k = c.ev.n_beats
        spike = _spike(c)
        for i, s in c.items(72 if c.light else 40):
            ln = c.beat * (18 + 26 * borde.noise(i, k))
            _put(p, spike, s, ln / 2, 8, ln)

    if a:  # velocidad en todo el borde y estrellas
        front = _front(c)
        rush = _streak(c, 1)
        for i, s in c.items(150 if c.light else 80, 320):
            if _from_top(c, s) <= front:
                side = 1 if borde.dist(s, c.w / 2, c.P) >= 0 else -1
                d = 8 + 34 * borde.noise(i)
                x = s + side * c.drop_age * 130
                ln = 60 + 70 * borde.noise(i, 1)
                _put(p, rush, x - side * ln / 2, d, ln, 6, a)
                if i % 3 == 0:
                    _put(p, _burst(c, i), x, 14 + 22 * borde.noise(i, 2), 34, 34, a)

    for n, a, x in _recent(c, c.ev.words, 0.7, 60):  # ¡pam!
        size = 62 * (0.4 + 0.6 * min(1.0, a / 0.05) + 0.25 * effects.env(a - 0.05, 0.05, 0.15))
        _put(p, _burst(c, n), x, 26, size, size, min(1.0, (0.7 - a) * 3.5))

    _vector(p, c)
    for n, a, x in _recent(c, c.ev.lines, 0.7, 260):  # viñeta que cruza
        x += 140 * _ease(a / 0.7) - 70
        alpha = effects.env(a, 0.08, 0.6)
        box = QPolygonF([QPointF(x - 120, 6), QPointF(x + 110, 3), QPointF(x + 130, 40), QPointF(x - 104, 36)])
        p.setOpacity(alpha)
        p.setPen(Qt.NoPen)
        p.setBrush(c.color(n, 0.35, white=0.6))
        p.drawPolygon(box)
        p.setBrush(Qt.NoBrush)
        for col, width in ((QColor(8, 6, 14), 6.0), (c.color(n, white=0.5), 2.5)):
            p.setPen(QPen(col, width, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            p.drawPolygon(box)
    p.setOpacity(1.0)


# --- holograma: rejilla en perspectiva, escaneo, anillos y haces ---

def hologram(p, c):
    _blit(p)
    L = _period(c, 240)

    def grid(q):
        for d, a in ((2, 0.8), (7, 0.65), (14, 0.5), (23, 0.35), (33, 0.2)):
            if c.light and d in (7, 23):
                continue
            q.fillRect(QRectF(0, d, L, 2 if d == 2 else 1.2), c.color(0, 0.95 if d == 2 else a, white=0.25))
        n = 4 if c.light else 8
        for k in range(-2, n + 2):  # fugas: se abren al acercarse al centro de la pantalla
            x = k * L / n
            q.setPen(_pen(c.color(1, 0.8, white=0.2), 1.4))
            q.drawLine(QPointF(x, 1), QPointF(x + 18, 33))
            q.setPen(_pen(c.color(1, 0.55, white=0.2), 1.4))
            q.drawLine(QPointF(x + 18, 1), QPointF(x, 33))
    _tile(p, c, _bake(c, "grid", L, 36, grid), L, 36)

    def scan(q):
        for k in range(12):
            q.fillRect(QRectF(k * 4, 0, 4, 42), c.color(2, 0.03 * k, white=0.2))
        q.fillRect(QRectF(48, 0, 2.5, 42), c.color(2, 0.9, white=0.5))
    pm = _bake(c, "scan", 52, 42, scan)
    gap = _period(c, 640)
    off = (c.now * 60) % gap
    for _, s in borde.items(gap, c.s0 - off, c.s1 - off, c.P, 90):
        _put(p, pm, s + off, 21, 52, 42)
    if c.line:  # escaneo rápido del verso
        t, k = c.ev.lines[-1]
        x = c.visible((borde.spot(k) * c.P + (c.now - t) * 900) % c.P, 90)
        if x is not None:
            _put(p, pm, x, 24, 110, 48, c.line)

    if c.ev.beats and c.beat:  # anillos elípticos que se abren
        age = c.now - c.ev.beats[-1][0]
        if age < 0.34:
            r = 18 + 70 * _ease(age / 0.34)

            def ring(q):
                q.setBrush(Qt.NoBrush)
                q.setPen(_pen(c.color(1, 0.9, white=0.35), 2.4))
                q.drawEllipse(QPointF(92, 28), 89, 25)
                if not c.light:
                    q.drawEllipse(QPointF(92, 28), 49, 14)
            pm = _bake(c, "ring", 184, 56, ring)
            for i, s in c.items(_period(c, 420 if c.light else 260), 110):
                _put(p, pm, s, 14, r * 184 / 89, r * 56 / 89, c.beat)

    def cone(q):
        for half, a in ((34, 0.16), (20, 0.18), (8, 0.25)):
            q.setBrush(c.color(2, a, white=0.3))
            q.drawPolygon(QPolygonF([QPointF(33, 0), QPointF(35, 0), QPointF(34 + half, 54), QPointF(34 - half, 54)]))
        q.setBrush(c.color(2, 0.6, white=0.4))
        q.drawEllipse(QPointF(34, 2), 9, 3)

    a = _drop_a(c)
    if a:
        front = _front(c)
        for i, s in c.items(180 if c.light else 110):
            if _from_top(c, s) <= front:
                _put(p, _bake(c, "cone", 68, 54, cone), s, 27, 68, 54, a)

    for n, a, x in _recent(c, c.ev.words, 0.7, 60):  # haz con motas
        alpha = effects.env(a, 0.05, 0.65)
        for _ in range(2):  # más denso que los conos del momento fuerte
            _put(p, _bake(c, "cone", 68, 54, cone), x, 25, 76, 50, alpha)
        for k in range(3 if c.light else 6):
            u = min(1.0, a / 0.7 + borde.noise(n, k) * 0.3)
            mx = x + (borde.noise(n, k + 9) - 0.5) * 70 * (0.4 + u)
            p.fillRect(QRectF(mx - 2, 6 + 40 * u, 4, 2), c.color(k, alpha, white=0.5))


# --- tablero de fichas que voltean ---

TW, TH = 16, 24


def _flap(c, i):
    """Ficha: i = None oscura; 0..2 de color; 3..5 de color y encendida."""
    def draw(q):
        dark = i is None
        k = 0 if dark else i
        top = c.color(k, 0.72, black=0.72) if dark else c.color(k, 0.85, white=0.45 if i > 2 else 0.0)
        low = c.color(k, 0.72, black=0.82) if dark else c.color(k, 0.85, white=0.3 if i > 2 else 0.0,
                                                               black=0 if i > 2 else 0.25)
        q.setPen(_pen(QColor(0, 0, 0, 200), 1.0))
        q.setBrush(top)
        q.drawRoundedRect(QRectF(0.5, 0.5, TW - 1, TH - 1), 2.5, 2.5)
        q.fillRect(QRectF(1, TH / 2, TW - 2, TH / 2 - 1.5), low)
        q.fillRect(QRectF(0, TH / 2 - 0.8, TW, 1.6), QColor(0, 0, 0, 220))
        if not c.light:
            q.fillRect(QRectF(2, 1.5, TW - 4, 1.2), c.color(k, 0.8 if dark else 0.9, white=0.5))
            for x in (0, TW - 2):
                q.fillRect(QRectF(x, TH / 2 - 2.5, 2, 5), c.color(k, 0.8, white=0.25))
    return _bake(c, ("flap", i), TW, TH, draw)


def flap(p, c):
    _blit(p)
    n = max(1, round(c.P / (27 if c.light else 19)))
    step = c.P / n
    flips = {}  # ficha -> (avance del volteo 0..1, color nuevo)

    def turn(i, age, hold, col):
        """Voltea a `col` (0.18 s), aguanta y vuelve."""
        if 0 <= age < 0.18:
            flips[i % n] = (age / 0.18, None, col)
        elif 0.18 <= age < 0.18 + hold:
            flips[i % n] = (1.0, None, col)
        elif 0.18 + hold <= age < 0.36 + hold:
            flips[i % n] = ((age - 0.18 - hold) / 0.18, col, None)

    for t, k in c.ev.beats:
        if c.now - t < 0.6:
            for j in range(8):
                turn(int(borde.spot(k * 8 + j) * n), c.now - t - 0.012 * j, 0.1, j % 3)
    for t, k in c.ev.lines:
        if c.now - t < 1.3:
            start = int(borde.spot(k) * n)
            for j in range(22):
                turn(start + j, c.now - t - 0.025 * j, 0.2, k % 3)
    for t, k, _ in c.ev.words:
        if c.now - t < 1.1:
            start = int(borde.spot(k) * n)
            for j in range(6):
                turn(start + j, c.now - t - 0.04 * j, 0.45, 3 + k % 3)
    pms = {col: _flap(c, col) for col in (None, 0, 1, 2, 3, 4, 5)}
    src = QRectF(pms[None].rect())
    for i in range(math.floor(c.s0 / step) - 1, math.ceil(c.s1 / step) + 1):
        k = i % n
        x = i * step
        base = (k // 8) % 3 if k % 8 == 3 else None
        f = flips.get(k)
        if c.drop_age < 2.0:
            age = c.drop_age - _from_top(c, x) / (c.P / 2) * 1.2
            if 0 <= age < 0.66:
                turn(k, age, 0.3, 3 + k % 3 if k % 2 else k % 3)
                f = flips.get(k)
        if f is None:
            p.drawPixmap(QRectF(x - TW / 2, 2, TW, TH), pms[base], src)
        else:
            u, old, new = f
            old, new = base if old is None else old, base if new is None else new
            h = max(2.0, TH * abs(math.cos(math.pi * u)))
            pop = 3 * math.sin(math.pi * u)  # la ficha se despega al girar
            p.drawPixmap(QRectF(x - TW / 2, 2 + (TH - h) / 2 + pop, TW, h), pms[old if u < 0.5 else new], src)


# --- jardín: hierba que se mece, flores que se abren ---

def _flower(c, i):
    def draw(q):
        q.translate(20, 20)
        q.setPen(_pen(c.color(i, 0.9, black=0.65), 1.2))
        q.setBrush(c.color(i, 0.95, white=0.25))
        for _ in range(6):
            q.drawEllipse(QRectF(-5.5, -18, 11, 17))
            q.rotate(60)
        q.setBrush(c.color(i + 1, white=0.5))
        q.drawEllipse(QPointF(0, 0), 5.5, 5.5)
    return _bake(c, ("flor", i % 3), 40, 40, draw)


def garden(p, c):
    _blit(p)
    L = _period(c, 600)

    def grass(q):
        for layer in (0,) if c.light else (1, 0):
            sp = 12 if c.light else 6
            n = round(L / sp)
            paths = [QPainterPath(), QPainterPath()]
            for k in range(n):
                x = k * L / n + layer * 3
                h = 8 + 14 * borde.noise(k, layer) - layer * 2
                bend = (borde.noise(k, layer + 2) - 0.5) * 16
                for dx in (-L, 0, L):
                    path = paths[k % 2]
                    path.moveTo(x + dx - 2.4, 0)
                    path.quadTo(x + dx - 1, h * 0.6, x + dx + bend, h)
                    path.quadTo(x + dx + 1.5, h * 0.5, x + dx + 2.4, 0)
                    path.closeSubpath()
            for j, path in enumerate(paths):
                q.setPen(_pen(c.color(j, 0.6, black=0.6), 0.8) if not c.light else Qt.NoPen)
                q.setBrush(c.color(layer + j, 0.72 - 0.1 * layer, white=0.12 * j, black=0.25 * layer))
                q.drawPath(path)
            if not layer:  # tallos con capullo
                for k in range(7):
                    x = (k + 0.5) * L / 7
                    stem = QPainterPath(QPointF(x, 0))
                    stem.quadTo(x - 9, 16, x + 3, 27)
                    q.setBrush(Qt.NoBrush)
                    q.setPen(_pen(c.color(k, 0.75, black=0.2), 2.0))
                    q.drawPath(stem)
                    q.setPen(_pen(c.color(k, 0.8, black=0.65), 1.0))
                    q.setBrush(c.color(k + 1, 0.85, white=0.3))
                    q.drawEllipse(QPointF(x + 3, 28), 3.5, 5)
    _tile(p, c, _bake(c, "grass", L, 36, grass), L, 36, math.sin(c.now * 1.3) * (3 + 3 * c.beat))

    for t, k in list(c.ev.beats)[-3:]:  # polen que sube con la brisa
        age = c.now - t
        if age < 0.9:
            a = effects.env(age, 0.06, 0.84)
            for i, s in c.items(200 if c.light else 120):
                d = 18 + 28 * _ease(age / 0.9) * (0.4 + 0.6 * borde.noise(i, k))
                c.dot(p, s + (borde.noise(i, k + 1) - 0.5) * 40 + 25 * age, d, 5, 2, a, white=0.4)

    a = _drop_a(c)
    if a:  # enredadera con flores que crece desde arriba-centro
        front = _front(c)
        V = _period(c, 540)
        wave = 6 * math.pi / V

        def vine(q):
            path = QPainterPath(QPointF(-8, 12 + 10 * math.sin(-8 * wave)))
            for x in range(0, int(V) + 16, 8):
                path.lineTo(x, 12 + 10 * math.sin(x * wave))
            q.setBrush(Qt.NoBrush)
            for col, width in ((c.color(0, black=0.65), 5.0), (c.color(0, white=0.15), 2.8)):
                q.setPen(_pen(col, width))
                q.drawPath(path)
        p.setOpacity(a)
        _tile(p, c, _bake(c, "vine", V, 26, vine), V, 26, y=12, arc=(c.w / 2, front))
        p.setOpacity(1.0)
        for i, s in c.items(140 if c.light else 75):
            behind = front - _from_top(c, s)
            if behind > 0:
                size = 32 * _ease(behind / 250)
                _put(p, _flower(c, i), s, 24 + 10 * math.sin(s * wave), size, size, a)

    _vector(p, c)  # tallos y pétalos se dibujan al vuelo
    for n, a, x in _recent(c, c.ev.words, 2.0, 60):  # flor que brota, se abre y se va
        grow = _ease(a / 0.25)
        fade = min(1.0, (2.0 - a) / 0.6)
        top = 6 + 30 * grow + 5 * borde.noise(n)
        sx = x + 3 * math.sin(c.now * 1.3 + n)
        p.setOpacity(0.9 * fade)
        p.setPen(_pen(c.color(0, black=0.2), 2.4))
        p.drawLine(QPointF(x, 2), QPointF(sx, top))
        p.setPen(Qt.NoPen)
        size = 10 + 24 * _ease((a - 0.1) / 0.35)
        _put(p, _flower(c, n), sx, top, size, size, fade)

    for n, a, x in _recent(c, c.ev.lines, 1.6, 200):  # pétalos que caen
        alpha = min(1.0, a / 0.08) * min(1.0, (1.6 - a) / 0.6)
        for k in range(8 if c.light else 18):
            px = x + (borde.noise(n, k) - 0.5) * 340 + 40 * a + 8 * math.sin(a * 5 + k)
            d = 8 + 40 * min(1.0, a / 1.6 * (0.6 + borde.noise(n, k + 30)))
            p.setBrush(c.color(k, 0.85 * alpha, white=0.45))
            p.drawEllipse(QPointF(px, d), 4.5, 2.2 + 1.5 * math.sin(a * 6 + k))


# --- tormenta: nubes, lluvia fina y rayos quebrados ---

def _bolt(q, c, pts, core):
    """Rayo quebrado con halo y núcleo claro (solo al hornear)."""
    poly = QPolygonF(pts)
    q.setBrush(Qt.NoBrush)
    for col, width in ((c.color(1, 0.3, white=0.2), core * 4.5), (c.color(1, 0.9, black=0.35), core * 2),
                       (c.color(2, white=0.75), core)):
        if not (c.light and width > core * 4):
            q.setPen(_pen(col, width))
            q.drawPolyline(poly)


def storm(p, c):
    _blit(p)
    L = _period(c, 640)

    def clouds(q):
        for layer in (0,) if c.light else (1, 0):
            n = 14 if c.light else 22
            for dy, col in ((2.0, c.color(1, 0.7, white=0.25)), (0.0, c.color(1 if c.light else layer, 0.72, black=0.55 + 0.15 * layer))):
                q.setBrush(col)
                path = QPainterPath()
                path.setFillRule(Qt.WindingFill)
                for k in range(n):
                    x = (k + borde.noise(k, layer)) * L / n
                    rx = (26 if c.light else 18) + 16 * borde.noise(k, layer + 3)
                    ry = 7 + 9 * borde.noise(k, layer + 5) + 4 * layer
                    for dx in (-L, 0, L):
                        path.addEllipse(QPointF(x + dx, dy + 1), rx, ry)
                q.drawPath(path)
    RL, fall = _period(c, 200), 22

    def rain(q):
        q.setPen(_pen(c.color(2, 0.75, white=0.35), 1.2))
        for k in range(10 if c.light else 22):
            x, y = borde.noise(k, 7) * RL, borde.noise(k, 8) * fall
            for j in range(-1, 3):
                q.drawLine(QPointF(x, y + j * fall), QPointF(x - 3, y + j * fall + 8))
    pm = _bake(c, "rain", RL, fall * 2, rain)

    def falling(off_s, speed, alpha):
        off = (c.now * speed) % fall
        src = QRectF(0, (fall - off) * c.dpr, pm.width(), 28 * c.dpr)
        k = math.floor((c.s0 - off_s % RL) / RL)
        p.setOpacity(alpha)
        while k * RL + off_s % RL < c.s1:
            p.drawPixmap(QRectF(k * RL + off_s % RL, 17, RL, 28), pm, src)
            k += 1
        p.setOpacity(1.0)

    falling(0, 55, 0.75)
    if c.beat:  # arrecia
        falling(RL / 2, 55, c.beat)
    _tile(p, c, _bake(c, "clouds", L, 30, clouds), L, 30, -c.now * 13)

    for n, a, x in _recent(c, c.ev.lines, 0.7, 120):  # resplandor dentro de la nube
        c.dot(p, x, 8, 75, 1, 0.55 * effects.env(a, 0.08, 0.6), white=0.2)

    B = _period(c, 640)

    def jagged(k):  # rayo sin fin: tesela periódica
        def draw(q):
            m = round(B / 16)
            _bolt(q, c, [QPointF(j * B / m, 15 + (borde.noise(j % m, 11 + k) - 0.5) * 20) for j in range(-1, m + 2)],
                  2.6 - 0.5 * k)
        return _bake(c, ("jag", k), B, 30, draw)

    def spark(q):
        _bolt(q, c, [QPointF(6 + j * 15, 12 + (borde.noise(j, 4) - 0.5) * 16) for j in range(7)], 1.3)
    pm = _bake(c, "spark", 102, 24, spark)
    gap = _period(c, 900)
    off = (c.now * 90) % gap
    for _, s in borde.items(gap, c.s0 - off, c.s1 - off, c.P, 130):  # chispas lentas bajo las nubes
        _put(p, pm, s + off, 20, 102, 24, 0.7)

    if c.drop_age < 1.2:  # tres rayos escalonados, un solo fundido
        p.setOpacity(effects.env(c.drop_age, 0.05, 1.1))
        for k in range(2 if c.light else 3):
            front = _front(c, 0.7, c.drop_age - 0.09 * k)
            _tile(p, c, jagged(k), B, 30, k * 137, y=13 * k - 3, arc=(c.w / 2, front))
        p.setOpacity(1.0)

    def short(v):
        def draw(q):
            pts = [QPointF(10 + j * 9 + (borde.noise(v, j) - 0.5) * 16, 6 + j * 6.5) for j in range(7)]
            _bolt(q, c, pts, 2.0)
            _bolt(q, c, [pts[3], pts[3] + QPointF(-8, 9), pts[3] + QPointF(-4, 17)], 1.2)
        return _bake(c, ("short", v), 80, 56, draw)

    for n, a, x in _recent(c, c.ev.words, 0.55, 80):  # rayo corto
        _put(p, short(n % 4), x, 28, 80, 56, 0.9 * effects.env(a, 0.05, 0.5))


# --- bordado: tela, pespunte doble, cruces y flores ---

def _stitches(p, c, lines, i, width=2.6, alpha=0.95):
    """Puntadas en lote: sombra y hebra."""
    if not lines:
        return
    if not c.light:
        p.setPen(_pen(QColor(0, 0, 0, round(150 * alpha)), width + 0.6))
        p.drawLines([ln.translated(1.2, 1.5) for ln in lines])
    p.setPen(_pen(c.color(i, alpha, white=0.2), width))
    p.drawLines(lines)
    p.setPen(Qt.NoPen)


def _bloom(c, i, stage):
    """Flor bordada cosida hasta `stage` de 6 pétalos."""
    def draw(q):
        for k in range(stage):
            a = math.pi * k / 3 + 0.3
            for j in (-0.32, 0.0, 0.32):
                line = QLineF(20 + 4 * math.cos(a), 20 + 4 * math.sin(a),
                              20 + (17 - 14 * j * j) * math.cos(a + j), 20 + (17 - 14 * j * j) * math.sin(a + j))
                q.setPen(_pen(QColor(0, 0, 0, 150), 3.2))
                q.drawLine(line.translated(1, 1.4))
                q.setPen(_pen(c.color(i, white=0.3 if j else 0.1), 2.4))
                q.drawLine(line)
        if stage == 6:
            q.setPen(_pen(c.color(i + 1, white=0.6), 6))
            q.drawPoint(QPointF(20, 20))
    return _bake(c, ("bloom", i % 3, stage), 40, 40, draw)


def stitch(p, c):
    _blit(p)
    L = _period(c, 640)
    m = round(L / 16)

    def stitches(i, d):
        return [QLineF(k * L / m + 3, d, k * L / m + 13, d) for k in range(-1, m + 1)]

    def cloth(q):
        q.fillRect(QRectF(0, 0, L, 30), c.color(0, 0.17))
        q.fillRect(QRectF(0, 30, L, 1.2), c.color(0, 0.4, black=0.3))
        _stitches(q, c, stitches(0, 6), 0)
    _tile(p, c, _bake(c, "cloth", L, 32, cloth), L, 32)

    def seam(i):
        return _bake(c, ("seam", i), L, 9, lambda q: _stitches(q, c, stitches(i, 4), i))

    # segunda costura: cambia de color avanzando en cada verso
    k = c.ev.n_lines
    if c.ev.lines:
        start, reach = borde.spot(k) * c.P, _ease((c.now - c.ev.lines[-1][0]) / 0.68) * c.P / 2
    else:
        start, reach = 0.0, c.P / 2
    _tile(p, c, seam(1 + k % 2), L, 9, 8, y=19, arc=(start, reach))
    if reach < c.P / 2:
        _tile(p, c, seam(1 + (k - 1) % 2), L, 9, 8, y=19, arc=(start + c.P / 2, c.P / 2 - reach))

    def cross(q):
        _stitches(q, c, [QLineF(3, 3, 13, 13), QLineF(3, 13, 13, 3)], 2, 2.8)
    pm = _bake(c, "cross", 16, 16, cross)
    size = 16 * (1 + 0.4 * c.beat)
    a = _drop_a(c)
    front = _front(c) if a else 0.0
    for i, s in c.items(110 if c.light else 60):
        _put(p, pm, s, 14.5, size, size, 1 - a if a and _from_top(c, s) <= front else 1.0)  # ahí van las flores

    if a:  # flores que se van cosiendo desde arriba-centro
        for i, s in c.items(200 if c.light else 120):
            behind = front - _from_top(c, s)
            if behind > 0:
                _put(p, _bloom(c, i, min(6, 1 + int(behind / 60))), s, 24, 46, 46, a)

    _vector(p, c)
    for w, a, x in _recent(c, c.ev.words, 1.0, 150):  # tramo que se cose en vivo, con su aguja
        fade = min(1.0, a / 0.05) * min(1.0, (1.0 - a) / 0.35)
        reach = 130 * _ease(a / 0.45)
        pts = [(x + j * 11, 33 if j % 2 else 45) for j in range(int(reach // 11) + 1)]
        last = pts[-1]
        tip = (x + reach, last[1] + (45 - 33 if last[1] == 33 else 33 - 45) * (reach % 11) / 11)
        pts.append(tip)
        p.setOpacity(fade)
        _stitches(p, c, [QLineF(*u, *v) for u, v in zip(pts, pts[1:])], w, 2.8)
        if a < 0.6:  # aguja
            eye = QPointF(tip[0] + 16, tip[1] - 13)
            for col, width in ((QColor(20, 20, 26), 4.0), (QColor(225, 228, 235), 2.0)):
                p.setPen(_pen(col, width))
                p.drawLine(QPointF(*tip), eye)
            p.setPen(_pen(QColor(20, 20, 26), 1.2))
            p.drawLine(eye - QPointF(4, -3.2), eye - QPointF(1.5, -1.2))
            p.setPen(Qt.NoPen)
        p.setOpacity(1.0)


BORDERS = {"marquee": (marquee, 0.4), "arcade": (arcade, 0.35), "comic": (comic, 0.35), "hologram": (hologram, 0.45),
           "flap": (flap, 0.3), "garden": (garden, 0.35), "storm": (storm, 0.45), "stitch": (stitch, 0.3)}

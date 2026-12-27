"""Bordes por estilo, grupo B: poster, dust, tide, glass, chalk, origami, lava, cubes, fireworks (ver el contrato en borde_view.py)."""
import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
                           QRadialGradient)

from . import borde, cubes, dust, fireworks, glass, lava, origami, tide
from .effects import clamp, out_cubic, smooth

TAU = 2 * math.pi
BLACK = QColor(0, 0, 0)
GOLD, GOLD_HI = QColor(255, 196, 92), QColor(255, 236, 178)  # oro limpio (sin oliva)


# ---------- ayudas comunes ----------

def _side(c, s):
    """(inicio, largo) del lado de la pantalla donde cae s."""
    s, w, h = s % c.P, c.w, c.h
    if s < w:
        return 0.0, w
    if s < w + h:
        return float(w), h
    if s < 2 * w + h:
        return float(w + h), w
    return float(2 * w + h), h


def _xy(c, s):
    """(x, y) de pantalla del punto s del filo."""
    s, w, h = s % c.P, c.w, c.h
    if s < w:
        return s, 0.0
    if s < w + h:
        return float(w), s - w
    if s < 2 * w + h:
        return w - (s - w - h), float(h)
    return 0.0, h - (s - 2 * w - h)


def _ray(c, deg):
    """s del filo donde llega un rayo desde el centro de la pantalla, deg grados desde la vertical hacia abajo."""
    w, h = c.w, c.h
    dx, dy = math.sin(math.radians(deg)), math.cos(math.radians(deg))
    k = min(w / 2 / abs(dx) if dx else 1e9, h / 2 / abs(dy) if dy else 1e9)
    x, y = w / 2 + dx * k, h / 2 + dy * k
    if y >= h - 0.5:
        return w + h + (w - x)
    if y <= 0.5:
        return x
    return w + y if x >= w - 0.5 else 2 * w + h + (h - y)


def _sides(c):
    """(inicio, largo) de los 4 lados: arriba, derecha, abajo, izquierda."""
    return (0.0, c.w), (c.w, c.h), (c.w + c.h, c.w), (2 * c.w + c.h, c.h)


def _touches(c, a, b, m=60):
    """¿El tramo pintado toca [a, b] del contorno (± m)?"""
    return c.s1 + m > a and c.s0 - m < b


def _live(c):
    """Luz general: el final (lift bajo) se apaga; de estrofa en adelante, entera."""
    return clamp(0.4 + 1.5 * c.lift, 0.4, 1.0)

def _pen(col, width):
    return QPen(col, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def _black(alpha):
    return QColor(0, 0, 0, round(alpha * 255))


def _ease(t):
    return 1 - (1 - max(0.0, min(1.0, t))) ** 3


def _drift(c, spacing, speed, margin=None, extra=0.0):
    """Como c.items, pero el conjunto avanza a `speed` px/s (sin costura)."""
    off = (c.now * speed + extra) % c.P
    m = c.T if margin is None else margin
    for i, s in borde.items(spacing, c.s0 - off, c.s1 - off, c.P, m):
        yield i, s + off


def _tiles(c, w, speed=0.0, extra=0):
    """s de las teselas de ancho ~w (desplazadas a `speed` px/s) que tocan el tramo, ni una más."""
    off = (c.now * speed) % c.P
    for i, s in borde.items(w, c.s0 - w - extra - off, c.s1 + extra - off, c.P):
        yield i, s + off


def _words(c, life, margin):
    """(n, edad, s) de cada palabra reciente que cae cerca de este tramo."""
    for t, n, _ in c.ev.words:
        age = c.now - t
        if 0 <= age < life:
            x = c.visible(borde.spot(n) * c.P, margin)
            if x is not None:
                yield n, age, x


def _fade(age, life):
    """Entra en 50 ms y se va suave."""
    return min(1.0, age / 0.05) * min(1.0, max(0.0, (life - age) / (life * 0.5)))


def _sweep(c, speed, reach):
    """Función s -> 0..1: un bulto que recorre el borde con cada verso."""
    if not c.line:
        return lambda s: 0.0
    t, n = c.ev.lines[-1]
    mid, k, P = borde.spot(n) * c.P + (c.now - t) * speed, c.line, c.P
    return lambda s: k * max(0.0, 1 - abs(borde.dist(s, mid, P)) / reach)


def _grid(c, step, margin):
    """s de una malla global (igual en todos los tramos) que cubre el tramo."""
    k0, k1 = math.floor((c.s0 - margin) / step), math.ceil((c.s1 + margin) / step)
    return [k * step for k in range(k0, k1 + 1)]


def _strip(p, pts):
    """Polilínea como segmentos de punta plana: con trazo ancho es ~10 veces más rápida que drawPolyline."""
    pen = p.pen()
    pen.setCapStyle(Qt.FlatCap)
    p.setPen(pen)
    p.drawLines([QLineF(a, b) for a, b in zip(pts, pts[1:])])


def _aa(p, c, on):
    """Antialias fuera para rectángulos y rellenos grandes (caro y no se nota)."""
    p.setRenderHint(QPainter.Antialiasing, on and not c.light)


def _poly(p, pts):
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def _cached(c, key, make):
    v = c.cache.get(key)
    if v is None:
        v = c.cache[key] = make()
    return v


def _pixmap(c, w, h, paint):
    pm = QPixmap(max(1, round(w * c.dpr)), max(1, round(h * c.dpr)))
    pm.setDevicePixelRatio(c.dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing, not c.light)
    paint(q)
    q.end()
    return pm


# ---------- cartel: bloques suizos, filetes y círculos ----------

POSTER_SLANT = math.tan(math.radians(30))  # el mismo ángulo que los bloques del drop de la escena


def _poster_sweep(p, c):
    """Drop: barrido diagonal a 30° de bloques planos por cada lado; entra 0,12-0,40 s y sale 1,40-1,70 s."""
    dt = c.drop_age
    head, tail = _ease((dt - 0.12) / 0.28), _ease((dt - 1.40) / 0.30)
    if head <= tail:
        return
    fill = (c.color(0, 0.9), _black(0.85), c.color(1, 0.9), c.color(2, 0.9))
    cell = 84
    p.setPen(Qt.NoPen)
    _aa(p, c, True)
    for i, x in c.items(cell, 60):
        start, length = _side(c, x)
        u = ((x % c.P) - start) / length
        a, b = min(1.0, (head - u) * length / cell), min(1.0, (u - tail) * length / cell)
        if a <= 0 or b <= 0:
            continue
        x0, x1 = x + cell * (1 - b), x + cell * a
        depth = 22 + 12 * borde.noise(i, 5)
        off = depth * POSTER_SLANT
        p.setBrush(fill[i % 4])
        _poly(p, ((x0, 0), (x1 + 1, 0), (x1 + 1 - off, depth), (x0 - off, depth)))
    p.setBrush(Qt.NoBrush)


def _poster(p, c):
    step = 0.0
    if c.ev.lines:  # cada verso, un paso de 60 px
        t, n = c.ev.lines[-1]
        step = 60 * (n - 1 + _ease((c.now - t) / 0.3))
    beat_n = c.ev.beats[-1][1] if c.ev.beats else 0
    live = _live(c)
    fill = [c.color(0, 0.85 * live), c.color(1, 0.85 * live), _black(0.8 * live)]
    _aa(p, c, False)
    if c.chorus > 0.01:  # estribillo: marco plano de 6 px del color secundario
        p.fillRect(QRectF(c.s0 - 2, 0, c.s1 - c.s0 + 4, 6), c.color(1, c.chorus * (0.55 + 0.25 * c.lift)))
    p.fillRect(QRectF(c.s0 - 2, 16, c.s1 - c.s0 + 4, 2), _black(0.7 * live))  # filete negro continuo
    for i, x in _drift(c, 190 if c.light else 124, 14, 140, step):
        length = 46 + 92 * borde.noise(i)
        h = 9 + (4 * c.beat if i % 4 == beat_n % 4 else 0)
        p.fillRect(QRectF(x, 0, length, h), fill[i % 3])
        kind = i % 4
        if kind == 1:  # círculo
            p.setPen(_pen(_black(0.8), 2))
            p.setBrush(c.color(2, 0.85))
            _aa(p, c, True)
            p.drawEllipse(QPointF(x + length / 2, 24), 6.5, 6.5)
            p.setBrush(Qt.NoBrush)
            _aa(p, c, False)
        elif kind == 3:  # tres filetes verticales
            for k in range(3):
                p.fillRect(QRectF(x + 8 + 7 * k, 19, 3, 11), _black(0.65))
    if c.drop_age < 1.7:
        _poster_sweep(p, c)
    _aa(p, c, True)
    for n, age, x in _words(c, 0.8, 180):
        x += 150 * _ease(age / 0.45) - 150
        a = _fade(age, 0.8)
        p.setPen(_pen(_black(a), 2.5))
        p.setBrush(c.color(n, a, white=0.2))
        if n % 2:
            p.drawRect(QRectF(x - 13, 12, 26, 26))
        else:
            p.drawEllipse(QPointF(x, 25), 14, 14)
        p.setBrush(Qt.NoBrush)
        p.fillRect(QRectF(x - 80, 24, 60, 4), _black(0.6 * a))


# ---------- polvo: motas alargadas en una corriente de viento ----------

def _dust_front(c):
    """Drop: (frente 0..1 desde el centro de cada lado hasta sus esquinas, opacidad) o None. 1,2 s desde el impacto."""
    dt = c.drop_age - 0.12
    if not 0 <= dt < dust.DROP - 0.12:
        return None
    return out_cubic(dt / 1.2), 1 - smooth((dt - 0.95) / 0.5)


def _dust_rings(p, c, front, alpha):
    """Dos anillos por lado que salen de su centro y se abren hacia las esquinas."""
    for start, length in _sides(c):
        if not _touches(c, start, start + length, 120):
            continue
        for side in (-1, 1):
            for lag, col in ((0.0, 2), (0.09, 0)):
                f = max(0.0, front - lag)
                x = c.visible(start + length / 2 + side * f * length / 2, 90)
                if x is None or f <= 0:
                    continue
                rx, ry = 18 + 40 * f, 20 + 16 * f
                a = alpha * (1 - 0.5 * f)
                if not c.light and not lag:  # sombra solo en el anillo de fuera (fondos claros)
                    p.setPen(_pen(c.color(col, 0.6 * a, black=0.5), 4.5))
                    p.drawEllipse(QPointF(x, 0), rx, ry)
                p.setPen(_pen(c.color(col, a, white=0.45), 2.4))
                p.drawEllipse(QPointF(x, 0), rx, ry)


def _dust(p, c):
    lines = {}
    gust = _sweep(c, 700, 260)
    sep = 1 + 0.55 * c.beat
    spacing = 28 if c.light else 18
    ring = _dust_front(c)
    live = _live(c)
    for lane, speed in enumerate((16, 34, 58)):
        for i, x in _drift(c, spacing * 3, speed, 70):
            a, b = borde.noise(i, lane), borde.noise(i, lane + 3)
            k = gust(x)
            if ring:  # las motas se estiran al paso del anillo
                start, length = _side(c, x)
                r = abs(2 * ((x % c.P) - start) / length - 1)
                k += ring[1] * max(0.0, 1 - abs(r - ring[0]) / 0.12)
            d = (2 + 26 * a * a + 3 * math.sin(c.now * (0.6 + b) + i)) * sep + 16 * k * b
            length = 1 + lane * 2.5 + 34 * k
            width = 2 + int(b * b * 4.2) + (1 if c.beat > 0.4 else 0)
            lines.setdefault(((i + lane) % 3, width < 4), []).append(QRectF(x, d, length + width, width))
    p.setPen(Qt.NoPen)
    for (col, thin), rects in lines.items():
        p.setBrush(c.color(col, (0.8 if thin else 0.6) * live, black=0.12))
        p.drawRects(rects)
    if c.chorus > 0.02:  # estribillo: polvo dorado que centellea por todo el perímetro
        gold = ([], [])
        for i, x in _drift(c, 30 if c.light else 17, -22, 40):
            if borde.noise(i, 21) > c.chorus:
                continue
            tw = 0.5 + 0.5 * math.sin(c.now * (2 + 3 * borde.noise(i, 22)) + 7 * i)
            size = 1.5 + 2.2 * tw
            d = 3 + 32 * borde.noise(i, 23) + 4 * math.sin(c.now * 0.7 + i)
            gold[tw > 0.7].append(QRectF(x, d, size, size))
        for col, rects in zip((GOLD, GOLD_HI), gold):
            p.setBrush(col)
            p.drawRects(rects)
    p.setBrush(Qt.NoBrush)
    if ring:
        _dust_rings(p, c, *ring)
    for n, age, x in _words(c, 0.9, 200):  # cúmulo que se junta y se deshace
        x += 130 * _ease(age / 0.9)
        spread = 4 + 44 * abs(age - 0.22) ** 0.7
        alpha = _fade(age, 0.9)
        seg = []
        for j in range(12 if c.light else 26):
            r = spread * (0.3 + borde.noise(j, n))
            ang = TAU * borde.noise(j, n + 9) + age * 3
            px, py = x + r * math.cos(ang) * 1.6, 22 + r * math.sin(ang) * 0.6
            seg.append(QLineF(px, py, px + 3, py))
        p.setPen(_pen(c.color(n, alpha, black=0.35), 5.5))
        p.drawLines(seg)
        p.setPen(_pen(c.color(n, alpha, white=0.35), 3))
        p.drawLines(seg)


# ---------- marea: dos olas rellenas en sentidos opuestos ----------

def _wave_tile(c, w, base, amp, col, alpha):
    """Un periodo de ola: relleno, sombra fina (para fondos claros) y cresta."""
    def go(q):
        pts = [QPointF(x, base + amp * math.sin(TAU * x / w)) for x in (w * j / 24 for j in range(-1, 26))]
        q.setPen(Qt.NoPen)
        q.setBrush(c.color(col, alpha))
        q.drawPolygon(QPolygonF([QPointF(0, -2)] + [QPointF(j * w / 24, base + amp * math.sin(TAU * j / 24))
                                                          for j in range(25)] + [QPointF(w, -2)]))
        if not c.light:
            q.setPen(_pen(c.color(col, 0.7, black=0.55), 1.5))
            q.drawPolyline(QPolygonF([QPointF(v.x(), v.y() + 2.2) for v in pts]))
        q.setPen(_pen(c.color(col, 0.9, white=0.5), 2.2))
        q.drawPolyline(QPolygonF(pts))

    return _pixmap(c, w, base + amp + 5, go)


PRUSSIAN, FOAM = QColor(24, 62, 128, 150), QColor(232, 244, 255, 235)


def _tide_crest(c):
    """Drop (tide.drop): función s -> 0..1 de la ola que cruza el borde de izquierda a derecha, y la retirada."""
    retreat, xf, height, wob = tide.drop(c.drop_age)
    if xf is None or height < 0.01:
        return None, retreat, wob
    X, w, h = xf * c.w, c.w, c.h

    def crest(s):
        x, y = _xy(c, s)
        k = max(0.0, 1 - abs(x - X) / 300)
        if x in (0.0, w):  # en los lados el agua sube desde abajo
            k *= 0.35 + 0.65 * y / h
        return height * k
    return crest, retreat, wob


def _tide_glints(p, c):
    """Estribillo: brillo de agua en el borde de abajo (destellos que se encienden y se apagan)."""
    a, b = c.w + c.h, 2 * c.w + c.h
    if not _touches(c, a, b, 20):
        return
    p.fillRect(QRectF(max(c.s0, a), 0, min(c.s1, b) - max(c.s0, a), 3), c.color(0, 0.5 * c.chorus, white=0.6))
    segs = ([], [])
    for i, x in c.items(34 if c.light else 17, 10):
        if not a <= x % c.P <= b:
            continue
        tw = math.sin(c.now * (2.2 + 1.6 * borde.noise(i, 3)) + 6 * borde.noise(i, 4))
        if tw > 0.15:
            d, length = 5 + 26 * borde.noise(i, 5), 4 + 14 * tw
            segs[tw > 0.7].append(QLineF(x - length / 2, d, x + length / 2, d))
    for (width, alpha), seg in zip(((2.0, 0.55), (2.6, 0.95)), segs):
        p.setPen(QPen(c.color(1, alpha * c.chorus, white=0.75), width, Qt.SolidLine, Qt.FlatCap))
        p.drawLines(seg)


def _tide(p, c):
    P = c.P
    high = _sweep(c, 520, 170)
    crest, retreat, wob = _tide_crest(c)
    amp = round(4.5 + 2 * c.energy + 5 * c.beat + 3 * wob)
    p.setOpacity(_live(c) * (1 - 0.55 * retreat))  # en la recogida el agua se retira
    for base, period, speed, col, alpha in ((20, 260, -42, 1, 0.38), (11, 180, 55, 0, 0.62)):
        w = P / max(1, round(P / period))
        tile = _cached(c, ("wave", c.light, base, amp), lambda: _wave_tile(c, w, base, amp, col, alpha))
        for _, x in _tiles(c, w, speed):
            p.drawPixmap(QPointF(x, 0), tile)
    p.setOpacity(1.0)
    if c.chorus > 0.02:
        _tide_glints(p, c)
    if crest or c.line:  # la ola del drop cruza o pasa una ola alta (verso), solo donde toca
        runs, run = [], []
        for x in _grid(c, 20, 30):
            m = (34 * crest(x) if crest else 0.0) + 20 * high(x)
            if m > 0.5:
                run.append(QPointF(x, 10 * min(1.0, m / 8) + m + 3 * math.sin(x / 23 - c.now * 7) * min(1.0, m / 10)))
            elif run:
                runs.append(run)
                run = []
        for pts in runs + [run]:
            if len(pts) > 1:
                p.setPen(Qt.NoPen)
                p.setBrush(PRUSSIAN)  # azul de Prusia de la ola de la escena: sin oliva con carátulas amarillas
                _aa(p, c, False)
                p.drawPolygon(QPolygonF([QPointF(pts[0].x(), -2)] + pts + [QPointF(pts[-1].x(), -2)]))
                _aa(p, c, True)
                p.setBrush(Qt.NoBrush)
                p.setPen(_pen(FOAM, 2.6))
                _strip(p, pts)
    if crest:  # espuma en la cresta
        p.setPen(_pen(QColor(16, 40, 86, 200), 1.2))
        p.setBrush(FOAM)
        for i, x in c.items(60):
            m = crest(x)
            if m > 0.15:
                r = (2 + 4 * m * borde.noise(i, 1)) * min(1.0, (m - 0.15) * 4)
                p.drawEllipse(QPointF(x, 15 + 20 * m + 8 * borde.noise(i, 2)), r, r)
        p.setBrush(Qt.NoBrush)
    for n, age, x in _words(c, 0.9, 80):  # anillos en el agua
        for j in (0, 1):
            t = age - 0.15 * j
            if t >= 0:
                r = 8 + 52 * _ease(t / 0.75)
                a = _fade(age, 0.9)
                p.setPen(_pen(c.color(n, a * 0.8, black=0.45), 4.5))
                p.drawEllipse(QPointF(x, 27), r, r * 0.4)
                p.setPen(_pen(c.color(n, a, white=0.45), 2.2))
                p.drawEllipse(QPointF(x, 27), r, r * 0.4)


# ---------- vitral: tesela de polígonos con plomo ----------

GLASS_H = 34


def _glass_tile(c, w, shift=0):
    """(tesela de color, tesela blanca con la misma forma para aclarar en el golpe). shift rota los colores."""
    n = 6
    dx = w / n

    def v(i, row):  # vértices compartidos; la columna n repite la 0
        j = i % n
        x = i * dx + (borde.noise(j, row) - 0.5) * dx * 0.6
        y = (0, 15, 30)[row] + ((borde.noise(j, row + 5) - 0.5) * 9 if row else 0)
        return QPointF(x, y)

    polys = []
    for i in range(-1, n + 1):
        polys.append(QPolygonF([v(i, 0), v(i + 1, 0), v(i + 1, 1), v(i, 1)]))
        if i % 2:
            polys.append(QPolygonF([v(i, 1), v(i + 1, 1), v(i + 1, 2), v(i, 2)]))
        else:  # panel partido en dos triángulos
            polys.append(QPolygonF([v(i, 1), v(i + 1, 1), v(i, 2)]))
            polys.append(QPolygonF([v(i + 1, 1), v(i + 1, 2), v(i, 2)]))

    # columnas -1..n: las pares tienen 3 paneles y las impares 2, así que el patrón se repite cada 15
    period = 5 * n // 2

    def paint(white):
        def go(q):
            q.setPen(Qt.NoPen if white else _pen(QColor(10, 10, 14, 235), 2.2))
            for j, poly in enumerate(polys):
                k = j % period  # la última columna repite la primera: tesela sin costura
                q.setBrush(QColor(255, 255, 255) if white
                           else c.color(k + shift, 0.62, white=(0.0, 0.25, 0.1)[k % 7 % 3], black=0.25 * (k % 5 == 4)))
                q.drawPolygon(poly)
        return go

    return _pixmap(c, w, GLASS_H, paint(False)), _pixmap(c, w, GLASS_H, paint(True))


def _rose(c, col):
    def go(q):
        q.translate(28, 28)
        q.setPen(_pen(QColor(10, 10, 14, 240), 2.5))
        q.setBrush(c.color(col, 0.9))
        q.drawEllipse(QPointF(0, 0), 25, 25)
        for k in range(8):
            q.setBrush(c.color(col + 1 + k % 2, 0.95, white=0.25))
            q.drawEllipse(QRectF(-6, -23, 12, 18))
            q.rotate(45)
        q.setBrush(c.color(col, 1.0, white=0.5))
        q.drawEllipse(QPointF(0, 0), 7, 7)

    return _pixmap(c, 56, 56, go)


GLASS_SPOTS = [tuple(round(v * 0.8 + 255 * 0.2) for v in rgb)  # colores de catedral, aclarados como en la escena
               for rgb in (glass.COBALT, glass.RUBY, glass.AMBER, glass.VERDIGRIS)]


def _pool(c, rgb):
    """Mancha de luz de color (64×32, horneada): el reflejo de un haz del rosetón en el borde."""
    def go(q):
        g = QRadialGradient(QPointF(32, 0), 32)
        g.setColorAt(0, QColor(255, 255, 255, 230))
        g.setColorAt(0.3, QColor(*rgb, 210))
        g.setColorAt(1, QColor(*rgb, 0))
        q.setPen(Qt.NoPen)
        q.setBrush(g)
        q.drawRect(QRectF(0, 0, 64, 32))
    return _pixmap(c, 64, 32, go)


def _glass_spots(p, c):
    """Drop: las 8 manchas del rosetón (glass.spot) caen al borde y lo recorren siguiendo su giro."""
    for k in range(glass.SPOTS):
        s = glass.spot(c.drop_age, k, 45)
        if s is None:
            continue
        a, t, al = s
        x = c.visible(_ray(c, 1.8 * a), 90)
        if x is None or al < 0.02:
            continue
        rgb = GLASS_SPOTS[k % 4]
        r = 64 + 40 * t
        p.setOpacity(al)
        p.drawPixmap(QRectF(x - r, 0, 2 * r, 0.8 * r), _cached(c, ("pool", rgb), lambda: _pool(c, rgb)),
                     QRectF(0, 0, 64 * c.dpr, 32 * c.dpr))
    p.setOpacity(1.0)


def _glass(p, c):
    step = c.P / max(1, round(c.P / 240))
    tile, white = _cached(c, ("glass", c.light), lambda: _glass_tile(c, step))
    tiles = [s for _, s in _tiles(c, step)]
    p.setOpacity(_live(c))
    for s in tiles:
        p.drawPixmap(QPointF(s, 0), tile)
    for shift in (1, 2):  # las teselas del estribillo se hornean antes, una por fotograma
        if ("glass", c.light, shift) not in c.cache:
            _cached(c, ("glass", c.light, shift), lambda: _glass_tile(c, step, shift))
            break
    if c.chorus > 0.02:  # estribillo: los colores de los vidrios van pasando de uno a otro
        ph = c.now / 1.6
        a, frac = int(ph) % 3, smooth(ph - int(ph))
        for shift, alpha in ((a, c.chorus), ((a + 1) % 3, c.chorus * frac)):
            if alpha > 0.02:
                pm = _cached(c, ("glass", c.light, shift), lambda: _glass_tile(c, step, shift))[0]
                p.setOpacity(alpha * _live(c))
                for s in tiles:
                    p.drawPixmap(QPointF(s, 0), pm)
    p.setOpacity(1.0)
    if c.beat:
        p.setOpacity(0.16 * c.beat)
        for s in tiles:
            p.drawPixmap(QPointF(s, 0), white)
        p.setOpacity(1.0)
    p.setPen(Qt.NoPen)
    sweep = _sweep(c, 800, 220)
    for i, x in _drift(c, 640, 40, 90):  # luz que se desliza por los cristales
        k = sweep(x)
        for off, wid, a in ((0, 22, 0.22), (30, 8, 0.16)):
            p.setBrush(QColor(255, 255, 255, round(255 * min(0.5, a + 0.25 * k))))
            p.drawPolygon(QPolygonF([QPointF(x + off, 1), QPointF(x + off + wid, 1),
                                     QPointF(x + off + wid - 18, 30), QPointF(x + off - 18, 30)]))
    if c.line:
        t, n = c.ev.lines[-1]
        x = c.visible(borde.spot(n) * c.P + (c.now - t) * 800, 120)
        if x is not None:
            p.setBrush(QColor(255, 255, 255, round(110 * c.line)))
            p.drawPolygon(QPolygonF([QPointF(x, 0), QPointF(x + 90, 0), QPointF(x + 60, 32), QPointF(x - 30, 32)]))
    p.setBrush(Qt.NoBrush)
    if c.drop_age < glass.DROP:
        _glass_spots(p, c)
    for n, age, x in _words(c, 0.9, 60):  # rosetón
        r = 28 * (0.5 + 0.5 * _ease(age / 0.2))
        p.save()
        p.setOpacity(_fade(age, 0.9))
        p.translate(x, 28)
        p.rotate(age * 60)
        p.drawPixmap(QRectF(-r, -r, 2 * r, 2 * r), _cached(c, ("rose", n % 3), lambda: _rose(c, n % 3)),
                     QRectF(0, 0, 56 * c.dpr, 56 * c.dpr))
        p.restore()


# ---------- tiza: trazo doble tembloroso sobre una franja de pizarra ----------

def _chalk_tile(c, w, col, boil, thick):
    """Un tramo de tiza: trazo grueso y fino temblorosos y motas."""
    def go(q):
        for base, amp, salt, width, tone, off in ((8, 5, 0, thick, (0.92, 0.3), 0), (16, 8, 7, 1.6, (0.7, 0.45), 4)):
            n = max(2, round((w - 6) / (24 if c.light else 14)))
            q.setPen(_pen(c.color(col, tone[0], white=tone[1]), width))
            q.drawPolyline(QPolygonF([QPointF(2 + off + (w - 8) * k / n,
                                              base + amp * (borde.noise(k, salt + col * 3 + boil) - 0.5))
                                      for k in range(n + 1)]))
        q.setPen(Qt.NoPen)
        q.setBrush(c.color(2, 0.7, white=0.45))
        for j in range(6 if c.light else 12):
            q.drawRect(QRectF(w * borde.noise(j, col + 1), 2 + 20 * borde.noise(j, col + 4), 2, 2))

    return _pixmap(c, w, 26, go)


CHALK_TRAIL = 560  # px de garabatos que deja el borrón detrás


def _chalk_smudge(c):
    """Drop: (cabeza del borrón en s, opacidad) mientras recorre el perímetro de 0,3 a 1,5 s; None fuera."""
    u = (c.drop_age - 0.3) / 1.2
    if not 0 <= u < 1.15:
        return None
    return c.w / 2 + c.P * smooth(min(1.0, u)), 1 - smooth((u - 0.9) / 0.25)


def _chalk_dust(p, c):
    """Estribillo: nube de polvo de tiza que flota por el borde."""
    p.fillRect(QRectF(c.s0 - 2, 0, c.s1 - c.s0 + 4, 24), QColor(255, 255, 255, round(18 * c.chorus)))  # la pizarra se empolva
    motes = ([], [], [])
    for i, x in _drift(c, 22 if c.light else 11, 12, 30):
        if borde.noise(i, 31) > c.chorus:
            continue
        d = 3 + 34 * borde.noise(i, 32) ** 1.4 + 3 * math.sin(c.now * (0.5 + borde.noise(i, 33)) + i)
        size = 1.5 + 2.5 * borde.noise(i, 34)
        motes[i % 3].append(QRectF(x + 6 * math.sin(c.now * 0.4 + i), d, size, size))
    p.setPen(Qt.NoPen)
    for col, rects in enumerate(motes):
        p.setBrush(c.color(col, 0.7, white=0.6))
        p.drawRects(rects)
    p.setBrush(Qt.NoBrush)


def _chalk_scribble(p, c, head, alpha):
    """Borrón que recorre el contorno: estela de tiza frotada y garabatos en bucle que deja detrás."""
    loops, run = [], []
    for x in _grid(c, 12 if c.light else 9, 30):
        back = borde.dist(head, x, c.P)
        k = alpha * (1 - back / CHALK_TRAIL) if 0 <= back < CHALK_TRAIL else 0.0
        if k > 0.05:
            a = TAU * x / 48
            run.append(QPointF(x + 16 * math.sin(a), 30 + 14 * k * math.cos(a)))
        elif run:
            loops.append(run)
            run = []
    segs = [QLineF(a, b) for pts in loops + [run] for a, b in zip(pts, pts[1:])]
    if segs:
        p.translate(0, 2.2)
        p.setPen(_pen(_black(0.6), 1))  # sombra fina desplazada: casi gratis
        p.drawLines(segs)
        p.translate(0, -2.2)
        p.setPen(QPen(c.color(1, 0.95 * alpha, white=0.3), 2.8, Qt.SolidLine, Qt.FlatCap))
        p.drawLines(segs)
    x = c.visible(head, 260)
    if x is None:
        return
    g = QLinearGradient(x - 240, 0, x + 10, 0)  # tiza frotada: un velo que se espesa hacia la cabeza
    g.setColorAt(0, QColor(255, 255, 255, 0))
    g.setColorAt(1, c.color(2, 0.55 * alpha, white=0.65))
    _aa(p, c, False)
    p.fillRect(QRectF(x - 240, 1, 250, 26), g)
    p.setPen(Qt.NoPen)
    p.setBrush(c.color(2, 0.8 * alpha, white=0.75))
    p.drawRects([QRectF(x - 150 * borde.noise(j, 41), 3 + 21 * borde.noise(j, 42), 30 + 50 * borde.noise(j, 43), 2)
                 for j in range(6 if c.light else 12)])
    p.setBrush(Qt.NoBrush)
    _aa(p, c, True)


def _chalk(p, c):
    P = c.P
    w = P / max(1, round(P / 340))
    boil = int(c.now * 3) % 3  # el trazo "hierve" 3 veces por segundo
    thick = 5 if c.beat > 0.35 else 3.6
    _aa(p, c, False)
    p.fillRect(QRectF(c.s0 - 2, 0, c.s1 - c.s0 + 4, 24), _black(0.6))  # pizarra, de una vez: sin costuras
    _aa(p, c, True)
    p.setOpacity(_live(c))
    for i, x in _tiles(c, w):  # cada tramo, una tiza de otro color
        p.drawPixmap(QPointF(x, 0),
                     _cached(c, ("chalk", c.light, i % 3, boil, thick), lambda: _chalk_tile(c, w, i % 3, boil, thick)))
    p.setOpacity(1.0)
    if c.chorus > 0.02:
        _chalk_dust(p, c)
    for t, bn in c.ev.beats:  # cae polvo de tiza
        age = c.now - t
        if 0 <= age < 0.55:
            fall = [QRectF(x + 20 * borde.noise(i, bn), 14 + (20 + 30 * borde.noise(i, bn + 1)) * _ease(age / 0.55), 3, 3)
                    for i, x in c.items(90 if c.light else 72)]
            p.setBrush(c.color(bn, 0.85 * (1 - age / 0.55), white=0.2))
            p.drawRects(fall)
    p.setBrush(Qt.NoBrush)
    smudge = _chalk_smudge(c)
    if smudge:
        _chalk_scribble(p, c, *smudge)
    for wn, age, x in _words(c, 1.0, 200):  # subrayado que se dibuja
        done = _ease(age / 0.35)
        a = _fade(age, 1.0)
        pts = [QPointF(x + 170 * done * u / 10, 30 + 4 * math.sin(u * 1.6 + wn) + 2 * borde.noise(u, wn)) for u in range(11)]
        back = [QPointF(q.x() - 8, q.y() + 7) for q in pts[2:]]
        for width, col, dy in ((1, _black(0.6 * a), 2.8), (4, c.color(wn, a, white=0.35), -2.8)):
            p.translate(0, dy)
            p.setPen(_pen(col, width))
            _strip(p, pts)
            _strip(p, back)
        p.fillRect(QRectF(pts[-1].x() - 3, 16, 9, 16), c.color(wn, a, white=0.5))
    if c.line:  # el borrador
        t, ln = c.ev.lines[-1]
        x = c.visible(borde.spot(ln) * P + (c.now - t) * 500, 200)
        if x is not None:
            for k, alpha in enumerate((0.2, 0.1)):
                p.fillRect(QRectF(x - 40 - 32 * k, 3, 32, 20), c.color(2, alpha * c.line, white=0.5))
            p.setPen(_pen(_black(0.6 * c.line), 1))
            p.setBrush(c.color(0, c.line, black=0.45))
            p.drawRoundedRect(QRectF(x - 6, 2, 46, 24), 4, 4)
            p.setPen(Qt.NoPen)
            p.fillRect(QRectF(x - 5, 17, 44, 8), c.color(2, c.line, white=0.5))  # fieltro
            p.setBrush(Qt.NoBrush)


# ---------- origami: triángulos plegados a dos tonos con sombra dura ----------

def _crane(p, c, x, y, size, col, flap, alpha, way=1):
    """Grulla de papel: cuerpo, dos alas, cuello y cola."""
    def tri(pts, **tone):
        p.setBrush(c.color(col, alpha, **tone))
        _poly(p, [(x + way * size * a, y + size * b) for a, b in pts])

    p.setPen(_pen(_black(0.7 * alpha), 1.0))
    tri(((-0.15, 0), (0.25, 0), (-0.55, -0.9 * flap)), black=0.3)
    tri(((-0.5, 0), (0.5, 0), (0, 0.4)), black=0.1)
    tri(((0.35, 0.05), (0.5, 0), (1.0, -0.55)), white=0.3)
    tri(((0.93, -0.5), (1.0, -0.55), (1.18, -0.3)), black=0.3)
    tri(((-0.35, 0.05), (-0.5, 0), (-1.05, -0.45)), white=0.1)
    tri(((-0.1, 0.05), (0.35, 0.05), (0.15, -1.0 * flap)), white=0.45)
    p.setBrush(Qt.NoBrush)


def _fold(c, col, h, tip, cell):
    """Un pliegue: dos caras, solapa y sombra dura. `tip` desplaza la punta."""
    w = cell * 0.96
    mid = w / 2 + tip

    def go(q):
        q.setPen(Qt.NoPen)
        if not c.light:
            q.setBrush(_black(0.35))
            _poly(q, ((4, 3), (w + 4, 3), (mid + 6, h + 4)))
        for tone, pts in (({"white": 0.3}, ((0, 0), (mid, 0), (mid, h))),
                          ({"black": 0.35}, ((mid, 0), (w, 0), (mid, h)))):
            q.setBrush(c.color(col, 0.82, **tone))
            _poly(q, pts)
        q.setBrush(c.color(col + 1, 0.82))
        _poly(q, ((w - 9, 0), (w + 9, 0), (w, h * 0.45)))

    return _pixmap(c, w + 10, h + 5, go)


def _zigzag_tile(c, w):
    """Tira de papel plegado en zigzag (estribillo): 4 triángulos a dos tonos por tesela, sin costura."""
    q, top, band = w / 4, 20, 12

    def go(g):
        g.setPen(Qt.NoPen)
        for j in range(-1, 4):  # el que sobresale por la derecha lo repite el -1 de la tesela siguiente
            x = j * q
            pts = ((x, top), (x + q, top + band), (x + 2 * q, top)) if j % 2 == 0 else \
                  ((x, top + band), (x + q, top), (x + 2 * q, top + band))
            g.setBrush(c.color(j % 2 + 1, 0.95, **({"white": 0.35} if j % 2 else {"black": 0.3})))
            _poly(g, pts)
        if not c.light:
            g.setPen(_pen(_black(0.45), 1))
            g.drawLine(QPointF(0, top + band + 1), QPointF(w, top + band + 1))

    return _pixmap(c, w, 34, go)


def _origami(p, c):
    fold = _sweep(c, 600, 260)
    bn = c.ev.beats[-1][1] if c.ev.beats else 0
    cell = 54 if c.light else 40
    flipping = c.drop_age < origami.DROP_END
    p.setOpacity(_live(c))
    for i, x in _tiles(c, cell, 9, 12):
        acc = fold(x)
        h = 16 + 3 * math.sin(c.now * 1.3 + i * 0.9)
        if (i + bn) % 2:
            h *= 1 - 0.4 * c.beat
        h = round(h * (1 + acc * (0.8 if i % 2 else -0.6)))  # acordeón
        tip = 2 * round(2.5 * math.sin(c.now * 0.9 + i))
        f = 1.0
        if flipping:  # drop: cada pliegue se voltea cuando le llega la ola diagonal (desde abajo a la izquierda)
            sx, sy = _xy(c, x + cell / 2)
            f = origami.flip(c.drop_age, math.hypot(sx, c.h - sy))
        col = i % 3 if f > 0 else (i + 1) % 3  # el dorso enseña el color siguiente
        pm = _cached(c, ("fold", c.light, col, h, tip), lambda: _fold(c, col, h, tip, cell))
        if f > 0.98:
            p.drawPixmap(QPointF(x, 0), pm)
        else:
            mid = x + cell * 0.48
            p.save()
            p.translate(mid, 0)
            p.scale(max(0.04, abs(f)) * (1 if f > 0 else -1), 1)
            p.drawPixmap(QPointF(-cell * 0.48, 0), pm)
            p.restore()
    if c.chorus > 0.02:  # estribillo: zigzag de papel plegado
        zw = c.P / max(1, round(c.P / (72 if c.light else 56)))
        tile = _cached(c, ("zigzag", c.light), lambda: _zigzag_tile(c, zw))
        p.setOpacity(c.chorus * (0.55 + 0.25 * c.lift) * _live(c))
        for _, x in _tiles(c, zw, -14):
            p.drawPixmap(QPointF(x, 0), tile)
    p.setOpacity(1.0)
    if flipping:  # al voltearse, cada pliegue suelta una grulla
        for i, x in c.items(280 if c.light else 150):
            sx, sy = _xy(c, x)
            k = -origami.flip(c.drop_age, math.hypot(sx, c.h - sy))
            if k > 0.05:
                _crane(p, c, x, 30 + 14 * k, 8 + 7 * k, i, math.sin(c.now * 18 + i), k,
                       1 if borde.dist(x, c.w / 2, c.P) > 0 else -1)
    for n, age, x in _words(c, 1.1, 200):  # grulla que vuela
        _crane(p, c, x + 170 * _ease(age / 1.1), 26 + 10 * math.sin(age * 4), 18, n,
               0.35 + 0.65 * math.cos(age * 16), _fade(age, 1.1))


# ---------- lava: gotas colgando del borde con cuello ----------

def _blob_sprite(c, r, yc, neck):
    """Imagen de una gota: unida al borde (pie ancho y cuello cóncavo) o suelta si neck es 0."""
    foot = r * 1.9 if neck else r
    x, top = foot + 2, 0 if neck else yc - 1.1 * r
    path = QPainterPath()
    if neck:
        path.moveTo(x - foot, -1)
        path.cubicTo(x - neck, 2, x - neck, yc - r, x - r, yc)
        path.cubicTo(x - r, yc + 1.33 * r, x + r, yc + 1.33 * r, x + r, yc)
        path.cubicTo(x + neck, yc - r, x + neck, 2, x + foot, -1)
        path.closeSubpath()
    else:
        path.addEllipse(QPointF(x, yc), r, r * 1.1)

    def go(q):
        q.translate(0, -top)
        g = QLinearGradient(0, 0, 0, 52)
        g.setColorAt(0, c.color(0, 0.8, black=0.15))
        g.setColorAt(0.45, c.color(1, 0.68))
        g.setColorAt(1, c.color(2, 0.5, white=0.2))
        q.setPen(Qt.NoPen)
        if not c.light:  # sombra para fondos claros
            q.setBrush(c.color(0, 0.4, black=0.65))
            q.drawPath(path.translated(0, 2.5))
        q.setBrush(g)
        q.drawPath(path)
        if not c.light:
            q.setBrush(QColor(255, 255, 255, 120))
            q.drawEllipse(QPointF(x - r * 0.35, yc + r * 0.2), r * 0.22, r * 0.22)

    height = yc + 1.1 * r + 5 - top
    return _pixmap(c, 2 * foot + 4, height, go), x, top


def _put_blob(p, c, x, r, yc, neck, dy=0.0):
    key = ("blob", c.light, round(r), round(yc), round(neck))
    pm, ox, top = _cached(c, key, lambda: _blob_sprite(c, *key[2:]))
    p.drawPixmap(QPointF(x - ox, top + dy), pm)


LAVA_CRACK = lava.crack_shape()  # (grieta, vetas) en unidades, la misma que abre la escena


def _heat_rgb(heat):
    """Color de la grieta: blanco (1) → naranja → rojo brasa (0); sin pasar por marrón."""
    stops = ((0.0, (120, 18, 10)), (0.5, (255, 96, 20)), (0.8, (255, 190, 90)), (1.0, (255, 248, 230)))
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if heat <= b:
            t = (heat - a) / (b - a)
            return tuple(round(u + (v - u) * t) for u, v in zip(ca, cb))
    return stops[-1][1]


def _lava_rise(c):
    """Estribillo: función s -> 0..1 de la lava que sube por los lados desde abajo (y llena el borde inferior)."""
    if c.chorus < 0.02:
        return None
    level = c.h * (0.22 + 0.3 * c.lift) + 24 * math.sin(c.now * 0.8)
    a, b = c.w + c.h, 2 * c.w + c.h

    def rise(s):
        if a <= s % c.P <= b:
            return c.chorus
        x, y = _xy(c, s)
        if x not in (0.0, float(c.w)):
            return 0.0
        return c.chorus * clamp((level - (c.h - y)) / 140)
    return rise


def _lava_crack(p, c, crack):
    """Drop (lava.crack): una grieta incandescente se abre por el borde inferior del centro hacia fuera."""
    reveal, heat, alpha = crack
    if reveal <= 0:
        return
    main, veins = LAVA_CRACK
    mid, half = c.w + c.h + c.w / 2, c.w * 0.48  # centro del borde de abajo (en s; x de pantalla crece hacia -s)

    def at(x, y):
        return QPointF(mid - x * half, 18 + 14 * y)

    pts = [at(x, y) for x, y in main if abs(x) <= reveal]
    rgb = _heat_rgb(heat)
    segs = [QLineF(a, b) for a, b in zip(pts, pts[1:])]
    for vein in veins:
        if abs(vein[0][0]) <= reveal:
            x0 = vein[0][0]  # la veta, más corta a lo largo: en un borde de 60 px se ve como una rama hacia dentro
            vp = [at(x0 + (x - x0) * 0.2, y) for x, y in vein]
            segs += [QLineF(a, b) for a, b in zip(vp, vp[1:])]
    segs = [g for g in segs if c.s0 - 20 < g.x1() < c.s1 + 20]  # solo lo de este tramo (las esquinas son cortas)
    if not segs:
        return
    for width, a, tone in ((7, 0.45, rgb), (2.4, 1.0, _heat_rgb(min(1.0, heat + 0.3)))):
        # punta plana: con trazo ancho es mucho más rápida que la redonda
        p.setPen(QPen(QColor(*tone, round(255 * a * alpha)), width, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin))
        p.drawLines(segs)


def _lava(p, c):
    rise = _lava_rise(c)
    crack = lava.crack(c.drop_age)
    bottom = _touches(c, c.w + c.h, 2 * c.w + c.h)
    if rise and (bottom or c.s0 >= c.w):  # la capa de lava del borde se ensancha donde sube
        pts = [QPointF(x, 4 + 16 * rise(x) + 3 * rise(x) * math.sin(x / 31 + c.now * 2)) for x in _grid(c, 24, 30)]
        p.setBrush(c.color(0, 0.8, black=0.15))
        _aa(p, c, False)  # relleno grande: sin antialias (no se nota)
        _poly(p, [(pts[0].x(), -2)] + [(q.x(), q.y()) for q in pts] + [(pts[-1].x(), -2)])
        _aa(p, c, True)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(c.color(2, 0.7 * c.chorus, white=0.35), 1.6))
        _strip(p, pts)
    else:
        p.fillRect(QRectF(c.s0 - 2, 0, c.s1 - c.s0 + 4, 4), c.color(0, 0.8, black=0.15))
    heat = _sweep(c, 600, 220)
    p.setOpacity(_live(c))
    for i, x in _drift(c, 110 if c.light else 74, 4, 60):
        a = borde.noise(i)
        phase = math.sin(TAU * (c.now / 6 + borde.noise(i, 1)))
        k, up = 0.0, rise(x) if rise else 0.0
        if crack and bottom:  # sobre la grieta abierta las gotas se calientan y se sueltan
            u = abs(borde.dist(x, c.w + c.h + c.w / 2, c.P)) / (c.w * 0.48)
            if u <= crack[0]:
                k = crack[2] * (0.4 + 0.6 * crack[1])
        r = 8 + 9 * a + 4 * c.beat + 5 * heat(x)
        yc = 5 + r * 0.25 + 6 * (phase + 1) * borde.noise(i, 2) + 20 * k
        dy = 14 * up  # donde sube la lava la gota cuelga de la capa ancha (se mueve, no se hornea otra)
        _put_blob(p, c, x, r, yc, max(2.0, r * (0.65 - 0.5 * k)), dy)
        if k > 0.1:  # se desprende una gotita
            _put_blob(p, c, x + 4 * a, 2 + 4 * k, yc + r + 8 * k, 0, dy)
    p.setOpacity(1.0)
    if crack and bottom:
        _lava_crack(p, c, crack)
    for n, age, x in _words(c, 1.1, 160):  # una gota sale y vuelve
        t = math.sin(math.pi * min(1.0, age / 1.1)) ** 0.6
        grow = min(1.0, age / 0.1) * min(1.0, max(0.0, 0.6 - t) / 0.15)  # la unida nace y se recoge
        if 12 * grow >= 1:
            _put_blob(p, c, x, 12 * grow, 6 + 20 * t, max(1.0, 6 * grow))
        loose = 11 * min(1.0, age / 0.05 + 0.5) * min(1.0, (1.1 - age) / 0.2)
        _put_blob(p, c, x + 100 * _ease(age / 1.1), max(1.0, loose), 8 + 30 * t, 0)


# ---------- cubos: columnas isométricas de 3 caras ----------

def _cube(c, col, h, hw):
    """Columna isométrica de alto h: dos lados y la tapa (hacia dentro de la pantalla)."""
    q = hw * 0.55

    def go(g):
        g.translate(hw + 1, 1)
        g.setPen(Qt.NoPen if c.light else _pen(_black(0.6), 1))
        for tone, pts in (({"black": 0.15}, ((-hw, 0), (0, q), (0, h), (-hw, h - q))),
                          ({"black": 0.5}, ((0, q), (hw, 0), (hw, h - q), (0, h))),
                          ({"white": 0.4}, ((-hw, h - q), (0, h - 2 * q), (hw, h - q), (0, h)))):
            g.setBrush(c.color(col, **tone))
            _poly(g, pts)

    return _pixmap(c, 2 * hw + 2, h + 2, go)


def _put_cube(p, c, col, x, d0, h, hw=10):
    h, col = round(h), col % 3
    p.drawPixmap(QPointF(x - hw - 1, d0 - 1), _cached(c, ("cube", c.light, col, h, hw), lambda: _cube(c, col, h, hw)))


def _cubes_sweep(p, c, half, alpha):
    """Drop (cubes.sweep): barrido blanco de 6 px del centro hacia fuera, arriba y abajo."""
    _aa(p, c, False)
    for mid in (c.w / 2, c.w + c.h + c.w / 2):
        x = c.visible(mid, c.w / 2)
        if x is None:
            continue
        r = half * c.w / 2
        p.fillRect(QRectF(x - r, 0, 2 * r, 6), QColor(255, 255, 255, round(230 * alpha)))
        for side in (-1, 1):  # cabezas más brillantes
            p.fillRect(QRectF(x + side * r - 14, 0, 28, 9), QColor(255, 255, 255, round(255 * alpha)))
    _aa(p, c, True)


def _cubes(p, c):
    p.fillRect(QRectF(c.s0 - 2, 0, c.s1 - c.s0 + 4, 5), _black(0.35))  # penumbra
    rise = _sweep(c, 600, 200)
    clearing = c.drop_age < cubes.CLEAR
    base = 0.75 * _live(c)
    p.setOpacity(base)
    for i, x in c.items(44 if c.light else 24):
        # la ola crece con la fuerza de la canción y en el estribillo las torres suben
        h = 20 + (1.5 + 5 * c.lift) * math.sin(c.now * 1.6 + i * 0.55)
        h += 7 * c.beat * (0.3 + c.lift) * (0.5 + 0.5 * math.sin(i * 0.8 - c.now * 9))
        h += 10 * rise(x) + 9 * c.chorus * (0.5 + 0.5 * borde.noise(i, 4))
        st = None
        if clearing:  # drop: line clear arriba y abajo, del centro hacia fuera (cubes.clear)
            sx, sy = _xy(c, x)
            if sy in (0.0, float(c.h)):
                st = cubes.clear(c.drop_age, abs(sx - c.w / 2) / (c.w / 2))
        if st is None:
            _put_cube(p, c, i, x, 0, h)
            continue
        fall, alpha, white = st
        if alpha > 0.02:
            p.setOpacity(base * alpha)
            _put_cube(p, c, i, x, 18 * fall, h)
            p.setOpacity(base)
            if white > 0.02:  # la franja se ilumina (un rectángulo: sin hornear nada en el drop)
                p.fillRect(QRectF(x - 10, 18 * fall, 20, h), QColor(255, 255, 255, round(255 * alpha * white * 0.8)))
    if c.chorus > 0.02:  # estribillo: píxeles isométricos que suben hacia dentro
        for i, x in c.items(80 if c.light else 40):
            if borde.noise(i, 30) > c.chorus:
                continue
            t = (c.now * (0.35 + 0.3 * borde.noise(i, 31)) + borde.noise(i, 32)) % 1.0
            p.setOpacity(base * c.chorus * min(1.0, 4 * t) * (1 - t))
            _put_cube(p, c, i + 2, x + 10 * borde.noise(i, 33) + 3 * math.sin(c.now + i), 8 + 44 * t, 7, 4)
    p.setOpacity(1.0)
    sweep = cubes.sweep(c.drop_age)
    if sweep:
        _cubes_sweep(p, c, *sweep)
    for n, age, x in _words(c, 0.9, 60):  # tres cubos suben
        p.setOpacity(_fade(age, 0.9))
        for j in range(3):
            t = age - 0.08 * j
            if t >= 0:
                d = 6 + 24 * math.sin(math.pi * min(1.0, t / 0.75)) ** 0.7  # suben y vuelven
                _put_cube(p, c, n + j, x + 27 * (j - 1), d, 19, 12)
        p.setOpacity(1.0)


# ---------- fuegos: brasas que suben, estallidos y cohetes ----------

def _burst(p, c, x, y, age, life, radius, count, col, seed):
    """Estallido de chispas: rayas que se alejan del centro y caen."""
    k = _ease(age / life)
    a = min(1.0, 2 * (1 - age / life))
    r0, r1, fall = radius * max(0.0, k - 0.45), radius * k + 3, 8 * (age / life) ** 2
    seg, tips = [], []
    for j in range(count):
        ang = TAU * (j + 0.5 * borde.noise(j, seed)) / count
        dx, dy = math.cos(ang) * 1.35, math.sin(ang) * 0.75
        seg.append(QLineF(x + dx * r0, y + dy * r0 + fall, x + dx * r1, y + dy * r1 + fall))
        tips.append(QPointF(x + dx * r1, y + dy * r1 + fall))
    if not c.light:
        p.setPen(QPen(c.color(col, 0.55 * a, black=0.6), 4.5, Qt.SolidLine, Qt.FlatCap))
        p.drawLines(seg)
    p.setPen(QPen(c.color(col, a, white=0.1), 2.2, Qt.SolidLine, Qt.FlatCap))
    p.drawLines(seg)
    p.setPen(_pen(c.color(col, a, white=0.5), 4))
    p.drawPoints(tips)


def _gold_sparks(p, c):
    """Estribillo: chispas doradas que caen despacio y centellean por todo el borde."""
    dots = ([], [])
    for i, x in c.items(30 if c.light else 20, 20):
        if borde.noise(i, 40) > c.chorus:
            continue
        t = (c.now * (0.25 + 0.3 * borde.noise(i, 41)) + borde.noise(i, 42)) % 1.0
        tw = 0.5 + 0.5 * math.sin(c.now * (5 + 4 * borde.noise(i, 43)) + 9 * i)
        size = 1.5 + 2 * tw * (1 - t)
        dots[tw > 0.75].append(QRectF(x + 6 * math.sin(c.now + i), 4 + 40 * t, size, size))
    p.setPen(Qt.NoPen)
    for col, rects in zip((GOLD, GOLD_HI), dots):
        p.setBrush(col)
        p.drawRects(rects)
    p.setBrush(Qt.NoBrush)


def _palm(p, c, t):
    """Drop (fireworks.palm_phase): la palmera dorada estalla arriba en el centro y sus ramas caen por los dos lados."""
    alpha = fireworks.palm_fade(t)
    if t < 0.9:
        x = c.visible(c.w / 2, 90)
        if x is not None:
            _burst(p, c, x, 26, t, 0.9, 64, 12 if c.light else 22, 2, 7)
    reach = c.w / 2 + 0.95 * c.h  # de arriba en el centro hasta casi abajo de cada lado
    glow, core, tips = [], [], []
    f = 1 - (1 - min(1.0, t / fireworks.PALM_LIFE)) ** 2.6  # se abre rápido y luego cae despacio
    for j in range(12 if c.light else 26):
        side = 1 if j % 2 else -1
        dist = reach * f * (0.62 + 0.38 * borde.noise(j, 50))
        x = c.visible(c.w / 2 + side * dist, 220)
        if x is None:
            continue
        d = 5 + 42 * borde.noise(j, 51) * min(1.0, t * 3) + 4 * math.sin(t * 3 + j)
        length = 40 + 110 * f * borde.noise(j, 52)  # la estela del sauce se alarga al caer
        tail = QPointF(x - side * length, d - 4)
        head = QPointF(x, d)
        glow.append(QLineF(tail, head))
        core.append(QLineF(QPointF(x - side * length * 0.5, d - 2), head))
        tips.append(head)
    if not glow:
        return
    if not c.light:
        p.setPen(QPen(QColor(200, 110, 20, round(150 * alpha)), 4.5, Qt.SolidLine, Qt.FlatCap))
        p.drawLines(glow)
    p.setPen(QPen(QColor(GOLD.red(), GOLD.green(), GOLD.blue(), round(240 * alpha)), 2, Qt.SolidLine, Qt.FlatCap))
    p.drawLines(core)
    p.setPen(_pen(QColor(255, 246, 214, round(255 * alpha)), 3.5))
    p.drawPoints(tips)


def _fireworks(p, c):
    p.fillRect(QRectF(c.s0 - 2, 0, c.s1 - c.s0 + 4, 3), c.color(0, 0.6))  # rescoldo
    tails, heads = [[], [], [], []], [[], [], []]
    keep = 0.35 + 0.7 * c.lift  # en calma suben pocas brasas; a tope, todas
    for i, x in c.items(28 if c.light else 19):
        if borde.noise(i, 13) > keep:
            continue
        t = (c.now * (0.22 + 0.25 * borde.noise(i)) + borde.noise(i, 1)) % 1.0
        size = 4.5 * (1 - t) + 1.5
        ex, d = x + 8 * math.sin(t * 5 + i), 2 + 27 * t
        tails[i % 3 if t < 0.55 else 3].append(QRectF(ex - 1, d - size * 3, 2, size * 3))
        heads[i % 3].append(QRectF(ex - 1.5, d - 1.5, 3, 3))  # suben: la cabeza va por delante
    p.setPen(Qt.NoPen)
    _aa(p, c, False)
    for j, rects in enumerate(tails):
        p.setBrush(c.color(j, 0.85 if j < 3 else 0.4, black=0.1))
        p.drawRects(rects)
    for j, rects in enumerate(heads):
        p.setBrush(c.color(j, 0.95, white=0.5))
        p.drawRects(rects)
    p.setBrush(Qt.NoBrush)
    _aa(p, c, True)
    prev = None
    for t, n in c.ev.beats:  # golpe: estallido (como mucho 2 por segundo)
        first, prev = prev is None or int(t * 2) != int(prev * 2), t
        age = c.now - t
        if first and 0 <= age < 0.65:
            for k in (0, 0.5) if c.chorus > 0.5 else (0,):  # estribillo: dobles (enfrente) y más grandes
                x = c.visible((borde.spot(n + 3) + k) * c.P % c.P, 70)
                if x is not None:
                    _burst(p, c, x, 27, age, 0.65, 30 + 14 * c.chorus, 12, n, n)
    if c.chorus > 0.02:
        _gold_sparks(p, c)
    phase = fireworks.palm_phase(c.drop_age)
    if phase and phase[0] == "burst":
        _palm(p, c, phase[1])
    prev = -1.0
    for t, n, _ in c.ev.words:  # palabra: cohete con estela y estallido pequeño
        skip, prev = t - prev < 0.34, t
        age = c.now - t
        if skip or not 0 <= age < 0.75:
            continue
        x = c.visible(borde.spot(n) * c.P, 180)
        if x is None:
            continue
        if age < 0.3:
            def at(u):
                return QPointF(x + 120 * u, 3 + 26 * _ease(u))
            u = age / 0.3
            for j in range(5):
                p.setPen(_pen(c.color(n, 1 - j / 6, white=0.4 if j == 0 else 0.0, black=0.15), 4.5 - 0.6 * j))
                p.drawLine(at(max(0.0, u - 0.14 * j)), at(max(0.0, u - 0.14 * (j + 1))))
        else:
            _burst(p, c, x + 120, 29, age - 0.3, 0.45, 20, 8, n, n)
    if c.line:  # lluvia dorada
        t, ln = c.ev.lines[-1]
        x = c.visible(borde.spot(ln) * c.P, 260)
        if x is not None:
            seg = []
            for j in range(14 if c.light else 30):
                px = x + 400 * (borde.noise(j, ln) - 0.5)
                py = 4 + (c.now - t) * (25 + 35 * borde.noise(j, ln + 1)) + 14 * borde.noise(j, ln + 2)
                seg.append(QLineF(px, py - 8, px, py))
            p.setPen(_pen(c.color(2, c.line, white=0.25, black=0.1), 2))
            p.drawLines(seg)


BORDERS = {
    "poster": (_poster, 0.25),
    "dust": (_dust, 0.35),
    "tide": (_tide, 0.4),
    "glass": (_glass, 0.3),
    "chalk": (_chalk, 0.25),
    "origami": (_origami, 0.3),
    "lava": (_lava, 0.45),
    "cubes": (_cubes, 0.3),
    "fireworks": (_fireworks, 0.4),
}

"""Bordes por estilo, grupo A: constellation, kinetic, ribbon, nyc, neon, terminal, ink, vinyl, aurora (ver el contrato en borde_view.py).

Coordenadas de la cinta: x = s (perímetro), y = d (hacia dentro). Todo sale de c.now y de los eventos.
"""
import math

from PySide6.QtCore import QLineF, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
                           QRadialGradient)

from . import borde, effects


# ---------- ayudas ----------

def _black(a):
    return QColor(0, 0, 0, round(255 * max(0.0, min(1.0, a))))


def _pen(col, w=1.0, cap=Qt.RoundCap):
    return QPen(col, w, Qt.SolidLine, cap, Qt.RoundJoin)


def _ease(x):
    """Salida suave 0..1."""
    return 1 - (1 - max(0.0, min(1.0, x))) ** 3


def _moving(c, spacing, speed, margin=None):
    """Como c.items pero la fila avanza a `speed` px/s. Devuelve (i, s, paso)."""
    step = c.P / max(1, round(c.P / spacing))
    off = (speed * c.now) % c.P
    m = c.T if margin is None else margin
    for i, s in borde.items(spacing, c.s0 - off, c.s1 - off, c.P, m):
        yield i, s + off, step


def _words(c, life, margin=240):
    """Palabras recientes visibles en este tramo: (s, edad, n, dur)."""
    for t, n, dur in c.ev.words:
        age = c.now - t
        if 0 <= age < life:
            s = c.visible(borde.spot(n) * c.P, margin)
            if s is not None:
                yield s, age, n, dur


def _verse(c):
    """(edad, n) del último verso si aún dura su barrido (0,08 s de entrada + 0,6 s de salida)."""
    if c.line <= 0:
        return None
    t, n = c.ev.lines[-1]
    return c.now - t, n


def _drop_at(c, s, tail=500.0):
    """0..1 en s del momento fuerte: dos frentes salen de arriba-centro y se juntan abajo en 1,2 s."""
    if c.drop_age >= 1.8:
        return 0.0
    x = c.drop_age / 1.2 * c.P / 2 - abs(borde.dist(s, c.w / 2, c.P))
    if x <= 0:
        return 0.0
    k = min(1.0, x / 60) * max(0.0, 1 - max(0.0, x - tail / 2) / tail)
    return k * min(1.0, (1.8 - c.drop_age) / 0.5)


def _fronts(c):
    """Las s visibles de los dos frentes del momento fuerte: (s, sentido, alfa)."""
    if c.drop_age < 1.5:
        half = min(1.0, c.drop_age / 1.2) * c.P / 2
        for sign in (1, -1):
            s = c.visible(c.w / 2 + sign * half, 200)
            if s is not None:
                yield s, sign, min(1.0, (1.5 - c.drop_age) / 0.3)


def _swept(c):
    """Tramos visibles ya alcanzados por los dos frentes del momento fuerte: [(x0, x1)]."""
    half = min(1.0, c.drop_age / 1.2) * c.P / 2
    x = c.visible(c.w / 2, c.P)
    lo, hi = c.s0 - 20, c.s1 + 20
    return [(max(lo, x - half + o), min(hi, x + half + o)) for o in (-c.P, 0, c.P)
            if x - half + o < hi and x + half + o > lo]


def _drop_fade(c):
    return max(0.0, min(1.0, (1.8 - c.drop_age) / 0.5))


def _span(c, step, margin=20):
    """Muestras de s del tramo, alineadas a múltiplos de step."""
    a = math.floor((c.s0 - margin) / step)
    b = math.ceil((c.s1 + margin) / step)
    return [i * step for i in range(a, b + 1)]


def _pixmap(c, w, h):
    pm = QPixmap(max(1, round(w * c.dpr)), max(1, round(h * c.dpr)))
    pm.setDevicePixelRatio(c.dpr)
    pm.fill(Qt.transparent)
    return pm


def _baked(c, key, w, h, draw):
    """Pixmap w×h pintado una vez por draw(q) y guardado en la caché."""
    pm = c.cache.get(key)
    if pm is None:
        pm = _pixmap(c, w, h)
        q = QPainter(pm)
        q.setRenderHint(QPainter.Antialiasing, not c.light)
        q.setPen(Qt.NoPen)
        draw(q)
        q.end()
        c.cache[key] = pm
    return pm


def _wrapped(p, c, pm, tw, x, d, w, sx, src_h, h):
    """Trozo de ancho w de una tesela de ancho tw desde sx; si cruza el final, sigue por el principio."""
    sx %= tw
    first = min(w, tw - sx)
    for dx, src, part in ((0, sx, first), (first, 0, w - first)):
        if part > 0:
            p.drawPixmap(QRectF(x + dx, d, part, h), pm,
                         QRectF(src * c.dpr, 0, part * c.dpr, src_h * c.dpr))


def _tiled(p, c, pm, tw, d, h, off=0.0):
    """Repite la tesela a lo largo del tramo, desplazada `off` px."""
    x0 = math.floor(c.s0) - 60
    p.drawTiledPixmap(QRectF(x0, d, c.s1 - x0 + 60, h), pm, QPointF((x0 - off) % tw, 0))


def _period(c, target):
    """Ancho de tesela cercano a `target` que cabe un número entero de veces en el contorno."""
    return c.P / max(1, round(c.P / target))


def _loop(c, key, tw, h, draw):
    """Tesela periódica: draw(q) se repite a -tw, 0 y +tw para que no haya costura."""
    def all_three(q):
        for dx in (-tw, 0, tw):
            q.save()
            q.translate(dx, 0)
            draw(q)
            q.restore()
    return _baked(c, key, math.ceil(tw), h, all_three)


def _ring(p, c, pm, tw, speed=0.0, y=0.0):
    """Coloca la tesela alrededor de todo el contorno (mucho más barato que dibujar a lo largo)."""
    for _, s, _ in _moving(c, tw, speed, tw):
        p.drawPixmap(QPointF(s, y), pm)


# ---------- constellation: estrellas unidas ----------

def _sky(c, tw, hot):
    """Tesela de constelación; `hot` es la versión del golpe (estrellas +40 % y líneas vivas)."""
    n = 9 if c.light else 16
    step = tw / n

    def star(i):
        return QPointF(i * step, 6 + 22 * borde.noise(i % n, 1))

    def draw(q):
        lines = []
        for i in range(n):
            lines.append(QLineF(star(i), star(i + 1)))
            if i % 3 == 0:
                lines.append(QLineF(star(i), star(i + 2)))
            if i % 2 == 0:
                lines.append(QLineF(star(i), QPointF((i + 0.5) * step, -2)))
        if not c.light:
            q.setPen(_pen(_black(0.35), 1.2))
            q.drawLines([line.translated(0, 1) for line in lines])
        line = c.color(1, 0.8, black=0.35) if c.light else c.color(1, 0.95 if hot else 0.6, white=0.35)
        q.setPen(_pen(line, 1.8 if hot else 1.1))
        q.drawLines(lines)
        for i in range(n):
            at, r = star(i), (2 + 2.6 * borde.noise(i, 2) ** 2) * (1.4 if hot else 1)
            if not c.light:
                g = QRadialGradient(at, 2.6 * r)
                g.setColorAt(0, c.color(i, 0.6))
                g.setColorAt(1, c.color(i, 0.0))
                q.setPen(Qt.NoPen)
                q.setBrush(g)
                q.drawEllipse(at, 2.6 * r, 2.6 * r)
            q.setPen(_pen(_black(0.55), 1.0 if c.light else 1.2))
            q.setBrush(c.color(i, 0.95, white=0.35))
            q.drawEllipse(at, r, r)

    return _loop(c, ("sky", hot), tw, 36, draw)


def constellation(p, c):
    tw = _period(c, 736)
    n = 9 if c.light else 16
    step, off = tw / n, (6 * c.now) % c.P

    def star(j):
        return QPointF(j * step + off, 6 + 22 * borde.noise(j % n, 1))

    _ring(p, c, _sky(c, tw, False), tw, 6)
    if c.beat > 0:
        p.setOpacity(c.beat)
        _ring(p, c, _sky(c, tw, True), tw, 6)
        p.setOpacity(1.0)
    if c.drop_age < 1.8:  # la red se descuelga hasta d55
        lines = []
        for i, s, _ in _moving(c, step, 6, 40):
            k = _drop_at(c, s) if i % 2 else 0
            if k > 0:
                top = QPointF(s, 6 + 22 * borde.noise(i % n, 1))
                low = QPointF(s + 30 * (borde.noise(i, 3) - 0.5), top.y() + (54 - top.y()) * k)
                lines.append(QLineF(top, low))
                lines.append(QLineF(low, QPointF(s + step, 6 + 22 * borde.noise((i + 1) % n, 1))))
                if i % 6 == 1:
                    c.dot(p, low.x(), low.y(), 7, i, k, white=0.3)
        p.setPen(_pen(c.color(0, 0.85 * min(1.0, (1.8 - c.drop_age) / 0.5), white=0.3), 0, Qt.FlatCap))  # línea fina: barata
        p.setRenderHint(QPainter.Antialiasing, False)
        p.drawLines(lines)
        p.setRenderHint(QPainter.Antialiasing, not c.light)


    for s, age, k, dur in _words(c, 0.9):  # estrella de cuatro puntas que se une a las vecinas
        a = effects.env(age, 0.05, 0.85)
        r, mid = 9 * (0.5 + 0.5 * _ease(age / 0.12)), QPointF(s, 26)
        j = round((s - off) / step)
        p.setPen(_pen(c.color(k, a, white=0.4), 0))
        p.setRenderHint(QPainter.Antialiasing, False)
        p.drawLines([QLineF(mid, star(j + dj)) for dj in (-2, 0, 2)])
        p.setRenderHint(QPainter.Antialiasing, not c.light)
        x, y, q = mid.x(), mid.y(), r * 0.22
        p.setPen(_pen(_black(0.6 * a), 0))
        p.setBrush(c.color(k, a, white=0.5))
        p.drawPolygon(QPolygonF([QPointF(x, y - r * 1.5), QPointF(x + q, y - q), QPointF(x + r * 1.5, y),
                                 QPointF(x + q, y + q), QPointF(x, y + r * 1.5), QPointF(x - q, y + q),
                                 QPointF(x - r * 1.5, y), QPointF(x - q, y - q)]))
    v = _verse(c)
    if v:  # trazo de luz de 400 px
        head = c.visible(borde.spot(v[1] + 3) * c.P + 900 * v[0], 420)
        if head is not None:
            for j in range(4):
                p.setPen(_pen(c.color(2, c.line * (0.9 - 0.22 * j), white=0.4), 4 - 0.8 * j))
                p.drawLine(QPointF(head - 100 * j, 30), QPointF(head - 100 * (j + 1), 30))
    for s, sign, a in _fronts(c):  # cometa
        for j in range(5):
            p.setPen(_pen(c.color(0, a * (0.8 - 0.14 * j), white=0.3), 7 - j * 1.3))
            p.drawLine(QPointF(s - sign * 34 * j, 34), QPointF(s - sign * 34 * (j + 1), 34))
        c.dot(p, s, 34, 14, 0, a, white=0.3)


# ---------- kinetic: barras de ecualizador ----------

def kinetic(p, c):
    spacing, width = (28, 6) if c.light else (16, 5)
    v = _verse(c)
    dip, bounce = 1.0, 0.0
    if v:
        dip = 1 - 0.75 * c.line
        if v[0] > 0.25:
            bounce = 9 * math.sin((v[0] - 0.25) * 16) * max(0.0, 1 - (v[0] - 0.25) / 0.43)
    words = [(s, effects.env(age, 0.05, 0.4)) for s, age, _, _ in _words(c, 0.45, 40)]
    bars, rims = ([], [], []), []
    phase = c.now * 4.2
    for i, s in c.items(spacing, 8):
        h = 6 + 9 * c.energy * (0.5 + 0.5 * math.sin(phase + i * 0.9) * math.sin(c.now * 1.7 + i * 0.23))
        if c.beat:
            h += 14 * c.beat * (0.35 + 0.65 * math.sin(i * 0.22 - c.now * 5) ** 2)
        h = h * dip + bounce
        if c.drop_age < 1.8:
            k = _drop_at(c, s)
            h += (48 - h) * k * (0.65 + 0.35 * math.sin(i * 0.8) ** 2)
        for ws, e in words:  # 5 barras saltan
            j = abs(s - ws) / spacing
            if j < 2.5:
                h += max(0.0, 34 - 4 * j - h) * e
        h = int(max(5.0, min(56.0, h)))
        x = int(s - width / 2)
        group = bars[(i // 7) % 3]
        group.append(QRect(x, 0, width, h - 1))
        group.append(QRect(x + 1, h - 1, width - 2, 2))  # punta redondeada
        rims.append(QRect(x - 1, 0, width + 2, h + 2))
    p.setRenderHint(QPainter.Antialiasing, False)
    if not c.light:
        p.setBrush(_black(0.4))
        p.drawRects(rims)
    for i, rects in enumerate(bars):
        p.setBrush(c.color(i, 0.85, white=0.15))
        p.drawRects(rects)


# ---------- ribbon: dos cintas en seno ----------

def _strand(c, q, tw, width, amp, phase, col, y0):
    """Un periodo de cinta en seno (cara/envés y cantos nítidos) alrededor de y0."""
    n = 40
    xs = [-4 + (tw + 8) * j / n for j in range(n + 1)]
    ys = [y0 + amp * math.sin(2 * math.pi * x / tw + phase) for x in xs]
    for j in range(n):
        front = math.cos(2 * math.pi * (xs[j] + xs[j + 1]) / 2 / tw + phase) > 0
        q.setPen(Qt.NoPen)
        q.setBrush(c.color(col, 0.82) if front else c.color(col, 0.82, black=0.5))
        q.drawPolygon(QPolygonF([QPointF(xs[j], ys[j] - width / 2), QPointF(xs[j + 1] + 0.6, ys[j + 1] - width / 2),
                                 QPointF(xs[j + 1] + 0.6, ys[j + 1] + width / 2), QPointF(xs[j], ys[j] + width / 2)]))
    for dy, color in ((-width / 2, c.color(col, 0.95, white=0.5)), (width / 2, _black(0.55))):
        q.setPen(_pen(color, 1.3, Qt.FlatCap))
        q.drawPolyline(QPolygonF([QPointF(x, y + dy) for x, y in zip(xs, ys)]))


def ribbon(p, c):
    tw = _period(c, 320)
    stretch = 1 + 0.45 * c.beat

    def two(q):
        _strand(c, q, tw, 10, 10, 0.0, 0, 17)
        _strand(c, q, tw, 5, 10, 2.4, 1, 13)

    p.save()
    p.translate(0, 17)
    p.scale(1, stretch)  # golpe: más amplitud
    _ring(p, c, _baked(c, "ribbons", math.ceil(tw), 36, two), tw, 30, -17)
    p.restore()


    if c.drop_age < 1.8:  # tercera cinta, retorcida
        pm = _baked(c, "ribbon3", math.ceil(tw), 48, lambda q: _strand(c, q, tw, 9, 12, 4.2, 2, 24))
        for a, b in _swept(c):
            p.save()
            p.setClipRect(QRectF(a, 0, b - a, c.T), Qt.IntersectClip)
            p.setOpacity(0.85 * _drop_fade(c))
            p.translate(0, 34)
            p.scale(1, 0.75 + 0.25 * math.cos(c.drop_age * 9))  # torsión
            _ring(p, c, pm, tw, -90, -24)
            p.restore()

    def mid(s):
        return 17 + 10 * stretch * math.sin(2 * math.pi * (s - 30 * c.now) / tw)

    v = _verse(c)
    if v:  # pliegue: la cinta se dobla y enseña el envés
        x = c.visible(borde.spot(v[1]) * c.P + 500 * v[0], 120)
        if x is not None:
            y, a = mid(x), c.line
            p.setPen(_pen(c.color(0, a, white=0.55), 1.5))
            p.setBrush(c.color(0, 0.95 * a, black=0.45))
            p.drawPolygon(QPolygonF([QPointF(x - 40, y - 7), QPointF(x + 8, y - 7), QPointF(x + 34, y + 20),
                                     QPointF(x - 14, y + 20)]))
    for s, age, n, _ in _words(c, 0.8):  # cuenta que viaja por la cinta
        x = s + (100 + 120 * borde.noise(n, 1)) * _ease(age / 0.8)
        y, a = mid(x), effects.env(age, 0.05, 0.75)
        p.setPen(_pen(c.color(n + 1, a, white=0.3), 2.5))
        p.drawLine(QPointF(x - 9, y), QPointF(x - 34, mid(x - 34)))
        p.setPen(_pen(_black(0.6 * a), 1.5))
        p.setBrush(c.color(n + 1, a, white=0.5))
        p.drawEllipse(QPointF(x, y), 7.0, 7.0)


# ---------- nyc: crucigrama / metro ----------

def _cells(c, i, n):
    """Casillas (fila, color de relleno, color de borde) de la columna i del crucigrama."""
    for row in range(3):
        if borde.noise(i % n, row) <= (0.95, 0.6, 0.25)[row]:
            kind = borde.noise(i % n, row + 5)
            if kind < 0.16:
                yield row, c.color(i, 0.9), _black(0.6)
            elif kind < 0.6:
                yield row, QColor(245, 244, 236, 185), _black(0.6)
            else:
                yield row, _black(0.75), QColor(255, 255, 255, 80)


def _square(q, x, d, side, fill, rim):
    q.fillRect(QRect(x, d, side, side), rim)
    q.fillRect(QRect(x + 1, d + 1, side - 2, side - 2), fill)


def nyc(p, c):
    pitch = 28 if c.light else 14
    n = 24 if c.light else 48
    tw = _period(c, pitch * n)
    step = tw / n

    def grid(q):
        for i in range(n):
            for row, fill, rim in _cells(c, i, n):
                _square(q, round(i * step), 1 + 14 * row, 12, fill, rim)

    p.setRenderHint(QPainter.Antialiasing, False)  # todo es recto
    _ring(p, c, _baked(c, "grid", math.ceil(tw), 42, grid), tw)
    if c.beat > 0 and c.ev.beats:  # salta 1 de cada 6 (un momento fuerte puede llegar antes del primer golpe)
        n_beat = c.ev.beats[-1][1]
        for i, s in c.items(step, 20):
            if i % 6 == n_beat % 6:
                for row, fill, rim in _cells(c, i, n):
                    p.fillRect(QRect(int(s), 1 + 14 * row, 12, 12), _black(0.75))  # tapa la original
                    _square(p, int(s), 1 + 14 * row + int(9 * c.beat), 12, fill, rim)
    v = _verse(c)
    head = None if not v else c.visible(borde.spot(v[1]) * c.P + 800 * v[0], 260)
    if head is not None:  # el verso tiñe un tramo
        p.setOpacity(c.line)
        for k in range(17):
            x = int((head - 14 * k) // 14 * 14)
            _square(p, x, 1 + 14 * (k % 2), 12, c.color(2, 0.95), _black(0.6))
        p.setOpacity(1.0)


    if c.drop_age < 1.8:  # cuatro filas que corren como el metro
        for row in range(4):
            fill = (c.color(row, 0.9) if row % 2 == 0 else QColor(245, 244, 236, 220))
            for _, s, _ in _moving(c, 58, 170 if row % 2 else -170, 60):
                a = _drop_at(c, s, 900)
                if a > 0.05:
                    p.setOpacity(a if row < 2 else 0.4 * a)
                    p.fillRect(QRectF(s - 1, 13 * row, 48, 13), _black(0.7))
                    p.fillRect(QRectF(s, 1 + 13 * row, 46, 11), fill)
        p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing, not c.light)
    for s, age, n, _ in _words(c, 0.9, 60):  # bloque en L que encaja
        a = effects.env(age, 0.05, 0.85)
        y = 29 - 20 * (1 - _ease(age / 0.18)) + 6
        x = math.floor(s / 14) * 14
        p.setPen(_pen(_black(0.85 * a), 2, Qt.SquareCap))
        p.setBrush(c.color(n, a, white=0.15))
        flip = 1 if n % 2 else -1
        p.drawPolygon(QPolygonF([QPointF(x, y - 14), QPointF(x + 14 * flip, y - 14), QPointF(x + 14 * flip, y),
                                 QPointF(x + 42 * flip, y), QPointF(x + 42 * flip, y + 14), QPointF(x, y + 14)]))


# ---------- neon: dos tubos ----------

def _tube(c, q, x0, x1, d, rgb, wide=7.0):
    """Tubo recto: halo, cuerpo y alma clara, con rectángulos."""
    col = QColor(*(round(v) for v in rgb))
    for width, alpha in ([] if c.light else [(wide + 5, 0.18), (wide, 0.3)]) + [(3.4, 0.95)]:
        col.setAlphaF(alpha)
        q.fillRect(QRectF(x0, d - width / 2, x1 - x0, width), col)
    q.fillRect(QRectF(x0, d - 0.6, x1 - x0, 1.2), QColor(255, 255, 255, 140))


def _tubes(c, tw, parity, hot):
    """Tesela de dos periodos de tubos con cortes y soportes."""
    def draw(q):
        step = tw / 2
        for k in range(2):
            for row, d in enumerate((8, 19)):
                x = k * step + step / 2 * row
                _tube(c, q, x + 9, x + step - 9, d, c.cols[(row + parity) % 2], 12 if hot else 7)
                q.fillRect(QRectF(x - 5, 0, 10, d + 3), _black(0.55))

    return _loop(c, ("tubes", parity, hot), tw, 32, draw)


def neon(p, c):
    tw = _period(c, 600)
    parity = c.ev.n_lines % 2
    mix = min(1.0, (c.now - c.ev.lines[-1][0]) / 0.25) if c.ev.lines else 1.0
    if mix < 1:  # al cambiar de verso los tubos intercambian color
        _ring(p, c, _tubes(c, tw, 1 - parity, False), tw)
        p.setOpacity(mix)
    _ring(p, c, _tubes(c, tw, parity, False), tw)
    p.setOpacity(1.0)
    if c.beat > 0 and not c.light:  # golpe: crece el halo
        p.setOpacity(c.beat)
        _ring(p, c, _tubes(c, tw, parity, True), tw)
        p.setOpacity(1.0)
    elif c.beat > 0:
        for d in (8, 19):
            p.fillRect(QRectF(c.s0 - 60, d - 3, c.s1 - c.s0 + 120, 6), c.color(parity, 0.35 * c.beat))

    def glow(tube, rgb, a=1.0, wide=7.0):
        p.setOpacity(a)
        for x0, x1, d in tube:
            _tube(c, p, x0, x1, d, rgb, wide)
        p.setOpacity(1.0)



    if c.drop_age < 1.8:  # tercer tubo que se enciende corriendo
        glow([(a, b, 31) for a, b in _swept(c)], c.cols[2], _drop_fade(c), 10)
    for s, age, n, _ in _words(c, 0.75, 90):  # tramo de 120 px encendido
        a = effects.env(age, 0.1, 0.65)
        glow([(s - 60, s + 60, 29)], c.cols[(n + 2) % 3], a, 9)
        p.setPen(Qt.NoPen)
        p.setBrush(_black(0.7 * a))
        p.drawRects([QRectF(s - 68, 25, 7, 8), QRectF(s + 61, 25, 7, 8)])


# ---------- terminal: glifos, barrido CRT ----------

GLYPHS = "01<>/\\{}[]#$%&*+=?;:ABCDEFXYZ7349|~^_"
CELL = 18


def _atlas(c, i, alpha):
    """Fila de glifos monoespaciados (celda 18x15) horneada con sombra."""
    key = ("glyphs", i, alpha)
    pm = c.cache.get(key)
    if pm is None:
        pm = _pixmap(c, CELL * len(GLYPHS), 15)
        q = QPainter(pm)
        font = QFont("Consolas")
        font.setStyleHint(QFont.Monospace)
        font.setPixelSize(13)
        font.setBold(True)
        q.setFont(font)
        for n in range(len(GLYPHS)):
            ch = GLYPHS[(n * 11) % len(GLYPHS)]
            q.setPen(_black(alpha))
            q.drawText(QPointF(n * CELL + 5, 12.5), ch)
            q.setPen(c.color(i, alpha, white=0.3))
            q.drawText(QPointF(n * CELL + 4, 11.5), ch)
        q.end()
        c.cache[key] = pm
    return pm


def terminal(p, c):
    tw = CELL * len(GLYPHS)
    jump = 9 * c.line  # salto de línea con el verso
    def rows(q):
        q.drawPixmap(QPointF(0, 2), _atlas(c, 0, 0.65))
        q.fillRect(QRectF(0, 18.5, tw, 3), _black(0.4))
        q.fillRect(QRectF(0, 19.3, tw, 1.4), c.color(0, 0.75, white=0.25))

    _tiled(p, c, _baked(c, "rows", tw, 22, rows), tw, jump, 22)
    if c.drop_age < 1.8:  # más filas, en sentidos opuestos
        for row, d in enumerate((22, 37)):
            off = (-1) ** row * 260 * c.now
            for x in _span(c, 96):
                a = _drop_at(c, x, 900)
                if a > 0.05:
                    p.setOpacity(a)
                    _wrapped(p, c, _atlas(c, row + 1, 0.95), tw, x, d, 96, x - off, 15, 15)
        p.setOpacity(1.0)
    # línea de barrido CRT con estela
    def trail(q):
        g = QLinearGradient(0, 0, 70, 0)
        g.setColorAt(0, c.color(1, 0.0))
        g.setColorAt(1, c.color(1, 0.55))
        q.fillRect(QRectF(0, 0, 70, 30), g)

    tail = _baked(c, "crt", 70, 30, trail)
    head = c.color(1, min(1.0, 0.7 + 0.3 * c.beat), white=0.45)
    for _, s, _ in _moving(c, 720, 230, 90):
        p.setOpacity(0.6 + 0.4 * c.beat)
        p.drawPixmap(QPointF(s - 70, 0), tail)
        p.setOpacity(1.0)
        p.fillRect(QRectF(s - 1, 0, 3 + 2 * c.beat, 32), head)
    if not c.light and c.beat > 0:
        p.setOpacity(c.beat)
        _tiled(p, c, _atlas(c, 1, 0.9), tw, 2 + jump, 15)
        p.setOpacity(1.0)
    for s, age, n, _ in _words(c, 1.0, 180):  # teclea 8 glifos con cursor
        a = 1.0 if age < 0.6 else max(0.0, 1 - (age - 0.6) / 0.4)
        typed = min(8, 1 + int(age / 0.03))
        p.setOpacity(a)
        p.fillRect(QRectF(s - 4, 25, typed * 13 + 16, 18), _black(0.6))
        pm = _atlas(c, (n + 1) % 3, 1.0)
        for j in range(typed):
            g = (n * 7 + j * 13) % len(GLYPHS)
            p.drawPixmap(QRectF(s + j * 13 - 3, 26, CELL, 15), pm,
                         QRectF(g * CELL * c.dpr, 0, CELL * c.dpr, 15 * c.dpr))
        p.fillRect(QRectF(s + typed * 13 + 1, 27, 8, 13), c.color((n + 1) % 3, 1.0, white=0.4))
        p.setOpacity(1.0)


# ---------- ink: pincelada sobre papel ----------

INK_TILE = 640


def _brush(c, col, extra):
    """Tesela de pincelada sobre papel (sin costura): grosor 4..16 (+extra), pelos secos y salpicaduras."""
    tw = _period(c, INK_TILE)

    def draw(q):
        q.scale(tw / INK_TILE, 1)
        k = 2 * math.pi / INK_TILE
        xs = range(-8, INK_TILE + 9, 8)

        def thick(x):
            return max(3.5, extra + 9 + 4.5 * math.sin(x * k * 2 + 1) + 2.5 * math.sin(x * k * 5)
                       + 1.2 * math.sin(x * k * 17))

        edge = [QPointF(x, thick(x)) for x in xs]
        if not extra:
            q.fillRect(QRectF(0, 0, INK_TILE, 20), QColor(244, 238, 224, 45))  # papel
        q.setBrush(c.color(col, 0.78, black=0.15))
        q.drawPolygon(QPolygonF([QPointF(-8, -4)] + edge + [QPointF(INK_TILE + 8, -4)]))
        q.setPen(_pen(QColor(255, 250, 238, 150), 1.2))  # canto de papel
        q.drawPolyline(QPolygonF([pt + QPointF(0, 1.2) for pt in edge]))
        if extra or c.light:
            return
        q.setPen(_pen(c.color(col, 0.55, black=0.15), 1.6))
        for i in range(8):
            x = 40 + 75 * i
            q.drawLine(QPointF(x - 26, thick(x) + 5), QPointF(x + 26 * borde.noise(i, 3), thick(x) + 4))
        q.setPen(Qt.NoPen)
        q.setBrush(c.color(col, 0.7, black=0.1))
        for i in range(9):
            r = 1.2 + 2.6 * borde.noise(i, 2) ** 2
            q.drawEllipse(QPointF(20 + 70 * i, 19 + 11 * borde.noise(i, 1)), r, r)
    return _baked(c, ("brush", col, extra), math.ceil(tw), 44 if extra else 32, draw)


def ink(p, c):
    tw = _period(c, INK_TILE)
    p.save()
    p.scale(1, 1 + 0.3 * c.beat)  # golpe: la pincelada engorda
    _ring(p, c, _brush(c, 0, 0), tw)
    p.restore()
    if c.beat > 0:  # gotas que saltan
        def drop(q):
            q.setPen(_pen(QColor(255, 250, 238, 170), 1))
            q.setBrush(c.color(1, 0.95, black=0.05))
            q.drawEllipse(QPointF(5, 6), 3, 4.5)

        pm = _baked(c, "drop", 10, 12, drop)
        p.setOpacity(c.beat)
        for i, s in c.items(220 if c.light else 110):
            p.drawPixmap(QPointF(s + 8, 16 + (10 + 20 * borde.noise(i, 4)) * (1.35 - c.beat)), pm)
        p.setOpacity(1.0)
    if c.drop_age < 1.8:  # pincelada ancha que pinta el perímetro
        for a, b in _swept(c):
            p.save()
            p.setClipRect(QRectF(a, 0, b - a, c.T), Qt.IntersectClip)
            p.setOpacity(0.75 * _drop_fade(c))
            _ring(p, c, _brush(c, 1, 18), tw)
            p.restore()
        p.setPen(Qt.NoPen)
        for x, _, a in _fronts(c):  # punta redonda del pincel
            p.setBrush(c.color(1, 0.6 * a, black=0.15))
            p.drawEllipse(QPointF(x, 16), 15, 18)
    for s, age, n, _ in _words(c, 1.1, 60):  # mancha que se abre
        a = effects.env(age, 0.05, 1.05)
        r = 6 + 17 * _ease(age / 0.3)
        pts = []
        for j in range(16):
            rr = r * (0.6 + 0.6 * borde.noise(n + j, 7) if j % 2 else 0.95)
            pts.append(QPointF(s + rr * math.cos(j * math.pi / 8), 17 + rr * math.sin(j * math.pi / 8)))
        blot = QPainterPath()
        blot.setFillRule(Qt.WindingFill)
        blot.addPolygon(QPolygonF(pts))
        for j in range(5):
            ang = 0.2 + 2.7 * borde.noise(n, j)
            blot.addEllipse(QPointF(s + (r + 9) * math.cos(ang), 17 + (r + 9) * math.sin(ang)), 2.5, 2.5)
        p.setPen(_pen(QColor(255, 250, 238, round(170 * a)), 1.2))
        p.setBrush(c.color(n, 0.9 * a, black=0.1))
        p.drawPath(blot)
    v = _verse(c)
    if v:  # sello
        s = c.visible(borde.spot(v[1] + 5) * c.P, 40)
        if s is not None:
            a = c.line
            p.save()
            p.translate(s, 24)
            p.rotate(-7)
            z = 1 + 0.45 * (1 - _ease(v[0] / 0.08))
            p.scale(z, z)
            p.setPen(_pen(_black(0.5 * a), 1.5))
            p.setBrush(c.color(2, 0.9 * a, black=0.1))
            p.drawRect(QRectF(-17, -17, 34, 34))
            p.setPen(_pen(QColor(255, 250, 238, round(230 * a)), 3, Qt.FlatCap))
            p.drawLines([QLineF(-10, -10, 10, -10), QLineF(-10, 0, 10, 0), QLineF(-10, 10, 10, 10),
                         QLineF(-5, -10, -5, 10), QLineF(7, 0, 7, 10)])
            p.restore()




# ---------- vinyl: surcos con reflejo ----------

def _sheen(c):
    """Reflejo de 200 px sobre los surcos (horneado)."""
    pm = c.cache.get("sheen")
    if pm is None:
        pm = _pixmap(c, 200, 30)
        q = QPainter(pm)
        for x in range(0, 200, 4):
            a = math.sin(math.pi * x / 200) ** 2
            q.fillRect(QRectF(x, 0, 4, 28), c.color(1, 0.22 * a, white=0.4))
            for d in (4, 9, 14, 19, 24):
                q.fillRect(QRectF(x, d - 1, 4, 2), c.color(1, a, white=0.5))
        q.end()
        c.cache["sheen"] = pm
    return pm


def vinyl(p, c):
    def grooves(q):
        q.fillRect(QRectF(0, 0, 512, 26), QColor(8, 8, 10, 205))
        for d in (4, 9, 19, 24):
            q.fillRect(QRectF(0, d - 0.55, 512, 1.1), c.color(0, 0.7, white=0.15))

    def wave(q):  # surco central: recto en reposo, ondulado con el golpe
        q.setPen(_pen(c.color(2, 0.9, white=0.2), 2, Qt.FlatCap))
        q.drawPolyline(QPolygonF([QPointF(x, 8 + 4.5 * math.sin(x * math.pi / 35)) for x in range(-5, 576, 5)]))

    _tiled(p, c, _baked(c, "grooves", 512, 26, grooves), 512, 0, 26)
    p.setOpacity(1 - c.beat)  # surco central: recto en reposo, se funde con la onda en el golpe
    p.fillRect(QRectF(c.s0 - 60, 13.35, c.s1 - c.s0 + 120, 1.3), c.color(2, 0.8, white=0.2))
    if c.beat > 0:
        p.setOpacity(c.beat)
        _tiled(p, c, _baked(c, "wobble", 560, 16, wave), 560, 6, 16, 130 * c.now)
    p.setOpacity(1.0)
    for _, s, step in _moving(c, 900, 900 / 1.8, 220):
        p.drawPixmap(QPointF(s - 100, 0), _sheen(c))
    if c.drop_age < 1.8:  # reflejo doble, en contra, y surcos que se abren
        for _, s, _ in _moving(c, 620, -620, 220):
            a = _drop_at(c, s, 1400)
            if a > 0.05:
                p.setOpacity(a)
                p.drawPixmap(QRectF(s - 130, 0, 260, 46), _sheen(c), QRectF(0, 0, 200 * c.dpr, 30 * c.dpr))
        p.setOpacity(1.0)
    for s, age, n, _ in _words(c, 0.8):  # aguja con estela
        a = effects.env(age, 0.05, 0.75)
        x = s + 150 * _ease(age / 0.8)
        for j, w in enumerate((5, 3.5, 2)):
            p.setPen(_pen(c.color(n, a * (0.35 + 0.25 * j), white=0.4), w))
            p.drawLine(QPointF(x - 90 + 28 * j, 19), QPointF(x, 19))
        p.setPen(_pen(_black(0.7 * a), 5.5))
        p.drawLine(QPointF(x + 30, 47), QPointF(x + 4, 24))
        p.setPen(_pen(QColor(225, 228, 232, round(240 * a)), 3))
        p.drawLine(QPointF(x + 30, 47), QPointF(x + 4, 24))
        p.setPen(_pen(_black(0.8 * a), 1.2))
        p.setBrush(c.color(n, a, white=0.3))
        p.drawPolygon(QPolygonF([QPointF(x - 2, 17), QPointF(x + 10, 22), QPointF(x + 4, 29)]))
    v = _verse(c)
    if v:  # barrido por los surcos exteriores
        head = c.visible(borde.spot(v[1]) * c.P + 900 * v[0], 500)
        if head is not None:
            p.setPen(_pen(c.color(2, c.line, white=0.45), 2.4))
            for j, d in enumerate((4, 9, 19, 24)):
                p.fillRect(QRectF(head - 420 + 30 * j, d - 1.2, 420 - 60 * j, 2.4), p.pen().color())


# ---------- aurora: cortinas ----------

TILE = 512


def _curtains(c, layer, shift, strong=False):
    """Tesela de cortinas verticales difusas (sin costura)."""
    key = ("curtains", layer, shift, strong)
    pm = c.cache.get(key)
    if pm is None:
        tall_max = 30 if layer else 44
        pm = _pixmap(c, TILE, tall_max)
        q = QPainter(pm)
        q.setPen(Qt.NoPen)
        x, j = 0.0, 0
        while x < TILE:
            w = 20 + 25 * borde.noise(j, layer)
            tall = (tall_max - 20) + 19 * borde.noise(j, layer + 2)
            col = (j + layer + shift) % 3
            for off in (0, -TILE):  # la última cortina da la vuelta
                px = x + off
                for n in range(8):  # perfil horizontal suave
                    u = (n + 0.5) / 8
                    a = math.sin(math.pi * u) ** 1.5 * (0.78 if strong else 0.40 if layer else 0.55)
                    g = QLinearGradient(0, 0, 0, tall)
                    g.setColorAt(0, c.color(col, a, white=0.1))
                    g.setColorAt(0.55, c.color(col, a * 0.55))
                    g.setColorAt(1, c.color(col, 0.0))
                    q.fillRect(QRectF(px + u * w * 1.25 - w * 0.08, 0, w * 1.25 / 8 + 0.6, tall), g)
                if not c.light:  # pliegue brillante con sombra: se lee sobre claro
                    for dx, color in ((1.6, _black(0.22)), (0, c.color(col, 0.6 if strong else 0.35, white=0.45))):
                        g = QLinearGradient(0, 0, 0, tall)
                        g.setColorAt(0, color)
                        color = QColor(color)
                        color.setAlpha(0)
                        g.setColorAt(1, color)
                        q.fillRect(QRectF(px + w * 0.55 + dx, 0, 1.6, tall * 0.9), g)
            x += w
            j += 1
        if layer == 0:  # dobladillo ondulado
            q.setPen(_pen(c.color(shift, 0.7, white=0.35), 2.4, Qt.FlatCap))
            q.drawPolyline(QPolygonF([QPointF(t, 3 + 2 * math.sin(t * math.pi / 128)) for t in range(-8, TILE + 9, 8)]))
        q.end()
        c.cache[key] = pm
    return pm


def aurora(p, c):
    shift = c.ev.n_lines % 3
    mix = min(1.0, (c.now - c.ev.lines[-1][0]) / 0.3) if c.ev.lines else 1.0
    layers = ((0, 16.0),) if c.light else ((0, 16.0), (1, -11.0))
    for layer, speed in layers:
        off = (speed * c.now) % TILE
        p.save()
        if c.beat and not layer:
            p.scale(1, 1 + 0.2 * c.beat)  # golpe: cortinas ~8 px más largas
        if mix < 1:  # cambio de color con el verso
            p.setOpacity(1 - mix)
            _tiled(p, c, _curtains(c, layer, (shift - 1) % 3), TILE, 0, 29 if layer else 43, off)
            p.setOpacity(mix)
        _tiled(p, c, _curtains(c, layer, shift), TILE, 0, 29 if layer else 43, off)
        p.restore()
    if c.drop_age < 1.8:  # ola que baja hasta d58
        pm = _curtains(c, 0, (shift + 1) % 3, strong=True)
        for x in _span(c, 96):
            a = _drop_at(c, x + 48, 900)
            if a > 0.05:
                p.setOpacity(a)
                _wrapped(p, c, pm, TILE, x, 0, 96, x - 70 * c.now, 44, 44 + 28 * a)
        p.setOpacity(1.0)
    for s, age, n, _ in _words(c, 0.8, 30):  # rayo claro (horneado: tres degradados por palabra salen caros)
        def ray(q, col=n % 3):
            for w, al in ((22, 0.25), (10, 0.45), (3, 0.95)):
                g = QLinearGradient(0, 0, 0, 54)
                g.setColorAt(0, c.color(col, al, white=0.5))
                g.setColorAt(0.6, c.color(col, al * 0.7, white=0.3))
                g.setColorAt(1, c.color(col, 0.0))
                q.fillRect(QRectF(11 - w / 2, 0, w, 54), g)

        p.setOpacity(effects.env(age, 0.05, 0.75))
        p.drawPixmap(QPointF(s - 11, 0), _baked(c, ("ray", n % 3), 22, 54, ray))
        p.setOpacity(1.0)


BORDERS = {"constellation": (constellation, 0.4), "kinetic": (kinetic, 0.35), "ribbon": (ribbon, 0.35),
           "nyc": (nyc, 0.25), "neon": (neon, 0.5), "terminal": (terminal, 0.3), "ink": (ink, 0.25),
           "vinyl": (vinyl, 0.3), "aurora": (aurora, 0.55)}

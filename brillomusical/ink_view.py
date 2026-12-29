"""Tinta: pintura del estilo (lógica en ink.py). Escena sumi-e por capas sobre washi y letra a pincel.

Capas (paralaje con arc.camera): papel con fibras y viñeta cálida (×0,28) → montañas a la acuarela y rama de
ciruelo (×0,55; en el estribillo, segunda cordillera, sol y flores) → mancha del drop y pincelada bajo la línea
(×1) → letra (quieta) → motas y pétalos delante (×1,3) → sello.

Estilo plano: nada de luz (draw_bloom). Cachés en vistas.state(win, "ink"): capas horneadas (una por fotograma
tras el papel), fuentes, composición de cada línea y palabras (tinta y tinta corrida, como mucho BAKES nuevas
por fotograma) y un lienzo para escribir la palabra que suena.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)

from . import arc, color, effects, ink, kinetic, tunnel, vistas

WORDS = 90  # palabras horneadas (dos imágenes cada una): las de las líneas a la vista y la siguiente
BAKES = 3  # palabras nuevas como mucho por fotograma (sin tirones al cambiar de línea)
M = 0.03  # margen de las capas con paralaje (·lado mayor)
FAR, MID, NEAR, FRONT = 0.28, 0.55, 1.0, 1.3  # profundidad de cada capa


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


# --- capas horneadas ---

def _paper(q, w, h, x0, y0, light):
    """Washi en (x0, y0, w, h) del pintor: pulpa, fibras, motas de corteza y viñeta cálida."""
    q.fillRect(QRectF(x0, y0, w, h), _c(ink.PAPER))
    rnd = random.Random(7)
    for _ in range(16):  # nubes de pulpa más densas o más claras
        c = QPointF(x0 + rnd.uniform(0, w), y0 + rnd.uniform(0, h))
        g = QRadialGradient(c, rnd.uniform(0.15, 0.45) * w)
        dark = rnd.random() < 0.5
        g.setColorAt(0, QColor(222, 212, 195, rnd.randint(22, 40)) if dark else QColor(252, 250, 244, rnd.randint(40, 70)))
        g.setColorAt(1, QColor(243, 238, 228, 0))
        q.setBrush(g)
        q.drawRect(QRectF(x0, y0, w, h))
    q.setBrush(Qt.NoBrush)
    for n in range(300 if light else 1100):  # fibras: casi todas cortas, alguna larga
        x, y = x0 + rnd.uniform(-40, w), y0 + rnd.uniform(0, h)
        ln = rnd.uniform(120, 300) if n % 25 == 0 else rnd.uniform(8, 55)
        a = rnd.uniform(-0.5, 0.5) + (math.pi if rnd.random() < 0.5 else 0)
        path = QPainterPath(QPointF(x, y))
        ex, ey = x + ln * math.cos(a), y + ln * math.sin(a)
        path.quadTo(QPointF((x + ex) / 2 + rnd.uniform(-0.3, 0.3) * ln, (y + ey) / 2 + rnd.uniform(-0.3, 0.3) * ln),
                    QPointF(ex, ey))
        pale = rnd.random() < 0.55
        col = QColor(255, 254, 250, rnd.randint(70, 140)) if pale else QColor(196, 184, 164, rnd.randint(18, 48))
        q.setPen(QPen(col, rnd.uniform(0.5, 1.4), Qt.SolidLine, Qt.RoundCap))
        q.drawPath(path)
    q.setPen(Qt.NoPen)
    for _ in range(260):  # motas de corteza
        q.setBrush(QColor(120, 100, 80, rnd.randint(14, 40)))
        r = rnd.uniform(0.4, 1.3)
        q.drawEllipse(QPointF(x0 + rnd.uniform(0, w), y0 + rnd.uniform(0, h)), r, r * rnd.uniform(0.5, 1.0))
    g = QRadialGradient(x0 + w / 2, y0 + h * 0.45, 0.75 * math.hypot(w, h) / 2)  # viñeta cálida
    g.setColorAt(0, QColor(150, 115, 80, 0))
    g.setColorAt(0.6, QColor(150, 115, 80, 14))
    g.setColorAt(1, QColor(120, 85, 55, 70))
    q.setBrush(g)
    q.drawRect(QRectF(x0, y0, w, h))


def _ridge(rnd, x):
    """Perfil de cordillera sumi-e (0..1): picos agudos y lomas."""
    f1, f2, p1, p2 = rnd
    return (0.62 * (1 - abs(math.sin(math.pi * (x * f1 + p1)))) ** 1.6 + 0.28 * (0.5 + 0.5 * math.sin(2 * math.pi * (x * f2 + p2)))
            + 0.1 * effects.noise(x * 23 + 40 * p1))


def _range(q, w, top, base, amp, alpha, salt, edge=1.4):
    """Una cordillera en aguada: relleno que se pierde en niebla al pie, borde húmedo algo más oscuro."""
    rnd = random.Random(salt)
    shape = (rnd.uniform(1.5, 3.2), rnd.uniform(0.6, 1.4), rnd.random(), rnd.random())
    path = QPainterPath(QPointF(0, base + amp))
    n = 90
    pts = []
    for k in range(n + 1):
        x = w * k / n
        y = base - amp * _ridge(shape, k / n)
        pts.append(QPointF(x, y))
        path.lineTo(x, y)
    path.lineTo(w, base + amp)
    path.closeSubpath()
    g = QLinearGradient(0, top, 0, base + amp * 0.6)
    g.setColorAt(0, _c(ink.INK, alpha))
    g.setColorAt(0.55, _c(ink.INK, alpha * 0.7))
    g.setColorAt(1, _c(ink.INK, 0))
    q.fillPath(path, g)
    edge_path = QPainterPath(pts[0])
    for pt in pts[1:]:
        edge_path.lineTo(pt)
    q.strokePath(edge_path.translated(1.5, 2.5), QPen(_c(ink.INK, alpha * 0.45), 4 * edge, Qt.SolidLine, Qt.RoundCap,
                                                      Qt.RoundJoin))  # cerco húmedo de la aguada
    q.strokePath(edge_path, QPen(_c(ink.INK, alpha * 1.3), edge, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def _mountains(q, w, h, tall, acc):
    """Montañas (lienzo de w × 0,62·h, arriba = 0,38·h). tall: cordillera del estribillo con el sol."""
    if tall:
        sun = QPointF(0.72 * w, -0.06 * h)  # sol rojo pálido detrás de los picos (encima del lienzo normal)
        g = QRadialGradient(sun, 0.075 * h)
        g.setColorAt(0, _c(color.mix(ink.PAPER, acc, 0.55), 200))
        g.setColorAt(0.85, _c(color.mix(ink.PAPER, acc, 0.45), 170))
        g.setColorAt(1, _c(acc, 0))
        q.setBrush(g)
        q.drawEllipse(sun, 0.075 * h, 0.075 * h)
        _range(q, w, -0.12 * h, 0.26 * h, 0.40 * h, 30, 31, 1.8)
        return
    _range(q, w, 0.06 * h, 0.30 * h, 0.22 * h, 18, 11)
    _range(q, w, 0.16 * h, 0.42 * h, 0.20 * h, 28, 12)
    _range(q, w, 0.30 * h, 0.54 * h, 0.16 * h, 42, 13, 2.0)


BRANCH = (0.4, 0.36)  # lienzo de la rama (·ancho, ·alto), arriba a la izquierda


def _branch_tips(bw, bh):
    """Trazos de la rama [(x0, y0, x1, y1, grosor)] y puntas para las flores; deterministas."""
    rnd = random.Random(23)
    strokes, tips = [], []

    def grow(x, y, ang, ln, wd, depth):
        steps = 6
        for k in range(steps):
            ang += rnd.uniform(-0.3, 0.3)
            nx, ny = x + ln / steps * math.cos(ang), y + ln / steps * math.sin(ang)
            if not (nx < 0.93 * bw and 0.05 * bh < ny < 0.9 * bh):  # poda: nada se corta en el borde del lienzo
                break
            strokes.append((x, y, nx, ny, wd))
            if depth < 3 and k > 0 and rnd.random() < 0.55:
                grow(nx, ny, ang + rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.1), ln * 0.42, wd * 0.5, depth + 1)
            x, y, wd = nx, ny, wd * 0.82
            if depth and rnd.random() < 0.5:
                tips.append((x, y))
        tips.append((x, y))

    grow(-0.02 * bw, 0.08 * bh, 0.22, 1.0 * bw, 0.08 * bh, 0)
    grow(-0.02 * bw, 0.40 * bh, -0.3, 0.42 * bw, 0.04 * bh, 1)  # rama baja, más fina
    return strokes, tips


def _branch(q, bw, bh, acc, blossoms):
    strokes, tips = _branch_tips(bw, bh)
    if not blossoms:
        for x0, y0, x1, y1, wd in strokes:  # pincel seco: cerco ancho y claro, núcleo oscuro
            q.setPen(QPen(_c(ink.INK, 70), max(1.2, 1.35 * wd), Qt.SolidLine, Qt.RoundCap))
            q.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        for x0, y0, x1, y1, wd in strokes:
            q.setPen(QPen(_c(ink.INK, 185), max(0.8, 0.8 * wd), Qt.SolidLine, Qt.RoundCap))
            q.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        q.setPen(Qt.NoPen)
        q.setBrush(_c(ink.INK, 200))
        for i, (x, y) in enumerate(tips):  # yemas
            if i % 2 == 0:
                q.drawEllipse(QPointF(x, y), 0.007 * bh, 0.007 * bh)
        return
    q.setPen(Qt.NoPen)
    rnd = random.Random(5)
    petal = _c(acc, 215)
    core = _c(color.mix(acc, ink.INK, 0.55), 230)
    for x, y in tips:  # flor de ciruelo: cinco pétalos redondos del color del acento
        r = rnd.uniform(0.014, 0.024) * bh
        rot = rnd.uniform(0, 2 * math.pi)
        q.setBrush(petal)
        for k in range(5):
            a = rot + k * 2 * math.pi / 5
            q.drawEllipse(QPointF(x + r * math.cos(a), y + r * math.sin(a)), 0.75 * r, 0.75 * r)
        q.setBrush(core)
        q.drawEllipse(QPointF(x, y), 0.32 * r, 0.32 * r)


def _brush(bw, bh, rgb, salt, dpr):
    """Pincelada ancha bajo la línea (3 variantes): cerdas a lo largo de una curva, gruesa al empezar y seca al final."""
    s = 0.5  # a media resolución: es un fondo tenue
    pm, q = _pixmap(bw * s, bh * s, dpr)
    q.scale(s, s)
    rnd = random.Random(salt)
    cy, half = bh / 2, 0.36 * bh
    bend, tilt = rnd.uniform(0.08, 0.2), rnd.uniform(-0.6, 0.2)
    for _ in range(90):
        o = rnd.uniform(-1, 1)
        t_end = 1 - abs(o) ** 2 * rnd.uniform(0.1, 0.5) - rnd.uniform(0, 0.12)  # las de fuera se secan antes
        t0 = rnd.uniform(0, 0.04)
        path = QPainterPath()
        for k in range(25):
            t = t0 + (t_end - t0) * k / 24
            x = bw * (0.02 + 0.96 * t)
            y = cy + bend * bh * math.sin(math.pi * t * 1.1 + tilt) + o * half * (1.1 - 0.5 * t)
            path.lineTo(x, y) if k else path.moveTo(x, y)
        q.setPen(QPen(_c(rgb, rnd.randint(70, 255)), rnd.uniform(1.5, 6), Qt.SolidLine, Qt.RoundCap))
        q.drawPath(path)
    q.end()
    pm.setDevicePixelRatio(dpr * s)
    return pm


def _blot(rx, ry, dpr):
    """Mancha de sumi del drop: interior aguado (la letra se lee encima), cerco oscuro irregular y plumeado."""
    s = 0.5
    pad = 0.25
    pm, q = _pixmap(2 * rx * (1 + pad) * s, 2 * ry * (1 + pad) * s, dpr)
    q.scale(s, s)
    q.translate(rx * (1 + pad), ry * (1 + pad))
    rnd = random.Random(41)
    ph = [rnd.uniform(0, 6.28) for _ in range(4)]

    def rad(a):
        return 1 + 0.07 * math.sin(3 * a + ph[0]) + 0.05 * math.sin(7 * a + ph[1]) + 0.03 * math.sin(13 * a + ph[2])

    def shape(f):
        path = QPainterPath()
        for k in range(121):
            a = k * 2 * math.pi / 120
            pt = QPointF(rx * f * rad(a) * math.cos(a), ry * f * rad(a) * math.sin(a))
            path.lineTo(pt) if k else path.moveTo(pt)
        path.closeSubpath()
        return path

    inner = shape(0.9)
    q.fillPath(inner, _c(ink.INK, 34))  # interior aguado: la letra se lee encima
    for _ in range(260):  # granulado del pigmento
        a, r = rnd.uniform(0, 2 * math.pi), 0.88 * math.sqrt(rnd.random())
        q.setBrush(_c(ink.INK, rnd.randint(8, 26)))
        d = rnd.uniform(0.004, 0.012) * rx
        q.drawEllipse(QPointF(rx * r * rad(a) * math.cos(a), ry * r * rad(a) * math.sin(a)), d, d)
    for f, al in ((1.05, 10), (1.0, 22), (0.985, 34), (0.97, 50), (0.955, 60), (0.94, 46), (0.925, 30)):
        q.fillPath(shape(f).subtracted(inner), _c(ink.INK, al))  # cerco: la tinta se acumula en el borde
    for k in range(70):  # plumeado: la tinta corre por las fibras del papel
        a = rnd.uniform(0, 2 * math.pi)
        r = rad(a) * rnd.uniform(0.97, 1.0)
        ln = rnd.uniform(0.03, 0.12) * rx
        x0, y0 = rx * r * math.cos(a), ry * r * math.sin(a)
        da = a + rnd.uniform(-0.3, 0.3)
        q.setPen(QPen(_c(ink.INK, rnd.randint(60, 150)), rnd.uniform(0.8, 2.4), Qt.SolidLine, Qt.RoundCap))
        q.drawLine(QPointF(x0, y0), QPointF(x0 + ln * math.cos(da), y0 + ln * math.sin(da) * ry / rx))
    q.setPen(Qt.NoPen)
    for k in range(16):  # gotas satélite pegadas al cerco
        a = rnd.uniform(0, 2 * math.pi)
        r = rad(a) * rnd.uniform(1.05, 1.18)
        q.setBrush(_c(ink.INK, rnd.randint(140, 220)))
        d = rnd.uniform(0.008, 0.022) * rx
        q.drawEllipse(QPointF(rx * r * math.cos(a), ry * r * math.sin(a)), d, d)
    q.end()
    pm.setDevicePixelRatio(dpr * s)
    return pm


def _dot(rgb, soft):
    """Sprite 32×32: mota de tinta (desenfocada si soft) o pétalo."""
    pm, q = _pixmap(32, 32, 1)
    g = QRadialGradient(16, 16, 16)
    g.setColorAt(0, _c(rgb, 255))
    g.setColorAt(0.45 if soft else 0.8, _c(rgb, 220 if soft else 255))
    g.setColorAt(1, _c(rgb, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(16, 16), 16, 16)
    q.end()
    return pm


def _petal(rgb):
    pm, q = _pixmap(32, 32, 1)
    q.setBrush(_c(rgb, 230))
    q.drawEllipse(QRectF(4, 9, 24, 14))
    q.setBrush(_c(color.mix(rgb, ink.PAPER, 0.45), 160))
    q.drawEllipse(QRectF(9, 13, 10, 6))
    q.end()
    return pm


def _seal(char, rgb, s, dpr):
    """Sello hanko: cuadrado del color del acento, girado un poco, con la letra y el marco en blanco del papel."""
    side = math.ceil(s * 1.3)
    pm = QPixmap(round(side * dpr), round(side * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.translate(side / 2, side / 2)
    q.rotate(-5)
    sq = QRectF(-s / 2, -s / 2, s, s)
    path = QPainterPath()
    path.addRoundedRect(sq, 0.1 * s, 0.1 * s)
    q.fillPath(path, QColor(*rgb))
    paper = QColor(*ink.PAPER)
    q.setPen(QPen(paper, 0.045 * s))
    q.drawRoundedRect(sq.adjusted(0.1 * s, 0.1 * s, -0.1 * s, -0.1 * s), 0.05 * s, 0.05 * s)
    f = QFont("Georgia")
    f.setBold(True)
    f.setPixelSize(max(6, round(0.5 * s)))
    q.setFont(f)
    q.setPen(paper)
    q.drawText(sq, Qt.AlignCenter, char)
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)  # textura del estampado: tinta que no agarró
    rnd = random.Random(char)
    q.setPen(Qt.NoPen)
    for _ in range(140):
        q.setBrush(QColor(0, 0, 0, rnd.randint(60, 255)))
        r = rnd.uniform(0.004, 0.02) * s
        q.drawEllipse(QPointF(rnd.uniform(-0.5, 0.5) * s, rnd.uniform(-0.5, 0.5) * s), r, r)
    for _ in range(3):  # una veta sin tinta
        y = rnd.uniform(-0.4, 0.4) * s
        q.setPen(QPen(QColor(0, 0, 0, 90), rnd.uniform(0.01, 0.025) * s))
        q.drawLine(QPointF(-0.5 * s, y), QPointF(rnd.uniform(-0.2, 0.5) * s, y + rnd.uniform(-0.05, 0.05) * s))
    q.end()
    return pm


def _scene_bake(st, w, h, avail, acc, light, dpr):
    """Capas de la escena: el papel en el primer fotograma y una capa más en cada uno de los siguientes."""
    key = (w, h, avail, acc, light, dpr)
    if st.get("scene_key") != key:
        st["scene_key"] = key
        for k in ("mtn", "tall", "branch", "bloom", "brush0", "brush1", "brush2", "blot", "mote", "petal"):
            st[k] = None
        m = 0 if light else math.ceil(M * max(w, h))
        st["m"] = m
        pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
        _paper(q, w + 2 * m, h + 2 * m, 0, 0, light)
        q.end()
        st["paper"] = pm
        st["todo"] = ["mtn", "branch", "mote", "brush0", "blot", "tall", "bloom", "petal", "brush1", "brush2"]
        return
    if not st["todo"]:
        return
    k = st["todo"].pop(0)
    bw, bh = BRANCH[0] * w, BRANCH[1] * h
    if k == "mtn" and light:  # Ligera: montañas y rama dentro del papel (una sola imagen, sin paralaje)
        q = QPainter(st["paper"])
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        q.translate(0, 0.38 * h)
        _mountains(q, w, h, False, acc)
        q.end()
    elif k == "branch" and light:
        q = QPainter(st["paper"])
        q.setRenderHint(QPainter.Antialiasing)
        _branch(q, bw, bh, acc, False)
        q.end()
    elif k in ("mtn", "tall"):
        top = 0.38 if k == "mtn" else 0.22
        pm, q = _pixmap(w * (1 + 2 * M), (1 - top) * h, dpr)
        if k == "tall":
            q.translate(0, 0.16 * h)  # lienzo más alto: el sol cabe
        _mountains(q, w * (1 + 2 * M), h, k == "tall", acc)
        q.end()
        st[k] = pm
    elif k in ("branch", "bloom"):
        pm, q = _pixmap(bw, bh, dpr)
        _branch(q, bw, bh, acc, k == "bloom")
        q.end()
        st[k] = pm
    elif k.startswith("brush"):
        st[k] = _brush(0.86 * avail, 0.2 * h, acc, 11 + int(k[-1]) * 17, dpr)
    elif k == "blot":
        st[k] = _blot(0.44 * avail, 0.27 * h, dpr)
    elif k == "mote":
        st[k] = _dot(ink.INK, True)
    elif k == "petal":
        st[k] = _petal(acc)


# --- letra ---

def _font(st, px):
    """Gabriola (caligráfica, en Windows 7+); si falta, Segoe Script y si no, Georgia cursiva."""
    fonts = st.setdefault("fonts", {})
    key = round(px)
    f = fonts.get(key)
    if f is None:
        for fam, italic in (("Gabriola", False), ("Segoe Script", False), ("Georgia", True)):
            f = QFont(fam)
            if fam.lower() in QFontInfo(f).family().lower():
                break
        f.setItalic(italic)
        f.setPixelSize(max(8, key))
        if len(fonts) > 24:
            fonts.pop(next(iter(fonts)))
        fonts[key] = f
    return f


def _word(st, text, px, rgb, dpr, force=False):
    """(tinta, tinta corrida, ox, oy, avance) de la palabra horneada; (ox, oy) = origen de la línea base.

    None si este fotograma ya horneó BAKES palabras (salvo force): se pinta en el siguiente.
    """
    words = st.setdefault("words", {})
    key = (text, round(px), rgb, dpr)
    hit = words.get(key)
    if hit or (not force and st.get("baked", 0) >= BAKES):
        return hit
    st["baked"] = st.get("baked", 0) + 1
    f = _font(st, px)
    path = QPainterPath()
    path.addText(0, 0, f, text)
    r = path.boundingRect()
    m = ink.pad(px)  # grosor del pincel, tildes de mayúscula y tinta corrida
    pm = QPixmap(max(1, math.ceil((r.width() + 2 * m) * dpr)), max(1, math.ceil((r.height() + 2 * m) * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    ox, oy = m - r.x(), m - r.y()
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.translate(ox, oy)
    col = QColor(*rgb)
    q.fillPath(path, col)  # trazo engordado: Gabriola es fina; el pincel carga más tinta
    q.strokePath(path, QPen(col, 0.03 * px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.end()
    # tinta corrida: la palabra a 1/5 y vuelta a su tamaño (desenfoque barato, horneado), dos veces
    small = pm.scaled(max(1, pm.width() // 5), max(1, pm.height() // 5), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    bl = QPixmap(pm.size())
    bl.setDevicePixelRatio(dpr)
    bl.fill(Qt.transparent)
    q = QPainter(bl)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    dst = QRectF(0, 0, pm.width() / dpr, pm.height() / dpr)
    for d in (-0.02 * px, 0.02 * px):
        q.drawPixmap(dst.translated(d, d * 0.6), small, QRectF(small.rect()))
    q.end()
    adv = QFontMetricsF(f).horizontalAdvance(text)
    words[key] = hit = (pm, bl, ox, oy, adv)
    if len(words) > WORDS:
        words.pop(next(iter(words)))
    return hit


def _index(win, st):
    """Líneas con palabras (los huecos no cuentan): (índices del modelo, inicios, finales)."""
    key = id(win.model), len(win.model)
    if st.get("index_key") != key:
        idxs = [i for i, ln in enumerate(win.model) if ln["words"]]
        times = [win.model[i]["t"] for i in idxs]
        ends = []
        for k, i in enumerate(idxs):
            e = win.model[i].get("end") or 0.0
            nxt = times[k + 1] if k + 1 < len(times) else times[k] + 6.0
            ends.append(e if e > times[k] else nxt)
        st["index_key"], st["index"] = key, (idxs, times, ends)
    return st["index"]


def _line(win, st, li, avail, h):
    """Composición de la línea li del modelo, una vez: tamaño, filas sin huérfanas y sitio de cada palabra."""
    lines = st.setdefault("lines", {})
    key = (li, round(avail), h)
    hit = lines.get(key)
    if hit:
        return hit
    line = win.model[li]
    texts = [wd[2] for wd in line["words"]]
    scale = [0.82 if wd[3] else 1.0 for wd in line["words"]]  # coros: más pequeños
    maxw = ink.FIT * avail
    px, shrunk = ink.SIZE * h, False
    for _ in range(14):
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(t) * s for t, s in zip(texts, scale)]
        space = 0.26 * px
        total = sum(widths) + space * (len(widths) - 1)
        if not shrunk and maxw < total <= maxw / 0.92:  # antes de partir, un 8 % más pequeña
            px, shrunk = px * 0.92, True
            continue
        rows = ink.split(widths, space, maxw)
        if rows is not None or px < 0.06 * h:
            break
        px *= 0.9
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)
    lh = ink.LINE_H * px
    top = ink.CENTER_Y * h - len(rows) * lh / 2
    pos = [None] * len(texts)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            pos[i] = (x, top + r * lh + 0.78 * lh)
            x += widths[i] + space
    rgb = ink.voice_ink(line["agent"], tuple(win.rgb)) if win.duet else ink.INK
    width = max(sum(widths[i] for i in row) + space * (len(row) - 1) for row in rows)
    hit = lines[key] = {"texts": texts, "scale": scale, "px": px, "pos": pos, "top": top, "bottom": top + len(rows) * lh,
                        "rgb": rgb, "words": line["words"], "width": width, "short": line["end"] - line["t"] < 1.0}
    if len(lines) > 8:
        lines.pop(next(iter(lines)))
    return hit


def _place(W, x, b, s, k, px):
    """Esquina superior izquierda y escala de una palabra en (x, línea base b), escala s y k extra desde su centro."""
    pm, _, ox, oy, adv = W
    S = s * k
    cx, cy = x + adv * s / 2, b - 0.3 * px * s
    return cx - (cx - x) * k - ox * S, cy + (b - cy) * k - oy * S, S


def _blit(p, pm, x, y, S, a):
    if a <= 0.004:
        return
    dpr = pm.devicePixelRatio()
    p.setOpacity(min(1.0, a))
    p.drawPixmap(QRectF(x, y, pm.width() / dpr * S, pm.height() / dpr * S), pm, QRectF(pm.rect()))


def _write_word(p, st, W, x, y, S, m, wp, bleed_a, light, dpr):
    """La palabra que suena, escrita hasta `wp`: borde húmedo con máscara (Alta) o recorte duro (Ligera)."""
    pm, bl, _, _, _ = W
    pw, ph = pm.width() / dpr, pm.height() / dpr
    if light:
        p.setClipRect(QRectF(x, y, (m + wp * (pw - 2 * m)) * S, ph * S))
        _blit(p, pm, x, y, S, 1.0)
        p.setClipping(False)
        return
    cv = st.get("canvas")  # QImage con alfa: un QPixmap puede no tenerlo y la máscara no recortaría
    if cv is None or cv.width() < pm.width() or cv.height() < pm.height() or cv.devicePixelRatio() != dpr:
        cv = QImage(max(pm.width(), cv.width() if cv else 0), max(pm.height(), cv.height() if cv else 0),
                    QImage.Format_ARGB32_Premultiplied)
        cv.setDevicePixelRatio(dpr)
        st["canvas"] = cv
    cv.fill(Qt.transparent)
    q = QPainter(cv)
    if bleed_a > 0.01:
        q.setOpacity(bleed_a)
        q.drawPixmap(QPointF(0, 0), bl)
        q.setOpacity(1.0)
    q.drawPixmap(QPointF(0, 0), pm)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    feather = 0.28 * ph  # borde húmedo del pincel
    front = m - feather + wp * (pw - 2 * m + feather)
    g = QLinearGradient(front, 0, front + feather, 0)
    g.setColorAt(0, QColor(0, 0, 0, 255))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(QRectF(0, 0, pw, ph), g)
    q.end()
    p.setOpacity(1.0)
    p.drawImage(QRectF(x, y, pw * S, ph * S), cv, QRectF(0, 0, pm.width(), pm.height()))


def _old_line(p, st, L, a, pos, dpr):
    """La línea que se va: toda a la vez, sube un poco y se corre en el agua (tinta corrida) mientras se apaga."""
    if a <= 0.004:
        return
    px = L["px"]
    dy = -ink.exit_drift(a) * px
    for i, (t, wend, text, bg) in enumerate(L["words"]):
        W = _word(st, text, px, L["rgb"], dpr)  # ya horneada: nunca una nueva en el cambio
        if W is None:
            continue
        x, b = L["pos"][i]
        X, Y, S = _place(W, x, b + dy, L["scale"][i], 1.0, px)
        wa = ink.word_alpha(pos - t, max(0.0, wend - t), len(text))
        _blit(p, W[1], X, Y, S, 0.9 * a * (1 - a) * 2)
        _blit(p, W[0], X, Y, S, wa * a)


def _new_line(win, p, st, L, a, age, pos, now, light, dpr, salt):
    """La línea que suena: entrada en ola, guías, anticipación, escritura a pincel, gotas y golpe."""
    if a <= 0.004:
        return
    px, n = L["px"], len(L["words"])
    p.setPen(Qt.NoPen)
    drops, active = [], None
    for i, (t, wend, text, bg) in enumerate(L["words"]):
        tw, dur = pos - t, max(0.0, wend - t)
        W = _word(st, text, px, L["rgb"], dpr, force=tw >= -0.1)
        if W is None:
            continue
        x, b = L["pos"][i]
        e = ink.enter(age, i, n, L["short"])
        rise = (1 - e) * 0.12 * px  # sube un poco al entrar
        k = ink.press(tw, dur)
        X, Y, S = _place(W, x, b + rise, L["scale"][i], k, px)
        wp = ink.write(tw, len(text), dur)
        if wp < 1.0:  # guía de lápiz (aún sin escribir)
            _blit(p, W[0], X, Y, S, ink.word_alpha(min(tw, -1e-6), dur, len(text)) * e * a)
        if tw >= -0.1:
            drops.append((i, x, b, W[4] * L["scale"][i], tw))
        if tw < 0:
            continue
        fresh = 1 - effects.out_cubic((tw - dur) / 0.5)  # la tinta corrida se seca con la palabra
        bleed_a = 0.0 if light else ink.BLEED * ink.bleed(tw) * fresh
        if wp < 1.0:
            p.setOpacity(1.0)
            _write_word(p, st, W, X, Y, S, ink.pad(px), wp, bleed_a * a, light, dpr)
        else:
            if bleed_a > 0.01:
                _blit(p, W[1], X, Y, S, bleed_a * a)
            if tw >= dur and not light:  # seca: un velo de tinta corrida (desenfoque horneado)
                _blit(p, W[1], X, Y, S, 0.22 * a)
            _blit(p, W[0], X, Y, S, ink.word_alpha(tw, dur, len(text)) * a)
        if tw < dur:
            active = (x, b, W[4] * L["scale"][i])
    p.setBrush(_c(L["rgb"]))
    for i, x, b, adv, tw in drops:  # gota de cada palabra: se forma antes (anticipación) y se abre al sonar
        (u, dy, r), sats = ink.splash_shape(ink.seed(salt, i))
        rk, al = ink.splash(tw)
        if al <= 0.01 or rk <= 0.01:
            continue
        cx, cy = x + u * adv, b + dy * px
        p.setOpacity(al * a)
        p.drawEllipse(QPointF(cx, cy), r * px * rk, r * px * rk * 0.92)
        fly = effects.out_quint((tw - 0.02) / 0.35) if tw > 0 else 0.0
        if fly > 0.02:
            for dx, dy2, r2 in sats:
                p.drawEllipse(QPointF(cx + dx * px * fly, cy + dy2 * px * fly), r2 * px * fly, r2 * px * fly)
    if active is not None:  # golpe: motas que saltan de la palabra que suena
        x, b, adv = active
        for u, side, d, r, al in ink.spray(now - win.beat_t, int(win.beat_t * 7) % 997):
            cy = b - 0.72 * px - d * px if side < 0 else b + 0.18 * px + d * px
            p.setOpacity(al * a)
            p.drawEllipse(QPointF(x + u * adv + (u - 0.5) * d * px, cy), r * px, r * px)


def _prebake(st, L, dpr):
    for t, wend, text, bg in L["words"]:
        if st.get("baked", 0) >= BAKES:
            return
        _word(st, text, L["px"], L["rgb"], dpr)


def _layer(p, pm, x, y, zoom=1.0):
    """Capa horneada con su esquina en (x, y); con zoom desde el centro de la pantalla si hace falta."""
    if pm is None:
        return
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr, pm.height() / dpr
    if zoom == 1.0:
        p.drawPixmap(QPointF(round(x), round(y)), pm)
    else:
        p.drawPixmap(QRectF(x - (zoom - 1) * w / 2, y - (zoom - 1) * h / 2, w * zoom, h * zoom), pm, QRectF(pm.rect()))


def _solo(win, st, p, s, w, h, avail, light, acc):
    """Sin letra: la carátula como pintura en rollo colgante y un trazo de pincel que engorda con la música."""
    side = min(0.36 * h, 0.28 * avail)
    pm = s.cover(side)
    cx, cy, k = 0.80 * avail, 0.36 * h, 1 + 0.02 * s.beat
    b, top = 0.06 * side, 0.16 * side
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setOpacity(s.level)
    seda = QRectF(cx - side / 2 - b, cy - side / 2 - top, side + 2 * b, side + 2 * top)
    p.setPen(QPen(_c(ink.INK, 150), max(1.0, 0.002 * h)))
    nail = QPointF(cx, seda.top() - 0.20 * side)
    p.drawLine(nail, QPointF(seda.left() + b, seda.top()))
    p.drawLine(nail, QPointF(seda.right() - b, seda.top()))
    p.fillRect(seda.translated(6, 8), QColor(60, 45, 30, 40))
    p.fillRect(seda, QColor(226, 214, 190))
    p.setPen(Qt.NoPen)
    p.setBrush(_c(ink.INK))
    for y in (seda.top(), seda.bottom()):  # varillas
        p.drawRoundedRect(QRectF(seda.left() - b, y - 0.025 * side, seda.width() + 2 * b, 0.05 * side), 4, 4)
    p.drawPixmap(QRectF(cx - k * side / 2, cy - k * side / 2, k * side, k * side), pm, QRectF(pm.rect()))
    # el trazo: un solo cuerpo cuyo grosor sigue la energía por tramos
    n = 14 if light else 28
    x0, x1, y0 = 0.10 * avail, 0.82 * avail, 0.80 * h
    pts = []
    for i, lv in enumerate(s.levels(n)):
        f = i / (n - 1)
        taper = min(1.0, 0.25 + 6 * f) * (1 - 0.75 * f ** 3)  # entra cargado y se va secando
        pts.append((x0 + f * (x1 - x0), y0 - 0.02 * h * math.sin(f * 4.2), (0.004 + 0.05 * lv) * h * taper))
    path = QPainterPath(QPointF(pts[0][0], pts[0][1]))
    for x, y, t in pts:
        path.lineTo(x, y - t)
    for x, y, t in reversed(pts):
        path.lineTo(x, y + 0.45 * t)
    path.closeSubpath()
    p.setBrush(_c(ink.INK))
    p.setPen(QPen(_c(ink.INK, 70), 0.008 * h, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setOpacity(0.8 * s.level)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    if s.beat > 0.02:  # gota que cae del final del trazo
        x, y, _ = pts[-3]
        p.setBrush(_c(color.mix(acc, ink.INK, 0.3)))
        p.setOpacity(s.level * s.beat)
        p.drawEllipse(QPointF(x, y + (0.03 + 0.05 * (1 - s.beat)) * h), 0.008 * h, 0.012 * h)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "ink")
    st["baked"] = 0
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    rgb = tuple(win.rgb)
    acc = ink.tone(rgb)
    _scene_bake(st, w, h, avail, acc, light, dpr)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    dpos = pos - st.get("ppos", pos)
    st["ppos"] = pos
    v = (0.6 + 0.9 * A.energy + 0.5 * A.chorus) * (1 - 0.7 * A.outro)
    st["phase"] = tunnel.advance(st.get("phase", 0.0), dpos if dpos < 0.1 else 0.0, v)
    ddt = now - win.drop_t
    gath = ink.gather(ddt)
    shade = ink.scene_light(A.lift, A.outro)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)

    # lejos y medio
    m = st["m"]
    if light:
        cam = (0.0, 0.0)
        p.drawPixmap(0, 0, st["paper"])
        if A.chorus > 0.01 and st["tall"] is not None:
            p.setOpacity(A.chorus * shade)
            _layer(p, st["tall"], -M * w, 0.22 * h)
        if A.chorus > 0.01 and st["bloom"] is not None:
            p.setOpacity(A.chorus * (1 - A.outro))
            _layer(p, st["bloom"], 0, 0)
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        cam = (dx * w, dy * w)
        p.setOpacity(1.0)
        _layer(p, st["paper"], -m + FAR * cam[0], -m + FAR * cam[1])
        z = min(1.04, zoom) * (1 - 0.015 * gath)
        mx, my = MID * cam[0], MID * cam[1]
        if st["tall"] is not None and A.chorus > 0.01:  # estribillo: cordillera alta y sol detrás
            p.setOpacity(A.chorus * shade)
            _layer(p, st["tall"], -M * w + 0.8 * mx, 0.22 * h + 0.8 * my, z)
        if st["mtn"] is not None:
            p.setOpacity(shade)
            _layer(p, st["mtn"], -M * w + mx, 0.38 * h + my, z)
        if st["branch"] is not None:
            p.setOpacity(0.85 * (1 - 0.8 * A.outro))
            _layer(p, st["branch"], mx, my)
        if st["bloom"] is not None and A.chorus > 0.01:
            p.setOpacity(A.chorus * (1 - A.outro))
            _layer(p, st["bloom"], mx, my)
    p.setOpacity(1.0)
    if gath > 0.01:  # recogida del drop: la escena pierde algo de luz
        p.fillRect(QRectF(0, 0, w, h), QColor(60, 45, 30, round(255 * 0.10 * gath)))

    nx, ny = NEAR * cam[0], NEAR * cam[1]
    cx, cy = avail / 2 + nx, ink.CENTER_Y * h + ny
    # cerca: el drop (gota, mancha que florece y salpicaduras), detrás de la letra
    fall = ink.drop_fall(ddt)
    if fall is not None:
        p.setPen(Qt.NoPen)
        p.setBrush(_c(ink.INK))
        p.setOpacity(0.9)
        sc = h / 720
        p.drawEllipse(QPointF(cx, -0.05 * h + (ink.CENTER_Y * h + 0.05 * h) * fall + ny), 3 * sc, 12 * sc)
    bl = ink.blot(ddt)
    if bl is not None and st["blot"] is not None:
        s, ba = bl
        vistas.blit(p, st["blot"], cx, cy, s, ba / 0.55)
    sp = ink.splatter(ddt, 6 if light else 12)
    if sp:
        p.setPen(Qt.NoPen)
        p.setBrush(_c(ink.INK))
        rx, ry, u = 0.44 * avail * 1.1, 0.27 * h * 1.1, h / 720
        for ang, d, r, a in sp:
            ca, sa = math.cos(ang), math.sin(ang)
            p.setOpacity(a)
            p.drawEllipse(QPointF(cx + ca * rx * d, cy + sa * ry * d), 7 * r * u, 7 * r * u)
            p.drawEllipse(QPointF(cx + ca * rx * d * 0.86, cy + sa * ry * d * 0.86), 3 * r * u, 3 * r * u)
    p.setOpacity(1.0)

    if vistas.status(win, p, ink.INK):
        _seal_draw(win, st, p, w, h, avail, acc, -1.0, dpr)
        return
    idxs, times, ends = _index(win, st)
    o, a_old, n, a_new, show = ink.cross(times, ends, pos)
    fade = arc.seek_fade(st, pos)
    if fade < 1.0:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * fade
    age, line_age = pos - show, (pos - times[n] if n >= 0 else 0.0)

    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, w, h, avail, light, acc)
    p.save()
    if s:  # el texto se arrima a la izquierda del rollo
        k = 1 - 0.34 * s.level
        p.translate(0, ink.CENTER_Y * h * (1 - k))
        p.scale(k, k)

    Lo = _line(win, st, idxs[o], avail, h) if o >= 0 and a_old > 0.004 else None
    Ln = _line(win, st, idxs[n], avail, h) if n >= 0 else None
    ink_k = 1 - 0.8 * A.outro
    for L, k, a, sweep in ((Lo, o, a_old, 1.0), (Ln, n, a_new, ink.brush(age))):  # pincelada bajo cada línea
        if L is None or a <= 0.004:
            continue
        pm = st.get(f"brush{idxs[k] % 3}") or st.get("brush0")
        if pm is None:
            continue
        bw = min(0.86 * avail, L["width"] + 0.12 * avail)
        bh = max(0.2 * h, (L["bottom"] - L["top"]) * 1.05)
        x0, y0 = (avail - bw) / 2 + nx, (L["top"] + L["bottom"]) / 2 - bh / 2 + 0.06 * L["px"] + ny
        p.save()
        p.setClipRect(QRectF(x0, y0 - bh, sweep * bw, 3 * bh))
        p.setOpacity(a * (0.10 + 0.07 * A.chorus + 0.05 * A.drop) * ink_k)
        p.drawPixmap(QRectF(x0, y0, bw, bh), pm, QRectF(pm.rect()))
        p.restore()

    if Lo is not None:
        _old_line(p, st, Lo, a_old, pos, dpr)
    if Ln is not None:
        _new_line(win, p, st, Ln, a_new, age, pos, now, light, dpr, ink.seed((win.snap or {}).get("title", ""), idxs[n]))
    p.restore()
    if n >= 0 and n + 1 < len(times):
        _prebake(st, _line(win, st, idxs[n + 1], avail, h), dpr)

    # delante: motas de tinta desenfocadas y, en el estribillo, pétalos del ciruelo
    sprite = st.get("mote")
    if sprite is not None:
        cnt = round((ink.MOTES_LIGHT if light else ink.MOTES) * (1 - 0.7 * A.outro))
        fx, fy = FRONT * cam[0], FRONT * cam[1]
        for x, y, r, _ in ink.motes(st["phase"], cnt):
            s = (0.014 + 0.016 * r) * h
            p.setOpacity(0.3 * (0.6 + 0.4 * r) * ink_k)
            p.drawPixmap(QRectF(x * w + fx - s, y * h + fy - s, 2 * s, 2 * s), sprite, QRectF(0, 0, 32, 32))
        petal = st.get("petal")
        if petal is not None and A.chorus > 0.01:
            for x, y, r, rot in ink.motes(st["phase"] * 1.6, ink.PETALS_LIGHT if light else ink.PETALS, 9):
                s = (0.012 + 0.01 * r) * h
                sx = s * max(0.25, abs(math.cos(rot)))  # vuelta del pétalo al caer
                p.setOpacity(0.75 * A.chorus * ink_k)
                p.drawPixmap(QRectF(x * w + fx - sx, y * h + fy - s, 2 * sx, 2 * s), petal, QRectF(0, 0, 32, 32))

    stamp_age = line_age if n >= 0 and line_age >= 0 and a_new > 0.5 else -1.0
    rs = ink.restamp(ddt)
    _seal_draw(win, st, p, w, h, avail, acc, rs if rs >= 0 else stamp_age, dpr)


def _seal_draw(win, st, p, w, h, avail, acc, age, dpr):
    """Sello del artista abajo a la derecha (sobre el dock): se estampa al empezar cada línea y en el drop."""
    s = ink.SEAL * h
    char = ink.seal_char((win.snap or {}).get("artist", ""))
    key = (char, acc, round(s), dpr)
    if st.get("seal_key") != key:
        st["seal_key"], st["seal"] = key, _seal(char, ink.seal_rgb(tuple(win.rgb)), s, dpr)
    sc, sa = ink.stamp(age)
    vistas.blit(p, st["seal"], avail - 0.06 * w - s / 2, h * 0.88 - 0.035 * h - s / 2, sc, 0.92 * sa)
    p.setOpacity(1.0)

"""Bordado (pintura): taller de bordado por capas y letra cosida a satén.

Capas (paralaje con arc.camera): vaquero con pespunte (lejos, zoom), bastidor con su tela (medio), tijeras, carrete y
dedal (cerca), pelusas que flotan (delante). Luz de flexo que se desliza, hilos sueltos que se mecen, ramos de hojas
que crecen en las esquinas y, en el estribillo, 10 flores bordadas que brotan en el anillo exterior del bastidor.
Letra: pendientes en tiza blanca discontinua, la que suena en hilo del acento con relieve (la aguja la cose letra a
letra), cantadas en hilo blanco; la línea vieja se descose de derecha a izquierda (cruce común de arc.py).
Drop (momento firma): la aguja se clava arriba, un pespunte dorado recorre el óvalo y el hilo tira del bastidor.
Ligera: un solo fondo quieto, sin flexo, hilos sueltos, pelusas ni muelle del bastidor; misma letra y mismo drop.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient, QTransform)

from . import arc, color, cubes, kinetic, lyrics, stitch, vinyl, vistas

WHITE, BLACK = (255, 255, 255), (0, 0, 0)
WOOD = (176, 122, 70)
HPAD = 0.16  # margen lateral de cada palabra (·cuerpo)
BAKES = 3  # horneados de palabra como mucho por fotograma al prehornear
RING_OUT = 34  # el pespunte dorado va por fuera del aro (·alto/720)
# flores del estribillo: ángulo en el anillo exterior (grados, 0 = derecha, 90 = abajo), tamaño y variante
FLOWER_AT = ((-150, 1.0, 0), (-28, 0.8, 1), (-172, 0.7, 2), (8, 1.05, 0), (160, 0.85, 1), (32, 0.7, 2),
             (140, 1.0, 0), (55, 0.9, 1), (118, 0.65, 2), (-6, 0.6, 1))


def _c(rgb, a=255):
    return QColor(*rgb, a)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(Qt.NoBrush)
    return pm, q


def _pen(q, rgb, width, a=255):
    q.setPen(QPen(_c(rgb, a), width, Qt.SolidLine, Qt.RoundCap))


def _thread(q, a, b, rgb, width):
    """Una puntada con volumen: sombra, hebra y brillo."""
    d = QPointF(width * 0.35, width * 0.55)
    _pen(q, BLACK, width, 90)
    q.drawLine(a + d, b + d)
    _pen(q, rgb, width)
    q.drawLine(a, b)
    _pen(q, color.mix(rgb, WHITE, 0.55), width * 0.3, 200)
    q.drawLine(a + (b - a) * 0.2 - d * 0.3, a + (b - a) * 0.75 - d * 0.3)


def _running(q, path, rgb, width, dash, upto=1.0, gap=1.55):
    """Pespunte: puntadas a lo largo de un camino (gap 1,55 = hilván suelto; ~1,15 = pespunte cerrado)."""
    length = path.length()
    s = 0.0
    while s + dash <= length * upto:
        _thread(q, path.pointAtPercent(path.percentAtLength(s)),
                path.pointAtPercent(path.percentAtLength(s + dash)), rgb, width)
        s += dash * gap


# --- motivos ---

def _petal(q, c, ang, ln, wd, rgb, width):
    """Pétalo (u hoja) de satén: hebras en abanico desde la base."""
    ux, uy = math.cos(ang), math.sin(ang)
    n = max(5, round(2 * wd / (width * 0.8)))
    for k in range(n):
        u = k / (n - 1) * 2 - 1
        tip = ln * (1 - 0.42 * u * u)
        a = QPointF(c.x() + ux * ln * 0.12 - uy * u * wd * 0.25, c.y() + uy * ln * 0.12 + ux * u * wd * 0.25)
        b = QPointF(c.x() + ux * tip - uy * u * wd, c.y() + uy * tip + ux * u * wd)
        _thread(q, a, b, color.mix(rgb, WHITE if u < 0 else BLACK, 0.18 * abs(u) + (0.07 if k % 2 else 0)), width)


def _flower(q, c, r, rgb, heart, width, upto=1.0, petals=6, turn=0.3):
    for k in range(round(petals * upto)):
        _petal(q, c, turn + 2 * math.pi * k / petals, r, r * 0.34, rgb, width)
    if upto > 0.5:  # nudos franceses
        for k in range(7):
            a = 2 * math.pi * k / 6
            d = r * 0.17 if k < 6 else 0
            o = QPointF(c.x() + d * math.cos(a), c.y() + d * math.sin(a))
            _thread(q, o, o + QPointF(0.5, 0.5), heart, width * 2)


def _star(q, c, r, rgb, width):
    """Estrella de ocho puntadas largas y cortas."""
    for k in range(8):
        a = math.pi * k / 4
        ln = r if k % 2 == 0 else r * 0.55
        _thread(q, c + QPointF(math.cos(a), math.sin(a)) * r * 0.12, c + QPointF(math.cos(a), math.sin(a)) * ln,
                rgb, width)


def _sprig(size, k, g, T, dpr):
    """Ramo de hojas de la esquina k (0 arriba izq., 1 arriba der., 2 abajo izq., 3 abajo der.) crecido hasta g.

    Solo tallos, hojas y estrellitas: las flores son del estribillo (no recargar la estrofa).
    """
    pm, q = _pixmap(size, size, dpr)
    s = size
    q.translate(s / 2, s / 2)
    q.scale(-1 if k % 2 else 1, -1 if k >= 2 else 1)
    q.translate(-s / 2, -s / 2)
    w = max(1.5, s * 0.012)

    def stem(p0, c1, c2, p1, frm, to):
        path = QPainterPath(QPointF(*p0) * s)
        path.cubicTo(QPointF(*c1) * s, QPointF(*c2) * s, QPointF(*p1) * s)
        t = max(0.0, min(1.0, (g - frm) / (to - frm)))
        if t > 0:
            _running(q, path, T["leaf"], w * 1.5, w * 4, t)
        return path

    main = stem((0.04, 0.05), (0.42, 0.04), (0.62, 0.22), (0.84, 0.17), 0.0, 0.75)
    low = stem((0.04, 0.05), (0.06, 0.40), (0.26, 0.55), (0.19, 0.82), 0.1, 0.9)
    for path, at, side in ((main, 0.3, 1), (main, 0.55, -1), (main, 0.8, 1), (low, 0.35, -1), (low, 0.6, 1),
                           (low, 0.85, -1)):
        if g >= 0.25 + 0.7 * at:
            c = path.pointAtPercent(at)
            ang = -math.radians(path.angleAtPercent(at)) + side * 0.95
            _petal(q, c, ang, s * 0.135, s * 0.043, T["leaf"], w)
            _thread(q, c, c + QPointF(math.cos(ang), math.sin(ang)) * s * 0.09, color.mix(T["leaf"], WHITE, 0.5), w * 0.7)
    for x, y, r, frm in ((0.30, 0.26, 0.05, 0.55), (0.52, 0.34, 0.04, 0.7), (0.24, 0.50, 0.035, 0.85)):
        if g >= frm:
            _star(q, QPointF(x, y) * s, s * r, T["done"] if frm > 0.6 else T["hot"], w)
    q.end()
    return pm


def _flower_pm(h, T, kind, dpr):
    """Flor bordada del estribillo con dos hojas detrás: 0 acento, 1 segunda voz, 2 crema pequeña."""
    s = 0.15 * h
    pm, q = _pixmap(s, s, dpr)
    c = QPointF(s / 2, s / 2)
    w = max(1.3, h * 0.0038)
    for ang in (2.3, 0.6):
        _petal(q, c, ang, s * 0.47, s * 0.12, T["leaf"], w)
    rgb, heart, petals = ((T["flower"], stitch.CREAM, 6), (T["second"], T["done"], 5), (T["done"], T["hot"], 7))[kind]
    _flower(q, c, s * (0.36 if kind < 2 else 0.30), rgb, heart, w, petals=petals, turn=0.3 + kind)
    q.end()
    return pm


# --- fondo ---

def _weave(T_rgb, dpr, twill):
    """Azulejo de tela: trama y urdimbre; `twill` = sarga en diagonal (vaquero)."""
    n = 48
    pm, q = _pixmap(n, n, dpr)
    q.setRenderHint(QPainter.Antialiasing, False)
    q.fillRect(0, 0, n, n, _c(T_rgb))
    rnd = random.Random(5)
    for y in range(0, n, 3):
        for x in range(0, n, 3):
            up = ((x + y) // 3) % 4 < 2 if twill else ((x + y) // 3) % 2 == 0
            tone = color.mix(T_rgb, WHITE if up else BLACK, (0.06 if up else 0.13) + 0.07 * rnd.random())
            q.fillRect(x, y, 2 if up else 3, 3 if up else 2, _c(tone))
    q.end()
    return pm


def _scene(w, h, avail, T, light, dpr, part="all", mg=0):
    """part: "all" (Ligera), "far" (vaquero y pespunte del borde) o "mid" (bastidor). mg: margen para la cámara."""
    pm, q = _pixmap(w + 2 * mg, h + 2 * mg, dpr)
    q.translate(mg, mg)
    cx, cy, rx, ry = avail / 2, stitch.CY * h, stitch.RX * avail, stitch.RY * h
    u = h / 720
    if part != "mid":
        q.drawTiledPixmap(QRectF(-mg, -mg, w + 2 * mg, h + 2 * mg), _weave(T["out"], dpr, True))
        # costuras del vaquero: doble pespunte en mostaza apagada y en crema
        for inset, rgb in ((0.022, color.mix(stitch.GOLD, T["out"], 0.45)), (0.040, color.mix(T["done"], T["out"], 0.5))):
            m = inset * h
            path = QPainterPath()
            path.addRoundedRect(QRectF(m, m, avail - 2 * m, h - 2 * m), m, m)
            _running(q, path, rgb, 2.4 * u, 12 * u)
        g = QRadialGradient(cx, cy, 0.78 * max(avail, h))  # viñeta horneada: el centro del taller más claro
        g.setColorAt(0.35, _c(BLACK, 0))
        g.setColorAt(1, _c(BLACK, 150))
        q.fillRect(QRectF(-mg, -mg, w + 2 * mg, h + 2 * mg), g)
    if part == "far":
        q.end()
        return pm
    hoop = _oval(cx, cy, rx, ry)
    # sombra del bastidor (dos pasadas: penumbra y contacto)
    q.setPen(Qt.NoPen)
    q.setBrush(_c(BLACK, 50))
    q.drawEllipse(QPointF(cx + 6 * u, cy + 20 * u), rx + 34 * u, ry + 30 * u)
    q.setBrush(_c(BLACK, 90))
    q.drawEllipse(QPointF(cx + 3 * u, cy + 10 * u), rx + 16 * u, ry + 14 * u)
    q.save()
    q.setClipPath(hoop)
    q.drawTiledPixmap(QRectF(cx - rx, cy - ry, 2 * rx, 2 * ry), _weave(T["cloth"], dpr, False))
    q.translate(cx, cy)
    q.scale(rx / ry, 1)
    g = QRadialGradient(0, -ry * 0.25, ry * 1.2)  # luz cenital y sombra interior junto al aro (tela tensa)
    g.setColorAt(0, _c(WHITE, 30))
    g.setColorAt(0.55, _c(BLACK, 0))
    g.setColorAt(0.86, _c(BLACK, 60))
    g.setColorAt(1, _c(BLACK, 150))
    q.fillRect(QRectF(-ry, -ry, 2 * ry, 2 * ry), g)
    q.restore()
    # aros de madera con canto iluminado arriba
    q.setBrush(Qt.NoBrush)
    for width, rgb, off, a in ((22, color.mix(WOOD, BLACK, 0.55), 2.5, 255), (18, WOOD, 0, 255),
                               (2, color.mix(WOOD, BLACK, 0.45), 3, 180)):
        _pen(q, rgb, width * u, a)
        q.drawEllipse(QPointF(cx, cy + off * u), rx + 8 * u, ry + 8 * u)
    rnd = random.Random(3)
    for _ in range(30 if light else 80):  # vetas
        _pen(q, color.mix(WOOD, BLACK if rnd.random() < 0.6 else WHITE, 0.3), 1.0 * u, 150)
        d = rnd.uniform(2, 15) * u
        q.drawArc(QRectF(cx - rx - d, cy - ry - d, 2 * (rx + d), 2 * (ry + d)), rnd.randrange(5760), rnd.randint(80, 320))
    _pen(q, color.mix(WOOD, WHITE, 0.5), 3 * u, 210)  # brillo del barniz en lo alto
    q.drawArc(QRectF(cx - rx - 10 * u, cy - ry - 13 * u, 2 * (rx + 10 * u), 2 * (ry + 10 * u)), 25 * 16, 130 * 16)
    _running(q, _oval(cx, cy, rx - 14 * u, ry - 14 * u), color.mix(T["done"], T["cloth"], 0.55), 2.0 * u, 11 * u)
    # tornillo del bastidor
    top = cy - ry - 8 * u
    metal = (196, 190, 178)
    for dx in (-24, 8):
        q.setPen(Qt.NoPen)
        q.setBrush(_c(color.mix(WOOD, BLACK, 0.25)))
        q.drawRoundedRect(QRectF(cx + dx * u, top - 19 * u, 16 * u, 28 * u), 4 * u, 4 * u)
    _pen(q, color.mix(metal, BLACK, 0.3), 7 * u)
    q.drawLine(QPointF(cx - 30 * u, top - 10 * u), QPointF(cx + 34 * u, top - 10 * u))
    _pen(q, metal, 4 * u)
    q.drawLine(QPointF(cx - 30 * u, top - 11 * u), QPointF(cx + 34 * u, top - 11 * u))
    _pen(q, metal, 14 * u)
    q.drawPoint(QPointF(cx + 37 * u, top - 10 * u))
    if part == "all":
        _tools(q, w, h, avail, T)
    q.end()
    return pm


def _tools(q, w, h, avail, T):
    """Tijeras, carrete y dedal asomando por el borde de abajo, con su sombra (coordenadas de pantalla)."""
    u = h / 720
    metal, dark = (200, 196, 188), (70, 66, 62)
    q.setPen(Qt.NoPen)
    # tijeras abiertas, abajo a la izquierda
    q.save()
    q.translate(0.2 * avail, 0.93 * h)
    q.rotate(-8)
    for sh in (1, 0):
        off = QPointF(6 * u, 10 * u) * sh
        q.setBrush(_c(BLACK, 90) if sh else _c(metal))
        for ang in (-11, 11):
            q.save()
            q.rotate(ang)
            q.drawPolygon(QPolygonF([QPointF(0, -4 * u) + off, QPointF(150 * u, -1 * u) + off,
                                     QPointF(150 * u, 1 * u) + off, QPointF(0, 4 * u) + off]))
            if not sh:  # filo con brillo
                q.setBrush(_c(WHITE, 150))
                q.drawPolygon(QPolygonF([QPointF(20 * u, -2.6 * u), QPointF(140 * u, -1 * u), QPointF(20 * u, -1.2 * u)]))
                q.setBrush(_c(metal))
            q.restore()
        handle = _c(BLACK, 90) if sh else _c(color.mix(T["hot"], BLACK, 0.2))
        for ang in (152, 208):  # asas: caña y ojo
            c = QPointF(44 * u * math.cos(math.radians(ang)), 44 * u * math.sin(math.radians(ang))) + off
            q.setPen(QPen(handle, 8 * u, Qt.SolidLine, Qt.RoundCap))
            q.drawLine(off, c)
            q.setPen(QPen(handle, 7 * u))
            q.setBrush(Qt.NoBrush)
            q.drawEllipse(c + QPointF(-10 * u, 0), 16 * u, 11 * u)
            q.setPen(Qt.NoPen)
        if not sh:
            q.setBrush(_c(dark))
            q.drawEllipse(QPointF(0, 0), 5 * u, 5 * u)
    q.restore()
    # carrete de hilo, abajo a la derecha
    x, y = 0.82 * avail, 0.915 * h
    q.setBrush(_c(BLACK, 90))
    q.drawRoundedRect(QRectF(x - 34 * u + 8 * u, y - 30 * u + 10 * u, 68 * u, 80 * u), 8 * u, 8 * u)
    q.setBrush(_c(color.mix(WOOD, WHITE, 0.15)))
    for yy in (y - 30 * u, y + 34 * u):
        q.drawRoundedRect(QRectF(x - 38 * u, yy, 76 * u, 14 * u), 5 * u, 5 * u)
    g = QLinearGradient(x - 30 * u, 0, x + 30 * u, 0)
    g.setColorAt(0, _c(color.mix(T["hot"], BLACK, 0.35)))
    g.setColorAt(0.4, _c(color.mix(T["hot"], WHITE, 0.2)))
    g.setColorAt(1, _c(color.mix(T["hot"], BLACK, 0.45)))
    q.setBrush(g)
    q.drawRect(QRectF(x - 30 * u, y - 18 * u, 60 * u, 54 * u))
    _pen(q, color.mix(T["hot"], BLACK, 0.4), 1.0 * u, 120)
    for k in range(14):
        yy = y - 16 * u + k * 3.8 * u
        q.drawLine(QPointF(x - 30 * u, yy), QPointF(x + 30 * u, yy + 2 * u))
    q.setPen(Qt.NoPen)
    # dedal
    x, y = 0.9 * avail, 0.95 * h
    q.setBrush(_c(BLACK, 80))
    q.drawRoundedRect(QRectF(x - 18 * u + 6 * u, y - 26 * u + 8 * u, 36 * u, 40 * u), 14 * u, 14 * u)
    g = QLinearGradient(x - 18 * u, 0, x + 18 * u, 0)
    g.setColorAt(0, _c(color.mix(metal, BLACK, 0.4)))
    g.setColorAt(0.35, _c(WHITE))
    g.setColorAt(1, _c(color.mix(metal, BLACK, 0.5)))
    q.setBrush(g)
    q.drawRoundedRect(QRectF(x - 18 * u, y - 26 * u, 36 * u, 40 * u), 14 * u, 14 * u)
    q.setBrush(_c(dark, 120))
    for k in range(12):
        q.drawEllipse(QPointF(x - 12 * u + (k % 4) * 8 * u, y - 18 * u + (k // 4) * 8 * u), 1.6 * u, 1.6 * u)


def _near(w, h, avail, T, dpr, mg):
    pm, q = _pixmap(w + 2 * mg, h + 2 * mg, dpr)
    q.translate(mg, mg)
    _tools(q, w, h, avail, T)
    q.end()
    return pm


def _glow_pm(s, rgb, a0, dpr):
    """Mancha de luz radial horneada a su tamaño (sin escalar al pintarla)."""
    pm, q = _pixmap(s, s, dpr)
    g = QRadialGradient(s / 2, s / 2, s / 2)
    g.setColorAt(0, _c(rgb, a0))
    g.setColorAt(0.45, _c(rgb, a0 // 2))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, s, s), g)
    q.end()
    return pm


def _shade_pm(w, h, dpr):
    """Viñeta del final (bordes oscuros)."""
    pm, q = _pixmap(w, h, dpr)
    g = QRadialGradient(w / 2, h / 2, 0.75 * max(w, h))
    g.setColorAt(0.45, _c(BLACK, 0))
    g.setColorAt(1, _c(BLACK, 230))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.end()
    return pm


def _lint_pm(h, T, dpr):
    """Pelusas de hilo del primer plano (3 formas)."""
    out = []
    s = 0.07 * h
    for k, rgb in enumerate((T["done"], T["hot"], T["second"])):
        pm, q = _pixmap(s, s, dpr)
        path = QPainterPath(QPointF(0.15 * s, 0.6 * s))
        path.cubicTo(QPointF(0.35 * s, (0.2 + 0.1 * k) * s), QPointF(0.6 * s, 0.85 * s), QPointF(0.85 * s, 0.4 * s))
        _pen(q, rgb, max(1.2, 0.0028 * h), 170)
        q.drawPath(path)
        q.end()
        out.append(pm)
    return out


def _oval(cx, cy, rx, ry):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def _needle(h, dpr):
    """Aguja en diagonal: punta en el centro del pixmap, ojo arriba a la derecha. (pixmap, ojo relativo)."""
    ln = 0.16 * h
    s = 2.2 * ln
    pm, q = _pixmap(s, s, dpr)
    tip = QPointF(s / 2, s / 2)
    d = QPointF(0.55, -0.835)
    n = QPointF(-d.y(), d.x()) * (0.022 * ln)
    body = QPainterPath(tip)
    body.quadTo(tip + d * ln * 0.3 + n * 1.3, tip + d * ln + n)
    body.quadTo(tip + d * ln * 1.08, tip + d * ln - n)
    body.quadTo(tip + d * ln * 0.3 - n * 1.3, tip)
    q.setBrush(_c(BLACK, 80))
    q.drawPath(body.translated(ln * 0.05, ln * 0.08))
    g = QLinearGradient(tip - n * 2, tip + n * 2)  # acero: canto oscuro, filo de luz
    g.setColorAt(0, _c((150, 158, 172)))
    g.setColorAt(0.45, _c((236, 240, 246)))
    g.setColorAt(1, _c((120, 126, 140)))
    q.setBrush(g)
    q.drawPath(body)
    _pen(q, (45, 50, 62), max(1.0, ln * 0.017))
    q.drawLine(tip + d * ln * 0.86, tip + d * ln * 0.96)
    q.end()
    return pm, d * ln * 0.91


def _ring_pms(w, h, avail, T, dpr):
    """Pespunte dorado alrededor del bastidor (puntadas) y su halo horneado aparte (sin blur por fotograma)."""
    u = h / 720
    cx, cy = avail / 2, stitch.CY * h
    rx, ry = stitch.RX * avail + RING_OUT * u, stitch.RY * h + RING_OUT * u
    path = _oval(cx, cy, rx, ry)
    pm, q = _pixmap(w, h, dpr)
    _running(q, path, stitch.GOLD, 4.2 * u, 12 * u, gap=1.2)
    q.end()
    glow, q = _pixmap(w, h, dpr)
    q.setBrush(Qt.NoBrush)
    for width, a in ((40, 16), (22, 34), (10, 80)):
        _pen(q, color.mix(stitch.GOLD, WHITE, 0.2), width * u, a)
        q.drawPath(path)
    q.end()
    return pm, glow


# --- letra ---

def _font(px):
    f = QFont("Segoe UI")
    f.setPixelSize(max(8, round(px)))
    f.setWeight(QFont.Black)
    f.setLetterSpacing(QFont.PercentageSpacing, 105)
    return f


def _hebras(st, px, rgb, dpr):
    """Textura de satén que se repite: hebras a 45° con brillo (una brocha por color y tamaño, en caché)."""
    cache = st.setdefault("brushes", {})
    key = (round(px), rgb, dpr)
    if key in cache:
        return cache[key]
    step = max(3, round(px * 0.052 * dpr))
    n = step * 8
    tile = QPixmap(n, n)
    tile.fill(_c(color.mix(rgb, BLACK, 0.30)))
    q = QPainter(tile)
    q.setRenderHint(QPainter.Antialiasing)
    rnd = random.Random(9)
    tones = [color.mix(rgb, WHITE, 0.25 * rnd.random()) for _ in range(8)]
    shine = [rnd.random() for _ in range(8)]
    for m in range(-1, 17):
        a, b = QPointF(m * step, 0), QPointF(m * step - n, n)
        _pen(q, tones[m % 8], step * 0.74)
        q.drawLine(a, b)
        t = 0.15 + 0.5 * shine[m % 8]
        _pen(q, WHITE, step * 0.22, 160)
        q.drawLine(a + (b - a) * t, a + (b - a) * (t + 0.22))
    q.end()
    brush = QBrush(tile)
    brush.setTransform(QTransform.fromScale(1 / dpr, 1 / dpr))
    if len(cache) > 12:
        cache.pop(next(iter(cache)))
    cache[key] = brush
    return brush


def _satin(st, word, rgb, dpr):
    """Palabra bordada: sombra de relieve, hebras diagonales dentro de la letra, brillo arriba y contorno."""
    path, px = word["path"], word["px"]
    pm, q = _pixmap(*word["size"], dpr)
    q.fillPath(path.translated(px * 0.025, px * 0.05), _c(BLACK, 160))
    q.fillPath(path, _hebras(st, px, rgb, dpr))
    q.save()  # luz del flexo desde arriba: la mitad alta de la letra más clara (relieve)
    q.setClipPath(path)
    g = QLinearGradient(0, word["vp"], 0, word["vp"] + px)
    g.setColorAt(0, _c(WHITE, 50))
    g.setColorAt(0.5, _c(WHITE, 0))
    g.setColorAt(1, _c(BLACK, 60))
    q.fillRect(QRectF(0, 0, *word["size"]), g)
    q.restore()
    q.strokePath(path, QPen(_c(color.mix(rgb, BLACK, 0.5)), max(1.0, px * 0.014)))
    pen = QPen(_c(color.mix(rgb, WHITE, 0.55), 200), max(1.0, px * 0.012))  # pespunte de contorno: firma del bordado
    pen.setDashPattern([2.6, 1.8])
    q.strokePath(path.translated(0, -px * 0.006), pen)
    q.end()
    return pm


def _chalk(word, dpr):
    """Palabra pendiente: hilo marfil aún sin bordar (relleno suave y contorno de hilván discontinuo)."""
    path, px = word["path"], word["px"]
    pm, q = _pixmap(*word["size"], dpr)
    q.fillPath(path.translated(px * 0.015, px * 0.03), _c(BLACK, 110))  # sombra corta: se lee sobre cualquier tela
    q.fillPath(path, _c(stitch.CREAM, 210))
    pen = QPen(_c(stitch.CREAM), max(1.4, px * 0.024))
    pen.setDashPattern([3.2, 2.2])
    q.strokePath(path, pen)
    q.end()
    return pm


def _word(st, text, px, dpr):
    """Caché (con tope) de la forma de una palabra; sus imágenes se hornean aparte (_pm), con presupuesto."""
    cache = st.setdefault("words", {})
    key = (text, round(px), dpr)
    out = cache.get(key)
    if out is None:
        font = _font(px)
        fm = QFontMetricsF(font)
        adv = fm.horizontalAdvance(text)
        hp, vp = HPAD * px, max(6, math.ceil(0.22 * px))  # tildes de mayúscula dentro del pixmap
        path = QPainterPath()
        path.addText(QPointF(hp, vp + fm.ascent()), font, text)
        if len(cache) >= 40:  # en 4K ~1,5 MB por palabra; la más antigua fuera (nunca clear entero)
            cache.pop(next(iter(cache)))
        out = cache[key] = {"path": path, "size": (adv + 2 * hp, fm.height() + 2 * vp), "px": px, "hp": hp,
                            "vp": vp, "adv": adv, "letters": len(text)}
    return out


def _pm(st, word, kind, rgb, dpr, force=True):
    """Imagen de la palabra: "chalk", o satén del color rgb. Sin force devuelve None si ya se gastó el presupuesto."""
    key = kind if kind == "chalk" else (kind, rgb)
    pm = word.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    pm = word[key] = _chalk(word, dpr) if kind == "chalk" else _satin(st, word, rgb, dpr)
    return pm


def _filtered(win, st):
    """Líneas con palabras: (índices, inicios, finales), una vez por letra."""
    key = (id(win.lines), len(win.lines), id(win.model))
    if st.get("lf_key") != key:
        idx = [i for i, ln in enumerate(win.lines) if lyrics.words(ln[1])]
        ends = []
        for i in idx:
            nxt = win.lines[i + 1][0] if i + 1 < len(win.lines) else win.lines[i][0] + 6
            mdl = win.model[i] if 0 <= i < len(win.model) else None
            e = mdl.get("end", 0) if mdl else 0
            ends.append(e if win.lines[i][0] < e <= nxt else nxt)
        st["lf_key"], st["lf"] = key, (idx, [win.lines[i][0] for i in idx], ends)
    return st["lf"]


def _line(win, st, idx, end, w, h, T, dpr):
    """Composición de la línea idx, una vez: formas, sitios y tiempos (las imágenes se hornean al usarlas)."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, T["hot"], dpr)
    out = cache.get(key)
    if out is not None:
        return out
    if len(cache) > 5:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    rgb = color.legible(T["second"] if agent == "v2" else T["hot"], T["cloth"], 5.0)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = lyrics.word_times(win.lines, idx)[:len(words)]
    words, bgs = words[:len(times)], bgs[:len(times)]
    avail = w - win.reserved
    maxw = 0.72 * avail
    px = stitch.SIZE * h
    fm = QFontMetricsF(_font(100))
    base = [fm.horizontalAdvance(x) / 100 * (0.7 if b else 1.0) for x, b in zip(words, bgs)]
    while True:  # 1 o 2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        widths = [b * px for b in base]
        rows = vinyl.split_rows(widths, 0.27 * px, maxw)
        if rows is not None or px <= stitch.SIZE_MIN * h:
            break
        px = max(stitch.SIZE_MIN * h, px * 0.92)
    widest = max(widths, default=0)
    fit = min(1.0, maxw / widest) if widest else 1.0  # una palabra enorme se encoge, no se sale
    ws = [_word(st, x, px, dpr) for x in words]
    scale = [(0.7 if b else 1.0) * fit for b in bgs]
    widths = [wd["adv"] * s for wd, s in zip(ws, scale)]
    space = 0.27 * px
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)
    lh = 1.1 * px
    cap = fm.capHeight() / 100
    ascent = fm.ascent() / 100
    rest = [None] * len(words)  # (y de la hebra en la letra, sentido: -1 aguja arriba, 1 debajo)
    boxes = [None] * len(words)  # sitio de cada palabra (y desde el centro del bastidor)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = scale[i]
            pw, ph = ws[i]["size"][0] * s, ws[i]["size"][1] * s
            boxes[i] = QRectF(x - ws[i]["hp"] * s, mid - ph / 2, pw, ph)
            em = px * s
            bl = mid - ph / 2 + ws[i]["vp"] * s + ascent * em
            below = len(rows) > 1 and r == len(rows) - 1
            rest[i] = (bl, 1) if below else (bl - cap * em, -1)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    spans = [stitch.sew_span(wd["letters"], e - t) for wd, t, e in zip(ws, times, ends)]
    out = cache[key] = {"px": px, "words": ws, "boxes": boxes, "times": times, "ends": ends, "scale": scale,
                        "bgs": bgs, "rgb": rgb, "rest": rest, "spans": spans,
                        "n": [stitch.stitches(x, px) for x in widths]}
    return out


def _prebake(st, L, T, dpr):
    """Hornea con lo que sobre del presupuesto la tiza y el satén de la línea siguiente."""
    for kind, rgb in (("chalk", None), ("hot", L["rgb"]), ("hot", T["done"])):
        for word in L["words"]:
            if _pm(st, word, kind, rgb, dpr, force=False) is None:
                return


def _sewn(p, pm, box, frac, alpha):
    """Los primeros `frac` de la palabra, con el borde en diagonal como las hebras (recorte rectangular)."""
    p.setOpacity(alpha)
    if frac >= 1:
        p.drawPixmap(box, pm, QRectF(pm.rect()))
        return
    bands = 8
    slant = 0.5 * box.height()
    sw, sh = pm.width() / box.width(), pm.height() / box.height()
    bh = box.height() / bands
    for k in range(bands):  # cada banda llega un poco menos lejos: corte en diagonal
        cut = min(box.width(), frac * (box.width() + slant) - slant * k / bands)
        if cut > 0:
            y = box.y() + k * bh
            p.drawPixmap(QRectF(box.x(), y, cut, bh), pm, QRectF(0, k * bh * sh, cut * sw, bh * sh))


def _scaled(box, s, ox, oy):
    c = box.center()
    return QRectF(c.x() + ox - box.width() * s / 2, c.y() + oy - box.height() * s / 2, box.width() * s, box.height() * s)


def _draw(st, p, L, pos, oy, alpha, T, dpr, age=None, keep=None):
    """Pinta la línea: age = edad de la entrada (línea nueva); keep = lo que sigue cosido (línea que se va)."""
    n = len(L["boxes"])
    for i, box in enumerate(L["boxes"]):
        word = L["words"][i]
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        a = alpha * (0.85 if L["bgs"][i] else 1.0)
        dy = 0.0
        if age is not None:
            e_dy, e_a = stitch.enter(age, i, n)
            a *= e_a
            dy = e_dy * L["px"] * L["scale"][i]
        if a <= 0.004:
            continue
        frac = stitch.sewn(tw, L["spans"][i], L["n"][i])
        s, chalk_a = stitch.pose(tw, dur)
        if keep is not None:  # se descose de derecha a izquierda
            s = 1.0
            frac = min(frac, max(0.0, min(1.0, (keep - 0.5 * i / max(1, n - 1)) / 0.5)))
            chalk_a *= keep
        r = _scaled(box, s, 0, oy + dy)
        if frac < 1:
            pm = _pm(st, word, "chalk", None, dpr)
            p.setOpacity(a * chalk_a)
            p.drawPixmap(r, pm, QRectF(pm.rect()))
        if frac <= 0:
            continue
        hot_a = 0.0 if keep is not None else stitch.heat(tw, dur)
        if hot_a < 1:
            _sewn(p, _pm(st, word, "hot", T["done"], dpr), r, frac, a * stitch.SUNG)
        if hot_a > 0:
            _sewn(p, _pm(st, word, "hot", L["rgb"], dpr), r, frac, a * hot_a)


def _sew_point(L, i, frac, h):
    """(punto de la letra donde sale la hebra, punto de reposo de la punta, sentido) con la palabra i a `frac`."""
    box = L["boxes"][i]
    word = L["words"][i]
    s = L["scale"][i]
    em = L["px"] * s
    pad = word["hp"] * s
    x = box.x() + pad + frac * (box.width() - 2 * pad)
    y, side = L["rest"][i]
    y += stitch.CY * h
    gap = 0.5 * em if side < 0 else 0.6 * em  # debajo deja sitio a las colas de g, j, p
    return QPointF(x, y), QPointF(x, y + side * gap), side


def _sewing(st, p, L, pos, h, fade, beat, light):
    """La aguja con su hebra, siempre fuera de las letras; el golpe le hace dar una puntada (baja 6 px)."""
    nd = stitch.needle(pos, L["times"], L["ends"])
    if nd is None:
        return
    i, hop, alpha = nd
    tw = pos - L["times"][i]
    span = L["spans"][i]
    at, tip, side = _sew_point(L, i, stitch.sewn(tw, span, L["n"][i]), h)
    lift = 0.0
    if 0 <= tw < span and not light:  # sube y baja una vez por puntada
        lift = abs(math.sin(math.pi * tw / span * L["n"][i])) * 0.022 * h * (1 - hop)
    elif tw < 0:  # anticipación: la aguja se levanta antes de la primera puntada
        lift = 0.03 * h * stitch.anticip(tw, L["ends"][i] - L["times"][i])
    if hop > 0:
        e = hop * hop * (3 - 2 * hop)
        at2, tip2, side2 = _sew_point(L, i + 1, 1 / L["n"][i + 1], h)
        at += (at2 - at) * e
        tip += (tip2 - tip) * e
        if e >= 0.5:
            side = side2
        lift += math.sin(math.pi * hop) * 0.05 * h
    lift -= beat * 6 * h / 720  # puntada del golpe: la punta baja hacia la tela
    tip += QPointF(0.3 * lift, side * lift)
    pm, eye = st["needle"][0 if side < 0 else 1]
    eye = tip + eye
    v = -side  # hacia dónde abre la hebra: 1 arriba, -1 abajo
    path = QPainterPath(at)  # hebra: de la última puntada al ojo, y un cabo suelto que cuelga
    sway = 0.0 if light else math.sin(2.3 * pos) * 0.015 * h
    path.cubicTo(at + QPointF(0.04 * h, -0.01 * h * v), eye + QPointF(0.07 * h + sway, 0.02 * h * v), eye)
    path.cubicTo(eye + QPointF(-0.02 * h, -0.05 * h * v), eye + QPointF(0.09 * h, -0.04 * h * v - sway),
                 eye + QPointF(0.13 * h + sway, 0.01 * h * v))
    p.setOpacity(alpha * fade)
    p.setBrush(Qt.NoBrush)
    width = max(1.5, 0.0045 * h)
    if not light:
        _pen(p, BLACK, width, 90)
        p.drawPath(path.translated(2, 4))
    _pen(p, L["rgb"], width)
    p.drawPath(path)
    size = pm.width() / pm.devicePixelRatio()
    p.drawPixmap(QPointF(tip.x() - size / 2, tip.y() - size / 2), pm)


# --- escena viva ---

def _corners(st, p, h, avail, pos, T, dpr, light, off):
    size = 0.36 * h
    cache = st.setdefault("sprigs", {})
    m = 0.028 * h
    ox, oy = off(0.5)
    for k in range(4):
        stage = stitch.STAGES if light else stitch.growth(pos, k)
        pm = cache.get((k, stage))
        if pm is None:
            pm = cache[(k, stage)] = _sprig(size, k, stage / stitch.STAGES, T, dpr)
        x = avail - m - size if k % 2 else m
        y = h - 0.13 * h - size if k >= 2 else m
        p.drawPixmap(QPointF(x + ox, y + oy), pm)


def _flowers(st, p, h, avail, pos, a, drop_age, center, hs, light):
    """Estribillo y cola del drop: 10 flores brotan escalonadas en el anillo exterior del bastidor."""
    cx, cy = center
    u = h / 720
    rx, ry = (stitch.RX * avail + 34 * u) * hs, (stitch.RY * h + 62 * u) * hs
    count = 6 if light else stitch.FLOWERS
    for k in range(count):
        f = stitch.flower(k, a.chorus, drop_age, a.outro)
        if f <= 0.02:
            continue
        ang, size, kind = FLOWER_AT[k]
        t = math.radians(ang)
        bob = 0.0 if light else 2.5 * u * math.sin(1.3 * pos + 1.7 * k)
        vistas.blit(p, st["flowers"][kind], cx + rx * math.cos(t), cy + ry * math.sin(t) + bob,
                    size * (0.6 + 0.4 * f), min(1.0, 2.5 * f))  # nace a 0,6 con muelle hasta ~1,04
    p.setOpacity(1.0)


def _loose(p, h, avail, pos, sc, T, off):
    """Hilos sueltos que cuelgan del borde de arriba y se mecen."""
    p.setBrush(Qt.NoBrush)
    ox, oy = off(1.0)
    for i, (x, ln, rgb) in enumerate(((0.36, 0.085, "hot"), (0.62, 0.06, "done"), (0.7, 0.095, "second"))):
        top = QPointF(x * avail + ox, -2 + oy)
        tip = QPointF(top.x() + stitch.sway(pos, i, sc["sway"]) * h, top.y() + ln * h)
        path = QPainterPath(top)
        path.cubicTo(top + QPointF(0, 0.4 * ln * h), tip + QPointF(-0.01 * h, -0.3 * ln * h), tip)
        _pen(p, BLACK, max(1.5, 0.004 * h), 70)
        p.drawPath(path.translated(2, 3))
        _pen(p, T[rgb], max(1.5, 0.004 * h))
        p.drawPath(path)
    p.setPen(Qt.NoPen)


def _lint(st, p, w, h, pos, outro, off):
    """Primer plano (×1,3): pelusas de hilo que flotan despacio, tenues sobre la letra."""
    ox, oy = off(1.3)
    pms = st["lint"]
    for k in range(9):
        x, y, _ = stitch.lint(k, pos)
        near_text = 0.25 < y < 0.75
        vistas.blit(p, pms[k % 3], x * w + ox, y * h + oy, 0.8 + 0.5 * (k % 3) / 2,
                    (0.3 if near_text else 0.6) * (1 - 0.7 * outro))
    p.setOpacity(1.0)


def _ring_poly(cx, cy, rx, ry, upto, frm=0.0):
    """Sector del óvalo desde arriba, en sentido horario, de `frm` a `upto` (0..1), algo más ancho que el aro."""
    pts = [QPointF(cx, cy)]
    n = max(2, round(48 * (upto - frm)))
    for k in range(n + 1):
        t = -math.pi / 2 + 2 * math.pi * (frm + (upto - frm) * k / n)
        pts.append(QPointF(cx + 1.25 * rx * math.cos(t), cy + 1.25 * ry * math.sin(t)))
    return QPolygonF(pts)


def _ring_point(cx, cy, rx, ry, run):
    t = -math.pi / 2 + 2 * math.pi * run
    return QPointF(cx + rx * math.cos(t), cy + ry * math.sin(t))


def _gold(st, p, w, h, avail, a, drop_age, center, hs, fx, light):
    """Pespunte dorado: tenue en el estribillo; en el drop la aguja lo cose alrededor del óvalo (momento firma)."""
    cx, cy = center
    u = h / 720
    rx, ry = (stitch.RX * avail + RING_OUT * u) * hs, (stitch.RY * h + RING_OUT * u) * hs
    ring, glow = st["ring"]
    rest = stitch.ring_alpha(a.chorus, drop_age)

    def put(pm, alpha):
        p.setOpacity(alpha)
        if hs != 1:
            p.drawPixmap(QRectF(cx - (avail / 2) * hs, cy - stitch.CY * h * hs, w * hs, h * hs), pm, QRectF(pm.rect()))
        else:
            p.drawPixmap(QPointF(cx - avail / 2, cy - stitch.CY * h), pm)

    if rest > 0.01:
        put(ring, rest)
    sewn = stitch.drop_sewn(drop_age) if drop_age < stitch.DROP_LIFE else 0.0
    g = stitch.drop_glow(drop_age) * fx
    if g > 0.01 and sewn > 0:
        p.save()
        if sewn < 1:
            clip = QPainterPath()
            clip.addPolygon(_ring_poly(cx, cy, rx, ry, sewn))
            p.setClipPath(clip)
        put(ring, min(1.0, max(rest, g)))
        if not light:
            put(glow, g)
        p.restore()
        if not light and sewn < 1:  # cabeza del pespunte: el último tramo brilla el doble, como una estela
            p.save()
            clip = QPainterPath()
            clip.addPolygon(_ring_poly(cx, cy, rx, ry, sewn, max(0.0, sewn - 0.14)))
            p.setClipPath(clip)
            put(glow, g)
            p.restore()
    nd = stitch.drop_needle(drop_age)
    if nd is not None:
        run, down, alpha = nd
        tip = _ring_point(cx, cy, rx, ry, run)
        bob = abs(math.sin(math.pi * 28 * run)) * 9 * u  # puntada tras puntada
        tip += QPointF(0, -(1 - down) * 0.12 * h - bob)
        spark = st["spark"]
        r = spark.width() / spark.devicePixelRatio() / 2
        p.setOpacity(alpha * fx * (0.55 + 0.45 * down))
        p.drawPixmap(QPointF(tip.x() - r, tip.y() - r), spark)  # chispa dorada en la punta
        f = stitch.drop_flash(drop_age) * fx
        if f:  # destello donde se clava, 2 fotogramas
            vistas.blit(p, spark, tip.x(), tip.y(), 2.4, f / 0.18)
        vistas.blit(p, st["needle"][0][0], tip.x(), tip.y(), 1.5, alpha * fx)  # aguja grande del drop
    p.setOpacity(1.0)


def _bake_scene(st, w, h, avail, T, light, dpr, mg):
    if light:
        st["scene"] = _scene(w, h, avail, T, light, dpr)
    else:  # capas horneadas para el paralaje (al abrir la canción, no al entrar el estribillo o el drop)
        st["far"] = _scene(w, h, avail, T, light, dpr, "far", mg)
        st["mid"] = _scene(w, h, avail, T, light, dpr, "mid", mg)
        st["near"] = _near(w, h, avail, T, dpr, mg)
        st["lamp"] = _glow_pm(round(0.9 * h), (120, 96, 70), 255, dpr)
        st["shade"] = _shade_pm(w, h, dpr)
        st["lint"] = _lint_pm(h, T, dpr)
    st["ring"] = _ring_pms(w, h, avail, T, dpr)
    st["spark"] = _glow_pm(round(0.09 * h), color.mix(stitch.GOLD, WHITE, 0.35), 255, dpr)
    st["flowers"] = [_flower_pm(h, T, k, dpr) for k in range(3)]
    pm, eye = _needle(h, dpr)  # normal (encima) y volteada (debajo)
    flip = pm.transformed(QTransform.fromScale(1, -1))
    flip.setDevicePixelRatio(dpr)
    st["needle"] = ((pm, eye), (flip, QPointF(eye.x(), -eye.y())))


def _patch(p, s, T, w, h, avail, light):
    """Modo sin letra: la carátula como parche cosido en el bastidor y un zigzag a cada lado que sigue la música."""
    side = round(min(0.24 * h, 0.3 * avail))
    pm = s.cover(side)
    d = side * (1 + 0.025 * s.beat)
    cx, cy = avail / 2, 0.27 * h
    p.save()
    p.setOpacity(s.level)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    edge = 0.075 * d
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawRoundedRect(QRectF(cx - d / 2 - edge + 3, cy - d / 2 - edge + 6, d + 2 * edge, d + 2 * edge), edge, edge)
    p.setBrush(QColor(*T["hot"]))
    p.drawRoundedRect(QRectF(cx - d / 2 - edge, cy - d / 2 - edge, d + 2 * edge, d + 2 * edge), edge, edge)
    p.drawPixmap(QRectF(cx - d / 2, cy - d / 2, d, d), pm, QRectF(pm.rect()))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(255, 250, 236), max(1.5, 0.004 * h), Qt.DashLine, Qt.RoundCap))
    p.drawRoundedRect(QRectF(cx - d / 2 - edge / 2, cy - d / 2 - edge / 2, d + edge, d + edge), edge / 2, edge / 2)
    n = 8 if light else 16  # puntadas por lado; graves junto al parche
    x0 = d / 2 + edge + 0.02 * h
    step = min(0.2 * h, 0.42 * avail - x0) / n
    levels = s.levels(n)
    gold = QColor(246, 205, 110)
    p.setPen(QPen(gold, max(2.0, 0.006 * h), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for sign in (-1, 1):
        pts = [QPointF(cx + sign * (x0 + i * step), cy + (-1 if i % 2 else 1) * (0.008 + 0.09 * v) * h)
               for i, v in enumerate(levels)]
        p.drawPolyline(QPolygonF(pts))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "stitch")
    st["baked"] = 0
    light = win.quality.light
    T = stitch.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, dpr, win.reserved, T["cloth"], T["hot"], light)
    mg = 0 if light else round(0.04 * max(w, h))
    if st.get("key") != key:
        st.clear()
        st["key"] = key
        _bake_scene(st, w, h, avail, T, light, dpr, mg)
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    drop_age = now - win.drop_t
    fx = st.get("arc_drop", (0, 1.0))[1]  # un drop repetido va a la mitad
    gap = win.in_gap() if win.lines else False
    sc = stitch.scene(a.lift, a.chorus, a.drop, a.beat, a.outro, gap)
    beat = stitch.dip(now - win.beat_t)
    p.setOpacity(1.0)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform, not light)
    hs = 1.0 if light else stitch.hoop_scale(drop_age) ** fx
    cx, cy = avail / 2, stitch.CY * h
    if light:
        def off(depth):
            return 0.0, 0.0
        p.drawPixmap(0, 0, st["scene"])
    else:
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        side = max(w, h)

        def off(depth):
            return dx * depth * side, dy * depth * side
        z = min(zoom, 1.04)
        ox, oy = off(0.28)
        W, H = w + 2 * mg, h + 2 * mg
        p.drawPixmap(QRectF(w / 2 + ox - W * z / 2, h / 2 + oy - H * z / 2, W * z, H * z), st["far"],
                     QRectF(st["far"].rect()))
        ox, oy = off(0.5)
        cx, cy = cx + ox, cy + oy
        if hs != 1:  # tirón del hilo: el bastidor recoge y vuelve con muelle
            p.drawPixmap(QRectF(cx - (avail / 2 + mg) * hs, cy - (stitch.CY * h + mg) * hs, W * hs, H * hs),
                         st["mid"], QRectF(st["mid"].rect()))
        else:
            p.drawPixmap(QPointF(ox - mg, oy - mg), st["mid"])
    _corners(st, p, h, avail, pos, T, dpr, light, off)
    _gold(st, p, w, h, avail, a, drop_age, (cx, cy), hs, fx, light)
    _flowers(st, p, h, avail, pos, a, drop_age, (cx, cy), hs, light)
    if not light:
        ox, oy = off(1.0)
        p.drawPixmap(QPointF(ox - mg, oy - mg), st["near"])
        _loose(p, h, avail, pos, sc, T, off)
        _lint(st, p, w, h, pos, a.outro, off)
        lx, ly = stitch.lamp(pos)  # luz del flexo que se desliza (suma luz, suave)
        lamp = st["lamp"]
        r = lamp.width() / lamp.devicePixelRatio() / 2
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity(min(1.0, sc["lamp"]))
        p.drawPixmap(QPointF(round(lx * avail - r), round(ly * h - r)), lamp)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if sc["shade"] > 0.01:
            p.setOpacity(sc["shade"])
            p.drawPixmap(0, 0, st["shade"])
    if 0 <= drop_age < 0.4:  # recogida: la escena baja un 15 % de luz y vuelve
        k = drop_age / stitch.PRICK if drop_age < stitch.PRICK else 1 - (drop_age - stitch.PRICK) / 0.28
        p.setOpacity(0.15 * fx * max(0.0, k))
        p.fillRect(QRectF(0, 0, w, h), QColor(*BLACK))
    if sc["warm"] > 0.16:  # final: luz cálida
        p.setOpacity((sc["warm"] - 0.15) * 0.22)
        p.fillRect(QRectF(0, 0, w, h), QColor(255, 170, 90))
    p.setOpacity(1.0)
    message = color.legible(T["hot"], T["cloth"])
    if vistas.status(win, p, message):
        return
    s = vistas.solo(win, now)
    if s:  # el título baja para dejar sitio al parche
        _patch(p, s, T, w, h, avail, light)
        p.save()
        k = 1 - s.level * (1 - min(1.0, avail / (1.1 * h)))  # en vertical, además encoge
        p.translate(avail / 2, (stitch.CY + s.level * (0.6 - stitch.CY)) * h)
        p.scale(k, k)
        p.translate(-avail / 2, -stitch.CY * h)
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    if new < 0:
        win._message(p, "♪", rgb=message)
    else:
        if old >= 0 and a_old > 0.01:
            Lo = _line(win, st, idx[old], ends[old], w, h, T, dpr)
            _draw(st, p, Lo, pos, stitch.CY * h, a_old, T, dpr, keep=stitch.unpick(a_old))
        if a_new > 0.001:
            Ln = _line(win, st, idx[new], ends[new], w, h, T, dpr)
            _draw(st, p, Ln, pos, stitch.CY * h, a_new, T, dpr, age=pos - t_in)
            if a_new > 0.3:
                _sewing(st, p, Ln, pos, h, a_new, beat, light)
        if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
            _prebake(st, _line(win, st, idx[new + 1], ends[new + 1], w, h, T, dpr), T, dpr)
    if s:
        p.restore()
    p.setOpacity(1.0)

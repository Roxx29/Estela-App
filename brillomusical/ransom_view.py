"""Recortes (pintura): tablero de corcho con recortes clavados, hilo rojo y palabras de revista pegadas.

Capas: corcho con viñeta (lejos, ×0,3) → fotos, columnas y notas clavadas con el hilo rojo (medio, ×0,6) → recortes
sueltos que flotan (cerca, ×1,3) → velo y letra (quieta). Todo se hornea; por fotograma solo se pegan imágenes.
Pendiente: papel claro y letra oscura. La que suena: se despega (1,08, recta, sombra de 8 px). Cantada: pegada al 60 %.
Golpe: aletean las cintas. Drop: el tablero se reordena (vuelan fuera, vuelven a sitios nuevos y el hilo se retraza).
"""
import functools
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF, QRadialGradient)

from . import arc, color, cubes, lyrics, ransom, vistas
from .effects import clamp, out_quint, smooth

INK_DARK, INK_LIGHT = (14, 14, 16), (250, 248, 240)
NEWS = (236, 232, 218)  # papel de periódico
PALE = (204, 199, 186)  # las pendientes: papel claro apagado
CORK = (52, 39, 28)
COLD = (5, 12, 14)  # oscuro frío para las fotos (los verdes no salen oliva)
TAPE = QColor(238, 228, 196, 150)
THREAD = QColor(206, 38, 40)
M = 0.05  # margen del corcho para la deriva de la cámara
BAKES = 3  # horneados de palabra por fotograma


def _pixmap(w, h, dpr, aa=True):
    pm = QPixmap(max(1, math.ceil(w * dpr)), max(1, math.ceil(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing, aa)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _ink(paper):
    """(papel, tinta) con contraste fuerte: negro o blanco; si no llega a 5,5:1 se empuja el papel."""
    ink = INK_DARK if color.contrast(paper, INK_DARK) >= color.contrast(paper, INK_LIGHT) else INK_LIGHT
    away = (255, 255, 255) if ink == INK_DARK else (0, 0, 0)
    for k in range(11):
        p = color.mix(paper, away, k / 10)
        if color.contrast(p, ink) >= 5.5:
            return p, ink
    return away, ink


def _font(f, size):
    name, weight, _ = ransom.FONTS[f]
    font = QFont(name)
    font.setPixelSize(max(6, round(size)))
    font.setWeight(QFont.Weight(weight))
    return font


def _box(text, f, size):
    """(caja de la letra respecto a la línea base, ancho del recorte, alto del recorte, relleno)."""
    fm = QFontMetricsF(_font(f, size))
    t = fm.tightBoundingRect(text)
    top, bottom = min(t.top(), -fm.capHeight()), max(t.bottom(), 0.12 * size)
    left, right = min(t.left(), 0.0), max(t.right(), fm.horizontalAdvance(text))
    pad_x, pad_y = 0.24 * size, 0.18 * size
    return (left, top, right, bottom), right - left + 2 * pad_x, bottom - top + 2 * pad_y, (pad_x, pad_y)


def _edge(x0, y0, x1, y1, step, jit, seed):
    """Contorno de papel rasgado: vértices cada `step` metidos hacia dentro un poco al azar."""
    rnd = random.Random(seed)
    pts = []
    for (ax, ay), (bx, by), (nx, ny) in (((x0, y0), (x1, y0), (0, 1)), ((x1, y0), (x1, y1), (-1, 0)),
                                         ((x1, y1), (x0, y1), (0, -1)), ((x0, y1), (x0, y0), (1, 0))):
        n = max(2, round(math.hypot(bx - ax, by - ay) / step))
        for j in range(n):
            u, d = j / n, rnd.uniform(0, jit)
            pts.append(QPointF(ax + (bx - ax) * u + nx * d, ay + (by - ay) * u + ny * d))
    return QPolygonF(pts)


@functools.lru_cache(maxsize=8)
def _dots(ink, step, alpha=16):
    """Tesela de trama de imprenta (un punto)."""
    pm = QPixmap(step, step)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(*ink, alpha))
    q.drawEllipse(QPointF(step / 2, step / 2), step * 0.22, step * 0.22)
    q.end()
    return pm


def word_pixmap(text, f, size, paper, seed, dpr, light):
    """Recorte horneado: sombra dura, papel rasgado con fibra clara y luz de arriba, letra y un trozo de cinta."""
    (left, top, right, bottom), pw, ph, (pad_x, pad_y) = _box(text, f, size)
    m = 0.24 * size  # margen para sombra, borde y cinta (las tildes van dentro del papel)
    pm, q = _pixmap(pw + 2 * m, ph + 2 * m, dpr, not light)
    paper, ink = _ink(paper)
    poly = _edge(m, m, m + pw, m + ph, max(6.0, 0.3 * size), 0.05 * size, seed)
    sh = 0.05 * size
    q.setBrush(QColor(0, 0, 0, 120))
    q.drawPolygon(poly.translated(sh, sh * 1.3))
    q.setBrush(QColor(*paper))
    q.setPen(QPen(QColor(255, 255, 255, 150 if ink == INK_DARK else 200), max(1.0, 0.035 * size)))
    q.drawPolygon(poly)
    q.setPen(Qt.NoPen)
    if not light:
        g = QLinearGradient(0, m, 0, m + ph)  # luz de la lámpara desde arriba: el papel no es plano
        g.setColorAt(0, QColor(255, 255, 255, 34))
        g.setColorAt(0.55, QColor(255, 255, 255, 0))
        g.setColorAt(1, QColor(0, 0, 0, 30))
        q.setBrush(g)
        q.drawPolygon(poly)
        q.setBrush(QBrush(_dots(ink, max(3, round(0.09 * size)))))  # trama de imprenta muy suave
        q.drawPolygon(poly)
    q.setFont(_font(f, size))
    q.setPen(QColor(*ink))
    q.drawText(QPointF(m + pad_x - left, m + pad_y - top), text)
    q.setPen(Qt.NoPen)
    tw, th = 0.8 * size, 0.26 * size  # cinta en una esquina de arriba
    right_side = seed % 2
    q.translate(m + (pw - 0.18 * size if right_side else 0.18 * size), m + 0.12 * size)
    q.rotate(35 if right_side else -35)
    q.fillRect(QRectF(-tw / 2, -th / 2, tw, th), TAPE)
    q.end()
    return pm


def _lift_shadow(st):
    """Sombra blanda genérica del recorte despegado (se estira al tamaño del papel)."""
    pm = st.get("shadow")
    if pm is None:
        pm, q = _pixmap(96, 64, 1)
        g = QRadialGradient(48, 32, 46)
        g.setColorAt(0, QColor(0, 0, 0, 170))
        g.setColorAt(0.6, QColor(0, 0, 0, 90))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        q.scale(1, 0.7)
        q.translate(0, 14)
        q.setBrush(g)
        q.drawEllipse(QRectF(2, 0, 92, 64))
        q.end()
        st["shadow"] = pm
    return pm


def _glow(q, x, y, r, rgb, a):
    g = QRadialGradient(x, y, r)
    g.setColorAt(0, QColor(*rgb, a))
    g.setColorAt(0.5, QColor(*rgb, a * 2 // 5))
    g.setColorAt(1, QColor(*rgb, 0))
    q.fillRect(QRectF(x - r, y - r, 2 * r, 2 * r), g)


def _board(w, h, acc, light, dpr):
    """Corcho oscuro con motas, restos de recortes viejos y viñeta (en Ligera, con la luz de la lámpara dentro)."""
    pm, q = _pixmap(w, h, dpr)
    q.fillRect(QRectF(0, 0, w, h), QColor(*CORK))
    tile, t = _pixmap(160, 160, 1)
    rnd = random.Random(7)
    for _ in range(160 if light else 360):
        k = rnd.random()
        t.setBrush(QColor(*(color.mix(CORK, (12, 8, 5), 0.6) if k < 0.5 else color.mix(CORK, (150, 112, 70), 0.45)),
                          rnd.randint(70, 160)))
        r = rnd.uniform(0.6, 2.2)
        t.drawEllipse(QPointF(rnd.uniform(0, 160), rnd.uniform(0, 160)), r, r * rnd.uniform(0.6, 1.0))
    t.end()
    q.fillRect(QRectF(0, 0, w, h), QBrush(tile))
    rnd = random.Random(11)
    for i in range(6 if light else 16):  # restos de recortes, cinta y agujeros de chinchetas viejos
        x = rnd.choice((rnd.uniform(0, 0.2), rnd.uniform(0.8, 1.0))) * w
        y = rnd.uniform(0.02, 0.98) * h
        q.save()
        q.translate(x, y)
        q.rotate(rnd.uniform(-25, 25))
        rgb = acc if i % 4 == 3 else NEWS
        q.setBrush(QColor(*color.mix(rgb, CORK, 0.78), 140))
        q.drawPolygon(_edge(0, 0, rnd.uniform(0.04, 0.1) * w, rnd.uniform(0.03, 0.07) * h, 9, 3, i))
        q.fillRect(QRectF(-6, -4, 0.05 * w, 0.02 * h), QColor(238, 228, 196, 36))
        q.setBrush(QColor(8, 5, 3, 170))
        q.drawEllipse(QPointF(0.02 * w, -0.01 * h), 1.6, 1.6)
        q.restore()
    if light:  # Ligera: la lámpara, quieta, horneada
        _glow(q, 0.27 * w, 0.0, 0.75 * h, (255, 186, 110), 46)
    v = QRadialGradient(w / 2, 0.45 * h, 0.75 * math.hypot(w, h) / 2)
    v.setColorAt(0, QColor(0, 0, 0, 0))
    v.setColorAt(0.55, QColor(0, 0, 0, 50))
    v.setColorAt(1, QColor(0, 0, 0, 190))
    q.fillRect(QRectF(0, 0, w, h), v)
    q.end()
    return pm


def _clip(k, acc, h, dpr, light):
    """Recorte del tablero horneado con su giro, sombra suave y chincheta.

    Devuelve (pixmap, chincheta, esquina de la cinta, giro) con puntos relativos al centro."""
    kind = k % 5
    rnd = random.Random(500 + k)
    tilt = rnd.uniform(-13, 13)
    cw, ch = ((0.085, 0.10), (0.11, 0.15), (0.075, 0.075), (0.15, 0.065), (0.11, 0.085))[kind]
    cw, ch = cw * h, ch * h
    R = math.hypot(cw, ch) / 2 + 0.025 * h
    pm, q = _pixmap(2 * R, 2 * R, dpr, not light)
    q.translate(R, R)
    q.rotate(tilt)
    rect = QRectF(-cw / 2, -ch / 2, cw, ch)
    torn = _edge(-cw / 2, -ch / 2, cw / 2, ch / 2, 8, 2.2, 900 + k)
    for off, a in ((0.014 * h, 30), (0.007 * h, 60)):  # sombra blanda: luz arriba a la izquierda
        q.setBrush(QColor(0, 0, 0, a))
        q.drawRect(rect.translated(0.7 * off, off))
    pale = color.mix(NEWS, CORK, 0.4)
    dark = color.mix((30, 28, 26), CORK, 0.25)
    if kind == 0:  # polaroid: marco claro y foto nocturna con sol del acento
        q.setBrush(QColor(*pale))
        q.drawRect(rect)
        f = QRectF(-cw / 2 + 0.007 * h, -ch / 2 + 0.007 * h, cw - 0.014 * h, ch * 0.7)
        g = QLinearGradient(0, f.top(), 0, f.bottom())
        g.setColorAt(0, QColor(*color.mix(acc, COLD, 0.45)))
        g.setColorAt(1, QColor(*color.mix(acc, COLD, 0.85)))
        q.setBrush(g)
        q.drawRect(f)
        q.setBrush(QColor(*color.mix(acc, NEWS, 0.55), 210))
        q.drawEllipse(QPointF(f.center().x() + 0.2 * cw, f.top() + 0.3 * f.height()), 0.011 * h, 0.011 * h)
        q.setBrush(QColor(*COLD))
        q.drawPolygon(QPolygonF([QPointF(f.left(), f.bottom()), QPointF(f.left(), f.bottom() - 0.3 * f.height()),
                                 QPointF(f.left() + 0.35 * f.width(), f.bottom() - 0.55 * f.height()),
                                 QPointF(f.left() + 0.7 * f.width(), f.bottom() - 0.25 * f.height()),
                                 QPointF(f.right(), f.bottom() - 0.4 * f.height()), QPointF(f.right(), f.bottom())]))
        q.setBrush(QColor(*dark))
        q.drawRect(QRectF(f.left(), f.bottom() + 0.09 * ch, 0.5 * cw, max(1.2, 0.002 * h)))
    elif kind == 1:  # columna de periódico: titular, foto y texto
        q.setBrush(QColor(*pale))
        q.drawPolygon(torn)
        q.setBrush(QColor(*dark))
        q.drawRect(QRectF(-cw * 0.4, -ch * 0.42, cw * 0.8, ch * 0.1))
        q.setBrush(QColor(*color.mix(acc, COLD, 0.7)))
        q.drawRect(QRectF(-cw * 0.4, -ch * 0.27, cw * 0.36, ch * 0.24))
        q.setBrush(QColor(*dark))
        for r in range(10):
            x0 = 0.0 if r < 4 else -cw * 0.4
            q.drawRect(QRectF(x0, -ch * 0.26 + r * ch * 0.064, cw * (0.4 if r < 4 else 0.8 if r % 4 else 0.5),
                              max(1.2, 0.0018 * h)))
    elif kind == 2:  # nota adhesiva con garabatos
        q.setBrush(QColor(*color.mix(color.mix(acc, NEWS, 0.55), CORK, 0.3)))
        q.drawRect(rect)
        q.setBrush(QColor(0, 0, 0, 26))
        q.drawRect(QRectF(-cw / 2, ch / 2 - 0.18 * ch, cw, 0.18 * ch))  # la punta, algo levantada
        q.setPen(QPen(QColor(*dark, 200), max(1.2, 0.0022 * h)))
        q.setBrush(Qt.NoBrush)
        for r in range(3):
            path, y0 = QPainterPath(), -ch * 0.22 + r * ch * 0.2
            path.moveTo(-cw * 0.36, y0)
            for j in range(1, 7):
                path.lineTo(-cw * 0.36 + j * cw * (0.11 if r < 2 else 0.07), y0 + (1.6 if j % 2 else -1.6))
            q.drawPath(path)
        q.setPen(Qt.NoPen)
    elif kind == 3:  # titular recortado: letras grandes de bloque
        q.setBrush(QColor(*pale))
        q.drawPolygon(torn)
        q.setBrush(QColor(*dark))
        x = -cw * 0.42
        while x < cw * 0.36:
            lw = cw * rnd.uniform(0.05, 0.1)
            q.drawRect(QRectF(x, -ch * 0.26, lw, ch * 0.52))
            x += lw + cw * 0.025
    else:  # foto de revista arrancada, con trama del acento
        q.setBrush(QColor(*color.mix(acc, COLD, 0.55)))
        q.drawPolygon(torn)
        if not light:
            q.setBrush(QBrush(_dots(color.mix(acc, NEWS, 0.5), 5, 150)))
            q.drawPolygon(torn)
        q.setBrush(QColor(*color.mix(acc, NEWS, 0.35), 120))
        q.drawEllipse(QPointF(-0.1 * cw, 0.05 * ch), 0.22 * cw, 0.3 * ch)
    py = -ch / 2 + 0.012 * h
    q.end()
    a = math.radians(tilt)
    pin = QPointF(-py * math.sin(a), py * math.cos(a))
    cx, cy = (0.38 if k % 2 else -0.38) * cw, -ch / 2
    corner = QPointF(cx * math.cos(a) - cy * math.sin(a), cx * math.sin(a) + cy * math.cos(a))
    return pm, pin, corner, tilt + (-35 if k % 2 else 35)


def _pin(h, dpr):
    """Chincheta roja con brillo y sombra (va encima del hilo)."""
    r = 0.0075 * h
    pm, q = _pixmap(4 * r, 4 * r, dpr)
    q.setBrush(QColor(0, 0, 0, 100))
    q.drawEllipse(QPointF(2.3 * r, 2.4 * r), r, r)
    q.setBrush(QColor(196, 42, 38))
    q.drawEllipse(QPointF(2 * r, 2 * r), r, r)
    q.setBrush(QColor(255, 196, 186, 210))
    q.drawEllipse(QPointF(1.65 * r, 1.65 * r), 0.35 * r, 0.35 * r)
    q.end()
    return pm


def _tape(h, dpr):
    pm, q = _pixmap(0.075 * h, 0.024 * h, dpr)
    q.fillRect(QRectF(0, 0, 0.075 * h, 0.024 * h), TAPE)
    q.fillRect(QRectF(0, 0, 0.075 * h, 0.005 * h), QColor(255, 255, 255, 60))
    q.end()
    return pm


def _loose(k, h, dpr):
    """Recorte suelto de primer plano: grande, oscuro y con sombra lejana (está más cerca de la cámara)."""
    cw, ch = (0.22 * h, 0.15 * h) if k % 2 == 0 else (0.16 * h, 0.2 * h)
    m = 0.05 * h
    pm, q = _pixmap(cw + 2 * m, ch + 2 * m, dpr)
    torn = _edge(m, m, m + cw, m + ch, 9, 4, 700 + k)
    q.setBrush(QColor(0, 0, 0, 70))
    q.drawPolygon(torn.translated(0.03 * h, 0.04 * h))
    q.setBrush(QColor(*color.mix(NEWS, CORK, 0.5)))
    q.drawPolygon(torn)
    q.setBrush(QColor(*color.mix((30, 28, 26), CORK, 0.3)))
    for r in range(8):
        q.drawRect(QRectF(m + 0.1 * cw, m + 0.12 * ch + r * 0.1 * ch, cw * (0.8 if r % 3 else 0.45), max(1.5, 0.003 * h)))
    q.end()
    return pm


def _lamp(rgb, dpr):
    """Luz de lámpara (se suma); la cálida de siempre o la del acento en el estribillo."""
    pm, q = _pixmap(256, 256, dpr)
    _glow(q, 128, 128, 128, rgb, 255)
    q.end()
    return pm


def _veil(dpr):
    pm, q = _pixmap(256, 128, dpr)
    g = QRadialGradient(128, 128, 128)
    g.setColorAt(0, QColor(0, 0, 0, 230))
    g.setColorAt(0.6, QColor(0, 0, 0, 160))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.scale(1, 0.5)
    q.fillRect(QRectF(0, 0, 256, 256), g)
    q.end()
    return pm


def _scene(st, w, h, acc, light, dpr):
    """Capas horneadas: corcho en el 1.er fotograma, recortes y luces en el 2.º (sin tirón al abrir)."""
    key = (w, h, acc, light, dpr)
    cache = st.setdefault("boards", {})
    board = cache.get(key)
    if board is None:
        if len(cache) >= 2:
            cache.pop(next(iter(cache)))
        board = cache[key] = _board(w * (1 + 2 * M), h * (1 + 2 * M), acc, light, dpr)
        st["room_key"] = None
        return board, False
    if st.get("room_key") != key:
        st["room_key"] = key
        n = ransom.CLIPS_LIGHT if light else ransom.CLIPS
        st["clips"] = [_clip(k, acc, h, dpr, light) for k in range(n)]
        st["pin"], st["tape"], st["veil"] = _pin(h, dpr), _tape(h, dpr), _veil(dpr)
        st["loose"] = [_loose(k, h, dpr) for k in range(1 if light else 3)]
        if not light:
            st["lamp"], st["lamp2"] = _lamp((255, 186, 110), dpr), _lamp(color.mix(acc, (255, 255, 255), 0.2), dpr)
    return board, True


def _arrangement(st, win):
    """(tablero de antes, tablero nuevo): cada drop da un orden nuevo de recortes."""
    arr = st.get("arr")
    if arr is None:
        arr = st["arr"] = [win.drop_t, 0]
    elif arr[0] != win.drop_t:
        arr[0], arr[1] = win.drop_t, arr[1] + 1
    return max(0, arr[1] - 1), arr[1]


def _put(p, pm, x, y, angle, scale, alpha, light):
    dpr = pm.devicePixelRatio()
    pw, ph = pm.width() / dpr, pm.height() / dpr
    p.setOpacity(clamp(alpha))
    if light or (abs(angle) < 0.05 and abs(scale - 1) < 0.002):
        pw, ph = pw * scale, ph * scale
        p.drawPixmap(QRectF(x - pw / 2, y - ph / 2, pw, ph), pm, QRectF(pm.rect()))
        return
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    p.scale(scale, scale)
    p.drawPixmap(QRectF(-pw / 2, -ph / 2, pw, ph), pm, QRectF(pm.rect()))
    p.restore()


def _thread(p, pins, sag, alpha, prog, h, light):
    """Hilo rojo que une las chinchetas por el contorno; cuelga en la estrofa y se tensa en el estribillo."""
    n = len(pins)
    if alpha <= 0.01 or n < 2 or prog <= 0:
        return
    p.setOpacity(clamp(alpha))
    p.setPen(QPen(THREAD, max(1.4, 0.0026 * h)))
    p.setBrush(Qt.NoBrush)
    upto = prog * n  # el drop lo vuelve a trazar chincheta a chincheta
    path = QPainterPath(pins[0])
    for j in range(int(upto) + 1):
        if j >= n:
            break
        a, b = pins[j], pins[(j + 1) % n]
        f = min(1.0, upto - j)
        if f <= 0:
            break
        mid = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2 + sag)
        if light or f < 1:
            path.lineTo(a + (b - a) * f)
        else:
            path.quadTo(mid, b)
    p.drawPath(path)
    p.setPen(Qt.NoPen)


def _room(win, st, p, now, pos, a, w, h, acc, light, dpr):
    """Escena: corcho (lejos) → recortes e hilo (medio) → recortes sueltos y lámpara (cerca) → velo."""
    board, ready = _scene(st, w, h, acc, light, dpr)
    dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop) if not light else (0.0, 0.0, 1.0)
    W = max(w, h)
    if light:
        p.drawPixmap(QPointF(-round(M * w), -round(M * h)), board)
    else:
        z = min(1.04, zoom)
        bw, bh = w * (1 + 2 * M) * z, h * (1 + 2 * M) * z
        p.drawPixmap(QRectF(w / 2 - bw / 2 + 0.3 * dx * W, h / 2 - bh / 2 + 0.3 * dy * W, bw, bh), board,
                     QRectF(board.rect()))
    if not ready:
        return
    dpos, st["last_pos"] = pos - st.get("last_pos", pos), pos  # corriente de los sueltos: fase acumulada
    if 0 < dpos < 0.1:
        st["drift"] = st.get("drift", 0.0) + dpos * (0.5 + 1.2 * a.energy) * (1 - 0.7 * a.outro)
    drift = st.get("drift", 0.0)
    d = now - win.drop_t
    strength = st.get("arc_drop", (0, 1.0))[1]
    s_old, s_new = _arrangement(st, win)
    clips = st["clips"]
    n = len(clips)
    old, new = ransom.clip_spots(s_old, n, round(w / h, 2)), ransom.clip_spots(s_new, n, round(w / h, 2))
    ox, oy = 0.6 * dx * W, 0.6 * dy * W
    cx, cy = 0.5 * w, 0.45 * h
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    pins, tapes = [], []
    for k, (pm, pin, corner, ttilt) in enumerate(clips):
        alpha = ransom.chorus_clip(a.chorus, k)
        f = ransom.fall(a.outro, k)
        alpha *= 1 - f
        if alpha <= 0.01:
            continue
        def at(t):  # sitio del recorte k t s tras el drop: hacia fuera desde el centro de la letra
            which, out, rot, sc = ransom.reorder(t, k, n)
            fx, fy = (old if which == "old" else new)[k]
            x, y = fx * w + ox, fy * h + oy
            if out > 0:
                vx, vy = x - cx, y - cy
                L = math.hypot(vx, vy) or 1.0
                x += vx / L * ransom.REACH * W * out * strength
                y += vy / L * ransom.REACH * W * out * strength
            return x, y + f * f * 0.8 * h, rot + f * (40 if k % 2 else -40), sc, out

        x, y, rot, sc, out = at(d)
        if not light and 0 < out < 1:  # estela del vuelo: dos copias que se quedan atrás
            for lag, ga in ((0.07, 0.16), (0.035, 0.32)):
                gx, gy, grot, gsc, _ = at(d - lag)
                _put(p, pm, gx, gy, grot, gsc, alpha * ga, light)
        _put(p, pm, x, y, rot, sc, alpha, light)
        if k % 3 != 2:
            pins.append(QPointF(x + pin.x(), y + pin.y()))
        if not light and out < 0.02:
            tapes.append((k, x + corner.x(), y + corner.y(), ttilt + rot, alpha))
    if tapes:  # golpe: aletean las cintas (el único canal fuerte del golpe)
        tp = st["tape"]
        for k, x, y, ang, alpha in tapes:
            flap = a.beat * (0.6 + 0.4 * ransom._hash(k, 51))
            _put(p, tp, x, y, ang + (28 if k % 2 else -28) * flap, 1 + 0.25 * flap, alpha * (0.8 + 0.2 * flap), light)
    t_alpha, prog = ransom.thread(d)
    if not light:
        p.setRenderHint(QPainter.Antialiasing)
    sag = 0.035 * h * (1 - a.chorus)
    _thread(p, pins, sag, t_alpha * (0.6 + 0.4 * a.chorus) * (1 - a.outro), prog, h, light)
    pp = st["pin"]
    pr = pp.width() / pp.devicePixelRatio() / 2
    p.setOpacity(1 - a.outro)
    for pt in pins:
        p.drawPixmap(QPointF(pt.x() - pr, pt.y() - pr), pp)
    for k, pm in enumerate(st["loose"]):  # primer plano (×1,3): recortes sueltos que se mueve la corriente
        bx, by = ((0.03, 0.86), (0.97, 0.2), (0.7, 1.0))[k]
        x = bx * w + 1.3 * dx * W + 0.02 * w * math.sin(0.5 * drift + 2 * k)
        y = by * h + 1.3 * dy * W + 0.025 * h * math.sin(0.37 * drift + k) + 0.3 * h * a.outro ** 2
        _put(p, pm, x, y, 15 * math.sin(0.23 * drift + k) + 20 * k - 10, 1.0, 0.85 * (1 - a.outro), light)
    if not light:  # la lámpara cuelga y oscila; en el estribillo entra una 2.ª luz del acento
        sway = 0.03 * w * math.sin(0.9 * pos)
        r = 0.75 * h
        kick = a.beat * (0.25 + 0.75 * a.lift)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity((0.09 + 0.07 * a.lift + 0.03 * kick) * (1 - a.outro))
        p.drawPixmap(QRectF(0.27 * w + sway + dx * W - r, -0.25 * h + dy * W - r * 0.4, 2 * r, 2 * r), st["lamp"],
                     QRectF(st["lamp"].rect()))
        if a.chorus > 0.01:
            p.setOpacity(0.10 * a.chorus * (1 - a.outro))
            p.drawPixmap(QRectF(0.82 * w - sway + dx * W - r, 0.75 * h + dy * W - r, 2 * r, 2 * r), st["lamp2"],
                         QRectF(st["lamp2"].rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if a.outro > 0.01:  # final: fluorescente fría y la sala se apaga
        p.setOpacity(0.07 * a.outro)
        p.fillRect(QRectF(0, 0, w, h), QColor(200, 222, 236))
        p.setOpacity(0.3 * a.outro)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0))
    dark = ransom.dim(d) * strength
    if dark > 0:  # recogida del drop
        p.setOpacity(dark)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0))
    fl = ransom.flash(d) * strength
    if fl > 0:  # impacto: fotocopia (detrás de la letra)
        p.setOpacity(fl)
        p.fillRect(QRectF(0, 0, w, h), QColor(255, 255, 255))
    avail = w - win.reserved
    p.setOpacity(0.32 + 0.25 * a.lift)  # velo detrás de la letra
    p.drawPixmap(QRectF(0.05 * avail, 0.17 * h, 0.9 * avail, 0.56 * h), st["veil"], QRectF(st["veil"].rect()))
    p.setOpacity(1.0)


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


def _line(win, st, li, end, w, h, acc):
    """Composición de la línea li (tiempos, aspecto y colocación de cada recorte), una vez."""
    cache = st.setdefault("lines", {})
    key = (li, w, h, win.reserved, acc)
    L = cache.get(key)
    if L is None:
        if len(cache) >= 6:
            cache.pop(next(iter(cache)))
        words = lyrics.words(win.lines[li][1])
        model = win.model[li] if 0 <= li < len(win.model) else None
        bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
        times = list(lyrics.word_times(win.lines, li)) if words else []
        times += [end] * (len(words) - len(times))
        ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
        tone = ransom.accent(color.duet([acc], CORK)) if model and model.get("agent") == "v2" else acc
        size = ransom.SIZE * h
        looks, widths = [], []
        for i, word in enumerate(words):
            k = li * 7 + i
            f, tilt, seed = ransom.look(k)
            s = size * (0.72 if bgs[i] else 1.0)
            looks.append((f, tilt, seed, s, NEWS if bgs[i] else ransom.paper(k, tone)))
            widths.append(_box(word, f, s)[1])
        spots, scale = ransom.layout(widths, size, w - win.reserved, h)
        L = cache[key] = {"words": words, "times": times, "ends": ends, "looks": looks, "spots": spots,
                          "scale": scale, "tone": tone}
    return L


def _pm(st, L, i, kind, dpr, light):
    """Pixmap del recorte i: 'live' en papel del acento (solo la que suena), 'sung' con su papel desaturado al 60 %
    y 'wait' en papel claro apagado."""
    cache = st.setdefault("words", {})
    f, tilt, seed, s, paper = L["looks"][i]
    if kind == "live":
        paper = L["tone"]
    elif kind == "sung":
        paper = ransom.desat(paper, 0.6)
    else:
        paper = color.mix(ransom.desat(paper, 0.6), PALE, 0.78)
    key = (L["words"][i], f, round(s * L["scale"], 1), paper, seed, dpr, light)
    pm = cache.get(key)
    if pm is None:
        if st["budget"] <= 0:  # ya se hornearon bastantes en este fotograma: saldrá en el siguiente
            return None
        st["budget"] -= 1
        if len(cache) >= 90:
            cache.pop(next(iter(cache)))
        pm = cache[key] = word_pixmap(L["words"][i], f, s * L["scale"], paper, seed, dpr, light)
    return pm


def _draw_line(st, p, L, pos, h, dpr, light, alpha, age, k_out):
    """Una línea: entra pegándose en ola (age) o se arranca entera (k_out); la que suena se despega al frente."""
    n = len(L["words"])
    front = []
    for i in range(n):
        f, tilt, seed, s, _ = L["looks"][i]
        _, x, y = L["spots"][i]
        em = s * L["scale"]
        side = 1 if seed % 2 else -1
        if k_out is not None:  # arrancada: sube, gira 10° y se va
            e = out_quint(k_out)
            y -= 0.35 * em * e
            rot, sc, a_in = tilt + side * 10 * k_out, 1 + 0.05 * k_out, 1.0
        else:
            u = ransom.enter(age, i, n)
            if u <= 0:
                continue
            e = out_quint(u)  # llega algo grande desde arriba y se aplasta contra el corcho
            y -= 0.3 * em * (1 - e)
            rot, sc, a_in = tilt + side * 6 * (1 - e), 1.12 - 0.12 * e, min(1.0, 3 * u)
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        lf = ransom.peel(tw, dur)
        a = alpha * a_in * ransom.word_alpha(tw, dur)
        on = clamp(tw / 0.10) if tw < dur else 1 - smooth((tw - dur) / ransom.COOL)
        l1 = clamp(lf)  # despegada: 1,15, girada 4° y en el papel del acento
        item = (i, x, y - 0.012 * h * max(0.0, lf), rot * (1 - l1) + side * ransom.SPIN * l1,
                sc * (1 + (ransom.GROW - 1) * lf), a, lf, on, "wait" if tw < dur else "sung")
        if lf > 0.01:
            front.append(item)
        else:
            _word(st, p, L, item, dpr, light)
    for item in front:  # la que suena, despegada y al frente con su sombra
        _word(st, p, L, item, dpr, light)
    p.setOpacity(1.0)


def _word(st, p, L, item, dpr, light):
    i, x, y, rot, sc, a, lf, on, base = item
    pm_on = _pm(st, L, i, "live", dpr, light) if on > 0 else None
    pm_off = _pm(st, L, i, base, dpr, light) if on < 1 else None
    pm_on, pm_off = pm_on or (pm_off if on > 0 else None), pm_off or (pm_on if on < 1 else None)
    ref = pm_on or pm_off
    if ref is None:
        return
    if not light and lf > 0.02:  # sombra del despegue: hasta 8 px por debajo
        d = ref.devicePixelRatio()
        pw, ph = ref.width() / d * sc, ref.height() / d * sc
        off = 8 * clamp(lf, 0, 1.1)
        p.setOpacity(clamp(lf) * a)
        p.drawPixmap(QRectF(x - pw * 0.56 + 0.4 * off, y - ph * 0.42 + off, pw * 1.12, ph * 1.12), _lift_shadow(st),
                     QRectF(0, 0, 96, 64))
    if pm_off is not None and on < 1:
        _put(p, pm_off, x, y, rot, sc, a * (1 - on if pm_on is not pm_off else 1), light)
    if pm_on is not None and on > 0 and pm_on is not pm_off:
        _put(p, pm_on, x, y, rot, sc, a * on, light)


def _polaroid(st, p, s, acc, w, h, avail, dpr, light):
    """Modo sin letra: la carátula en una polaroid con chincheta e hilo rojo, y tiras de periódico como barras."""
    side = round(min(0.3 * h, 0.27 * avail))
    pm = s.cover(side)
    d = side * (1 + 0.02 * s.beat)
    cx, cy = 0.81 * avail, 0.34 * h
    m = 0.07 * d
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    pin = QPointF(cx, cy - d / 2 - m * 0.4)
    p.setPen(QPen(QColor(190, 30, 34), max(1.5, 0.0035 * h)))
    p.setBrush(Qt.NoBrush)
    thread = QPainterPath(QPointF(0.56 * avail, -2))
    thread.quadTo(QPointF(0.64 * avail, pin.y() + 0.05 * h), pin)
    thread.quadTo(QPointF(0.93 * avail, pin.y() + 0.03 * h), QPointF(avail + 2, 0.02 * h))
    p.drawPath(thread)
    p.translate(cx, cy)
    p.rotate(5)
    frame = QRectF(-d / 2 - m, -d / 2 - m, d + 2 * m, d + 4.2 * m)
    p.fillRect(frame.translated(4, 7), QColor(0, 0, 0, 110))
    p.fillRect(frame, QColor(236, 230, 216))
    p.drawPixmap(QRectF(-d / 2, -d / 2, d, d), pm, QRectF(pm.rect()))
    p.resetTransform()
    head = _pin(h, dpr)
    vistas.blit(p, head, pin.x(), pin.y(), 1.6, s.level)
    s.pos = math.floor(s.pos * 12) / 12  # barras a 12 fps, como un collage animado
    n = 6 if light else 11
    bw, base = 1.1 * side / n, 0.86 * h
    papers = ((236, 230, 216), (214, 205, 184), acc)
    p.setOpacity(s.level)
    p.setPen(Qt.NoPen)
    for i, v in enumerate(s.levels(n)):
        x = cx - 0.55 * side + i * bw
        top = base - (0.03 + 0.19 * v) * h
        tooth = 0.008 * h * (1 if i % 2 else -1)
        strip = QPolygonF([QPointF(x + 1, top + tooth), QPointF(x + 0.5 * bw, top - tooth * 0.4),
                           QPointF(x + bw - 2, top + tooth * 0.3), QPointF(x + bw - 3, base), QPointF(x + 2, base - 3)])
        p.setBrush(QColor(*papers[i % 3]))
        p.drawPolygon(strip)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "ransom")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    acc = ransom.accent(tuple(win.rgb))
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    p.setOpacity(1.0)
    fresh = not st.get("boards")
    _room(win, st, p, now, pos, a, w, h, acc, light, dpr)
    st["budget"] = 0 if fresh else BAKES  # el primer fotograma solo hornea el corcho: sin tirón al abrir
    message = color.legible(acc, CORK)
    if vistas.status(win, p, message):
        return
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    if new < 0:
        win._message(p, "♪", rgb=message)
        return
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    s = vistas.solo(win, now)
    if s:  # los recortes se apartan a la izquierda (y encogen) para dejar la polaroid
        avail = w - win.reserved
        _polaroid(st, p, s, acc, w, h, avail, dpr, light)
        p.save()
        left = 0.81 * avail - 0.6 * min(0.3 * h, 0.27 * avail)
        k = 1 - s.level * (1 - min(0.8, (left - 0.42 * avail) / (0.43 * avail)))
        p.translate(avail * (0.5 - 0.1 * s.level), 0.45 * h)
        p.scale(k, k)
        p.translate(-avail / 2, -0.45 * h)
    if old >= 0 and a_old > 0.01:
        Lo = _line(win, st, idx[old], ends[old], w, h, acc)
        _draw_line(st, p, Lo, pos, h, dpr, light, a_old, 99.0, ransom.leave(a_old))
    if a_new > 0.001:
        Ln = _line(win, st, idx[new], ends[new], w, h, acc)
        _draw_line(st, p, Ln, pos, h, dpr, light, a_new, pos - t_in, None)
    if new + 1 < len(idx) and pos > times[new + 1] - 1.0 and st["budget"] > 0:  # precalienta la siguiente
        N = _line(win, st, idx[new + 1], ends[new + 1], w, h, acc)
        for i in range(len(N["words"])):
            if any(_pm(st, N, i, kd, dpr, light) is None for kd in ("wait", "live")):
                break
    if s:
        p.restore()
    p.setOpacity(1.0)

"""Cómic (pintura): página nocturna por capas, un bocadillo por línea y rótulos con contorno negro.

Capas (Alta): página lejana (paralaje 0,25) → ciudad y reflector (0,5) → estribillo: líneas cinéticas y viñeta
inclinada (0,6) → trama de las esquinas (1,3) → luz detrás del bocadillo → bocadillo y letra (quietos) → onomatopeya.
Drop: «página que se recompone» (blanco y negro, 4 viñetas a 12 fps, líneas cinéticas y trama que se expande).
Todo lo estático se hornea; la página y su versión en grises se hornean al principio, una capa por fotograma.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF, QRadialGradient, QTransform)

from . import arc, color, comic, kinetic, lyrics, vinyl, vistas
from .effects import clamp

WHITE, BLACK, INK = (255, 255, 255), (0, 0, 0), comic.INK
CREAM = (255, 248, 232)
RED = (226, 38, 32)
CY = 0.45  # centro del bocadillo (·alto); abajo queda la barra de controles
BAKES = 3  # horneados de palabra (o 1 de bocadillo = 2) por fotograma al prehornear la línea siguiente


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _poly(pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _path(pts):
    path = QPainterPath()
    path.addPolygon(_poly(pts))
    path.closeSubpath()
    return path


_TILES = {}


def _tile(rgb, alpha, step, r, dpr):
    """Tesela de la trama (rejilla al tresbolillo) con puntos de radio r, en caché."""
    key = (rgb, alpha, round(step, 1), round(r, 1), dpr)
    pm = _TILES.get(key)
    if pm is None:
        if len(_TILES) > 200:
            _TILES.pop(next(iter(_TILES)))
        tw, th = step, 2 * 0.87 * step
        pm, q = _pixmap(tw, th, dpr)
        q.setBrush(QColor(*rgb, alpha))
        for x, y in ((0, 0), (tw, 0), (0, th), (tw, th), (tw / 2, th / 2)):
            q.drawEllipse(QPointF(x, y), r, r)
        q.end()
        _TILES[key] = pm
    return pm


def _dots(q, rect, rgb, alpha, step, focus, reach, grow=1.0, bands=6):
    """Trama Ben-Day: puntos gordos en `focus` que menguan hasta desaparecer a la distancia `reach`.

    6 tamaños de punto en discos concéntricos (de fuera adentro, el grande tapa al pequeño) rellenos con una
    tesela opaca en una capa aparte, que se pega con la opacidad pedida: miles de puntos en pocas pasadas.
    """
    dpr = q.device().devicePixelRatio()
    layer, lq = _pixmap(rect.width(), rect.height(), dpr)
    lq.translate(-rect.left(), -rect.top())
    lq.setBrushOrigin(QPointF(0, 0))
    c = QPointF(*focus)
    for k in reversed(range(bands)):
        r = 0.62 * step * grow * (1 - (k + 0.5) / bands)
        if r <= 0.6:
            continue
        disk = QPainterPath()
        disk.addEllipse(c, reach * (k + 1) / bands, reach * (k + 1) / bands)
        lq.fillPath(disk, QBrush(_tile(rgb, 255, step, r, dpr)))
    lq.end()
    q.save()
    q.setOpacity(q.opacity() * alpha / 255)
    q.drawPixmap(rect.topLeft(), layer)
    q.restore()


def _rays(q, cx, cy, radius, rgb, alpha, n=18):
    """Rayos de cómic desde (cx, cy): un solo trazado, una sola pasada."""
    path = QPainterPath()
    for k in range(n):
        a, da = 2 * math.pi * k / n, math.pi / n * 0.8
        path.addPolygon(_poly([(cx, cy), (cx + radius * math.cos(a), cy + radius * math.sin(a)),
                               (cx + radius * math.cos(a + da), cy + radius * math.sin(a + da))]))
        path.closeSubpath()
    q.save()
    q.setRenderHint(QPainter.Antialiasing, False)  # rayos sin suavizado: 5× más rápidos y no se nota
    q.fillPath(path, QColor(*rgb, alpha))
    q.restore()


def _frame(q, pts, fill, paint_inside, rim=(150, 140, 185, 90), width=1.5):
    """Viñeta: relleno, contenido recortado y marco de tinta."""
    path = _path(pts)
    q.save()
    q.setClipPath(path)
    q.fillRect(path.boundingRect(), QColor(*fill))
    if paint_inside:
        paint_inside(path.boundingRect())
    q.restore()
    q.setPen(QPen(QColor(*rim), width))
    q.setBrush(Qt.NoBrush)
    q.drawPath(path)
    q.setPen(Qt.NoPen)


def _skyline(q, r, base, rnd, lit=True, rows=(0.28, 0.02)):
    """Dos filas de azoteas (lejana y cercana) con depósitos de agua y ventanas encendidas."""
    for far, mix in zip((True, False), rows):
        x = r.left()
        while x < r.right():
            bw = r.width() * rnd.uniform(0.05, 0.11)
            bh = r.height() * (rnd.uniform(0.30, 0.62) if far else rnd.uniform(0.14, 0.40))
            top = r.bottom() - bh
            q.setBrush(QColor(*color.mix(INK, base, mix)) if isinstance(mix, float) else QColor(*mix))
            q.drawRect(QRectF(x, top, bw, bh))
            if rnd.random() < 0.3:
                q.drawRect(QRectF(x + bw / 2 - 1, top - 0.08 * r.height(), 2, 0.08 * r.height()))
            elif not far and rnd.random() < 0.3:  # depósito de agua neoyorquino
                tw = 0.35 * bw
                q.drawRect(QRectF(x + 0.3 * bw, top - 0.07 * r.height(), tw, 0.05 * r.height()))
                q.drawPolygon(_poly([(x + 0.3 * bw - 2, top - 0.07 * r.height()), (x + 0.3 * bw + tw / 2,
                                     top - 0.10 * r.height()), (x + 0.3 * bw + tw + 2, top - 0.07 * r.height())]))
            if lit and not far:
                q.setBrush(QColor(255, 214, 110, 200))
                for wy in range(int(top) + 7, int(r.bottom()) - 6, 11):
                    for wx in range(int(x) + 6, int(x + bw) - 7, 10):
                        if rnd.random() < 0.28:
                            q.drawRect(wx, wy, 4, 5)
            x += bw + 1


def _city_frame(w, h):
    g = 0.016 * h
    return [(g, g), (0.66 * w, g), (0.61 * w, 0.36 * h), (g, 0.39 * h)]


def _sky(q, r, T, step):
    """Cielo de la viñeta de la ciudad: degradado, luna con halo y trama."""
    sky = QLinearGradient(0, r.top(), 0, r.bottom())
    sky.setColorAt(0, QColor(*color.mix(INK, T.page1, 0.15)))
    sky.setColorAt(1, QColor(*color.mix(INK, T.page1, 0.62)))
    q.fillRect(r, sky)
    mx, my, mr = r.left() + 0.20 * r.width(), r.top() + 0.40 * r.height(), 0.22 * r.height()
    halo = QRadialGradient(mx, my, 3.2 * mr)
    halo.setColorAt(0, QColor(255, 240, 200, 90))
    halo.setColorAt(1, QColor(255, 240, 200, 0))
    q.setBrush(halo)
    q.drawEllipse(QPointF(mx, my), 3.2 * mr, 3.2 * mr)
    _dots(q, QRectF(mx - 3 * mr, my - 3 * mr, 6 * mr, 6 * mr), color.mix(T.page1, WHITE, 0.45), 110, step, (mx, my),
          3 * mr)
    q.setBrush(QColor(255, 244, 205))
    q.drawEllipse(QPointF(mx, my), mr, mr)
    q.setBrush(QColor(233, 214, 170))
    for dx, dy, s in ((0.3, -0.2, 0.24), (-0.25, 0.25, 0.18), (0.25, 0.4, 0.11)):
        q.drawEllipse(QPointF(mx + dx * mr, my + dy * mr), s * mr, s * mr)
    q.setBrush(QColor(0, 0, 0, 60))  # sombra del terminador: la luna con volumen
    q.drawEllipse(QPointF(mx + 0.35 * mr, my + 0.2 * mr), 0.9 * mr, 0.9 * mr)


def _page(w, h, m, T, light, dpr):
    """La página (con margen m para el paralaje): viñetas apagadas (S ≤ 0,45) con trama al ~10 %, cielo de la
    ciudad y viñeteado horneado."""
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.fillRect(QRectF(0, 0, w + 2 * m, h + 2 * m), QColor(*INK))
    q.translate(m, m)
    rnd = random.Random(5)
    g = 0.016 * h
    step = max(7.0, h * (0.022 if light else 0.013))
    p1, p2 = T.page1, T.page2
    y1, y2 = 0.36 * h, 0.70 * h

    def tone(rgb, f, fx, fy, reach):
        return (color.mix(INK, rgb, f),
                lambda r: _dots(q, r, color.mix(rgb, WHITE, 0.25), 60, step,
                                (r.left() + fx * r.width(), r.top() + fy * r.height()), reach * max(r.width(), r.height())))

    def city(r):
        _sky(q, r, T, step)
        if light:  # Ligera: la ciudad va dentro de la página (sin paralaje)
            _skyline(q, r, p1, random.Random(9))

    _frame(q, _city_frame(w, h), INK, city)

    def burst(r):
        _rays(q, r.center().x() + 0.12 * r.width(), r.center().y(), w * 0.5, color.mix(p2, WHITE, 0.2), 40)
        _dots(q, r, INK, 170, step, (r.right(), r.top()), 0.8 * r.width())

    _frame(q, [(0.66 * w + g, g), (w - g, g), (w - g, y1 - 0.04 * h), (0.61 * w + g, y1)], color.mix(INK, p2, 0.40),
           burst)
    _frame(q, [(g, y1 + 0.03 * h + g), (0.30 * w, y1 + g), (0.24 * w, y2), (g, y2 - 0.02 * h)],
           *tone(p2, 0.26, 0.0, 1.0, 1.0))
    _frame(q, [(0.30 * w + g, y1 + g), (w - g, y1 - 0.04 * h + g), (w - g, y2 + 0.03 * h), (0.24 * w + g, y2)],
           *tone(p1, 0.20, 1.0, 0.0, 0.75))
    _frame(q, [(g, y2 - 0.02 * h + g), (0.40 * w, y2 + g), (0.44 * w, h - g), (g, h - g)],
           *tone(p1, 0.28, 0.0, 1.0, 0.9))

    def rain(r):
        for _ in range(16 if light else 40):
            x, y = rnd.uniform(r.left(), r.right()), rnd.uniform(r.top(), r.bottom())
            ln = rnd.uniform(0.05, 0.16) * w
            q.setBrush(QColor(*color.mix(p2, WHITE, 0.4), rnd.randint(30, 80)))
            q.drawPolygon(_poly([(x, y), (x + ln, y - ln * 0.22), (x + 3, y + 3)]))

    _frame(q, [(0.40 * w + g, y2 + g), (w - g, y2 + 0.03 * h + g), (w - g, h - g), (0.44 * w + g, h - g)],
           color.mix(INK, p2, 0.22), rain)
    vg = QRadialGradient(0.5 * w, CY * h, 0.8 * max(w, h))  # luz de lectura en el centro, bordes en penumbra
    vg.setColorAt(0, QColor(0, 0, 0, 20))
    vg.setColorAt(0.6, QColor(0, 0, 0, 70))
    vg.setColorAt(1, QColor(0, 0, 0, 150))
    q.fillRect(QRectF(0, 0, w, h), vg)
    q.end()
    return pm


# --- capas secundarias: una por fotograma tras el primero ---

def _city_layer(w, h, T, dpr):
    """Azoteas de la viñeta de la ciudad (capa media, paralaje 0,5); con aire para moverse."""
    pts = _city_frame(w, h)
    r = _path(pts).boundingRect().adjusted(-30, 0, 30, 0)
    pm, q = _pixmap(r.width(), r.height(), dpr)
    _skyline(q, QRectF(0, 0, r.width(), r.height()), T.page1, random.Random(9))
    q.end()
    return pm, r.left(), r.top()


def _beam(h, dpr):
    L = 0.55 * h
    pm, q = _pixmap(0.5 * L, L, dpr)
    g = QLinearGradient(0, L, 0, 0)
    g.setColorAt(0, QColor(255, 246, 200, 150))
    g.setColorAt(1, QColor(255, 246, 200, 0))
    q.setBrush(g)
    q.drawPolygon(_poly([(0.25 * L - 4, L), (0.25 * L + 4, L), (0.5 * L, 0), (0, 0)]))
    q.setBrush(QColor(255, 250, 220, 60))
    q.drawEllipse(QPointF(0.25 * L, 0.06 * L), 0.16 * L, 0.05 * L)
    q.end()
    return pm


def _speed_lines(w, h, avail, T, dpr):
    """Líneas de velocidad del estribillo, radiales hacia el bocadillo (con aire para la vibración)."""
    m = 8
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    cx, cy = avail / 2 + m, CY * h + m
    rnd = random.Random(11)
    far = math.hypot(avail, h)
    for k in range(72):
        a = 2 * math.pi * (k + rnd.random()) / 72
        ca, sa = math.cos(a), math.sin(a) * 0.8
        inner, half = far * rnd.uniform(0.26, 0.38), rnd.uniform(1.5, 6.0)
        q.setBrush(QColor(*color.mix(T.accent, WHITE, 0.7), rnd.randint(110, 210)))
        q.drawPolygon(_poly([(cx + inner * ca, cy + inner * sa), (cx + far * ca - half * sa, cy + far * sa + half * ca),
                             (cx + far * ca + half * sa, cy + far * sa - half * ca)]))
    q.end()
    return pm


def _inset(w, h, T, dpr):
    """Viñeta inclinada del estribillo (detalle de acción): rayos del acento, trama y marco de tinta."""
    pw, ph = 0.30 * w, 0.30 * h
    pm, q = _pixmap(pw + 40, ph + 40, dpr)
    q.translate((pw + 40) / 2, (ph + 40) / 2)
    q.rotate(-6)
    pts = [(-pw / 2, -ph / 2), (pw / 2, -ph / 2 + 6), (pw / 2 - 8, ph / 2), (-pw / 2 + 4, ph / 2 - 4)]
    q.translate(8, 10)
    q.fillPath(_path(pts), QColor(0, 0, 0, 160))
    q.translate(-8, -10)
    _frame(q, pts, color.mix(INK, T.bubble2, 0.75), lambda r: (
        _rays(q, 0.25 * pw, 0, pw, color.mix(T.accent, WHITE, 0.3), 70, 16),
        _dots(q, r, INK, 160, max(7.0, 0.012 * h), (r.right(), r.bottom()), 0.9 * pw)), rim=CREAM + (255,), width=5)
    q.setPen(QPen(QColor(*BLACK), 2.5))
    q.setBrush(Qt.NoBrush)
    q.drawPath(_path(pts))
    q.end()
    return pm


def _glow(avail, h, T, dpr):
    """Luz del acento detrás del bocadillo (ilumina la página alrededor de la letra)."""
    rw, rh = round(0.62 * avail), round(0.48 * h)
    pm, q = _pixmap(2 * rw, 2 * rh, dpr)
    g = QRadialGradient(rw, rh, rw)
    g.setColorAt(0, QColor(*T.accent, 120))
    g.setColorAt(0.5, QColor(*T.accent, 40))
    g.setColorAt(1, QColor(*T.accent, 0))
    q.setTransform(QTransform().translate(rw, rh).scale(1, rh / rw).translate(-rw, -rh))
    q.setBrush(g)
    q.drawEllipse(QPointF(rw, rh), rw, rw)
    q.end()
    return pm


def _near(w, h, m, T, dpr):
    """Trama gruesa en las 4 esquinas, delante de la página (paralaje 1,3): 4 piezas, no una pantalla entera."""
    R = 0.30 * h
    step = max(10.0, 0.026 * h)
    out = []
    for fx, fy, rgb in ((0, 0, T.page2), (1, 1, T.page1), (1, 0, T.page1), (0, 1, T.page2)):
        pm, q = _pixmap(R + m, R + m, dpr)
        _dots(q, QRectF(0, 0, R + m, R + m), color.mix(rgb, WHITE, 0.3), 70, step, (fx * (R + m), fy * (R + m)), R)
        q.end()
        out.append((pm, -m + fx * (w + m - R), -m + fy * (h + m - R)))
    return out


def _gray(st, dpr):
    """Página (con la ciudad) en blanco y negro: el congelado del drop."""
    pm = QPixmap(st["page"].size())
    pm.setDevicePixelRatio(dpr)
    q = QPainter(pm)
    q.drawPixmap(0, 0, st["page"])
    city = st.get("city")
    if city:
        q.drawPixmap(QPointF(city[1] + st["m"], city[2] + st["m"]), city[0])
    q.end()
    img = pm.toImage().convertToFormat(QImage.Format_Grayscale8).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    out = QPixmap.fromImage(img)
    out.setDevicePixelRatio(dpr)
    return out


def _sepia(st, w, h, avail, dpr):
    """Final: la página en grises virada a sepia y con los bordes en penumbra (se funde con a.outro)."""
    pm = QPixmap(st["gray"])
    pm.setDevicePixelRatio(dpr)
    m = st["m"]
    q = QPainter(pm)
    q.setCompositionMode(QPainter.CompositionMode_Multiply)
    q.fillRect(QRectF(0, 0, w + 2 * m, h + 2 * m), QColor(255, 205, 140))
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    vg = QRadialGradient(m + avail / 2, m + CY * h, 0.75 * max(avail, h))
    vg.setColorAt(0, QColor(0, 0, 0, 0))
    vg.setColorAt(0.55, QColor(0, 0, 0, 40))
    vg.setColorAt(1, QColor(0, 0, 0, 220))
    q.fillRect(QRectF(0, 0, w + 2 * m, h + 2 * m), vg)
    q.end()
    return pm


def _drop_panel(k, pts, w, h, T, dpr):
    """Una de las 4 viñetas del drop (horneada en su caja): splash, velocidad, trama y ciudad a contraluz."""
    box = _path(pts).boundingRect()
    pm, q = _pixmap(box.width() + 4, box.height() + 4, dpr)
    q.translate(2 - box.left(), 2 - box.top())
    step = max(8.0, 0.016 * h)
    far = math.hypot(w, h)

    def inside(r):
        c = r.center()
        if k == 0:  # splash: rayos rojos sobre amarillo
            _rays(q, r.right(), r.bottom(), far, RED, 255, 22)
            _dots(q, r, BLACK, 60, step, (r.right(), r.bottom()), far * 0.6)
        elif k == 1:  # velocidad: estelas blancas sobre la 2.ª voz
            rnd = random.Random(3)
            for _ in range(46):
                x, y = rnd.uniform(r.left(), r.right()), rnd.uniform(r.top(), r.bottom())
                ln = rnd.uniform(0.08, 0.25) * w
                q.setBrush(QColor(*CREAM, rnd.randint(70, 190)))
                q.drawPolygon(_poly([(x, y), (x + ln, y - ln * 0.30), (x + 2, y + 4)]))
        elif k == 2:  # trama gorda del acento
            _rays(q, r.right(), r.top(), far, color.mix(T.accent, WHITE, 0.25), 60, 26)
            _dots(q, r, color.mix(T.accent, WHITE, 0.2), 230, 1.6 * step, (r.right(), r.top()), 0.9 * r.width())
        else:  # ciudad en silueta negra contra el amarillo, con luna blanca
            q.setBrush(QColor(*CREAM))
            q.drawEllipse(QPointF(c.x() + 0.18 * r.width(), r.top() + 0.32 * r.height()), 0.12 * r.height(),
                          0.12 * r.height())
            _skyline(q, QRectF(r.left(), r.top() + 0.25 * r.height(), r.width(), 0.75 * r.height()), INK,
                     random.Random(17), lit=False, rows=(color.mix(INK, comic.YELLOW, 0.35), INK))

    fills = (color.mix(comic.YELLOW, RED, 0.15), color.mix(INK, T.bubble2, 0.85), color.mix(INK, T.bubble, 0.7),
             comic.YELLOW)
    _frame(q, pts, fills[k], inside, rim=CREAM + (255,), width=4)
    q.setPen(QPen(QColor(*BLACK), 3))
    q.setBrush(Qt.NoBrush)
    q.drawPath(_path(pts))
    q.end()
    return pm, box.left() - 2, box.top() - 2


def _bake_next(st, w, h, avail, T, light, dpr):
    """Hornea la siguiente capa secundaria que falte (una por fotograma): nunca en mitad del drop."""
    todo = ([] if light else ["city", "beam", "speed", "inset", "glow", "near", "wave"]) + \
        ["gray", "sepia"] + [f"drop{k}" for k in range(4)] + [f"ono{k}" for k in range(len(comic.ONOMATOPEIAS))]
    for key in todo:
        if key in st:
            continue
        if key == "city":
            st[key] = _city_layer(w, h, T, dpr)
        elif key == "beam":
            st[key] = _beam(h, dpr)
        elif key == "speed":
            st[key] = _speed_lines(w, h, avail, T, dpr)
        elif key == "inset":
            st[key] = _inset(w, h, T, dpr)
        elif key == "glow":
            st[key] = _glow(avail, h, T, dpr)
        elif key == "near":
            st[key] = _near(w, h, st["m"], T, dpr)
        elif key == "wave":
            st[key] = _wave(h, dpr)
        elif key == "gray":
            st[key] = _gray(st, dpr)
        elif key == "sepia":
            st[key] = _sepia(st, w, h, avail, dpr)
        elif key.startswith("drop"):
            k = int(key[4:])
            pts, way = comic.drop_panels(w, h)[k]
            st[key] = _drop_panel(k, pts, w, h, T, dpr) + (way,)
        else:
            k = int(key[3:])
            st[key] = _star(0.13 * h, comic.YELLOW, T.bubble2, comic.ONOMATOPEIAS[k], dpr, 21 + k)
        return


def _wave(h, dpr):
    """Trama amarilla en disco (la que se expande desde la palabra en la cola del drop)."""
    R = 0.9 * h
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    path = QPainterPath()
    path.addEllipse(QPointF(R, R), R, R)
    q.setClipPath(path)
    _dots(q, QRectF(0, 0, 2 * R, 2 * R), comic.YELLOW, 255, max(10.0, 0.024 * h), (R, R), R)
    q.end()
    return pm


# --- escena ---

def _scene_back(win, p, st, now, pos, w, h, avail, a, light, T, dage):
    """Página, ciudad, reflector, sepia del final, estribillo y trama cercana (por detrás del bocadillo)."""
    m = st["m"]
    frozen = comic.gray(dage) and "gray" in st
    page = st["gray"] if frozen else st["page"]
    if light:
        p.drawPixmap(-m, -m, page)
        if a.outro > 0.01 and "sepia" in st:
            p.setOpacity(a.outro)
            p.drawPixmap(-m, -m, st["sepia"])
            p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * 0.22 * (1 - a.lift))))
        return 0.0, 0.0
    M = max(w, h)
    dx, dy, _ = arc.camera(pos, a.lift, a.beat, a.drop)
    dx, dy = dx * M, dy * M
    kick = a.beat * (0.25 + 0.75 * a.lift)
    sx, sy = round(0.25 * dx), round(0.25 * dy + 0.004 * h * kick)  # traslación entera: camino rápido de Qt
    p.drawPixmap(sx - m, sy - m, page)
    if frozen:
        return dx, dy
    city = st.get("city")
    if city:  # azoteas (paralaje 0,5) y reflector, recortados a la viñeta de la ciudad
        p.save()
        p.setClipPath(_path([(sx + x, sy + y) for x, y in _city_frame(w, h)]))
        cpm, cx0, cy0 = city
        p.drawPixmap(round(sx + cx0 + 0.25 * dx), round(sy + cy0 + 0.25 * dy), cpm)
        beam = st.get("beam")
        if beam:
            p.translate(sx + 0.50 * w + 0.25 * dx, sy + 0.36 * h)
            p.rotate(comic.beacon(pos, a.lift))
            bw, bh = beam.width() / beam.devicePixelRatio(), beam.height() / beam.devicePixelRatio()
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.setOpacity(min(1.0, 0.35 + 0.45 * a.lift))
            p.drawPixmap(QRectF(-bw / 2, -bh, bw, bh), beam, QRectF(beam.rect()))
        p.restore()
        p.setOpacity(1.0)
    if a.outro > 0.01 and "sepia" in st:  # final: la página se desatura a sepia
        p.setOpacity(a.outro)
        p.drawPixmap(sx - m, sy - m, st["sepia"])
        p.setOpacity(1.0)
    if a.lift < 0.95:
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * 0.22 * (1 - a.lift))))
    if a.chorus > 0.01 and "speed" in st:  # estribillo: líneas cinéticas que vibran a 12 fps y viñeta inclinada
        n = comic.poses(pos)
        rnd = random.Random(n)
        jx, jy = rnd.randint(-4, 4), rnd.randint(-4, 4)
        p.setOpacity(min(1.0, (0.55 + 0.25 * a.energy + 0.2 * kick) * a.chorus * (1 - a.outro)))
        p.drawPixmap(round(-8 + 0.6 * dx) + jx, round(-8 + 0.6 * dy) + jy, st["speed"])
        ins = st.get("inset")
        if ins:
            k = comic.poses(clamp(a.chorus) * 0.33)  # entra deslizando en 4 poses
            off = (1, 0.5, 0.15, 0.0)[min(3, k)]
            p.setOpacity(a.chorus * (1 - a.outro))
            p.drawPixmap(round(0.04 * avail - off * 0.4 * avail + 0.6 * dx), round(0.62 * h + 0.6 * dy), ins)
    p.setOpacity(1.0 - 0.7 * a.outro)
    for pm, x, y in st.get("near", ()):
        p.drawPixmap(round(x + 1.3 * dx), round(y + 1.3 * dy), pm)
    p.setOpacity(1.0)
    return dx, dy


def _drop_scene(p, st, dage, w, h, word_xy, light, T):
    """Momento firma (por detrás del bocadillo): 4 viñetas a 12 fps, líneas cinéticas y trama que se expande."""
    s = comic.slide(dage)
    if s:
        off, alpha = s
        if off == 0:
            p.setOpacity(alpha)
            p.fillRect(QRectF(0, 0, w, h), QColor(*INK))
        for k in range(4):
            pan = st.get(f"drop{k}")
            if pan:
                pm, x0, y0, (ux, uy) = pan
                p.setOpacity(alpha)
                p.drawPixmap(QPointF(x0 + ux * off * 0.55 * w, y0 + uy * off * 0.55 * h), pm)
    if light or word_xy is None:
        return
    wx, wy = word_xy
    kl = comic.kinetic_lines(dage)
    if kl:  # líneas cinéticas radiales desde la palabra activa; nuevas en cada pose (un trazado, sin suavizado)
        rnd = random.Random(comic.poses(dage))
        far = 0.75 * math.hypot(w, h)
        path = QPainterPath()
        for k in range(40):
            a = 2 * math.pi * (k + rnd.random()) / 40
            ca, sa = math.cos(a), math.sin(a)
            inner, half = far * rnd.uniform(0.30, 0.45), rnd.uniform(2.0, 7.0)
            ox, oy = wx + far * ca, wy + far * sa
            path.addPolygon(_poly([(wx + inner * ca, wy + inner * sa), (ox - half * sa, oy + half * ca),
                                   (ox + half * sa, oy - half * ca)]))
            path.closeSubpath()
        p.save()
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setOpacity(kl)
        p.fillPath(path, QColor(*CREAM, 210))
        p.restore()
    wv = comic.wave(comic.poses(dage) * comic.POSE)
    if wv and "wave" in st:
        sc, alpha = wv
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # trama de puntos: sin remuestreo suave
        vistas.blit(p, st["wave"], wx, wy, sc, alpha)
        p.restore()
    p.setOpacity(1.0)


# --- letra ---

def _font(px, italic=False):
    f = QFont("Impact")
    f.setStyleHint(QFont.SansSerif)
    f.setPixelSize(max(8, round(px)))
    f.setLetterSpacing(QFont.PercentageSpacing, 104)
    f.setItalic(italic)
    return f


def _letters(text, px, fill, dpr, italic=False):
    """Rótulo con contorno negro grueso y sombra de tinta; pad vertical para que no se corten las tildes."""
    font = _font(px, italic)
    fm = QFontMetricsF(font)
    stroke = max(3.0, 0.14 * px)
    pad = max(6, math.ceil(0.22 * px)) + math.ceil(stroke / 2)
    top = max(fm.ascent(), -fm.tightBoundingRect("ÁÉÍÓÚÑ").top())  # Impact pone las tildes por encima del ascent
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, top + fm.descent() + 2 * pad + 0.06 * px, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + top), font, text)
    pen = QPen(QColor(*BLACK), stroke, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    q.translate(0.045 * px, 0.06 * px)
    q.strokePath(path, pen)
    q.translate(-0.045 * px, -0.06 * px)
    q.strokePath(path, pen)
    q.fillPath(path, QColor(*fill))
    q.end()
    return pm


def _word_pms(st, text, px, fills, dpr, italic, force=True):
    """(pendiente, cantada, viva) en caché con tope; sin force devuelve None si ya no queda presupuesto."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), fills, dpr, italic)
    out = cache.get(key)
    if out is None:
        if not force and st.get("baked", 0) >= BAKES:
            return None
        st["baked"] = st.get("baked", 0) + 1
        if len(cache) > 110:  # la más antigua fuera (nunca clear entero: tirones al cambiar de línea)
            cache.pop(next(iter(cache)))
        out = cache[key] = tuple(_letters(text, px, f, dpr, italic) for f in fills)
    return out


def _panel(pw, ph, rgb, deg, tail, light, dpr, seed, pulse=False):
    """El bocadillo ya girado: sombra, filo crema, relleno con luz arriba, rayos, trama y tinta.

    Con pulse, solo la trama un 15 % más gorda, que se funde con el golpe (se hornea aparte). El interior se
    pinta recto (rápido) y se recorta a la silueta; solo el resultado se gira.
    """
    rnd = random.Random(seed)
    j = lambda: rnd.uniform(-7, 7)
    x, y = pw / 2, ph / 2
    body = _path([(-x + j(), -y + j()), (x + j(), -y + j()), (x + j(), y + j()), (-x + j(), y + j())])
    tx = tail * 0.28 * pw
    shape = body.united(_path([(tx - 26, y - 14), (tx + 26, y - 14), (tx + tail * 40, y + 40)]))
    step = 13 if light else 9
    fw, fh = pw + 40, ph + 100  # lienzo recto con el centro del cuerpo en (fw/2, fh/2)
    box = QRectF(0, 0, fw, fh)
    dark = color.mix(rgb, BLACK, 0.62)

    def flat(paint):
        pm, q = _pixmap(fw, fh, dpr)
        paint(q)
        q.setCompositionMode(QPainter.CompositionMode_Clear)  # borra lo que queda fuera de la silueta
        q.translate(fw / 2, fh / 2)
        outside = QPainterPath()
        outside.addRect(QRectF(-fw, -fh, 2 * fw, 2 * fh))
        q.fillPath(outside.subtracted(shape), QColor(0, 0, 0, 255))
        q.end()
        return pm

    def inside(q):
        fill = QLinearGradient(0, fh / 2 - y, 0, fh / 2 + y)  # luz desde arriba: el bocadillo tiene volumen
        fill.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.10)))
        fill.setColorAt(1, QColor(*color.mix(rgb, BLACK, 0.25)))
        q.fillRect(box, fill)
        _rays(q, fw / 2, fh / 2, 0.55 * math.hypot(fw, fh), color.mix(rgb, WHITE, 0.40), 26, 22)
        _dots(q, box, dark, 215, step, (fw / 2 + x, fh / 2 + y), 0.62 * pw)
        _dots(q, box, color.mix(rgb, WHITE, 0.50), 90, step, (fw / 2 - x, fh / 2 - y), 0.48 * pw)
        q.fillRect(QRectF(0, 0, fw, fh / 2 - 0.34 * ph), QColor(255, 255, 255, 34))  # brillo de tinta arriba

    def rotated(src, outline):
        rad = math.radians(abs(deg))
        mw = 2 * math.ceil((fw * math.cos(rad) + fh * math.sin(rad) + 40) / 2)  # par: centro en píxel entero
        mh = 2 * math.ceil((fh * math.cos(rad) + fw * math.sin(rad) + 40) / 2)
        pm, q = _pixmap(mw, mh, dpr)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.translate(mw / 2, mh / 2)
        q.rotate(deg)
        if outline:
            q.translate(11, 13)
            q.fillPath(shape, QColor(0, 0, 0, 170))
            q.translate(-11, -13)
            q.strokePath(shape, QPen(QColor(*CREAM), 16, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.drawPixmap(QPointF(-fw / 2, -fh / 2), src)
        if outline:
            q.strokePath(shape, QPen(QColor(*BLACK), 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.end()
        return pm

    if pulse:
        return rotated(flat(lambda q: _dots(q, box, dark, 235, step * 1.15, (fw / 2 + x, fh / 2 + y), 0.70 * pw,
                                            1.15)), False)
    return rotated(flat(inside), True)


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


def _line(win, st, idx, end, w, h, T, light, dpr, force=True):
    """Bocadillo de la línea idx: maqueta una vez; bocadillo y palabras se hornean con presupuesto (force = ya)."""
    lines = st.setdefault("lines", {})
    L = lines.get(idx)
    if L is None:
        while len(lines) > 4:  # quita la más antigua, nunca todas
            lines.pop(next(iter(lines)))
        L = lines[idx] = _layout(win, idx, end, w, h, T, light)
    if L["panel"] is None:
        if not force and st.get("baked", 0) >= BAKES - 1:
            return L
        st["baked"] = st.get("baked", 0) + 2
        L["panel"] = _panel(L["pw"], L["ph"], L["fill"], L["deg"], L["tail"], light, dpr, idx)
    for i, (t, b) in enumerate(zip(L["words"], L["bgs"])):
        if L["pms"][i] is None:
            pms = _word_pms(st, t, L["px"], L["bgfills"] if b else L["fills"], dpr, b, force)
            if pms is None:
                return L
            L["pms"][i] = pms
    if L["pulse"] is None and st.get("baked", 0) < BAKES - 1:  # el pulso del golpe, cuando sobre presupuesto
        st["baked"] = st.get("baked", 0) + 2
        L["pulse"] = _panel(L["pw"], L["ph"], L["fill"], L["deg"], L["tail"], light, dpr, idx, True)
    return L


def _layout(win, idx, end, w, h, T, light):
    words = [x.upper() for x in lyrics.words(win.lines[idx][1])]
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    fill = T.bubble2 if agent == "v2" else T.bubble
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    room = 0.80 * avail
    px = comic.SIZE * h
    scale = [0.72 if b else 1.0 for b in bgs]
    while True:  # 1 o 2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(px))
        widths = [fm.horizontalAdvance(t) * s for t, s in zip(words, scale)]
        space = 0.30 * px
        rows = vinyl.split_rows(widths, space, room)
        if rows is not None or px <= comic.SIZE_FLOOR * h:
            break
        px = max(comic.SIZE_FLOOR * h, px * 0.92)
    fit = [min(1.0, room / wd) if wd else 1.0 for wd in widths]  # una palabra enorme se encoge, no se sale
    scale = [s * f for s, f in zip(scale, fit)]
    widths = [wd * f for wd, f in zip(widths, fit)]
    if rows is None:
        rows = kinetic.wrap(widths, space, room)
    lh = 1.12 * px
    spots = [(0.0, 0.0)] * len(words)
    for r, row in enumerate(rows):
        x = -(sum(widths[i] for i in row) + space * (len(row) - 1)) / 2
        for i in row:
            spots[i] = (x + widths[i] / 2, (r - (len(rows) - 1) / 2) * lh + (0.12 * px if bgs[i] else 0))
            x += widths[i] + space
    inner = max((sum(widths[i] for i in row) + space * (len(row) - 1) for row in rows), default=0)
    pw = min(0.92 * avail, max(0.46 * avail, inner + 1.3 * px))
    ph = min(0.60 * h, max(0.30 * h, len(rows) * lh + 0.11 * h))
    # pendientes en blanco al 70 % sobre el bocadillo, cantadas en crema y la que suena en amarillo
    pend = color.mix(fill, WHITE, 0.70)
    fills = (pend, CREAM, T.pop)
    bgfills = (color.mix(fill, WHITE, 0.62), color.mix(fill, CREAM, 0.85), color.mix(T.pop, WHITE, 0.3))
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    return {"panel": None, "pulse": None, "pw": pw, "ph": ph, "deg": 0.0 if light else comic.tilt(idx),
            "fill": fill, "tail": 1 if agent == "v2" else -1, "words": words, "bgs": bgs, "fills": fills,
            "bgfills": bgfills, "pms": [None] * len(words), "spots": spots, "scale": scale, "px": px,
            "times": times, "ends": ends, "box": (inner / 2 + 0.25 * px, len(rows) * lh / 2 + 0.2 * px)}


def _active(L, pos):
    """Índice de la palabra que suena (o la siguiente en anticipación), o None."""
    for i, t in enumerate(L["times"][:len(L["spots"])]):
        if -comic.ANTIC <= pos - t < L["ends"][i] - t:
            return i
    return None


def _bubble(p, L, cx, cy, pos, scale=1.0, turn=0.0, alpha=1.0, age=None, beat=0.0):
    """Bocadillo y letra. age = tiempo desde la entrada (palabras que aparecen en ola) o None si ya entró."""
    p.save()
    p.translate(cx, cy)
    if scale != 1.0 or turn:
        p.rotate(turn)
        p.scale(scale, scale)
    vistas.blit(p, L["panel"], 0, 0, alpha=alpha)
    if beat > 0.02 and L["pulse"] is not None:  # golpe: la trama Ben-Day del bocadillo engorda un 15 %
        vistas.blit(p, L["pulse"], 0, 0, alpha=alpha * beat)
    if L["deg"]:
        p.rotate(L["deg"])
    n = len(L["spots"])
    cur = []
    for i, (x, y) in enumerate(L["spots"]):
        if i >= len(L["times"]) or L["pms"][i] is None:
            continue
        a, k0 = (1.0, 1.0) if age is None else comic.enter(i, n, age)
        if a <= 0:
            continue
        tw = pos - L["times"][i]
        fill, live, jump, k = comic.word(tw, L["ends"][i] - L["times"][i])
        pend, sung, lit = L["pms"][i]
        if live > 0 or jump:  # la viva (y la que se prepara) va al final, por encima de sus vecinas
            room = min(1.0, 2.0 * L["px"] * sung.devicePixelRatio() / sung.width())  # las largas crecen menos
            cur.append((x, y - jump * L["px"], (1 + (k - 1) * room) * L["scale"][i] * k0, fill, live,
                        pend if tw < 0 else sung, lit, a))
        else:
            vistas.blit(p, pend if tw < 0 else sung, x, y, L["scale"][i] * k0, alpha * a)
    for x, y, k, fill, live, base, lit, a in cur:
        r = vistas.blit(p, base, x, y, k, alpha * a)
        if fill > 0:  # el amarillo entra de izquierda a derecha
            p.setOpacity(alpha * a * live)
            p.drawPixmap(QRectF(r.x(), r.y(), r.width() * fill, r.height()), lit,
                         QRectF(0, 0, lit.width() * fill, lit.height()))
    p.restore()


def _star(radius, fill, core, text, dpr, seed):
    """Estallido en estrella con onomatopeya (girada −8°), horneado."""
    side = 2 * radius + 24
    pm, q = _pixmap(side, side, dpr)
    q.translate(side / 2, side / 2)
    for k, rgb in ((1.0, fill), (0.68, core)):
        poly = _poly([(x * radius * k, y * radius * k * 0.82) for x, y in comic.star(13, 0.66, seed)])
        q.setBrush(QColor(*rgb))
        q.setPen(QPen(QColor(*BLACK), 7 if k == 1.0 else 3, Qt.SolidLine, Qt.RoundCap, Qt.MiterJoin))
        q.drawPolygon(poly)
    label = _letters(text, radius * 0.52, CREAM, dpr)
    lw = label.width() / dpr
    fit = min(1.0, 1.45 * radius / lw)
    q.rotate(-8)
    q.scale(fit, fit)
    q.drawPixmap(QPointF(-lw / 2, -label.height() / dpr / 2), label)
    q.end()
    return pm


def _solo_spot(s, w, h, avail):
    """(lado, centro de la carátula, centro del bocadillo, ancho máximo del bocadillo): al lado; estrecho, debajo."""
    if avail >= 1.2 * h:
        return min(0.36 * h, 0.30 * avail), (0.19 * avail, 0.40 * h), (0.645 * avail, CY * h), 0.66 * avail
    return min(0.30 * h, 0.30 * avail), (0.5 * avail, 0.21 * h), (0.5 * avail, 0.57 * h), 0.92 * avail


def _solo(p, s, side, cx, cy, h, T, light):
    """Sin letra: carátula en una viñeta girada con líneas cinéticas que crecen con la música."""
    pm = s.cover(round(side))
    side *= 1 + 0.025 * s.beat
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.translate(cx, cy)
    n = 20 if light else 40
    r0 = side * 0.76
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*CREAM, 210))
    for i, v in enumerate(s.levels(n)):
        a = 2 * math.pi * ((i * 7) % n + 0.5) / n  # repartidos: graves y agudos salteados
        r1 = r0 + (0.02 + 0.13 * v) * h
        half = 0.022
        p.drawPolygon(_poly(((r0 * math.cos(a), r0 * math.sin(a)),
                             (r1 * math.cos(a - half), r1 * math.sin(a - half)),
                             (r1 * math.cos(a + half), r1 * math.sin(a + half)))))
    p.rotate(-4)
    m = 0.04 * side
    r = QRectF(-side / 2, -side / 2, side, side)
    p.fillRect(r.adjusted(-m + 7, -m + 9, m + 7, m + 9), QColor(*INK))
    p.fillRect(r.adjusted(-m, -m, m, m), QColor(*CREAM))
    p.drawPixmap(r, pm, QRectF(pm.rect()))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(*BLACK), max(3.0, 0.028 * side), Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
    p.drawRect(r)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "comic")
    st["baked"] = 0
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    rgb = tuple(win.rgb)
    T = comic.tones(rgb)
    avail = w - win.reserved
    key = (w, h, dpr, win.reserved, rgb, light)
    if st.get("key") != key:
        for k in [k for k in st if k not in ("lf_key", "lf")]:
            del st[k]
        st["key"], st["m"] = key, round(0.025 * max(w, h)) + 2
        st["page"] = _page(w, h, st["m"], T, light, dpr)
        st["baked"] = BAKES
    dage = now - win.drop_t
    if not 0 <= dage < comic.DROP:  # nunca hornear en mitad del drop
        _bake_next(st, w, h, avail, T, light, dpr)
    p.setOpacity(1.0)
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing, not light)
    message = color.legible(T.accent, INK)
    cx, cy = round(avail / 2), round(CY * h)  # enteros: Qt pega sin remuestrear
    if not win.snap or not win.lines or win.in_gap() or win.snap.get("ad"):
        _scene_back(win, p, st, now, pos, w, h, avail, a, light, T, dage)
        vistas.status(win, p, message)
        return
    idx, times, ends = _filtered(win, st)
    old, new, a_old, a_new, t_in = comic.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    Ln = _line(win, st, idx[new], ends[new], w, h, T, light, dpr) if new >= 0 and a_new > 0.001 else None
    word_xy = None
    if Ln is not None:  # sitio de la palabra activa en pantalla (origen del momento firma)
        i = _active(Ln, pos)
        x, y = Ln["spots"][i] if i is not None else (0.0, 0.0)
        r = math.radians(Ln["deg"])
        word_xy = (cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r))
    _scene_back(win, p, st, now, pos, w, h, avail, a, light, T, dage)
    if 0 <= dage < comic.DROP:
        _drop_scene(p, st, dage, w, h, word_xy, light, T)
    if not light and "glow" in st and Ln is not None:  # luz del acento detrás del bocadillo
        vistas.blit(p, st["glow"], cx, cy, 1.0, (0.30 + 0.40 * a.lift + 0.10 * a.beat) * (1 - 0.6 * a.outro) * a_new)
    s = vistas.solo(win, now)
    fit = 1.0  # sin letra: el bocadillo se aparta de la carátula y, si hace falta, se achica
    if s:
        side, (vx, vy), (bx_, by_), room = _solo_spot(s, w, h, avail)
        _solo(p, s, side, vx, vy, h, T, light)
        if Ln is not None:
            fit = 1 - (1 - min(1.0, room / Ln["pw"])) * s.level
        cx += round((bx_ - cx) * s.level)
        cy += round((by_ - cy) * s.level)
    if new < 0:
        win._message(p, "♪", rgb=message)
    else:
        if old >= 0 and a_old > 0.01:  # la vieja sale entera hacia la izquierda, girando, sin asomar
            Lo = _line(win, st, idx[old], ends[old], w, h, T, light, dpr)
            k = 1 - math.sqrt(a_old)
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            _bubble(p, Lo, cx - k * 0.30 * avail, cy, pos, fit * (1 - 0.06 * k), 0.0 if light else -6 * k, a_old)
        if Ln is not None:
            age = pos - t_in
            pop, turn = comic.stamp(age)
            settled = pop * fit == 1.0 and not turn
            p.setRenderHint(QPainter.SmoothPixmapTransform, not light and settled)
            _bubble(p, Ln, cx, cy, pos, pop * fit, 0.0 if light else turn * (1 if Ln["deg"] > 0 else -1), a_new,
                    age if age < 1.0 else None, a.beat * (0.4 + 0.6 * a.lift))
        if new + 1 < len(idx) and pos > times[new + 1] - 1.0:  # prehornea la siguiente con lo que sobre
            _line(win, st, idx[new + 1], ends[new + 1], w, h, T, light, dpr, force=False)
    o = comic.ono(dage)
    if o and Ln is not None:  # onomatopeya dentro del margen, sin tocar la letra
        pm = st.get(f"ono{(st.setdefault('drops', {}).setdefault(win.drop_t, len(st['drops']))) % 4}")
        if pm:
            bx, by = Ln["box"]
            ox, oy, r = comic.ono_spot((cx - bx - 12, cy - by - 12, cx + bx + 12, cy + by + 12), 0.13 * h, avail, h)
            vistas.blit(p, pm, ox, oy, o[0] * r / (0.13 * h), o[1])
    f = comic.flash(dage)
    if f:
        p.setOpacity(f)
        p.fillRect(QRectF(0, 0, w, h), QColor(*WHITE))
    p.setOpacity(1.0)

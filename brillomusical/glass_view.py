"""Vitral (pintura): catedral por capas y letra en paneles de vidrio emplomados sobre una banda de plomo.

Capas (paralaje con arc.camera): piedra lejana ×0,28 → vidriera y rosetón ×0,55 → haces de luz ×0,8 → suelo ×1 →
polvo delante ×1,3. La letra no se mueve con la cámara. Todo horneado; por fotograma solo se vuelcan imágenes.
Drop: el sol aparece tras el rosetón, que gira un paso de su simetría y proyecta manchas de color.
"""
import functools
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)

from . import arc, color, effects, glass, kinetic, lyrics, neon, vistas

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
FONTS = ("Gabriola", "Palatino Linotype", "Georgia")
BAKES = 1  # palabras nuevas (3 estados, ~3 ms) como mucho por fotograma al prehornear
REF = "ÁÉÍÓÚÑbdfhgjpqy"  # caja común de los paneles: con tildes de mayúsculas y descendentes


@functools.lru_cache(maxsize=32)
def _font(px):
    for name in FONTS:
        f = QFont(name)
        if QFontInfo(f).family().startswith(name.split()[0]):
            break
    f.setPixelSize(max(8, px))
    return f


def _pixmap(w, h, dpr, fill=Qt.transparent):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(fill)
    return pm


def _painter(pm):
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    return q


def _c(rgb, a=255):
    return QColor(rgb[0], rgb[1], rgb[2], max(0, min(255, round(a))))


def _arch(cx, half, top, spring, bottom):
    """Arco apuntado (ojival): jambas rectas hasta `spring` y dos curvas que se juntan en punta."""
    p = QPainterPath(QPointF(cx - half, bottom))
    p.lineTo(cx - half, spring)
    k = spring - top
    p.cubicTo(cx - half, spring - 0.55 * k, cx - 0.5 * half, top + 0.18 * k, cx, top)
    p.cubicTo(cx + 0.5 * half, top + 0.18 * k, cx + half, spring - 0.55 * k, cx + half, spring)
    p.lineTo(cx + half, bottom)
    p.closeSubpath()
    return p


def _poly(pts):
    p = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        p.lineTo(*q)
    p.closeSubpath()
    return p


def _circle(x, y, r):
    p = QPainterPath()
    p.addEllipse(QPointF(x, y), r, r)
    return p


def _shade(c, rnd, spread=0.3):
    k = rnd.uniform(-spread, spread)
    return color.mix(c, WHITE if k > 0 else BLACK, abs(k) * (0.6 if k > 0 else 1.0))


def _margin(w, h):
    return math.ceil(0.024 * max(w, h))


def _petals(light):
    return 8 if light else 12


# --- vidriera ---

def _window(avail, h, acc, light):
    """Piezas [(path, color)] y tracería [(path, grosor)] de la vidriera sin el rosetón, y su contorno."""
    rnd = random.Random(7)
    cx = avail / 2
    half = min(0.485 * avail, 0.86 * h)
    sill = glass.SILL * h
    outer = _arch(cx, half, -0.04 * h, 0.40 * h, sill)
    pieces, bars = [], [(outer, 0.022 * h)]

    def add(path, c, clip=None):
        if clip is not None:
            path = path.intersected(clip)
        if not path.isEmpty():
            pieces.append((path, c))

    # cielo de la ojiva: vidrios en abanico alrededor del rosetón, más oscuros hacia fuera
    ry, rr0, rays = glass.ROSE_Y * h, glass.ROSE_R * h, 16 if light else 26
    radii = [rr0 * 0.95, 1.45 * rr0, 2.1 * rr0, 2.9 * rr0, 3.9 * rr0, math.hypot(half, sill)]
    for j, (r0, r1) in enumerate(zip(radii, radii[1:])):
        for i in range(rays):
            a0, a1 = (i + 0.5 * (j % 2)) * 2 * math.pi / rays, (i + 1 + 0.5 * (j % 2)) * 2 * math.pi / rays
            quad = [(cx + q * math.cos(a), ry + q * math.sin(a)) for q, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))]
            add(_poly(quad), color.mix(_shade(glass.glass_color(rnd, acc), rnd), BLACK, 0.42 + 0.06 * j), outer)

    # lancetas: cenefa de piezas pequeñas, paño de vidrios y un medallón
    n = 5 if light else 7
    lw = 2 * half / n
    for i in range(n):
        x = cx - half + (i + 0.5) * lw
        edge = abs(i - (n - 1) / 2) / ((n - 1) / 2)
        top = h * (0.50 - 0.13 * edge)
        lan = _arch(x, 0.45 * lw, top, top + 0.10 * h, sill - 0.012 * h).intersected(outer)
        inner = _arch(x, 0.31 * lw, top + 0.04 * h, top + 0.12 * h, sill - 0.035 * h).intersected(outer)
        band = lan.subtracted(inner)
        m = 6 if light else 11
        border = glass.CATHEDRAL[i % 4]
        for j in range(m):
            y0 = top + (sill - top) * j / m
            for side, sx in enumerate((x - lw / 2, x)):
                c = glass.AMBER if (j + side + i) % 3 == 0 else border
                add(_poly(((sx, y0), (sx + lw / 2, y0), (sx + lw / 2, y0 + (sill - top) / m),
                           (sx, y0 + (sill - top) / m))), color.mix(_shade(c, rnd, 0.25), BLACK, 0.25), band)
        for quad in glass.grid(x - 0.31 * lw, top + 0.04 * h, x + 0.31 * lw, sill - 0.035 * h,
                               2, 4 if light else 8, 0.22, 11 + i):
            add(_poly(quad), _shade(glass.glass_color(rnd, acc), rnd, 0.3), inner)
        my, mr = 0.73 * h, 0.2 * lw
        add(_poly(((x, my - 1.5 * mr), (x + mr, my), (x, my + 1.5 * mr), (x - mr, my))),
            acc if i % 3 == 1 else glass.RUBY)
        bars.append((lan, 0.012 * h))
    return pieces, bars, outer


def _rose_pieces(cx, cy, r, acc, light):
    """Rosetón con simetría exacta de `pétalos` (cada anillo de un color): al girar un paso queda idéntico."""
    petals = _petals(light)
    step = 2 * math.pi / petals

    def polar(a, rr):
        return cx + rr * math.cos(a), cy + rr * math.sin(a)

    def sector(a0, a1, r0, r1):
        pts = [polar(a0 + (a1 - a0) * k / 6, r1) for k in range(7)]
        pts += [polar(a1 - (a1 - a0) * k / 6, r0) for k in range(7)]
        return _poly(pts)

    out = []  # (path, color, anillo)
    for i in range(petals):
        a = i * step - math.pi / 2
        out.append((sector(a, a + step, 0.74 * r, 0.95 * r), glass.COBALT, 2))
        out.append((_circle(*polar(a + step / 2, 0.80 * r), 0.105 * r), glass.AMBER, 2))
    for i in range(petals):
        a = i * step - math.pi / 2
        out.append((sector(a - step / 2, a + step / 2, 0.30 * r, 0.62 * r), color.mix(glass.COBALT, BLACK, 0.45), 1))
        tip, root = polar(a, 0.73 * r), polar(a, 0.27 * r)
        petal = QPainterPath(QPointF(*root))
        petal.quadTo(QPointF(*polar(a - step * 0.72, 0.56 * r)), QPointF(*tip))
        petal.quadTo(QPointF(*polar(a + step * 0.72, 0.56 * r)), QPointF(*root))
        out.append((petal, glass.RUBY, 1))
        heart = QPainterPath(QPointF(*polar(a, 0.40 * r)))
        heart.quadTo(QPointF(*polar(a - step * 0.3, 0.53 * r)), QPointF(*polar(a, 0.64 * r)))
        heart.quadTo(QPointF(*polar(a + step * 0.3, 0.53 * r)), QPointF(*polar(a, 0.40 * r)))
        out.append((heart, acc, 1))
        out.append((sector(a, a + step, 0.11 * r, 0.29 * r), glass.VERDIGRIS, 0))
    out.append((_circle(cx, cy, 0.12 * r), color.mix(acc, WHITE, 0.35), 0))
    bars = [(_circle(cx, cy, 0.97 * r), 0.022), (_circle(cx, cy, 0.73 * r), 0.006)]
    return out, bars


def _fill_pieces(q, pieces, lead, rose_c=None):
    """Vidrios con su plomo: degradado en diagonal (o radial desde el centro en el rosetón, que gira)."""
    pen = QPen(_c(glass.LEAD), lead, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    for path, c, *_ in pieces:
        b = path.boundingRect()
        if rose_c is None:
            g = QLinearGradient(b.topLeft(), b.bottomRight())
        else:
            g = QRadialGradient(rose_c[0], rose_c[1], rose_c[2])
        g.setColorAt(0, _c(color.mix(c, WHITE, 0.28)))
        g.setColorAt(0.45, _c(c))
        g.setColorAt(1, _c(color.mix(c, BLACK, 0.38)))
        q.fillPath(path, g)
        q.strokePath(path, pen)


def _bars(q, bars):
    for path, width in bars:  # tracería de piedra y plomo grueso
        q.strokePath(path, QPen(QColor(44, 37, 46), width + 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.strokePath(path, QPen(_c(glass.LEAD), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def _lit_layer(q, pieces, bars, lead, k):
    """Los mismos vidrios encendidos (más claros), sin plomo: se suman encima con Plus."""
    for path, c, *_ in pieces:
        q.fillPath(path, _c(color.mix(c, WHITE, k)))
    q.setCompositionMode(QPainter.CompositionMode_Clear)
    for path, *_ in pieces:
        q.strokePath(path, QPen(Qt.black, lead))
    for path, width in bars:
        q.strokePath(path, QPen(Qt.black, width))
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _scene(w, h, avail, acc, light, dpr):
    """Capas horneadas: piedra, vidriera, vidriera encendida (½), rosetón y anillos, suelo, haces, sprites."""
    m = _margin(w, h)
    lead = max(1.5, 0.0055 * h)
    # lejos: piedra con sillares y viñeta
    far = _pixmap(w + 2 * m, h + 2 * m, dpr, _c(glass.STONE))
    q = _painter(far)
    q.translate(m, m)
    rnd = random.Random(19)
    bh = h / 12
    for j in range(-1, 14):
        q.fillRect(QRectF(-m, j * bh, w + 2 * m, 2), QColor(22, 19, 26))
        x = rnd.uniform(-m, bh)
        while x < w + m:
            q.fillRect(QRectF(x, j * bh, 2, bh), QColor(22, 19, 26))
            q.fillRect(QRectF(x + 2, j * bh + 2, bh * 2, bh - 2), QColor(255, 240, 220, rnd.randint(0, 7)))
            x += bh * rnd.uniform(1.6, 2.8)
    vig = QRadialGradient(avail / 2, 0.45 * h, 0.75 * max(w, h))
    vig.setColorAt(0.35, QColor(0, 0, 0, 0))
    vig.setColorAt(1, QColor(0, 0, 0, 200))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), vig)
    q.end()

    # medio: vidriera (sin rosetón, que va aparte porque gira)
    pieces, bars, outer = _window(avail, h, acc, light)
    cx, cy, r = avail / 2, glass.ROSE_Y * h, glass.ROSE_R * h
    mid = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q = _painter(mid)
    q.translate(m, m)
    q.fillPath(outer, _c(glass.LEAD))
    _fill_pieces(q, pieces, lead)
    _bars(q, bars)
    q.fillPath(_circle(cx, cy, 0.97 * r), _c(glass.LEAD))
    q.fillPath(outer, QColor(0, 0, 0, 95))  # la vidriera no compite con la letra
    q.fillRect(QRectF(-m, 0.38 * h, w + 2 * m, 0.50 * h), _calm())  # y en la franja de la letra, un 35 % menos
    q.end()
    lit = _pixmap(w + 2 * m, h + 2 * m, dpr / 2)
    q = _painter(lit)
    q.translate(m, m)
    _lit_layer(q, pieces, bars, lead, 0.3)
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    q.fillRect(QRectF(-m, 0.38 * h, w + 2 * m, 0.50 * h), _calm())
    q.end()

    # rosetón y anillos encendidos, centrados en su pixmap
    rp, rbars = _rose_pieces(r, r, r, acc, light)
    rbars = [(p_, k * h) for p_, k in rbars]
    rose = _pixmap(2 * r, 2 * r, dpr)
    q = _painter(rose)
    q.fillPath(_circle(r, r, 0.97 * r), _c(glass.LEAD))
    _fill_pieces(q, rp, lead, (r, r, r))
    _bars(q, rbars)
    q.end()
    rings = []
    for group in ([(0, 1, 2)] if light else [(0,), (1,), (2,)]):
        pm = _pixmap(2 * r, 2 * r, dpr)
        q = _painter(pm)
        _lit_layer(q, [x for x in rp if x[2] in group], rbars, lead, 0.35)
        q.end()
        rings.append(pm)

    # cerca: suelo de losas en fuga con charcos de color de la vidriera
    sill = glass.SILL * h
    top = sill - 0.01 * h
    fl = _pixmap(w + 2 * m, h + m - top, dpr)
    q = _painter(fl)
    q.translate(m, -top)
    g = QLinearGradient(0, sill, 0, h)
    g.setColorAt(0, QColor(30, 24, 32))
    g.setColorAt(1, QColor(6, 5, 8))
    q.fillRect(QRectF(-m, sill, w + 2 * m, h + m - sill), g)
    q.setPen(Qt.NoPen)
    half = min(0.485 * avail, 0.86 * h)
    for i in range(7):
        c = (glass.COBALT, glass.RUBY, acc, glass.AMBER, glass.VERDIGRIS, glass.COBALT, glass.RUBY)[i]
        x = cx + (cx - half + (i + 0.5) * 2 * half / 7 - cx) * 1.35
        rg = QRadialGradient(QPointF(0, 0), 1)
        rg.setColorAt(0, _c(c, 60))
        rg.setColorAt(1, _c(c, 0))
        q.save()
        q.translate(x, sill + (h - sill) * 0.45)
        q.scale(half / 6, (h - sill) * 0.42)
        q.setBrush(rg)
        q.drawEllipse(QPointF(0, 0), 1, 1)
        q.restore()
    q.setPen(QPen(QColor(0, 0, 0, 170), 2))
    for k in range(-14, 15):
        q.drawLine(QPointF(cx + k * h * 0.11, sill), QPointF(cx + k * h * 0.11 * 2.1, h + m))
    for t in (0.22, 0.52, 0.9):
        q.drawLine(QPointF(-m, sill + (h - sill) * t), QPointF(w + m, sill + (h - sill) * t))
    q.fillRect(QRectF(-m, sill - 0.008 * h, w + 2 * m, 0.014 * h), QColor(36, 29, 38))  # alféizar
    q.fillRect(QRectF(-m, sill - 0.008 * h, w + 2 * m, 1.5), QColor(96, 80, 92))
    q.end()

    # haces de luz que bajan en diagonal de las lancetas al suelo (cálidos, sin tinte de la carátula)
    shafts = _pixmap(w, h, dpr / 2)
    q = _painter(shafts)
    q.setPen(Qt.NoPen)
    for i in range(5):
        x0 = cx - half * 0.8 + i * half * 0.4
        sw = 0.05 * h + 0.02 * h * (i % 2)
        g = QLinearGradient(0, 0.5 * h, 0, h)
        warm = (255, 226, 180)
        g.setColorAt(0, _c(warm, 0))
        g.setColorAt(0.25, _c(warm, 46))
        g.setColorAt(1, _c(warm, 10))
        q.setBrush(g)
        q.drawPolygon([QPointF(x0, 0.5 * h), QPointF(x0 + sw, 0.5 * h),
                       QPointF(x0 + sw * 2.4 + 0.22 * h, h), QPointF(x0 + 0.22 * h, h)])
    q.end()

    # banda de plomo bajo la letra: velo oscuro con filos de plomo, bordes laterales suaves
    band = _pixmap(256, 64, 1.0)
    q = _painter(band)
    g = QLinearGradient(0, 0, 0, 64)
    for t, a in ((0, 0), (0.12, 235), (0.88, 235), (1, 0)):
        g.setColorAt(t, QColor(5, 4, 7, a))
    q.fillRect(QRectF(0, 0, 256, 64), g)
    for y in (7, 56):
        q.fillRect(QRectF(0, y, 256, 2), QColor(70, 58, 70, 200))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    g = QLinearGradient(0, 0, 256, 0)
    for t, a in ((0, 0), (0.12, 255), (0.88, 255), (1, 0)):
        g.setColorAt(t, QColor(0, 0, 0, a))
    q.fillRect(QRectF(0, 0, 256, 64), g)
    q.end()

    S = {"m": m, "far": far, "mid": mid, "lit": lit, "rose": rose, "rings": rings, "floor": fl, "floor_y": top,
         "shafts": shafts, "band": band, "mote": _radial(WHITE), "sun": _radial((255, 236, 200))}
    if light:  # Ligera: todo en una imagen, sin paralaje
        flat = QPixmap(far)
        q = QPainter(flat)
        q.drawPixmap(0, 0, mid)
        q.drawPixmap(QRectF(m + cx - r, m + cy - r, 2 * r, 2 * r), rose, QRectF(rose.rect()))
        q.drawPixmap(QPointF(0, top), fl)
        q.setCompositionMode(QPainter.CompositionMode_Plus)
        q.setOpacity(0.5)
        q.drawPixmap(QRectF(m, m, w, h), shafts, QRectF(shafts.rect()))
        q.end()
        S["flat"] = flat
    return S


def _calm():
    """Franja de la letra: 35 % menos de luz en el centro, con bordes suaves (se hornea, nunca por fotograma)."""
    g = QLinearGradient(0, 0.38 * 720, 0, 0.88 * 720)
    g.setCoordinateMode(QLinearGradient.ObjectMode)
    g.setStart(0, 0)
    g.setFinalStop(0, 1)
    for t, a in ((0, 0), (0.25, 89), (0.8, 89), (1, 0)):
        g.setColorAt(t, QColor(0, 0, 0, a))
    return g


def _radial(c):
    pm = _pixmap(64, 64, 1.0)
    q = _painter(pm)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(color.mix(c, WHITE, 0.6), 255))
    g.setColorAt(0.35, _c(c, 120))
    g.setColorAt(1, _c(c, 0))
    q.fillRect(pm.rect(), g)
    q.end()
    return pm


def _beam(c):
    """Haz: trapecio que se abre hacia abajo, con bordes suaves (horneado pequeño, se estira)."""
    pm = _pixmap(96, 128, 1.0)
    q = _painter(pm)
    q.setPen(Qt.NoPen)
    g = QLinearGradient(0, 0, 0, 128)
    g.setColorAt(0, _c(c, 58))
    g.setColorAt(0.75, _c(c, 26))
    g.setColorAt(1, _c(c, 0))
    q.setBrush(g)
    for k in range(5):
        d = k * 4
        q.drawPolygon([QPointF(24 + d, 0), QPointF(72 - d, 0), QPointF(96 - d, 128), QPointF(d, 128)])
    q.end()
    return pm


def _sprite(st, kind, c):
    key = (kind, c)
    pm = st.get(key)
    if pm is None:
        pm = st[key] = _beam(c) if kind == "beam" else _radial(c)
    return pm


# --- letra ---

def _metrics(px):
    font = _font(round(px))
    fm = QFontMetricsF(font)
    return font, fm, fm.tightBoundingRect(REF)


def _size(text, px):
    """(ancho, alto, margen) del panel de una palabra, sin hornearlo."""
    _, fm, ref = _metrics(px)
    return fm.horizontalAdvance(text) + 0.40 * px, ref.height() + 0.18 * px, max(2.0, 0.06 * px)


def _panel(text, px, tint, dpr, state):
    """Panel emplomado con la palabra. off: vidrio oscuro y letra tenue; on: encendido desde atrás, letra negra;
    sung: vidrio del color a media luz y letra clara. Las tildes caben: la caja usa REF."""
    font, fm, ref = _metrics(px)
    w, h, m = _size(text, px)
    pm = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q = _painter(pm)
    shape = _arch(m + w / 2, w / 2, m, m + 0.13 * px, m + h)
    if state == "sung":  # cantada: vidrio a media luz con la misma letra oscura (al enfriarse no se cruzan letras)
        glow = color.legible(color.mix(glass.STONE, tint, 0.55), glass.INK, 3.4)
        g = QLinearGradient(m, m, m, m + h)
        g.setColorAt(0, _c(color.mix(glow, WHITE, 0.12)))
        g.setColorAt(1, _c(color.mix(glow, BLACK, 0.12)))
        ink = glass.INK
    elif state == "on":
        glow = color.legible(tint, glass.INK, 8)
        g = QRadialGradient(QPointF(m + w * 0.45, m + h * 0.5), max(w, h) * 0.62)
        g.setColorAt(0, _c(color.mix(glow, WHITE, 0.5)))
        g.setColorAt(0.6, _c(glow))
        g.setColorAt(1, _c(color.mix(glow, tint, 0.6)))
        ink = glass.INK
    else:
        glow = color.mix(glass.STONE, tint, 0.20)
        g = QLinearGradient(m, m, m, m + h)
        g.setColorAt(0, _c(color.mix(glow, WHITE, 0.08)))
        g.setColorAt(1, _c(color.mix(glow, BLACK, 0.35)))
        ink = color.legible(color.mix(tint, WHITE, 0.3), glow, 3.4)
    sk = max(2.0, 0.055 * px)  # plomo: el mismo arco un poco mayor debajo (rellenos, no trazos: hornea 3× antes)
    q.fillPath(_arch(m + w / 2, w / 2 + sk / 2, m - sk / 2, m + 0.13 * px, m + h + sk / 2), _c(glass.LEAD))
    q.fillPath(shape, g)
    q.setPen(QPen(QColor(255, 255, 255, 70 if state == "on" else 20), max(1.0, 0.045 * px)))  # reflejo soplado
    q.drawLine(QPointF(m + w * 0.08, m + h * 0.6), QPointF(m + min(w * 0.3, h * 0.45), m + 0.2 * px))
    q.setFont(font)
    q.setPen(_c(ink))
    x, y = m + 0.20 * px, m + 0.09 * px - ref.top()
    for dx in (0.0, max(0.5, 0.012 * px)):  # dos pasadas: engorda el trazo fino de Gabriola
        q.drawText(QPointF(x + dx, y), text)
    q.end()
    return pm


def word_pms(st, text, px, tint, dpr, force=False):
    """(off, on, sung) de una palabra; None si este fotograma ya horneó BAKES (salvo force)."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), tint, dpr)
    out = cache.get(key)
    if out is not None or (not force and st.get("baked", 0) >= BAKES):
        return out
    st["baked"] = st.get("baked", 0) + 1
    if len(cache) >= 90:  # la más antigua fuera (nunca clear entero: daría tirones)
        cache.pop(next(iter(cache)))
    out = cache[key] = tuple(_panel(text, px, tint, dpr, s) for s in ("off", "on", "sung"))
    return out


def _ends(win, st):
    """Inicios y fines de todas las líneas, una vez por letra (las vacías acaban donde empiezan)."""
    c = st.get("ends")
    if c is None or c[0] is not win.lines:
        times = [t for t, _ in win.lines]
        ends = []
        for i, (t, text) in enumerate(win.lines):
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            m = win.model[i] if i < len(win.model) else None
            if not lyrics.words(text):
                ends.append(t)
            elif m and m.get("end", 0) > t:
                ends.append(m["end"])
            else:
                ends.append(nxt)
        c = st["ends"] = (win.lines, times, ends)
    return c[1], c[2]


def _line(win, st, idx, w, h, acc, v2):
    """Composición de la línea idx, una vez: tamaño, filas, sitio de cada panel y tiempos."""
    key = ("line", idx, w, h, win.reserved, acc)
    out = st.get(key)
    if out is not None:
        return out
    for k in [k for k in st if isinstance(k, tuple) and k[0] == "line" and abs(k[1] - idx) > 2]:
        del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    tint = v2 if model and model["agent"] == "v2" else acc
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    avail = w - win.reserved
    px = glass.SIZE * h
    while True:  # 1-2 filas partidas cerca del 55 %; si no caben, letra un 8 % más pequeña
        sizes = [_size(x, px) for x in words]
        widths = [s[0] * (0.74 if b else 1.0) for s, b in zip(sizes, bgs)]
        space = 0.08 * px
        rows = neon.rows(widths, space, 0.9 * avail)
        if rows is not None or px <= 0.05 * h:
            break
        px *= 0.92
    fit = [min(1.0, 0.9 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge sola
    widths = [x * f for x, f in zip(widths, fit)]
    if rows is None:
        rows = kinetic.wrap(widths, space, 0.9 * avail)[:3]
    ph = sizes[0][1] if sizes else px
    lh = ph + 0.12 * px
    top = glass.CENTER * h - lh * len(rows) / 2 + lh / 2
    top = min(top, 0.95 * h - lh * len(rows) + lh / 2)
    boxes = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            boxes[i] = (x + widths[i] / 2, top + r * lh, (0.74 if bgs[i] else 1.0) * fit[i])
            x += widths[i] + space
    times = lyrics.word_times(win.lines, idx)
    _, ends_all = _ends(win, st)
    end = ends_all[idx]
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px, "words": words, "boxes": boxes, "bgs": bgs, "tint": tint, "times": times,
                     "ends": ends, "cy": glass.CENTER * h if not rows else top + lh * (len(rows) - 1) / 2,
                     "bh": lh * len(rows) + 0.45 * px, "avail": avail}
    return out


def _words(win, st, L, pos, dpr, alpha, t0, force):
    """Paneles visibles de la línea: [(i, off, on, sung, rect, glow, alfa, suena)]."""
    items, n = [], len(L["words"])
    for i, word in enumerate(L["words"]):
        box = L["boxes"][i]
        if box is None or i >= len(L["times"]):
            continue
        dy, a = glass.enter(pos, t0, i, n) if t0 is not None else (0.10 * (1 - alpha), 1.0)
        a *= alpha * (0.85 if L["bgs"][i] else 1.0)
        if a < 0.01:
            continue
        pms = word_pms(st, word, L["px"], L["tint"], dpr, force)
        if pms is None:
            continue
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        s = box[2] * glass.scale(tw, dur)
        cx, cy = box[0], box[1] + dy * L["px"]
        pd = pms[0].devicePixelRatio()
        rw, rh = pms[0].width() / pd * s, pms[0].height() / pd * s
        items.append((i, *pms, QRectF(cx - rw / 2, cy - rh / 2, rw, rh), glass.glow(tw, dur), a, -0.12 <= tw < dur, tw, dur))
    return items


def _draw_words(win, p, L, items, light):
    for i, off, on, sung, rect, g, a, cur, tw, dur in sorted(items, key=lambda t: t[7]):  # la que suena, encima
        if g < 0.99:
            base = sung if tw >= dur else off
            p.setOpacity(a)
            p.drawPixmap(rect, base, QRectF(base.rect()))
        if cur and not light and not L["bgs"][i]:
            win.finish.draw_bloom(p, on, rect, L["tint"], 0.8 * glass.halo(tw, dur) * a, 1.1)
        if g > 0.01:
            p.setOpacity(a * g)
            p.drawPixmap(rect, on, QRectF(on.rect()))


def _word_beams(st, p, L, items, h):
    """El panel encendido proyecta su luz al suelo (haz y charco del color de la palabra)."""
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    floor = 0.965 * h
    for i, off, on, sung, rect, g, a, cur, tw, dur in items:
        b = glass.halo(tw, dur) * a * (1 - effects.clamp((tw - dur) / 0.45))
        if b > 0.01 and not L["bgs"][i] and rect.bottom() < floor:
            beam, pool = _sprite(st, "beam", L["tint"]), _sprite(st, "pool", L["tint"])
            p.setOpacity(min(1.0, b))
            p.drawPixmap(QRectF(rect.left() - rect.width() / 2, rect.bottom() - 4, rect.width() * 2,
                                floor - rect.bottom() + 4), beam, QRectF(beam.rect()))
            p.drawPixmap(QRectF(rect.center().x() - rect.width() * 1.2, floor - 0.075 * h,
                                rect.width() * 2.4, 0.11 * h), pool, QRectF(pool.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


# --- escena por fotograma ---

def _scene_paint(win, st, S, p, now, pos, w, h, avail, acc, A, light, dt, strength):
    m = S["m"]
    side = max(w, h)
    dx, dy, zoom = (0.0, 0.0, 1.0) if light else arc.camera(pos, A.lift, A.beat, A.drop)
    period = 360 / _petals(light)
    r = glass.ROSE_R * h
    rx, ry = avail / 2 + 0.55 * dx * side, glass.ROSE_Y * h + 0.55 * dy * side
    p.setOpacity(1.0)
    if light:
        p.drawPixmap(QPointF(-m, -m), S["flat"])
    else:
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        vistas.blit(p, S["far"], w / 2 + 0.28 * dx * side, h / 2 + 0.28 * dy * side, min(1.04, zoom), 1.0)
        p.drawPixmap(QPointF(0.55 * dx * side - m, 0.55 * dy * side - m), S["mid"])
    ang = glass.spin(dt, period) if strength else 0.0
    p.save()
    p.translate(rx, ry)
    if ang:
        p.rotate(ang)
    if not light or ang:  # en Ligera el rosetón quieto ya va en la imagen plana
        p.drawPixmap(QRectF(-r, -r, 2 * r, 2 * r), S["rose"], QRectF(S["rose"].rect()))
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    beat = now - win.beat_t
    rest = 0.08 + 0.04 * math.sin(0.9 * pos)  # la luz de fuera respira (por posición: en pausa, quieta)
    for i, pm in enumerate(S["rings"]):
        k = i if len(S["rings"]) > 1 else 1
        a = rest + 0.45 * A.chorus * glass.chorus_ring(pos, k) + 0.6 * glass.ring(beat, k)
        p.setOpacity(min(1.0, a * (1 - 0.5 * A.outro)))
        p.drawPixmap(QRectF(-r, -r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
    sun = glass.sun(dt) * strength
    if sun > 0.01:  # el sol detrás del rosetón
        p.setOpacity(sun)
        d = 3.2 * r
        p.drawPixmap(QRectF(-d / 2, -d / 2, d, d), S["sun"], QRectF(S["sun"].rect()))
        p.setOpacity(min(1.0, sun))
        for pm in S["rings"]:
            p.drawPixmap(QRectF(-r, -r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
    p.restore()
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    if not light:
        wash = 0.28 * A.chorus + 0.5 * sun
        if wash > 0.01:  # estribillo: toda la vidriera se enciende un poco
            p.setOpacity(min(1.0, wash))
            p.drawPixmap(QRectF(0.55 * dx * side - m, 0.55 * dy * side - m, w + 2 * m, h + 2 * m), S["lit"],
                         QRectF(S["lit"].rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setOpacity(1.0)
        p.drawPixmap(QPointF(dx * side - m, S["floor_y"] + dy * side), S["floor"])
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        sh = (0.35 + 0.45 * A.lift + 0.12 * A.beat) * (1 - 0.6 * A.outro)
        p.setOpacity(min(1.0, sh))
        p.drawPixmap(QRectF(0.8 * dx * side, 0.8 * dy * side, w, h), S["shafts"], QRectF(S["shafts"].rect()))
    # polvo en los haces (×1,6 en el estribillo, ×0,3 en el final; Ligera ×0,3)
    n = round((26 + 16 * A.chorus) * (1 - 0.7 * A.outro) * (0.3 if light else 1.0))
    half = min(0.485 * avail, 0.86 * h)
    mote = S["mote"]
    for k in range(n):
        x, y, a = glass.motes(k, pos, n)
        lane = k % 5
        x0 = avail / 2 - half * 0.8 + lane * half * 0.4
        yy = 0.5 * h + y * 0.5 * h
        xx = x0 + 0.03 * h * x + (yy - 0.5 * h) * 0.44 + 0.8 * dx * side
        s = 2.0 + 2.5 * effects.jit(k, 6)
        p.setOpacity(min(1.0, 0.5 * a * (0.5 + 0.5 * A.lift)))
        p.drawPixmap(QRectF(xx - s, yy - s + 0.8 * dy * side, 2 * s, 2 * s), mote, QRectF(mote.rect()))
    if not light:  # delante: motas grandes desenfocadas (×1,3)
        for k in range(7):
            x, y, a = glass.motes(k + 50, 0.6 * pos, 7)
            s = 0.02 * h + 0.025 * h * effects.jit(k, 8)
            p.setOpacity(0.22 * a)
            p.drawPixmap(QRectF(x * avail + 1.3 * dx * side - s, y * h + 1.3 * dy * side - s, 2 * s, 2 * s),
                         mote, QRectF(mote.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    # penumbra de la estrofa, recogida del drop y atardecer del final, en una sola pasada
    dark, warm = glass.dusk(A.outro)
    dark += 0.30 * (1 - A.lift) + glass.gather(dt) * strength
    if dark > 0.01:
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0, w, h), _c(color.mix(glass.STONE, (46, 20, 0), warm), 255 * min(0.65, dark)))
    if warm > 0.01:  # el atardecer vira a ámbar
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity(0.25 * warm)
        d = 1.6 * h
        p.drawPixmap(QRectF(avail / 2 - d / 2, -0.4 * d, d, d), S["sun"], QRectF(S["sun"].rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    return rx, ry, period


def _projection(st, p, spots, strength, rx, ry, h, acc, light):
    """Haces de color desde el rosetón y manchas sobre el suelo y la banda (drop: momento firma; estribillo:
    la catedral proyecta su luz, tenue). spots: función k → (ángulo, recorrido, alfa) o None."""
    cols = (acc, glass.COBALT, glass.RUBY, glass.AMBER, glass.VERDIGRIS)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for k in range(glass.SPOTS):
        s = spots(k)
        if s is None:
            continue
        a, t, al = s
        al *= strength
        if al < 0.01:
            continue
        c = color.mix(cols[k % 5], WHITE, 0.2)
        ty = (0.62 + 0.33 * effects.jit(k, 7)) * h
        rad = math.radians(a)
        L = (ty - ry) / max(0.3, math.cos(rad)) * t
        ex, ey = rx + math.sin(rad) * L, ry + math.cos(rad) * L
        if not light:
            beam = _sprite(st, "beam", c)
            p.save()
            p.translate(rx, ry)
            p.rotate(-a)
            p.setOpacity(min(1.0, 0.9 * al))
            wid = 0.05 * h + 0.10 * h * t
            p.drawPixmap(QRectF(-wid / 2, 0, wid, L), beam, QRectF(beam.rect()))
            p.restore()
        pool = _sprite(st, "pool", c)
        sw = 0.26 * h * (0.6 + 0.4 * t)
        shh = sw * (0.38 if ey > glass.SILL * h else 0.7)  # en el suelo, aplastada en perspectiva
        p.setOpacity(min(1.0, al))
        p.drawPixmap(QRectF(ex - sw / 2, ey - shh / 2, sw, shh), pool, QRectF(pool.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _solo(win, st, p, s, h, avail, light, acc, v2):
    """Sin letra: medallón emplomado en el rosetón y pétalos que se encienden con la música."""
    side = min(0.235 * h, 0.26 * avail)
    pm = s.cover(side)
    got = st.get("solo_medal")
    if got is None or got[0] != pm.cacheKey():
        dpr = pm.devicePixelRatio()
        c = QPixmap(pm.size())
        c.setDevicePixelRatio(dpr)
        c.fill(Qt.transparent)
        q = QPainter(c)
        q.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addEllipse(QRectF(1, 1, side - 2, side - 2))
        q.setClipPath(path)
        q.drawPixmap(QRectF(0, 0, side, side), pm, QRectF(pm.rect()))
        q.setClipping(False)
        q.setPen(QPen(QColor(12, 10, 12), 0.06 * side))
        q.drawEllipse(QRectF(0.03 * side, 0.03 * side, 0.94 * side, 0.94 * side))
        q.setPen(QPen(QColor(150, 145, 150, 120), 1.2))
        q.drawEllipse(QRectF(0.055 * side, 0.055 * side, 0.89 * side, 0.89 * side))
        q.end()
        got = st["solo_medal"] = (pm.cacheKey(), c)
    cx, cy = avail / 2, 0.245 * h
    n = 8 if light else 16
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.translate(cx, cy)
    lv = s.levels(n // 2)
    lv = lv + lv[::-1]
    lead = QPen(QColor(12, 10, 12), 0.006 * h)
    for i in range(n):
        v = lv[i]
        r0, r1, half = 0.52 * side, (0.68 + 0.22 * v) * side, 0.55 * math.pi * 0.62 * side / n
        petal = QPainterPath(QPointF(0, -r0))
        petal.quadTo(half * 1.7, -(r0 + r1) / 2, 0, -r1)
        petal.quadTo(-half * 1.7, -(r0 + r1) / 2, 0, -r0)
        rgb = acc if i % 2 == 0 else v2
        p.setOpacity(s.level)
        p.fillPath(petal, QColor(*color.mix((14, 10, 16), color.mix(rgb, (255, 250, 235), 0.55 * v * v), 0.3 + 0.7 * v)))
        p.strokePath(petal, lead)
        p.rotate(360 / n)
    vistas.blit(p, got[1], 0, 0, 1 + 0.025 * s.beat, s.level)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "glass")
    st["baked"] = 0
    light = win.quality.light
    acc = glass.accent(tuple(win.rgb))
    v2 = glass.second(acc)
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, acc, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, avail, acc, light, dpr)
    S = st["scene"]
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    dt = now - win.drop_t
    strength = st.get("arc_drop", (0, 1.0))[1] if 0 <= dt < glass.DROP else 0.0
    rx, ry, period = _scene_paint(win, st, S, p, now, pos, w, h, avail, acc, A, light, dt, strength)
    msg = color.legible(acc, glass.STONE, 7)
    if vistas.status(win, p, msg):
        if strength:
            _projection(st, p, lambda k: glass.spot(dt, k, period), strength, rx, ry, h, acc, light)
        p.setOpacity(1.0)
        return
    times, ends = _ends(win, st)
    old, new = arc.pair(times, ends, pos)
    seek = arc.seek_fade(st, pos)
    if new < 0:
        p.setOpacity(1.0)
        return win._message(p, "♪", rgb=msg)
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1:  # última línea: se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    if seek < 1:
        a_old, a_new = 0.0, a_new * seek
    lines = []
    if old >= 0 and a_old > 0.004 and lyrics.words(win.lines[old][1]):
        Lo = _line(win, st, old, w, h, acc, v2)
        lines.append((Lo, _words(win, st, Lo, pos, dpr, a_old, None, False), a_old))
    if a_new > 0.004 and lyrics.words(win.lines[new][1]):
        Ln = _line(win, st, new, w, h, acc, v2)
        t0 = arc.cross_start(ends[old], times[new]) if old >= 0 else times[new] - 0.25
        lines.append((Ln, _words(win, st, Ln, pos, dpr, a_new, t0, True), a_new))
    if lines:  # banda de plomo: una sola, del tamaño de la línea que más se ve
        tot = sum(a for *_, a in lines)
        cy = sum(L["cy"] * a for L, _, a in lines) / tot
        bh = sum(L["bh"] * a for L, _, a in lines) / tot
        p.setOpacity(min(1.0, (0.62 + 0.08 * A.lift) * max(a for *_, a in lines)))
        p.drawPixmap(QRectF(avail * 0.02, cy - bh / 2, avail * 0.96, bh), S["band"], QRectF(S["band"].rect()))
    if strength:
        _projection(st, p, lambda k: glass.spot(dt, k, period), strength, rx, ry, h, acc, light)
    elif A.chorus > 0.01 and not light:
        _projection(st, p, lambda k: glass.chorus_spot(pos, k), A.chorus * (1 - A.outro), rx, ry, h, acc, light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    s = vistas.solo(win, now)
    if s:  # después de la proyección del drop: la luz no tapa el medallón
        _solo(win, st, p, s, h, avail, light, acc, v2)
    for L, items, _ in lines:
        if not light:
            _word_beams(st, p, L, items, h)
        _draw_words(win, p, L, items, light)
    nxt = new + 1
    if nxt < len(times) and pos > times[nxt] - 1.0 and lyrics.words(win.lines[nxt][1]):  # prehorneado
        Lx = _line(win, st, nxt, w, h, acc, v2)
        for word in Lx["words"]:
            if word_pms(st, word, Lx["px"], Lx["tint"], dpr) is None:
                break
    p.setOpacity(1.0)

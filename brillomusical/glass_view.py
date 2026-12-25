"""Vitral (pintura): piedra, lancetas y rosetón emplomados horneados; la letra son paneles de vidrio.

Orden: fondo horneado → brillo del rosetón (anillos) → sol del drop → haces al suelo → paneles de la letra.
Por fotograma solo se vuelcan imágenes.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPainterPathStroker, QPen, QPixmap, QRadialGradient)

from . import color, glass, kinetic, lyrics, vistas

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
FONTS = ("Gabriola", "Palatino Linotype", "Georgia")


def _font(px):
    for name in FONTS:
        f = QFont(name)
        if QFontInfo(f).family().startswith(name.split()[0]):
            break
    f.setPixelSize(max(8, round(px)))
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


def _shade(c, rnd, spread=0.3):
    k = rnd.uniform(-spread, spread)
    return color.mix(c, WHITE if k > 0 else BLACK, abs(k) * (0.6 if k > 0 else 1.0))


# --- geometría de la vidriera ---

def _window(avail, h, pal, light):
    """Lista de piezas [(path, color, anillo|None)] y tracería [(path, grosor)] de la vidriera."""
    rnd = random.Random(7)
    dom, a1, a2, comp = pal
    cx = avail / 2
    half = min(0.485 * avail, 0.86 * h)
    sill = glass.SILL * h
    outer = _arch(cx, half, -0.04 * h, 0.40 * h, sill)
    pieces, bars = [], [(outer, 0.022 * h)]

    def add(path, c, clip=None, ring=None):
        if clip is not None:
            path = path.intersected(clip)
        if not path.isEmpty():
            pieces.append((path, c, ring))

    # cielo de la ojiva: vidrios oscuros en abanico alrededor del rosetón
    ry, rr0, rays = glass.ROSE_Y * h, glass.ROSE_R * h, 16 if light else 26
    radii = [rr0 * 0.9, 1.45 * rr0, 2.1 * rr0, 2.9 * rr0, 3.9 * rr0, math.hypot(half, sill)]
    for j, (r0, r1) in enumerate(zip(radii, radii[1:])):
        for i in range(rays):
            a0, a1_ = (i + 0.5 * (j % 2)) * 2 * math.pi / rays, (i + 1 + 0.5 * (j % 2)) * 2 * math.pi / rays
            quad = [(cx + q * math.cos(a), ry + q * math.sin(a)) for q, a in ((r0, a0), (r1, a0), (r1, a1_), (r0, a1_))]
            base = (a1, dom, a2)[j % 3] if (i + j) % 2 else dom
            add(_poly(quad), color.mix(_shade(base, rnd), BLACK, 0.5 + 0.04 * j), outer)

    # lancetas: cenefa de piezas pequeñas y paño interior de vidrios
    n = 5 if light else 7
    lw = 2 * half / n
    for i in range(n):
        x = cx - half + (i + 0.5) * lw
        edge = abs(i - (n - 1) / 2) / ((n - 1) / 2)  # 0 centro, 1 extremos
        top = h * (0.50 - 0.13 * edge)
        lan = _arch(x, 0.45 * lw, top, top + 0.10 * h, sill - 0.012 * h).intersected(outer)
        inner = _arch(x, 0.31 * lw, top + 0.04 * h, top + 0.12 * h, sill - 0.035 * h).intersected(outer)
        band = lan.subtracted(inner)
        m = 6 if light else 11
        for j in range(m):
            y0 = top + (sill - top) * j / m
            for side, sx in enumerate((x - lw / 2, x)):
                add(_poly(((sx, y0), (sx + lw / 2, y0), (sx + lw / 2, y0 + (sill - top) / m), (sx, y0 + (sill - top) / m))),
                    _shade(comp if (j + side + i) % 3 == 0 else a2, rnd, 0.25), band)
        base = dom if i % 2 == 0 else a1
        for quad in glass.grid(x - 0.31 * lw, top + 0.04 * h, x + 0.31 * lw, sill - 0.035 * h,
                               2, 4 if light else 8, 0.22, 11 + i):
            add(_poly(quad), _shade(base, rnd, 0.35), inner)
        # medallón: rombo del complementario
        my, mr = 0.73 * h, 0.2 * lw
        add(_poly(((x, my - 1.5 * mr), (x + mr, my), (x, my + 1.5 * mr), (x - mr, my))), comp if i % 2 == 0 else a2)
        bars.append((lan, 0.012 * h))

    # rosetón
    cy, r = glass.ROSE_Y * h, glass.ROSE_R * h
    disc = QPainterPath()
    disc.addEllipse(QPointF(cx, cy), r, r)
    pieces.append((disc, glass.LEAD, None))

    def polar(a, rr):
        return cx + rr * math.cos(a), cy + rr * math.sin(a)

    def sector(a0, a1_, r0, r1):
        pts = [polar(a0 + (a1_ - a0) * k / 6, r1) for k in range(7)]
        pts += [polar(a1_ - (a1_ - a0) * k / 6, r0) for k in range(7)]
        return _poly(pts)

    def circle(x, y, rr):
        p = QPainterPath()
        p.addEllipse(QPointF(x, y), rr, rr)
        return p

    petals = 8 if light else 12
    step = 2 * math.pi / petals
    for i in range(petals):  # anillo exterior: cuñas y óculos
        a = i * step - math.pi / 2
        add(sector(a, a + step, 0.74 * r, 0.95 * r), _shade(a1 if i % 2 else dom, rnd, 0.2), ring=2)
        ox, oy = polar(a + step / 2, 0.80 * r)
        add(circle(ox, oy, 0.105 * r), _shade(comp, rnd, 0.15), ring=2)
    for i in range(petals):  # pétalos apuntados
        a = i * step - math.pi / 2
        add(sector(a - step / 2, a + step / 2, 0.30 * r, 0.62 * r), color.mix(a1, BLACK, 0.35), ring=1)
        tip = polar(a, 0.73 * r)
        root = polar(a, 0.27 * r)
        petal = QPainterPath(QPointF(*root))
        petal.quadTo(QPointF(*polar(a - step * 0.72, 0.56 * r)), QPointF(*tip))
        petal.quadTo(QPointF(*polar(a + step * 0.72, 0.56 * r)), QPointF(*root))
        add(petal, _shade(dom if i % 2 else a2, rnd, 0.15), ring=1)
        heart = QPainterPath(QPointF(*polar(a, 0.40 * r)))
        heart.quadTo(QPointF(*polar(a - step * 0.3, 0.53 * r)), QPointF(*polar(a, 0.64 * r)))
        heart.quadTo(QPointF(*polar(a + step * 0.3, 0.53 * r)), QPointF(*polar(a, 0.40 * r)))
        add(heart, color.mix(a2 if i % 2 else comp, WHITE, 0.25), ring=1)
    for i in range(petals // 2):  # corazón
        a = i * 4 * math.pi / petals - math.pi / 2
        add(sector(a, a + 4 * math.pi / petals, 0.11 * r, 0.29 * r), _shade(comp if i % 2 else a2, rnd, 0.2), ring=0)
    add(circle(cx, cy, 0.12 * r), color.mix(comp, WHITE, 0.35), ring=0)
    bars.append((circle(cx, cy, 0.97 * r), 0.022 * h))
    bars.append((circle(cx, cy, 0.73 * r), 0.006 * h))
    return pieces, bars, outer


def _glass_fill(q, path, c):
    """Un vidrio: degradado en diagonal (más claro arriba a la izquierda) dentro de su plomo."""
    b = path.boundingRect()
    g = QLinearGradient(b.topLeft(), b.bottomRight())
    g.setColorAt(0, QColor(*color.mix(c, WHITE, 0.28)))
    g.setColorAt(0.45, QColor(*c))
    g.setColorAt(1, QColor(*color.mix(c, BLACK, 0.38)))
    q.fillPath(path, g)


def _background(w, h, avail, pal, light, dpr):
    """(fondo, capa encendida a 1/2 para el sol, anillos del rosetón encendidos, rectángulo del rosetón)."""
    pieces, bars, outer = _window(avail, h, pal, light)
    lead = max(1.5, 0.0055 * h)
    bg = _pixmap(w, h, dpr, QColor(*glass.STONE))
    q = _painter(bg)
    rnd = random.Random(19)
    q.setPen(QPen(QColor(24, 20, 28), 2))  # sillares de piedra
    bh = h / 12
    for j in range(12):
        q.drawLine(QPointF(0, j * bh), QPointF(w, j * bh))
        x = rnd.uniform(0, bh)
        while x < w:
            q.drawLine(QPointF(x, j * bh), QPointF(x, (j + 1) * bh))
            x += bh * rnd.uniform(1.6, 2.8)
    q.fillPath(outer, QColor(*glass.LEAD))
    pen = QPen(QColor(*glass.LEAD), lead, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    for path, c, _ in pieces:
        if c != glass.LEAD:
            _glass_fill(q, path, c)
            q.strokePath(path, pen)
        else:
            q.fillPath(path, QColor(*c))
    for path, width in bars:  # tracería de piedra y plomo grueso, con un filo de luz
        q.strokePath(path, QPen(QColor(44, 37, 46), width + 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.strokePath(path, QPen(QColor(*glass.LEAD), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    cx, sill = avail / 2, glass.SILL * h
    half = min(0.485 * avail, 0.86 * h)
    q.fillRect(QRectF(0, 0, w, sill), QColor(0, 0, 0, 50))  # velo: la vidriera no compite con la letra
    shade = QLinearGradient(0, 0.42 * h, 0, 0.82 * h)  # la banda de la letra, en penumbra
    for pos, a in ((0, 0), (0.2, 225), (0.72, 225), (1, 40)):
        shade.setColorAt(pos, QColor(5, 3, 8, a))
    q.fillRect(QRectF(0, 0.42 * h, w, 0.40 * h), shade)
    # suelo: losas en fuga y el reflejo de color de las lancetas
    floor = QLinearGradient(0, sill, 0, h)
    floor.setColorAt(0, QColor(26, 19, 28))
    floor.setColorAt(1, QColor(5, 4, 7))
    q.fillRect(QRectF(0, sill, w, h - sill), floor)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    q.setPen(Qt.NoPen)
    for i in range(7):
        x = cx - half + (i + 0.5) * 2 * half / 7
        c = pal[(0, 1, 3, 2)[i % 4]]
        xb = cx + (x - cx) * 1.35
        g = QRadialGradient(QPointF(0, 0), 1)
        g.setColorAt(0, QColor(*c, 80))
        g.setColorAt(1, QColor(*c, 0))
        q.save()
        q.translate(xb, sill + (h - sill) * 0.42)
        q.scale(half / 6, (h - sill) * 0.45)
        q.setBrush(g)
        q.drawEllipse(QPointF(0, 0), 1, 1)
        q.restore()
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    q.setPen(QPen(QColor(0, 0, 0, 170), 2))
    for k in range(-12, 13):
        q.drawLine(QPointF(cx + k * h * 0.11, sill), QPointF(cx + k * h * 0.11 * 2.1, h))
    for t in (0.22, 0.52):
        q.drawLine(QPointF(0, sill + (h - sill) * t), QPointF(w, sill + (h - sill) * t))
    q.fillRect(QRectF(0, sill - 0.006 * h, w, 0.012 * h), QColor(34, 27, 36))  # alféizar
    q.fillRect(QRectF(0, sill - 0.006 * h, w, 1.5), QColor(92, 76, 88))
    q.end()

    def layer(q_, chosen, k):
        for path, c, _ in chosen:
            if c == glass.LEAD:
                continue
            q_.fillPath(path, QColor(*color.mix(c, WHITE, k)))
            q_.setCompositionMode(QPainter.CompositionMode_Clear)
            q_.strokePath(path, QPen(Qt.black, lead))
            q_.setCompositionMode(QPainter.CompositionMode_SourceOver)
        q_.setCompositionMode(QPainter.CompositionMode_Clear)
        for path, width in bars:
            q_.strokePath(path, QPen(Qt.black, width))
        q_.setCompositionMode(QPainter.CompositionMode_SourceOver)

    lit = _pixmap(w, h, dpr / 2)
    q = _painter(lit)
    layer(q, pieces, 0.25)
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    q.fillRect(QRectF(0, 0.42 * h, w, 0.40 * h), QColor(0, 0, 0, 120))  # el sol tampoco deslumbra la letra
    q.end()
    cy, r = glass.ROSE_Y * h, glass.ROSE_R * h
    rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
    rings = []
    for group in ([(0, 1, 2)] if light else [(0,), (1,), (2,)]):
        pm = _pixmap(2 * r, 2 * r, dpr)
        q = _painter(pm)
        q.translate(-rect.left(), -rect.top())
        layer(q, [x for x in pieces if x[2] in group], 0.35)
        q.end()
        rings.append(pm)
    return bg, lit, rings, rect


def _radial(c):
    pm = _pixmap(128, 128, 1.0)
    q = _painter(pm)
    g = QRadialGradient(64, 64, 64)
    g.setColorAt(0, QColor(*color.mix(c, WHITE, 0.6), 255))
    g.setColorAt(0.35, QColor(*c, 120))
    g.setColorAt(1, QColor(*c, 0))
    q.fillRect(pm.rect(), g)
    q.end()
    return pm


def _beam(c):
    """Haz: trapecio que se abre hacia el suelo, con los bordes suaves (horneado pequeño, se estira)."""
    img = QImage(96, 128, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    g = QLinearGradient(0, 0, 0, 128)
    g.setColorAt(0, QColor(*c, 58))
    g.setColorAt(0.75, QColor(*c, 26))
    g.setColorAt(1, QColor(*c, 0))
    q.setBrush(g)
    for k in range(5):  # capas cada vez más estrechas: borde difuso
        d = k * 4
        q.drawPolygon([QPointF(24 + d, 0), QPointF(72 - d, 0), QPointF(96 - d, 128), QPointF(d, 128)])
    q.end()
    return QPixmap.fromImage(img)


# --- letra ---

def _panel(text, px, rgb, dpr, state):
    """Panel emplomado con la palabra. state: "off" (vidrio oscuro), "sung" (tenue, letra clara) u "on" (encendido,
    letra negra). La cantada tiene su propio horneado: fundir letra negra sobre letra clara la dejaba ilegible."""
    on = state == "on"
    font = _font(px)
    fm = QFontMetricsF(font)
    ref = fm.tightBoundingRect("bdfhÁp")  # altura común: todos los paneles miden igual y la línea base coincide
    tw = fm.horizontalAdvance(text)
    padx, pady = 0.20 * px, 0.09 * px
    w, h = tw + 2 * padx, ref.height() + 2 * pady
    m = 0.06 * px  # margen para el plomo
    pm = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q = _painter(pm)
    lift = 0.13 * px  # el panel acaba en ojiva rebajada
    shape = _arch(m + w / 2, w / 2, m, m + lift, m + h)
    glow = (color.legible(rgb, glass.INK, 8) if on
            else color.mix(rgb, glass.STONE, 1 - glass.SUNG if state == "sung" else 0.85))
    g = QRadialGradient(QPointF(m + w * 0.45, m + h * 0.5), max(w, h) * 0.62)
    if on:
        g.setColorAt(0, QColor(*color.mix(glow, WHITE, 0.45)))
        g.setColorAt(0.6, QColor(*glow))
        g.setColorAt(1, QColor(*color.mix(glow, rgb, 0.55)))
    else:
        g.setColorAt(0, QColor(*color.mix(glow, rgb, 0.12)))
        g.setColorAt(1, QColor(*color.mix(glow, BLACK, 0.35)))
    q.fillPath(shape, g)
    q.setClipPath(shape)
    q.setPen(QPen(QColor(255, 255, 255, 70 if on else 22), max(1.0, 0.045 * px)))  # reflejos del vidrio soplado
    q.drawLine(QPointF(m + w * 0.06, m + h * 0.55), QPointF(m + min(w * 0.4, h * 0.6), m))
    q.setClipping(False)
    stroke = max(2.0, 0.055 * px)
    q.strokePath(shape, QPen(QColor(*glass.LEAD), stroke, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    rim = QPainterPathStroker()
    rim.setWidth(stroke)
    q.strokePath(rim.createStroke(shape).simplified(), QPen(QColor(*color.mix(rgb, WHITE, 0.2), 120 if on else 70), 1))
    word = QPainterPath()
    word.addText(QPointF(m + padx, m + pady - ref.top()), font, text)
    ink = glass.INK if on else color.legible(color.mix(rgb, WHITE, 0.6), glow, 7)
    q.strokePath(word, QPen(QColor(*ink), 0.016 * px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))  # engorda la fina
    q.fillPath(word, QColor(*ink))
    q.end()
    return pm, w, m


def _panels(st, text, px, rgb, dpr):
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    out = cache.get(key)
    if out is None:
        off, w, m = _panel(text, px, rgb, dpr, "off")
        if len(cache) > 30:  # en 4K ~2 MB por palabra (tres estados)
            cache.clear()
        out = cache[key] = (off, _panel(text, px, rgb, dpr, "on")[0], _panel(text, px, rgb, dpr, "sung")[0], w, m)
    return out


def _line(win, st, idx, w, h, pal, dpr):
    """Composición de la línea idx, una vez: paneles, anchos, filas, tiempos y colores."""
    key = ("line", idx, w, h, win.reserved, pal[0], dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) > 5:
        for k in old:
            del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    cycle = (pal[3],) if agent == "v2" else (pal[2], pal[1]) if agent == "v1000" else (pal[0], pal[1], pal[2])
    colors = [cycle[(i + idx) % len(cycle)] for i in range(len(words))]
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    px = glass.SIZE * h
    scale = [0.74 if b else 1.0 for b in bgs]
    while True:  # como mucho 2 filas; si no caben, letra más pequeña (sin bajar del 6 % del alto)
        fm = QFontMetricsF(_font(px))
        widths = [(fm.horizontalAdvance(x) + 0.40 * px) * s for x, s in zip(words, scale)]
        space = 0.07 * px
        rows = kinetic.wrap(widths, space, 0.86 * avail)
        if (len(rows) <= 2 and max(widths, default=0) <= 0.86 * avail) or px <= 0.06 * h:
            break
        px = max(0.06 * h, px * 0.88)
    for i, ww in enumerate(widths):  # una palabra más ancha que la pantalla se encoge ella sola
        if ww > 0.92 * avail:
            scale[i] *= 0.92 * avail / ww
            widths[i] = 0.92 * avail
    if len(rows) > 4:
        rows = rows[:4]
    panels = [_panels(st, x, px, c, dpr) for x, c in zip(words, colors)]
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px, "panels": panels, "colors": colors, "widths": widths, "scale": scale, "rows": rows,
                     "space": space, "times": times, "ends": ends, "start": start, "fast": nxt - start < 1.0,
                     "bgs": bgs, "avail": avail}
    return out


def _layout(win, p, st, L, pos, h, light, old_age=None):
    """Pinta una línea: primero los haces (detrás de todos los paneles), luego los paneles."""
    px, rows = L["px"], L["rows"]
    if old_age is not None:
        lv = glass.leave(old_age, L["fast"])
        if lv is None:
            return
    ph0 = None
    items = []
    for r, row in enumerate(rows):
        x = (L["avail"] - sum(L["widths"][i] for i in row) - L["space"] * (len(row) - 1)) / 2
        for i in row:
            off, on, sung, pw, m = L["panels"][i]
            dpr = off.devicePixelRatio()
            s = L["scale"][i]
            ph0 = ph0 or off.height() / dpr
            lh = ph0 + 0.04 * px
            top = min(glass.CENTER * h - lh * len(rows) / 2, 0.83 * h - lh * len(rows))
            tw = pos - L["times"][i] if i < len(L["times"]) else -1
            dur = L["ends"][i] - L["times"][i] if i < len(L["times"]) else 0
            if old_age is None:
                dy, a = glass.enter(pos - L["start"], i, L["fast"])
            else:
                dy, a = lv
            cur = old_age is None and 0 <= tw < dur
            k = s * (1 + 0.12 * glass.lit(tw, 0.3) * (1 - min(1.0, max(0.0, (tw - dur) / 0.2)))) if cur else s
            cx, cy = x + L["widths"][i] / 2, top + r * lh + ph0 / 2 + dy * px
            rw, rh = off.width() / dpr * k, off.height() / dpr * k
            x += L["widths"][i] + L["space"]
            if a > 0.01:
                items.append((i, off, on, sung, QRectF(cx - rw / 2, cy - rh / 2, rw, rh), tw, dur,
                              a * (0.9 if L["bgs"][i] else 1.0), cur))
    if not light and old_age is None:
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        floor = 0.965 * h
        for i, off, on, sung, rect, tw, dur, a, cur in items:
            b = glass.beam(tw, dur) * a
            if b > 0.01 and not L["bgs"][i]:
                c = L["colors"][i]
                beam = st.get(("beam", c)) or st.setdefault(("beam", c), _beam(c))
                pool = st.get(("pool", c)) or st.setdefault(("pool", c), _radial(c))
                p.setOpacity(b)
                p.drawPixmap(QRectF(rect.left() - rect.width() / 2, rect.bottom() - 4, rect.width() * 2,
                                    floor - rect.bottom() + 4), beam, QRectF(beam.rect()))
                p.drawPixmap(QRectF(rect.center().x() - rect.width() * 1.2, floor - 0.075 * h,
                                    rect.width() * 2.4, 0.11 * h), pool, QRectF(pool.rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    for i, off, on, sung, rect, tw, dur, a, cur in sorted(items, key=lambda t: t[8]):  # la que suena, encima
        k = glass.lit(tw, dur)
        if tw >= dur:  # cantada: del encendido se funde a su vidrio tenue
            off, k = sung, (k - glass.SUNG) / (1 - glass.SUNG)
        if k < 0.99:
            p.setOpacity(a)
            p.drawPixmap(rect, off, QRectF(off.rect()))
        if cur and not light and not L["bgs"][i]:
            win.finish.draw_bloom(p, on, rect, L["colors"][i], 0.9 * k * a, 1.1)
        if k > 0.01:
            p.setOpacity(a * k)
            p.drawPixmap(rect, on, QRectF(on.rect()))


def paint(win, p, now, w, h):
    st = vistas.state(win, "glass")
    light = win.quality.light
    pal = glass.palette(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, pal[0], win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st.clear()
        st["bg_key"] = key
        st["bg"], st["lit"], st["rings"], st["rose"] = _background(w, h, w - win.reserved, pal, light, dpr)
        st["sun"] = _radial(color.mix(pal[2], WHITE, 0.5))
    p.drawPixmap(0, 0, st["bg"])
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    rest = 0.05 + 0.04 * math.sin(now * 0.7)  # la luz de fuera respira
    for i, pm in enumerate(st["rings"]):
        a = rest + 0.6 * glass.ring(now - win.beat_t, i)
        p.setOpacity(min(1.0, a))
        p.drawPixmap(st["rose"], pm, QRectF(pm.rect()))
    sw = glass.sweep(now - win.drop_t)
    if sw and sw[1] > 0.01:  # el sol barre la vidriera: franja de cristales encendidos, en tiras de borde suave
        x, k = sw[0] * (w - win.reserved), sw[1]
        lit, n = st["lit"], 10 if light else 24
        band = 0.34 * w
        sdpr = lit.devicePixelRatio()
        for j in range(n):
            x0 = x - band / 2 + band * j / n
            r = QRectF(x0, 0, band / n, h).intersected(QRectF(0, 0, w, h))
            if r.isEmpty():
                continue
            p.setOpacity(0.75 * k * math.sin(math.pi * (j + 0.5) / n) ** 2)
            p.drawPixmap(r, lit, QRectF(r.x() * sdpr, 0, r.width() * sdpr, lit.height()))
        if not light:
            p.setOpacity(0.55 * k)
            d = 0.75 * h
            p.drawPixmap(QRectF(x - d / 2, 0.22 * h - d / 2, d, d), st["sun"], QRectF(st["sun"].rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    msg = color.legible(pal[2], glass.STONE, 9)
    if vistas.status(win, p, msg):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=msg)
    if idx > 0:
        _layout(win, p, st, _line(win, st, idx - 1, w, h, pal, dpr), pos, h, light, pos - win.lines[idx][0])
    if lyrics.words(win.lines[idx][1]):
        _layout(win, p, st, _line(win, st, idx, w, h, pal, dpr), pos, h, light)
    p.setOpacity(1.0)

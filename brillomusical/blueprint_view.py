"""Plano (pintura): papel azul con cuadrícula, plano de un edificio que se va dibujando, marco y cajetín horneados.
La palabra que suena se dibuja como un plano técnico (marcas de registro → contorno → cota → relleno); la línea
vieja la barre una goma. Drop: una línea de luz recorre la cuadrícula y la palabra se extruye en isométrico.
El color de la carátula solo va en las cotas y en el cajetín.

Orden: papel → cuadrícula viva → plano y estribillo → lámpara y lápiz → marco → cajetín vivo → vieja tras la goma
→ extrusión → línea actual → cotas de profundidad.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import arc, blueprint as bp, color, effects, kinetic, lyrics, vinyl, vistas

M = 0.04  # margen de las capas móviles por lado (·lado)
PMS, LINES, WARM = 200, 6, 2  # topes: palabras horneadas, líneas compuestas y horneados de reserva por fotograma


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _font(px, bold=True):
    f = QFont("Consolas")
    f.setPixelSize(max(7, round(px)))
    f.setBold(bold)
    return f


def _put(cache, key, value, cap):
    """Guarda en una caché con tope quitando la más antigua (nunca se vacía entera: sin tirones)."""
    while len(cache) >= cap:
        cache.pop(next(iter(cache)))
    cache[key] = value
    return value


# --- fondo en capas: papel (lejos), plano grande (medio), marco y cajetín (fijos) ---

def _layer(w, h, dpr):
    mx, my = M * w, M * h
    pm, q = _pixmap(w + 2 * mx, h + 2 * my, dpr)
    q.translate(mx, my)
    return pm, q


def _grid(w, h, dpr, lit=False):
    """Papel azul con cuadrícula, manchas de uso y dos pliegues; lit: solo las líneas, más claras (golpe y drop)."""
    pm, q = _layer(w, h, dpr)
    tile, t = _pixmap(bp.BOLD, bp.BOLD, dpr)  # una tesela de cuadrícula (gruesa + finas) repetida: barato
    if not lit:
        t.fillRect(QRectF(0, 0, bp.BOLD, bp.BOLD), _c(bp.BG))
    fine, bold = (0.22, 0.45) if lit else (bp.FINE_A, bp.BOLD_A)
    for k in range(1, bp.BOLD // bp.FINE):
        t.fillRect(QRectF(k * bp.FINE, 0, 1, bp.BOLD), _c(bp.INK, 255 * fine))
        t.fillRect(QRectF(0, k * bp.FINE, bp.BOLD, 1), _c(bp.INK, 255 * fine))
    t.fillRect(QRectF(0, 0, 1, bp.BOLD), _c(bp.INK, 255 * bold))
    t.fillRect(QRectF(1, 0, bp.BOLD - 1, 1), _c(bp.INK, 255 * bold))
    t.end()
    full = QRectF(-M * w, -M * h, w * (1 + 2 * M), h * (1 + 2 * M))
    q.drawTiledPixmap(full, tile)
    if lit:
        q.end()
        return pm
    for i in range(7):  # manchas de uso, muy suaves
        x, y = effects.jit(i, 1) * w, effects.jit(i, 2) * h
        r = (0.10 + 0.08 * effects.jit(i, 3)) * h
        g = QRadialGradient(x, y, r)
        tone = (0, 10, 25) if i % 2 else (60, 90, 120)
        g.setColorAt(0, _c(tone, 26))
        g.setColorAt(1, _c(tone, 0))
        q.setBrush(g)
        q.drawEllipse(QPointF(x, y), r, r)
    for x0, y0, x1, y1 in ((0.5 * w, full.top(), 0.5 * w, full.bottom()), (full.left(), 0.5 * h, full.right(), 0.5 * h)):
        q.setPen(QPen(_c((0, 8, 20), 40), 3.0))  # pliegue: sombra y luz
        q.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        q.setPen(QPen(_c(bp.INK, 22), 1.0))
        q.drawLine(QPointF(x0 + (2 if x0 == x1 else 0), y0 + (0 if x0 == x1 else 2)),
                   QPointF(x1 + (2 if x0 == x1 else 0), y1 + (0 if x0 == x1 else 2)))
    q.end()
    return pm


def _geom(w, h, avail):
    """Edificio (x, y, ancho, alto) y engranaje (x, y, radio) del plano del fondo."""
    return (0.08 * avail, 0.60 * h, 0.38 * avail, 0.30 * h), (0.80 * avail, 0.22 * h, 0.13 * h)


def _plan(w, h, avail, dpr, chorus=False):
    """Plano grande del fondo: alzado de un edificio y un engranaje con cotas.

    chorus: la capa del estribillo (planta del edificio, sombreado, líneas de construcción y arcos de compás).
    """
    pm, q = _layer(w, h, dpr)
    (bx, by, bw, bh), (gx, gy, gr) = _geom(w, h, avail)
    q.setBrush(Qt.NoBrush)
    if not chorus:
        q.setPen(QPen(_c(bp.INK, 70), 1.3))
        q.drawRect(QRectF(bx, by, bw, bh))
        q.drawPolygon(QPolygonF([QPointF(bx - 0.02 * bw, by), QPointF(bx + bw / 2, by - 0.32 * bh),
                                 QPointF(bx + 1.02 * bw, by)]))
        q.setPen(QPen(_c(bp.INK, 55), 1.0))
        for c in range(6):  # ventanas con su cruz
            for r in range(2):
                win = QRectF(bx + (0.06 + c * 0.155) * bw, by + (0.14 + r * 0.38) * bh, 0.09 * bw, 0.22 * bh)
                q.drawRect(win)
                q.drawLine(QPointF(win.center().x(), win.top()), QPointF(win.center().x(), win.bottom()))
        q.drawRect(QRectF(bx + 0.44 * bw, by + 0.62 * bh, 0.12 * bw, 0.38 * bh))  # puerta
        q.drawLine(QPointF(bx - 0.1 * bw, by + bh), QPointF(bx + 1.1 * bw, by + bh))  # suelo
        q.drawLine(QPointF(bx, by + bh + 0.06 * h), QPointF(bx + bw, by + bh + 0.06 * h))  # cota
        for x in (bx, bx + bw):
            q.drawLine(QPointF(x, by + bh + 0.04 * h), QPointF(x, by + bh + 0.08 * h))
        q.setPen(QPen(_c(bp.INK, 70), 1.3))
        q.drawEllipse(QPointF(gx, gy), gr, gr)
        q.drawEllipse(QPointF(gx, gy), 0.35 * gr, 0.35 * gr)
        for k in range(14):  # dientes
            a0 = k * math.tau / 14
            pts = [QPointF(gx + gr * math.cos(a0 + d), gy + gr * math.sin(a0 + d)) for d in (-0.1, 0.1)]
            pts[1:1] = [QPointF(gx + 1.16 * gr * math.cos(a0 + d), gy + 1.16 * gr * math.sin(a0 + d)) for d in (-0.07, 0.07)]
            q.drawPolyline(QPolygonF(pts))
        q.setPen(QPen(_c(bp.INK, 45), 1.0, Qt.DashDotLine))
        q.drawLine(QPointF(gx - 1.5 * gr, gy), QPointF(gx + 1.5 * gr, gy))  # ejes
        q.drawLine(QPointF(gx, gy - 1.5 * gr), QPointF(gx, gy + 1.5 * gr))
        q.end()
        return pm
    q.save()  # sombreado a 45° dentro del edificio y del engranaje
    clip = QPainterPath()
    clip.addRect(QRectF(bx, by, bw, bh))
    clip.addEllipse(QPointF(gx, gy), gr, gr)
    q.setClipPath(clip)
    q.setPen(QPen(_c(bp.INK, 34), 1.0))
    for k in range(-40, 70):
        x = bx + k * 0.012 * avail
        q.drawLine(QPointF(x, by - 0.4 * h), QPointF(x + 0.6 * h, by + 0.2 * h))
    q.restore()
    px, py, pw, ph = 0.06 * avail, 0.07 * h, 0.26 * avail, 0.17 * h  # planta, arriba a la izquierda
    q.setPen(QPen(_c(bp.INK, 80), 2.0))
    q.drawRect(QRectF(px, py, pw, ph))
    q.setPen(QPen(_c(bp.INK, 64), 1.2))
    q.drawLine(QPointF(px + 0.42 * pw, py), QPointF(px + 0.42 * pw, py + 0.62 * ph))  # tabiques
    q.drawLine(QPointF(px + 0.42 * pw, py + 0.62 * ph), QPointF(px + pw, py + 0.62 * ph))
    q.drawLine(QPointF(px + 0.72 * pw, py + 0.62 * ph), QPointF(px + 0.72 * pw, py + ph))
    d = 0.12 * ph
    for cx, cy, a in ((px + 0.42 * pw, py + 0.62 * ph, 0), (px + 0.72 * pw, py + ph, 90)):  # puertas con su giro
        q.drawArc(QRectF(cx - d, cy - d, 2 * d, 2 * d), a * 16, 90 * 16)
    q.setPen(QPen(_c(bp.INK, 50), 1.0))
    for k in range(4):  # cadena de cotas bajo la planta
        x = px + pw * k / 3
        q.drawLine(QPointF(x, py + ph + 0.02 * h), QPointF(x, py + ph + 0.05 * h))
    q.drawLine(QPointF(px, py + ph + 0.035 * h), QPointF(px + pw, py + ph + 0.035 * h))
    q.setPen(QPen(_c(bp.INK, 30), 1.0, Qt.DashLine))  # líneas de construcción por todo el pliego
    for y in (by, by + bh, gy):
        q.drawLine(QPointF(-M * w, y), QPointF(w * (1 + M), y))
    for x in (bx, bx + bw, gx):
        q.drawLine(QPointF(x, -M * h), QPointF(x, h * (1 + M)))
    q.setPen(QPen(_c(bp.INK, 40), 1.0))
    for r in (1.6, 2.3):  # arcos de compás
        q.drawArc(QRectF(gx - r * gr, gy - r * gr, 2 * r * gr, 2 * r * gr), 100 * 16, 150 * 16)
    q.end()
    return pm


def _segments(w, h, avail):
    """Cotas que se dibujan solas sobre el plano (en coordenadas del plano): (x1, y1, x2, y2)."""
    (bx, by, bw, bh), (gx, gy, gr) = _geom(w, h, avail)
    return [(gx - gr, gy - 1.45 * gr, gx + gr, gy - 1.45 * gr),
            (bx - 0.05 * avail, by + bh, bx - 0.05 * avail, by - 0.32 * bh),
            (bx, by - 0.45 * bh, bx + 0.5 * bw, by - 0.45 * bh),
            (bx + 1.08 * bw, by, bx + 1.08 * bw, by + bh),
            (gx + 1.4 * gr, gy - gr, gx + 1.4 * gr, gy + gr)]


def _frame(win, w, h, accent, dpr):
    """Fijo: marco del plano con referencias de zona y cajetín (no se mueve con la cámara)."""
    pm, q = _pixmap(w, h, dpr)
    avail, m = w - win.reserved, bp.margin(h)
    frame = QRectF(m, m, avail - 2 * m, h - 2 * m)
    o = 0.5 * m  # marco exterior; entre los dos, las referencias de zona (A B C… arriba, 1 2 3… al lado)
    edge = QPainterPath()  # fuera del marco, el papel no se mueve: la cámara solo se ve dentro
    edge.addRect(QRectF(0, 0, w, h))
    edge.addRect(frame.adjusted(-o, -o, o, o))
    q.fillPath(edge, _c(color.mix(bp.BG, (0, 0, 0), 0.25)))
    q.setBrush(Qt.NoBrush)
    q.fillRect(QRectF(frame.left() - o, frame.top() - o, frame.width() + 2 * o, o), _c(bp.BG))
    q.fillRect(QRectF(frame.left() - o, frame.bottom(), frame.width() + 2 * o, o), _c(bp.BG))
    q.fillRect(QRectF(frame.left() - o, frame.top(), o, frame.height()), _c(bp.BG))
    q.fillRect(QRectF(frame.right(), frame.top(), o, frame.height()), _c(bp.BG))
    q.setPen(QPen(_c(bp.INK, 200), 2.0))
    q.drawRect(frame)
    q.setPen(QPen(_c(bp.INK, 110), 1.0))
    q.drawRect(frame.adjusted(-o, -o, o, o))
    q.setFont(_font(0.34 * m, False))
    q.setPen(_c(bp.INK, 130))
    cols, rows = 8, 4
    for k in range(cols):
        cx = frame.left() + frame.width() * (k + 0.5) / cols
        for yy in (frame.top() - o, frame.bottom()):
            q.drawText(QRectF(cx - m, yy, 2 * m, o), Qt.AlignCenter, "ABCDEFGH"[k])
        if k:
            xx = frame.left() + frame.width() * k / cols
            q.drawLine(QPointF(xx, frame.top() - o), QPointF(xx, frame.top()))
            q.drawLine(QPointF(xx, frame.bottom()), QPointF(xx, frame.bottom() + o))
    for k in range(rows):
        cy = frame.top() + frame.height() * (k + 0.5) / rows
        for xx in (frame.left() - o, frame.right()):
            q.drawText(QRectF(xx, cy - m, o, 2 * m), Qt.AlignCenter, str(k + 1))
        if k:
            yy = frame.top() + frame.height() * k / rows
            q.drawLine(QPointF(frame.left() - o, yy), QPointF(frame.left(), yy))
            q.drawLine(QPointF(frame.right(), yy), QPointF(frame.right() + o, yy))
    _block(q, win, w, h, accent)
    q.end()
    return pm


def _sprite(kind, dpr):
    """Cerca: cono cálido de la lámpara (lamp) o sombra alargada del lápiz (pencil), 128×128 lógicos."""
    pm, q = _pixmap(128, 128, dpr)
    g = QRadialGradient(64, 64, 64)
    if kind == "lamp":
        g.setColorAt(0, _c((255, 214, 150), 60))
        g.setColorAt(0.5, _c((255, 200, 130), 22))
        g.setColorAt(1, _c((255, 200, 130), 0))
        q.fillRect(QRectF(0, 0, 128, 128), g)
    else:
        q.translate(64, 64)
        q.scale(1.0, 0.12)
        g = QRadialGradient(0, 0, 60)
        g.setColorAt(0, _c((0, 6, 16), 120))
        g.setColorAt(1, _c((0, 6, 16), 0))
        q.setBrush(g)
        q.drawEllipse(QPointF(0, 0), 60, 60)
    q.end()
    return pm


def _block(q, win, w, h, accent):
    """Cajetín técnico: título y artista de la canción, compás y nº de verso (los dos últimos se rellenan en vivo)."""
    x, y, bw, bh = bp.block(w - win.reserved, h)
    snap = win.snap or {}
    q.setBrush(_c(bp.BG))
    q.setPen(QPen(_c(bp.INK, 200), 2.0))
    q.drawRect(QRectF(x, y, bw, bh))
    q.setPen(QPen(_c(bp.INK, 140), 1.0))
    mid = y + 0.56 * bh
    q.drawLine(QPointF(x, mid), QPointF(x + bw, mid))
    c1, c2 = x + 0.55 * bw, x + 0.8 * bw
    q.drawLine(QPointF(c1, mid), QPointF(c1, y + bh))
    q.drawLine(QPointF(c2, mid), QPointF(c2, y + bh))
    lab = _font(0.13 * bh, False)
    pad = 0.05 * bh
    q.setFont(lab)
    q.setPen(_c(accent))
    for text, lx, ly in (("TÍTULO", x, y), ("ARTISTA", x, mid), ("COMPÁS", c1, mid), ("VERSO", c2, mid)):
        q.drawText(QPointF(lx + 1.6 * pad, ly + pad + QFontMetricsF(lab).ascent()), text)
    for text, rect, px in ((snap.get("title") or "—", QRectF(x, y, bw, 0.56 * bh), 0.27 * bh),
                           (snap.get("artist") or "—", QRectF(x, mid, 0.55 * bw, 0.44 * bh), 0.18 * bh)):
        f = _font(px)
        fm = QFontMetricsF(f)
        q.setFont(f)
        q.setPen(_c(bp.INK))
        room = rect.width() - 3.2 * pad
        q.drawText(QPointF(rect.left() + 1.6 * pad, rect.bottom() - 1.6 * pad - fm.descent()),
                   fm.elidedText(str(text).upper(), Qt.ElideRight, room))
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(_c(bp.INK, 150), 1.0))
    for r in _beats(x, y, bw, bh):
        q.drawRect(r)


def _beats(x, y, bw, bh):
    """Las 4 casillas del compás en el cajetín."""
    c1, size = x + 0.55 * bw, 0.13 * bh
    gap = (0.25 * bw - 4 * size) / 5
    top = y + bh - 0.1 * bh - size
    return [QRectF(c1 + gap + k * (size + gap), top, size, size) for k in range(4)]


# --- letra ---

def _pad(px):
    return max(6, math.ceil(0.22 * px))


def _word_pm(st, text, px, kind, dpr, tint=bp.INK):
    """Palabra horneada con margen (las tildes de las mayúsculas caben).

    kind: ink (relleno) | ghost (pendiente: relleno sólido al 45 % y rayado al 20 %) | side (capa de extrusión).
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, dpr, tint)
    pm = cache.get(key)
    if pm is not None:
        return pm
    font = _font(px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    if kind == "ghost":
        q.fillPath(path, _c(bp.INK, 255 * bp.GHOST_FILL))
        q.save()
        q.setClipPath(path)
        q.setPen(QPen(_c(bp.BG, 255 * bp.GHOST_HATCH * 2.5), max(1.0, 0.04 * px)))
        step = max(3.0, 0.11 * px)
        hgt = fm.height() + 2 * pad
        for k in range(int((pm.width() / dpr + hgt) / step) + 1):
            x = k * step
            q.drawLine(QPointF(x, 0), QPointF(x - hgt, hgt))
        q.restore()
        q.strokePath(path, QPen(_c(bp.INK, 150), max(1.0, 0.018 * px)))
    else:
        q.fillPath(path, _c(tint))
    q.end()
    return _put(cache, key, pm, PMS)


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


def _rows(words, scale, maxw, h):
    """(px, anchos, filas): 1 o 2 filas sin palabra huérfana; si no cabe, la letra baja un 8 % y se reintenta."""
    px = bp.SIZE * h
    while True:
        fm = QFontMetricsF(_font(px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.5 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None:
            return px, widths, rows
        if px <= bp.SIZE_MIN * h:
            break
        px = max(bp.SIZE_MIN * h, px * 0.92)
    fit = [min(1.0, maxw / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    widths = [x * f for x, f in zip(widths, fit)]
    scale[:] = [s * f for s, f in zip(scale, fit)]
    return px, widths, kinetic.wrap(widths, 0.5 * px, maxw)[:3]  # ponytail: lo que no cabe en 3 filas no se ve


def _line(win, st, li, end, w, h, dpr):
    """Composición de la línea li de win.lines, una vez: tamaños, cajas, cotas y tiempos."""
    cache = st.setdefault("lines", {})
    key = (li, w, h, win.reserved, dpr)
    L = cache.get(key)
    if L is not None:
        return L
    words = lyrics.words(win.lines[li][1])
    model = win.model[li] if 0 <= li < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[li][0]
    times = list(lyrics.word_times(win.lines, li)) if words else []
    times += [end] * (len(words) - len(times))
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    avail = w - win.reserved
    scale = [0.72 if b else 1.0 for b in bgs]
    px, widths, rows = _rows(words, scale, 0.8 * avail, h)
    space, lh = 0.5 * px, bp.LINE_H * px
    boxes, rects, below = [None] * len(words), [None] * len(words), [False] * len(words)
    sizes = [px * s for s in scale]
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = bp.TEXT_Y * h + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = sizes[i]
            fm_i = QFontMetricsF(_font(s))
            pad = _pad(s)
            adv = fm_i.horizontalAdvance(words[i])
            top = mid - fm_i.height() / 2
            rects[i] = QRectF(x - pad, top - pad, adv + 2 * pad, fm_i.height() + 2 * pad)
            boxes[i] = QRectF(x - 0.08 * s, top + 0.04 * s, adv + 0.16 * s, fm_i.height() - 0.06 * s)
            below[i] = r > 0  # la cota de la 2.ª fila va debajo: no pisa la primera
            x += widths[i] + space
    agent = model["agent"] if model else None
    L = {"words": words, "sizes": sizes, "rects": rects, "boxes": boxes, "below": below, "times": times,
         "ends": ends, "start": start, "end": end, "v2": agent == "v2", "px": px}
    return _put(cache, key, L, LINES)


def _blit(p, pm, rect, a=1.0, dy=0.0):
    p.setOpacity(effects.clamp(a))
    p.drawPixmap(rect.translated(0, dy), pm, QRectF(pm.rect()))


def _arrow(p, x, y, ux, uy, size):
    """Punta de flecha de cota en (x, y) apuntando en la dirección (ux, uy) unitaria."""
    p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - ux * size - uy * 0.38 * size, y - uy * size + ux * 0.38 * size),
                             QPointF(x - ux * size + uy * 0.38 * size, y - uy * size - ux * 0.38 * size)]))


def _dim(p, x1, y1, x2, y2, grow, ink, s, label=None):
    """Línea de cota de (x1, y1) a (x2, y2) que crece desde el centro, con flechas y su cifra cortando la línea."""
    if grow <= 0:
        return
    L = math.hypot(x2 - x1, y2 - y1) or 1.0
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    half = L / 2 * grow
    p.setPen(QPen(ink, max(1.0, 0.022 * s)))
    p.drawLine(QPointF(cx - ux * half, cy - uy * half), QPointF(cx + ux * half, cy + uy * half))
    p.setPen(Qt.NoPen)
    p.setBrush(ink)
    size = min(0.12 * s, 0.3 * L)
    _arrow(p, cx - ux * half, cy - uy * half, -ux, -uy, size)
    _arrow(p, cx + ux * half, cy + uy * half, ux, uy, size)
    if label is not None and grow >= 0.6:
        f = _font(max(12.0, 0.27 * s))
        fm = QFontMetricsF(f)
        lw = fm.horizontalAdvance(label)
        op = p.opacity()
        p.setOpacity(op * min(1.0, (grow - 0.6) / 0.3))
        p.fillRect(QRectF(cx - lw / 2 - 0.06 * s, cy - fm.ascent() * 0.55, lw + 0.12 * s, fm.ascent() * 1.1),
                   _c(bp.BG))  # la cifra corta la línea, como en los planos
        p.setFont(f)
        p.setPen(ink)
        p.drawText(QPointF(cx - lw / 2, cy + fm.ascent() * 0.38), label)
        p.setOpacity(op)


def _cota(p, box, s, d, ink, below):
    """Cota de anchura encima (o debajo, en la 2.ª fila) de la caja: líneas de referencia y cota que crece."""
    if d <= 0:
        return
    sg = 1 if below else -1
    edge = box.bottom() if below else box.top()
    y = edge + sg * 0.24 * s
    p.setPen(QPen(ink, max(1.0, 0.022 * s)))
    for x in (box.left(), box.right()):
        p.drawLine(QPointF(x, edge + sg * 0.03 * s), QPointF(x, y + sg * 0.08 * s))
    _dim(p, box.left(), y, box.right(), y, d, ink, s, str(round(box.width())))


def _marks(p, box, s, k, ink):
    """Marcas de registro en las 4 esquinas: llegan desde fuera (anticipación de la palabra)."""
    if k <= 0:
        return
    g = (1 - k) * 0.35 * s  # se acercan a la caja
    arm = 0.16 * s
    p.setPen(QPen(ink, max(1.0, 0.024 * s)))
    for x, y, sx, sy in ((box.left(), box.top(), -1, -1), (box.right(), box.top(), 1, -1),
                         (box.left(), box.bottom(), -1, 1), (box.right(), box.bottom(), 1, 1)):
        cx, cy = x + sx * g, y + sy * g
        p.drawLine(QPointF(cx, cy), QPointF(cx - sx * arm, cy))
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy - sy * arm))


def _draw_line(p, st, pos, L, tint, light, dpr, alpha, age, sung_only=False, lock=-1, e=0.0):
    """Pinta la línea: pendientes en sólido rayado (entran en ola), la que suena dibujándose, cantadas al 60 %."""
    n = len(L["words"])
    live = []
    for i, word in enumerate(L["words"]):
        rect, box, s = L["rects"][i], L["boxes"][i], L["sizes"][i]
        if rect is None:
            continue
        tw, dur = pos - L["times"][i], max(0.05, L["ends"][i] - L["times"][i])
        ea, dy = (1.0, 0.0) if sung_only else bp.enter(i, n, age)
        a, dy = alpha * ea, dy * s
        if a <= 0.004:
            continue
        if sung_only or tw >= dur:
            k = 0.0 if sung_only else bp.settle(tw - dur)
            _blit(p, _word_pm(st, word, s, "ink", dpr), rect, a * max(bp.SUNG + (1 - bp.SUNG) * k, e * (i == lock)))
            if k > 0.01:
                live.append((i, 1.0, 1.0, k * a, 0.0))
            continue
        if tw < 0:
            _blit(p, _word_pm(st, word, s, "ghost", dpr), rect, a, dy)
            if tw >= -bp.ANTIC and not light:
                live.append((i, 0.0, 0.0, a, bp.antic(tw)))
            continue
        b, d, f = bp.stages(tw, dur, light)
        if f < 1:
            _blit(p, _word_pm(st, word, s, "ghost", dpr), rect, a, dy)  # lo que falta por dibujar sigue al 45 %
        if f > 0:  # relleno de izquierda a derecha, con el trazo del rotulador delante
            pm = _word_pm(st, word, s, "ink", dpr)
            cut = box.left() - rect.left() + f * box.width()
            k = pm.width() / rect.width()
            p.setOpacity(a)
            p.drawPixmap(QRectF(rect.left(), rect.top() + dy, cut, rect.height()), pm, QRectF(0, 0, cut * k, pm.height()))
            if f < 1:
                p.fillRect(QRectF(rect.left() + cut - 1, box.top() + dy, 2, box.height()), _c(tint))
        live.append((i, b, d, a, 1.0))
    p.setBrush(Qt.NoBrush)
    for i, b, d, a, mk in live:  # marcas, cajas y cotas encima de todo
        box, s = L["boxes"][i], L["sizes"][i]
        ink = _c(tint)
        p.setOpacity(effects.clamp(a))
        _marks(p, box, s, mk if b < 1 else 0.0, ink)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ink, max(1.0, 0.02 * s)))
        pts = bp.perimeter(box.x(), box.y(), box.width(), box.height(), b)
        if len(pts) > 1:
            p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pts]))
        _cota(p, box, s, d, ink, L["below"][i])
    p.setOpacity(1.0)


def _eraser(p, x, top, bottom, k, accent, light):
    """Goma de borrar de verdad (cuerpo, funda con el color y migas) que barre de izquierda a derecha."""
    hgt = bottom - top
    gw, gh = 0.34 * hgt, 1.05 * hgt
    p.setOpacity(1 - effects.smooth((k - 0.85) / 0.15))
    p.save()
    p.translate(x, (top + bottom) / 2)
    p.rotate(-8)
    p.setPen(Qt.NoPen)
    if not light:
        p.setBrush(_c((0, 6, 16), 70))  # sombra
        p.drawRoundedRect(QRectF(-gw + 0.08 * gw, -gh / 2 + 0.06 * gw, gw, gh), 0.18 * gw, 0.18 * gw)
    p.setBrush(_c((236, 226, 214)))
    p.drawRoundedRect(QRectF(-gw, -gh / 2, gw, gh), 0.18 * gw, 0.18 * gw)
    p.setBrush(_c(accent))  # funda de cartón del color de las cotas
    p.drawRect(QRectF(-gw, -0.1 * gh, gw, 0.5 * gh))
    p.setBrush(_c(bp.BG, 120))
    p.drawRect(QRectF(-gw, 0.18 * gh, gw, 0.04 * gh))
    p.restore()
    if not light:  # migas: se quedan detrás y caen un poco
        p.setBrush(_c((236, 226, 214), 170))
        for j in range(7):
            u = effects.jit(j, 5)
            cx = x - (0.2 + 1.2 * u) * gw - 0.3 * k * hgt * effects.jit(j, 6)
            cy = bottom - 0.12 * hgt + 0.3 * hgt * k * effects.jit(j, 7)
            r = 0.02 * hgt + 0.02 * hgt * effects.jit(j, 8)
            p.drawEllipse(QPointF(cx, cy), r, r)
    p.setOpacity(1.0)


def _extent(L):
    rs = [r for r in L["rects"] if r is not None]
    if not rs:
        return None
    return (min(r.left() for r in rs), max(r.right() for r in rs), min(r.top() for r in rs), max(r.bottom() for r in rs))


def _extrusion(p, st, L, i, e, tint, light, dpr, alpha):
    """Cuerpo de la extrusión isométrica detrás de la palabra: copias sólidas desplazadas hacia arriba a la
    derecha, de oscuro (fondo) a claro (junto a la cara), cada ≤ 2 px para que no se vean escalones."""
    if light or e <= 0.01 or L["rects"][i] is None:
        return
    s, rect = L["sizes"][i], L["rects"][i]
    dark = _word_pm(st, L["words"][i], s, "side", dpr, color.mix(bp.BG, tint, 0.45))
    lit = _word_pm(st, L["words"][i], s, "side", dpr, color.mix(tint, bp.INK, 0.25))
    D = bp.DEPTH * s * e
    n = max(8, math.ceil(D / 2))
    p.setOpacity(effects.clamp(alpha))
    for k in range(n, 0, -1):  # de atrás a delante
        o = D * k / n
        p.drawPixmap(rect.translated(o, -o), dark if k > 1 else lit, QRectF(dark.rect()))


def _wire(p, L, i, e, ca, tint):
    """Caja de alambre de la extrusión y su cota de profundidad hacia fuera (se queda un poco más que la extrusión)."""
    box, s = L["boxes"][i], L["sizes"][i]
    if box is None or ca <= 0.01:
        return
    D = bp.DEPTH * s * max(e, 0.15)
    ink = _c(tint)
    p.setOpacity(ca)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(ink, max(1.0, 0.02 * s)))
    p.drawRect(box)
    for x, y in ((box.left(), box.top()), (box.right(), box.top()), (box.right(), box.bottom())):
        p.drawLine(QPointF(x, y), QPointF(x + D, y - D))
    p.setPen(QPen(ink, max(1.0, 0.016 * s), Qt.DashLine))
    p.drawRect(box.translated(D, -D))
    n = 0.22 * s / math.sqrt(2)  # cota de profundidad, desplazada hacia fuera de la arista de abajo a la derecha
    x0, y0 = box.right() + n, box.bottom() + n
    p.setPen(QPen(ink, max(1.0, 0.02 * s)))
    p.drawLine(QPointF(box.right() + 0.2 * n, box.bottom() + 0.2 * n), QPointF(x0 + 0.4 * n, y0 + 0.4 * n))
    p.drawLine(QPointF(box.right() + D + 0.2 * n, box.bottom() - D + 0.2 * n), QPointF(x0 + D + 0.4 * n, y0 - D + 0.4 * n))
    _dim(p, x0, y0, x0 + D, y0 - D, 1.0, ink, s, str(round(bp.DEPTH * s)))
    p.setOpacity(1.0)


def _construct(p, w, h, L, a, tint):
    """Líneas de construcción a toda pantalla que salen de las cajas en el impacto del drop."""
    boxes = [b for b in L["boxes"] if b is not None]
    if a <= 0.01 or not boxes:
        return
    p.setOpacity(a)
    p.setPen(QPen(_c(tint, 170), 1.0, Qt.DashLine))
    for x in sorted({round(v) for b in boxes for v in (b.left(), b.right())}):
        p.drawLine(QPointF(x, 0), QPointF(x, h))
    for y in sorted({round(v) for b in boxes for v in (b.top(), b.bottom())}):
        p.drawLine(QPointF(0, y), QPointF(w, y))
    p.setOpacity(1.0)


def _live_block(win, p, st, w, h, n, accent):
    """Compás (cuenta golpes) y nº de verso en el cajetín."""
    if st.get("beat_t") != win.beat_t:
        st["beat_t"] = win.beat_t
        st["beats"] = st.get("beats", -1) + 1
    x, y, bw, bh = bp.block(w - win.reserved, h)
    on = st["beats"] % 4
    p.setOpacity(1.0)
    for k, r in enumerate(_beats(x, y, bw, bh)):
        if k <= on:
            p.fillRect(r.adjusted(2, 2, -2, -2), _c(accent, 255 if k == on else 110))
    p.setFont(_font(0.2 * bh))
    p.setPen(_c(bp.INK))
    p.drawText(QRectF(x + 0.8 * bw, y + 0.56 * bh + 0.1 * bh, 0.2 * bw, 0.34 * bh), Qt.AlignCenter, f"{max(0, n) + 1:02d}")


def _warm(st, lines, dpr, light, tint):
    """Precalienta: capas de extrusión de la línea actual y la línea siguiente; como mucho WARM horneados."""
    cache = st.setdefault("pms", {})
    made = 0
    for L, kinds in lines:
        for word, s in zip(L["words"], L["sizes"]):
            for kind in kinds:
                if kind == "side" and light:
                    continue
                for t in ((color.mix(bp.BG, tint, 0.45), color.mix(tint, bp.INK, 0.25)) if kind == "side"
                          else (bp.INK,)):
                    if (word, round(s), kind, dpr, t) not in cache:
                        _word_pm(st, word, s, kind, dpr, t)
                        made += 1
                        if made >= WARM:
                            return


def _scenery(win, p, st, now, pos, w, h, light, accent, A, age):
    """Papel y plano con cámara; el plano se va dibujando con la canción, en el estribillo sale la planta y en el
    final se emborrona; cada 4 s se dibuja una cota sola; lámpara y lápiz cerca; marco y cajetín fijos."""
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if light:
        cx = cy = 0.0
        zoom = 1.0
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        cx, cy = dx * w, dy * w
        zoom = min(1.04, zoom * bp.reframe(age))
    gx, gy = w / 2 + 0.3 * cx, h / 2 + 0.3 * cy
    vistas.blit(p, st["paper"], gx, gy, zoom, 1.0)
    dage = now - win.drop_t
    lit = st.get("lit")
    if lit is not None:
        kick = A.beat * (0.3 + 0.7 * A.lift)  # golpe: un solo canal, la cuadrícula se enciende
        if kick > 0.02:
            vistas.blit(p, lit, gx, gy, zoom, 0.5 * kick)
        sy = bp.scan(dage)
        if sy is not None:  # drop: una línea de luz recorre la cuadrícula de arriba abajo
            y = sy * h
            band = 0.09 * h
            p.save()
            p.setClipRect(QRectF(0, y - band, w, band))
            vistas.blit(p, lit, gx, gy, zoom, 1.0)
            p.restore()
            g = QLinearGradient(0, y - band, 0, y)
            g.setColorAt(0, _c(accent, 0))
            g.setColorAt(1, _c(accent, 60))
            p.setOpacity(1.0)
            p.fillRect(QRectF(0, y - band, w, band), g)
            p.fillRect(QRectF(0, y - 1, w, 2), _c(color.mix(accent, bp.INK, 0.5), 230))
    plan = st["plan"]
    dpr = plan.devicePixelRatio()
    pw, ph = plan.width() / dpr, plan.height() / dpr
    x0, y0 = w / 2 + 0.6 * cx - pw / 2, h / 2 + 0.6 * cy - ph / 2
    cut = min(pw, M * w + bp.reveal(A.progress) * w)  # el plano se va dibujando de izquierda a derecha
    a = 0.55 + 0.45 * A.chorus
    p.setOpacity(a)
    p.drawPixmap(QRectF(x0, y0, cut, ph), plan, QRectF(0, 0, cut * dpr, plan.height()))
    if A.outro > 0.01:  # final: el plano se emborrona (dos copias corridas) y se archiva en gris azulado
        for o in (-0.006, 0.006):
            p.setOpacity(0.35 * A.outro)
            p.drawPixmap(QRectF(x0 + o * w, y0 - o * h, cut, ph), plan, QRectF(0, 0, cut * dpr, plan.height()))
    if st.get("hatch") is not None and A.chorus > 0.01:
        p.setOpacity(A.chorus)
        p.drawPixmap(QPointF(x0, y0), st["hatch"])
    k, grow, al = bp.auto_cota(pos)  # una cota se dibuja sola sobre el plano (sigue viva en el instrumental)
    segs = _segments(w, h, w - win.reserved)
    x1, y1, x2, y2 = segs[k % len(segs)]
    ox, oy = x0 + M * w, y0 + M * h
    p.setOpacity(al * (0.55 + 0.35 * A.lift) * (1 - 0.6 * A.outro))
    _dim(p, ox + x1, oy + y1, ox + x2, oy + y2, grow, _c(accent), 0.05 * h, str(round(math.hypot(x2 - x1, y2 - y1))))
    if A.outro > 0.01:
        p.setOpacity(0.35 * A.outro)
        p.fillRect(QRectF(0, 0, w, h), _c((70, 82, 96)))
    if st.get("lamp") is not None:
        lx, ly = bp.lamp(pos)
        r = (0.42 + 0.1 * A.lift) * h
        p.setOpacity(0.5 + 0.5 * A.lift)
        p.drawPixmap(QRectF(lx * w + cx - r, ly * h + cy - r, 2 * r, 2 * r), st["lamp"], QRectF(st["lamp"].rect()))
        px_, py_, rot = bp.pencil(pos)
        p.save()
        p.translate(px_ * w + cx, py_ * h + cy)
        p.rotate(rot)
        s = 0.34 * h
        p.setOpacity(0.8)
        p.drawPixmap(QRectF(-s, -s, 2 * s, 2 * s), st["pencil"], QRectF(st["pencil"].rect()))
        p.restore()
    g = bp.gather(dage)
    if g > 0.01 and not light:  # recogida del drop: la escena se apaga un 15 % un instante
        p.setOpacity(0.15 * g)
        p.fillRect(QRectF(0, 0, w, h), _c(bp.BG))
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, st["frame"])


def _sheet_art(p, s, accent, w, h, avail, light):
    """Modo sin letra: la carátula en una lámina adjunta (tinta azul, marcas y cotas) y un osciloscopio."""
    side = round(min(0.28 * h, 0.27 * avail))
    pm = s.cover(side)
    d = side * (1 + 0.02 * s.beat)
    cx, cy = 0.8 * avail, 0.31 * h
    box = QRectF(cx - d / 2, cy - d / 2, d, d)
    m = 0.06 * d
    paper = box.adjusted(-m, -m, m, m)
    ink = _c(bp.INK)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.fillRect(paper.translated(5, 8), QColor(0, 0, 0, 90))
    p.fillRect(paper, _c(bp.BG))
    p.drawPixmap(box, pm, QRectF(pm.rect()))
    p.fillRect(box, _c(bp.BG, 77))  # 30 % de azul
    p.setPen(QPen(ink, 1.3))
    p.setBrush(Qt.NoBrush)
    p.drawRect(paper)
    for x in (paper.left(), paper.right()):  # marcas de registro
        for y in (paper.top(), paper.bottom()):
            p.drawLine(QPointF(x - m, y), QPointF(x + m, y))
            p.drawLine(QPointF(x, y - m), QPointF(x, y + m))
    p.setPen(QPen(_c(accent), 1.3))
    ydim, xdim = paper.top() - 1.8 * m, paper.right() + 1.8 * m
    for a, b in ((QPointF(box.left(), ydim), QPointF(box.right(), ydim)),
                 (QPointF(xdim, box.top()), QPointF(xdim, box.bottom()))):
        p.drawLine(a, b)
        for end in (a, b):
            p.drawLine(end + QPointF(-4, 4), end + QPointF(4, -4))
    n = 48 if light else 96  # osciloscopio sobre la cuadrícula, bajo el título
    x0, x1, mid = 0.07 * avail, 0.6 * avail, 0.74 * h
    levels = s.levels(n // 4)
    pts = []
    for i in range(n + 1):
        u = i / n
        v = levels[min(len(levels) - 1, int(u * len(levels)))]
        env = math.sin(math.pi * u) ** 0.5
        pts.append(QPointF(x0 + (x1 - x0) * u, mid - 0.085 * h * v * env * math.sin(u * n * 0.55 - 7 * s.pos)))
    p.setPen(QPen(_c(bp.INK, 90), 1, Qt.DashLine))
    p.drawLine(QPointF(x0, mid), QPointF(x1, mid))
    p.setPen(QPen(ink, max(1.5, 0.003 * h)))
    p.drawPolyline(QPolygonF(pts))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "blueprint")
    light = win.quality.light
    accent = color.legible(bp.tone(tuple(win.rgb)), bp.BG, 4.5)
    pal = [tuple(c) for c in (win.snap or {}).get("palette") or [accent]]
    accent2 = color.duet([accent] + pal[1:2], bp.BG)
    dpr = win.devicePixelRatioF()
    snap = win.snap or {}
    avail = w - win.reserved
    key = (w, h, win.reserved, accent, light, dpr, snap.get("title"), snap.get("artist"))
    if st.get("bg_key") != key:  # papel, plano y marco ya; lo demás, una capa por fotograma en los siguientes
        st["bg_key"] = key
        st["paper"], st["plan"], st["frame"] = _grid(w, h, dpr), _plan(w, h, avail, dpr), _frame(win, w, h, accent, dpr)
        st["hatch"] = st["lit"] = st["lamp"] = st["pencil"] = None
    elif st["lit"] is None:
        st["lit"] = _grid(w, h, dpr, lit=True)
    elif not light and st["hatch"] is None:
        st["hatch"] = _plan(w, h, avail, dpr, chorus=True)
    elif not light and st["lamp"] is None:
        st["lamp"], st["pencil"] = _sprite("lamp", dpr), _sprite("pencil", dpr)
    pos = win.position() if win.snap else 0.0
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = bp.lines_at(times, ends, pos)
    A = arc.read(win, st, now, pos)
    _scenery(win, p, st, now, pos, w, h, light, accent, A, pos - times[new] if new >= 0 else 99.0)
    _live_block(win, p, st, w, h, new, accent)
    if vistas.status(win, p, bp.INK):
        return
    if new < 0:
        return win._message(p, "♪", rgb=bp.INK)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing, not light)
    s = vistas.solo(win, now)
    if s:  # el título se aparta a la izquierda (y encoge) para dejar la lámina
        _sheet_art(p, s, accent, w, h, avail, light)
        p.save()
        left = 0.8 * avail - 0.62 * min(0.28 * h, 0.27 * avail)
        k = 1 - s.level * (1 - min(0.8, (left - 0.42 * avail) / (0.42 * avail)))
        p.translate(avail * (0.5 - 0.1 * s.level), bp.TEXT_Y * h)
        p.scale(k, k)
        p.translate(-avail / 2, -bp.TEXT_Y * h)
    L = _line(win, st, idx[new], ends[new], w, h, dpr)
    tint = accent2 if L["v2"] else accent
    front = None
    if old >= 0 and a_old > 0.004:  # la vieja solo a la derecha de la goma; la nueva, a su izquierda
        Lo = _line(win, st, idx[old], ends[old], w, h, dpr)
        ext = [e for e in (_extent(Lo), _extent(L)) if e]
        k = bp.wipe(a_old)
        x_l, x_r = min(e[0] for e in ext), max(e[1] for e in ext)
        front = x_l + k * (x_r - x_l + 0.4 * Lo["px"])
        p.save()
        p.setClipRect(QRectF(front, 0, w - front, h))
        _draw_line(p, st, pos, Lo, accent2 if Lo["v2"] else accent, light, dpr, 1.0, 99.0, True)
        p.restore()
        a_new = bp.peek(a_new, k)
    dage = now - win.drop_t
    e, ca = bp.extrude(dage)
    lock = st.get("ex")
    if (e > 0 or ca > 0) and (lock is None or lock[0] != win.drop_t):  # la palabra que se extruye queda fija
        i = max([j for j, t in enumerate(L["times"]) if t <= pos] or [0])
        lock = st["ex"] = (win.drop_t, idx[new], i)
    li = lock[2] if lock and lock[0] == win.drop_t and lock[1] == idx[new] and (e > 0 or ca > 0) else -1
    if front is not None:
        p.save()
        p.setClipRect(QRectF(0, 0, front, h))
    if li >= 0:
        _extrusion(p, st, L, li, e, tint, light, dpr, a_new)
    _draw_line(p, st, pos, L, tint, light, dpr, a_new, pos - t_in, lock=li, e=e)
    if front is not None:
        p.restore()
        _eraser(p, front, ext[0][2] if len(ext) == 1 else min(x[2] for x in ext),
                max(x[3] for x in ext), k, tint, light)
    _construct(p, w, h, L, bp.construct(dage) * (0.6 if light else 1.0), tint)
    if li >= 0:
        _wire(p, L, li, e, ca * a_new, tint)
    cur = [(L, ("side",))]
    if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
        cur.insert(0, (_line(win, st, idx[new + 1], ends[new + 1], w, h, dpr), ("ghost", "ink")))
    if s:
        p.restore()
    _warm(st, cur, dpr, light, tint)
    p.setOpacity(1.0)

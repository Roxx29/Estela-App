"""Cómic (pintura): página nocturna horneada, una viñeta por línea y rótulos con contorno negro.

Orden: página (horneada) → líneas de velocidad → viñeta que se va → estallido → viñeta actual → estrella del drop.
Viñetas, palabras y estrellas se hornean; por fotograma solo se pegan imágenes.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF)

from . import color, comic, kinetic, lyrics, vistas

WHITE, BLACK, INK = (255, 255, 255), (0, 0, 0), (7, 6, 14)
CREAM = (255, 248, 232)
CY = 0.45  # centro de la viñeta (·alto); abajo queda la barra de controles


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


def _dots(q, rect, rgb, alpha, step, focus, reach):
    """Trama de puntos: gordos en `focus`, desaparecen a la distancia `reach`."""
    q.setBrush(QColor(*rgb, alpha))
    fx, fy = focus
    row, y = 0, rect.top()
    while y < rect.bottom() + step:
        x = rect.left() + (step / 2 if row % 2 else 0)
        while x < rect.right() + step:
            r = 0.62 * step * (1 - math.hypot(x - fx, y - fy) / reach)
            if r > 0.6:
                q.drawEllipse(QPointF(x, y), r, r)
            x += step
        y += step * 0.87
        row += 1


def _rays(q, cx, cy, radius, rgb, alpha, n=18):
    q.setBrush(QColor(*rgb, alpha))
    for k in range(n):
        a, da = 2 * math.pi * k / n, math.pi / n * 0.8
        q.drawPolygon(_poly([(cx, cy), (cx + radius * math.cos(a), cy + radius * math.sin(a)),
                             (cx + radius * math.cos(a + da), cy + radius * math.sin(a + da))]))


def _frame(q, pts, fill, paint_inside):
    """Viñeta de fondo: relleno, contenido recortado y marco de tinta."""
    path = QPainterPath()
    path.addPolygon(_poly(pts))
    path.closeSubpath()
    q.save()
    q.setClipPath(path)
    q.fillRect(path.boundingRect(), QColor(*fill))
    paint_inside(path.boundingRect())
    q.restore()
    q.setPen(QPen(QColor(150, 140, 185, 90), 1.5))
    q.setBrush(Qt.NoBrush)
    q.drawPath(path)
    q.setPen(Qt.NoPen)


def _city(q, r, c1, rnd, step):
    """Luna grande y dos filas de azoteas con ventanas encendidas."""
    sky = QLinearGradient(0, r.top(), 0, r.bottom())
    sky.setColorAt(0, QColor(*color.mix(INK, c1, 0.18)))
    sky.setColorAt(1, QColor(*color.mix(INK, c1, 0.75)))
    q.fillRect(r, sky)
    mx, my, mr = r.left() + 0.20 * r.width(), r.top() + 0.40 * r.height(), 0.22 * r.height()
    _dots(q, QRectF(mx - 3 * mr, my - 3 * mr, 6 * mr, 6 * mr), color.mix(c1, WHITE, 0.45), 120, step, (mx, my), 3 * mr)
    q.setBrush(QColor(255, 244, 205))
    q.drawEllipse(QPointF(mx, my), mr, mr)
    q.setBrush(QColor(233, 214, 170))
    for dx, dy, s in ((0.3, -0.2, 0.24), (-0.25, 0.25, 0.18), (0.25, 0.4, 0.11)):
        q.drawEllipse(QPointF(mx + dx * mr, my + dy * mr), s * mr, s * mr)
    for far in (True, False):
        x = r.left()
        while x < r.right():
            bw = r.width() * rnd.uniform(0.05, 0.11)
            bh = r.height() * (rnd.uniform(0.30, 0.62) if far else rnd.uniform(0.14, 0.40))
            top = r.bottom() - bh
            q.setBrush(QColor(*color.mix(INK, c1, 0.28 if far else 0.02)))
            q.drawRect(QRectF(x, top, bw, bh))
            if rnd.random() < 0.3:
                q.drawRect(QRectF(x + bw / 2 - 1, top - 0.08 * r.height(), 2, 0.08 * r.height()))
            if not far:
                q.setBrush(QColor(255, 214, 110, 200))
                for wy in range(int(top) + 7, int(r.bottom()) - 6, 11):
                    for wx in range(int(x) + 6, int(x + bw) - 7, 10):
                        if rnd.random() < 0.28:
                            q.drawRect(wx, wy, 4, 5)
            x += bw + 1


def _page(w, h, avail, c1, c2, light, dpr):
    """La página entera: viñetas de fondo con trama, ciudad nocturna y rayos."""
    pm, q = _pixmap(w, h, dpr)
    q.fillRect(QRectF(0, 0, w, h), QColor(*INK))
    rnd = random.Random(5)
    g = 0.016 * h
    step = max(7.0, h * (0.022 if light else 0.013))
    lit1, lit2 = color.mix(c1, WHITE, 0.18), color.mix(c2, WHITE, 0.18)

    def tone(rgb, f, focus_x, focus_y, reach, dot):
        return (color.mix(INK, rgb, f),
                lambda r: _dots(q, r, dot, 105, step, (r.left() + focus_x * r.width(), r.top() + focus_y * r.height()),
                                reach * max(r.width(), r.height())))

    y1, y2 = 0.36 * h, 0.70 * h
    _frame(q, [(g, g), (0.66 * w, g), (0.61 * w, y1), (g, y1 + 0.03 * h)], INK,
           lambda r: _city(q, r, c1, rnd, step))

    def burst(r):
        _rays(q, r.center().x() + 0.12 * r.width(), r.center().y(), w * 0.5, lit2, 48)
        _dots(q, r, INK, 190, step, (r.right(), r.top()), 0.8 * r.width())

    _frame(q, [(0.66 * w + g, g), (w - g, g), (w - g, y1 - 0.04 * h), (0.61 * w + g, y1)], color.mix(INK, c2, 0.55),
           burst)
    _frame(q, [(g, y1 + 0.03 * h + g), (0.30 * w, y1 + g), (0.24 * w, y2), (g, y2 - 0.02 * h)],
           *tone(c2, 0.30, 0.0, 1.0, 1.0, lit2))
    _frame(q, [(0.30 * w + g, y1 + g), (w - g, y1 - 0.04 * h + g), (w - g, y2 + 0.03 * h), (0.24 * w + g, y2)],
           *tone(c1, 0.24, 1.0, 0.0, 0.75, lit1))
    _frame(q, [(g, y2 - 0.02 * h + g), (0.40 * w, y2 + g), (0.44 * w, h - g), (g, h - g)],
           *tone(c1, 0.34, 0.0, 1.0, 0.9, lit1))

    def streaks(r):
        for _ in range(16 if light else 36):
            x, y = rnd.uniform(r.left(), r.right()), rnd.uniform(r.top(), r.bottom())
            ln = rnd.uniform(0.05, 0.16) * w
            q.setBrush(QColor(*lit2, rnd.randint(30, 85)))
            q.drawPolygon(_poly([(x, y), (x + ln, y - ln * 0.22), (x + 3, y + 3)]))

    _frame(q, [(0.40 * w + g, y2 + g), (w - g, y2 + 0.03 * h + g), (w - g, h - g), (0.44 * w + g, h - g)],
           color.mix(INK, c2, 0.25), streaks)
    q.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, 40))  # la página queda detrás de la viñeta
    q.end()
    return pm


# --- letra ---

def _font(px, italic=False):
    f = QFont("Impact")
    f.setStyleHint(QFont.SansSerif)
    f.setPixelSize(max(8, round(px)))
    f.setLetterSpacing(QFont.PercentageSpacing, 104)
    f.setItalic(italic)
    return f


def _letters(text, px, fill, dpr, italic=False):
    """Rótulo con contorno negro grueso y sombra de tinta."""
    font = _font(px, italic)
    fm = QFontMetricsF(font)
    pad = 0.2 * px
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    pen = QPen(QColor(*BLACK), max(3.0, 0.14 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    q.translate(0.045 * px, 0.06 * px)
    q.strokePath(path, pen)
    q.translate(-0.045 * px, -0.06 * px)
    q.strokePath(path, pen)
    q.fillPath(path, QColor(*fill))
    q.end()
    return pm


def _word_pms(st, text, px, fills, dpr, italic):
    """(pendiente, cantada, viva) en caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), fills, dpr, italic)
    out = cache.get(key)
    if out is None:
        if len(cache) > 60:
            cache.clear()
        out = cache[key] = tuple(_letters(text, px, f, dpr, italic) for f in fills)
    return out


def _panel(pw, ph, rgb, deg, tail, light, dpr, seed):
    """La viñeta (sombra, filo blanco, tinta, rayos, trama y bocadillo), ya girada."""
    rad = math.radians(abs(deg))
    mw = pw * math.cos(rad) + ph * math.sin(rad) + 70
    mh = ph * math.cos(rad) + pw * math.sin(rad) + 110
    pm, q = _pixmap(mw, mh, dpr)
    q.translate(mw / 2, mh / 2)
    q.rotate(deg)
    rnd = random.Random(seed)
    j = lambda: rnd.uniform(-7, 7)
    x, y = pw / 2, ph / 2
    body = QPainterPath()
    body.addPolygon(_poly([(-x + j(), -y + j()), (x + j(), -y + j()), (x + j(), y + j()), (-x + j(), y + j())]))
    body.closeSubpath()
    tx = tail * 0.28 * pw
    point = QPainterPath()
    point.addPolygon(_poly([(tx - 26, y - 14), (tx + 26, y - 14), (tx + tail * 40, y + 40)]))
    point.closeSubpath()
    shape = body.united(point)
    q.translate(11, 13)
    q.fillPath(shape, QColor(0, 0, 0, 170))
    q.translate(-11, -13)
    q.strokePath(shape, QPen(QColor(*CREAM), 16, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.fillPath(shape, QColor(*rgb))
    q.save()
    q.setClipPath(body)
    _rays(q, 0, 0, pw, color.mix(rgb, WHITE, 0.45), 30, 22)
    step = 13 if light else 9
    box = QRectF(-x - 8, -y - 8, pw + 16, ph + 16)
    _dots(q, box, color.mix(rgb, BLACK, 0.65), 215, step, (x, y), 0.62 * pw)
    _dots(q, box, color.mix(rgb, WHITE, 0.55), 110, step, (-x, -y), 0.48 * pw)
    q.restore()
    q.strokePath(shape, QPen(QColor(*BLACK), 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.end()
    return pm


def _line(win, st, idx, w, h, c1, c2, pop, light, dpr):
    """Viñeta de la línea idx, una vez: fondo, palabras y sus sitios respecto al centro."""
    lines = st.setdefault("lines", {})
    out = lines.get(idx)
    if out is not None:
        return out
    if len(lines) > 5:
        lines.clear()
    words = [x.upper() for x in lyrics.words(win.lines[idx][1])]
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    fill = c2 if agent == "v2" else c1
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    room = 0.80 * avail
    px = comic.SIZE * h
    while True:  # 2 filas; 3 solo con la letra ya en el mínimo
        fm = QFontMetricsF(_font(px))
        scale = [0.72 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(t) * s for t, s in zip(words, scale)]
        space = 0.30 * px
        rows = kinetic.wrap(widths, space, room)
        small = px <= comic.SIZE_MIN * h
        if len(rows) <= (3 if small else 2) and (max(widths, default=0) <= room or small):
            break
        if px <= comic.SIZE_FLOOR * h:
            break
        px = max(comic.SIZE_FLOOR * h, px * 0.9)
    widest = max(widths, default=0)
    if widest > room:  # una palabra enorme se encoge, no se sale
        scale = [s * min(1.0, room / wd) for s, wd in zip(scale, widths)]
        widths = [min(wd, room) for wd in widths]
        rows = kinetic.wrap(widths, space, room)
    lh = 1.17 * px
    spots = [(0.0, 0.0)] * len(words)
    for r, row in enumerate(rows):
        x = -(sum(widths[i] for i in row) + space * (len(row) - 1)) / 2
        for i in row:
            spots[i] = (x + widths[i] / 2, (r - (len(rows) - 1) / 2) * lh + (0.12 * px if bgs[i] else 0))
            x += widths[i] + space
    inner = max((sum(widths[i] for i in row) + space * (len(row) - 1) for row in rows), default=0)
    pw = min(0.92 * avail, max(0.46 * avail, inner + 1.3 * px))
    ph = min(0.60 * h, max(0.30 * h, len(rows) * lh + 0.11 * h))
    deg = 0.0 if light else comic.tilt(idx)
    vivid = color.mix(fill, WHITE, 0.45)
    fills = (vivid, CREAM, pop)
    bgfills = (vivid, color.mix(fill, WHITE, 0.72), color.mix(pop, WHITE, 0.4))
    pms = [_word_pms(st, t, px, bgfills if b else fills, dpr, b) for t, b in zip(words, bgs)]
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = lines[idx] = {"panel": _panel(pw, ph, fill, deg, 1 if agent == "v2" else -1, light, dpr, idx),
                        "pw": pw, "ph": ph, "deg": deg, "pms": pms, "spots": spots, "scale": scale, "px": px,
                        "times": times, "ends": ends}
    return out


def _vignette(p, L, cx, cy, pos, scale=1.0, turn=0.0, alpha=1.0):
    p.save()
    p.translate(cx, cy)
    if scale != 1.0 or turn:
        p.rotate(turn)
        p.scale(scale, scale)
    vistas.blit(p, L["panel"], 0, 0, alpha=alpha)
    if L["deg"]:
        p.rotate(L["deg"])
    cur = []
    for i, (x, y) in enumerate(L["spots"]):
        if i >= len(L["times"]):
            continue
        tw = pos - L["times"][i]
        fill, live, jump, k = comic.word(tw, L["ends"][i] - L["times"][i])
        pend, sung, lit = L["pms"][i]
        if live > 0:  # la viva va al final, por encima de sus vecinas
            room = min(1.0, 2.0 * L["px"] * sung.devicePixelRatio() / sung.width())  # las largas crecen menos
            cur.append((x, y - jump * L["px"], (1 + (k - 1) * room) * L["scale"][i], fill, live, sung, lit))
        else:
            vistas.blit(p, pend if tw < 0 else sung, x, y, L["scale"][i], alpha)
    for x, y, k, fill, live, sung, lit in cur:
        r = vistas.blit(p, sung, x, y, k, alpha)
        if fill > 0:  # el color vivo entra de izquierda a derecha
            p.setOpacity(alpha * live)
            p.drawPixmap(QRectF(r.x(), r.y(), r.width() * fill, r.height()), lit,
                         QRectF(0, 0, lit.width() * fill, lit.height()))
    p.restore()


# --- golpe y drop ---

def _speed_lines(p, cx, cy, avail, h, strength, seed, rgb):
    """Líneas de velocidad desde los bordes hacia la viñeta."""
    rnd = random.Random(seed)
    p.setOpacity(min(1.0, strength))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*rgb, 190))
    far = math.hypot(avail, h) * 0.6
    for k in range(30):
        a = 2 * math.pi * (k + rnd.random()) / 30
        ca, sa = math.cos(a), math.sin(a) * 0.75
        inner = far * (rnd.uniform(0.62, 0.82) - 0.10 * (1 - strength))
        half = rnd.uniform(2.0, 7.0)
        ox, oy = cx + far * 1.3 * ca, cy + far * 1.3 * sa
        p.drawPolygon(_poly([(cx + inner * ca, cy + inner * sa), (ox - half * sa, oy + half * ca),
                             (ox + half * sa, oy - half * ca)]))


def _star(st, radius, fill, core, text, dpr, seed):
    """Estallido en estrella (con onomatopeya si hay texto), horneado."""
    cache = st.setdefault("stars", {})
    key = (round(radius), fill, text, dpr, seed)
    out = cache.get(key)
    if out is None:
        if len(cache) > 12:
            cache.clear()
        side = 2 * radius + 24
        pm, q = _pixmap(side, side, dpr)
        q.translate(side / 2, side / 2)
        for k, rgb in ((1.0, fill), (0.68, core)):
            poly = _poly([(x * radius * k, y * radius * k * 0.82) for x, y in comic.star(13, 0.66, seed)])
            q.setBrush(QColor(*rgb))
            q.setPen(QPen(QColor(*BLACK), 7 if k == 1.0 else 3, Qt.SolidLine, Qt.RoundCap, Qt.MiterJoin))
            q.drawPolygon(poly)
        if text:
            label = _letters(text, radius * 0.52, CREAM, dpr)
            lw = label.width() / dpr
            fit = min(1.0, 1.55 * radius / lw)
            q.rotate(-7)
            q.scale(fit, fit)
            q.drawPixmap(QPointF(-lw / 2, -label.height() / dpr / 2), label)
        q.end()
        out = cache[key] = pm
    return out


def paint(win, p, now, w, h):
    st = vistas.state(win, "comic")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    rgb = tuple(win.rgb)
    c1, c2, pop = comic.tones(rgb)
    key = (w, h, dpr, win.reserved, rgb, light)
    if st.get("key") != key:
        st.clear()
        st["key"] = key
        st["page"] = _page(w, h, w - win.reserved, c1, c2, light, dpr)
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, st["page"])
    if vistas.status(win, p, color.legible(c1, INK)):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=color.legible(c1, INK))
    avail = w - win.reserved
    cx, cy = avail / 2, CY * h
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    # golpe: como mucho tres por segundo (fotosensibilidad)
    hit = st.get("hit")
    if hit is None or win.beat_t - hit >= comic.FLASH_GAP or win.beat_t < hit:
        st["hit"], st["hits"] = win.beat_t, st.get("hits", 0) + 1
    strength = comic.burst(now - st["hit"])
    if strength and not light:
        _speed_lines(p, cx, cy, avail, h, strength, st["hits"], color.mix(c1, WHITE, 0.75))
    age = pos - win.lines[idx][0]
    L = None
    has_words = bool(lyrics.words(win.lines[idx][1]))
    gone = comic.leave(age)
    moving = comic.stamp(age) if age < comic.STAMP else None
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light and not moving and not gone)
    if gone and idx > 0 and lyrics.words(win.lines[idx - 1][1]):
        old = _line(win, st, idx - 1, w, h, c1, c2, pop, light, dpr)
        k, alpha = gone
        _vignette(p, old, cx - k * (cx + old["pw"] * 0.7), cy, pos, turn=0.0 if light else -7 * k, alpha=alpha)
    if has_words:
        L = _line(win, st, idx, w, h, c1, c2, pop, light, dpr)
        if strength:  # estallido en una esquina, alternando; por detrás para no tapar la letra
            n = st["hits"]
            sx, sy = ((-1, -1), (1, 1), (1, -1), (-1, 1))[n % 4]
            pm = _star(st, 0.19 * h, pop, c1, "", dpr, n % 3)
            vistas.blit(p, pm, cx + sx * (L["pw"] / 2), cy + sy * (L["ph"] / 2), 0.7 + 0.45 * (1 - strength),
                        min(1.0, 1.6 * strength ** 0.5))
        if moving:
            s, turn, alpha = moving
            _vignette(p, L, cx, cy, pos, s, 0.0 if light else turn * (1 if L["deg"] > 0 else -1), alpha)
        else:
            _vignette(p, L, cx, cy, pos)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    boom = comic.drop(now - win.drop_t)
    if boom:
        s, alpha = boom
        n = st.get("drops", 0)
        if st.get("drop_t") != win.drop_t:
            n += 1
            st["drop_t"], st["drops"] = win.drop_t, n
        r = 0.19 * h
        pm = _star(st, r, pop, c2, comic.ONOMATOPEIAS[(n - 1) % len(comic.ONOMATOPEIAS)], dpr, 21)
        top = cy - (L["ph"] / 2 if L else 0.2 * h)
        x = min(avail - r - 8, cx + (L["pw"] / 2 if L else 0.25 * avail) - 0.5 * r + 20)
        vistas.blit(p, pm, x, max(0.85 * r, top - 0.15 * r - 30), s, alpha)
    p.restore()
    p.setOpacity(1.0)

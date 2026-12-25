"""Marquesina (pintura): telón y cartel horneados, marco que corre y letras-canal llenas de bombillas.

Cada palabra se compone una vez en tres estados (apagada, cantada, encendida); por fotograma solo se pegan.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from . import color, kinetic, lyrics, marquee, vistas

WHITE = (255, 255, 255)
WARM = (255, 232, 170)
NIGHT = (10, 6, 10)
AMBER = (255, 197, 107)  # cantada
SIZE, SIZE_MIN = 0.2, 0.065  # cuerpo de letra (·alto)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _bulb(r, rgb, dpr, halo=0.0, lit=True):
    """Sprite de una bombilla de radio r: vidrio con brillo y, encendida en Alta, halo."""
    R = r * (2.3 if halo else 1.15)
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    c = QPointF(R, R)
    if halo:
        g = QRadialGradient(c, R)
        g.setColorAt(0.3, QColor(*color.mix(rgb, (255, 150, 40), 0.35), round(255 * halo)))
        g.setColorAt(1, QColor(*rgb, 0))
        q.setBrush(g)
        q.drawEllipse(c, R, R)
    g = QRadialGradient(R - 0.25 * r, R - 0.3 * r, 1.3 * r)
    g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.95 if lit else 0.3)))
    g.setColorAt(0.55, QColor(*rgb))
    g.setColorAt(1, QColor(*color.mix(rgb, NIGHT, 0.2 if lit else 0.45)))
    q.setBrush(g)
    q.drawEllipse(c, r, r)
    q.end()
    return pm


def _layout(w, h, avail):
    """Rectángulo del cartel: deja sitio arriba para el copete y abajo para los controles."""
    mx = 0.055 * avail
    return QRectF(mx, 0.14 * h, avail - 2 * mx, 0.68 * h)


# --- fondo ---

def _scene(w, h, avail, c1, light, dpr):
    pm, q = _pixmap(w, h, dpr)
    q.fillRect(QRectF(0, 0, w, h), QColor(*NIGHT))
    n = max(6, round(w / (0.14 * h)))
    sw = w / n
    for i in range(n):  # telón: paños alternos con pliegue
        base = color.mix(NIGHT, c1, 0.56 if i % 2 else 0.24)
        g = QLinearGradient(i * sw, 0, (i + 1) * sw, 0)
        g.setColorAt(0, QColor(*color.mix(base, NIGHT, 0.55)))
        g.setColorAt(0.45, QColor(*color.mix(base, c1, 0.18)))
        g.setColorAt(1, QColor(*color.mix(base, NIGHT, 0.6)))
        q.fillRect(QRectF(i * sw, 0, sw + 1, h), g)
    shade = QLinearGradient(0, 0, 0, h)
    for at, a in ((0, 90), (0.3, 0), (0.62, 40), (1, 215)):
        shade.setColorAt(at, QColor(*NIGHT, a))
    q.fillRect(QRectF(0, 0, w, h), shade)
    v = 0.065 * h
    for i in range(n):  # bambalina festoneada
        path = QPainterPath(QPointF(i * sw, 0))
        path.lineTo(i * sw, v * 0.6)
        path.quadTo((i + 0.5) * sw, v * 1.55, (i + 1) * sw, v * 0.6)
        path.lineTo((i + 1) * sw, 0)
        q.setPen(QPen(QColor(*color.mix(WARM, c1, 0.25), 170), max(1.0, 0.004 * h)))
        q.setBrush(QColor(*color.mix(NIGHT, c1, 0.5 if i % 2 else 0.72)))
        q.drawPath(path)
    q.setPen(Qt.NoPen)

    board = _layout(w, h, avail)
    cx, gold = board.center().x(), color.mix((255, 196, 92), c1, 0.12)
    if not light:  # resplandor cálido alrededor del cartel
        g = QRadialGradient(cx, board.center().y(), 0.65 * board.width())
        g.setColorAt(0.4, QColor(*color.mix(c1, WARM, 0.4), 95))
        g.setColorAt(1, QColor(*c1, 0))
        q.fillRect(QRectF(0, 0, w, h), g)
    q.setBrush(QColor(0, 0, 0, 110))
    q.drawRoundedRect(board.translated(0, 0.018 * h), 0.04 * h, 0.04 * h)

    crest = QPointF(cx, board.top())  # copete: medio sol con rayos
    r = 0.125 * h
    half = QRectF(cx - r, crest.y() - r * 0.95, 2 * r, 1.9 * r)
    q.setPen(QPen(QColor(*gold), 0.008 * h))
    q.setBrush(QColor(*color.mix(NIGHT, c1, 0.55)))
    q.drawPie(half, 0, 180 * 16)
    q.setPen(Qt.NoPen)
    for i in range(9):
        if i % 2 == 0:
            q.setBrush(QColor(*color.mix(c1, gold, 0.45), 150))
            q.drawPie(half.adjusted(7, 7, -7, -7), i * 20 * 16, 20 * 16)

    g = QLinearGradient(0, board.top(), 0, board.bottom())
    g.setColorAt(0, QColor(*color.mix(gold, WHITE, 0.25)))
    g.setColorAt(0.5, QColor(*color.mix(gold, NIGHT, 0.45)))
    g.setColorAt(1, QColor(*color.mix(gold, NIGHT, 0.2)))
    q.setBrush(g)
    q.drawRoundedRect(board, 0.04 * h, 0.04 * h)
    band = 0.052 * h
    q.setBrush(QColor(*color.mix(NIGHT, c1, 0.42)))  # carril de las bombillas
    q.drawRoundedRect(board.adjusted(5, 5, -5, -5), 0.035 * h, 0.035 * h)
    face = board.adjusted(band, band, -band, -band)
    q.setPen(QPen(QColor(*gold), max(2.0, 0.006 * h)))
    g = QRadialGradient(face.center(), face.width() * 0.6)
    g.setColorAt(0, QColor(*color.mix(NIGHT, c1, 0.2)))
    g.setColorAt(1, QColor(*NIGHT))
    q.setBrush(g)
    q.drawRoundedRect(face, 0.02 * h, 0.02 * h)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(QColor(*gold, 90), 1.2))
    q.drawRoundedRect(face.adjusted(9, 9, -9, -9), 0.012 * h, 0.012 * h)
    q.setPen(Qt.NoPen)

    star = QPainterPath()  # estrella del copete
    sc = QPointF(cx, board.top() - 0.052 * h)
    from math import cos, pi, sin
    for k in range(10):
        rr = 0.043 * h * (1 if k % 2 == 0 else 0.45)
        pt = QPointF(sc.x() + rr * sin(k * pi / 5), sc.y() - rr * cos(k * pi / 5))
        star.lineTo(pt) if k else star.moveTo(pt)
    star.closeSubpath()
    q.setBrush(QColor(*color.mix(WARM, gold, 0.3)))
    q.drawPath(star)

    br = 0.0115 * h
    rail = board.adjusted(band / 2 + 1, band / 2 + 1, -band / 2 - 1, -band / 2 - 1)
    frame = marquee.frame_points(rail.x(), rail.y(), rail.width(), rail.height(), br * (4.6 if light else 3.3))
    off = _bulb(br, color.mix(NIGHT, gold, 0.42), dpr, lit=False)
    on = _bulb(br, WARM, dpr, 0.0 if light else 0.5)
    for x, y, _ in frame:
        vistas.blit(q, off, x, y)
    for k in range(9):  # bombillas quietas del copete
        a = pi * (k + 0.5) / 9
        vistas.blit(q, on, cx + 0.95 * r * cos(a), crest.y() - 0.9 * r * sin(a), 0.75)
    q.end()
    return pm, frame, on


def _frame(p, frame, on, pos, now, win):
    drop, beat = now - win.drop_t, now - win.beat_t
    half = on.width() / on.devicePixelRatio() / 2
    for i, (x, y, d) in enumerate(frame):
        a = max(marquee.chase(i, pos, drop), marquee.wave(d, beat))
        if a > 0.02:
            p.setOpacity(min(1.0, a))
            p.drawPixmap(QPointF(x - half, y - half), on)
    p.setOpacity(1.0)


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Black)
        f.setLetterSpacing(QFont.PercentageSpacing, 108)
        st[key] = f
    return f


def _word(st, text, px, tint, c1, light, dpr):
    """(apagada, cantada, encendida, margen) de una palabra, en caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), tint, c1, light, dpr)
    out = cache.get(key)
    if out is not None:
        return out
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pitch = max(3.6, px * (0.085 if light else 0.062))
    br = pitch * 0.47
    pad = round(px * 0.14) + 2
    ww, hh = fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    mask = QImage(max(1, round(ww)), max(1, round(hh)), QImage.Format_Alpha8)
    mask.fill(0)
    q = QPainter(mask)
    q.setRenderHint(QPainter.Antialiasing)
    q.fillPath(path, QColor(0, 0, 0))
    q.end()
    pts = marquee.sample(bytes(mask.constBits()), mask.bytesPerLine(), mask.width(), mask.height(), pitch,
                         pad + fm.ascent())
    rim = max(1.2, px * 0.022)
    states = (  # (cuerpo, filo, bombilla, halo, encendida)
        (color.mix(NIGHT, tint, 0.10), color.mix(NIGHT, tint, 0.68), color.mix(NIGHT, tint, 0.52), 0.0, False),
        (color.mix(NIGHT, AMBER, 0.30), color.mix(NIGHT, AMBER, 0.9), AMBER, 0.0, True),
        (color.mix(c1, NIGHT, 0.30), color.mix(tint, WHITE, 0.6), color.mix(tint, WHITE, 0.55),
         0.0 if light else 0.42, True))
    pms = []
    for body, edge, glass, halo, lit in states:
        pm, q = _pixmap(ww, hh, dpr)
        if halo:  # aura alrededor de la palabra que suena
            for width, a in ((px * 0.17, 45), (px * 0.09, 80)):
                q.strokePath(path, QPen(QColor(*color.mix(c1, WARM, 0.45), a), width, Qt.SolidLine, Qt.RoundCap,
                                        Qt.RoundJoin))
        q.strokePath(path, QPen(QColor(*edge), 2 * rim, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.fillPath(path, QColor(*body))
        sprite = _bulb(br, glass, dpr, halo, lit)
        for x, y in pts:
            vistas.blit(q, sprite, x, y)
        q.end()
        pms.append(pm)
    if len(cache) > 36:  # en 4K ~1 MB por imagen
        cache.clear()
    out = cache[key] = (*pms, pad)
    return out


def _line(win, st, idx, w, h, c1, c2, light, dpr):
    """Composición de la línea idx, una vez: imágenes, sitios y tiempos."""
    key = ("line", idx, w, h, win.reserved, c1, light, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) > 3:
        for k in old:
            del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = color.mix(WARM, c2, 0.6) if agent == "v2" else color.mix(WARM, c1, 0.3) if agent == "v1000" else WARM
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    board = _layout(w, h, avail)
    room = board.width() - 0.19 * h
    px = SIZE * h
    while True:  # como mucho 3 filas; si no caben, letra más pequeña
        fm = QFontMetricsF(_font(st, px))
        scale = [0.72 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.3 * px
        rows = kinetic.wrap(widths, space, room)
        lh = 1.06 * px
        widest = max(widths, default=0)
        if (len(rows) <= 3 and len(rows) * lh <= board.height() - 0.16 * h and widest <= room) or px <= SIZE_MIN * h:
            break
        px = max(SIZE_MIN * h, px * 0.9)
    fit = min(1.0, room / widest) if widest else 1.0  # una palabra enorme se encoge, no se sale
    if fit < 1:
        widths = [x * fit for x in widths]
        scale = [s * fit for s in scale]
        rows = kinetic.wrap(widths, space, room)
    rows = rows[:4]
    boxes = [None] * len(words)
    pms = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        cy = board.center().y() + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            pms[i] = _word(st, words[i], px, tint, c1, light, dpr)
            pm, s = pms[i][0], scale[i]
            pw, ph = pm.width() / dpr * s, pm.height() / dpr * s
            boxes[i] = QRectF(x + widths[i] / 2 - pw / 2, cy - ph / 2, pw, ph)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"pms": pms, "boxes": boxes, "times": times, "ends": ends, "px": px}
    return out


def _part(p, pm, rect, x0, x1, alpha):
    """La franja x0..x1 (0..1) de una imagen, en su sitio."""
    if x1 <= x0 or alpha <= 0.01:
        return
    p.setOpacity(min(1.0, alpha))
    p.drawPixmap(QRectF(rect.x() + x0 * rect.width(), rect.y(), (x1 - x0) * rect.width(), rect.height()), pm,
                 QRectF(x0 * pm.width(), 0, (x1 - x0) * pm.width(), pm.height()))


def _words(p, L, pos, fade, lift, sweep, pop):
    """Pinta una línea. sweep: None o (centro x, semiancho, edad del golpe) de la ola sobre lo cantado."""
    for i, box in enumerate(L["boxes"]):
        if box is None or i >= len(L["times"]):
            continue
        off, sung, lit, _ = L["pms"][i]
        rect = box.translated(0, -lift) if lift else box
        frac, a, done = marquee.ignite(pos - L["times"][i], L["ends"][i] - L["times"][i])
        if pop and a > 0:  # la que suena crece un poco al encenderse y vuelve al apagarse
            grow = pop * a * frac / 2
            rect = rect.adjusted(-grow * rect.width(), -grow * rect.height(), grow * rect.width(),
                                 grow * rect.height())
        if done:
            _part(p, sung, rect, 0, 1, 0.9 * fade)
            _part(p, lit, rect, 0, 1, a * fade)
        else:
            _part(p, off, rect, frac, 1, fade)
            _part(p, lit, rect, 0, frac, fade)
        if sweep and done and a < 0.6:
            cx, half, age = sweep
            boost = marquee.wave(abs(rect.center().x() - cx) / half, age)
            _part(p, lit, rect, 0, 1, 0.55 * boost * fade)


def paint(win, p, now, w, h):
    st = vistas.state(win, "marquee")
    light = win.quality.light
    c1, c2 = marquee.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, avail, c1, light, dpr)
    bg, frame, on = st["scene"]
    p.drawPixmap(0, 0, bg)
    pos = win.position() if win.snap else 0.0
    _frame(p, frame, on, pos, now, win)
    message = color.legible(color.mix(c1, WARM, 0.6), NIGHT)
    if vistas.status(win, p, message):
        return
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    age = pos - win.lines[idx][0]
    gone = marquee.leave(age) if idx > 0 else None
    if gone:  # la línea anterior sube y se apaga
        L = _line(win, st, idx - 1, w, h, c1, c2, light, dpr)
        _words(p, L, pos, gone[1], 0.7 * L["px"] * gone[0], None, 0 if light else 0.05)
    if lyrics.words(win.lines[idx][1]):
        L = _line(win, st, idx, w, h, c1, c2, light, dpr)
        fade = min(1.0, max(0.0, (age - 0.08) / 0.16)) if gone else 1.0
        sweep = None if light else (avail / 2, avail / 2, now - win.beat_t)
        _words(p, L, pos, fade, 0, sweep, 0 if light else 0.05)
    p.setOpacity(1.0)

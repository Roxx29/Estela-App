"""Holograma (pintura): sala oscura con suelo en rejilla y proyector horneados; la letra flota en el cono de luz.

Orden: sala (horneada) → polvo → anillos → haz de la palabra → letra → boca del proyector.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import color, hologram as holo, kinetic, lyrics, vistas

WHITE = (255, 255, 255)
NIGHT = (3, 5, 11)


def _c(rgb, a=255):
    return QColor(*rgb, a)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _glow(rx, ry, rgb, alpha, dpr):
    """Mancha de luz elíptica."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    q.translate(rx, ry)
    q.scale(1, ry / rx)
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, _c(rgb, alpha))
    g.setColorAt(0.35, _c(rgb, alpha * 2 // 5))
    g.setColorAt(1, _c(rgb, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


def _scene(w, h, avail, c1, light, dpr):
    pm, q = _pixmap(w, h, dpr)
    hz, ey, cx = holo.HORIZON * h, holo.EMITTER * h, avail / 2
    wall = QLinearGradient(0, 0, 0, h)
    wall.setColorAt(0, _c((1, 2, 5)))
    wall.setColorAt(holo.HORIZON, _c(color.mix(NIGHT, c1, 0.13)))
    wall.setColorAt(holo.HORIZON + 0.002, _c(color.mix(NIGHT, c1, 0.07)))
    wall.setColorAt(1, _c((1, 2, 4)))
    q.fillRect(QRectF(0, 0, w, h), wall)
    # suelo en rejilla: fugas hacia el centro del horizonte y traviesas que se separan al acercarse
    grid = QLinearGradient(0, hz, 0, h)
    grid.setColorAt(0, _c(c1, 0))
    grid.setColorAt(0.25, _c(c1, 75))
    grid.setColorAt(1, _c(c1, 140))
    q.setPen(QPen(grid, 1.1))
    for k in range(-14, 15):
        q.drawLine(QPointF(cx + k * 0.022 * w, hz), QPointF(cx + k * 0.022 * w * 9, h + 0.04 * h))
    for k in range(1, 11):
        y = hz + (h - hz) * (k / 10) ** 2
        q.setPen(QPen(_c(c1, round(18 + 85 * k / 10)), 1.0))
        q.drawLine(QPointF(0, y), QPointF(w, y))
    q.setPen(Qt.NoPen)
    room, rq = pm, q
    pm, q = _pixmap(w, h, dpr)  # la luz va aparte para poder atenuarla detrás de la letra
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    # cono de luz: tres capas, de la más ancha y tenue al núcleo
    top = 0.04 * h
    for wide, foot, alpha in ((0.49, 0.105, 34), (0.38, 0.075, 26), (0.22, 0.045, 22)):
        g = QLinearGradient(0, ey, 0, top)
        g.setColorAt(0, _c(c1, alpha * 3))
        g.setColorAt(0.45, _c(c1, alpha))
        g.setColorAt(1, _c(c1, 0))
        q.setBrush(g)
        q.drawPolygon(QPolygonF([QPointF(cx - foot * h, ey), QPointF(cx - wide * avail, top),
                                 QPointF(cx + wide * avail, top), QPointF(cx + foot * h, ey)]))
    if not light:  # rayos sueltos dentro del cono
        for k, x in enumerate((-0.43, -0.31, -0.17, -0.05, 0.11, 0.24, 0.36, 0.45)):
            g = QLinearGradient(0, ey, 0, top)
            g.setColorAt(0, _c(color.mix(c1, WHITE, 0.3), 46))
            g.setColorAt(0.8, _c(c1, 0))
            q.setBrush(g)
            q.drawPolygon(QPolygonF([QPointF(cx, ey), QPointF(cx + (x - 0.008 - 0.004 * (k % 3)) * avail, top),
                                     QPointF(cx + (x + 0.008) * avail, top)]))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    fade = QLinearGradient(0, 0, 0, h)
    fade.setColorAt(0, _c(WHITE, round(255 * holo.CONE_BACK)))
    fade.setColorAt(0.64, _c(WHITE, round(255 * holo.CONE_BACK)))
    fade.setColorAt(holo.EMITTER, _c(WHITE))
    q.fillRect(QRectF(0, 0, w, h), fade)
    q.end()
    light_pm, pm, q = pm, room, rq
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    q.drawPixmap(0, 0, light_pm)
    pool = _glow(0.46 * h, 0.11 * h, c1, 150, dpr)
    q.drawPixmap(QPointF(cx - 0.46 * h, ey + 0.015 * h - 0.11 * h), pool)
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    # proyector: tres anillos metálicos apilados, en perspectiva
    for n, (rx, dy) in enumerate(((0.235, 0.050), (0.170, 0.026), (0.110, 0.002))):
        rx *= h
        ry, y, th = rx * 0.22, ey + dy * h, 0.020 * h
        metal = QLinearGradient(cx - rx, 0, cx + rx, 0)
        for at, f in ((0, 0.10), (0.18, 0.55), (0.30, 0.18), (0.52, 0.34), (0.74, 0.80), (0.86, 0.22), (1, 0.08)):
            metal.setColorAt(at, _c(color.mix(color.mix(NIGHT, c1, 0.18), (215, 228, 240), f)))
        side = QPainterPath()
        side.addEllipse(QPointF(cx, y + th), rx, ry)
        body = QPainterPath()
        body.addRect(QRectF(cx - rx, y, 2 * rx, th))
        q.setBrush(metal)
        q.drawPath(side.united(body))
        q.setBrush(_c(color.mix(NIGHT, c1, 0.12 + 0.04 * n)))
        q.setPen(QPen(metal, 0.008 * h))
        q.drawEllipse(QPointF(cx, y), rx, ry)
        q.setPen(QPen(_c(color.mix(c1, WHITE, 0.3), 200), 1.4))
        q.setBrush(Qt.NoBrush)
        q.drawEllipse(QPointF(cx, y), rx * 0.83, ry * 0.83)
        q.setPen(Qt.NoPen)
    lens = QRadialGradient(cx, ey, 0.07 * h)
    lens.setColorAt(0, _c(WHITE))
    lens.setColorAt(0.45, _c(color.mix(c1, WHITE, 0.45)))
    lens.setColorAt(1, _c(c1, 90))
    q.setBrush(lens)
    q.drawEllipse(QPointF(cx, ey), 0.07 * h, 0.07 * h * 0.22)
    q.end()
    return pm


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.DemiBold)
        f.setLetterSpacing(QFont.PercentageSpacing, 104)
        st[key] = f
    return f


def _word_pm(st, text, px, kind, tint, tones, dpr):
    """Palabra horneada con líneas de barrido. kind: ghost | lit | left | right (las dos de la separación)."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint, tones[0], tones[1], dpr)
    pm = cache.get(key)
    if pm is not None:
        return pm
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = round(0.12 * px) + 2
    w, h = fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad
    pm, q = _pixmap(w, h, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    if kind == "ghost":
        q.fillPath(path, _c(WHITE))  # se pinta a opacidad holo.GHOST
    elif kind == "lit":
        step = max(1.0, 0.018 * px)
        for k in range(5, 0, -1):  # capas hacia el proyector: la letra tiene volumen
            q.fillPath(path.translated(0, k * step), _c(tones[1], 150 - 20 * k))
        q.strokePath(path, QPen(_c(color.mix(NIGHT, tones[1], 0.3), 220), max(2.0, 0.045 * px)))
        g = QLinearGradient(0, pad, 0, pad + fm.height())
        g.setColorAt(0.25, _c(WHITE))
        g.setColorAt(0.9, _c(tint))
        q.fillPath(path, g)
    else:
        q.fillPath(path, _c(tones[2 if kind == "left" else 3]))
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    y = 0.0
    while y < h and kind != "ghost":  # líneas de barrido
        q.fillRect(QRectF(0, y, w, 1.0), _c((0, 0, 0), 70 if kind == "lit" else 120))
        y += 3.5
    q.end()
    if len(cache) > 120:
        cache.clear()
    cache[key] = pm
    return pm


def _line(win, st, idx, w, h, tones, dpr):
    """Composición de la línea idx, una vez: textos, cajas y tiempos."""
    key = ("line", idx, w, h, win.reserved, tones[0], tones[1], dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) > 6:
        for k in old:
            del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else win.lines[idx][0] + 6
    end = model["end"] if model and model.get("end", 0) > win.lines[idx][0] else nxt
    times = lyrics.word_times(win.lines, idx)
    tint = color.mix(tones[0] if agent == "v2" else tones[1], WHITE, 0.3)
    avail = w - win.reserved
    maxw = 0.82 * avail
    px = holo.SIZE * h
    while True:  # como mucho 2 filas (3 con la letra ya al mínimo)
        fm = QFontMetricsF(_font(st, px))
        scale = [0.72 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.28 * px
        rows = kinetic.wrap(widths, space, maxw)
        widest = max(widths, default=0)
        if (len(rows) <= 2 and widest <= maxw) or px <= holo.SIZE_MIN * h:
            break
        px = max(holo.SIZE_MIN * h, px * 0.88)
    fit = [min(1.0, 0.9 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    scale = [s * f for s, f in zip(scale, fit)]
    widths = [x * f for x, f in zip(widths, fit)]
    rows = kinetic.wrap(widths, space, maxw)[:4]
    lh = 1.18 * px
    pad = round(0.12 * px) + 2
    boxes = [None] * len(words)
    cy = holo.TEXT_Y * h
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = scale[i]
            ww, hh = widths[i] + 2 * pad * s, (fm.height() + 2 * pad) * s
            boxes[i] = QRectF(x - pad * s, mid - hh / 2, ww, hh)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"words": words, "px": px, "boxes": boxes, "times": times, "ends": ends, "tint": tint,
                     "cy": cy, "start": win.lines[idx][0]}
    return out


def _blit(p, pm, rect, a):
    p.setOpacity(max(0.0, min(1.0, a)))
    p.drawPixmap(rect, pm, QRectF(pm.rect()))


def _old_line(win, st, p, L, age, cx, tones, dpr):
    """La línea anterior se aplasta en una raya de luz."""
    c = holo.collapse(age)
    if not c:
        return
    sy, sx, a, beam = c
    drop = (1 - sy) * 0.9 * L["px"]  # cae hacia el proyector y deja sitio a la nueva
    cy, half = L["cy"], 0.0
    for text, box in zip(L["words"], L["boxes"]):
        if box is None:
            continue
        r = QRectF(cx + (box.x() - cx) * sx, cy + (box.y() - cy) * sy + drop, box.width() * sx, box.height() * sy)
        half = max(half, abs(r.left() - cx), abs(r.right() - cx))
        _blit(p, _word_pm(st, text, L["px"], "lit", L["tint"], tones, dpr), r, a * holo.SUNG)
    cy += drop
    p.setOpacity(beam)
    p.fillRect(QRectF(cx - half, cy - 3, 2 * half, 6), _c(tones[0], 90))
    p.fillRect(QRectF(cx - half, cy - 1, 2 * half, 2), _c(color.mix(tones[0], WHITE, 0.7)))


def _new_line(win, st, p, now, pos, L, cx, h, tones, light, dpr):
    enter = min(1.0, max(0.0, (pos - L["start"] - 0.08) / 0.25))  # los fantasmas esperan a la raya
    sep = 0.0 if light else holo.split(now - win.beat_t)
    cur = []
    for i, box in enumerate(L["boxes"]):
        if box is None or i >= len(L["times"]):
            continue
        text = L["words"][i]
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        r = box.translated(0, holo.bob(pos, i) * 0.004 * h)
        if tw < holo.BUILD:
            _blit(p, _word_pm(st, text, L["px"], "ghost", L["tint"], tones, dpr), r,
                  holo.GHOST * enter * (1 - max(0.0, tw) / holo.BUILD))
        if tw < 0:
            continue
        if tw < dur:
            cur.append((text, r, tw))
        else:  # cantada: se posa, teñida
            pm = _word_pm(st, text, L["px"], "lit", L["tint"], tones, dpr)
            _blit(p, pm, r, holo.lit(tw, dur))
    for text, r, tw in cur:  # la que suena: sube, crece un poco, con haz y resplandor
        rise = min(1.0, tw / holo.BUILD)
        grow = 0.035 * rise
        r = r.adjusted(-r.width() * grow, -r.height() * grow, r.width() * grow, r.height() * grow)
        r.translate(0, -0.014 * h * rise)
        pm = _word_pm(st, text, L["px"], "lit", L["tint"], tones, dpr)
        if not light:
            _beam(p, cx, h, r, tones[0], rise)
            p.setOpacity(1.0)
            win.finish.draw_bloom(p, pm, r, tones[1], rise, 1.08)
        if sep:
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            for kind, dx in (("left", -sep), ("right", sep)):
                _blit(p, _word_pm(st, text, L["px"], kind, L["tint"], tones, dpr), r.translated(dx, 0), 0.9)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if tw >= holo.BUILD:
            _blit(p, pm, r, 1.0)
            continue
        sh, src_h = r.height() / holo.BANDS, pm.height() / holo.BANDS
        for k, a, off in holo.bands(tw):
            j = holo.BANDS - 1 - k
            p.setOpacity(a)
            p.drawPixmap(QRectF(r.x() + off * 0.22 * L["px"], r.y() + j * sh, r.width(), sh), pm,
                         QRectF(0, j * src_h, pm.width(), src_h))


def _beam(p, cx, h, r, c1, a):
    """Haz del proyector a la palabra que suena."""
    p.setOpacity(a * holo.CONE_BACK)
    p.setPen(Qt.NoPen)
    g = QLinearGradient(0, holo.EMITTER * h, 0, r.bottom())
    g.setColorAt(0, _c(c1, 80))
    g.setColorAt(1, _c(c1, 14))
    p.setBrush(g)
    p.drawPolygon(QPolygonF([QPointF(cx - 3, holo.EMITTER * h), QPointF(r.left() + 6, r.bottom() - 8),
                             QPointF(r.right() - 6, r.bottom() - 8), QPointF(cx + 3, holo.EMITTER * h)]))


def _motes(p, st, pos, w, h, cx, light):
    pm = st["mote"]
    for i in range(28 if light else len(holo.MOTES)):
        x, y, a = holo.mote(i, pos)
        x, y = x * w, y * h * 0.92
        half = 0.05 * h + max(0.0, holo.EMITTER * h - y) * 0.75  # dentro del cono brillan más
        _blit_at(p, pm, x, y, a * (1.0 if abs(x - cx) < half else 0.30), 1.0 if i % 5 else 2.0)


def _blit_at(p, pm, x, y, a, scale=1.0):
    p.setOpacity(a)
    s = pm.width() / pm.devicePixelRatio() * scale
    p.drawPixmap(QRectF(x - s / 2, y - s / 2, s, s), pm, QRectF(pm.rect()))


def _ring(p, c1, cx, y, rx, a, width):
    p.setOpacity(1.0)
    p.setPen(QPen(_c(c1, round(255 * max(0.0, min(1.0, a)))), width))
    p.drawEllipse(QPointF(cx, y), rx, rx * 0.22)


def _rings(win, p, now, pos, cx, avail, h, c2, light):
    ey = holo.EMITTER * h
    rgb = color.mix(c2, WHITE, 0.2)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    for k in range(0 if light else 3):  # aros de barrido que suben por el cono
        t = (pos * 0.22 + k / 3) % 1.0
        _ring(p, rgb, cx, ey - t * 0.17 * h, 0.07 * h + 0.11 * h * t, 0.5 * (1 - t) * min(1.0, t * 6), 1.3)
    for n, (t, a) in enumerate(holo.rings(now - win.drop_t)):
        if light and n:
            break
        _ring(p, rgb, cx, ey + 0.02 * h, 0.2 * h + t * 0.55 * avail, a * 0.9, 3.0)
        if not light:  # y uno que sube con la luz
            _ring(p, c2, cx, ey - t * 0.62 * h, 0.08 * h + t * 0.36 * avail, a * 0.6, 2.0)
    p.setPen(Qt.NoPen)


def paint(win, p, now, w, h):
    st = vistas.state(win, "hologram")
    light = win.quality.light
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    if st.get("pal") != (pal, win.rgb):
        st["pal"] = (pal, win.rgb)
        st["second"] = color.duet(list(pal), NIGHT)
    tones = holo.tones(tuple(win.rgb), st["second"])
    c1 = tones[0]
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    cx = avail / 2
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _scene(w, h, avail, c1, light, dpr)
        st["mote"] = _glow(4, 4, color.mix(c1, WHITE, 0.6), 255, dpr)
        st["mouth"] = _glow(0.14 * h, 0.05 * h, color.mix(c1, WHITE, 0.4), 200, dpr)
    p.drawPixmap(0, 0, st["bg"])
    message = color.legible(c1, NIGHT)
    pos = win.position() if win.snap else 0.0
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    _motes(p, st, pos, w, h, cx, light)
    _rings(win, p, now, pos, cx, avail, h, tones[1], light)
    age = now - win.beat_t
    pulse = max(0.0, 1 - age / 0.3) if age >= 0 else 0.0
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    _blit(p, st["mouth"], QRectF(cx - 0.14 * h, (holo.EMITTER - 0.05) * h, 0.28 * h, 0.10 * h),
          0.35 + 0.55 * pulse)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    if vistas.status(win, p, message):
        return
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    if idx > 0:
        _old_line(win, st, p, _line(win, st, idx - 1, w, h, tones, dpr), pos - win.lines[idx][0], cx, tones, dpr)
    if lyrics.words(win.lines[idx][1]):
        _new_line(win, st, p, now, pos, _line(win, st, idx, w, h, tones, dpr), cx, h, tones, light, dpr)
    p.setOpacity(1.0)

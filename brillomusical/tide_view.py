"""Marea (pintura): cielo y agua horneados, letra sobre la línea de agua y reflejo a 1/4 en franjas.

Orden: cielo, luna y orilla (horneado) → destellos de la luna → reflejo de la letra → anillos → letra.
"""
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QTransform)

from . import color, effects, kinetic, lyrics, tide, vistas

WHITE = (255, 255, 255)
NIGHT = (4, 7, 16)
Q = 4  # el reflejo se compone a 1/4
COLS = 48  # columnas en que se deforma el reflejo al pasar la onda


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setLetterSpacing(QFont.PercentageSpacing, 103)
        st[key] = f
    return f


def _word_pms(st, text, px, rgb, dpr):
    """(palabra, su reflejo ya volteado a 1/4), en caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    out = cache.get(key)
    if out is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        pad = 4
        pm = QPixmap(round((fm.horizontalAdvance(text) + 2 * pad) * dpr), round((fm.height() + 2 * pad) * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        q.setPen(QColor(*rgb))
        q.drawText(QPointF(pad, pad + fm.ascent()), text)
        q.end()
        small = pm.toImage().scaled(max(1, round(pm.width() / dpr / Q)), max(1, round(pm.height() / dpr / Q)),
                                    Qt.IgnoreAspectRatio, Qt.SmoothTransformation).transformed(QTransform(1, 0, 0, -1, 0, 0))
        small.setDevicePixelRatio(1)
        if len(cache) > 60:  # en 4K ~1 MB por palabra
            cache.clear()
        out = cache[key] = (pm, small)
    return out


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _scene(w, h, avail, c1, c2, light, dpr):
    """(fondo completo, columna de destellos de la luna) horneados."""
    y0 = tide.SURFACE * h
    pm, q = _pixmap(w, h, dpr)
    horizon = color.mix(NIGHT, c1, 0.34)
    sky = QLinearGradient(0, 0, 0, y0)
    sky.setColorAt(0, QColor(*NIGHT))
    sky.setColorAt(0.55, QColor(*color.mix(NIGHT, c2, 0.11)))
    sky.setColorAt(1, QColor(*horizon))
    q.fillRect(QRectF(0, 0, w, y0), sky)
    water = QLinearGradient(0, y0, 0, h)
    water.setColorAt(0, QColor(*color.mix(NIGHT, c1, 0.25)))
    water.setColorAt(0.35, QColor(*color.mix(NIGHT, c1, 0.09)))
    water.setColorAt(1, QColor(2, 3, 8))
    q.fillRect(QRectF(0, y0, w, h - y0), water)
    rnd = random.Random(11)
    for _ in range(50 if light else 130):
        y = rnd.random() ** 1.5 * y0 * 0.92
        q.setBrush(QColor(235, 240, 255, round(rnd.randint(50, 200) * (1 - 0.7 * y / y0))))
        r = 0.6 if rnd.random() < 0.9 else 1.1
        q.drawEllipse(QPointF(rnd.uniform(0, w), y), r, r)
    mx, my, mr = 0.80 * avail, 0.17 * h, 0.052 * h
    moon = color.mix((255, 250, 236), c1, 0.12)
    halo = QRadialGradient(mx, my, mr * 6)
    halo.setColorAt(0, QColor(*color.mix(c1, WHITE, 0.3), 110))
    halo.setColorAt(0.2, QColor(*c1, 55))
    halo.setColorAt(1, QColor(*c1, 0))
    q.fillRect(QRectF(mx - 6 * mr, my - 6 * mr, 12 * mr, 12 * mr), halo)
    disc = QRadialGradient(mx - 0.3 * mr, my - 0.3 * mr, 1.5 * mr)
    disc.setColorAt(0, QColor(*moon))
    disc.setColorAt(1, QColor(*color.mix(moon, c1, 0.25)))
    q.setBrush(disc)
    q.drawEllipse(QPointF(mx, my), mr, mr)
    q.setBrush(QColor(*color.mix(moon, c1, 0.5), 45))  # mares
    for dx, dy, r in ((0.25, -0.15, 0.28), (-0.2, 0.3, 0.2), (0.35, 0.35, 0.13), (-0.35, -0.25, 0.12)):
        q.drawEllipse(QPointF(mx + dx * mr, my + dy * mr), r * mr, r * mr)
    for far, amp, rgb in ((True, 0.085, color.mix(horizon, NIGHT, 0.35)), (False, 0.04, color.mix(horizon, NIGHT, 0.68))):
        path = QPainterPath(QPointF(0, y0))
        for k in range(161):
            x = k / 160
            n = effects.noise(x * (4 if far else 9) + (3 if far else 40)) * 0.75 + 0.25 * effects.noise(x * 31)
            side = 0.25 + 0.75 * min(1.0, abs(x - 0.45) * 2.4)  # orillas más altas a los lados: bahía abierta
            path.lineTo(x * w, y0 - amp * h * n * side)
        path.lineTo(w, y0)
        q.setBrush(QColor(*rgb))
        q.drawPath(path)
    q.setBrush(QColor(*color.mix(c1, WHITE, 0.35), 55))
    q.drawRect(QRectF(0, y0 - 0.5, w, 1.0))  # filo de luz del horizonte
    for _ in range(40 if light else 90):  # rizos quietos del agua
        t = rnd.random() ** 1.4
        y = y0 + 3 + t * (h - y0)
        ln = (0.01 + 0.05 * t) * w * (0.4 + rnd.random())
        q.setBrush(QColor(*color.mix(c1, WHITE, 0.2), rnd.randint(10, 34)))
        q.drawRoundedRect(QRectF(rnd.uniform(-ln, w), y, ln, 1.0 + 1.2 * t), 1, 1)
    q.end()
    gw, gh = 5 * mr, h - y0
    glint, q = _pixmap(gw, gh, dpr)
    y = 3.0
    while y < gh * 0.85:  # reguero de la luna: trazos que se ensanchan y se apagan al acercarse
        t = y / gh
        ln = mr * (0.4 + 2.2 * t) * (0.25 + 1.2 * rnd.random())
        q.setBrush(QColor(*color.mix(moon, c1, 0.3), round((60 + 90 * rnd.random()) * (1 - t))))
        q.drawRoundedRect(QRectF((gw - ln) / 2 + rnd.uniform(-0.8, 0.8) * mr, y, ln, 1.2 + 2 * t), 1.5, 1.5)
        y += (3 + 9 * t) * (0.6 + 0.9 * rnd.random())
    q.end()
    if light:  # quieto: se hornea dentro del fondo
        q = QPainter(pm)
        q.drawPixmap(QPointF(mx - gw / 2, y0), glint)
        q.end()
    return pm, glint, QPointF(mx - gw / 2, y0)


def _background(win, st, p, now, w, h, c1, c2, light):
    dpr = win.devicePixelRatioF()
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, w - win.reserved, c1, c2, light, dpr)
    bg, glint, at = st["scene"]
    p.drawPixmap(0, 0, bg)
    if light:
        return
    gw, gh = glint.width() / dpr, glint.height() / dpr
    for i in range(14):  # el reguero tiembla por franjas
        y = gh * i / 14
        p.drawPixmap(QRectF(at.x() + 4 * tide.shimmer(i, now), at.y() + y, gw, gh / 14), glint,
                     QRectF(0, y * dpr, gw * dpr, gh / 14 * dpr))


# --- letra ---

def _line(win, st, idx, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: imágenes, anchos, filas y tiempos."""
    key = ("line", idx, w, h, win.reserved, c1, dpr)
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
    tint = color.mix(WHITE, c2, 0.4) if agent == "v2" else color.mix(WHITE, c1, 0.28 if agent == "v1000" else 0.12)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    px = tide.SIZE * h
    while True:  # como mucho 2 filas; si no caben, letra más pequeña
        pms = [_word_pms(st, x, px, tint, dpr) for x in words]
        scale = [0.75 if b else 1.0 for b in bgs]
        widths = [(pm.width() / dpr - 8) * s for (pm, _), s in zip(pms, scale)]
        space = 0.28 * px
        rows = kinetic.wrap(widths, space, 0.86 * avail)
        widest = max(widths, default=0)
        if (len(rows) <= 2 and widest <= 0.86 * avail) or px <= tide.SIZE_MIN * h:
            break
        px = max(tide.SIZE_MIN * h, px * 0.88)
    fit = min(1.0, 0.94 * avail / widest) if widest else 1.0  # una palabra enorme se encoge, no se sale
    if fit < 1:
        widths = [x * fit for x in widths]
        scale = [s * fit for s in scale]
        rows = kinetic.wrap(widths, space, 0.86 * avail)
    lh = 1.16 * px
    boxes = [None] * len(words)  # sitio de cada palabra, con y relativa a la línea de agua
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        bottom = -0.004 * h - (len(rows) - 1 - r) * lh
        for i in row:
            pm, s = pms[i][0], scale[i]
            ph = pm.height() / dpr * s
            boxes[i] = (x - 4 * s, bottom - ph, widths[i] + 8 * s, ph)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px, "pms": pms, "boxes": boxes, "times": times, "ends": ends, "start": start,
                     "fast": nxt - start < 1.0, "bgs": bgs, "glow": c2 if agent == "v2" else c1}
    return out


def _place(L, pos, old_age):
    """[(i, dy en px, opacidad, bruma, es la que suena, tw, peso del reflejo)] de las palabras visibles de la línea."""
    out = []
    for i, box in enumerate(L["boxes"]):
        if i >= len(L["times"]):
            continue
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        dy, a, ghost = tide.word(tw, dur)
        sa = 1.0
        if old_age is not None:
            s = tide.sink(old_age, i, L["fast"])
            if s is None:
                continue
            sdy, sa = s
            dy, a, ghost = max(0.0, dy) + sdy, a * sa, ghost * sa
        k = 0.8 if L["bgs"][i] else 1.0
        if old_age is None:  # la bruma de la línea nueva espera a que la vieja se aparte
            ghost *= min(1.0, max(0.0, (pos - L["start"] - 0.2) / 0.35))
        out.append((i, dy * L["px"], a * k, ghost * k, old_age is None and 0 <= tw < dur and not L["bgs"][i], tw, sa))
    return out


def _reflection(win, st, p, now, w, h, drawn, light):
    """Reflejo: las palabras volteadas a 1/4, difuminado hacia abajo; en Alta ondula por franjas y con la onda."""
    y0 = tide.SURFACE * h
    bw, bh = max(1, round(w / Q)), max(1, round(min(0.27 * h, h - y0) / Q))
    buf = st.get("buf")
    if buf is None or buf.width() != bw or buf.height() != bh:
        buf = st["buf"] = QImage(bw, bh, QImage.Format_ARGB32_Premultiplied)
        st["buf2"] = QImage(bw, bh, QImage.Format_ARGB32_Premultiplied)
        fade = st["fade"] = QLinearGradient(0, 0, 0, bh)
        fade.setColorAt(0, QColor(0, 0, 0, 140))
        fade.setColorAt(0.5, QColor(0, 0, 0, 105))
        fade.setColorAt(1, QColor(0, 0, 0, 0))
    buf.fill(Qt.transparent)
    q = QPainter(buf)
    for L, words in drawn:
        for i, dy, a, ghost, _, _, sa in words:
            alpha = max(a, 1.4 * ghost) * sa  # la que se hunde apenas se refleja
            if alpha <= 0.01:
                continue
            x, y, ww, hh = L["boxes"][i]
            off = dy * min(1.0, a / 0.3)  # el reflejo pasa de la bruma a seguir a la palabra sin saltos
            q.setOpacity(min(1.0, alpha))
            q.drawImage(QRectF(x / Q, -(y + hh + off) / Q, ww / Q, hh / Q), L["pms"][i][1])
    q.setOpacity(1.0)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    q.fillRect(buf.rect(), st["fade"])
    q.end()
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    if light:
        p.drawImage(QRectF(0, y0, bw * Q, bh * Q), buf)
        return
    waves = [wv for wv in (_wave(now - win.beat_t), _wave(now - win.drop_t, True)) if wv]
    if waves:  # la onda recorre desde el centro: cada columna sube o baja al pasar el frente
        buf2 = st["buf2"]
        buf2.fill(Qt.transparent)
        q = QPainter(buf2)
        cx = (w - win.reserved) / 2 / Q
        cw = bw / COLS
        for c in range(COLS):
            x = c * cw
            d = abs(x + cw / 2 - cx) / max(1.0, cx)
            off = sum(amp * tide.bump(d, front) for front, amp in waves)
            q.drawImage(QRectF(x, off * h / Q, cw + 0.6, bh), buf, QRectF(x, 0, cw + 0.6, bh))
        q.end()
        buf = buf2
    boost = 1.0 + sum(amp for _, amp in waves) * 22
    step = 3
    for n, sy in enumerate(range(0, bh, step)):
        sh = min(step, bh - sy)
        off = tide.shimmer(n, now) * h * 0.0022 * (0.35 + 1.6 * sy / bh) * boost
        p.drawImage(QRectF(off, y0 + sy * Q, bw * Q, sh * Q - (1 if n % 2 else 0)), buf, QRectF(0, sy, bw, sh))


def _wave(age, drop=False):
    wv = tide.wave(age, drop)
    return (wv[0], wv[1] * (0.060 if drop else 0.024)) if wv else None


def _ellipse(p, rgb, cx, cy, rx, alpha, width):
    if alpha <= 0.01:
        return
    p.setPen(QPen(QColor(*rgb, round(255 * min(1.0, alpha))), width))
    p.drawEllipse(QPointF(cx, cy), rx, rx * 0.15)


def _rings(win, p, now, w, h, drawn, c1, light):
    """Anillos de cada palabra al caer (solo Alta), y el gran anillo del golpe y del drop."""
    y0 = tide.SURFACE * h
    rgb = color.mix(c1, WHITE, 0.55)
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    for L, words in [] if light else drawn:
        for i, _, _, _, _, tw, _ in words:
            x, _, ww, _ = L["boxes"][i]
            for radius, a in tide.rings(tw):
                _ellipse(p, rgb, x + ww / 2, y0 + 0.012 * h, max(ww * 0.35, 0.4 * L["px"]) * (0.4 + radius),
                         0.4 * a, 1.6)
    half = (w - win.reserved) / 2
    for drop, age in ((False, now - win.beat_t), (True, now - win.drop_t)):
        wv = tide.wave(age, drop)
        if wv:
            for k in range(3 if drop and not light else 1):
                _ellipse(p, rgb, half, y0 + 0.11 * h, max(1.0, half * (wv[0] - 0.16 * k)),
                         (0.75 if drop else 0.30) * wv[1], 2.8 if drop else 1.1)
    p.setPen(Qt.NoPen)


def _words(win, p, h, L, words, light):
    y0 = tide.SURFACE * h
    cur = None
    for item in words:
        i, dy, a, ghost, is_cur, _, _ = item
        x, y, ww, hh = L["boxes"][i]
        pm = L["pms"][i][0]
        if ghost > 0.01:
            p.setOpacity(ghost)
            p.drawPixmap(QRectF(x, y0 + y, ww, hh), pm, QRectF(pm.rect()))
        if a <= 0.01:
            continue
        if is_cur:
            cur = item
            continue
        _word(p, pm, QRectF(x, y0 + y + dy, ww, hh), y0 + y + hh, a)
    if cur:
        i, dy, a, _, _, tw, _ = cur
        x, y, ww, hh = L["boxes"][i]
        pm = L["pms"][i][0]
        rect = QRectF(x, y0 + y + dy, ww, hh)
        if not light and tw > 0.2:  # el resplandor llega cuando ya ha salido del agua
            p.setOpacity(1.0)
            win.finish.draw_bloom(p, pm, rect, L["glow"], min(1.0, (tw - 0.2) / 0.2) * a, 1.1)
        _word(p, pm, rect, y0 + y + hh, a)


def _word(p, pm, rect, surface, a):
    """La palabra, cortada por su superficie mientras sale o se hunde."""
    src = QRectF(pm.rect())
    over = rect.bottom() - surface
    if over > 0.5:
        keep = rect.height() - over
        if keep <= 0:
            return
        src.setHeight(src.height() * keep / rect.height())
        rect.setHeight(keep)
    p.setOpacity(min(1.0, a))
    p.drawPixmap(rect, pm, src)


def paint(win, p, now, w, h):
    st = vistas.state(win, "tide")
    light = win.quality.light
    c1, c2 = tide.tones(tuple(win.rgb))
    _background(win, st, p, now, w, h, c1, c2, light)
    message = color.legible(c1, NIGHT)
    if vistas.status(win, p, message):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    dpr = win.devicePixelRatioF()
    drawn = []
    if idx > 0:  # la línea anterior se hunde mientras sale la nueva
        L = _line(win, st, idx - 1, w, h, c1, c2, dpr)
        drawn.append((L, _place(L, pos, pos - win.lines[idx][0])))
    if lyrics.words(win.lines[idx][1]):
        L = _line(win, st, idx, w, h, c1, c2, dpr)
        drawn.append((L, _place(L, pos, None)))
    _reflection(win, st, p, now, w, h, drawn, light)
    _rings(win, p, now, w, h, drawn, c1, light)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for L, words in drawn:
        _words(win, p, h, L, words, light)
    p.setOpacity(1.0)

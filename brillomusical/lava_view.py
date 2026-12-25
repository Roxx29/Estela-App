"""Lava (pintura): vidrio oscuro, gotas vectoriales en degradado, gota central con la palabra y línea que gotea.

Orden: fondo (horneado) → gotas de atrás → gotas y puentes → gota central → palabra → línea.
Toda la lava de delante usa el mismo degradado de pantalla: al solaparse, las formas se funden sin costuras.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)

from . import color, effects, kinetic, lava, lyrics, vistas

HERO_PX, LINE_PX = 0.17, 0.078  # cuerpo de la palabra central y de la línea (·alto)


def _font(px):
    f = QFont("Segoe UI Black")
    f.setStyleHint(QFont.SansSerif)
    f.setPixelSize(max(8, round(px)))
    f.setWeight(QFont.Black)
    return f


def _word_pm(st, text, px, rgb, halo, dpr):
    """(imagen de la palabra, margen); halo: borde oscuro horneado para leerse encima de la lava."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, halo, dpr)
    out = cache.get(key)
    if out is None:
        font = _font(px)
        fm = QFontMetricsF(font)
        pad = round(0.22 * px) + 2
        pm = QPixmap(round((fm.horizontalAdvance(text) + 2 * pad) * dpr), round((fm.height() + 2 * pad) * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addText(QPointF(pad, pad + fm.ascent()), font, text)
        path.setFillRule(Qt.WindingFill)
        if halo:
            for width, a in ((0.32, 45), (0.20, 90), (0.11, 235)):
                q.strokePath(path, QPen(QColor(12, 5, 14, a), width * px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.fillPath(path, QColor(*rgb))
        q.end()
        if len(cache) > 60:  # en 4K las palabras grandes pesan
            cache.clear()
        out = cache[key] = (pm, pad)
    return out


def _backdrop(st, win, w, h, c_low, dpr):
    top, bottom = lava.background(tuple(win.rgb))
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    q = QPainter(pm)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*top))
    g.setColorAt(1, QColor(*bottom))
    q.fillRect(QRectF(0, 0, w, h), g)
    r = QRadialGradient(QPointF((w - win.reserved) / 2, h * 1.05), 0.75 * h)  # la bombilla de la lámpara
    r.setColorAt(0, QColor(*c_low, 90))
    r.setColorAt(1, QColor(*c_low, 0))
    q.fillRect(QRectF(0, 0, w, h), r)
    q.end()
    return pm


def _sprites():
    """Brillo especular (para dar volumen) y disco (silueta del resplandor)."""
    gloss = QPixmap(128, 128)
    gloss.fill(Qt.transparent)
    q = QPainter(gloss)
    g = QRadialGradient(64, 64, 64)
    g.setColorAt(0, QColor(255, 255, 255, 120))
    g.setColorAt(0.5, QColor(255, 255, 255, 40))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    q.fillRect(gloss.rect(), g)
    q.end()
    disc = QPixmap(192, 192)
    disc.fill(Qt.transparent)
    q = QPainter(disc)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(Qt.white)
    q.drawEllipse(disc.rect())
    q.end()
    return gloss, disc


def _bridge(p, a, b):
    pts = lava.bridge(*a, *b)
    if pts is None:
        return
    p1a, c1, c2, p2a, p2b, c3, c4, p1b = (QPointF(*v) for v in pts)
    path = QPainterPath(p1a)
    path.cubicTo(c1, c2, p2a)
    path.lineTo(p2b)
    path.cubicTo(c3, c4, p1b)
    path.closeSubpath()
    path.setFillRule(Qt.WindingFill)  # con las gotas solapadas el cuello se cruza: sin agujeros
    p.drawPath(path)


def _hero_path(cx, cy, rx, ry, pos):
    """Gota central: contorno de 10 puntos que respira con la canción, suavizado (Catmull-Rom → bezier)."""
    n = 10
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + 0.035 * math.sin(pos * 2.1 + 2 * a) + 0.025 * math.sin(-pos * 3.3 + 3 * a + 1)
        pts.append(QPointF(cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    path = QPainterPath(pts[0])
    for i in range(n):
        a, b, c, d = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        path.cubicTo(b + (c - a) / 6, c - (d - b) / 6, c)
    return path


def _line(win, st, idx, w, h, c_high, dpr):
    """Composición de la línea idx, una vez: palabras, filas, tiempos, coros y color."""
    key = ("line", idx, w, h, win.reserved, c_high, dpr)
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
    tint = {"v2": color.mix(lava.WHITE, c_high, 0.45), "v1000": color.mix(lava.WHITE, c_high, 0.25)}.get(agent, lava.WHITE)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    avail = w - win.reserved
    px = base = LINE_PX * h
    while True:  # como mucho 2 filas y ninguna palabra más ancha que la pantalla
        font = _font(px)
        fm = QFontMetricsF(font)
        widths = [fm.horizontalAdvance(x) * (0.75 if b else 1.0) for x, b in zip(words, bgs)]
        space = 0.30 * px
        rows = kinetic.wrap(widths, space, 0.84 * avail)
        fits = max(widths, default=0) <= 0.84 * avail
        if (fits and (len(rows) <= 2 or px <= 0.62 * base)) or px <= 8:
            break
        px *= 0.9
    times, start = lyrics.word_times(win.lines, idx), win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    durs = [(times[i + 1] if i + 1 < len(times) else end) - t for i, t in enumerate(times)]
    out = st[key] = {"words": words, "px": px, "widths": widths, "rows": rows, "space": space, "bgs": bgs,
                     "tint": tint, "times": times, "durs": durs, "start": start,
                     "avail": avail}
    return out


def _draw_line(win, st, p, L, pos, h, accent, dpr, light, old_age=None):
    px, rows = L["px"], L["rows"]
    if not rows:
        return
    lh = 1.22 * px
    top = min(lava.LINE_Y * h - lh * len(rows) / 2, 0.875 * h - lh * len(rows))
    age = pos - L["start"]
    k_in = max(0.0, min(1.0, (age - lava.LINE_DELAY) / lava.LINE_IN))  # deja que la vieja se despegue
    # donde coincide con la nueva, la vieja baja enseguida a 0,22 de opacidad
    cap = 1.0 if old_age is None else 1 - 0.78 * min(1.0, old_age / 0.1)
    col = 0
    bead = QColor(*L["tint"])
    for r, row in enumerate(rows):
        x = (L["avail"] - sum(L["widths"][i] for i in row) - L["space"] * (len(row) - 1)) / 2
        for i in row:
            s = 0.75 if L["bgs"][i] else 1.0
            t = L["times"][i] if i < len(L["times"]) else L["start"]
            sung = pos >= t
            current = sung and (i + 1 >= len(L["times"]) or pos < L["times"][i + 1]) and old_age is None
            rgb = accent if current else L["tint"]
            pm, pad = _word_pm(st, L["words"][i], px, rgb, True, dpr)
            pw, ph = pm.width() / dpr * s, pm.height() / dpr * s
            rx, ry = x - pad * s, top + r * lh + (lh - ph) / 2
            x += L["widths"][i] + L["space"]
            alpha = (1.0 if sung else 0.55) * (0.85 if L["bgs"][i] else 1.0)
            if old_age is None:
                p.setOpacity(alpha * k_in)
                p.drawPixmap(QRectF(rx, ry + 0.35 * px * (1 - k_in) ** 2, pw, ph), pm, QRectF(pm.rect()))
                continue
            if light:  # sin columnas: cae entera y se apaga
                t2 = old_age / lava.LIGHT_MELT
                if t2 < 1:
                    p.setOpacity(alpha * min(cap, 1 - t2))
                    p.drawPixmap(QRectF(rx, ry + 1.6 * px * t2 * t2, pw, ph), pm, QRectF(pm.rect()))
                continue
            sw = max(3.0, 0.08 * px)  # derretido: columnas que caen y se estiran cada una a su ritmo
            n = math.ceil(pw / sw)
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # en movimiento no se nota y cuesta la mitad
            fx = pm.width() / pw
            for j in range(n):
                m = lava.melt(old_age, col)
                col += 1
                if m is None:
                    return
                dy, sy, a = m
                cw = min(sw, pw - j * sw)
                p.setOpacity(alpha * min(cap, a))
                p.drawPixmap(QRectF(rx + j * sw, ry + dy * px, cw + 0.5, ph * sy), pm,
                             QRectF(j * sw * fx, 0, cw * fx, pm.height()))
                if col % 9 == 4 and dy > 0.12:  # gota que se desprende y cae por delante
                    p.setBrush(bead)
                    p.drawEllipse(QPointF(rx + j * sw, ry + 0.75 * ph * sy + 2 * dy * px), 0.07 * px, 0.1 * px)


def _current(win, st, idx, pos, w, h, c_high, dpr):
    """(línea, palabra) que suena y la anterior; (None, None) donde no hay."""
    found = []
    for li in range(idx, max(-1, idx - 3), -1):
        L = _line(win, st, li, w, h, c_high, dpr)
        for i in range(len(L["words"]) - 1, -1, -1):
            if i < len(L["times"]) and L["times"][i] <= pos:
                found.append((L, i))
                if len(found) == 2:
                    return found
    return found + [(None, None)] * (2 - len(found))


def _hero_size(st, item, h, avail, ink, dpr):
    """(rx, ry, imagen, margen, escala) de la gota que envuelve la palabra item = (línea, i)."""
    L, i = item
    r = lava.HERO_R * h
    if L is None:
        return 0.7 * r, 0.7 * r, None, 0, 1.0
    text, px = L["words"][i], HERO_PX * h
    tw = QFontMetricsF(_font(px)).horizontalAdvance(text)
    px = max(8.0, px * min(1.0, 0.66 * avail / max(1.0, tw)))
    pm, pad = _word_pm(st, text, px, ink, False, dpr)
    s = 0.72 if L["bgs"][i] else 1.0
    tw = (pm.width() / dpr - 2 * pad) * s
    rx = max(r * 1.12, tw / 2 / 0.82 + 0.02 * h)
    ry = min(max(r, 0.42 * rx), 0.24 * h)
    return rx, ry, pm, pad, s


def paint(win, p, now, w, h):
    st = vistas.state(win, "lava")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    low, high, ink = lava.tones(tuple(win.rgb))
    key = (w, h, tuple(win.rgb), win.reserved, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _backdrop(st, win, w, h, low, dpr)
    if "sprites" not in st:
        st["sprites"] = _sprites()
    gloss, disc = st["sprites"]
    p.drawPixmap(0, 0, st["bg"])
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setPen(Qt.NoPen)

    pos = win.position() if win.snap else 0.0
    avail = w - win.reserved
    grad = QLinearGradient(0, h, 0, 0)
    grad.setColorAt(0.08, QColor(*low))
    grad.setColorAt(0.85, QColor(*high))
    brush = QBrush(grad)

    if not light:  # gotas lejanas, apagadas: dan profundidad
        p.setBrush(QColor(*low, 55))
        for x, y, r in lava.ambient(pos, lava.BACK_BLOBS, avail, h, back=True):
            p.drawEllipse(QPointF(x, y), r, r * 1.12)

    blobs = lava.ambient(pos, lava.LIGHT_BLOBS if light else lava.BLOBS, avail, h)
    p.setBrush(brush)
    for x, y, r in blobs:
        p.drawEllipse(QPointF(x, y), r, r)
    for up, base, away in ((1, 0.0, 1), (0, h, -1)):  # charcos arriba y abajo, de donde nacen
        path = QPainterPath(QPointF(0, base - away * 2))
        for k in range(49):
            u = k / 48
            d = 0.006 + 0.028 * effects.noise(u * 9 + 7 * up + 0.12 * pos)
            path.lineTo(w * u, base + away * h * d)
        path.lineTo(w, base - away * 2)
        p.drawPath(path)
    if not light:
        for i, a in enumerate(blobs):
            for b in blobs[i + 1:]:
                _bridge(p, a, b)

    song = bool(win.snap and not win.snap["ad"] and win.lines)
    has_words = song and not win.in_gap()
    idx = win.line_index(pos) if song else -1
    cur, prev = _current(win, st, idx, pos, w, h, high, dpr) if idx >= 0 else [(None, None)] * 2

    # --- gota central ---
    cx, cy = avail / 2, lava.HERO_Y * h + 0.008 * h * math.sin(pos * 1.3)
    tw = pos - cur[0]["times"][cur[1]] if cur[0] else 10.0
    length = lava.birth_time(cur[0]["durs"][cur[1]]) if cur[0] else lava.BIRTH
    k, pulse, word_a = lava.birth(tw, length)
    rx, ry, pm, pad, s = _hero_size(st, cur, h, avail, ink, dpr)
    prx, pry = _hero_size(st, prev, h, avail, ink, dpr)[:2]
    bx, by = prx + (rx - prx) * k, pry + (ry - pry) * k
    sx, sy = lava.squash(now - win.beat_t)
    drops = lava.droplets(now - win.drop_t, lava.LIGHT_DROPLETS if light else lava.DROPLETS)
    shrink = 1 - 0.09 * max((d[1] for d in drops), default=0.0)
    quiet = lava.calm(pos, win.gaps) if song else 1.0  # sin letra: una gota tranquila detrás del mensaje
    bx += (0.6 * lava.HERO_R * h - bx) * quiet
    by += (0.6 * lava.HERO_R * h - by) * quiet
    hx, hy = bx * pulse * sx * shrink, by * pulse * sy * shrink
    hr = min(hx, hy)

    if not light:  # resplandor de la gota
        win.finish.draw_bloom(p, disc, QRectF(cx - hx, cy - hy, 2 * hx, 2 * hy), low, 0.75)
        p.setBrush(brush)
        p.setPen(Qt.NoPen)

    def satellite(angle, dist, r):
        """Gota que sale de (o entra en) la central; dist: desde su borde, en la dirección `angle`."""
        ex, ey = math.cos(angle), math.sin(angle)
        edge = 1 / math.hypot(ex / hx, ey / hy)
        x, y = cx + ex * (edge + dist), cy + ey * (edge + dist)
        p.drawEllipse(QPointF(x, y), r, r)
        if not light and dist < 1.2 * r:  # más lejos, el cuello salía roto en hilos
            anchor = max(r, hr * 0.45)
            inner = max(0.0, edge - anchor * 0.85)
            _bridge(p, (cx + ex * inner, cy + ey * inner, anchor), (x, y, r))

    if has_words and cur[0] and 0 <= tw < length and (cur[1] == 0 or cur[0]["durs"][cur[1]] >= 0.35):
        for i in range(lava.LIGHT_SEEDS if light else lava.SEEDS):
            a = 2 * math.pi * (i + 0.5 * effects.noise(i * 4 + cur[1])) / (lava.LIGHT_SEEDS if light else lava.SEEDS)
            r = h * lava.SEED_R * (0.7 + 0.6 * effects.noise(i * 9 + cur[1] * 3)) * min(1.0, tw / 0.08)
            satellite(a + 0.6 * (1 - k), h * 0.17 * (1 - k) - 2 * r * k, r * (1 - 0.3 * k))
    for a, out, size in drops:
        r = h * 0.045 * size
        satellite(a, h * 0.30 * out - r, r)

    if not light:
        hero_circle = (cx, cy, 0.93 * hr)
        for b in blobs:  # las gotas que pasan se pegan a la central con un cuello
            _bridge(p, hero_circle, b)
    p.drawPath(_hero_path(cx, cy, hx, hy, pos))
    p.setOpacity(0.55)
    p.drawPixmap(QRectF(cx - 0.8 * hx, cy - 0.98 * hy, 1.0 * hx, 0.55 * hy), gloss, QRectF(gloss.rect()))
    if not light:
        for x, y, r in blobs:
            p.drawPixmap(QRectF(x - 0.75 * r, y - 0.85 * r, r, 0.8 * r), gloss, QRectF(gloss.rect()))
    p.setOpacity(1.0)

    accent = color.legible(high, (30, 14, 34), 7.0)
    if vistas.status(win, p, color.legible(low, (12, 5, 14)) if ink != lava.WHITE else lava.WHITE):
        return
    if idx < 0:
        return win._message(p, "♪", rgb=ink)

    # --- palabra dentro de la gota ---
    if pm is not None and word_a > 0:
        fit = min(1.0, bx / rx) * (0.7 + 0.3 * k) * s
        ww, wh = pm.width() / dpr * fit, pm.height() / dpr * fit
        p.setOpacity(word_a)
        p.drawPixmap(QRectF(cx - ww * sx / 2, cy - wh * sy / 2, ww * sx, wh * sy), pm, QRectF(pm.rect()))

    # --- línea completa debajo; la anterior se derrite ---
    if idx > 0 and 0 <= pos - win.lines[idx][0] < lava.MELT:
        _draw_line(win, st, p, _line(win, st, idx - 1, w, h, high, dpr), pos, h, accent, dpr, light,
                   pos - win.lines[idx][0])
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    _draw_line(win, st, p, _line(win, st, idx, w, h, high, dpr), pos, h, accent, dpr, light)
    p.setOpacity(1.0)

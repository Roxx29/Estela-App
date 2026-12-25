"""Tablero (pintura): panel oscuro de fichas horneado; encima solo las fichas con letra o en movimiento.

Ficha pendiente: letra gris. La que suena: ficha encendida con el color de la carátula. Cantada: letra de color.
"""
import colorsys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen, QPixmap,
                           QRadialGradient)

from . import color, effects, flap, lyrics, vistas

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
FACE = (34, 37, 46)  # cara de la ficha apagada
NIGHT = (8, 9, 13)


def _tones(rgb):
    """Color de la carátula, vivo y claro; portada gris o negra: ámbar de panel."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        rgb = color.FALLBACK
    else:
        rgb = tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, min(0.68, max(0.55, l)), max(0.65, s)))
    return color.legible(rgb, FACE, 5.0)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _face(q, x, y, tw, th, top, bottom):
    """Las dos aletas de una ficha, con su bisagra."""
    r, mid = 0.09 * tw, y + th / 2
    for rect, rgb in ((QRectF(x, y, tw, th / 2), top), (QRectF(x, mid, tw, th / 2), bottom)):
        g = QLinearGradient(0, rect.top(), 0, rect.bottom())
        g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.07)))
        g.setColorAt(1, QColor(*color.mix(rgb, BLACK, 0.10)))
        q.setBrush(g)
        q.drawRoundedRect(rect, r, r)
    q.fillRect(QRectF(x + 0.3, y + 0.8, tw - 0.6, 1.0), QColor(255, 255, 255, 30))


def _hinge(q, x, y, tw, th):
    mid, line = y + th / 2, max(1.0, th * 0.016)
    q.fillRect(QRectF(x, mid - line / 2, tw, line), QColor(0, 0, 0, 170))
    q.fillRect(QRectF(x, mid + line / 2, tw, 0.8), QColor(255, 255, 255, 28))
    pw, ph = max(1.0, tw * 0.05), th * 0.11
    for px in (x, x + tw - pw):  # los ejes a los lados
        q.fillRect(QRectF(px, mid - ph / 2, pw, ph), QColor(5, 6, 9, 230))


def _tile(st, ch, style, tw, th, accent, dpr):
    """Ficha completa (cara, letra y bisagra) en caché con tope. style: (estado, coro)."""
    cache = st.setdefault("tiles", {})
    key = (ch, style, round(tw, 2), accent, dpr)
    pm = cache.get(key)
    if pm is not None:
        return pm
    kind, small = style
    top = bottom = FACE
    ink = (164, 170, 186)  # pendiente
    if kind == "live":
        top, bottom, ink = color.mix(accent, WHITE, 0.12), color.mix(accent, BLACK, 0.06), (12, 12, 16)
    elif kind == "sung":
        top = bottom = color.mix(FACE, accent, 0.13)
        ink = accent
    elif kind == "flash":  # ficha libre sacudida
        top = bottom = color.mix(FACE, accent, 0.42)
    pm, q = _pixmap(tw, th, dpr)
    _face(q, 0, 0, tw, th, top, bottom)
    if ch != " ":
        font = QFont("Bahnschrift")
        font.setPixelSize(max(6, round(th * 0.72 * (0.74 if small else 1.0))))
        font.setWeight(QFont.DemiBold)
        fm = QFontMetricsF(font)
        adv = fm.horizontalAdvance(ch)
        q.translate(tw / 2, th / 2 + fm.capHeight() / 2 + th * 0.015)
        if adv > 0.82 * tw:
            q.scale(0.82 * tw / adv, 1)
        q.setFont(font)
        q.setPen(QColor(*ink))
        q.drawText(QPointF(-adv / 2, 0), ch)
        q.resetTransform()
        q.setPen(Qt.NoPen)
    _hinge(q, 0, 0, tw, th)
    q.end()
    if len(cache) > 260:
        cache.clear()
    cache[key] = pm
    return pm


def _board(w, h, reserved, cols, nrows, accent, light, dpr):
    """Fondo, marco y todas las fichas vacías."""
    x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, reserved)
    pm, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*color.mix(NIGHT, accent, 0.20)))
    g.setColorAt(0.6, QColor(*color.mix(NIGHT, accent, 0.06)))
    g.setColorAt(1, QColor(4, 4, 7))
    q.fillRect(QRectF(0, 0, w, h), g)
    bw, bh = cols * (tw + gap) - gap, nrows * (th + gap) - gap
    pad = min(0.028 * h, x0 * 0.8)
    frame = QRectF(x0 - pad, y0 - pad, bw + 2 * pad, bh + 2 * pad)
    halo = QRadialGradient(0.5, 0.5, 0.5)
    halo.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
    halo.setColorAt(0, QColor(*accent, 75))
    halo.setColorAt(1, QColor(*accent, 0))
    q.fillRect(frame.adjusted(-0.12 * w, -0.2 * h, 0.12 * w, 0.2 * h), halo)
    for i in range(6):  # sombra del panel
        q.setBrush(QColor(0, 0, 0, 22))
        q.drawRoundedRect(frame.adjusted(-i * 2, -i, i * 2, i * 3), 16, 16)
    metal = QLinearGradient(0, frame.top(), 0, frame.bottom())
    metal.setColorAt(0, QColor(58, 62, 74))
    metal.setColorAt(0.08, QColor(30, 32, 40))
    metal.setColorAt(1, QColor(16, 17, 23))
    q.setBrush(metal)
    q.setPen(QPen(QColor(*color.mix((90, 95, 110), accent, 0.35)), 1.4))
    q.drawRoundedRect(frame, 12, 12)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(7, 8, 11))
    q.drawRoundedRect(frame.adjusted(pad * 0.5, pad * 0.5, -pad * 0.5, -pad * 0.5), 6, 6)
    for x in (frame.left() + pad * 0.26, frame.right() - pad * 0.26):  # tornillos
        for y in (frame.top() + pad * 0.26, frame.bottom() - pad * 0.26):
            q.setBrush(QColor(120, 126, 142))
            q.drawEllipse(QPointF(x, y), pad * 0.13, pad * 0.13)
    blank, b = _pixmap(tw, th, dpr)
    _face(b, 0, 0, tw, th, (27, 29, 37), (23, 25, 32))
    _hinge(b, 0, 0, tw, th)
    b.end()
    for r in range(nrows):
        for c in range(cols):
            q.drawPixmap(QPointF(x0 + c * (tw + gap), y0 + r * (th + gap)), blank)
    q.end()
    return pm


def _scene(win, st, w, h, cols, nrows, accent, light, dpr):
    cache = st.setdefault("boards", {})
    key = (w, h, win.reserved, cols, nrows, accent, light, dpr)
    pm = cache.get(key)
    if pm is None:
        if len(cache) >= 3:
            cache.pop(next(iter(cache)))
        pm = cache[key] = _board(w, h, win.reserved, cols, nrows, accent, light, dpr)
    return pm


def _line(win, st, idx, accent, accent2):
    """Composición de la línea idx, una vez."""
    cache = st.setdefault("lines", {})
    key = (idx, accent)
    L = cache.get(key)
    if L is None:
        if len(cache) >= 6:
            cache.clear()
        words = lyrics.words(win.lines[idx][1])
        model = win.model[idx] if 0 <= idx < len(win.model) else None
        bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
        start = win.lines[idx][0]
        nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
        end = model["end"] if model and model.get("end", 0) > start else nxt
        times = list(lyrics.word_times(win.lines, idx)) if words else []
        times += [end] * (len(words) - len(times))
        ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
        cols, nrows, cells = flap.layout(words)
        first = {}
        for _, i, k in cells.values():
            first[i] = min(k, first.get(i, k))
        L = cache[key] = {"cols": cols, "nrows": nrows, "cells": cells, "times": times, "ends": ends, "bgs": bgs,
                          "start": start, "first": first,
                          "accent": accent2 if model and model["agent"] == "v2" else accent}
    return L


def _halves(p, old, new, rect, t, light):
    """Ficha a medio giro de `old` a `new` (pixmaps): cae la aleta de arriba y descubre la nueva."""
    if light:  # Ligera: la ficha entera se cierra y se abre
        pm = old if t < 0.5 else new
        s = abs(1 - 2 * t)
        p.drawPixmap(QRectF(rect.x(), rect.center().y() - rect.height() * s / 2, rect.width(), rect.height() * s),
                     pm, QRectF(pm.rect()))
        return
    x, y, tw, th = rect.x(), rect.y(), rect.width(), rect.height()
    sw, sh = new.width(), new.height() / 2
    up, down = QRectF(x, y, tw, th / 2), QRectF(x, y + th / 2, tw, th / 2)
    p.drawPixmap(up, new, QRectF(0, 0, sw, sh))
    p.drawPixmap(down, old, QRectF(0, sh, old.width(), old.height() / 2))
    s = abs(1 - 2 * t)
    if t < 0.5:
        flap_rect = QRectF(x, y + th / 2 * (1 - s), tw, th / 2 * s)
        p.drawPixmap(flap_rect, old, QRectF(0, 0, old.width(), old.height() / 2))
    else:
        flap_rect = QRectF(x, y + th / 2, tw, th / 2 * s)
        p.drawPixmap(flap_rect, new, QRectF(0, sh, sw, sh))
    p.fillRect(flap_rect, QColor(0, 0, 0, round(130 * (1 - s))))  # la aleta se oscurece de canto


def _draw(win, st, p, now, w, h, pos, L, old, accent, light):
    """Fichas de la línea L (y las que se vacían de la anterior `old`), más golpe y ola del drop."""
    cols, nrows = L["cols"], L["nrows"]
    x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, win.reserved)
    dpr = win.devicePixelRatioF()
    age = pos - L["start"]
    drop = now - win.drop_t
    waving = not light and 0 <= drop < flap.WAVE + flap.WAVE_FLIP

    def rect(c, r):
        return QRectF(x0 + c * (tw + gap), y0 + r * (th + gap), tw, th)

    def tile(ch, kind="wait", small=False, tint=accent):
        return _tile(st, ch, (kind, small), tw, th, tint, dpr)

    exit_t = 1.0  # avance del vaciado de la línea anterior
    if old is not None:
        exit_t = max(0.0, (pos - L["start"]) / flap.EXIT)
        age -= flap.EXIT  # la nueva no enciende casillas hasta que la vieja ha volteado

    # resplandor detrás de la palabra que suena
    live = [i for i, t in enumerate(L["times"]) if t <= pos < L["ends"][i] and not L["bgs"][i]]
    spans = {}
    for (c, r), (_, i, _) in L["cells"].items():
        if i in live:
            spans[i] = spans.get(i, rect(c, r)).united(rect(c, r))
    for i, span in spans.items():
        glow = st.get("glow")
        if glow is None or st["glow_tint"] != L["accent"]:
            glow, q = _pixmap(128, 128, 1)
            g = QRadialGradient(64, 64, 64)
            g.setColorAt(0, QColor(*L["accent"], 150))
            g.setColorAt(1, QColor(*L["accent"], 0))
            q.fillRect(QRectF(0, 0, 128, 128), g)
            q.end()
            st["glow"], st["glow_tint"] = glow, L["accent"]
        p.setOpacity(max(0.0, min(1.0, (pos - L["times"][i]) / 0.15, age / 0.2)))
        p.drawPixmap(span.adjusted(-tw, -0.5 * th, tw, 0.5 * th), glow, QRectF(glow.rect()))
    p.setOpacity(1.0)

    used = set(L["cells"])
    for (c, r), (ch, i, k) in L["cells"].items():
        tint, small = L["accent"], L["bgs"][i]
        tw_ = pos - L["times"][i]
        kind = "wait" if tw_ < 0 else "live" if pos < L["ends"][i] else "sung"
        new = tile(ch, kind, small, tint)
        seq = flap.sequence(" ", ch, k + 3 * r, light)
        f = flap.flip(age, k, len(seq) - 1)
        area = rect(c, r)
        if f:  # la línea se está formando
            j, t = f
            a = tile(seq[j], "wait", small)
            b = new if j + 2 == len(seq) else tile(seq[j + 1], "wait", small)
            if t:
                _halves(p, a, b, area, t, light)
            continue
        onset = (tw_ - 0.018 * (k - L["first"][i])) / 0.13
        wv = flap.wave(drop, c, r, cols, nrows) if waving else None
        if wv is not None:
            _halves(p, new, new, area, wv, light)
        elif kind == "live" and onset < 1:  # al empezar a sonar, la ficha da la vuelta y se enciende
            if onset <= 0:
                new = tile(ch, "wait", small)
                p.drawPixmap(area, new, QRectF(new.rect()))
            else:
                _halves(p, tile(ch, "wait", small), new, area, onset, light)
        else:
            p.drawPixmap(area, new, QRectF(new.rect()))
            fade = 1 - (pos - L["ends"][i]) / 0.18
            if kind == "sung" and fade > 0:  # se apaga suavemente
                p.setOpacity(fade)
                on = tile(ch, "live", small, tint)
                p.drawPixmap(area, on, QRectF(on.rect()))
                p.setOpacity(1.0)

    # la línea anterior: sus fichas giran hasta quedar vacías
    if old is not None and exit_t < 1:
        same = (old["cols"], old["nrows"]) == (cols, nrows)
        ox, oy, ow, oh, og = flap.geometry(old["cols"], old["nrows"], w, h, win.reserved)
        for (c, r), (ch, i, _) in old["cells"].items():
            pm = _tile(st, ch, ("sung", old["bgs"][i]), ow, oh, old["accent"], dpr)
            area = QRectF(ox + c * (ow + og), oy + r * (oh + og), ow, oh)
            if same:
                used.add((c, r))
                _halves(p, pm, tile(" "), area, exit_t, light)
            else:  # otra rejilla: se cierran donde estaban
                s = 1 - exit_t
                p.drawPixmap(QRectF(area.x(), area.y() + oh * (1 - s) / 2, ow, oh * s), pm, QRectF(pm.rect()))

    _free(win, st, p, now, cols, nrows, used, rect, tile, waving, light)


def _free(win, st, p, now, cols, nrows, used, rect, tile, waving, light):
    """Fichas libres: unas pocas se sacuden con el golpe; en el drop, ola tenue lejos del texto."""
    if waving:
        drop = now - win.drop_t
        a, b = tile(" "), tile(" ", "flash")
        near = {r + d for _, r in used for d in (-1, 0, 1)}  # ni en las filas del texto ni al lado
        p.setOpacity(0.35)
        for r in range(nrows):
            for c in range(cols):
                t = None if r in near else flap.wave(drop, c, r, cols, nrows)
                if t is not None:
                    _halves(p, *((a, b) if t < 0.5 else (b, a)), rect(c, r), t, light)
        p.setOpacity(1.0)
        return
    age = now - win.beat_t
    if light or not 0 <= age < flap.SHAKE:
        return
    t = age / flap.SHAKE
    a, b = tile(" "), tile(" ", "flash")
    p.setOpacity(1 - 0.5 * t)
    for n, (c, r) in enumerate(flap.shaken(win.beat_t, cols, nrows, used, 7)):
        u = min(1.0, max(0.0, t * 1.3 - 0.04 * n))
        if 0 < u < 1:
            _halves(p, *((a, b) if u < 0.5 else (b, a)), rect(c, r), u, False)
    p.setOpacity(1.0)


def _lamps(win, p, now, w, h, cols, nrows, accent):
    """Pilotos sobre el marco: avance de la canción; laten con el golpe."""
    x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, win.reserved)
    snap = win.snap
    dur = snap.get("duration") or 0 if snap else 0
    done = win.position() / dur if dur else 0.0
    beat = effects.env(now - win.beat_t, 0.04, 0.25)
    n, bw = 32, cols * (tw + gap) - gap
    y = y0 - min(0.028 * h, x0 * 0.8) * 0.75
    r = max(1.2, 0.0036 * h)
    p.setPen(Qt.NoPen)
    for i in range(n):
        on = i / n < done
        p.setBrush(QColor(*accent, round(170 + 85 * beat)) if on else QColor(255, 255, 255, 38))
        p.drawEllipse(QPointF(x0 + bw * (0.2 + 0.6 * i / (n - 1)), y), r, r)


def paint(win, p, now, w, h):
    st = vistas.state(win, "flap")
    light = win.quality.light
    accent = _tones(tuple(win.rgb))
    accent2 = color.duet([accent], FACE)
    dpr = win.devicePixelRatioF()
    pos = win.position() if win.snap else 0.0
    idx = win.line_index(pos) if win.snap and win.lines else -1
    L = old = None
    if idx >= 0:
        L = _line(win, st, idx, accent, accent2)
        if idx > 0 and pos - L["start"] < 1.0:
            old = _line(win, st, idx - 1, accent, accent2)
    grid = (L["cols"], L["nrows"]) if L and L["cells"] else (old["cols"], old["nrows"]) if old else flap.GRIDS[0]
    if L and not L["cells"]:
        L = dict(L, cols=grid[0], nrows=grid[1])
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, _scene(win, st, w, h, *grid, accent, light, dpr))
    if not (win.snap and not win.snap["ad"] and L and not win.in_gap()):  # habrá aviso: tablero en penumbra
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, 90))
    if vistas.status(win, p, accent):
        return
    if L is None:
        return win._message(p, "♪", rgb=accent)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing)
    _lamps(win, p, now, w, h, *grid, accent)
    _draw(win, st, p, now, w, h, pos, L, old, accent, light)
    p.setOpacity(1.0)

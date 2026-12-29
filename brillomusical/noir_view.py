"""Cine negro (pintura): pared con sombras de persiana, ventana con lluvia, humo y grano; letra Georgia cursiva.

Pendientes en blanco hueso, la que suena en rojo de acento con una filigrana de rótulo de cine mudo debajo.
Cambio de línea: iris centrado en la línea (cruce común de arc). Drop: barrido de persianas (sin fogonazos).
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)

from . import arc, color, kinetic, lyrics, noir, vistas

BONE, CHARCOAL = noir.BONE, noir.CHARCOAL
GRAIN_TILE = 256
REST_K = 0.45  # opacidad de la tesela en reposo (luz entre lamas ≈ 0,3): cine negro, no un muro negro
WORDS_MAX, LINES_MAX = 90, 4  # topes de caché: al pasarse sale la más antigua (nunca clear entero)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _font(px):
    f = QFont("Georgia")
    f.setItalic(True)
    f.setPixelSize(max(6, round(px)))
    return f


def _put(cache, key, value, cap):
    if len(cache) >= cap:
        cache.pop(next(iter(cache)))
    cache[key] = value
    return value


def word_pixmap(text, px, rgb, dpr=1.0):
    """(pixmap, margen x, margen y) de una palabra en Georgia cursiva; margen holgado para tildes y la cursiva."""
    font = _font(px)
    fm = QFontMetricsF(font)
    padx, pady = round(px * 0.28) + 2, max(6, math.ceil(0.22 * px))
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * padx, fm.height() + 2 * pady, dpr)
    q.setFont(font)
    q.setPen(QColor(*rgb))
    q.drawText(QPointF(padx, pady + fm.ascent()), text)
    q.end()
    return pm, padx, pady


def _word(st, text, px, rgb, dpr):
    cache = st.setdefault("words", {})
    key = (text, round(px), rgb, dpr)
    out = cache.get(key)
    return out if out is not None else _put(cache, key, word_pixmap(text, px, rgb, dpr), WORDS_MAX)


# --- fondo ---

def _blind_tile(h, deg, dpr):
    """Tesela sin costura de luz entre lamas a `deg` grados: dos lamas por periodo (una ancha y otra más fina y
    tenue) para que no parezca papel pintado. Luz máxima noir.LIT (el drop la sube entera; en reposo, menos)."""
    period = 2 * max(18, round(0.11 * h))
    nx, ny = noir.slat_vector(deg)
    tw, th = period / nx, period / ny
    pm, q = _pixmap(tw, th, dpr)
    g = QLinearGradient(0, 0, nx * period, ny * period)
    g.setSpread(QLinearGradient.RepeatSpread)
    top = round(255 * noir.LIT)
    for at, a in ((0.0, 0), (0.06, 0), (0.16, top), (0.36, top), (0.46, 0), (0.58, 0), (0.66, round(0.72 * top)),
                  (0.8, round(0.72 * top)), (0.88, 0), (1.0, 0)):
        g.setColorAt(at, QColor(*BONE, a))
    q.fillRect(QRectF(0, 0, tw, th), g)
    q.end()
    return pm, period, (nx, ny)


def _tile_blinds(p, tile, w, h, d, opacity):
    """Pinta las persianas desplazadas `d` px a lo largo de su normal (d crece: barren hacia abajo)."""
    if opacity <= 0.01:
        return
    pm, _, (nx, ny) = tile
    p.setOpacity(min(1.0, opacity))
    pw, ph = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
    p.drawTiledPixmap(QRectF(0, 0, w, h), pm, QPointF((-d * nx) % pw, (-d * ny) % ph))
    p.setOpacity(1.0)


def _grain(i):
    """Grano fino: motas negras de poco contraste (la mitad de los píxeles, limpios)."""
    data = random.Random(i * 7919 + 3).randbytes(GRAIN_TILE * GRAIN_TILE)
    data = data.translate(bytes(0 if v < 128 else (v - 128) * 34 // 128 for v in range(256)))
    img = QImage(data, GRAIN_TILE, GRAIN_TILE, GRAIN_TILE, QImage.Format_Alpha8)
    return QPixmap.fromImage(img.copy())


def _base(w, h, dpr):
    """Carbón liso con un poco de luz arriba."""
    pm, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(58, 57, 60))
    g.setColorAt(1, QColor(30, 30, 33))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.end()
    return pm


def _shade(w, h, dpr):
    """Sombra fija encima de la luz: fuera del haz de la persiana todo cae a negro (y viñeta oval)."""
    pm, q = _pixmap(w, h, dpr)
    q.save()  # haz de luz alargado e inclinado como las lamas: la persiana no es papel pintado
    q.translate(0.52 * w, 0.42 * h)
    q.rotate(-noir.SLAT_DEG)
    q.scale(0.62 * w, 0.42 * h)
    g = QRadialGradient(0, 0, 1)
    for at, a in ((0.0, 0), (0.45, 20), (0.8, 110), (1.0, 165)):
        g.setColorAt(at, QColor(0, 0, 0, a))
    q.fillRect(QRectF(-3, -3, 6, 6), g)
    q.restore()
    v = QRadialGradient(0.5, 0.5, 0.5)
    v.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
    v.setColorAt(0.0, QColor(0, 0, 0, 0))
    v.setColorAt(0.7, QColor(0, 0, 0, 20))
    v.setColorAt(1.0, QColor(0, 0, 0, 150))
    q.fillRect(QRectF(-0.06 * w, -0.08 * h, 1.12 * w, 1.16 * h), v)
    q.end()
    return pm


def _window(w, h, dpr):
    """Ventana del fondo con la ciudad de noche bajo la lluvia (lejos): cielo, edificios y ventanas encendidas."""
    ww, wh = 0.27 * w, 0.3 * h
    pm, q = _pixmap(ww, wh, dpr)
    g = QLinearGradient(0, 0, 0, wh)
    g.setColorAt(0, QColor(30, 33, 46))
    g.setColorAt(1, QColor(62, 60, 66))
    q.fillRect(QRectF(0, 0, ww, wh), g)
    rnd = random.Random(5)
    x = -0.02 * ww
    while x < ww:  # edificios en silueta con ventanas sueltas
        bw, bh = rnd.uniform(0.08, 0.18) * ww, rnd.uniform(0.35, 0.85) * wh
        q.fillRect(QRectF(x, wh - bh, bw, bh), QColor(9, 9, 11))
        for _ in range(int(bw * bh / 220)):
            if rnd.random() < 0.35:
                q.fillRect(QRectF(x + rnd.uniform(0.1, 0.8) * bw, wh - bh + rnd.uniform(0.05, 0.95) * bh, 2.2, 3),
                           QColor(214, 190, 130, rnd.randint(50, 130)))
        x += bw + rnd.uniform(0, 0.02) * ww
    q.end()
    return pm


def _frame(w, h, dpr):
    """Marco y cruceta de la ventana (encima de la lluvia)."""
    ww, wh = 0.27 * w, 0.3 * h
    pm, q = _pixmap(ww, wh, dpr)
    q.setPen(QPen(QColor(8, 8, 9), max(3.0, 0.012 * h)))
    q.setBrush(Qt.NoBrush)
    q.drawRect(QRectF(0, 0, ww, wh))
    q.drawLine(QPointF(ww / 2, 0), QPointF(ww / 2, wh))
    q.drawLine(QPointF(0, wh * 0.45), QPointF(ww, wh * 0.45))
    q.end()
    return pm


def _neon_pm(w, h, rgb, dpr):
    """Rótulo de neón en un edificio de la ventana: tubo vertical con su halo (del color de la carátula)."""
    ww, wh = 0.27 * w, 0.3 * h
    pm, q = _pixmap(ww, wh, dpr)
    x, y0, y1 = 0.72 * ww, 0.3 * wh, 0.8 * wh
    g = QRadialGradient(x, (y0 + y1) / 2, 0.5 * wh)
    g.setColorAt(0, QColor(*rgb, 170))
    g.setColorAt(1, QColor(*rgb, 0))
    q.fillRect(QRectF(0, 0, ww, wh), g)
    q.setPen(QPen(QColor(*color.mix(rgb, (255, 255, 255), 0.5)), max(3.0, 0.009 * h), Qt.SolidLine, Qt.RoundCap))
    q.drawLine(QPointF(x, y0), QPointF(x, y1))
    q.drawLine(QPointF(x - 0.04 * ww, y0), QPointF(x + 0.04 * ww, y0))
    q.end()
    return pm


def _rain_tile(h, dpr):
    pm, q = _pixmap(64, 64, dpr)
    rnd = random.Random(9)
    q.setPen(QPen(QColor(200, 205, 220, 90), 1.0))
    for _ in range(14):
        x, y = rnd.uniform(0, 64), rnd.uniform(0, 64)
        for dx in (-64, 0, 64):  # sin costura
            q.drawLine(QPointF(x + dx, y), QPointF(x + dx - 3, y + 12))
            q.drawLine(QPointF(x + dx, y - 64), QPointF(x + dx - 3, y - 52))
    q.end()
    return pm


def _fan(h, dpr):
    """Sombra del ventilador del techo: cuatro aspas difusas (se gira al pintarla)."""
    R = 0.95 * h
    n = 384
    pm, q = _pixmap(n, n, dpr)
    q.translate(n / 2, n / 2)
    for k in range(4):
        q.save()
        q.rotate(k * 90)
        g = QLinearGradient(0, -0.09 * n, 0, 0.09 * n)
        g.setColorAt(0, QColor(0, 0, 0, 0))
        g.setColorAt(0.5, QColor(0, 0, 0, 255))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        q.setBrush(g)
        q.drawEllipse(QRectF(0.03 * n, -0.08 * n, 0.46 * n, 0.16 * n))
        q.restore()
    q.end()
    return pm, R


def _smoke(h, dpr):
    """Columna de humo de cigarro (volutas suaves), se repite en vertical."""
    sw, sh = 0.32 * h, 0.8 * h
    pm, q = _pixmap(sw, sh, dpr)
    rnd = random.Random(4)
    for k in range(30):
        t = k / 30
        r = (0.05 + 0.06 * rnd.random()) * h  # cabe a lo ancho: sin bordes rectos
        x = sw / 2 + (sw / 2 - r) * 0.8 * math.sin(t * 4 * math.pi + rnd.random())
        y = sh * (1 - t)
        for oy in (-sh, 0, sh):  # se repite sin costura en vertical
            g = QRadialGradient(x, y + oy, r)
            g.setColorAt(0, QColor(*BONE, 60))
            g.setColorAt(1, QColor(*BONE, 0))
            q.fillRect(QRectF(x - r, y + oy - r, 2 * r, 2 * r), g)
    q.end()
    return pm


def _veil(dpr):
    pm, q = _pixmap(256, 128, dpr)
    g = QRadialGradient(128, 128, 128)
    g.setColorAt(0, QColor(0, 0, 0, 255))
    g.setColorAt(0.55, QColor(0, 0, 0, 200))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.scale(1, 0.5)
    q.fillRect(QRectF(0, 0, 256, 256), g)
    q.end()
    return pm


def _burn(w, h, dpr):
    """Película quemándose por el borde derecho (final)."""
    pm, q = _pixmap(0.4 * w, h, dpr)
    g = QLinearGradient(0.4 * w, 0, 0, 0)
    g.setColorAt(0, QColor(255, 196, 110, 230))
    g.setColorAt(0.12, QColor(214, 110, 40, 170))
    g.setColorAt(0.35, QColor(90, 40, 15, 90))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(QRectF(0, 0, 0.4 * w, h), g)
    q.end()
    return pm


def _window_at(win, w, h):
    """Esquina de la ventana: abajo a la izquierda, por debajo del texto (no se cruza con la letra)."""
    return 0.04 * (w - win.reserved), 0.7 * h


def _background(win, st, p, now, w, h, pos, light, dpr, a, c1, dk):
    """Escena por capas: pared con persianas (lejos, ×0,3), ventana con lluvia (medio, ×0,5), humo (cerca, ×1),
    sombra del ventilador (delante, ×1,3), grano y quemado del final. `dk` = noir.drop(...)."""
    key = (w, h, light, dpr, win.reserved, c1 if light else None)  # Ligera: el neón va horneado
    avail = w - win.reserved
    wx, wy = _window_at(win, w, h)
    if st.get("bg_key") != key:  # lo caro, una vez
        st["bg_key"] = key
        st["blind"], st["blind_c"] = _blind_tile(h, noir.SLAT_DEG, dpr), _blind_tile(h, noir.SLAT_CHORUS_DEG, dpr)
        st["bg"], st["shade"] = _base(w, h, dpr), _shade(w, h, dpr)
        st["window"], st["frame"] = _window(w, h, dpr), _frame(w, h, dpr)
        st["veil"] = _veil(dpr)
        if light:  # Ligera: persianas y ventana quietas, todo en una imagen
            q = QPainter(st["bg"])
            _tile_blinds(q, st["blind"], w, h, 0.0, REST_K * 0.85)
            q.drawPixmap(0, 0, st["shade"])
            q.drawPixmap(QPointF(wx, wy), st["window"])
            q.setOpacity(0.8)
            q.drawPixmap(QPointF(wx, wy), _neon_pm(w, h, c1, dpr))
            q.setOpacity(1.0)
            q.drawPixmap(QPointF(wx, wy), st["frame"])
            q.end()
        else:
            st["rain"], (st["fan"], st["fan_r"]) = _rain_tile(h, dpr), _fan(h, dpr)
            st["smoke"], st["burn"] = _smoke(h, dpr), _burn(w, h, dpr)
    dark, sweep, lit, _ = dk
    p.drawPixmap(0, 0, st["bg"])
    blinds_a, smoke_a, fan_a, grain_a, burn_a = noir.scene_alpha(a.lift, a.chorus, a.outro)
    if light:  # el drop también barre en Ligera: una pasada de persianas encendidas que se desplaza
        if lit > 0.01:
            _tile_blinds(p, st["blind"], w, h, sweep * st["blind"][1] / 2, lit / noir.LIT)
            p.drawPixmap(0, 0, st["shade"])
        _veil_pass(p, st, avail, h, a)
        return
    if st.get("neon_c") != c1:
        st["neon_c"], st["neon"] = c1, _neon_pm(w, h, c1, dpr)
    dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
    W = max(w, h)
    # lejos: la pared con las sombras de persiana (35° en la estrofa, 25° en el estribillo)
    tile, tile_c = st["blind"], st["blind_c"]
    base = noir.blinds(pos, now - win.beat_t, light) + 0.3 * (dx + dy) * W
    for t, k in ((tile, 1 - a.chorus), (tile_c, a.chorus)):
        d = base + sweep * t[1] / 2  # el drop barre 1,5 lamas (t[1] = 2 lamas)
        rest = REST_K * blinds_a
        _tile_blinds(p, t, w, h, d, k * (rest + lit / noir.LIT * (1 - rest)))
    p.drawPixmap(0, 0, st["shade"])
    # medio: la ventana con la ciudad bajo la lluvia, el neón y el relámpago del drop
    win_pm = st["window"]
    ww, wh = win_pm.width() / dpr, win_pm.height() / dpr
    fx, fy = wx + 0.5 * dx * W, wy + 0.5 * dy * W
    z = min(1.04, zoom)
    p.save()
    p.setClipRect(QRectF(fx, fy, ww, wh))
    p.drawPixmap(QRectF(fx - ww * (z - 1) / 2, fy - wh * (z - 1) / 2, ww * z, wh * z), win_pm, QRectF(win_pm.rect()))
    p.setOpacity(noir.neon(pos, a.stanza, a.chorus))
    p.drawPixmap(QPointF(fx, fy), st["neon"])
    p.setOpacity(0.2 + 0.55 * a.chorus)  # lluvia en el cristal: arrecia en el estribillo
    p.drawTiledPixmap(QRectF(fx, fy, ww, wh), st["rain"],
                      QPointF(round(pos * 9) % 64, -round(pos * noir.RAIN_SPEED * wh) % 64))
    b = noir.bolt(now - win.drop_t)
    if b:
        p.setOpacity(1.0)
        p.fillRect(QRectF(fx, fy, ww, wh), QColor(*BONE, round(255 * b)))
    p.setOpacity(1.0)
    p.restore()
    p.drawPixmap(QPointF(fx, fy), st["frame"])
    # cerca: dos volutas de humo que suben a distinto ritmo
    sm = st["smoke"]
    sh = sm.height() / dpr
    for sx, speed, k_a in ((0.05 * avail, 1.0, 1.0), (0.78 * avail, 0.7, 0.6)):
        rise = (pos * noir.SMOKE_RISE * speed * h) % sh
        p.setOpacity(smoke_a * k_a)
        for k in (0, 1, 2):
            p.drawPixmap(QPointF(sx + dx * W, h - rise - (k - 1) * sh + dy * W - sh * 0.5), sm)
    # delante: sombra del ventilador del techo, girando
    p.setOpacity(fan_a)
    R = st["fan_r"]
    p.save()
    p.translate(0.5 * avail + 1.3 * dx * W, -0.12 * h + 1.3 * dy * W)
    p.rotate(noir.fan_angle(pos))
    p.drawPixmap(QRectF(-R, -R, 2 * R, 2 * R), st["fan"], QRectF(st["fan"].rect()))
    p.restore()
    grains = st.setdefault("grain", {})
    i = noir.grain(pos)
    if i not in grains:
        grains[i] = _grain(i)
    p.setOpacity(1.0)
    p.drawTiledPixmap(QRectF(0, 0, w, h), grains[i])
    if grain_a > 0.01:  # el final: más grano y la película se quema por un borde
        j = (i + 1) % noir.GRAIN_N
        p.setOpacity(grain_a)
        p.drawTiledPixmap(QRectF(0, 0, w, h), grains.get(j, grains[i]))
        p.setOpacity(burn_a)
        p.drawPixmap(QPointF(w - (0.12 + 0.28 * a.outro) * w, 0), st["burn"])
    _veil_pass(p, st, avail, h, a)


def _veil_pass(p, st, avail, h, a):
    p.setOpacity(0.35 + 0.2 * a.lift)  # velo detrás de la letra
    p.drawPixmap(QRectF(0.08 * avail, 0.2 * h, 0.84 * avail, 0.52 * h), st["veil"], QRectF(st["veil"].rect()))
    p.setOpacity(1.0)


# --- letra ---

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


def _line(win, st, idx, end, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: palabras, sitios y tiempos."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, c1, dpr)
    L = cache.get(key)
    if L is not None:
        return L
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times += [end] * (len(words) - len(times))
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    avail = w - win.reserved
    room = 0.86 * avail
    scale = [0.72 if b else 1.0 for b in bgs]
    px = noir.SIZE * h
    while True:  # como mucho 3 filas; si no caben, letra más pequeña
        fm = QFontMetricsF(_font(px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        rows = kinetic.wrap(widths, 0.3 * px, room)
        if len(rows) <= noir.ROWS or px <= noir.SIZE_MIN * h:
            break
        px = max(noir.SIZE_MIN * h, px * 0.9)
    widest = max(widths, default=0)
    if widest > room:  # palabra enorme: se encoge hasta caber
        px *= room / widest
        fm = QFontMetricsF(_font(px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        rows = kinetic.wrap(widths, 0.3 * px, room)
    space, lh = 0.3 * px, 1.12 * px
    asc, desc = fm.ascent(), fm.descent()
    spots = [None] * len(words)  # (x de la tinta, línea base, ancho)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        base = 0.44 * h + (r - (len(rows) - 1) / 2) * lh + (asc - desc) / 2
        for i in row:
            spots[i] = (x, base, widths[i])
            x += widths[i] + space
    xs = [s[0] for s in spots if s] or [avail / 2]
    x1 = [s[0] + s[2] for s in spots if s] or [avail / 2]
    ys = [s[1] for s in spots if s] or [0.44 * h]
    block = QRectF(min(xs), min(ys) - asc, max(x1) - min(xs), max(ys) - min(ys) + asc + 0.4 * px)
    ascs = {s: QFontMetricsF(_font(px * s)).ascent() for s in set(scale)}
    model_v2 = model and model["agent"] == "v2"
    return _put(cache, key, {"words": words, "bgs": bgs, "scale": scale, "spots": spots, "times": times,
                             "ends": ends, "asc": [ascs[s] for s in scale], "px": px, "block": block,
                             "tint": c2 if model_v2 else c1}, LINES_MAX)


def _filigree(p, cx, y, half, g, px, rgb, alpha):
    """Filigrana fina tipo rótulo de cine mudo: raya que crece desde el centro, rombo y volutas en las puntas."""
    if g <= 0.01 or alpha <= 0.01:
        return
    p.setOpacity(min(1.0, alpha))
    width = max(1.2, 0.026 * px)
    p.setPen(QPen(QColor(*rgb), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    gap = 0.1 * px  # hueco del rombo
    length = half * g
    if length > gap:
        p.drawLine(QPointF(cx - length, y), QPointF(cx - gap, y))
        p.drawLine(QPointF(cx + gap, y), QPointF(cx + length, y))
    if g > 0.55:  # volutas
        r = 0.075 * px * min(1.0, (g - 0.55) / 0.45)
        for sign in (-1, 1):
            ex = cx + sign * length
            path = QPainterPath(QPointF(ex, y))
            path.arcTo(QRectF(ex - r, y - 2 * r, 2 * r, 2 * r), -90, sign * 290)
            p.drawPath(path)
    d = 0.065 * px * min(1.0, g * 3)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*rgb))
    diamond = QPainterPath(QPointF(cx - d, y))
    for qx, qy in ((cx, y - d * 0.7), (cx + d, y), (cx, y + d * 0.7)):
        diamond.lineTo(qx, qy)
    diamond.closeSubpath()
    p.drawPath(diamond)
    p.setOpacity(1.0)


def _words(p, st, L, pos, dpr, alpha, age, solo):
    """Pinta la línea con alfa de línea `alpha`: entrada en ola (`age` s desde que entra), pendientes en hueso,
    cantadas a media luz y la que suena en rojo con su filigrana. `solo`: el drop deja sola a la que suena."""
    px, n = L["px"], len(L["words"])
    for i, spot in enumerate(L["spots"]):
        if spot is None:
            continue
        x, base, wd = spot
        size = px * L["scale"][i]
        kind, g, fade = noir.state(pos, L["times"][i], L["ends"][i])
        k, dy_em = noir.word_in(age, i, n)
        sc, ck, ka = noir.live(pos - L["times"][i]) if kind != "sung" else (1.0, 0.0, 0.0)
        op = noir.opacity(kind, L["bgs"][i])
        op += (1 - op) * ka if kind == "wait" else 0.0  # anticipación: la pendiente se enciende antes de sonar
        if kind != "live":
            op *= 1 - 0.45 * solo
        a = alpha * k * op
        if a <= 0.004:
            continue
        pm, padx, pady = _word(st, L["words"][i], size, BONE, dpr)
        at = QPointF(x - padx, base - L["asc"][i] - pady + dy_em * size)
        moved = sc != 1.0
        if moved:
            cx, cy = x + wd / 2, base - 0.35 * size
            p.save()
            p.translate(cx, cy)
            p.scale(sc, sc)
            p.translate(-cx, -cy)
        if ck < 1:
            p.setOpacity(a * (1 - ck))
            p.drawPixmap(at, pm)
        tint_a = a * ck if kind == "live" else alpha * k * fade * 0.9 if kind == "sung" else 0.0
        if tint_a > 0.004:  # la que suena en rojo; al acabar, el color se apaga despacio
            p.setOpacity(min(1.0, tint_a))
            p.drawPixmap(at, _word(st, L["words"][i], size, L["tint"], dpr)[0])
        if moved:
            p.restore()
        if not L["bgs"][i] and kind != "wait":
            _filigree(p, x + wd / 2, base + 0.28 * px, wd / 2 + 0.16 * px, g, px, L["tint"],
                      alpha * k * (fade if kind == "sung" else 1.0))
    p.setOpacity(1.0)


def _warm(st, L, dpr, budget=3):
    """Prehornea la línea siguiente: unas pocas palabras por fotograma."""
    cache = st.setdefault("words", {})
    for i, word in enumerate(L["words"]):
        size = L["px"] * L["scale"][i]
        for rgb in (BONE, L["tint"]):
            if (word, round(size), rgb, dpr) not in cache:
                _word(st, word, size, rgb, dpr)
                budget -= 1
                if budget <= 0:
                    return


def _hole(L, ir):
    b = L["block"]
    R = 0.5 * (b.width() ** 2 + b.height() ** 2) ** 0.5 + 0.35 * L["px"]
    path = QPainterPath()
    path.addEllipse(b.center(), R * ir, R * ir)
    return path


def _portrait(st, p, s, c1, w, h, avail, light):
    """Modo sin letra: la carátula enmarcada en la pared, casi en blanco y negro; humo que sube y neón que late."""
    side = round(min(0.3 * h, 0.28 * avail))
    cov = s.cover(side)
    if st.get("photo_key") != cov.cacheKey():
        gray = QPixmap.fromImage(cov.toImage().convertToFormat(QImage.Format_Grayscale8)
                                 .convertToFormat(QImage.Format_ARGB32_Premultiplied))
        q = QPainter(gray)
        q.setOpacity(0.18)  # un resto de color
        q.drawPixmap(QRectF(0, 0, side, side), cov, QRectF(cov.rect()))
        q.end()
        st["photo_key"], st["photo"] = cov.cacheKey(), gray
    pm = st["photo"]
    d = side * (1 + 0.02 * s.beat)
    cx, cy = 0.8 * avail, 0.34 * h
    box = QRectF(cx - d / 2, cy - d / 2, d, d)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    mat, edge = 0.07 * d, 0.11 * d
    p.fillRect(box.adjusted(-edge, -edge, edge, edge).translated(8, 12), QColor(0, 0, 0, 150))
    p.fillRect(box.adjusted(-edge, -edge, edge, edge), QColor(14, 12, 11))
    p.fillRect(box.adjusted(-mat, -mat, mat, mat), QColor(206, 200, 188))
    p.drawPixmap(box, pm, QRectF(pm.rect()))
    y = box.bottom() + edge + 0.035 * h
    for width, a in ((0.03, 40), (0.014, 90), (0.005, 255)):  # tubo de neón bajo el marco
        p.setPen(QPen(QColor(*c1, round(a * (0.6 + 0.4 * s.beat))), width * h, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(box.left(), y), QPointF(box.right(), y))
    n = 4 if light else 7
    base = 0.93 * h
    p.setBrush(Qt.NoBrush)
    for i, v in enumerate(s.levels(n)):  # hilos de humo: más altos cuanto más fuerte la banda
        x = cx + (i - (n - 1) / 2) * 1.15 * d / n
        top = (0.04 + 0.24 * v) * h
        path = QPainterPath(QPointF(x, base))
        for j in range(1, 13):
            u = j / 12
            path.lineTo(x + 0.028 * h * u * math.sin(7 * u - 1.6 * s.pos + 2.1 * i), base - top * u)
        fade = QLinearGradient(0, base, 0, base - top)
        fade.setColorAt(0, QColor(225, 220, 210, 110))
        fade.setColorAt(1, QColor(225, 220, 210, 0))
        for width in (0.02, 0.007):
            p.setPen(QPen(fade, width * h, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "noir")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    c1 = color.legible(noir.tint(tuple(win.rgb)), CHARCOAL)
    c2 = color.legible(noir.tint(color.duet([c1], CHARCOAL)), CHARCOAL)
    dk = noir.drop(now - win.drop_t, st.get("arc_drop", (0, 1.0))[1])
    _background(win, st, p, now, w, h, pos, light, dpr, a, c1, dk)
    if dk[0] > 0.004:  # recogida del drop: la pantalla baja un 20 %
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * dk[0])))
    fl = noir.flash(now - win.drop_t, st.get("arc_drop", (0, 1.0))[1])
    if fl:  # destello del impacto (0,1 s, ≤ 0,16), detrás de la letra
        p.fillRect(QRectF(0, 0, w, h), QColor(*BONE, round(255 * fl)))
    if vistas.status(win, p, BONE):
        return
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = noir.lines_at(times, ends, pos)
    if arc.seek_fade(st, pos) < 1:  # salto: sin línea vieja y la actual se abre con el iris
        a_old, a_new = 0.0, a_new * arc.seek_fade(st, pos)
    if new < 0:
        return win._message(p, "♪", rgb=BONE)
    p.setRenderHint(QPainter.Antialiasing)  # la filigrana es fina: sin suavizado se pierde (barata)
    s = vistas.solo(win, now)
    if s:  # el título se aparta a la izquierda (y encoge) para dejar el cuadro
        avail = w - win.reserved
        _portrait(st, p, s, c1, w, h, avail, light)
        p.save()
        left = 0.8 * avail - 0.62 * min(0.3 * h, 0.28 * avail)
        k = 1 - s.level * (1 - min(0.8, (left - 0.42 * avail) / (0.44 * avail)))
        p.translate(avail * (0.5 - 0.1 * s.level), 0.44 * h)
        p.scale(k, k)
        p.translate(-avail / 2, -0.44 * h)
    Ln = _line(win, st, idx[new], ends[new], w, h, c1, c2, dpr)
    Lo = _line(win, st, idx[old], ends[old], w, h, c1, c2, dpr) if old >= 0 and a_old > 0.004 else None
    last = new == len(times) - 1 and pos > ends[new]
    ir = noir.aperture(a_old if Lo else 0.0, a_new, last)
    if ir < 0.999:  # iris centrado en la línea que manda en ese instante
        hole = _hole(Ln if a_new >= a_old or Lo is None else Lo, ir)
        if not light:  # el iris oscurece alrededor mientras se cierra
            ring = QPainterPath()
            ring.addRect(QRectF(-w, -h, 3 * w, 3 * h))  # cubre la ventana aunque el texto vaya desplazado
            ring.addPath(hole)
            p.fillPath(ring, QColor(0, 0, 0, round(170 * (1 - ir))))
        p.setClipPath(hole)
    solo = dk[3]
    if Lo:
        _words(p, st, Lo, pos, dpr, a_old, 99.0, solo)
    if a_new > 0.004:
        _words(p, st, Ln, pos, dpr, a_new, pos - t_in, solo)
    p.setClipping(False)
    if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
        _warm(st, _line(win, st, idx[new + 1], ends[new + 1], w, h, c1, c2, dpr), dpr)
    if s:
        p.restore()
    p.setOpacity(1.0)

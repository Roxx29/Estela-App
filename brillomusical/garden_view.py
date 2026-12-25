"""Jardín (pintura): cielo, colinas y hierba horneados; tallos, flores (sprites por fases) y letra encima.

Orden: fondo → flores del drop (márgenes) → tallos y flores → hierba delantera → letra → pétalos, polen, luciérnagas.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from . import color, effects, garden, kinetic, lyrics, vistas

WHITE = (255, 255, 255)
NIGHT = (14, 14, 38)
LEAF = (52, 122, 82)
STEM = (74, 146, 92)
POLLEN = (255, 224, 130)
PHASES = 8
SPRITE_R = 64  # radio lógico de los sprites de flor; se reducen al pintar
FLY = (222, 255, 150)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _petal_path(length, width):
    """Pétalo hacia arriba desde (0, 0)."""
    path = QPainterPath(QPointF(0, 0))
    path.cubicTo(-width, -0.25 * length, -width, -1.02 * length, -0.12 * width, -length)
    path.quadTo(0, -0.9 * length, 0.12 * width, -length)
    path.cubicTo(width, -1.02 * length, width, -0.25 * length, 0, 0)
    return path


def _flower(rgb, phase, dpr):
    """Fase 0 (capullo) .. PHASES-1 (abierta)."""
    o = phase / (PHASES - 1)
    r = SPRITE_R
    pm, q = _pixmap(2.3 * r, 2.3 * r, dpr)
    q.translate(1.15 * r, 1.15 * r)
    spread = math.radians(22 + (180 - 22) * o ** 1.2)  # de capullo apuntando arriba a corola completa
    layers = ((8, 1.0, 0.36, color.mix(rgb, NIGHT, 0.22), color.mix(rgb, WHITE, 0.15), 0.5),
              (6, 0.72, 0.31, color.mix(rgb, WHITE, 0.12), color.mix(rgb, WHITE, 0.62), 0.0))
    for n, ln, wd, deep, tip, shift in layers:
        length = r * ln * (0.55 + 0.45 * o)
        g = QLinearGradient(0, 0, 0, -length)
        g.setColorAt(0, QColor(*deep))
        g.setColorAt(1, QColor(*tip))
        q.setBrush(g)
        # de fuera hacia arriba: los pétalos centrales quedan delante
        angles = [-spread + 2 * spread * (k + shift) / n for k in range(n)]
        for a in sorted(angles, key=lambda a: -abs(a)):
            q.save()
            q.rotate(math.degrees(a))
            q.setPen(QPen(QColor(*color.mix(rgb, NIGHT, 0.45), 150), 1.6))
            q.drawPath(_petal_path(length, r * wd * (0.7 + 0.3 * o)))
            q.restore()
        q.setPen(Qt.NoPen)
    if o < 0.6:  # sépalos del capullo
        q.setBrush(QColor(*LEAF))
        for a in (-48, 0, 48):
            q.save()
            q.rotate(a)
            q.drawPath(_petal_path(r * 0.45 * (1 - o), r * 0.16))
            q.restore()
    if o > 0.35:
        c = r * 0.23 * min(1.0, (o - 0.35) / 0.5)
        g = QRadialGradient(-c * 0.3, -c * 0.3, c * 1.5)
        g.setColorAt(0, QColor(255, 244, 180))
        g.setColorAt(1, QColor(226, 142, 40))
        q.setBrush(g)
        q.drawEllipse(QPointF(0, 0), c, c)
        q.setBrush(QColor(255, 250, 215))
        for k in range(10):
            a = k * 2.4
            d = c * (0.35 + 0.085 * k)
            q.drawEllipse(QPointF(d * math.cos(a), d * math.sin(a)), c * 0.11, c * 0.11)
    q.end()
    return pm


def _leaf(side, dpr):
    pm, q = _pixmap(64, 64, dpr)
    q.translate(32, 32)
    q.rotate(58 * side)
    g = QLinearGradient(-9, 0, 9, 0)
    g.setColorAt(0, QColor(*color.mix(LEAF, NIGHT, 0.25)))
    g.setColorAt(1, QColor(*color.mix(LEAF, (170, 230, 140), 0.35)))
    q.setBrush(g)
    q.drawPath(_petal_path(30, 14))
    q.setPen(QPen(QColor(*color.mix(LEAF, NIGHT, 0.45)), 1.2))
    q.drawLine(QPointF(0, -2), QPointF(0, -24))
    q.end()
    return pm


def _dot(rgb, radius, dpr):
    pm, q = _pixmap(2 * radius, 2 * radius, dpr)
    g = QRadialGradient(radius, radius, radius)
    g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.5), 255))
    g.setColorAt(0.28, QColor(*rgb, 200))
    g.setColorAt(0.45, QColor(*rgb, 60))
    g.setColorAt(1, QColor(*rgb, 0))
    q.fillRect(QRectF(0, 0, 2 * radius, 2 * radius), g)
    q.end()
    return pm


def _sprites(st, c1, c2, dpr):
    key = (c1, c2, dpr)
    if st.get("sp_key") != key:
        st["sp_key"] = key
        petals = []
        for rgb in (c1, c2):
            turns = []
            for t in range(8):
                pm, q = _pixmap(28, 28, dpr)
                q.translate(14, 14)
                q.rotate(45 * t)
                q.setBrush(QColor(*color.mix(rgb, WHITE, 0.25)))
                q.translate(0, 9)
                q.drawPath(_petal_path(18, 9))
                q.end()
                turns.append(pm)
            petals.append(turns)
        st["sp"] = {"flower": [[_flower(rgb, k, dpr) for k in range(PHASES)] for rgb in (c1, c2)],
                    "petal": petals, "leaf": (_leaf(-1, dpr), _leaf(1, dpr)),
                    "scaled": {}, "pollen": _dot(POLLEN, 8, dpr), "fly": _dot(FLY, 14, dpr)}
    return st["sp"]


# --- fondo ---

def _blades(q, rnd, w, base, height, count, rgb, jitter):
    q.setBrush(QColor(*rgb))
    for i in range(count):
        x = w * (i + rnd.random()) / count
        hh = height * (0.35 + 0.65 * rnd.random() ** 1.5)
        lean = rnd.uniform(-0.45, 0.45) * hh
        b = base + rnd.uniform(-jitter, jitter)
        wd = 2.0 + 0.05 * hh
        path = QPainterPath(QPointF(x - wd, b))
        path.quadTo(x - wd * 0.3 + lean * 0.2, b - hh * 0.65, x + lean, b - hh)
        path.quadTo(x + wd * 0.5 + lean * 0.3, b - hh * 0.55, x + wd, b)
        q.drawPath(path)


def _scene(w, h, avail, c1, c2, light, dpr):
    """(fondo completo, franja de hierba delantera, su y) horneados."""
    pm, q = _pixmap(w, h, dpr)
    horizon = color.mix(color.mix((150, 82, 112), c1, 0.45), NIGHT, 0.12)
    sky = QLinearGradient(0, 0, 0, 0.80 * h)
    sky.setColorAt(0, QColor(10, 12, 34))
    sky.setColorAt(0.45, QColor(*color.mix((34, 26, 66), c2, 0.10)))
    sky.setColorAt(0.78, QColor(*color.mix((74, 44, 92), c1, 0.20)))
    sky.setColorAt(1, QColor(*horizon))
    q.fillRect(QRectF(0, 0, w, h), sky)
    rnd = random.Random(21)
    for _ in range(60 if light else 150):
        y = rnd.random() ** 1.6 * 0.5 * h
        q.setBrush(QColor(236, 236, 255, round(rnd.randint(50, 210) * (1 - y / (0.62 * h)))))
        r = 0.6 if rnd.random() < 0.92 else 1.3
        q.drawEllipse(QPointF(rnd.uniform(0, w), y), r, r)
    # luna creciente con halo
    mx, my, mr = 0.865 * avail, 0.15 * h, 0.055 * h
    halo = QRadialGradient(mx, my, mr * 5)
    halo.setColorAt(0, QColor(255, 232, 200, 90))
    halo.setColorAt(0.25, QColor(*color.mix(c1, WHITE, 0.3), 42))
    halo.setColorAt(1, QColor(*c1, 0))
    q.fillRect(QRectF(mx - 5 * mr, my - 5 * mr, 10 * mr, 10 * mr), halo)
    disc = QPainterPath()
    disc.addEllipse(QPointF(mx, my), mr, mr)
    bite = QPainterPath()
    bite.addEllipse(QPointF(mx - 0.55 * mr, my - 0.28 * mr), 0.92 * mr, 0.92 * mr)
    q.setBrush(QColor(255, 240, 208))
    q.drawPath(disc.subtracted(bite))
    # colinas y arboledas en dos planos
    for k, (top, amp, f) in enumerate(((0.69, 0.10, 0.42), (0.765, 0.07, 0.68))):
        rgb = color.mix(horizon, (8, 14, 30), f)
        q.setBrush(QColor(*rgb))
        path = QPainterPath(QPointF(0, h))
        ys = []
        for i in range(121):
            x = i / 120
            y = h * (top - amp * effects.noise(x * (5 + 2 * k) + 17 * k))
            ys.append(y)
            path.lineTo(x * w, y)
        path.lineTo(w, h)
        q.drawPath(path)
        for _ in range(9 + 5 * k):  # copas redondas, sobre todo hacia los lados
            x = rnd.choice((rnd.uniform(0, 0.24), rnd.uniform(0.76, 1.0)))
            y = ys[round(x * 120)]
            r = h * rnd.uniform(0.018, 0.038)
            for dx, dy, s in ((0, -0.9, 1.0), (-0.8, -0.2, 0.75), (0.8, -0.25, 0.7)):
                q.drawEllipse(QPointF(x * w + dx * r, y + dy * r), r * s, r * s)
    # valla del jardín
    fence = QColor(*color.mix(horizon, (10, 12, 28), 0.55))
    q.setBrush(fence)
    y = 0.775 * h
    for i in range(int(w / 26) + 1):
        x = i * 26.0
        ph = h * 0.055
        q.drawRoundedRect(QRectF(x, y - ph, 7, ph + 0.05 * h), 3.5, 3.5)
    for dy in (0.040, 0.015):
        q.drawRect(QRectF(0, y - dy * h, w, 3.5))
    # césped: capas cada vez más oscuras y altas
    for i, (base, height, rgb) in enumerate(((0.80, 0.045, (32, 66, 66)), (0.84, 0.06, (24, 58, 50)),
                                            (0.885, 0.07, (17, 44, 38)))):
        rgb = color.mix(rgb, horizon, 0.10 - 0.04 * i)
        q.setBrush(QColor(*rgb))
        ground = QPainterPath(QPointF(0, h))  # lomas suaves, no franjas rectas
        for k in range(81):
            ground.lineTo(w * k / 80, h * (base - 0.022 * effects.noise(k * 0.11 + 31 * i) + 0.008))
        ground.lineTo(w, h)
        q.drawPath(ground)
        _blades(q, rnd, w, base * h, height * h, int(w / (16 if light else 9)), rgb, 0.006 * h)
        for _ in range(int(w / 70)):  # florecillas quietas entre la hierba
            x, fy = rnd.uniform(0, w), base * h + rnd.uniform(-0.6, 0.3) * height * h
            q.setBrush(QColor(*color.mix(rnd.choice((c1, c2, WHITE)), rgb, 0.35), 210))
            for a in range(5):
                q.drawEllipse(QPointF(x + 2.6 * math.cos(a * 1.257), fy + 2.6 * math.sin(a * 1.257)), 1.8, 1.8)
            q.setBrush(QColor(236, 196, 100))
            q.drawEllipse(QPointF(x, fy), 1.4, 1.4)
    shade = QLinearGradient(0, 0.86 * h, 0, h)
    shade.setColorAt(0, QColor(5, 8, 16, 0))
    shade.setColorAt(1, QColor(5, 8, 16, 220))
    q.fillRect(QRectF(0, 0.86 * h, w, 0.14 * h), shade)
    q.end()
    fy = round(0.80 * h)
    front, q = _pixmap(w, h - fy, dpr)
    _blades(q, rnd, w, h - fy - 0.075 * h, 0.065 * h, int(w / (26 if light else 15)), (13, 34, 32), 0.012 * h)
    g = QLinearGradient(0, h - fy - 0.085 * h, 0, h - fy)
    g.setColorAt(0, QColor(13, 34, 32))
    g.setColorAt(1, QColor(5, 10, 16))
    q.fillRect(QRectF(0, h - fy - 0.078 * h, w, 0.078 * h), g)
    q.end()
    return pm, front, fy


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = st[key] = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
    return f


def _word_pm(st, text, px, rgb, dpr):
    """Palabra con sombra suave y borde oscuro (se lee sobre tallos y cielo), en caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        pad = round(px * 0.14)
        pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
        path = QPainterPath()
        path.addText(QPointF(pad, pad + fm.ascent()), font, text)
        q.setBrush(Qt.NoBrush)
        for width, alpha in ((0.22, 45), (0.13, 75), (0.065, 190)):
            q.setPen(QPen(QColor(10, 8, 28, alpha), px * width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            q.drawPath(path)
        q.fillPath(path, QColor(*rgb))
        q.end()
        if len(cache) > 80:
            cache.clear()
        cache[key] = pm
    return pm


def _line(win, st, idx, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: imágenes, sitios y tiempos."""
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
    v2 = agent == "v2"
    tint = color.mix(WHITE, c2, 0.38) if v2 else color.mix((255, 246, 232), c1, 0.10)
    hot = color.mix((255, 233, 150), c2 if v2 else c1, 0.12)  # la que suena: dorada
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    px = garden.SIZE * h
    while True:  # 2 filas; si no caben, letra más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(t) * (0.72 if b else 1.0) for t, b in zip(words, bgs)]
        space = 0.36 * px
        rows = kinetic.wrap(widths, space, 0.78 * avail)
        widest = max(widths, default=0)
        if (len(rows) <= 2 and widest <= 0.78 * avail) or (px <= garden.SIZE_MIN * h and len(rows) <= 3):
            break
        if px <= garden.SIZE_MIN * h * 0.6:
            break
        px *= 0.9
    fit = min(1.0, 0.78 * avail / widest) if widest else 1.0  # una palabra enorme se encoge
    scale = [(0.72 if b else 1.0) * fit for b in bgs]
    if fit < 1:
        widths = [x * fit for x in widths]
        rows = kinetic.wrap(widths, space, 0.78 * avail)
    lh = 2.5 * px  # cabe la flor entre fila y fila
    boxes = [None] * len(words)  # (cx, cy, ancho) de cada palabra
    low = [False] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        cy = garden.BASE * h - (len(rows) - 1 - r) * lh - 0.55 * px
        for i in row:
            boxes[i] = (x + widths[i] / 2, cy, widths[i])
            low[i] = r == len(rows) - 1
            x += widths[i] + space
    n = min(len(words), len(times))
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {
        "idx": idx, "start": start, "px": px, "boxes": boxes[:n], "low": low, "times": times, "ends": ends, "scale": scale, "bgs": bgs,
        "pms": [_word_pm(st, t, px, tint, dpr) for t in words], "hot": [_word_pm(st, t, px, hot, dpr) for t in words],
        "glow": c2 if v2 else c1, "tone": [(i + (1 if v2 else 0) + idx) % 2 for i in range(n)]}
    return out


def _sprite_flower(p, sp, tone, cx, cy, radius, opening, alpha=1.0):
    if radius < 1 or alpha <= 0.01:
        return
    phase = min(PHASES - 1, round(opening * (PHASES - 1)))
    p.setOpacity(min(1.0, alpha))
    _stamp(p, sp, sp["flower"][tone][phase], (tone, phase), cx, cy, 2.3 * radius)


def _stamp(p, sp, src, name, cx, cy, size):
    """Pinta `src` a `size` px desde una copia ya reducida (tamaños de 2 en 2): mucho más barato que escalar."""
    size = max(2, 2 * round(size / 2))
    cache = sp["scaled"]
    pm = cache.get((name, size))
    if pm is None:
        if len(cache) > 500:
            cache.clear()
        dpr = src.devicePixelRatio()
        pm = cache[name, size] = src.scaled(round(size * dpr), round(size * dpr), Qt.IgnoreAspectRatio,
                                            Qt.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
    p.drawPixmap(QPointF(cx - size / 2, cy - size / 2), pm)


def _stem(p, sp, h, x0, x1, y1, grown, bend, px, leaves, alpha):
    """Tallo curvo desde el suelo hasta (x1, y1), crecido `grown`; devuelve su punta."""
    y0 = garden.SOIL * h
    cx, cy = x0 + bend, (y0 + y1) / 2

    def at(t):
        u = 1 - t
        return u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1

    pts = [QPointF(*at(grown * k / 10)) for k in range(11)]
    p.setOpacity(alpha)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(*STEM), max(2.0, px * 0.05), Qt.SolidLine, Qt.RoundCap))
    p.drawPolyline(pts)
    for k in range(leaves):
        t = (0.26, 0.52, 0.72)[k]
        g = min(1.0, max(0.0, (grown - t) / 0.2))
        if g > 0:
            lx, ly = at(t)
            _stamp(p, sp, sp["leaf"][k % 2], ("leaf", k % 2), lx, ly, px * (1.15 - 0.2 * k) * g)  # nace del tallo
    return at(grown)


def _plants(win, p, sp, now, h, L, pos, gone, light):
    """Tallos y flores de una línea; `gone` = segundos desde que se fue (None si es la actual).

    Devuelve [(centro de flor o None, desplazamiento de la palabra)] por palabra.
    """
    px = L["px"]
    out = []
    for i, (cx, cy, ww) in enumerate(L["boxes"]):
        tw = pos - L["times"][i]
        seed = L["idx"] * 17 + i
        sway = garden.sway(now, now - win.beat_t, seed * 1.7) * px * 0.12
        if gone is not None:
            tw = max(tw, 0.0)  # la que no llegó a sonar no brota al irse
            tw = -1.0 if pos - gone < L["times"][i] else tw
        fx = cx + min(ww * 0.3, px * 0.5) * math.sin(seed * 2.4)
        # ≥24 px bajo la letra; las de la fila de arriba, más pequeñas para caber entre filas
        fy = cy + px * (1.70 + 0.06 * math.sin(seed * 5.1) if L["low"][i] else 1.33)
        radius = px * (0.44 if L["low"][i] else 0.22) * L["scale"][i] ** 0.5
        base = fx + px * 0.45 * math.sin(seed * 3.3)
        bend = px * 0.5 * math.sin(seed * 1.3) + sway
        alpha = 1.0 if L["low"][i] else 0.45  # los tallos de arriba pasan por detrás de la fila de abajo
        if tw < 0:
            if gone is None:  # brote esperando
                _stem(p, sp, h, base, base + sway * 0.3, garden.SOIL * h - px * 0.55, 1.0, sway * 0.2, px * 0.7, 2, 0.75)
            out.append((None, sway * 0.25))
            continue
        grown = garden.stem(tw)
        if gone is not None:
            grown *= 1 - (min(1.0, gone / garden.LEAVE)) ** 1.5  # el tallo vuelve a la tierra
        tip = _stem(p, sp, h, base, fx + sway, fy, grown, bend, px, 1 if light else 3, alpha) if grown > 0.01 else None
        opening, size = garden.bloom(tw, L["ends"][i] - L["times"][i])
        if gone is None and tip:
            _sprite_flower(p, sp, L["tone"][i], tip[0], tip[1], radius * size, opening)
        elif gone is not None and gone < 0.12 and size > 0:
            _sprite_flower(p, sp, L["tone"][i], fx + sway, fy, radius * size, opening, 1 - gone / 0.12)
        out.append(((fx + sway, fy, tw, size), sway * 0.25))
    return out


def _words(win, p, L, plants, pos, gone, light):
    px = L["px"]
    for i, ((cx, cy, _), (_, sx)) in enumerate(zip(L["boxes"], plants)):
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        dy, a, k = garden.word(tw, dur)
        cur = gone is None and 0 <= tw < dur and not L["bgs"][i]
        if gone is not None:  # se va con el viento, rápido para no pisar a la nueva
            t = min(1.0, gone / 0.12)
            dy, a, sx = -0.7 * t, min(a, garden.SUNG) * (1 - t) ** 2, sx + px * 0.8 * t
        elif L["bgs"][i]:
            a *= 0.85
        elif tw < 0:  # la línea nueva espera a que la vieja se aparte
            a *= min(1.0, max(0.0, (pos - L["start"] - 0.08) / 0.2))
        if a <= 0.01:
            continue
        pm = (L["hot"] if cur else L["pms"])[i]
        s = L["scale"][i] * k
        dpr = pm.devicePixelRatio()
        w, hh = pm.width() / dpr * s, pm.height() / dpr * s
        rect = QRectF(cx + sx - w / 2, cy + dy * px - hh / 2, w, hh)
        if cur and not light:
            p.setOpacity(1.0)
            win.finish.draw_bloom(p, pm, rect, L["glow"], min(1.0, tw / 0.15), 1.1)
        p.setOpacity(min(1.0, a))
        p.drawPixmap(rect, pm, QRectF(pm.rect()))


def _air(p, sp, L, plants, pos, gone, light):
    """Polen de la que suena y pétalos al viento de la línea que se va."""
    px = L["px"]
    for i, (flower, _) in enumerate(plants):
        if flower is None:
            continue
        fx, fy, tw, size = flower
        if gone is None:
            if tw >= L["ends"][i] - L["times"][i] + 0.2 or L["bgs"][i]:
                continue
            r = px * 0.45
            for k in range(5 if light else 12):
                m = garden.pollen(tw, k)
                if m:
                    vistas.blit(p, sp["pollen"], fx + m[0] * r, fy + m[1] * r, 0.85 + 0.2 * (k % 4), m[2])
        elif size > 0:
            for k in range(3 if light else 7):
                m = garden.petal(gone, k, L["idx"] * 17 + i)
                if m:
                    vistas.blit(p, sp["petal"][L["tone"][i]][int(m[2] * 8) % 8], fx + m[0] * px / 75,
                                fy + m[1] * px / 75, px / 70, m[3])


def _drop(win, p, sp, st, now, avail, h, light):
    age = now - win.drop_t
    if not 0 <= age < garden.DROP_LIFE:
        return
    n = 16 if light else 32
    if len(st.get("margin", ())) != n:
        st["margin"] = garden.margin_flowers(n)
    for i, (x, y, size, delay, tone) in enumerate(st["margin"]):
        m = garden.drop_bloom(age, delay)
        if not m:
            continue
        opening, grow, alpha = m
        r = h * 0.042 * size
        fx = x * avail + garden.sway(now, now - win.beat_t, i) * r * 0.25
        fy = y * h
        p.setOpacity(alpha)
        p.setPen(QPen(QColor(*STEM), 2.5, Qt.SolidLine, Qt.RoundCap))
        side = 1 if i % 4 < 2 else -1
        rx, ry = x * avail - side * r * 0.9, 0.89 * h
        top = ry + min(1.0, max(0.0, grow)) * (fy - ry)  # el tallo crece desde la hierba
        bx = rx + side * r * (1.3 + 0.5 * (i % 3))  # punto de control: tallo curvo

        def at(t):
            u = 1 - t
            return QPointF(u * u * rx + 2 * u * t * bx + t * t * fx, u * u * ry + 2 * u * t * (ry + top) / 2 + t * t * top)

        p.drawPolyline([at(k / 8) for k in range(9)])
        for k, t in enumerate((0.3, 0.55, 0.75)[:2 + i % 2]):
            leaf = at(t)
            _stamp(p, sp, sp["leaf"][k % 2], ("leaf", k % 2), leaf.x(), leaf.y(), r * 1.5 * min(1.0, max(0.0, grow)))
        _sprite_flower(p, sp, tone, fx, top, r * grow, opening, alpha)


def _fireflies(p, sp, now, avail, h, light):
    for i in range(6 if light else 18):
        a, b = 2.399 * i, 0.618 * i % 1.0
        x = ((0.137 + 0.381 * i) % 1.0) * avail + 34 * math.sin(0.23 * now + a) + 12 * math.sin(0.71 * now + 2 * a)
        y = h * (0.56 + 0.30 * b) + 22 * math.sin(0.31 * now + 3 * a)
        glow = 0.5 + 0.5 * math.sin((0.9 + b) * now + a)
        vistas.blit(p, sp["fly"], x, y, 0.55 + 0.35 * b, 0.15 + 0.85 * glow ** 2)


def paint(win, p, now, w, h):
    st = vistas.state(win, "garden")
    light = win.quality.light
    c1, c2 = garden.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, w - win.reserved, c1, c2, light, dpr)
    bg, front, front_y = st["scene"]
    p.drawPixmap(0, 0, bg)
    sp = _sprites(st, c1, c2, dpr)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    avail = w - win.reserved
    message = color.legible(c1, NIGHT)

    def finish():
        p.setOpacity(1.0)
        p.drawPixmap(0, front_y, front)
        _fireflies(p, sp, now, avail, h, light)
        p.setOpacity(1.0)

    if vistas.status(win, p, message):
        finish()
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        finish()
        return win._message(p, "♪", rgb=message)
    lines = []  # (línea, posición, segundos desde que se fue)
    if idx > 0:
        gone = pos - win.lines[idx][0]
        if gone < garden.LEAVE and lyrics.words(win.lines[idx - 1][1]):
            lines.append((_line(win, st, idx - 1, w, h, c1, c2, dpr), pos, gone))
    if lyrics.words(win.lines[idx][1]):
        lines.append((_line(win, st, idx, w, h, c1, c2, dpr), pos, None))
    _drop(win, p, sp, st, now, avail, h, light)
    drawn = [(L, _plants(win, p, sp, now, h, L, at, gone, light), at, gone) for L, at, gone in lines]
    p.setPen(Qt.NoPen)
    p.setOpacity(1.0)
    p.drawPixmap(0, front_y, front)
    for L, plants, at, gone in drawn:
        _words(win, p, L, plants, at, gone, light)
    for L, plants, at, gone in drawn:
        _air(p, sp, L, plants, at, gone, light)
    _fireflies(p, sp, now, avail, h, light)
    p.setOpacity(1.0)

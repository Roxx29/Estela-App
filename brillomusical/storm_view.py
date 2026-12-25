"""Tormenta (pintura): nubes en capas y horizonte horneados, rayo horneado con halo por palabra y lluvia en tesela.

Orden: cielo (horneado) → nubes que derivan → brillo del golpe → rayos → lluvia lejana → letra y arco → lluvia cercana.
"""
import random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import color, effects, kinetic, lyrics, storm, vistas

WHITE = (255, 255, 255)
HOT = (255, 253, 244)  # incandescente
NIGHT = (7, 9, 18)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _glow_pm(rgb, rx, ry, alpha, dpr):
    """Mancha de luz elíptica."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    g = QRadialGradient(0, 0, 1)
    for at, a in ((0, 1.0), (0.3, 0.5), (0.65, 0.14), (1, 0.0)):
        g.setColorAt(at, QColor(*rgb, round(alpha * a)))
    q.translate(rx, ry)
    q.scale(rx, ry)
    q.fillRect(QRectF(-1, -1, 2, 2), g)
    q.end()
    return pm


# --- escenario ---

def _cloud_image(seed, cells, cover, body, belly, lit_rgb, soft_top=False):
    """(nubes, sus panzas iluminadas) a baja resolución; se amplían suavizadas."""
    cols, rows = 256, 96
    d = storm.clouds(seed, cols, rows, cells)
    for r, row in enumerate(d):
        fade = min(1.0, (rows - 1 - r) / (rows * 0.45))  # se deshacen hacia abajo
        if soft_top:  # banco que no arranca en el borde de la pantalla
            fade *= min(1.0, r / (rows * 0.4))
        for c, v in enumerate(row):
            a = max(0.0, min(1.0, (v - cover + 0.22 * (1 - r / rows)) / 0.17))
            row[c] = a * a * (3 - 2 * a) * fade
    base, lit = bytearray(cols * rows * 4), bytearray(cols * rows * 4)
    k = 0
    for r in range(rows):
        below = d[min(rows - 1, r + 7)]
        for c in range(cols):
            a = d[r][c]
            if a > 0:
                edge = max(0.0, min(1.0, (a - below[c]) * 1.6))  # panza: debajo hay menos nube
                rgb = color.mix(body, belly, edge)
                base[k:k + 4] = bytes((round(rgb[2] * a), round(rgb[1] * a), round(rgb[0] * a), round(255 * a)))
                b = a * (0.25 + 0.75 * edge)
                lit[k:k + 4] = bytes((round(lit_rgb[2] * b), round(lit_rgb[1] * b), round(lit_rgb[0] * b),
                                      round(255 * b)))
            k += 4
    return [QImage(bytes(x), cols, rows, QImage.Format_ARGB32_Premultiplied).copy() for x in (base, lit)]


def _cloud_layer(img, w, h, dpr):
    pm, q = _pixmap(w, h, dpr)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    # tres copias: al suavizar, los bordes de la del centro casan entre sí
    for k in (-1, 0, 1):
        q.drawImage(QRectF(k * w, 0, w, h), img)
    q.end()
    return pm


def _rain_tile(rgb, n, length, width, alpha, dpr, seed):
    size = 256
    pm, q = _pixmap(size, size, dpr)
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, ln = rnd.uniform(0, size), rnd.uniform(0, size), length * rnd.uniform(0.6, 1.3)
        q.setPen(QPen(QColor(*rgb, rnd.randint(alpha // 2, alpha)), width, Qt.SolidLine, Qt.RoundCap))
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                q.drawLine(QPointF(x + dx, y + dy), QPointF(x + dx - 0.18 * ln, y + dy + ln))
    q.end()
    return pm


def _scene(win, w, h, c1, light, dpr):
    y0 = storm.HORIZON * h
    s = {}
    bg, q = _pixmap(w, h, dpr)
    sky = QLinearGradient(0, 0, 0, y0)
    sky.setColorAt(0, QColor(*NIGHT))
    sky.setColorAt(0.55, QColor(*color.mix(NIGHT, c1, 0.13)))
    sky.setColorAt(1, QColor(*color.mix(NIGHT, c1, 0.44)))
    q.fillRect(QRectF(0, 0, w, y0 + 2), sky)
    ch = 0.56 * h
    lit_rgb = color.mix(c1, WHITE, 0.55)
    far, _ = _cloud_image(5, 5, 0.50, color.mix(NIGHT, c1, 0.20), color.mix(NIGHT, c1, 0.42), lit_rgb, True)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    q.drawImage(QRectF(0, 0.16 * h, w, ch), far)  # banco lejano, bajo y tenue
    near, lit = _cloud_image(23, 4, 0.45, color.mix((3, 4, 10), c1, 0.07), color.mix(NIGHT, c1, 0.34), lit_rgb)
    s["near"] = _cloud_layer(near, w, ch, dpr)
    s["lit"] = _cloud_layer(lit, w, ch, dpr)
    # claridad del horizonte y cortinas de agua a lo lejos
    q.drawPixmap(QPointF(0.62 * w - 0.45 * w, y0 - 0.2 * h),
                 _glow_pm(color.mix(c1, WHITE, 0.25), 0.45 * w, 0.2 * h, 150, dpr))
    rnd = random.Random(7)
    for _ in range(5):
        x, ww = rnd.uniform(0, w), rnd.uniform(0.04, 0.11) * w
        g = QLinearGradient(0, 0.4 * h, 0, y0)
        g.setColorAt(0, QColor(*c1, 0))
        g.setColorAt(1, QColor(*color.mix(NIGHT, c1, 0.3), 120))
        q.setBrush(g)
        q.drawPolygon(QPolygonF([QPointF(x + 0.06 * w, 0.4 * h), QPointF(x + 0.06 * w + ww, 0.4 * h),
                                 QPointF(x + ww, y0), QPointF(x, y0)]))
    for amp, off, seed, rgb in ((0.075, 0.0, 3, color.mix(NIGHT, c1, 0.17)), (0.045, 0.028, 41, (4, 5, 11))):
        path = QPainterPath(QPointF(0, h))
        for k in range(181):
            x = k / 180
            n = 0.8 * effects.noise(x * 5 + seed) + 0.2 * effects.noise(x * 23 + seed)
            path.lineTo(x * w, y0 + off * h - amp * h * n)
        path.lineTo(w, h)
        q.setBrush(QColor(*rgb))
        q.drawPath(path)
    # suelo mojado: reflejos del horizonte y unas luces lejanas
    wet = QLinearGradient(0, y0 + 0.02 * h, 0, h)
    wet.setColorAt(0, QColor(*c1, 0))
    wet.setColorAt(0.25, QColor(*c1, 46))
    wet.setColorAt(1, QColor(*c1, 10))
    q.fillRect(QRectF(0, y0 + 0.02 * h, w, h - y0), wet)
    for _ in range(60 if light else 120):
        t = rnd.random() ** 1.3
        y = y0 + 0.035 * h + t * (h - y0 - 0.035 * h)
        ln = (0.008 + 0.06 * t) * w * (0.4 + rnd.random())
        q.setBrush(QColor(*color.mix(c1, WHITE, 0.25), rnd.randint(16, 60)))
        q.drawRoundedRect(QRectF(rnd.gauss(0.62, 0.2) * w, y, ln, 1.0 + t), 1, 1)
    for _ in range(26):  # luces lejanas y su estela en el suelo mojado
        x, y = rnd.uniform(0.04, 0.96) * w, y0 + rnd.uniform(-0.004, 0.022) * h
        warm = (255, 205, 130) if rnd.random() < 0.75 else color.mix(c1, WHITE, 0.6)
        q.setBrush(QColor(*warm, rnd.randint(140, 235)))
        q.drawEllipse(QPointF(x, y), 1.4, 1.4)
        ty, alpha = y + 0.012 * h, 120
        for _ in range(rnd.randint(3, 8)):
            ln = rnd.uniform(3, 11)
            q.setBrush(QColor(*warm, alpha))
            q.drawRoundedRect(QRectF(x - ln / 2 + rnd.uniform(-2, 2), ty, ln, 1.4), 0.7, 0.7)
            ty += rnd.uniform(0.008, 0.016) * h
            alpha = round(alpha * 0.8)
    if light:  # nubes quietas, dentro del fondo
        q.drawPixmap(0, 0, s["near"])
    q.end()
    s["bg"] = bg
    s["mirror"] = _mirror(color.mix(c1, WHITE, 0.6), 0.14 * w, h - y0, dpr)
    s["flare"] = _glow_pm(lit_rgb, 0.14 * w, 0.14 * h, 170, dpr)
    s["impact"] = _glow_pm(color.mix(c1, WHITE, 0.4), 0.09 * w, 0.075 * h, 190, dpr)
    if not light:
        drop = color.mix(c1, WHITE, 0.6)
        s["rain"] = [_rain_tile(drop, 46, 14, 1.0, 62, dpr, 1), _rain_tile(drop, 11, 34, 1.5, 92, dpr, 2)]
    return s


def _mirror(rgb, width, height, dpr):
    """Reflejo de un rayo en el suelo mojado: columna de trazos quebrados."""
    pm, q = _pixmap(width, height, dpr)
    rnd = random.Random(19)
    y = 0.12 * height
    while y < height:
        t = y / height
        ln = width * (0.08 + 0.5 * t) * rnd.uniform(0.3, 1.0)
        x = width / 2 - ln / 2 + rnd.uniform(-0.12, 0.12) * width
        q.setBrush(QColor(*rgb, round(190 * (1 - 0.7 * t))))
        q.drawRoundedRect(QRectF(x, y, ln, 1.4 + 1.6 * t), 1, 1)
        y += rnd.uniform(3, 7)
    q.end()
    return pm


def _drizzle(p, now, w, h, c1):
    """Ligera: 80 gotas sueltas en lugar de las teselas."""
    lines = []
    for i in range(80):
        x = (i * 0.618034 % 1) * w * 1.1
        y = (i * 0.754877 * h + now * (560 + 40 * (i % 7))) % (h + 30) - 30
        x -= 0.18 * y
        lines.append(QLineF(x, y, x - 3.2, y + 18))
    p.setOpacity(1.0)
    p.setPen(QPen(QColor(*color.mix(c1, WHITE, 0.6), 105), 1.2))
    p.drawLines(lines)
    p.setPen(Qt.NoPen)


def _rain(p, st, now, w, h, k):
    tile = st["scene"]["rain"][k]
    speed = (520, 1050)[k]
    y = (now * speed) % 256
    p.setOpacity(1.0)
    p.drawTiledPixmap(QRectF(0, 0, w, h), tile, QPointF((0.18 * y) % 256, (-y) % 256))


def _splashes(p, now, w, h, c1):
    """Gotas que chapotean en el suelo: cada una con su ciclo, sale del reloj."""
    y0 = storm.HORIZON * h
    rgb = color.mix(c1, WHITE, 0.6)
    p.setOpacity(1.0)
    p.setBrush(Qt.NoBrush)
    for i in range(16):
        cycle = now * (1.7 + 0.13 * (i % 5)) + i * 0.618
        n, t = int(cycle), cycle % 1
        x = ((n * 0.7548 + i * 0.2) % 1) * w
        y = y0 + (0.05 + 0.15 * ((n * 0.5698 + i * 0.37) % 1)) * h
        r = 2 + 11 * t
        p.setPen(QPen(QColor(*rgb, round(130 * (1 - t))), 1))
        p.drawEllipse(QPointF(x, y), r, r * 0.25)
    p.setPen(Qt.NoPen)


# --- rayos ---

def _bolt_pm(st, key, seed, a, b, rgb, width, light, dpr):
    """(imagen del rayo, esquina) horneado una vez; caché con tope."""
    cache = st.setdefault("bolts", {})
    out = cache.get(key)
    if out is None:
        paths = storm.bolt(seed, *a, *b)
        xs = [x for pts, _ in paths for x, _ in pts]
        ys = [y for pts, _ in paths for _, y in pts]
        pad = 6 * width
        x0, y0 = min(xs) - pad, min(ys) - pad
        pm, q = _pixmap(max(xs) - x0 + pad, max(ys) - y0 + pad, dpr)
        q.translate(-x0, -y0)
        q.setBrush(Qt.NoBrush)
        passes = [(1.0, HOT, 255)] if light else [(8.0, rgb, 24), (4.0, rgb, 58), (2.1, color.mix(rgb, WHITE, 0.4), 150),
                                                  (0.9, HOT, 255)]
        for mult, tint, alpha in passes:
            for pts, k in paths:
                q.setPen(QPen(QColor(*tint, round(alpha * min(1.0, 0.35 + k))), max(1.0, width * mult * k),
                              Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                q.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pts]))
        q.end()
        if len(cache) >= 16:
            del cache[next(iter(cache))]
        out = cache[key] = (pm, QPointF(x0, y0), a, b)
    return out


def _draw_bolt(p, st, baked, state, text, h):
    """El rayo, su nube y su reflejo; a la altura de la letra (`text`) el trazo baja a alfa 0,3."""
    pm, at, origin, end = baked
    frac, alpha = state
    dpr = pm.devicePixelRatio()
    flare = st["scene"]["flare"]
    vistas.blit(p, flare, origin[0], origin[1], 1.0, 0.8 * alpha)  # la nube de donde sale
    pw, ph = pm.width() / dpr, pm.height() / dpr
    x, y0, shown = round(at.x()), round(at.y()), ph * frac
    if text is None or x > text.right() or x + pw < text.left():
        p.setOpacity(alpha)
        p.drawPixmap(QRectF(x, y0, pw, shown), pm, QRectF(0, 0, pm.width(), shown * dpr))
    else:  # por franjas, con rampa suave: se atenúa el trazo, sin caja de bordes duros
        ramp = 0.1 * h
        for k in range(0, int(shown), 6):
            sh = min(6, shown - k)
            y = y0 + k + sh / 2
            away = max(text.top() - y, y - text.bottom(), 0)
            p.setOpacity(alpha * (0.3 + 0.7 * min(1.0, away / ramp)))
            p.drawPixmap(QRectF(x, y0 + k, pw, sh), pm, QRectF(0, k * dpr, pm.width(), sh * dpr))
    mirror = st["scene"]["mirror"]
    p.setOpacity(alpha * frac)
    p.drawPixmap(QPointF(end[0] - mirror.width() / dpr / 2, storm.HORIZON * h), mirror)


def _drop_bolts(win, st, p, now, w, h, c1, light, dpr, text):
    age = now - win.drop_t
    if not 0 <= age < storm.DROP_AT[-1] + storm.BOLT_LIFE:
        return
    avail = w - win.reserved
    seed = int(win.drop_t * 1000) % 100000
    for k, (at, x) in enumerate(zip(storm.DROP_AT, (0.17, 0.83, 0.55))):
        state = storm.bolt_state(age - at)
        if state:
            end = x * avail + (((seed + 37 * k) % 100) - 50) / 100 * 0.1 * avail, (storm.HORIZON - 0.03) * h
            baked = _bolt_pm(st, ("drop", seed, k), seed + k, (x * avail + (0.06 - 0.06 * k) * avail, 0.02 * h), end,
                             c1, max(1.6, h / 260), light, dpr)
            _draw_bolt(p, st, baked, state, text, h)


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setWeight(QFont.Bold)
        f.setPixelSize(max(8, round(px)))
        st[key] = f
    return f


def _word_pm(st, text, px, rgb, dpr):
    """Palabra con sombra para separarla de las nubes y los rayos; caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        pad = 6
        pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        base = QPointF(pad, pad + fm.ascent())
        off = max(1.0, px * 0.035)
        q.setPen(QColor(0, 0, 8, 65))
        for dx, dy in ((-off, 0), (off, 0), (0, -off), (0, 2 * off), (off, off), (-off, off)):
            q.drawText(base + QPointF(dx, dy), text)
        q.setPen(QColor(*rgb))
        q.drawText(base, text)
        q.end()
        if len(cache) > 72:
            cache.clear()
        cache[key] = pm
    return pm


def _strikes(win, st):
    """Palabras con rayo de toda la canción, una vez (así el tope de destellos vale también entre líneas)."""
    out = st.get("strikes")
    if out is None or st.get("strikes_of") is not win.lines:
        seq = []
        for idx in range(len(win.lines)):
            seq += [((idx, i), t) for i, t in enumerate(lyrics.word_times(win.lines, idx)) if not _is_bg(win, idx, i)]
        out = st["strikes"] = storm.strikes(seq)
        st["strikes_of"] = win.lines
    return out


def _is_bg(win, idx, i):
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    return bool(model and i < len(model["words"]) and model["words"][i][3])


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
    glow = c2 if agent == "v2" else c1
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    bgs = [_is_bg(win, idx, i) for i in range(len(words))]
    avail = w - win.reserved
    px = storm.SIZE * h
    while True:  # como mucho 2 filas; si no caben, letra más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * (0.72 if b else 1.0) for x, b in zip(words, bgs)]
        space = 0.27 * px
        rows = kinetic.wrap(widths, space, 0.86 * avail)
        widest = max(widths, default=0)
        if (len(rows) <= 2 and widest <= 0.86 * avail) or px <= storm.SIZE_MIN * h:
            break
        px = max(storm.SIZE_MIN * h, px * 0.9)
    fit = min(1.0, 0.9 * avail / widest) if widest else 1.0  # una palabra enorme se encoge
    widths = [x * fit for x in widths]
    rows = kinetic.wrap(widths, space, 0.9 * avail)
    lh = 1.2 * px
    y = storm.MIDDLE * h - lh * len(rows) / 2
    boxes, pms = [None] * len(words), [None] * len(words)
    for row in rows:
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            s = fit * (0.72 if bgs[i] else 1.0)
            pms[i] = [_word_pm(st, words[i], px, rgb, dpr)
                      for rgb in (color.mix((196, 204, 232), glow, 0.3), glow, HOT)]
            pw, ph = pms[i][0].width() / dpr * s, pms[i][0].height() / dpr * s
            boxes[i] = QRectF(x + widths[i] / 2 - pw / 2, y + lh - ph - (0.04 * px if bgs[i] else 0), pw, ph)
            x += widths[i] + space
        y += lh
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"idx": idx, "px": px, "pms": pms, "boxes": boxes, "times": times, "ends": ends, "bgs": bgs,
                     "glow": glow, "start": start}
    area = QRectF()
    for box in boxes:
        if box is not None:
            area = area.united(box)
    out["area"] = area.toAlignedRect()
    return out


def _bolts(win, st, p, pos, now, w, h, L, light, dpr, text):
    """El rayo de cada palabra que acaba de empezar."""
    if 0 <= now - win.drop_t < storm.DROP_QUIET:
        return
    hit = _strikes(win, st)
    for i, t in enumerate(L["times"][:len(L["boxes"])]):
        state = storm.bolt_state(pos - t)
        if not state or (L["idx"], i) not in hit:
            continue
        box = L["boxes"][i]
        rnd = random.Random(L["idx"] * 131 + i)
        end = box.center().x() + rnd.uniform(-0.2, 0.2) * box.width(), box.top() + 0.22 * box.height()
        start = end[0] + rnd.choice((-1, 1)) * rnd.uniform(0.04, 0.16) * w, 0.03 * h
        start = max(0.04 * w, min(w - win.reserved - 0.04 * w, start[0])), start[1]
        baked = _bolt_pm(st, (L["idx"], i, w, h, win.reserved, L["glow"], dpr), L["idx"] * 977 + i, start, end,
                         L["glow"], max(1.4, h / 330), light, dpr)
        _draw_bolt(p, st, baked, state, text, h)


def _impact(p, st, pos, L):
    """Fogonazo local y chispas donde cae el rayo."""
    hit = st["strikes"] if "strikes" in st else ()
    for i, t in enumerate(L["times"][:len(L["boxes"])]):
        tw = pos - t
        if not 0 <= tw < 0.4 or (L["idx"], i) not in hit:
            continue
        box = L["boxes"][i]
        k = 1 - tw / 0.4
        cx, cy = box.center().x(), box.top() + 0.22 * box.height()
        vistas.blit(p, st["scene"]["impact"], cx, box.center().y(), 1.0, 0.75 * k * k)
        rnd = random.Random(L["idx"] * 59 + i)
        p.setOpacity(k)
        p.setPen(QPen(QColor(*HOT), 1.6, Qt.SolidLine, Qt.RoundCap))
        for _ in range(9):
            vx, vy = rnd.uniform(-1, 1) * L["px"] * 2.2, -rnd.uniform(0.3, 1.3) * L["px"]
            a, b = tw, max(0.0, tw - 0.04)
            p.drawLine(QPointF(cx + vx * a, cy + vy * a + 4.5 * L["px"] * a * a),
                       QPointF(cx + vx * b, cy + vy * b + 4.5 * L["px"] * b * b))
        p.setPen(Qt.NoPen)


def _arc(p, L, i, tw, light):
    """Arco eléctrico bajo la palabra que suena."""
    box = L["boxes"][i]
    x0, x1 = box.left() + 8, box.right() - 8
    y = box.bottom() - 0.04 * L["px"]
    ys = storm.arc(L["idx"] * 7919 + i * 613 + int(tw / storm.ARC_STEP))
    grow = min(1.0, tw / 0.1)
    n = len(ys) - 1
    poly = QPolygonF([QPointF(x0 + (x1 - x0) * grow * k / n, y + v * 0.07 * L["px"]) for k, v in enumerate(ys)])
    p.setOpacity(1.0)
    p.setBrush(Qt.NoBrush)
    for width, rgb, alpha in (((2.0, HOT, 255),) if light else ((7.0, L["glow"], 80), (3.2, L["glow"], 190),
                                                                (1.3, HOT, 255))):
        p.setPen(QPen(QColor(*rgb, alpha), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(poly)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*HOT))
    for end in (poly.at(0), poly.at(n)):
        p.drawEllipse(end, 2.4, 2.4)


def _words(win, p, pos, L, light):
    fade = min(1.0, max(0.0, (pos - L["start"] - 0.08) / 0.22))  # la línea nueva espera a que la vieja caiga
    cur = None
    for i, box in enumerate(L["boxes"][:len(L["times"])]):
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        a, heat = storm.word(tw, dur)
        ghost, tint, hot = L["pms"][i]
        if tw < 0:
            p.setOpacity(a * fade)
            p.drawPixmap(box, ghost, QRectF(ghost.rect()))
            continue
        is_cur = tw < dur and not L["bgs"][i]
        if is_cur:
            cur = (i, tw, box)
            if not light:
                p.setOpacity(1.0)
                win.finish.draw_bloom(p, tint, box, L["glow"], 0.55 + 0.45 * heat, 1.1)
        p.setOpacity(a * (0.85 if L["bgs"][i] else 1.0))
        p.drawPixmap(box, tint, QRectF(tint.rect()))
        if heat > 0.01:
            p.setOpacity(heat)
            p.drawPixmap(box, hot, QRectF(hot.rect()))
    if cur:
        _arc(p, L, cur[0], cur[1], light)


def _washed(p, pos, L, age):
    """La línea vieja: la lluvia la estira y se la lleva hacia abajo."""
    for i, box in enumerate(L["boxes"]):
        s = storm.wash(age)
        if s is None:
            continue
        dy, stretch, a = s
        pm = L["pms"][i][1]
        p.setOpacity(storm.SUNG * a)
        p.drawPixmap(QRectF(box.x(), box.y() + dy * L["px"], box.width(), box.height() * stretch), pm,
                     QRectF(pm.rect()))


def paint(win, p, now, w, h):
    st = vistas.state(win, "storm")
    light = win.quality.light
    c1, c2 = storm.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, dpr, win.reserved, c1, light)
    if st.get("key") != key:
        st["key"] = key
        st["scene"] = _scene(win, w, h, c1, light, dpr)
        st.pop("bolts", None)
    s = st["scene"]
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setPen(Qt.NoPen)
    p.drawPixmap(0, 0, s["bg"])
    if not light:  # el banco cercano deriva despacio
        x = -((now * 9) % w)
        p.drawPixmap(QPointF(round(x * dpr) / dpr, 0), s["near"])
        p.drawPixmap(QPointF(round((x + w) * dpr) / dpr, 0), s["near"])
    if win.beat_t - st.get("beat", -1e9) >= storm.MIN_GAP:  # tope de destellos por segundo
        st["beat"] = win.beat_t
    lit = storm.BEAT_ALPHA * storm.glow(now - st.get("beat", -1e9))
    if lit > 0.005:
        p.setOpacity(lit)
        x = 0 if light else -((now * 9) % w)
        p.drawPixmap(QPointF(x, 0), s["lit"])
        if x:
            p.drawPixmap(QPointF(x + w, 0), s["lit"])
    pos = win.position()
    idx = win.line_index(pos)
    text = None
    if win.snap and not win.snap["ad"] and 0 <= idx < len(win.lines) and lyrics.words(win.lines[idx][1]):
        text = _line(win, st, idx, w, h, c1, c2, dpr)["area"]
    _drop_bolts(win, st, p, now, w, h, c1, light, dpr, text)
    if light:
        _drizzle(p, now, w, h, c1)
    else:
        _rain(p, st, now, w, h, 0)
        _splashes(p, now, w, h, c1)
    _text(win, st, p, now, w, h, c1, c2, light, dpr)
    if not light:
        _rain(p, st, now, w, h, 1)
    p.setOpacity(1.0)


def _text(win, st, p, now, w, h, c1, c2, light, dpr):
    p.setOpacity(1.0)
    message = color.legible(c1, NIGHT)
    if vistas.status(win, p, message):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    L = _line(win, st, idx, w, h, c1, c2, dpr) if lyrics.words(win.lines[idx][1]) else None
    age = pos - win.lines[idx][0]
    if idx > 0 and age < storm.WASH and lyrics.words(win.lines[idx - 1][1]):
        _washed(p, pos, _line(win, st, idx - 1, w, h, c1, c2, dpr), age)
    if L:
        _bolts(win, st, p, pos, now, w, h, L, light, dpr, L["area"])
        _impact(p, st, pos, L)
        _words(win, p, pos, L, light)

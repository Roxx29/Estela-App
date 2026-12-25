"""Cubos (pintura): bloques de palabra en falso 3D sobre un suelo de cubos isométricos en penumbra.

Fondo y suelo horneados; en Alta solo se repintan los cubos que se mueven (ola del golpe y derrumbe del drop).
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPixmap, QPolygonF,
                           QRadialGradient, QTransform)

from . import color, cubes, kinetic, lyrics, vistas

WHITE = (255, 255, 255)
NIGHT = (9, 8, 18)
INK = (14, 10, 26)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _poly(p, rgb, *pts):
    p.setBrush(QColor(*rgb))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def _column(p, x, y, hw, hh, side, rgb):
    """Cubo isométrico: tapa en (x, y) y las dos caras de delante con `side` de alto."""
    if side > 0.5:
        _poly(p, color.mix(rgb, NIGHT, 0.45), (x - hw, y), (x, y + hh), (x, y + hh + side), (x - hw, y + side))
        _poly(p, color.mix(rgb, NIGHT, 0.68), (x + hw, y), (x, y + hh), (x, y + hh + side), (x + hw, y + side))
    _poly(p, rgb, (x, y - hh), (x + hw, y), (x, y + hh), (x - hw, y))


# --- fondo ---

def _scene(w, h, avail, c1, c2, dpr):
    """(cielo, cielo con suelo, cubos del suelo de atrás a delante)."""
    sky, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*NIGHT))
    g.setColorAt(0.62, QColor(*color.mix(NIGHT, c1, 0.20)))
    g.setColorAt(1, QColor(*NIGHT))
    q.fillRect(QRectF(0, 0, w, h), g)
    halo = QRadialGradient(avail / 2, 0.42 * h, 0.55 * avail)
    halo.setColorAt(0, QColor(*c1, 55))
    halo.setColorAt(1, QColor(*c1, 0))
    q.fillRect(QRectF(0, 0, w, h), halo)
    rnd = random.Random(7)
    for x, y, r, tint in ((0.07, 0.16, 0.050, c1), (0.17, 0.52, 0.022, c2), (0.91, 0.12, 0.034, c2),
                          (0.94, 0.47, 0.058, c1), (0.77, 0.05, 0.016, c1), (0.30, 0.09, 0.013, c2),
                          (0.04, 0.38, 0.015, c1), (0.66, 0.13, 0.010, c1)):  # cubos flotando lejos
        rr = r * h
        _column(q, x * w, y * h, rr, rr / 2, rr, color.mix(NIGHT, tint, 0.34))
    for _ in range(60):
        q.setBrush(QColor(*color.mix(c1, WHITE, 0.6), rnd.randint(20, 90)))
        q.drawRect(QRectF(rnd.uniform(0, w), rnd.uniform(0, 0.6 * h), 1.5, 1.5))
    q.end()

    tw = max(48.0, w / 15)
    th = tw / 2
    y0 = 0.68 * h
    tiles = []  # (x, y, delay del drop, distancia al centro, color)
    cx, cy = avail / 2, y0 + 0.16 * h
    for j in range(int((h - y0) / (th / 2)) + 3):
        depth = min(1.0, j * th / 2 / (h - y0))
        for i in range(int(w / tw) + 2):
            x = i * tw + (j % 2) * tw / 2
            y = y0 + j * th / 2 + rnd.choice((0, 0, 0.1, 0.22, 0.4)) * th
            tint = c2 if rnd.random() < 0.10 else c1
            lit = 0.07 + 0.25 * depth + 0.09 * rnd.random() + (0.18 if rnd.random() < 0.05 else 0)
            dist = math.hypot(x - cx, (y - cy) * 2) / (0.62 * w)
            tiles.append((x, y, rnd.random(), dist, color.mix(NIGHT, tint, lit), tint))
    floor = QPixmap(sky)
    q = QPainter(floor)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    for x, y, _, _, rgb, _ in tiles:
        _column(q, x, y, tw / 2 - 1.5, th / 2 - 0.8, th * 0.5, rgb)
    q.end()
    return sky, floor, tiles, tw / 2 - 1.5, th / 2 - 0.8


def _background(win, st, p, now, w, h, c1, c2, light):
    dpr = win.devicePixelRatioF()
    key = (w, h, c1, win.reserved, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, w - win.reserved, c1, c2, dpr)
    sky, floor, tiles, hw, hh = st["scene"]
    drop = now - win.drop_t
    if not light and 0 <= drop < cubes.DROP:  # el suelo se derrumba y se rearma
        p.drawPixmap(0, 0, sky)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for x, y, delay, _, rgb, tint in tiles:
            f = cubes.collapse(drop, delay)
            _column(p, x, y + f * (h - y + 3 * hh) * 0.55, hw, hh, hh * 2.4,
                    color.mix(rgb, tint, min(0.45, abs(f) * 0.6)))
        return
    p.drawPixmap(0, 0, floor)
    age = now - win.beat_t
    if light or not 0 <= age < cubes.BEAT:
        return
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for x, y, _, dist, rgb, tint in tiles:
        a = cubes.wave(dist, age)
        if a > 0.05:  # las caras llegan justo hasta la tapa en reposo: nunca tapa a los de delante
            lift = a * hh * 1.3
            _column(p, x, y - lift, hw, hh, lift, color.mix(rgb, tint, 0.55 * a))


# --- bloques ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
        st[key] = f
    return f


def _face(st, text, px, tint, state, dpr):
    """Cara frontal de un bloque (pendiente, sonando o cantada), en caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), tint, state, dpr)
    pm = cache.get(key)
    if pm is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        w, h = fm.horizontalAdvance(text) + 0.44 * px, 1.34 * px
        top, bottom, ink, rim = {
            "off": (color.mix(NIGHT, tint, 0.30), color.mix(NIGHT, tint, 0.18), color.mix(tint, WHITE, 0.40),
                    color.mix(NIGHT, tint, 0.55)),
            "cur": (color.mix(tint, WHITE, 0.72), color.mix(tint, WHITE, 0.34), INK, WHITE),
            "sung": (color.mix(tint, INK, 0.34), color.mix(tint, INK, 0.56), WHITE, color.mix(tint, WHITE, 0.25)),
        }[state]
        pm, q = _pixmap(w, h, dpr)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor(*top))
        g.setColorAt(1, QColor(*bottom))
        q.setBrush(g)
        r = 0.09 * px
        q.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        q.setBrush(QColor(*rim, 190))  # bisel: filo de luz arriba
        q.drawRoundedRect(QRectF(r, 0.8, w - 2 * r, max(1.5, 0.035 * px)), 1, 1)
        q.setBrush(QColor(0, 0, 0, 70))
        q.drawRoundedRect(QRectF(r, h - 0.06 * px, w - 2 * r, 0.05 * px), 1, 1)
        q.setFont(font)
        x, y = 0.22 * px, (h - fm.height()) / 2 + fm.ascent()
        if state == "sung":
            q.setPen(QColor(0, 0, 0, 110))
            q.drawText(QPointF(x, y + 0.04 * px), text)
        q.setPen(QColor(*ink))
        q.drawText(QPointF(x, y), text)
        q.end()
        if len(cache) > 90:
            cache.clear()
        cache[key] = pm
    return pm


def _line(win, st, idx, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: tamaño, sitio de cada bloque y tiempos."""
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
    tint = c2 if agent == "v2" else c1
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    px = cubes.SIZE * h
    while True:  # como mucho 3 filas (mejor 2); si no caben, letra más pequeña
        widths = [(QFontMetricsF(_font(st, px)).horizontalAdvance(x) + 0.44 * px) * (0.75 if b else 1.0)
                  for x, b in zip(words, bgs)]
        space = 0.30 * px
        rows = kinetic.wrap(widths, space, 0.84 * avail)
        widest = max(widths, default=0)
        if (len(rows) <= 2 and widest <= 0.84 * avail) or px <= cubes.SIZE_MIN * h:
            break
        px = max(cubes.SIZE_MIN * h, px * 0.9)
    fit = [min(1.0, 0.86 * avail / x) for x in widths]  # una palabra enorme se encoge, no se sale
    widths = [x * f for x, f in zip(widths, fit)]
    rows = kinetic.wrap(widths, space, 0.84 * avail)[:3]
    lh = 1.80 * px
    boxes = [None] * len(words)  # (cx, cy, escala)
    top = 0.42 * h - (len(rows) - 1) * lh / 2
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            boxes[i] = (x + widths[i] / 2, top + r * lh, (0.75 if bgs[i] else 1.0) * fit[i])
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px, "words": words, "boxes": boxes, "times": times, "ends": ends, "start": start,
                     "fast": nxt - start < 1.0, "tint": tint}
    return out


def _quad(p, pm, x0, x1, y_top, y_bottom, top_grow, bottom_grow, alpha):
    """Cara en perspectiva: el borde más cercano se ensancha."""
    if y_bottom - y_top < 1:
        return
    sw, sh = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
    src = QPolygonF([QPointF(0, 0), QPointF(sw, 0), QPointF(sw, sh), QPointF(0, sh)])
    dst = QPolygonF([QPointF(x0 - top_grow, y_top), QPointF(x1 + top_grow, y_top),
                     QPointF(x1 + bottom_grow, y_bottom), QPointF(x0 - bottom_grow, y_bottom)])
    t = QTransform()
    if QTransform.quadToQuad(src, dst, t):
        p.save()
        p.setTransform(t, True)
        p.setOpacity(alpha)
        p.drawPixmap(0, 0, pm)
        p.restore()


def _slab(p, x0, x1, y0, y1, d, tint, lit, alpha):
    """Caras superior y lateral (hacia arriba a la derecha) que dan volumen al bloque."""
    p.setOpacity(alpha)
    _poly(p, color.mix(NIGHT, tint, 0.45 + 0.5 * lit), (x0, y0), (x0 + d, y0 - d), (x1 + d, y0 - d), (x1, y0))
    _poly(p, color.mix(NIGHT, tint, 0.16 + 0.4 * lit), (x1, y0), (x1 + d, y0 - d), (x1 + d, y1 - d), (x1, y1))


def _block(win, st, p, L, i, pos, dpr, light, out, inn):
    """Bloque de la palabra i. out: salida 0..1 (línea vieja); inn: entrada 0..1 (línea nueva)."""
    cx, cy, scale = L["boxes"][i]
    tw = pos - L["times"][i]
    dur = L["ends"][i] - L["times"][i]
    angle = cubes.roll(tw)
    cool = cubes.cooled(tw, dur) if tw > 0 else 0.0
    hot = min(1.0, max(0.0, tw / 0.12)) * (1 - cool) if out is None else 0.0
    px, tint, word = L["px"], L["tint"], L["words"][i]
    off = _face(st, word, px, tint, "off", dpr)
    cur = _face(st, word, px, tint, "cur", dpr)
    sung = _face(st, word, px, tint, "sung", dpr)
    w, h = cur.width() / dpr * scale, cur.height() / dpr * scale
    grow = 1 + min(0.11, 0.24 * px / w) * hot  # la que suena sobresale
    alpha = inn
    cy += (1 - inn) * 0.35 * px - 0.10 * px * hot
    turn = 0.0
    if out is not None:  # gira otros 90°, sube y se apaga
        alpha = max(0.0, 1 - out / 0.8)  # invisible antes de 0,18 s
        cy -= (1 - (1 - out) ** 4) * 1.8 * px  # se aparta enseguida: deja sitio a la línea nueva
        turn = out
    w, h = w * grow, h * grow
    x0, x1 = cx - w / 2, cx + w / 2
    d = (0.15 + 0.07 * hot) * px * scale
    p.setPen(Qt.NoPen)
    if out is not None:
        # cara actual subiendo hacia la tapa; debajo asoma la cara lisa que llega
        a = turn * math.pi / 2
        face = sung if tw > 0 else off
        fh, nh = h * math.cos(a), h * math.sin(a)
        top = cy - (fh + nh) / 2
        _slab(p, x0, x1, top, top + fh + nh, d * (1 - out), tint, 0.1, alpha)
        _quad(p, face, x0, x1, top, top + fh, 0, 0.08 * h * math.sin(2 * a), alpha)
        p.setOpacity(alpha)
        p.fillRect(QRectF(x0, top + fh, w, nh), QColor(*color.mix(NIGHT, tint, 0.38)))
        return
    new = sung if cool >= 1 else cur
    if tw <= 0 or angle <= 0:
        rect = QRectF(x0, cy - h / 2, w, h)
        _slab(p, x0, x1, rect.top(), rect.bottom(), d, tint, 0.0, alpha)
        p.setOpacity(alpha)
        p.drawPixmap(rect, off, QRectF(off.rect()))
        return
    if tw < cubes.ROLL:  # rodando
        if light:  # volteo 2D
            k = angle / 90
            face, sq = (off, 1 - 2 * k) if k < 0.5 else (cur, min(1.08, 2 * k - 1))
            rect = QRectF(x0, cy - h * sq / 2, w, max(1.0, h * sq))
            _slab(p, x0, x1, rect.top(), rect.bottom(), d * 0.6, tint, hot, alpha)
            p.setOpacity(alpha)
            p.drawPixmap(rect, face, QRectF(face.rect()))
            return
        a = math.radians(angle)
        fh, nh = h * max(0.0, math.cos(a)), h * math.sin(a)
        rest = h * max(0.0, -math.cos(a))  # al pasarse de 90° asoma la cara de abajo
        top = cy - (fh + nh + rest) / 2
        bulge = 0.09 * h * max(0.0, math.sin(2 * a))
        _slab(p, x0, x1, top, top + fh + nh + rest, d, tint, angle / 90, alpha)
        _quad(p, off, x0, x1, top, top + fh, 0, bulge, alpha)
        _quad(p, cur, x0, x1, top + fh, top + fh + nh, bulge, 0, alpha)
        if rest > 0.5:
            p.setOpacity(alpha)
            p.fillRect(QRectF(x0, top + fh + nh, w, rest), QColor(*color.mix(NIGHT, tint, 0.5)))
        return
    rect = QRectF(x0, cy - h / 2, w, h)
    _slab(p, x0, x1, rect.top(), rect.bottom(), d, tint, hot, alpha)
    if not light and hot > 0.05:
        p.setOpacity(1.0)
        win.finish.draw_bloom(p, cur, rect, tint, hot * alpha, 1.25)
    p.setOpacity(alpha)
    p.drawPixmap(rect, new, QRectF(new.rect()))
    if 0 < cool < 1:  # se enfría: la encendida se desvanece sobre la cantada
        p.drawPixmap(rect, sung, QRectF(sung.rect()))
        p.setOpacity(alpha * (1 - cool))
        p.drawPixmap(rect, cur, QRectF(cur.rect()))


def _draw_line(win, st, p, L, pos, dpr, light, old_age):
    last = None  # la que suena se pinta la última, por encima
    for i in range(min(len(L["times"]), len(L["boxes"]))):
        if L["boxes"][i] is None:
            continue
        out, inn = None, 1.0
        if old_age is not None:
            out = cubes.leave(old_age, L["fast"])
            if out is None:
                continue
        else:
            tw = pos - L["times"][i]
            inn = max(cubes.enter(pos - L["start"], i), min(1.0, max(0.0, tw / 0.12)))
            if inn <= 0:
                continue
            if 0 <= tw < L["ends"][i] - L["times"][i]:
                last = (i, inn)
                continue
        _block(win, st, p, L, i, pos, dpr, light, out, inn)
    if last:
        _block(win, st, p, L, last[0], pos, dpr, light, None, last[1])


def paint(win, p, now, w, h):
    st = vistas.state(win, "cubes")
    light = win.quality.light
    c1, c2 = cubes.tones(tuple(win.rgb))
    p.setOpacity(1.0)
    _background(win, st, p, now, w, h, c1, c2, light)
    message = color.legible(c1, NIGHT)
    if vistas.status(win, p, message):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    dpr = win.devicePixelRatioF()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    if idx > 0:  # la línea anterior gira y se va mientras llega la nueva
        _draw_line(win, st, p, _line(win, st, idx - 1, w, h, c1, c2, dpr), pos, dpr, light, pos - win.lines[idx][0])
    if lyrics.words(win.lines[idx][1]):
        _draw_line(win, st, p, _line(win, st, idx, w, h, c1, c2, dpr), pos, dpr, light, None)
    p.setOpacity(1.0)

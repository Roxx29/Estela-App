"""Origami (pintura): fondo de papel facetado, tarjetas plegadas con sombra dura y grullas. Plano, sin luz.

Fondo y tarjetas se hornean en imágenes; por fotograma solo se vuelcan y se pintan unos pocos polígonos.
"""
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPixmap, QPolygonF, QTransform

from . import color, effects, kinetic, lyrics, origami, vistas

WHITE, BLACK = (255, 255, 255), (0, 0, 0)
PAD_X, HEIGHT, EAR = 0.34, 1.62, 0.36  # margen lateral, alto y esquina doblada de la tarjeta (·px)
MAX_CARDS = 60  # en 4K ~0,8 MB por tarjeta


def _shade(rgb, k):
    """Faceta: k > 0 aclara, k < 0 oscurece."""
    return color.mix(rgb, WHITE if k > 0 else BLACK, abs(k))


def _poly(p, pts, rgb, alpha=255):
    p.setBrush(QColor(*rgb, alpha))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = st[key] = QFont("Bahnschrift")
        f.setFamilies(["Bahnschrift", "Segoe UI"])
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.DemiBold)
    return f


def _outline(w, h, px):
    e = EAR * px
    return ((0, 0), (w - e, 0), (w, e), (w, h), (0, h))


def _card(st, text, px, face, light, dpr):
    """Tarjeta de papel horneada: dos facetas, pliegue en diagonal y esquina doblada (Ligera: dos caras planas)."""
    cache = st.setdefault("cards", {})
    key = (text, round(px), face, light, dpr)
    pm = cache.get(key)
    if pm is not None:
        return pm
    font = _font(st, px)
    fm = QFontMetricsF(font)
    w, h, e = round(fm.horizontalAdvance(text) + 2 * PAD_X * px), round(HEIGHT * px), EAR * px
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    _poly(q, _outline(w, h, px), face)
    if light:
        _poly(q, ((0, h / 2), (w, h / 2), (w, h), (0, h)), _shade(face, -0.08))
    else:
        _poly(q, ((0, 0), (w - e, 0), (0, h * 0.78)), _shade(face, 0.10))
        _poly(q, ((w, e), (w, h), (w * 0.42, h)), _shade(face, -0.10))
        _poly(q, ((w, h * 0.55), (w, h), (w * 0.42, h)), _shade(face, -0.16))
    _poly(q, ((w - e, 0), (w - e, e), (w, e)), _shade(face, -0.28))  # esquina doblada: el dorso
    q.setFont(font)
    q.setPen(QColor(*origami.ink(face)))
    q.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, text)
    q.end()
    if len(cache) >= MAX_CARDS:
        cache.clear()
    cache[key] = pm
    return pm


# --- fondo ---

def _paper(w, h, bg, light, dpr):
    """Fondo: hoja desplegada en triángulos grandes de tonos casi iguales."""
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(*bg))
    q = QPainter(pm)
    q.setPen(Qt.NoPen)
    rnd = random.Random(7)
    cols, rows = (5, 3) if light else (8, 5)
    pts = [[(w * (i + (rnd.uniform(-0.32, 0.32) if 0 < i < cols else 0)) / cols,
             h * (j + (rnd.uniform(-0.32, 0.32) if 0 < j < rows else 0)) / rows)
            for i in range(cols + 1)] for j in range(rows + 1)]
    for j in range(rows):
        for i in range(cols):
            a, b, c, d = pts[j][i], pts[j][i + 1], pts[j + 1][i + 1], pts[j + 1][i]
            for tri in ((a, b, d), (b, c, d)) if (i + j) % 2 else ((a, b, c), (a, c, d)):
                _poly(q, tri, _shade(bg, rnd.uniform(-0.22, 0.045)))
    q.end()
    return pm


def _crane(p, cx, cy, size, rgb, f, side, angle=0.0, alpha=1.0, shadow=0.0):
    """Grulla de polígonos; size = media envergadura en px de pantalla. shadow: sombra dura desplazada."""
    p.save()
    p.setOpacity(alpha)
    p.translate(cx, cy)
    p.rotate(angle)
    parts = origami.crane(f)
    if shadow:
        for _, pts in parts:
            _poly(p, [(x * size * side + shadow, y * size + shadow) for x, y in pts], BLACK, 70)
    for k, pts in parts:
        _poly(p, [(x * size * side, y * size) for x, y in pts], _shade(rgb, k * 0.6))
    p.restore()


def _sky_cranes(win, p, pal, now, w, h, light):
    p.setPen(Qt.NoPen)
    far = color.mix(pal["bg"], pal["v1"], 0.34)
    for i in range(origami.FLOCK_LIGHT if light else origami.FLOCK):
        x, y, s, side = origami.flock(i, now)
        _crane(p, x * w, y * h, s * h, far if i % 3 else _shade(far, -0.18), origami.flap(now * (0.9 + 0.1 * i), i), side)
    for i in range(0 if light else 14):
        at = origami.burst(now - win.drop_t, i)
        if at:
            _crane(p, at[0] * w, at[1] * h, (0.022 + 0.004 * (i % 4)) * h, color.mix(pal["bg"], pal["v1"], 0.75),
                   origami.flap(now * 3.2, i), 1 if i % 2 else -1, -14 if i % 2 else 14)


# --- letra ---

def _line(win, st, idx, w, h, pal, light, dpr):
    """Composición de la línea idx, una vez: tamaño, filas, posiciones, tiempos, coros y voz."""
    key = ("line", idx, w, h, win.reserved, dpr)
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
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = list(lyrics.word_times(win.lines, idx))[:len(words)]
    times += [times[-1] if times else start] * (len(words) - len(times))
    avail = w - win.reserved
    maxw = 0.84 * avail
    px = origami.SIZE * h
    scale = [0.72 if b else 1.0 for b in bgs]
    while True:  # hasta 3 filas; si no caben, letra más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [(fm.horizontalAdvance(t) + 2 * PAD_X * px) * s for t, s in zip(words, scale)]
        space = 0.22 * px
        rows = kinetic.wrap(widths, space, maxw)
        if (len(rows) <= 3 and max(widths, default=0) <= maxw) or px <= origami.MIN_SIZE * h:
            break
        px = max(origami.MIN_SIZE * h, px * 0.88)
    lh = HEIGHT * px * 1.14
    if rows:  # muchísimas filas (línea enorme): se encoge todo el bloque para no salirse
        lh = min(lh, 0.62 * h / len(rows))
    fit = min(1.0, lh / (HEIGHT * px * 1.14))
    top = min(origami.CENTER * h - lh * len(rows) / 2, 0.86 * h - lh * len(rows))
    cards = [None] * len(words)
    for r, row in enumerate(rows):
        sizes = [min(1.0, maxw / widths[i]) * fit for i in row]
        total = sum(widths[i] * s for i, s in zip(row, sizes)) + space * (len(row) - 1)
        x = (avail - total) / 2
        for k, (i, s) in enumerate(zip(row, sizes)):
            cw = widths[i] * s
            step = (k - (len(row) - 1) / 2) * min(0.13, 0.5 / len(row)) * px * fit  # escalera en diagonal
            cards[i] = {"text": words[i], "x": x + cw / 2, "y": top + lh * (r + 0.5) + step,
                        "s": scale[i] * s, "t": times[i],
                        "end": min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0),
                        "delay": origami.delay(k, r, times[i] - start), "bg": bgs[i]}
            x += cw + space
    face = pal.get(agent, pal["v1"])
    out = st[key] = {"px": px, "cards": cards, "start": start, "fast": nxt - start < 1.0, "face": face,
                     "avail": avail}
    return out


def _shadow(p, pm, cx, cy, sx, sy, s, px, off):
    """Sombra dura: la silueta de la tarjeta desplazada, sin desenfoque."""
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr, pm.height() / dpr
    _poly(p, [(cx + (x - w / 2) * s * sx + off, cy + (y - h / 2) * s * sy + off) for x, y in _outline(w, h, px)],
          BLACK, 105)


def _unfolding(p, pm, cx, cy, s, age, strips, light):
    """Tarjeta a medio desplegar: franjas colgadas unas de otras, cada una girando en su bisagra superior."""
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr * s, pm.height() / dpr * s
    part = h / strips
    y = cy - h / 2
    for k in range(strips):
        angle = origami.unfold(age, k * (origami.STRIPS - 1) / max(1, strips - 1))
        c = max(0.0, 1.0 - (angle / 90.0) ** 2)  # alto proyectado ~cos(ángulo)
        hh = part * c
        if hh < 0.5:
            continue
        src = QRectF(0, pm.height() * k / strips, pm.width(), pm.height() / strips)
        flare = 0.0 if light else 0.07 * w * (-angle / 90.0)  # perspectiva: el borde libre se acerca
        x0 = cx - w / 2
        quad = ((x0, y), (x0 + w, y), (x0 + w + flare, y + hh), (x0 - flare, y + hh))
        if flare > 0.5:
            t = QTransform()
            QTransform.quadToQuad(QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w, part), QPointF(0, part)]),
                                  QPolygonF([QPointF(*q) for q in quad]), t)
            p.save()
            p.setTransform(t, True)
            p.drawPixmap(QRectF(0, 0, w, part + 0.6), pm, src)
            p.restore()
        else:
            p.drawPixmap(QRectF(x0, y, w, hh + 0.6), pm, src)
        if not light and angle < -1:  # en sombra mientras no mira de frente
            _poly(p, quad, BLACK, round(150 * -angle / 90.0))
        y += hh


def _accordion(p, pm, cx, cy, s, amount):
    """Golpe: la tarjeta se pliega en acordeón (paneles verticales alternos, más estrechos y en zigzag)."""
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr * s, pm.height() / dpr * s
    n = 4
    pw = w * (1 - 0.14 * amount) / n
    zz = 0.06 * h * amount
    x = cx - pw * n / 2
    for k in range(n):
        a, b = (-zz, zz) if k % 2 else (zz, -zz)  # borde izquierdo y derecho del panel
        t = QTransform(pw / (w / n), (b - a) / (w / n), 0, 1, x, cy - h / 2 + a / 2)
        p.save()
        p.setTransform(t, True)
        src = QRectF(pm.width() * k / n, 0, pm.width() / n, pm.height())
        p.drawPixmap(QRectF(0, 0, w / n + 0.6, h), pm, src)
        p.restore()
        x0, y0 = x, cy - h / 2 + a / 2
        x1, y1 = x + pw, cy - h / 2 + b - a / 2
        _poly(p, ((x0, y0), (x1, y1), (x1, y1 + h), (x0, y0 + h)), BLACK if k % 2 else WHITE,
              round((80 if k % 2 else 40) * amount))
        x += pw


def _draw_line(win, st, p, L, pos, light, dpr, pal, fold_amount):
    """La línea que suena: despliegue, giro de la palabra actual, levantado y acordeón."""
    px = L["px"]
    for c in L["cards"]:
        age = pos - L["start"] - c["delay"]
        if age <= 0:
            continue
        tw, dur = pos - c["t"], c["end"] - c["t"]
        sy, turned = origami.flip(tw)
        cur = 0 <= tw < dur
        face = pal["pending"]
        if turned:
            face = L["face"] if tw < dur + 0.12 else pal["sung"]
        if c["bg"]:
            face = color.mix(face, pal["bg"], 0.25)
        pm = _card(st, c["text"], px, face, light, dpr)
        up = origami.lift(tw, dur)
        s = c["s"] * (1 + 0.10 * up)
        cx, cy = c["x"], c["y"] - 0.12 * px * up
        opened = age >= origami.UNFOLD + origami.STRIP_LAG * (origami.STRIPS - 1)
        off = px * (0.08 + 0.12 * up) * c["s"]
        p.setOpacity(1.0)
        if not opened:
            k = min(1.0, age / origami.UNFOLD)
            _shadow(p, pm, cx, cy - HEIGHT * px * s * (1 - k) / 2, 1.0, k, s, px, off * k)
            _unfolding(p, pm, cx, cy, s, age, 2 if light else origami.STRIPS, light)
            continue
        _shadow(p, pm, cx, cy, 1.0, sy, s, px, off)
        amount = fold_amount * (0.3 if cur else 0.12)  # suave: la letra se tiene que leer
        if amount > 0.03 and not light:
            _accordion(p, pm, cx, cy, s, amount)
        else:
            squash = 1.0 - (0.07 * fold_amount if light and cur else 0.0)
            vistas.blit(p, pm, cx, cy, s) if sy * squash >= 0.999 else _squashed(p, pm, cx, cy, s, sy * squash)


def _squashed(p, pm, cx, cy, s, sy):
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr * s, pm.height() / dpr * s * sy
    p.drawPixmap(QRectF(cx - w / 2, cy - h / 2, w, h), pm, QRectF(pm.rect()))


def _leaving(st, p, L, age, h, pos, light, dpr, pal):
    """La línea vieja: cada tarjeta se pliega (rectángulo → rombo) y sale volando como grulla."""
    lv = origami.leave(age, L["fast"])
    if lv is None:
        return
    fold, fly = lv
    px = L["px"]
    for i, c in enumerate(L["cards"]):
        face = color.mix(pal["sung"], L["face"], 0.45)
        if c["bg"]:
            face = color.mix(face, pal["bg"], 0.25)
        pm = _card(st, c["text"], px, pal["sung"], light, dpr)
        s = c["s"]
        cw, ch = pm.width() / pm.devicePixelRatio() * s, pm.height() / pm.devicePixelRatio() * s
        side = -1 if c["x"] < L["avail"] / 2 else 1
        bird = not light or i % 2 == 0
        if fly <= 0:
            if fold < 0.35:  # se aprieta antes de plegarse
                p.setOpacity(1.0)
                _shadow(p, pm, c["x"], c["y"], 1 - 0.3 * fold, 1 - fold, s, px, 0.08 * px)
                _squashed(p, pm, c["x"], c["y"], s * (1 - 0.3 * fold), 1 - fold)
                continue
            k = (fold - 0.35) / 0.65  # rectángulo → rombo de papel
            hw, hh = cw / 2 * (1 - 0.3 * fold), ch / 2 * (1 - fold * 0.35)
            hw = hw + (0.55 * px - hw) * k
            x, y = c["x"], c["y"]
            top, right = (x - hw * (1 - k), y - hh), (x + hw, y - hh * (1 - k))
            bottom, left = (x + hw * (1 - k), y + hh), (x - hw, y + hh * (1 - k))
            p.setOpacity(1.0)
            p.setPen(Qt.NoPen)
            _poly(p, [(a + 0.1 * px, b + 0.1 * px) for a, b in (top, right, bottom, left)], BLACK, 100)
            _poly(p, (top, right, bottom, left), face)
            _poly(p, (top, bottom, left), _shade(face, -0.2))
        elif bird:
            dx, dy, sc, angle = origami.arc(fly, i, side)
            p.setPen(Qt.NoPen)
            _crane(p, c["x"] + dx * h, c["y"] + dy * h, 1.0 * px * sc * min(1.0, 0.5 + s / 2) * (0.5 + 0.5 * min(1.0, fly / 0.3)), face,
                   origami.flap(pos * 3.0, i), side, angle, 1.0 - fly ** 3, 0.0 if light else 0.14 * px)


def paint(win, p, now, w, h):
    st = vistas.state(win, "origami")
    light = win.quality.light
    pal = origami.palette(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, pal["bg"], light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _paper(w, h, pal["bg"], light, dpr)
    p.drawPixmap(0, 0, st["bg"])
    p.save()
    _sky_cranes(win, p, pal, now, w, h, light)
    p.restore()
    msg = color.legible(pal["v1"], pal["bg"])
    if vistas.status(win, p, msg):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=msg)
    amount = origami.accordion(now - win.beat_t, now - win.drop_t, effects.env)
    p.save()
    p.setPen(Qt.NoPen)
    if lyrics.words(win.lines[idx][1]):
        _draw_line(win, st, p, _line(win, st, idx, w, h, pal, light, dpr), pos, light, dpr, pal, amount)
    p.setOpacity(1.0)
    if idx > 0:  # encima: las grullas salen volando sobre la línea que entra
        _leaving(st, p, _line(win, st, idx - 1, w, h, pal, light, dpr), pos - win.lines[idx][0], h, pos, light, dpr, pal)
    p.restore()

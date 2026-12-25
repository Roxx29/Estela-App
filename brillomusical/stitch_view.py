"""Bordado (pintura): tela y bastidor horneados, motivos en las esquinas y letra cosida a satén.

Cada palabra se hornea tres veces (tiza, hilo vivo, hilo cantado); por fotograma solo se copian trozos.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient,
                           QTransform)

from . import color, kinetic, lyrics, stitch, vistas

WHITE, BLACK = (255, 255, 255), (0, 0, 0)
WOOD = (176, 122, 70)
PAD = 0.16  # margen de cada palabra (·cuerpo)


def _c(rgb, a=255):
    return QColor(*rgb, a)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(Qt.NoBrush)
    return pm, q


def _pen(q, rgb, width, a=255):
    q.setPen(QPen(_c(rgb, a), width, Qt.SolidLine, Qt.RoundCap))


def _thread(q, a, b, rgb, width):
    """Una puntada con volumen: sombra, hebra y brillo."""
    d = QPointF(width * 0.35, width * 0.55)
    _pen(q, BLACK, width, 90)
    q.drawLine(a + d, b + d)
    _pen(q, rgb, width)
    q.drawLine(a, b)
    _pen(q, color.mix(rgb, WHITE, 0.55), width * 0.3, 200)
    q.drawLine(a + (b - a) * 0.2 - d * 0.3, a + (b - a) * 0.75 - d * 0.3)


def _running(q, path, rgb, width, dash, upto=1.0):
    """Pespunte: puntadas sueltas a lo largo de un camino."""
    length = path.length()
    s = 0.0
    while s + dash <= length * upto:
        _thread(q, path.pointAtPercent(path.percentAtLength(s)),
                path.pointAtPercent(path.percentAtLength(s + dash)), rgb, width)
        s += dash * 1.55


# --- motivos ---

def _petal(q, c, ang, ln, wd, rgb, width):
    """Pétalo (u hoja) de satén: hebras en abanico desde la base."""
    ux, uy = math.cos(ang), math.sin(ang)
    n = max(5, round(2 * wd / (width * 0.8)))
    for k in range(n):
        u = k / (n - 1) * 2 - 1
        tip = ln * (1 - 0.42 * u * u)
        a = QPointF(c.x() + ux * ln * 0.12 - uy * u * wd * 0.25, c.y() + uy * ln * 0.12 + ux * u * wd * 0.25)
        b = QPointF(c.x() + ux * tip - uy * u * wd, c.y() + uy * tip + ux * u * wd)
        _thread(q, a, b, color.mix(rgb, WHITE if u < 0 else BLACK, 0.18 * abs(u) + (0.07 if k % 2 else 0)), width)


def _flower(q, c, r, rgb, heart, width, upto=1.0, petals=6, turn=0.3):
    for k in range(round(petals * upto)):
        _petal(q, c, turn + 2 * math.pi * k / petals, r, r * 0.34, rgb, width)
    if upto > 0.5:  # nudos franceses
        for k in range(7):
            a = 2 * math.pi * k / 6
            d = r * 0.17 if k < 6 else 0
            o = QPointF(c.x() + d * math.cos(a), c.y() + d * math.sin(a))
            _thread(q, o, o + QPointF(0.5, 0.5), heart, width * 2)


def _star(q, c, r, rgb, width):
    """Estrella de ocho puntadas largas y cortas."""
    for k in range(8):
        a = math.pi * k / 4
        ln = r if k % 2 == 0 else r * 0.55
        _thread(q, c + QPointF(math.cos(a), math.sin(a)) * r * 0.12, c + QPointF(math.cos(a), math.sin(a)) * ln,
                rgb, width)


def _sprig(size, k, g, T, dpr):
    """Ramo de la esquina k (0 arriba izq., 1 arriba der., 2 abajo izq., 3 abajo der.) crecido hasta g (0..1)."""
    pm, q = _pixmap(size, size, dpr)
    s = size
    q.translate(s / 2, s / 2)
    q.scale(-1 if k % 2 else 1, -1 if k >= 2 else 1)
    q.translate(-s / 2, -s / 2)
    w = max(1.5, s * 0.012)
    a, b = ("hot", "second") if k in (0, 3) else ("second", "hot")

    def stem(p0, c1, c2, p1, frm, to):
        path = QPainterPath(QPointF(*p0) * s)
        path.cubicTo(QPointF(*c1) * s, QPointF(*c2) * s, QPointF(*p1) * s)
        t = max(0.0, min(1.0, (g - frm) / (to - frm)))
        if t > 0:
            _running(q, path, T["leaf"], w * 1.5, w * 4, t)
        return path

    main = stem((0.04, 0.05), (0.42, 0.04), (0.62, 0.22), (0.84, 0.17), 0.0, 0.75)
    low = stem((0.04, 0.05), (0.06, 0.40), (0.26, 0.55), (0.19, 0.82), 0.1, 0.9)
    for path, at, side in ((main, 0.3, 1), (main, 0.55, -1), (main, 0.8, 1), (low, 0.35, -1), (low, 0.6, 1),
                           (low, 0.85, -1)):
        if g >= 0.25 + 0.7 * at:
            c = path.pointAtPercent(at)
            ang = -math.radians(path.angleAtPercent(at)) + side * 0.95
            _petal(q, c, ang, s * 0.135, s * 0.043, T["leaf"], w)
            _thread(q, c, c + QPointF(math.cos(ang), math.sin(ang)) * s * 0.09, color.mix(T["leaf"], WHITE, 0.5), w * 0.7)
    _flower(q, QPointF(0.24, 0.24) * s, s * 0.17, T[a], stitch.CREAM, w, min(1.0, g * 1.5))
    _flower(q, main.pointAtPercent(1), s * 0.11, T[b], T[a], w, max(0.0, min(1.0, (g - 0.6) / 0.3)), 5, 1.2)
    _flower(q, low.pointAtPercent(1), s * 0.095, T["done"], T[a], w, max(0.0, min(1.0, (g - 0.7) / 0.3)), 5, 0.5)
    for x, y, r, frm in ((0.52, 0.34, 0.06, 0.65), (0.36, 0.55, 0.045, 0.8), (0.72, 0.40, 0.032, 0.95)):
        if g >= frm:
            _star(q, QPointF(x, y) * s, s * r, T[b], w)
    q.end()
    return pm


def _bloom_bits(h, T, dpr):
    """Flores, hoja y estrella sueltas de la guirnalda del drop."""
    out = []
    for kind, rgb in (("f", "hot"), ("l", "leaf"), ("f", "second"), ("s", "done")):
        s = 0.15 * h
        pm, q = _pixmap(s, s, dpr)
        c = QPointF(s / 2, s / 2)
        w = max(1.4, h * 0.004)
        if kind == "f":
            _flower(q, c, s * 0.44, T[rgb], stitch.CREAM, w, petals=7)
        elif kind == "s":
            _star(q, c, s * 0.34, T[rgb], w * 1.3)
        else:
            for ang in (-0.5, math.pi + 0.5):
                _petal(q, c, ang, s * 0.42, s * 0.14, T[rgb], w)
        q.end()
        out.append(pm)
    return out


# --- fondo ---

def _weave(T_rgb, dpr, twill):
    """Azulejo de tela: trama y urdimbre; `twill` = sarga en diagonal (vaquero)."""
    n = 48
    pm, q = _pixmap(n, n, dpr)
    q.setRenderHint(QPainter.Antialiasing, False)
    q.fillRect(0, 0, n, n, _c(T_rgb))
    rnd = random.Random(5)
    for y in range(0, n, 3):
        for x in range(0, n, 3):
            up = ((x + y) // 3) % 4 < 2 if twill else ((x + y) // 3) % 2 == 0
            tone = color.mix(T_rgb, WHITE if up else BLACK, (0.06 if up else 0.13) + 0.07 * rnd.random())
            q.fillRect(x, y, 2 if up else 3, 3 if up else 2, _c(tone))
    q.end()
    return pm


def _scene(w, h, avail, T, light, dpr):
    pm, q = _pixmap(w, h, dpr)
    q.drawTiledPixmap(QRectF(0, 0, w, h), _weave(T["out"], dpr, True))
    cx, cy, rx, ry = avail / 2, stitch.CY * h, stitch.RX * avail, stitch.RY * h
    u = h / 720
    # doble pespunte del borde
    for inset, rgb in ((0.022, "hot"), (0.040, "done")):
        m = inset * h
        path = QPainterPath()
        path.addRoundedRect(QRectF(m, m, avail - 2 * m, h - 2 * m), m, m)
        _running(q, path, color.mix(T[rgb], T["out"], 0.4), 2.4 * u, 12 * u)
    hoop = QPainterPath()
    hoop.addEllipse(QPointF(cx, cy), rx, ry)
    # sombra del bastidor, tela tensa y luz en el centro
    q.setPen(Qt.NoPen)
    q.setBrush(_c(BLACK, 80))
    q.drawEllipse(QPointF(cx, cy + 14 * u), rx + 24 * u, ry + 22 * u)
    q.save()
    q.setClipPath(hoop)
    q.drawTiledPixmap(QRectF(cx - rx, cy - ry, 2 * rx, 2 * ry), _weave(T["cloth"], dpr, False))
    q.translate(cx, cy)
    q.scale(rx / ry, 1)
    g = QRadialGradient(0, -ry * 0.2, ry * 1.25)
    g.setColorAt(0, _c(WHITE, 24))
    g.setColorAt(0.65, _c(BLACK, 0))
    g.setColorAt(1, _c(BLACK, 90))
    q.fillRect(QRectF(-ry, -ry, 2 * ry, 2 * ry), g)
    q.restore()
    # aros de madera
    q.setBrush(Qt.NoBrush)
    for width, rgb, off, a in ((22, color.mix(WOOD, BLACK, 0.55), 2.5, 255), (18, WOOD, 0, 255),
                               (5, color.mix(WOOD, WHITE, 0.35), -4, 200), (2, color.mix(WOOD, BLACK, 0.45), 3, 180)):
        _pen(q, rgb, width * u, a)
        q.drawEllipse(QPointF(cx, cy + off * u), rx + 8 * u, ry + 8 * u)
    rnd = random.Random(3)
    for _ in range(30 if light else 80):  # vetas
        _pen(q, color.mix(WOOD, BLACK if rnd.random() < 0.6 else WHITE, 0.3), 1.0 * u, 150)
        d = rnd.uniform(2, 15) * u
        q.drawArc(QRectF(cx - rx - d, cy - ry - d, 2 * (rx + d), 2 * (ry + d)), rnd.randrange(5760), rnd.randint(80, 320))
    _running(q, _oval(cx, cy, rx - 14 * u, ry - 14 * u), color.mix(T["done"], T["cloth"], 0.45), 2.2 * u, 11 * u)
    # tornillo del bastidor
    top = cy - ry - 8 * u
    metal = (196, 190, 178)
    for dx in (-24, 8):
        q.setPen(Qt.NoPen)
        q.setBrush(_c(color.mix(WOOD, BLACK, 0.25)))
        q.drawRoundedRect(QRectF(cx + dx * u, top - 19 * u, 16 * u, 28 * u), 4 * u, 4 * u)
    _pen(q, color.mix(metal, BLACK, 0.3), 7 * u)
    q.drawLine(QPointF(cx - 30 * u, top - 10 * u), QPointF(cx + 34 * u, top - 10 * u))
    _pen(q, metal, 4 * u)
    q.drawLine(QPointF(cx - 30 * u, top - 11 * u), QPointF(cx + 34 * u, top - 11 * u))
    _pen(q, metal, 14 * u)
    q.drawPoint(QPointF(cx + 37 * u, top - 10 * u))
    q.end()
    return pm


def _oval(cx, cy, rx, ry):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def _needle(h, dpr):
    """Aguja en diagonal: punta en el centro del pixmap, ojo arriba a la derecha. (pixmap, ojo relativo)."""
    ln = 0.16 * h
    s = 2.2 * ln
    pm, q = _pixmap(s, s, dpr)
    tip = QPointF(s / 2, s / 2)
    d = QPointF(0.55, -0.835)
    n = QPointF(-d.y(), d.x()) * (0.022 * ln)
    body = QPainterPath(tip)
    body.quadTo(tip + d * ln * 0.3 + n * 1.3, tip + d * ln + n)
    body.quadTo(tip + d * ln * 1.08, tip + d * ln - n)
    body.quadTo(tip + d * ln * 0.3 - n * 1.3, tip)
    q.setBrush(_c(BLACK, 80))
    q.drawPath(body.translated(ln * 0.05, ln * 0.08))
    q.setBrush(_c((205, 212, 222)))
    q.drawPath(body)
    _pen(q, WHITE, max(1.0, ln * 0.012))
    q.drawLine(tip + d * ln * 0.08, tip + d * ln * 0.8)
    _pen(q, (45, 50, 62), max(1.0, ln * 0.017))
    q.drawLine(tip + d * ln * 0.86, tip + d * ln * 0.96)
    q.end()
    return pm, d * ln * 0.91


# --- letra ---

def _font(px):
    f = QFont("Segoe UI")
    f.setPixelSize(max(8, round(px)))
    f.setWeight(QFont.Black)
    f.setLetterSpacing(QFont.PercentageSpacing, 105)
    return f


def _hebras(px, rgb, dpr):
    """Textura de satén que se repite: hebras a 45° con brillo (una brocha por color)."""
    step = max(3, round(px * 0.052 * dpr))
    n = step * 8
    tile = QPixmap(n, n)
    tile.fill(_c(color.mix(rgb, BLACK, 0.34)))
    q = QPainter(tile)
    q.setRenderHint(QPainter.Antialiasing)
    rnd = random.Random(9)
    tones = [color.mix(rgb, WHITE, 0.25 * rnd.random()) for _ in range(8)]
    shine = [rnd.random() for _ in range(8)]
    for m in range(-1, 17):
        a, b = QPointF(m * step, 0), QPointF(m * step - n, n)
        _pen(q, tones[m % 8], step * 0.74)
        q.drawLine(a, b)
        t = 0.15 + 0.5 * shine[m % 8]
        _pen(q, WHITE, step * 0.22, 160)
        q.drawLine(a + (b - a) * t, a + (b - a) * (t + 0.22))
    q.end()
    brush = QBrush(tile)
    brush.setTransform(QTransform.fromScale(1 / dpr, 1 / dpr))
    return brush


def _satin(path, size, px, rgb, dpr):
    """Palabra bordada: sombra de relieve, hebras diagonales dentro de la letra y contorno a pespunte."""
    pm, q = _pixmap(*size, dpr)
    q.fillPath(path.translated(px * 0.025, px * 0.045), _c(BLACK, 150))
    q.fillPath(path, _hebras(px, rgb, dpr))
    q.strokePath(path, QPen(_c(color.mix(rgb, BLACK, 0.45)), max(1.0, px * 0.014)))
    q.end()
    return pm


def _chalk(path, size, px, dpr):
    """Palabra pendiente: marcada con tiza e hilván discontinuo."""
    pm, q = _pixmap(*size, dpr)
    q.fillPath(path, _c((186, 190, 204), 153))
    pen = QPen(_c(WHITE), max(1.2, px * 0.018))
    pen.setDashPattern([3.2, 2.4])
    q.strokePath(path, pen)
    q.end()
    return pm


def _word(st, text, px, rgb, T, dpr):
    """Caché (con tope) de una palabra: la tiza ya hecha; el satén se borda al usarlo por primera vez."""
    cache = st.setdefault("words", {})
    key = (text, round(px), rgb, T["done"], dpr)
    out = cache.get(key)
    if out is None:
        font = _font(px)
        fm = QFontMetricsF(font)
        adv = fm.horizontalAdvance(text)
        pad = PAD * px
        size = (adv + 2 * pad, fm.height() + 2 * pad)
        path = QPainterPath()
        path.addText(QPointF(pad, pad + fm.ascent()), font, text)
        if len(cache) >= 40:  # en 4K ~1,5 MB por palabra
            cache.clear()
        out = cache[key] = {"chalk": _chalk(path, size, px, dpr), "path": path, "size": size, "px": px,
                            "hot": rgb, "done": color.mix(T["done"], rgb, 0.12), "adv": adv}
    return out


def _thread_pm(word, kind, dpr):
    pm = word.get(kind + "_pm")
    if pm is None:
        pm = word[kind + "_pm"] = _satin(word["path"], word["size"], word["px"], word[kind], dpr)
    return pm


def _line(win, st, idx, w, h, T, dpr):
    """Composición de la línea idx, una vez: imágenes, sitios y tiempos."""
    key = ("line", idx, w, h, win.reserved, T["done"], T["hot"], dpr)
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
    rgb = color.legible(T["second"] if agent == "v2" else T["hot"], T["cloth"], 5.0)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)[:len(words)]
    words, bgs = words[:len(times)], bgs[:len(times)]
    avail = w - win.reserved
    maxw = 0.74 * avail
    px = stitch.SIZE * h
    fm = QFontMetricsF(_font(100))
    base = [fm.horizontalAdvance(x) / 100 * (0.7 if b else 1.0) for x, b in zip(words, bgs)]
    while True:  # como mucho 2 filas; si no caben, letra más pequeña
        widths = [b * px for b in base]
        rows = kinetic.wrap(widths, 0.27 * px, maxw)
        if (len(rows) <= 2 and max(widths, default=0) <= maxw) or px <= stitch.SIZE_MIN * h:
            break
        px = max(stitch.SIZE_MIN * h, px * 0.9)
    widest = max(widths, default=0)
    fit = min(1.0, maxw / widest) if widest else 1.0  # una palabra enorme se encoge, no se sale
    pms = [_word(st, x, px, rgb, T, dpr) for x in words]
    scale = [(0.7 if b else 1.0) * fit for b in bgs]
    widths = [pm["adv"] * s for pm, s in zip(pms, scale)]
    space = 0.27 * px
    rows = kinetic.wrap(widths, space, maxw)
    lh = 1.14 * px
    cap = QFontMetricsF(_font(100)).capHeight() / 100
    ascent = QFontMetricsF(_font(100)).ascent() / 100
    rest = [None] * len(words)  # (y de la hebra en la letra, sentido: -1 aguja arriba, 1 debajo)
    boxes = [None] * len(words)  # sitio de cada palabra (y desde el centro del bastidor)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = scale[i]
            pw, ph = pms[i]["size"][0] * s, pms[i]["size"][1] * s
            boxes[i] = QRectF(x - PAD * px * s, mid - ph / 2, pw, ph)
            em = px * s
            base = mid - ph / 2 + PAD * px * s + ascent * em
            below = len(rows) > 1 and r == len(rows) - 1
            rest[i] = (base, 1) if below else (base - cap * em, -1)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px, "pms": pms, "boxes": boxes, "times": times, "ends": ends, "scale": scale, "bgs": bgs,
                     "rgb": rgb, "rest": rest, "n": [stitch.stitches(x, px) for x in widths]}
    return out


def _sewn(p, pm, box, frac, alpha):
    """Los primeros `frac` de la palabra, con el borde en diagonal como las hebras."""
    if frac >= 1:
        p.setOpacity(alpha)
        p.drawPixmap(box, pm, QRectF(pm.rect()))
        return
    bands = 8
    slant = 0.5 * box.height()
    sw, sh = pm.width() / box.width(), pm.height() / box.height()
    bh = box.height() / bands
    p.setOpacity(alpha)
    for k in range(bands):  # cada banda llega un poco menos lejos: corte en diagonal
        cut = min(box.width(), frac * (box.width() + slant) - slant * k / bands)
        if cut > 0:
            y = box.y() + k * bh
            p.drawPixmap(QRectF(box.x(), y, cut, bh), pm, QRectF(0, k * bh * sh, cut * sw, bh * sh))


def _draw(p, L, pos, ox, oy, alpha, old):
    for i, box in enumerate(L["boxes"]):
        word = L["pms"][i]
        chalk, dpr = word["chalk"], word["chalk"].devicePixelRatio()
        r = box.translated(ox, oy)
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        a = alpha * (0.85 if L["bgs"][i] else 1.0)
        frac = stitch.sewn(tw, dur, L["n"][i])
        if frac < 1:
            p.setOpacity(a)
            p.drawPixmap(r, chalk, QRectF(chalk.rect()))
        if frac <= 0:
            continue
        hot_a = 0.0 if old else stitch.heat(tw, dur)
        if hot_a < 1:
            _sewn(p, _thread_pm(word, "done", dpr), r, frac, a)
        if hot_a > 0:
            _sewn(p, _thread_pm(word, "hot", dpr), r, frac, a * hot_a)


def _sew_point(L, i, frac, h):
    """(punto de la letra donde sale la hebra, punto de reposo de la punta, sentido) con la palabra i a `frac`."""
    box = L["boxes"][i]
    em = L["px"] * L["scale"][i]
    pad = PAD * em
    x = box.x() + pad + frac * (box.width() - 2 * pad)
    y, side = L["rest"][i]
    y += stitch.CY * h
    gap = 0.5 * em if side < 0 else 0.6 * em  # debajo deja sitio a las colas de g, j, p
    return QPointF(x, y), QPointF(x, y + side * gap), side


def _sewing(win, st, p, L, pos, h, dy, fade, light):
    """La aguja con su hebra, siempre fuera de las letras."""
    nd = stitch.needle(pos, L["times"], L["ends"])
    if nd is None:
        return
    i, hop, alpha = nd
    tw = pos - L["times"][i]
    dur = L["ends"][i] - L["times"][i]
    at, tip, side = _sew_point(L, i, stitch.sewn(tw, dur, L["n"][i]), h)
    lift = 0.0
    if 0 <= tw < dur and not light:  # sube y baja una vez por puntada
        lift = abs(math.sin(math.pi * tw / max(0.05, 0.92 * dur) * L["n"][i])) * 0.022 * h * (1 - hop)
    if hop > 0:
        e = hop * hop * (3 - 2 * hop)
        at2, tip2, side2 = _sew_point(L, i + 1, 1 / L["n"][i + 1], h)
        at += (at2 - at) * e
        tip += (tip2 - tip) * e
        if e >= 0.5:
            side = side2
        lift += math.sin(math.pi * hop) * 0.05 * h
    at += QPointF(0, dy)
    tip += QPointF(0.3 * lift, dy + side * lift)
    pm, eye = st["needle"][0 if side < 0 else 1]
    eye = tip + eye
    v = -side  # hacia dónde abre la hebra: 1 arriba, -1 abajo
    # hebra: de la última puntada al ojo, y un cabo suelto que cuelga
    path = QPainterPath(at)
    sway = 0.0 if light else math.sin(2.3 * pos) * 0.015 * h
    path.cubicTo(at + QPointF(0.04 * h, -0.01 * h * v), eye + QPointF(0.07 * h + sway, 0.02 * h * v), eye)
    path.cubicTo(eye + QPointF(-0.02 * h, -0.05 * h * v), eye + QPointF(0.09 * h, -0.04 * h * v - sway),
                 eye + QPointF(0.13 * h + sway, 0.01 * h * v))
    p.setOpacity(alpha * fade)
    p.setBrush(Qt.NoBrush)
    width = max(1.5, 0.0045 * h)
    if not light:
        _pen(p, BLACK, width, 90)
        p.drawPath(path.translated(2, 4))
    _pen(p, L["rgb"], width)
    p.drawPath(path)
    size = pm.width() / pm.devicePixelRatio()
    p.drawPixmap(QPointF(tip.x() - size / 2, tip.y() - size / 2), pm)


def _corners(win, st, p, now, h, avail, pos, T, dpr, light):
    size = 0.42 * h
    beat = 0.0 if light else stitch.pulse(now - win.beat_t)
    cache = st.setdefault("sprigs", {})
    m = 0.028 * h
    for k in range(4):
        stage = stitch.STAGES if light else stitch.growth(pos, k)
        pm = cache.get((k, stage))
        if pm is None:
            pm = cache[(k, stage)] = _sprig(size, k, stage / stitch.STAGES, T, dpr)
        x = avail - m - size if k % 2 else m
        y = h - 0.13 * h - size if k >= 2 else m
        s = 1 + (0.06 if k % 3 == 0 else 0.035) * beat
        if s > 1:  # el ramo brota desde su esquina
            ax, ay = x + (size if k % 2 else 0), y + (size if k >= 2 else 0)
            p.drawPixmap(QRectF(ax + (x - ax) * s, ay + (y - ay) * s, size * s, size * s), pm, QRectF(pm.rect()))
        else:
            p.drawPixmap(QPointF(x, y), pm)


def _garland(win, st, p, now, h, avail, T, dpr, light):
    """Drop: una guirnalda se borda de golpe siguiendo el bastidor."""
    d = stitch.drop(now - win.drop_t)
    if d is None:
        return
    upto, alpha = d
    bits = st.get("bits")
    if bits is None:
        bits = st["bits"] = _bloom_bits(h, T, dpr)
    n = 16 if light else 30
    cx, cy = avail / 2, stitch.CY * h
    for k in range(n):
        t = k / (n // 2) if k < n // 2 else (n - k) / (n // 2)  # las dos mitades bajan desde el tornillo
        if t > upto:
            continue
        a = -math.pi / 2 + 2 * math.pi * k / n
        born = max(0.0, now - win.drop_t - t * stitch.DROP_SEW)
        pop = 1.0 if light else min(1.0, born / 0.16) + 0.25 * stitch.pulse(born - 0.08)
        vistas.blit(p, bits[k % 4], cx + stitch.RX * avail * math.cos(a), cy + stitch.RY * h * math.sin(a),
                    max(0.2, pop), alpha)
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "stitch")
    light = win.quality.light
    T = stitch.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, dpr, win.reserved, T["cloth"], T["hot"], light)
    if st.get("key") != key:
        st.clear()
        st["key"] = key
        st["scene"] = _scene(w, h, avail, T, light, dpr)
        pm, eye = _needle(h, dpr)  # normal (encima) y volteada (debajo)
        flip = pm.transformed(QTransform.fromScale(1, -1))
        flip.setDevicePixelRatio(dpr)
        st["needle"] = ((pm, eye), (flip, QPointF(eye.x(), -eye.y())))
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, st["scene"])
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    pos = win.position() if win.snap else 0.0
    _corners(win, st, p, now, h, avail, pos, T, dpr, light)
    _garland(win, st, p, now, h, avail, T, dpr, light)
    p.setOpacity(1.0)
    message = color.legible(T["hot"], T["cloth"])
    if vistas.status(win, p, message):
        return
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    cy = stitch.CY * h
    age = pos - win.lines[idx][0]
    out = stitch.slide(age) if idx > 0 else None
    if out:  # la línea anterior se va hacia arriba con la tela
        L = _line(win, st, idx - 1, w, h, T, dpr)
        _draw(p, L, pos, 0, cy + out[0] * h, out[1], True)
    if lyrics.words(win.lines[idx][1]):
        L = _line(win, st, idx, w, h, T, dpr)
        dy, a = stitch.enter(age)
        _draw(p, L, pos, 0, cy + dy * h, a, False)
        _sewing(win, st, p, L, pos, h, dy * h, a, light)
    p.setOpacity(1.0)

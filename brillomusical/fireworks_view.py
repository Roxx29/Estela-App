"""Fuegos (pintura): cielo y colinas horneados, cohetes, estallidos con chispas en caché y letra encima.

Orden: cielo → resplandores → estrellas fugaces del golpe y del drop → chispas → colinas y su reflejo → letra.
"""
import math
import random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from . import color, effects, fireworks as fw, kinetic, lyrics, vistas

WHITE = (255, 255, 255)
NIGHT = (5, 6, 18)
EMBER = (255, 138, 60)


def _pixmap(w, h, dpr, fill=Qt.transparent):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(fill)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _capped(st, name, key, make, cap):
    cache = st.setdefault(name, {})
    out = cache.get(key)
    if out is None:
        if len(cache) >= cap:
            cache.clear()
        out = cache[key] = make()
    return out


def _dot(st, rgb, r, dpr):
    """Chispa: núcleo casi blanco y halo de color."""
    def make():
        s = 6 * r
        pm, q = _pixmap(s, s, dpr)
        g = QRadialGradient(s / 2, s / 2, s / 2)
        g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.85)))
        g.setColorAt(0.28, QColor(*color.mix(rgb, WHITE, 0.2), 235))
        g.setColorAt(0.45, QColor(*rgb, 80))
        g.setColorAt(1, QColor(*rgb, 0))
        q.setBrush(g)
        q.drawEllipse(QRectF(0, 0, s, s))
        q.end()
        return pm
    return _capped(st, "dots", (rgb, round(r * 4), dpr), make, 48)


def _halo(st, rgb, radius, dpr):
    def make():
        pm, q = _pixmap(2 * radius, 2 * radius, dpr)
        g = QRadialGradient(radius, radius, radius)
        g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.3), 120))
        g.setColorAt(0.35, QColor(*rgb, 55))
        g.setColorAt(1, QColor(*rgb, 0))
        q.setBrush(g)
        q.drawEllipse(QRectF(0, 0, 2 * radius, 2 * radius))
        q.end()
        return pm
    return _capped(st, "halos", (rgb, round(radius), dpr), make, 8)


# --- fondo ---

def _ridge(w, h, base, amp, seed, freq):
    pts = []
    for k in range(121):
        x = k / 120
        n = 0.8 * effects.noise(x * freq + seed) + 0.2 * effects.noise(x * freq * 5 + seed)
        pts.append(QPointF(x * w, h * (base - amp * n)))
    return pts


def _scene(st, w, h, c, light, dpr):
    """(cielo, colinas con ventanitas, crestas, estrellas que titilan)."""
    sky, q = _pixmap(w, h, dpr, QColor(*NIGHT))
    g = QLinearGradient(0, 0, 0, 0.86 * h)
    g.setColorAt(0, QColor(*NIGHT))
    g.setColorAt(0.55, QColor(*color.mix(NIGHT, c[3], 0.10)))
    g.setColorAt(1, QColor(*color.mix(NIGHT, c[0], 0.30)))
    q.fillRect(QRectF(0, 0, w, h), g)
    rnd = random.Random(7)
    for _ in range(90 if light else 220):
        y = rnd.random() ** 1.3 * 0.76 * h
        q.setBrush(QColor(225, 232, 255, rnd.randint(40, 190)))
        r = 0.6 if rnd.random() < 0.92 else 1.2
        q.drawEllipse(QPointF(rnd.uniform(0, w), y), r, r)
    q.end()
    top = 0.70  # las colinas solo ocupan la franja de abajo
    hills, q = _pixmap(w, h * (1 - top), dpr)
    q.translate(0, -top * h)
    ridges = []
    for base, amp, seed, freq, shade in ((0.845, 0.085, 3, 4.0, 0.16), (0.925, 0.075, 31, 6.0, 0.055)):
        pts = _ridge(w, h, base, amp, seed, freq)
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        path.lineTo(w, h)
        path.lineTo(0, h)
        q.setBrush(QColor(*color.mix((2, 3, 9), c[0], shade)))
        q.drawPath(path)
        q.setPen(QPen(QColor(*color.mix(NIGHT, c[0], 0.55), 120), 1.0))
        q.drawPolyline(pts)
        q.setPen(Qt.NoPen)
        ridges.append(pts)
        for _ in range(26):  # ventanas del pueblo, en grupos
            x = (rnd.choice((0.12, 0.3, 0.68, 0.87)) + rnd.gauss(0, 0.035)) * w
            k = max(0, min(119, int(x / w * 120)))
            y = pts[k].y() + rnd.uniform(0.008, 0.045) * h
            q.setBrush(QColor(255, rnd.randint(185, 225), 120, rnd.randint(70, 190)))
            q.drawRect(QRectF(x, y, 3.0, 3.6))
    q.end()
    stars = [(rnd.uniform(0, w), rnd.random() * 0.55 * h, rnd.uniform(0, 6.3), rnd.uniform(1.2, 2.6))
             for _ in range(0 if light else 18)]
    return sky, hills, top * h, ridges, stars


def _rim(st, w, h, ridges, y_top, rgb, dpr):
    """Las crestas de las colinas iluminadas en un color, para reflejar cada estallido."""
    def make():
        pm, q = _pixmap(w, 0.19 * h, dpr)
        q.translate(0, -y_top)
        for pts, k in zip(ridges, (1.0, 0.65)):
            for width, a in ((9, 30), (4, 60), (1.6, 230)):
                q.setPen(QPen(QColor(*color.mix(rgb, WHITE, 0.25), round(a * k)), width))
                q.drawPolyline([QPointF(pt.x(), pt.y() + width / 2) for pt in pts])
        q.end()
        return pm
    return _capped(st, "rims", (rgb, w, h, dpr), make, 6)


# --- letra ---

def _word_pm(st, text, px, rgb, dpr):
    """Palabra con contorno oscuro (se lee sobre las chispas)."""
    def make():
        font = QFont("Segoe UI")
        font.setPixelSize(max(8, round(px)))
        font.setWeight(QFont.Bold)
        fm = QFontMetricsF(font)
        pad = round(0.1 * px) + 3
        pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        at = QPointF(pad, pad + fm.ascent())
        for r, a in ((0.055 * px, 34), (0.028 * px, 70)):
            q.setPen(QColor(2, 2, 10, a))
            for k in range(8):
                q.drawText(at + QPointF(r * math.cos(k * 0.785), r * math.sin(k * 0.785) + 0.02 * px), text)
        q.setPen(QColor(*rgb))
        q.drawText(at, text)
        q.end()
        return pm
    return _capped(st, "pms", (text, round(px), rgb, dpr), make, 90)


def _line(win, st, idx, w, h, c, dpr):
    """Composición de la línea idx, una vez: imágenes, cajas, colores y tiempos."""
    def make():
        words = lyrics.words(win.lines[idx][1])
        model = win.model[idx] if 0 <= idx < len(win.model) else None
        agent = model["agent"] if model else None
        bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
        start = win.lines[idx][0]
        nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
        end = model["end"] if model and model.get("end", 0) > start else nxt
        times = lyrics.word_times(win.lines, idx)
        hues = [c[(3 if agent == "v2" else (idx + i) % 3)] for i in range(len(words))]
        inks = [color.mix(x, WHITE, 0.30) for x in hues]
        avail = w - win.reserved
        px = fw.SIZE * h
        while True:  # 2 filas; si no caben, letra más pequeña (mínimo: hasta 3)
            pms = [_word_pm(st, t, px, k, dpr) for t, k in zip(words, inks)]
            pad = round(0.1 * px) + 3
            scale = [0.74 if b else 1.0 for b in bgs]
            widths = [(pm.width() / dpr - 2 * pad) * s for pm, s in zip(pms, scale)]
            space = 0.27 * px
            rows = kinetic.wrap(widths, space, 0.84 * avail)
            widest = max(widths, default=0)
            if (len(rows) <= 2 and widest <= 0.84 * avail) or px <= fw.SIZE_MIN * h:
                break
            px = max(fw.SIZE_MIN * h, px * 0.88)
        fit = min(1.0, 0.9 * avail / widest) if widest else 1.0
        fit *= min(1.0, 0.5 * h / max(1.0, 1.18 * px * len(rows)))  # línea larguísima: nada se sale
        if fit < 1:
            widths, scale, space = [x * fit for x in widths], [s * fit for s in scale], space * fit
            rows = kinetic.wrap(widths, space, 0.84 * avail)
        lh = 1.18 * px * fit
        boxes = [None] * len(words)  # (cx, cy, ancho, alto) de cada palabra
        for r, row in enumerate(rows):
            x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
            cy = fw.LINE_Y * h + (r - (len(rows) - 1) / 2) * lh
            for i in row:
                s = scale[i]
                boxes[i] = (x + widths[i] / 2, cy, pms[i].width() / dpr * s, pms[i].height() / dpr * s)
                x += widths[i] + space
        n = min(len(words), len(times))
        ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(n)]
        return {"words": words, "px": px, "pms": pms, "boxes": boxes[:n], "times": times[:n], "ends": ends,
                "hues": hues, "bgs": bgs, "start": start, "idx": idx}
    return _capped(st, "lines", (idx, w, h, win.reserved, c[0], dpr), make, 6)


# --- pólvora ---

def _bursts(win, st, p, now, w, h, lines, pos, light):
    """Todos los estallidos vivos: (x, y, R, edad, color, semilla, chispas, fuerza), el más nuevo primero."""
    out = []
    avail = w - win.reserved
    n = 24 if light else 64
    for L in lines:
        for i, t in enumerate(L["times"]):
            tw = pos - t
            if 0 <= tw < fw.LIFE:
                x, y, ww, _ = L["boxes"][i]
                bg = L["bgs"][i]
                radius = min(0.27 * h, max(0.17 * h, 0.72 * ww)) * (0.6 if bg else 1.0)
                out.append((x, y, radius, tw, L["hues"][i], (L["idx"] * 97 + i) % 251, n // 2 if bg else n, 1.0))
    c = st["tones"]
    beats = st.setdefault("beats", [])
    if 0 <= now - win.beat_t < fw.BEAT_LIFE and (not beats or beats[-1][0] != win.beat_t):
        beats.append((win.beat_t, st.get("count", 0)))
        st["count"] = st.get("count", 0) + 1
    beats[:] = [b for b in beats if 0 <= now - b[0] < fw.BEAT_LIFE][-3:]
    for t0, k in beats:  # estallidos lejanos: pequeños, arriba, repartidos
        x = ((0.13 + k * 0.382) % 0.9 + 0.05) * avail
        y = (0.09 + (k * 0.618) % 1.0 * 0.19) * h
        out.append((x, y, (0.07 + 0.025 * (k % 3)) * h, now - t0, c[k % 4], 300 + k % 17, 14 if light else 30, 0.6))
    for k, (delay, (fx, fy)) in enumerate(zip(fw.DROP_DELAYS, fw.DROP_AT)):
        age = now - win.drop_t - delay
        if 0 <= age < fw.LIFE:
            out.append((fx * avail, fy * h, 0.27 * h, age, c[k], 400 + k, 34 if light else 96, 1.0))
    out.sort(key=lambda b: b[3])
    return out


def _sparks(st, p, h, bursts, light, dpr, band):
    budget = fw.MAX_LIGHT if light else fw.MAX_SPARKS
    u = h / 720
    trails = {}
    heads = []
    for x, y, radius, age, rgb, seed, n, power in bursts:
        alpha = fw.fade(age) * (0.55 + 0.45 * power)
        if alpha <= 0.02 or budget <= 0:
            continue
        sprites = [_dot(st, rgb, r * u * (0.6 + 0.4 * power) * (1.4 if light else 1.0), dpr) for r in (1.5, 2.3, 3.0)]
        parts = fw.spray(seed, n)[:budget]
        budget -= len(parts)
        for k, (dx, dy, size) in enumerate(parts):
            sx, sy = fw.spark(dx, dy, age)
            a = alpha
            if age > 0.7 and (k + int(age * 9)) % 4 == 0:  # chisporroteo al apagarse
                a *= 0.3
            sx, sy = x + sx * radius, y + sy * radius
            if band.contains(sx, sy):  # tras la letra las chispas se apartan
                a *= 0.35
            heads.append((sprites[size], sx, sy, a))
            if age < 1.0 and (size or light):
                tx, ty = fw.spark(dx, dy, max(0.0, age - (0.07 if light else 0.11)))
                trails.setdefault((rgb, int(a * 3.99)), []).append(QLineF(x + tx * radius, y + ty * radius, sx, sy))
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing, False)
    for (rgb, level), lines in trails.items():
        p.setPen(QPen(QColor(*rgb, 45 + 45 * level), max(1.0, 1.5 * u)))
        p.drawLines(lines)
    p.setRenderHint(QPainter.Antialiasing)
    for pm, x, y, a in heads:
        half = pm.width() / dpr / 2
        p.setOpacity(a)
        p.drawPixmap(QPointF(x - half, y - half), pm)


def _rockets(st, p, h, lines, pos, light, dpr):
    u = h / 720
    for L in lines:
        for i, t in enumerate(L["times"]):
            gap = t - L["times"][i - 1] if i else 9
            rise = fw.RISE if gap > 0.15 else 0.35
            prog = fw.rocket(pos - t, rise)
            if prog is None or L["bgs"][i]:
                continue
            x, y, _, _ = L["boxes"][i]
            lean = (((L["idx"] * 7 + i * 13) % 11) - 5) * 0.012 * h
            rgb = L["hues"][i]
            y0 = 0.90 * h

            def at(f):
                return QPointF(x + lean * (1 - f) ** 2 + 2.5 * u * math.sin(f * 23 + i), y0 + (y - y0) * f)

            p.setOpacity(1.0)
            if not light:  # estela: tramos cada vez más tenues
                prev = at(prog)
                for k in range(1, 9):
                    nxt = at(max(0.0, prog - 0.035 * k))
                    p.setPen(QPen(QColor(*color.mix((255, 226, 170), rgb, k / 9), 230 - 26 * k), (4.2 - 0.4 * k) * u))
                    p.drawLine(prev, nxt)
                    prev = nxt
            pm = _dot(st, rgb, 3.6 * u, dpr)
            head = at(prog)
            half = pm.width() / dpr / 2
            p.drawPixmap(head - QPointF(half, half), pm)


def _embers(st, p, h, L, age, dpr):
    """La línea anterior cae como brasas."""
    u = h / 720
    dot = _dot(st, EMBER, 1.8 * u, dpr)
    text = fw.fall(age)
    k = age / fw.EMBERS
    if not 0 <= k < 1:
        return
    for i in range(len(L["boxes"])):
        x, y, ww, hh = L["boxes"][i]
        if text:
            dy, a = text
            hot = _word_pm(st, L["words"][i], L["px"], EMBER, dpr)
            p.setOpacity(a)
            p.drawPixmap(QRectF(x - ww / 2, y - hh / 2 + dy * h, ww, hh), hot, QRectF(hot.rect()))
        p.setOpacity((1 - k) ** 1.5)  # brasas: por debajo de la fila, sin tapar la nueva
        for j, (dx, ddy, _) in enumerate(fw.spray(500 + i, 10)):
            fall = h * (0.03 + (0.10 + 0.04 * (j % 3)) * k * (1 + k))
            p.drawPixmap(QPointF(x + dx * ww * 0.55, y + hh * 0.3 + ddy * hh * 0.2 + fall), dot)


def _words(win, st, p, pos, L, dpr):
    appear = min(1.0, max(0.0, (pos - L["start"] - 0.15) / 0.35))  # deja sitio a las brasas
    cur = None
    for i, t in enumerate(L["times"]):
        tw = pos - t
        a, heat, scale = fw.word(tw, L["ends"][i] - t)
        x, y, ww, hh = L["boxes"][i]
        rect = QRectF(x - ww * scale / 2, y - hh * scale / 2, ww * scale, hh * scale)
        if tw < 0:
            pale = _word_pm(st, L["words"][i], L["px"], (214, 220, 255), dpr)
            p.setOpacity(a * (0.35 + 0.65 * appear))
            p.drawPixmap(rect, pale, QRectF(pale.rect()))
        elif tw < L["ends"][i] - t and not L["bgs"][i]:
            cur = (i, rect, a, heat, tw)
        else:
            _hot(st, p, L, i, rect, a * (0.8 if L["bgs"][i] else 1.0), heat, dpr)
    if cur:
        i, rect, a, heat, tw = cur
        if not win.quality.light:
            p.setOpacity(1.0)
            win.finish.draw_bloom(p, L["pms"][i], rect, L["hues"][i], min(1.0, 0.3 + tw * 4), 1.3)
        _hot(st, p, L, i, rect, a, heat, dpr)
        u = rect.height() * 0.045  # barra de chispa bajo la que suena: se llena mientras dura
        done = min(1.0, tw / max(0.05, L["ends"][i] - L["times"][i]))
        x0, y0, length = rect.left() + rect.width() * 0.1, rect.bottom() - u * 2, rect.width() * 0.8
        p.setOpacity(1.0)
        p.setPen(QPen(QColor(*L["hues"][i]), max(2.0, u), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x0, y0), QPointF(x0 + length * done, y0))
        dot = _dot(st, L["hues"][i], max(1.5, u * 0.9), dpr)
        half = dot.width() / dpr / 2
        p.drawPixmap(QPointF(x0 + length * done - half, y0 - half), dot)


def _hot(st, p, L, i, rect, a, heat, dpr):
    """La palabra escrita: color, con el blanco incandescente encima mientras está caliente."""
    pm = L["pms"][i]
    p.setOpacity(a)
    p.drawPixmap(rect, pm, QRectF(pm.rect()))
    if heat > 0.01:
        white = _word_pm(st, L["words"][i], L["px"], (255, 252, 240), dpr)
        p.setOpacity(a * heat)
        p.drawPixmap(rect, white, QRectF(white.rect()))


def paint(win, p, now, w, h):
    st = vistas.state(win, "fireworks")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    c = st["tones"] = fw.tones(tuple(win.rgb))
    key = (w, h, c[0], win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(st, w, h, c, light, dpr)
    sky, hills, y_top, ridges, stars = st["scene"]
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, sky)
    for x, y, phase, speed in stars:
        pm = _dot(st, (170, 190, 255), 1.6, dpr)
        p.setOpacity(0.5 + 0.5 * math.sin(speed * now + phase))
        p.drawPixmap(QPointF(x - 4.8, y - 4.8), pm)

    message = color.legible(c[0], NIGHT)
    quiet = not win.snap or win.snap["ad"] or not win.lines or win.in_gap()
    pos = win.position()
    idx = -1 if quiet else win.line_index(pos)
    lines, upcoming, L, old = [], [], None, None
    if not quiet:
        if idx >= 0 and lyrics.words(win.lines[idx][1]):
            L = _line(win, st, idx, w, h, c, dpr)
        if idx > 0 and lyrics.words(win.lines[idx - 1][1]):
            old = _line(win, st, idx - 1, w, h, c, dpr)
        if idx + 1 < len(win.lines) and win.lines[idx + 1][0] - pos < fw.RISE + 0.1 \
                and lyrics.words(win.lines[idx + 1][1]):
            upcoming = [_line(win, st, idx + 1, w, h, c, dpr)]
        lines = [x for x in (L, old) if x]

    bursts = _bursts(win, st, p, now, w, h, lines, pos, light)
    p.setRenderHint(QPainter.Antialiasing)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    lit = [b for b in bursts if b[6] > 1 and fw.fade(b[3], 0.9) > 0.05][:1 if light else 2]
    for x, y, _, age, rgb, _, _, power in [] if light else lit:  # el cielo se enciende alrededor
        halo = _halo(st, rgb, 0.23 * h, dpr)
        p.setOpacity(fw.fade(age, 0.9) * min(1.0, age * 12) * 0.75 * power)
        half = halo.width() / dpr / 2
        p.drawPixmap(QPointF(x - half, y - half), halo)
    band = QRectF()  # zona que ocupa la letra
    for x, y, ww, hh in L["boxes"] if L else []:
        band = band.united(QRectF(x - ww / 2, y - hh / 2, ww, hh))
    if L:
        band.adjust(-0.03 * h, -0.02 * h, 0.03 * h, 0.02 * h)
    _sparks(st, p, h, bursts, light, dpr, band)
    _rockets(st, p, h, lines[:1] + upcoming if L else upcoming, pos, light, dpr)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)

    p.setOpacity(1.0)
    p.drawPixmap(QPointF(0, y_top), hills)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for x, _, _, age, rgb, _, _, power in lit:  # reflejo de cada estallido en las crestas
        rim = _rim(st, w, h, ridges, y_top, rgb, dpr)
        half = 0.24 * w
        strip = round(2 * half / 12)
        glow = fw.fade(age, 1.1) * min(1.0, age * 12) * power
        for k in range(12):  # ventana suave: el reflejo se apaga hacia los lados sin cortes
            a = round(x - half) + k * strip
            if -strip < a < w:
                p.setOpacity(glow * math.sin(math.pi * (k + 0.5) / 12) ** 2)
                p.drawPixmap(QPointF(a, round(y_top)), rim, QRectF(a * dpr, 0, strip * dpr, rim.height()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)

    if vistas.status(win, p, message):
        return
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if old:
        _embers(st, p, h, old, pos - win.lines[idx][0], dpr)
    if L:
        _words(win, st, p, pos, L, dpr)
    p.setOpacity(1.0)

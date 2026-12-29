"""Fuegos (pintura): cielo y colinas horneados, cohetes, estallidos con chispas en caché y letra encima.

Orden: cielo → resplandores → chispas y cohetes → palmera del drop → humo → colinas y su reflejo → público → letra.
Los estallidos van por encima de la línea (nunca detrás de la palabra que suena). El cambio de línea usa el cruce
común de arc (pair/crossfade/seek_fade): la vieja sale con sus propios pixmaps, ya horneados.
"""
import math
import random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QTransform)

from . import arc, color, effects, fireworks as fw, lyrics, vinyl, vistas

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
        if len(cache) >= cap:  # nunca clear() entero: se va la más antigua
            cache.pop(next(iter(cache)))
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
    """Capas con margen m para la cámara: cielo (lejos), colinas con el pueblo (cerca), público (delante),
    humo (estribillo y final), velo de lectura y destello del drop."""
    m = math.ceil(0.024 * max(w, h))
    sky, q = _pixmap(w + 2 * m, h + 2 * m, dpr, QColor(*NIGHT))
    q.translate(m, m)
    g = QLinearGradient(0, 0, 0, 0.86 * h)
    g.setColorAt(0, QColor(*NIGHT))
    g.setColorAt(0.55, QColor(*color.mix(NIGHT, c[3], 0.06)))  # el cielo nunca teñido por encima de 0,15
    g.setColorAt(1, QColor(*color.mix(NIGHT, c[0], 0.10)))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), g)
    rnd = random.Random(7)
    for _ in range(90 if light else 220):
        y = rnd.random() ** 1.3 * 0.76 * h
        q.setBrush(QColor(225, 232, 255, rnd.randint(40, 190)))
        r = 0.6 if rnd.random() < 0.92 else 1.2
        q.drawEllipse(QPointF(rnd.uniform(-m, w + m), y), r, r)
    q.end()
    top = 0.70  # las colinas solo ocupan la franja de abajo
    hills, q = _pixmap(w + 2 * m, h * (1 - top) + m, dpr)
    q.translate(m, -top * h)
    ridges = []
    for base, amp, seed, freq, shade in ((0.845, 0.085, 3, 4.0, 0.16), (0.925, 0.075, 31, 6.0, 0.055)):
        pts = [QPointF(pt.x() - m, pt.y()) for pt in _ridge(w + 2 * m, h, base, amp, seed, freq)]
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        path.lineTo(w + m, h + m)
        path.lineTo(-m, h + m)
        q.setBrush(QColor(*color.mix((2, 3, 9), c[0], shade)))
        q.drawPath(path)
        q.setPen(QPen(QColor(*color.mix(NIGHT, c[0], 0.55), 120), 1.0))
        q.drawPolyline(pts)
        q.setPen(Qt.NoPen)
        ridges.append(pts)
        for _ in range(26):  # ventanas del pueblo, en grupos
            x = (rnd.choice((0.12, 0.3, 0.68, 0.87)) + rnd.gauss(0, 0.035)) * w
            k = max(0, min(119, int((x + m) / (w + 2 * m) * 120)))
            y = pts[k].y() + rnd.uniform(0.008, 0.045) * h
            q.setBrush(QColor(255, rnd.randint(185, 225), 120, rnd.randint(70, 190)))
            q.drawRect(QRectF(x, y, 3.0, 3.6))
    q.end()
    stars = [(rnd.uniform(0, w), rnd.random() * 0.55 * h, rnd.uniform(0, 6.3), rnd.uniform(1.2, 2.6))
             for _ in range(0 if light else 18)]
    out = {"sky": sky, "hills": hills, "y_top": top * h, "ridges": ridges, "stars": stars, "m": m}
    if light:
        return out
    crowd = []  # público en silueta: brazos abajo y brazos arriba (se cruzan con la fuerza de la canción)
    ch = 0.13 * h
    for up in (False, True):
        pm, q = _pixmap(w + 2 * m, ch + m, dpr)
        q.translate(m, 0)
        r2 = random.Random(5)
        people = QPainterPath()
        x = -m
        while x < w + m:
            hr = r2.uniform(0.016, 0.022) * h
            y = ch - r2.uniform(0.035, 0.07) * h
            if up and r2.random() < 0.55:  # brazo (o los dos) en alto
                for side in ((-1, 1) if r2.random() < 0.4 else (r2.choice((-1, 1)),)):
                    arm = QPainterPath()
                    arm.addRoundedRect(QRectF(-0.28 * hr, -3.6 * hr, 0.56 * hr, 3.8 * hr), 0.28 * hr, 0.28 * hr)
                    t = QTransform().translate(x + side * 1.1 * hr, y + 1.6 * hr).rotate(side * r2.uniform(8, 28))
                    people.addPath(t.map(arm))
            people.addEllipse(QPointF(x, y), hr * 0.85, hr)
            people.addRoundedRect(QRectF(x - 1.5 * hr, y + 1.1 * hr, 3 * hr, ch), 1.2 * hr, 1.2 * hr)
            x += r2.uniform(2.2, 3.4) * hr
        people.setFillRule(Qt.WindingFill)  # las figuras se solapan: unión, sin huecos
        people = people.simplified()
        q.fillPath(people.translated(0, -0.0025 * h), QColor(*color.mix(NIGHT, c[0], 0.6), 150))  # contraluz
        q.fillPath(people, QColor(1, 1, 5))
        q.end()
        crowd.append(pm)
    smoke, q = _pixmap(w + 2 * m, 0.62 * h, dpr)
    r3 = random.Random(9)
    for _ in range(34):  # humo de la pólvora: manchas suaves arriba
        x, y, r = r3.uniform(0, w + 2 * m), r3.uniform(0.04, 0.5) * h, r3.uniform(0.06, 0.16) * h
        sg = QRadialGradient(x, y, r)
        sg.setColorAt(0, QColor(*color.mix((150, 150, 170), c[r3.randrange(4)], 0.25), 60))
        sg.setColorAt(1, QColor(150, 150, 170, 0))
        q.setBrush(sg)
        q.drawEllipse(QPointF(x, y), r, r)
    q.end()
    veil, q = _pixmap(w, h, dpr)
    vg = QRadialGradient(w / 2, fw.LINE_Y * h, 0.5 * w)
    vg.setColorAt(0, QColor(*NIGHT, 235))
    vg.setColorAt(0.6, QColor(*NIGHT, 150))
    vg.setColorAt(1, QColor(*NIGHT, 0))
    q.translate(w / 2, fw.LINE_Y * h)
    q.scale(1, 0.42)
    q.translate(-w / 2, -fw.LINE_Y * h)
    q.fillRect(QRectF(-w, -2 * h, 3 * w, 6 * h), vg)
    q.end()
    lake, q = _pixmap(w + 2 * m, 0.05 * h, dpr)  # lago al pie de las colinas: franja oscura con brillo
    lg = QLinearGradient(0, 0, 0, 0.05 * h)
    lg.setColorAt(0, QColor(*color.mix((3, 5, 14), c[0], 0.10), 235))
    lg.setColorAt(1, QColor(2, 3, 9, 255))
    q.fillRect(QRectF(0, 0, w + 2 * m, 0.05 * h), lg)
    q.setPen(QPen(QColor(*color.mix(NIGHT, fw.GOLD, 0.4), 90), 1.0))
    q.drawLine(QPointF(0, 0.5), QPointF(w + 2 * m, 0.5))
    q.end()
    flash, q = _pixmap(w, 0.34 * h, dpr)  # destello del drop: solo el cielo, nunca la zona de la letra
    fg = QLinearGradient(0, 0, 0, 0.34 * h)
    fg.setColorAt(0, QColor(255, 244, 220, 255))
    fg.setColorAt(1, QColor(255, 244, 220, 0))
    q.fillRect(QRectF(0, 0, w, 0.34 * h), fg)
    q.end()
    out.update(crowd=crowd, smoke=smoke, veil=veil, flash=flash, lake=lake)
    return out


def _rim(st, w, h, ridges, y_top, rgb, dpr, m):
    """Las crestas de las colinas iluminadas en un color, para reflejar cada estallido (con el margen m)."""
    def make():
        pm, q = _pixmap(w + 2 * m, 0.19 * h, dpr)
        q.translate(m, -y_top)
        for pts, k in zip(ridges, (1.0, 0.65)):
            for width, a in ((9, 30), (4, 60), (1.6, 230)):
                q.setPen(QPen(QColor(*color.mix(rgb, WHITE, 0.25), round(a * k)), width))
                q.drawPolyline([QPointF(pt.x(), pt.y() + width / 2) for pt in pts])
        q.end()
        return pm
    return _capped(st, "rims", (rgb, w, h, dpr), make, 6)


# --- letra ---

def _pad(px):
    """Margen del pixmap de palabra: deja sitio a las tildes de las mayúsculas (Á, É, Ñ)."""
    return max(6, math.ceil(0.22 * px))


def _word_pm(st, text, px, rgb, dpr):
    """Palabra con contorno oscuro (se lee sobre las chispas)."""
    def make():
        font = QFont("Segoe UI")
        font.setPixelSize(max(8, round(px)))
        font.setWeight(QFont.Bold)
        fm = QFontMetricsF(font)
        pad = _pad(px)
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


def _hues(win, idx, c, n):
    """Color de cada palabra de la línea idx (la voz v2, siempre la segunda voz)."""
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    return [c[(3 if agent == "v2" else (idx + i) % 3)] for i in range(n)]


def _line(win, st, idx, w, h, c, dpr):
    """Composición de la línea idx, una vez: imágenes, cajas, colores y tiempos."""
    def make():
        words = lyrics.words(win.lines[idx][1])
        model = win.model[idx] if 0 <= idx < len(win.model) else None
        bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
        start = win.lines[idx][0]
        nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
        end = model["end"] if model and model.get("end", 0) > start else nxt
        times = lyrics.word_times(win.lines, idx)
        hues = _hues(win, idx, c, len(words))
        inks = [color.mix(x, WHITE, 0.30) for x in hues]
        avail = w - win.reserved
        px = fw.SIZE * h
        maxw = 0.84 * avail
        while True:  # 1 o 2 filas partidas al 55 % sin palabra huérfana; si no caben, letra un 8 % menor
            pms = [_word_pm(st, t, px, k, dpr) for t, k in zip(words, inks)]
            pad = _pad(px)
            scale = [0.74 if b else 1.0 for b in bgs]
            widths = [(pm.width() / dpr - 2 * pad) * s for pm, s in zip(pms, scale)]
            space = 0.27 * px
            rows = vinyl.split_rows(widths, space, maxw)
            if rows is not None or px <= fw.SIZE_MIN * h:
                break
            px = max(fw.SIZE_MIN * h, px * 0.92)
        fit = 1.0
        if rows is None:  # ni con la letra mínima: se encoge todo para que nada se salga
            total = sum(widths) + space * max(0, len(widths) - 1)
            fit = min(1.0, 2 * maxw / max(1.0, total), maxw / max(1.0, max(widths, default=1.0)))
            widths, scale, space = [x * fit for x in widths], [s * fit for s in scale], space * fit
            rows = vinyl.split_rows(widths, space, maxw) or [list(range(len(words)))]
        lh = 1.10 * px * fit
        boxes = [None] * len(words)  # (cx, cy, ancho, alto) de cada palabra
        for r, row in enumerate(rows):
            x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
            cy = fw.LINE_Y * h + (r - (len(rows) - 1) / 2) * lh
            for i in row:
                s = scale[i]
                boxes[i] = (x + widths[i] / 2, cy, pms[i].width() / dpr * s, pms[i].height() / dpr * s)
                x += widths[i] + space
        top = min((y - 0.5 * px * fit for _, y, _, _ in boxes), default=fw.LINE_Y * h)
        bursts = []  # dónde estalla el cohete de cada palabra: por encima de la línea, nunca detrás
        for i, (x, _, ww, _) in enumerate(boxes):
            r = min(0.19 * h, max(0.12 * h, 0.55 * ww)) * (0.6 if bgs[i] else 1.0)
            bx = min(0.9 * avail, max(0.1 * avail, x + (effects.jit(idx * 7 + i) - 0.5) * 0.06 * h))
            bursts.append((bx, max(0.09 * h, top - 0.06 * h - 0.55 * r), r))
        n = min(len(words), len(times))
        ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(n)]
        return {"words": words, "px": px, "pms": pms, "boxes": boxes[:n], "times": times[:n], "ends": ends,
                "hues": hues, "bgs": bgs, "start": start, "idx": idx, "bursts": bursts[:n], "inks": inks}
    return _capped(st, "lines", (idx, w, h, win.reserved, c[0], dpr), make, 6)


# --- pólvora ---

def _bursts(win, st, now, w, h, lines, pos, light, a):
    """Todos los estallidos vivos: (x, y, R, edad, color, semilla, chispas, fuerza, color interior)."""
    out = []
    avail = w - win.reserved
    n = 20 if light else 44
    c = st["tones"]
    double = not light and a.chorus > 0.5  # estribillo: estallido doble y de dos colores
    for L in lines:
        for i, t in enumerate(L["times"]):
            tw = pos - t
            if 0 <= tw < fw.LIFE:
                x, y, radius = L["bursts"][i]
                rgb = L["hues"][i]
                seed = (L["idx"] * 97 + i) % 251
                inner = c[2] if double else rgb
                out.append((x, y, radius, tw, rgb, seed, n // 2 if L["bgs"][i] else n, 1.0, inner))
                if double and tw >= 0.08:  # segundo anillo de oro, dentro y un poco después
                    out.append((x, y, 0.55 * radius, tw - 0.08, c[2], seed + 1, 30, 0.9, c[3]))
    if 0 <= now - win.drop_t < fw.PALM_SPAN:  # la palmera manda: sin estallidos del golpe ni de fondo mientras vive
        out.sort(key=lambda b: b[3])
        return out
    beats = st.setdefault("beats", [])
    if 0 <= now - win.beat_t < fw.BEAT_LIFE and (not beats or beats[-1][0] != win.beat_t):
        beats.append((win.beat_t, st.get("count", 0)))
        st["count"] = st.get("count", 0) + 1
    beats[:] = [b for b in beats if 0 <= now - b[0] < fw.BEAT_LIFE][-3:]
    for t0, k in beats:  # golpe: estallido pequeño (24 chispas) en un lado, alternando
        x = (0.09 + 0.07 * effects.jit(k) if k % 2 else 0.91 - 0.07 * effects.jit(k, 1)) * avail
        y = (0.12 + 0.16 * effects.jit(k, 2)) * h
        out.append((x, y, (0.07 + 0.02 * (k % 3)) * h, now - t0, c[k % 4], 300 + k % 17, 12 if light else 24, 0.7,
                    c[2]))
    for age, k, weight in [] if light else fw.ambient(pos, a.lift, a.outro):  # fondo; más en el estribillo
        x = ((0.11 + k * 0.381966) % 0.9 + 0.05) * avail
        y = (0.06 + (k * 0.618034) % 1.0 * 0.18) * h
        gold = a.chorus > 0.5 and k % 2
        rgb = c[2] if gold else c[k % 4]
        out.append((x, y, (0.06 + 0.03 * (k % 3)) * h * (1 + 0.45 * a.chorus), age, rgb,
                    600 + k % 31, 30, 0.55 * weight, c[(k + 1) % 4] if double else rgb))
    out.sort(key=lambda b: (b[7] < 0.9, b[3]))  # letra primero: el tope de chispas no se la come
    return out


def _sparks(st, p, h, bursts, light, dpr, band):
    budget = fw.MAX_LIGHT if light else fw.MAX_SPARKS
    u = h / 720
    trails = {}
    heads = []
    for x, y, radius, age, rgb, seed, n, power, inner in bursts:
        alpha = fw.fade(age) * (0.55 + 0.45 * power)
        if alpha <= 0.02 or budget <= 0:
            continue
        sz = u * (0.6 + 0.4 * power) * (1.4 if light else 1.0)
        sprites = [_dot(st, inner, 1.5 * sz, dpr)] + [_dot(st, rgb, r * sz, dpr) for r in (2.3, 3.0)]
        parts = fw.spray(seed, n)[:budget]
        budget -= len(parts)
        for k, (dx, dy, size) in enumerate(parts):
            sx, sy = fw.spark(dx, dy, age)
            a = alpha
            if age > 0.7 and (k + int(age * 9)) % 4 == 0:  # chisporroteo al apagarse
                a *= 0.3
            sx, sy = x + sx * radius, y + sy * radius
            if band.contains(sx, sy):  # junto a la letra las chispas desaparecen (y no cuestan)
                continue
            heads.append((sprites[size], sx, sy, a))
            if age < 1.0 and (size or light):
                tx, ty = fw.spark(dx, dy, max(0.0, age - (0.07 if light else 0.11)))
                trails.setdefault((rgb, int(a * 3.99)), []).append(QLineF(x + tx * radius, y + ty * radius, sx, sy))
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing, False)
    for (rgb, level), lines in trails.items():
        p.setPen(QPen(QColor(*rgb, 45 + 45 * level), max(1.0, 1.5 * u)))
        p.drawLines(lines)
    p.setRenderHint(QPainter.Antialiasing, not light)
    for pm, x, y, a in heads:
        half = pm.width() / dpr / 2
        p.setOpacity(a)
        p.drawPixmap(QPointF(x - half, y - half), pm)


def _rockets(st, p, h, lines, pos, light, dpr, band):
    u = h / 720
    for L in lines:
        for i, t in enumerate(L["times"]):
            gap = t - L["times"][i - 1] if i else 9
            rise = fw.RISE if gap > 0.15 else 0.35
            prog = fw.rocket(pos - t, rise)
            if prog is None or L["bgs"][i]:
                continue
            x, y, _ = L["bursts"][i]
            lean = (((L["idx"] * 7 + i * 13) % 11) - 5) * 0.012 * h
            rgb = L["hues"][i]
            y0 = 0.90 * h

            def at(f):
                return QPointF(x + lean * (1 - f) ** 2 + 2.5 * u * math.sin(f * 23 + i), y0 + (y - y0) * f)

            head = at(prog)
            p.setOpacity(0.25 if band.contains(head) else 1.0)  # al cruzar la letra, casi invisible
            if not light:  # estela: tramos cada vez más tenues
                prev = head
                for k in range(1, 9):
                    nxt = at(max(0.0, prog - 0.035 * k))
                    p.setPen(QPen(QColor(*color.mix((255, 226, 170), rgb, k / 9), 230 - 26 * k), (4.2 - 0.4 * k) * u))
                    p.drawLine(prev, nxt)
                    prev = nxt
            pm = _dot(st, rgb, 3.6 * u, dpr)
            half = pm.width() / dpr / 2
            p.drawPixmap(head - QPointF(half, half), pm)


def _palm(win, st, p, now, w, h, light, dpr, band, strength, shell):
    """Una carcasa del momento firma «Palmera dorada»: cohete desde las colinas, estallido en ramas de oro con
    estela por historial y caída de sauce que se deshace al llegar a la zona de la letra."""
    fx, fy, delay, size, seed = shell
    ph = fw.palm_phase(now - win.drop_t - delay)
    if ph is None or strength <= 0:
        return
    u = h / 720
    avail = w - win.reserved
    cx, cy = fx * avail, fy * h
    gold = fw.GOLD
    if ph[0] == "rise":  # 0-0,12 s: sube rapidísimo dejando un trazo de oro
        f = effects.out_cubic(ph[1])
        y0 = 0.86 * h
        head = QPointF(cx, y0 + (cy - y0) * f)
        tail = QPointF(cx, y0 + (cy - y0) * max(0.0, f - 0.35))
        p.setOpacity(strength)
        p.setPen(QPen(QColor(*color.mix(gold, WHITE, 0.5), 200), 3.2 * u, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(tail, head)
        pm = _dot(st, gold, 5.0 * u, dpr)
        half = pm.width() / dpr / 2
        p.drawPixmap(head - QPointF(half, half), pm)
        return
    t = ph[1]
    rx, ry = 1.3 * fw.PALM_R * h * size, fw.PALM_R * h * size  # ancha: las ramas exteriores caen fuera de la línea
    fade = fw.palm_fade(t) * strength
    steps = 4 if light else 7
    segs = {}
    heads = []
    for j, (dx, dy) in enumerate(fw.palm(seed, fw.PALM_N_LIGHT if light else fw.PALM_N)):
        prev = None
        for k in range(steps):  # historial: la punta y sus posiciones pasadas forman la rama
            tk = t - k * fw.PALM_GAP * (1.0 + 0.6 * min(1.0, t))
            if tk <= 0:
                break
            bx, by = fw.branch(dx, dy, tk)
            pt = QPointF(cx + bx * rx, cy + by * ry)
            if band.left() < pt.x() < band.right() and pt.y() > band.top():  # el sauce se deshace sobre la letra
                prev = None
                continue
            if k == 0:
                heads.append((pt, j))
            if prev is not None:
                segs.setdefault(min(3, k * 4 // steps), []).append(QLineF(prev, pt))
            prev = pt
    p.setRenderHint(QPainter.Antialiasing, not light)
    for level, lines in segs.items():  # de la punta (blanca y gruesa) a la cola (ámbar y fina)
        tint = color.mix(color.mix(gold, WHITE, 0.55), (255, 140, 40), level / 3)
        p.setOpacity(fade * (1.0 - 0.2 * level))
        p.setPen(QPen(QColor(*tint, 240 - 45 * level), (3.4 - 0.6 * level) * u, Qt.SolidLine, Qt.FlatCap))
        p.drawLines(lines)
    tip = _dot(st, gold, 2.6 * u, dpr)
    half = tip.width() / dpr / 2
    for pt, j in heads:
        a = fade
        if t > 0.55 and not light and (j + int(t * 16)) % 3 == 0:  # purpurina del sauce
            a *= 0.25
        p.setOpacity(a)
        p.drawPixmap(pt - QPointF(half, half), tip)


def _exit(st, p, h, L, alpha, te, light, dpr):
    """La línea que se va: sus propios pixmaps (ya horneados) bajan un poco y se apagan; caen chispas."""
    u = h / 720
    drop = 0.03 * h * effects.out_quint(te / arc.OUT)
    for i in range(len(L["boxes"])):
        x, y, ww, hh = L["boxes"][i]
        pm = L["pms"][i]
        p.setOpacity(alpha * fw.SUNG)
        p.drawPixmap(QRectF(x - ww / 2, y - hh / 2 + drop, ww, hh), pm, QRectF(pm.rect()))
    k = te / fw.EMBERS
    if light or not 0 <= k < 1:
        return
    dot = _dot(st, EMBER, 1.8 * u, dpr)  # chispas que caen de cada palabra (sprite ya en caché)
    half = dot.width() / dpr / 2
    p.setOpacity(0.8 * (1 - k) ** 1.5)
    for i in range(len(L["boxes"])):
        x, y, ww, hh = L["boxes"][i]
        for j, (dx, ddy, _) in enumerate(fw.spray(500 + i, 6)):
            fall = h * (0.01 + (0.06 + 0.03 * (j % 3)) * k * (1 + k))
            p.drawPixmap(QPointF(x + dx * ww * 0.45 - half, y + hh * 0.25 + ddy * hh * 0.15 + fall - half), dot)


def _words(win, st, p, pos, L, alpha, age, dpr):
    """La línea actual: entra en ola, la pendiente se aviva antes de su turno y una bengala la enciende."""
    n = len(L["times"])
    light = win.quality.light
    cur = None
    for i, t in enumerate(L["times"]):
        tw = pos - t
        ent = fw.enter(age, i, n)
        a, heat, scale = fw.word(tw, L["ends"][i] - t)
        a *= alpha * ent
        if a <= 0.004:
            continue
        x, y, ww, hh = L["boxes"][i]
        y += 0.25 * L["px"] * (1 - ent)  # sube a su sitio
        rect = QRectF(x - ww * scale / 2, y - hh * scale / 2, ww * scale, hh * scale)
        if tw < 0:
            pale = _word_pm(st, L["words"][i], L["px"], (214, 220, 255), dpr)
            p.setOpacity(a)
            p.drawPixmap(rect, pale, QRectF(pale.rect()))
        elif tw < L["ends"][i] - t and not L["bgs"][i]:
            cur = (i, rect, a, heat, tw)
        else:
            _hot(st, p, L, i, rect, a * (0.8 if L["bgs"][i] else 1.0), heat, dpr, fw.sweep(tw))
    if cur:
        i, rect, a, heat, tw = cur
        if not light:
            p.setOpacity(alpha)
            win.finish.draw_bloom(p, L["pms"][i], rect, L["hues"][i], min(1.0, 0.3 + tw * 4) * alpha, 1.3)
        f = fw.sweep(tw)
        _hot(st, p, L, i, rect, a, heat, dpr, f)
        u = rect.height() * 0.045
        if f < 1:  # bengala: chispa que recorre la palabra y suelta unas gotas de fuego
            sx = rect.left() + rect.width() * (0.08 + 0.84 * f)
            sy = rect.center().y() + 0.05 * rect.height()
            spark = _dot(st, fw.GOLD, max(2.0, 1.6 * u), dpr)
            half = spark.width() / dpr / 2
            p.setOpacity(a)
            p.drawPixmap(QPointF(sx - half, sy - half), spark)
            if not light:
                drip = _dot(st, fw.GOLD, max(1.0, 0.7 * u), dpr)
                hd = drip.width() / dpr / 2
                for j, (dx, dy, _) in enumerate(fw.spray(700 + i, 6)):
                    k = tw * 4 + 0.1 * j
                    p.setOpacity(a * max(0.0, 1 - k))
                    p.drawPixmap(QPointF(sx - 18 * u * k * abs(dx) - hd, sy + 22 * u * k * k + 6 * u * dy - hd), drip)
        done = min(1.0, tw / max(0.05, L["ends"][i] - L["times"][i]))  # barra de chispa: se llena mientras dura
        x0, y0, length = rect.left() + rect.width() * 0.1, rect.bottom() - u * 2, rect.width() * 0.8
        p.setOpacity(alpha)
        p.setPen(QPen(QColor(*L["hues"][i]), max(2.0, u), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x0, y0), QPointF(x0 + length * done, y0))
        dot = _dot(st, L["hues"][i], max(1.5, u * 0.9), dpr)
        half = dot.width() / dpr / 2
        p.drawPixmap(QPointF(x0 + length * done - half, y0 - half), dot)


def _hot(st, p, L, i, rect, a, heat, dpr, f=1.0):
    """La palabra escrita: color, con el blanco incandescente encima; con f < 1 solo la parte ya encendida."""
    pm = L["pms"][i]
    if f < 1:  # bengala a medio camino: la pendiente pálida debajo y el recorte de lo encendido encima
        pale = _word_pm(st, L["words"][i], L["px"], (214, 220, 255), dpr)
        p.setOpacity(fw.GHOST * a)
        p.drawPixmap(rect, pale, QRectF(pale.rect()))
        p.save()
        p.setClipRect(QRectF(rect.left(), rect.top(), rect.width() * (0.08 + 0.84 * f), rect.height()))
    p.setOpacity(a)
    p.drawPixmap(rect, pm, QRectF(pm.rect()))
    if heat > 0.01:
        white = _word_pm(st, L["words"][i], L["px"], (255, 252, 240), dpr)
        p.setOpacity(a * heat)
        p.drawPixmap(rect, white, QRectF(white.rect()))
    if f < 1:
        p.restore()


def _layer(p, pm, x, y, zoom=1.0):
    """Capa horneada en (x, y); con zoom, escalada desde su centro."""
    if zoom == 1.0:
        p.drawPixmap(QPointF(x, y), pm)
        return
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr, pm.height() / dpr
    p.drawPixmap(QRectF(x + w / 2 * (1 - zoom), y + h / 2 * (1 - zoom), w * zoom, h * zoom), pm, QRectF(pm.rect()))


def _ends(win, st):
    """Inicios y fines de todas las líneas, una vez por letra (las vacías acaban donde empiezan)."""
    c = st.get("ends")
    if c is None or c[0] is not win.lines:
        times = [t for t, _ in win.lines]
        ends = []
        for i, (t, text) in enumerate(win.lines):
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            m = win.model[i] if i < len(win.model) else None
            ends.append(t if not lyrics.words(text) else m["end"] if m and m.get("end", 0) > t else nxt)
        c = st["ends"] = (win.lines, times, ends)
    return c[1], c[2]


def _usable(win, i):
    return 0 <= i < len(win.lines) and bool(lyrics.words(win.lines[i][1]))


def _prebake(win, st, i, w, h, c, dpr):
    """La línea siguiente antes de que llegue, ≤ 3 horneados por fotograma: tinta, composición, pálida, blanca y
    resplandor. True cuando ya está entera (entonces puede volar su primer cohete)."""
    if not _usable(win, i):
        return False
    key = (i, w, h, win.reserved, c[0], dpr)
    pms = st.setdefault("pms", {})
    if key not in st.get("lines", {}):
        words = lyrics.words(win.lines[i][1])
        px = fw.SIZE * h
        todo = [(t, color.mix(k, WHITE, 0.30)) for t, k in zip(words, _hues(win, i, c, len(words)))]
        todo = [x for x in todo if (x[0], round(px), x[1], dpr) not in pms]
        for t, ink in todo[:3]:  # la tinta, con el tamaño más probable (si la línea encoge, lo hará _line)
            _word_pm(st, t, px, ink, dpr)
        if len(todo) <= 3:
            _line(win, st, i, w, h, c, dpr)
        return False
    L = st["lines"][key]
    made = 0
    for word in L["words"]:
        for rgb in ((214, 220, 255), (255, 252, 240)):
            if (word, round(L["px"]), rgb, dpr) not in pms:
                _word_pm(st, word, L["px"], rgb, dpr)
                made += 1
                if made >= 3:
                    return False
    blooms = st.setdefault("blooms", set())
    if not win.quality.light:
        for k, pm in enumerate(L["pms"]):
            if (key, k) not in blooms:  # el resplandor de la que suena, antes de que suene
                win.finish.bloom(pm, L["hues"][k])
                blooms.add((key, k))
                if len(blooms) > 60:
                    blooms.pop()
                return False
    return True


def _solo(p, s, h, avail, c, light):
    """Sin letra: carátula redonda en el centro de un estallido; los rayos son el visualizador."""
    side = min(0.24 * h, 0.30 * avail)
    pm = s.cover(round(side))
    r = side / 2 * (1 + 0.025 * s.beat)
    cx, cy = avail / 2, 0.22 * h
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    n = 24 if light else 48
    lv = s.levels(n // 2)
    lv = lv + lv[::-1]  # simétrico
    for i, v in enumerate(lv):
        a = math.pi / 2 + 2 * math.pi * (i + 0.5) / n
        ex, ey = math.cos(a), math.sin(a)
        r0, r1 = r * 1.10, r * 1.10 + (0.008 + 0.085 * v) * h
        rgb = c[2] if i % 2 else c[0]
        p.setPen(QPen(QColor(*rgb, 170), max(1.0, 0.0035 * h), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx + r0 * ex, cy + r0 * ey), QPointF(cx + r1 * ex, cy + r1 * ey))
        p.setPen(QPen(QColor(*color.mix(rgb, WHITE, 0.6)), max(2.0, 0.008 * h), Qt.SolidLine, Qt.RoundCap))
        p.drawPoint(QPointF(cx + (r1 + 0.008 * h) * ex, cy + (r1 + 0.008 * h) * ey))
    clip = QPainterPath()
    clip.addEllipse(QPointF(cx, cy), r, r)
    p.save()
    p.setClipPath(clip)
    p.drawPixmap(QRectF(cx - r, cy - r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(*c[2]), max(2.0, 0.006 * h)))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "fireworks")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    c = st["tones"] = fw.tones(tuple(win.rgb))
    key = (w, h, c[0], win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(st, w, h, c, light, dpr)
    S = st["scene"]
    m, y_top, ridges = S["m"], S["y_top"], S["ridges"]
    pos = win.position()
    seek = arc.seek_fade(st, pos)
    a = arc.read(win, st, now, pos)
    side = max(w, h)
    dx, dy, zoom = (0.0, 0.0, 1.0) if light else arc.camera(pos, a.lift, a.beat, a.drop)
    kick = a.beat * (0.25 + 0.75 * a.lift)
    strength = st.get("arc_drop", (0, 1.0))[1]
    dt = now - win.drop_t
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # cielo: degradado y puntos, el filtro no se nota
    sx, sy = 0.25 * dx * side, 0.25 * dy * side
    # escalar el cielo entero cuesta ~1,7 ms: solo se acerca en el drop, el resto del tiempo solo se desplaza
    _layer(p, S["sky"], sx - m, sy - m, min(1.04, zoom) if a.drop > 0.05 else 1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    for x, y, phase, speed in S["stars"]:  # titilan con la canción (en pausa, quietas)
        pm = _dot(st, (170, 190, 255), 1.6, dpr)
        p.setOpacity(0.5 + 0.5 * math.sin(speed * 3 * pos + phase))
        p.drawPixmap(QPointF(x - 4.8 + sx, y - 4.8 + sy), pm)

    message = color.legible(c[0], NIGHT)
    quiet = not win.snap or win.snap["ad"] or not win.lines or win.in_gap()
    times, ends = _ends(win, st) if win.lines else ([], [])
    old, new = (-1, -1) if quiet or not times else arc.pair(times, ends, pos)
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and new >= 0 and pos > ends[new]:  # última línea: se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    if seek < 1:
        a_old, a_new = 0.0, a_new * seek
    L = _line(win, st, new, w, h, c, dpr) if _usable(win, new) else None
    Lo = _line(win, st, old, w, h, c, dpr) if a_old > 0.003 and _usable(win, old) else None
    upcoming = []
    if not quiet and new + 1 < len(times) and times[new + 1] - pos < 1.2:
        ready = _prebake(win, st, new + 1, w, h, c, dpr)
        if (ready or times[new + 1] - pos < 0.3) and _usable(win, new + 1):
            upcoming = [_line(win, st, new + 1, w, h, c, dpr)]
    lines = [x for x in (L, Lo) if x]

    band = QRectF()  # zona que ocupa la letra (+40 px): ni estallidos ni sauce por dentro
    for x, y, ww, hh in L["boxes"] if L else []:
        band = band.united(QRectF(x - ww / 2, y - hh / 2, ww, hh))
    if L:
        band.adjust(-0.055 * h, -0.04 * h, 0.055 * h, 0.04 * h)

    bursts = _bursts(win, st, now, w, h, lines, pos, light, a)
    p.setRenderHint(QPainter.Antialiasing)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    lit = [b for b in bursts if b[6] > 1 and fw.fade(b[3], 0.9) > 0.05][:1 if light else 2]
    avail = w - win.reserved
    shells = []  # carcasas ya abiertas: (x, y, edad desde el estallido)
    for fx, fy, delay, _, _ in fw.SHELLS:
        ph = fw.palm_phase(dt - delay)
        if ph and ph[0] == "burst":
            shells.append((fx * avail, fy * h, ph[1]))
    if shells:  # la palmera ilumina el cielo y las colinas más que nadie
        lit = [(x, y, 0, t * 0.75, fw.GOLD, 0, 99, strength, fw.GOLD) for x, y, t in shells[-2:]] + lit[:1]
    for x, y, _, age, rgb, _, n, power, _ in [] if light else lit:  # el cielo se enciende alrededor
        halo = _halo(st, rgb, (0.34 if n == 99 else 0.23) * h, dpr)
        p.setOpacity(fw.fade(age, 0.9) * min(1.0, age * 12 + (n == 99)) * 0.75 * power)
        half = halo.width() / dpr / 2
        p.drawPixmap(QPointF(x - half, y - half), halo)
    s = vistas.solo(win, now)
    low = 0.14 * h * s.level if s else 0.0  # sin letra: el título baja y deja sitio a la carátula
    p.translate(0, low)
    _sparks(st, p, h, bursts, light, dpr, band)
    _rockets(st, p, h, ([L] if L else []) + upcoming, pos, light, dpr, band)
    p.translate(0, -low)
    for shell in fw.SHELLS:
        _palm(win, st, p, now, w, h, light, dpr, band, strength, shell)
    ph = fw.palm_phase(dt)
    if not light and ph and ph[0] == "burst":  # un destello de 120 ms al abrirse la primera: solo el cielo, ≤ 0,18
        flash = effects.env(ph[1], 0.02, 0.10) * strength
        if flash:
            p.setOpacity(0.18 * flash)
            p.drawPixmap(0, 0, S["flash"])
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if not light:  # humo de la pólvora: crece en el estribillo y se queda en el final
        haze = min(0.6, 0.12 + 0.3 * a.chorus + 0.4 * a.outro + 0.2 * a.drop)
        p.setOpacity(haze)
        _layer(p, S["smoke"], 0.4 * dx * side - m + 0.02 * w * math.sin(0.3 * pos), 0.4 * dy * side)

    hx, hy = 0.6 * dx * side - m, y_top + 0.6 * dy * side  # colinas: capa media
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(hx, hy), S["hills"])
    if not light:  # lago al pie, con el reflejo de la palmera
        ly = 0.905 * h + 0.6 * dy * side
        p.drawPixmap(QPointF(hx, ly), S["lake"])
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    strips = 4 if light else 6
    for x, _, _, age, rgb, _, _, power, _ in lit[:1]:  # reflejo del estallido más vivo en las crestas
        rim = _rim(st, w, h, ridges, y_top, rgb, dpr, m)
        half = 0.24 * w
        strip = round(2 * half / strips)
        glow = fw.fade(age, 1.1) * min(1.0, age * 12 + 0.3) * power
        for k in range(strips):  # ventana suave: el reflejo se apaga hacia los lados sin cortes
            x0 = round(x - half) + k * strip
            if -strip < x0 < w:
                p.setOpacity(glow * math.sin(math.pi * (k + 0.5) / strips) ** 2)
                p.drawPixmap(QRectF(x0, hy, strip, rim.height() / dpr), rim,
                             QRectF((x0 - hx) * dpr, 0, strip * dpr, rim.height()))
    if not light and shells:  # reflejo dorado de cada carcasa en el lago
        halo = _halo(st, fw.GOLD, 0.12 * h, dpr)
        for x, _, t in shells:
            p.setOpacity(0.7 * fw.palm_fade(t) * strength)
            p.drawPixmap(QRectF(x - 0.14 * h, 0.905 * h + 0.6 * dy * side, 0.28 * h, 0.05 * h), halo,
                         QRectF(halo.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if not light:  # público: levanta los brazos con la fuerza de la canción, con la palmera y bota con el golpe
        crowd = S["crowd"]
        cy = h - crowd[0].height() / dpr + m + 1.15 * dy * side + 0.006 * h * (1 - kick) + 0.05 * h * a.outro
        cx = 1.15 * dx * side - m
        up = min(1.0, max(0.0, 1.5 * a.lift - 0.3 + 0.4 * kick, fw.arms(dt) * strength)) * (1 - a.outro)
        p.setOpacity(1.0)
        p.drawPixmap(QPointF(cx, cy), crowd[0])
        if up > 0.01:
            p.setOpacity(up)
            p.drawPixmap(QPointF(cx, cy), crowd[1])
    if ph and ph[0] == "rise":  # recogida del drop: la escena baja un 15 % de luz justo antes del estallido
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(38 * effects.bump(ph[1]) * strength)))
    if a.outro > 0.01:  # final: amanece por abajo
        g = QLinearGradient(0, 0.5 * h, 0, h)
        g.setColorAt(0, QColor(255, 150, 90, 0))
        g.setColorAt(1, QColor(255, 150, 90, round(60 * a.outro)))
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0.5 * h, w, 0.5 * h), g)
    p.setOpacity(1.0)

    if vistas.status(win, p, message):
        return
    if new < 0:
        return win._message(p, "♪", rgb=message)
    if s:
        _solo(p, s, h, w - win.reserved, c, light)
        p.translate(0, low)
    if not light and (L or Lo):
        p.setOpacity(min(1.0, 0.30 + 0.25 * a.lift) * max(a_new if L else 0.0, a_old if Lo else 0.0))
        p.drawPixmap(0, 0, S["veil"])
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if Lo:
        _exit(st, p, h, Lo, a_old, pos - arc.cross_start(ends[old], times[new]), light, dpr)
    if L and a_new > 0.003:
        t_in = arc.cross_start(ends[new - 1], times[new]) + 0.08 if new > 0 else times[new] - 0.3
        _words(win, st, p, pos, L, a_new, pos - t_in, dpr)
    if s:
        p.translate(0, -low)
    p.setOpacity(1.0)

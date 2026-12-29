"""Holograma (pintura): sala oscura con suelo en rejilla y proyector horneados; la letra flota en el cono de luz.

Orden: sala (horneada) → suelo y cono (con la pérdida de señal) → polvo → letra → polvo de primer plano.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import arc, color, hologram as holo, kinetic, lyrics, vinyl, vistas

WHITE = (255, 255, 255)
NIGHT = (3, 5, 11)
BAKES = 3  # palabras horneadas como mucho por fotograma al prehornear la línea siguiente


def _c(rgb, a=255):
    return QColor(*rgb, a)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _glow(rx, ry, rgb, alpha, dpr):
    """Mancha de luz elíptica."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    q.translate(rx, ry)
    q.scale(1, ry / rx)
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, _c(rgb, alpha))
    g.setColorAt(0.35, _c(rgb, alpha * 2 // 5))
    g.setColorAt(1, _c(rgb, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


def _screens(q, w, h, avail, c1, rnd):
    """Sala de control: pantallas apagadas por los lados de la pared, con gráficas tenues. Devuelve sus rectángulos."""
    hz = holo.HORIZON * h
    out = []
    for side in (0, 1):
        x0, x1 = (0.01 * avail, 0.27 * avail) if side == 0 else (0.73 * avail, w - 0.01 * avail)
        y = 0.07 * h
        while y < hz - 0.10 * h:
            x = x0
            sh = rnd.uniform(0.07, 0.12) * h
            while x < x1 - 0.04 * avail:
                sw = min(x1 - x, rnd.uniform(0.05, 0.10) * avail)
                r = QRectF(x, y, sw - 0.006 * avail, sh)
                q.setBrush(_c(color.mix((4, 6, 12), c1, 0.06)))
                q.setPen(QPen(_c(color.mix(NIGHT, c1, 0.35), 120), 1.0))
                q.drawRect(r)
                q.setPen(QPen(_c(c1, rnd.randint(28, 60)), 1.0))
                kind = rnd.randrange(3)
                if kind == 0:  # gráfica
                    pts = [QPointF(r.left() + r.width() * k / 12,
                                   r.center().y() + 0.3 * r.height() * math.sin(k * 0.9 + rnd.random() * 3))
                           for k in range(13)]
                    q.drawPolyline(pts)
                elif kind == 1:  # filas de datos
                    for k in range(1, 6):
                        yy = r.top() + r.height() * k / 6
                        q.drawLine(QPointF(r.left() + 4, yy), QPointF(r.left() + 4 + rnd.uniform(0.3, 0.9) * (r.width() - 8), yy))
                else:  # radar
                    rr = 0.36 * min(r.width(), r.height())
                    q.setBrush(Qt.NoBrush)
                    q.drawEllipse(r.center(), rr, rr)
                    q.drawEllipse(r.center(), rr / 2, rr / 2)
                q.setPen(Qt.NoPen)
                out.append(r)
                x += sw
            y += sh + 0.018 * h
    return out


def _scene(w, h, avail, c1, light, dpr):
    """Capas horneadas: sala (lejos, con zoom), suelo en rejilla (medio), cono de luz y proyector (fijos).

    Ligera: todo junto en «flat», con las traviesas del suelo quietas.
    """
    hz, ey, cx = holo.HORIZON * h, holo.EMITTER * h, avail / 2
    m = 0 if light else round(0.025 * max(w, h)) + 2
    rnd = random.Random(8)
    far, q = _pixmap(w, h, dpr)
    wall = QLinearGradient(0, 0, 0, h)
    wall.setColorAt(0, _c((1, 2, 5)))
    wall.setColorAt(holo.HORIZON, _c(color.mix(NIGHT, c1, 0.13)))
    wall.setColorAt(holo.HORIZON + 0.002, _c(color.mix(NIGHT, c1, 0.07)))
    wall.setColorAt(1, _c((1, 2, 4)))
    q.fillRect(QRectF(0, 0, w, h), wall)
    cool = color.mix(holo.COOL, c1, 0.10)
    for k in range(7):  # techo: tiras de luz que fugan hacia el centro
        y = 0.012 * h + 0.10 * h * (k / 6) ** 1.6
        half = (0.50 - 0.30 * k / 6) * avail
        q.setPen(QPen(_c(cool, round(46 - 4 * k)), 1.0 + 1.2 * (1 - k / 6)))
        q.drawLine(QPointF(cx - half, y), QPointF(cx + half, y))
    q.setPen(Qt.NoPen)
    for fx in (0.295, 0.705):  # pilares del fondo con filo de luz
        x = fx * avail
        g = QLinearGradient(0, 0, 0, hz)
        g.setColorAt(0, _c(cool, 0))
        g.setColorAt(0.6, _c(cool, 40))
        g.setColorAt(1, _c(c1, 70))
        q.fillRect(QRectF(x - 0.012 * h, 0, 0.024 * h, hz), _c((2, 3, 7)))
        q.fillRect(QRectF(x - 1, 0, 2, hz), g)
    screens = _screens(q, w, h, avail, c1, rnd)
    q.setCompositionMode(QPainter.CompositionMode_Plus)  # resplandor del horizonte
    q.drawPixmap(QPointF(cx - 0.62 * avail, hz - 0.06 * h), _glow(0.62 * avail, 0.06 * h, c1, 70, dpr))
    q.end()
    # suelo en rejilla: fugas hacia el centro del horizonte (las traviesas van aparte: avanzan)
    floor, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    grid = QLinearGradient(0, hz, 0, h)
    grid.setColorAt(0, _c(c1, 0))
    grid.setColorAt(0.25, _c(c1, 75))
    grid.setColorAt(1, _c(c1, 140))
    q.setPen(QPen(grid, 1.1))
    for k in range(-16, 17):
        q.drawLine(QPointF(cx + k * 0.022 * w, hz), QPointF(cx + k * 0.022 * w * 9, h + 0.04 * h + m))
    if light:
        for k in range(1, 11):
            y = hz + (h - hz) * (k / 10) ** 2
            q.setPen(QPen(_c(c1, round(18 + 85 * k / 10)), 1.0))
            q.drawLine(QPointF(0, y), QPointF(w, y))
    q.end()
    cone, q = _pixmap(w, h, dpr)  # la luz va aparte para atenuarla detrás de la letra y abrirla con la música
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    top = 0.04 * h
    for wide, foot, alpha in ((0.49, 0.105, 34), (0.38, 0.075, 26), (0.22, 0.045, 22)):
        g = QLinearGradient(0, ey, 0, top)
        g.setColorAt(0, _c(c1, alpha * 3))
        g.setColorAt(0.45, _c(c1, alpha))
        g.setColorAt(1, _c(c1, 0))
        q.setBrush(g)
        q.drawPolygon(QPolygonF([QPointF(cx - foot * h, ey), QPointF(cx - wide * avail, top),
                                 QPointF(cx + wide * avail, top), QPointF(cx + foot * h, ey)]))
    if not light:  # rayos sueltos dentro del cono
        for k, x in enumerate((-0.43, -0.31, -0.17, -0.05, 0.11, 0.24, 0.36, 0.45)):
            g = QLinearGradient(0, ey, 0, top)
            g.setColorAt(0, _c(color.mix(c1, WHITE, 0.3), 46))
            g.setColorAt(0.8, _c(c1, 0))
            q.setBrush(g)
            q.drawPolygon(QPolygonF([QPointF(cx, ey), QPointF(cx + (x - 0.008 - 0.004 * (k % 3)) * avail, top),
                                     QPointF(cx + (x + 0.008) * avail, top)]))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    fade = QLinearGradient(0, 0, 0, h)
    fade.setColorAt(0, _c(WHITE, round(255 * holo.CONE_BACK)))
    fade.setColorAt(0.64, _c(WHITE, round(255 * holo.CONE_BACK)))
    fade.setColorAt(holo.EMITTER, _c(WHITE))
    q.fillRect(QRectF(0, 0, w, h), fade)
    q.end()
    # proyector: charco de luz y tres anillos metálicos apilados, en perspectiva (solo su recuadro)
    px0, py0 = cx - 0.5 * h, ey - 0.13 * h
    proj, q = _pixmap(h, h - py0, dpr)
    q.translate(-px0, -py0)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    pool = _glow(0.46 * h, 0.11 * h, c1, 150, dpr)
    q.drawPixmap(QPointF(cx - 0.46 * h, ey + 0.015 * h - 0.11 * h), pool)
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    for n, (rx, dy) in enumerate(((0.235, 0.050), (0.170, 0.026), (0.110, 0.002))):
        rx *= h
        ry, y, th = rx * 0.22, ey + dy * h, 0.020 * h
        metal = QLinearGradient(cx - rx, 0, cx + rx, 0)
        for at, f in ((0, 0.10), (0.18, 0.55), (0.30, 0.18), (0.52, 0.34), (0.74, 0.80), (0.86, 0.22), (1, 0.08)):
            metal.setColorAt(at, _c(color.mix(color.mix(NIGHT, c1, 0.18), (215, 228, 240), f)))
        side = QPainterPath()
        side.addEllipse(QPointF(cx, y + th), rx, ry)
        body = QPainterPath()
        body.addRect(QRectF(cx - rx, y, 2 * rx, th))
        q.setBrush(metal)
        q.drawPath(side.united(body))
        q.setBrush(_c(color.mix(NIGHT, c1, 0.12 + 0.04 * n)))
        q.setPen(QPen(metal, 0.008 * h))
        q.drawEllipse(QPointF(cx, y), rx, ry)
        q.setPen(QPen(_c(color.mix(c1, WHITE, 0.3), 200), 1.4))
        q.setBrush(Qt.NoBrush)
        q.drawEllipse(QPointF(cx, y), rx * 0.83, ry * 0.83)
        q.setPen(Qt.NoPen)
    lens = QRadialGradient(cx, ey, 0.07 * h)
    lens.setColorAt(0, _c(WHITE))
    lens.setColorAt(0.45, _c(color.mix(c1, WHITE, 0.45)))
    lens.setColorAt(1, _c(c1, 90))
    q.setBrush(lens)
    q.drawEllipse(QPointF(cx, ey), 0.07 * h, 0.07 * h * 0.22)
    q.end()
    out = {"far": far, "floor": floor, "cone": cone, "proj": (proj, px0, py0), "m": m, "screens": screens,
           "flat": None}
    if light:
        flat = far.copy()
        q = QPainter(flat)
        q.drawPixmap(0, 0, floor)  # el cono y el proyector van aparte: el drop los mueve
        q.end()
        out["flat"] = flat
    return out


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.DemiBold)
        f.setLetterSpacing(QFont.PercentageSpacing, 104)
        st[key] = f
    return f


def _pad(px):
    """Margen vertical del pixmap: las tildes de las mayúsculas caben (fila 0 transparente)."""
    return max(6, math.ceil(0.22 * px))


def _word_pm(st, text, px, kind, tint, tones, dpr, force=True):
    """Palabra horneada. kind: ghost (pendiente, azul frío sin halo) | lit (la que suena) | sung (cantada).

    Sin force (prehorneado) devuelve None si este fotograma ya horneó BAKES palabras.
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint, tones[0], tones[3], dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad, side = _pad(px), round(0.10 * px) + 2
    w, h = fm.horizontalAdvance(text) + 2 * side, fm.ascent() + fm.descent() + 2 * pad
    pm, q = _pixmap(w, h, dpr)
    path = QPainterPath()
    path.addText(QPointF(side, pad + fm.ascent()), font, text)
    if kind in ("ghost", "sung"):
        fill = tones[3] if kind == "ghost" else color.mix(tones[3], tint, 0.30)
        d = max(1.0, 0.012 * px)
        q.fillPath(path.translated(0, max(1.0, 0.02 * px)), _c(NIGHT, 190))  # sombra: se lee sobre el cono
        q.fillPath(path.translated(-d, 0), _c((90, 230, 255), 110))  # franjas de color: firma del holograma
        q.fillPath(path.translated(d, 0), _c(tones[0], 90))
        q.fillPath(path, _c(fill))
    else:
        step = max(1.0, 0.016 * px)
        for k in range(4, 0, -1):  # capas hacia el proyector: la letra tiene volumen
            q.fillPath(path.translated(0, k * step), _c(color.mix(NIGHT, tones[0], 0.7), 170 - 25 * k))
        q.strokePath(path, QPen(_c(color.mix(NIGHT, tones[0], 0.35), 230), max(2.0, 0.04 * px)))
        g = QLinearGradient(0, pad, 0, pad + fm.ascent() + fm.descent())
        g.setColorAt(0.10, _c(color.mix(tint, WHITE, 0.62)))
        g.setColorAt(0.55, _c(tint))
        g.setColorAt(1.0, _c(color.mix(tint, tones[0], 0.45)))
        q.fillPath(path, g)
    # líneas de barrido horneadas (textura de holograma, la letra sigue sólida)
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    y = pad * 0.5
    while y < h:
        q.fillRect(QRectF(0, y, w, 1.0), _c((0, 0, 0), 45 if kind == "lit" else 60))
        y += 3.5
    q.end()
    if len(cache) > 120:  # la más antigua fuera (nunca clear entero)
        cache.pop(next(iter(cache)))
    cache[key] = pm
    return pm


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


def _line(win, st, idx, end, w, h, tones, dpr):
    """Composición de la línea idx, una vez: tamaño, sitio de cada palabra (cx, cy, escala) y tiempos."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, tones, dpr)
    out = cache.get(key)
    if out is not None:
        return out
    if len(cache) > 6:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = lyrics.word_times(win.lines, idx)
    tint = color.mix(tones[2], WHITE, 0.25) if agent == "v2" else tones[1]
    avail = w - win.reserved
    maxw = 0.80 * avail
    px = holo.SIZE * h
    while True:  # 1 o 2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * (0.75 if b else 1.0) for x, b in zip(words, bgs)]
        space = 0.28 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= holo.SIZE_MIN * h:
            break
        px = max(holo.SIZE_MIN * h, px * 0.92)
    fit = [min(1.0, 0.86 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    widths = [x * f for x, f in zip(widths, fit)]
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)[:3]
    lh = holo.LH * px
    boxes = [None] * len(words)
    cy = holo.TEXT_Y * h
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            boxes[i] = (x + widths[i] / 2, mid, (0.75 if bgs[i] else 1.0) * fit[i])
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    half = max((abs(b[0] - avail / 2) + widths[i] / 2 for i, b in enumerate(boxes) if b), default=0.0)
    out = cache[key] = {"words": words, "px": px, "boxes": boxes, "times": times, "ends": ends, "tint": tint,
                        "cy": cy, "half": half}
    return out


def _prebake(win, st, L, tones, dpr, light):
    """Hornea con lo que sobre del presupuesto las palabras (y el resplandor) de la línea siguiente."""
    for kind in ("ghost", "lit", "sung"):
        for word in L["words"]:
            if _word_pm(st, word, L["px"], kind, L["tint"], tones, dpr, force=False) is None:
                return
    if not light:
        for word in L["words"]:
            if st.get("baked", 0) >= BAKES:
                return
            pm = _word_pm(st, word, L["px"], "lit", L["tint"], tones, dpr)
            if (pm.cacheKey(), tones[0]) not in win.finish.blooms:
                st["baked"] += 1
                win.finish.bloom(pm, tones[0])


def _part(p, pm, r, f0, f1, a, shift=0.0):
    """Pinta la franja [f0, f1] (fracción de alto) de la palabra en r; shift: desvío en franjas (drop)."""
    if a <= 0.003 or f1 - f0 <= 0.001:
        return
    p.setOpacity(min(1.0, a))
    ph, n = pm.height(), (4 if shift else 1)
    for k in range(n):
        g0, g1 = max(f0, k / n), min(f1, (k + 1) / n)
        if g1 > g0:
            dx = shift * (1 if k % 2 else -1)
            p.drawPixmap(QRectF(r.x() + dx, r.y() + g0 * r.height(), r.width(), (g1 - g0) * r.height()), pm,
                         QRectF(0, g0 * ph, pm.width(), (g1 - g0) * ph))


def _draw_line(win, st, p, L, pos, tones, dpr, light, alpha, age, sy=1.0, shift=0.0):
    """Línea entera. alpha: cruce de línea; age: tiempo desde que empezó a entrar; sy: aplastado de salida."""
    n, cy, px = len(L["boxes"]), L["cy"], L["px"]
    hi = color.mix(L["tint"], WHITE, 0.35)
    for i in range(min(len(L["times"]), n)):
        box = L["boxes"][i]
        if box is None:
            continue
        a = alpha * holo.appear(age, i, n)
        if a <= 0.003:
            continue
        text = L["words"][i]
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        ghost = _word_pm(st, text, px, "ghost", L["tint"], tones, dpr)
        s = box[2] * holo.scale(tw, dur)
        dpx = ghost.devicePixelRatio()
        ww, hh = ghost.width() / dpx * s, ghost.height() / dpx * s * sy
        yc = cy + (box[1] - cy) * sy + (1 - holo.appear(age, i, n)) * 0.25 * px  # las pendientes suben al llegar
        r = QRectF(box[0] - ww / 2, yc - hh / 2, ww, hh)
        b = holo.build(tw)
        if b < 1:  # parte sin construir: pendiente (más viva justo antes de sonar)
            _part(p, ghost, r, 0, 1 - b, a * (holo.GHOST + 0.25 * holo.antic(tw)), shift)
        if b <= 0:
            k = holo.antic(tw)
            if k and not light:  # anticipación: el haz prepara una raya en la base de la palabra
                p.setOpacity(0.5 * k * a)
                p.fillRect(QRectF(r.left() + 0.1 * ww, r.bottom() - 0.30 * hh, 0.8 * ww, 1.5), _c(hi))
            continue
        cool = holo.cooled(tw, dur)
        lit = _word_pm(st, text, px, "lit", L["tint"], tones, dpr)
        if cool < 1:
            if not light and sy > 0.9:
                if b > 0.3:
                    _beam(p, r, tones[0], a * (1 - cool), st["ey"], st["cx"])
                win.finish.draw_bloom(p, lit, r, tones[0], 1.25 * b * (1 - cool) * a, 1.10)
            _part(p, lit, r, 1 - b, 1, a * (1 - cool), shift)
        if cool > 0:
            _part(p, _word_pm(st, text, px, "sung", L["tint"], tones, dpr), r, 1 - b, 1, a * holo.SUNG * cool, shift)
        if cool < 1 and not light:
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            if b < 1:  # línea de barrido que construye la palabra
                p.setOpacity(a * (1 - b) ** 0.5)
                y = r.top() + (1 - b) * hh
                p.fillRect(QRectF(r.left() - 4, y - 1, ww + 8, 2.5), _c(hi))
            p.setOpacity(0.15 * a * (1 - cool))  # dos líneas de barrido que cruzan la activa
            for k in range(2):
                y = r.top() + ((0.9 * pos + 0.5 * k) % 1.0) * hh
                p.fillRect(QRectF(r.left(), y, ww, 1.5), _c(WHITE))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _beam(p, r, c1, a, ey, cx):
    """Haz del proyector a la palabra que suena."""
    p.setOpacity(a * holo.CONE_BACK)
    p.setPen(Qt.NoPen)
    g = QLinearGradient(0, ey, 0, r.bottom())
    g.setColorAt(0, _c(c1, 80))
    g.setColorAt(1, _c(c1, 10))
    p.setBrush(g)
    p.drawPolygon(QPolygonF([QPointF(cx - 3, ey), QPointF(r.left() + 6, r.bottom() - 0.3 * r.height()),
                             QPointF(r.right() - 6, r.bottom() - 0.3 * r.height()), QPointF(cx + 3, ey)]))


def _blit_at(p, pm, x, y, a, scale=1.0):
    p.setOpacity(max(0.0, min(1.0, a)))
    s = pm.width() / pm.devicePixelRatio() * scale
    p.drawPixmap(QRectF(x - s / 2, y - s / 2, s, s), pm, QRectF(pm.rect()))


def _motes(p, st, pos, w, h, cx, light, lift, cam):
    """Polvo en el haz (cerca, ×1)."""
    pm = st["mote"]
    dx, dy = cam[0], cam[1]
    for i in range(28 if light else round(len(holo.MOTES) * (0.35 + 0.65 * lift))):
        x, y, a = holo.mote(i, pos)
        x, y = x * w + dx, y * h * 0.92 + dy
        half = 0.05 * h + max(0.0, holo.EMITTER * h - y) * 0.75  # dentro del cono brillan más
        _blit_at(p, pm, x, y, a * (1.0 if abs(x - cx) < half else 0.25), 1.0 if i % 5 else 2.0)


def _bokeh(p, st, pos, w, h, cam, lift):
    """Primer plano (×1,3): polvo grande desenfocado, tenue sobre la letra."""
    pm = st["bokeh"]
    for i in range(len(holo.BOKEH)):
        x, y, s, a = holo.bokeh(i, pos)
        x, y = x * w + 1.3 * cam[0], y * h + 1.3 * cam[1]
        over = 0.2 < y / h < 0.6
        _blit_at(p, pm, x, y, (0.10 + 0.14 * a) * (0.6 + 0.6 * lift) * (0.6 if over else 1.0), s)


def _ring(p, rgb, cx, y, rx, a, width, sy=1.0):
    p.setPen(QPen(_c(rgb, round(255 * max(0.0, min(1.0, a)))), width))
    p.drawEllipse(QPointF(cx, y), rx, rx * 0.22 * sy)


def _floor_fx(win, p, now, pos, cx, avail, h, tones, a, sy, light):
    """Suelo: anillo del golpe y, en el estribillo, anillos y una segunda rejilla que gira."""
    fy = (holo.EMITTER + 0.02) * h
    c2 = color.mix(tones[2], WHITE, 0.15)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setBrush(Qt.NoBrush)
    p.setOpacity(1.0)
    if a.chorus > 0.02:
        for t, al in holo.floor_rings(pos):
            _ring(p, c2, cx, fy, 0.22 * h + t * 0.55 * avail, 0.55 * al * a.chorus, 1.6, sy)
        if not light:  # segunda rejilla: radios que giran despacio
            p.setPen(QPen(_c(c2, round(70 * a.chorus)), 1.0))
            R, rot = 0.62 * avail, 0.15 * pos
            for k in range(12):
                th = rot + k * math.tau / 12
                c, s = math.cos(th), math.sin(th) * 0.22 * sy
                p.drawLine(QPointF(cx + 0.36 * R * c, fy + 0.36 * R * s), QPointF(cx + R * c, fy + R * s))
    br = holo.beat_ring(now - win.beat_t)
    if br:  # golpe: un anillo sale del proyector (el canal fuerte)
        t, al = br
        _ring(p, color.mix(tones[0], WHITE, 0.3), cx, fy, 0.20 * h + t * 0.50 * avail, al * (0.5 + 0.5 * a.lift),
              3.0 - 1.5 * t, sy)
        if not light:
            _ring(p, tones[0], cx, fy, 0.20 * h + t * 0.50 * avail, 0.35 * al, 9.0 - 6 * t, sy)
    p.setPen(Qt.NoPen)


def _backdrop(win, p, st, S, now, pos, w, h, avail, tones, a, cam, light):
    """Sala con paralaje (pantallas, suelo que avanza), efectos del suelo y el cono, con la pérdida de señal.

    Ligera: sala y suelo en una sola imagen, sin paralaje ni suma de luz; el drop es el mismo en 2D.
    """
    c1 = tones[0]
    cx, ey, hz = avail / 2, holo.EMITTER * h, holo.HORIZON * h
    age = now - win.drop_t
    sig = holo.signal(age)
    cone_a, sy, rebuild, shift, wave = sig if sig else (1.0, 1.0, 1.0, 0.0, None)
    cone_a *= holo.flicker(pos, a.outro)
    gather = 0.15 * holo.bump(age / 0.12) if 0 <= age < 0.12 else 0.0  # recogida: la escena baja un 15 %
    dark = QColor(0, 0, 0, round(255 * min(0.85, 0.22 * (1 - a.lift) + 0.5 * a.outro + gather)))
    add = QPainter.CompositionMode_SourceOver if light else QPainter.CompositionMode_Plus
    m = S["m"]
    p.setOpacity(1.0)
    if light:
        fdx = fdy = 0.0
        p.drawPixmap(0, 0, S["flat"])
    else:
        cdx, cdy, zoom = cam
        z = 1.02 + min(0.04, zoom - 1)
        sx, sy0 = (w - w * z) / 2 + 0.25 * cdx, (h - h * z) / 2 + 0.25 * cdy
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # fondo lejano y borroso: sin suavizado (más barato)
        p.drawPixmap(QRectF(sx, sy0, w * z, h * z), S["far"], QRectF(S["far"].rect()))
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing, False)
        scr = S["screens"]
        if scr:  # unas pocas pantallas encendidas, más con la música (cambian cada 1/3 s de canción)
            tick = int(pos * 3)
            p.setCompositionMode(add)
            for i in range(3 + round(9 * a.lift)):
                r = scr[(tick * 7 + i * 13 + (tick // 5) * i) % len(scr)]
                p.fillRect(QRectF(sx + r.x() * z, sy0 + r.y() * z, r.width() * z, r.height() * z),
                           _c(color.mix(NIGHT, c1, 0.5), round(14 + 26 * a.lift + 10 * a.beat)))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        fdx, fdy = 0.6 * cdx, 0.6 * cdy - (0.012 * h * holo.bump(wave) if wave is not None else 0.0)
        p.drawPixmap(QPointF(-m + fdx, -m + fdy), S["floor"])
        glow = 0.55 + 0.5 * a.lift
        front = h - (h - hz) * holo.out_cubic(wave) if wave is not None else -1e9
        for yy, b in holo.crossbars(pos):  # traviesas que avanzan hacia la cámara (más vivas en la ola)
            y = hz + (h - hz) * yy + fdy
            lit = glow + 2.0 * max(0.0, 1 - abs(y - front) / (0.08 * h))
            p.fillRect(QRectF(0, y, w, 1.0), _c(c1, min(255, round((18 + 85 * b) * lit))))
    if wave is not None:  # ola: la rejilla se ilumina en una franja que sube hasta el horizonte
        y = h - (h - hz) * holo.out_cubic(wave)
        p.setCompositionMode(add)
        p.setOpacity(0.9 * (1 - wave))
        p.setClipRect(QRectF(0, y - 0.05 * h, w, 0.10 * h))
        for _ in range(1 if light else 2):
            p.drawPixmap(QPointF(-m + fdx, -m + fdy), S["floor"])
        p.setClipping(False)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    p.fillRect(QRectF(0, 0, w, h), dark)
    p.save()
    p.translate(fdx, fdy)  # proyector, cono y efectos del suelo van con el suelo
    _floor_fx(win, p, now, pos, cx, avail, h, tones, a, sy, light)
    wd = 1.0 if light else holo.cone_width(a.lift, a.outro)
    cone = S["cone"]
    p.setCompositionMode(add)
    p.setOpacity(cone_a)
    if sy < 1:  # colapso: el cono se aplasta contra la boca y se ensancha en una raya
        f = wd * (1 + 0.5 * (1 - sy))
        p.drawPixmap(QRectF(cx - cx * f, ey - ey * sy, w * f, h * sy), cone, QRectF(cone.rect()))
    else:  # reconstrucción de abajo arriba (rebuild = 1: entero)
        top = ey * (1 - rebuild)
        src = cone.height() * top / h
        p.drawPixmap(QRectF(cx - cx * wd, top, w * wd, h - top), cone,
                     QRectF(0, src, cone.width(), cone.height() - src))
        if rebuild < 1 and not light:  # recién reconstruido: sobreexpuesto bajo el frente
            p.setOpacity(cone_a * (1 - rebuild))
            p.drawPixmap(QRectF(cx - cx * wd, top, w * wd, h - top), cone,
                         QRectF(0, src, cone.width(), cone.height() - src))
    if not light:
        t = holo.scan(pos)  # línea de escaneo que sube por el cono (tenue al pasar por la letra)
        y = ey - t * (ey - 0.04 * h)
        half = (0.07 * h + t * 0.42 * avail) * wd
        band = 0.06 if 0.24 * h < y < 0.58 * h else 0.22
        p.setOpacity(band * cone_a * (0.6 + 0.6 * a.lift) * (sy >= 1))
        p.drawPixmap(QRectF(cx - half, y - 0.012 * h, 2 * half, 0.024 * h), S["scan"], QRectF(S["scan"].rect()))
    _signal_lines(p, S, age, cx, ey, ey * (1 - rebuild), rebuild, avail, cx * wd, add)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    proj, px0, py0 = S["proj"]
    p.drawPixmap(QPointF(px0, py0), proj)
    p.restore()


def _signal_lines(p, S, age, cx, ey, top, rebuild, avail, cone_width_px, mode):
    """La raya del colapso y el frente de la reconstrucción (sumando luz; tenue al cruzar la letra)."""
    p.setCompositionMode(mode)
    k = holo.collapsed(age)
    sc, src = S["scan"], QRectF(S["scan"].rect())
    if k:  # la señal queda en una raya que cruza la sala
        half = 1.1 * avail
        p.setOpacity(k)
        p.drawPixmap(QRectF(cx - half, ey - 0.05 * ey, 2 * half, 0.10 * ey), sc, src)
        p.drawPixmap(QRectF(cx - 0.5 * half, ey - 0.02 * ey, half, 0.04 * ey), sc, src)
        p.drawPixmap(QRectF(cx - 0.25 * half, ey - 0.008 * ey, 0.5 * half, 0.016 * ey), sc, src)
    if 0 < rebuild < 1:
        f = top / max(1.0, ey)  # anchura del cono a esa altura
        half = 0.12 * ey + (1 - f) * (cone_width_px - 0.12 * ey)
        over = 0.3 if 0.28 < f < 0.85 else 1.0  # junto a la letra, más tenue
        p.setOpacity(over * (1 - rebuild) ** 0.4)
        p.drawPixmap(QRectF(cx - half, top - 0.035 * ey, 2 * half, 0.07 * ey), sc, src)
        p.drawPixmap(QRectF(cx - half, top - 0.01 * ey, 2 * half, 0.02 * ey), sc, src)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _rising(p, pos, cx, h, c2, light, sy):
    """Aros que suben por el cono."""
    if light:
        return
    ey = holo.EMITTER * h
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    p.setOpacity(1.0)
    for k in range(3):
        t = (pos * 0.22 + k / 3) % 1.0
        _ring(p, color.mix(c2, WHITE, 0.2), cx, ey - t * 0.17 * h * sy, 0.07 * h + 0.11 * h * t,
              0.45 * (1 - t) * min(1.0, t * 6), 1.3, sy)
    p.setPen(Qt.NoPen)


def _solo(p, st, s, cx, h, avail, tones, light):
    """Sin letra: carátula proyectada dentro del cono (teñida y con líneas de barrido) sobre anillos que suben."""
    side = min(0.24 * h, 0.30 * avail)
    pm = s.cover(round(side))
    key = (pm.cacheKey(), tones[0])
    if st.get("solo_key") != key:  # horneada: tinte y barrido
        st["solo_key"], tinted = key, pm.copy()
        q = QPainter(tinted)
        r = QRectF(0, 0, side + 1, side + 1)
        q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        q.fillRect(r, _c(tones[0], 45))
        for y in range(0, round(side), 4):
            q.fillRect(QRectF(0, y, side + 1, 1.5), _c(NIGHT, 70))
        q.end()
        st["solo_pm"] = tinted
    tinted = st["solo_pm"]
    side *= 1 + 0.025 * s.beat
    cy = 0.68 * h
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setBrush(Qt.NoBrush)
    n = 4 if light else 8
    for i, v in enumerate(s.levels(n)):  # anillos sobre el proyector: graves abajo
        y = holo.EMITTER * h - (i + 0.5) * (side * 1.2 / n)
        _ring(p, color.mix(tones[0], WHITE, 0.35), cx, y, side * (0.55 + 0.75 * v), s.level * (0.3 + 0.6 * v),
              1.5 + 1.5 * v)
    p.setOpacity(s.level * (0.94 + 0.06 * math.sin(s.pos * 17)))
    r = QRectF(cx - side / 2, cy - side / 2, side, side)
    p.drawPixmap(r, tinted, QRectF(tinted.rect()))
    p.setPen(QPen(_c(color.mix(tones[0], WHITE, 0.5), 220), 1.5))
    p.drawRect(r)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "hologram")
    st["baked"] = 0
    light = win.quality.light
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    if st.get("pal") != (pal, win.rgb):
        st["pal"] = (pal, win.rgb)
        st["tones"] = holo.tones(tuple(win.rgb), pal[1] if len(pal) > 1 else None)
    tones = st["tones"]
    c1 = tones[0]
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    cx = avail / 2
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _scene(w, h, avail, c1, light, dpr)
        st["bg"]["scan"] = _glow(64, 8, color.mix(c1, WHITE, 0.5), 255, dpr)
        st["mote"] = _glow(4, 4, color.mix(c1, WHITE, 0.6), 255, dpr)
        st["bokeh"] = _glow(0.035 * h, 0.035 * h, color.mix(c1, WHITE, 0.4), 120, dpr)
        st["mouth"] = _glow(0.14 * h, 0.05 * h, color.mix(c1, WHITE, 0.4), 200, dpr)
    st["ey"], st["cx"] = holo.EMITTER * h, cx
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    M = max(w, h)
    if light:
        cam = (0.0, 0.0, 1.0)
    else:
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        cam = (dx * M, dy * M, zoom)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    _backdrop(win, p, st, st["bg"], now, pos, w, h, avail, tones, a, cam, light)
    sig = holo.signal(now - win.drop_t)
    sy, shift = (sig[1], sig[3]) if sig else (1.0, 0.0)
    _motes(p, st, pos, w, h, cx, light, a.lift, cam)
    _rising(p, pos, cx + 0.6 * cam[0], h, tones[2], light, sy)
    br = holo.beat_ring(now - win.beat_t)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    _blit(p, st["mouth"], QRectF(cx - 0.14 * h + 0.6 * cam[0], (holo.EMITTER - 0.05) * h + 0.6 * cam[1],
                                 0.28 * h, 0.10 * h),
          (0.35 + 0.15 * (br[1] if br else 0.0)) * holo.flicker(pos, a.outro) * (sig[0] if sig else 1.0))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    message = color.legible(c1, NIGHT)
    if vistas.status(win, p, message):
        return
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = holo.lines_at(times, ends, pos)
    s = vistas.solo(win, now)
    if s:
        _solo(p, st, s, cx, h, avail, tones, light)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    if new < 0:
        win._message(p, "♪", rgb=message)
    else:
        p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
        if old >= 0 and a_old > 0.01:
            Lo = _line(win, st, idx[old], ends[old], w, h, tones, dpr)
            sq = holo.squash(a_old)
            _draw_line(win, st, p, Lo, pos, tones, dpr, light, a_old, 99.0, sq, shift)
            k = holo.bump(1 - sq)  # se aplasta en una raya de luz
            if k > 0.02:
                p.setOpacity(k * a_old ** 0.5)
                p.fillRect(QRectF(cx - Lo["half"], Lo["cy"] - 1, 2 * Lo["half"], 2),
                           _c(color.mix(tones[1], WHITE, 0.5)))
        if a_new > 0.001:
            Ln = _line(win, st, idx[new], ends[new], w, h, tones, dpr)
            _draw_line(win, st, p, Ln, pos, tones, dpr, light, a_new, pos - t_in, 1.0, shift)
        if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
            _prebake(win, st, _line(win, st, idx[new + 1], ends[new + 1], w, h, tones, dpr), tones, dpr, light)
    if not light:
        _bokeh(p, st, pos, w, h, cam, a.lift)
    p.setOpacity(1.0)


def _blit(p, pm, rect, a):
    p.setOpacity(max(0.0, min(1.0, a)))
    p.drawPixmap(rect, pm, QRectF(pm.rect()))

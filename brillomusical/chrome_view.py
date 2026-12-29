"""Cromo (pintura): plató synthwave de Kung Fury con suelo de espejo; la letra es metal pulido horneado.

Capas (paralaje con arc.camera): lejos el cielo, el sol a franjas y las montañas (×0,28) → en medio los focos (×0,55)
→ cerca el reflejo de la línea, la rejilla que avanza y la niebla (×1) → letra (quieta) → polvo en los haces (×1,3).
Drop: los focos se apagan, se encienden en secuencia, una franja especular cruza la línea y nace una estrella.
Sin tirones: capas en fotogramas distintos y ≤ BAKES horneados por fotograma; la línea siguiente se prehornea
desde 1 s antes (palabras y resplandor) y la que sale solo reutiliza pixmaps hechos.
"""
import colorsys
import functools
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient)

from . import arc, chrome, color, effects, kinetic, lyrics, vinyl, vistas

WHITE = (255, 255, 255)
NIGHT = (14, 12, 22)  # cielo del plató, para el contraste de los mensajes
MAX_PMS, MAX_LINES = 160, 6
BAKES = 3  # horneados como mucho por fotograma (capas, palabras y resplandores)
M = 0.04  # margen horizontal de las capas (·ancho): la cámara las desliza sin destapar los bordes
FAR, MID, NEAR, FRONT = 0.28, 0.55, 1.0, 1.3  # profundidad de cada capa


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr, aa=True):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing, aa)
    q.setPen(Qt.NoPen)
    return pm, q


def _ellipse(q, g, cx, cy, rx, ry):
    """Degradado radial unitario estirado a una elipse."""
    q.save()
    q.translate(cx, cy)
    q.scale(rx, ry)
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), 1, 1)
    q.restore()


def _radial(rgb, a0, a1=0):
    g = QRadialGradient(0, 0, 1)
    g.setColorAt(0, _c(rgb, a0))
    g.setColorAt(1, _c(rgb, a1))
    return g


# --- capas del plató (horneadas) ---

@functools.lru_cache(maxsize=1)
def _grain():
    """Tesela 64×64 de grano fino: rompe las bandas de los degradados oscuros."""
    rnd = random.Random(7)
    data = b"".join(bytes((7, 7, 7, 7)) if rnd.random() < 0.5 else bytes((0, 0, 0, 9)) for _ in range(64 * 64))
    return QImage(data, 64, 64, QImage.Format_ARGB32_Premultiplied).copy()


def _margins(w, h):
    return M * w, math.ceil(0.024 * max(w, h))


def _far(w, h, avail, t1, t2, dpr):
    """Cielo, sol synthwave a franjas, montañas y suelo oscuro, con margen para la cámara."""
    mx, my = _margins(w, h)
    pm, q = _pixmap(w + 2 * mx, h + 2 * my, dpr)
    q.translate(mx, my)
    fy = chrome.FLOOR * h
    sky = QLinearGradient(0, -my, 0, fy)
    sky.setColorAt(0, _c((7, 6, 13)))
    sky.setColorAt(0.7, _c(color.mix((12, 10, 22), t1, 0.08)))
    sky.setColorAt(1, _c(color.mix((16, 12, 26), t1, 0.2)))
    q.fillRect(QRectF(-mx, -my, w + 2 * mx, fy + my), sky)
    ground = QLinearGradient(0, fy, 0, h + my)
    ground.setColorAt(0, _c(color.mix((12, 10, 18), t1, 0.1)))
    ground.setColorAt(1, _c((5, 5, 8)))
    q.fillRect(QRectF(-mx, fy, w + 2 * mx, h - fy + my), ground)
    cx, r = avail / 2, 0.2 * h
    _ellipse(q, _radial(color.mix(t1, t2, 0.4), 70), cx, fy - 0.3 * r, 2.4 * r, 1.4 * r)  # halo del sol
    q.save()  # sol: arriba el segundo color, abajo el acento; franjas que engordan hacia el horizonte
    q.setClipRect(QRectF(cx - r, fy - r, 2 * r, r))
    sun = QLinearGradient(0, fy - r, 0, fy)
    sun.setColorAt(0, _c(color.mix(t2, WHITE, 0.25), 120))
    sun.setColorAt(1, _c(t1, 110))
    q.setBrush(sun)
    path = QPainterPath()
    path.addEllipse(QPointF(cx, fy), r, r)
    for k in range(6):
        y = fy - r * (0.5 - 0.085 * k)
        path.addRect(QRectF(cx - r, y, 2 * r, 0.018 * r * (1 + 1.4 * k)))
    path.setFillRule(Qt.OddEvenFill)
    q.drawPath(path)
    q.restore()
    rnd = random.Random(3)
    for depth, (tone, rim) in enumerate((((20, 16, 32), 40), ((11, 10, 18), 70))):  # dos cordilleras
        pts = [QPointF(-mx, fy)]
        n = 14
        for i in range(n + 1):
            x = -mx + (w + 2 * mx) * i / n
            mid = abs(x - cx) / (w / 2)
            hgt = (0.03 + 0.09 * rnd.random()) * h * (0.35 + 0.65 * min(1.0, mid)) * (1.25 - 0.35 * depth)
            pts.append(QPointF(x, fy - hgt))
        pts.append(QPointF(w + mx, fy))
        q.setBrush(_c(color.mix(tone, t1, 0.08)))
        q.drawPolygon(QPolygonF(pts))
        q.setPen(QPen(_c(color.mix(t1, WHITE, 0.3), rim), 1.2))
        q.drawPolyline(QPolygonF(pts[1:-1]))
        q.setPen(Qt.NoPen)
    line = QLinearGradient(-mx, 0, w + mx, 0)  # horizonte encendido
    for at, a in ((0, 0), (0.5, 220), (1, 0)):
        line.setColorAt(at, _c(color.mix(t1, WHITE, 0.45), a))
    q.fillRect(QRectF(-mx, fy - 1, w + 2 * mx, 2), line)
    _ellipse(q, _radial(t1, 60), cx, fy, 0.6 * avail, 0.035 * h)
    q.fillRect(QRectF(-mx, -my, w + 2 * mx, h + 2 * my), QBrush(_grain()))
    q.end()
    return pm


def _fog(far, w, h, dpr):
    """El suelo con opacidad creciente: tapa el reflejo según se aleja del horizonte."""
    mx, my = _margins(w, h)
    fy = chrome.FLOOR * h
    pm = far.copy(0, round((fy + my) * dpr), far.width(), round((h - fy) * dpr))
    pm.setDevicePixelRatio(dpr)
    q = QPainter(pm)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    g = QLinearGradient(0, 0, 0, chrome.FOG * h)
    g.setColorAt(0, _c(WHITE, 0))
    g.setColorAt(1, _c(WHITE))
    q.fillRect(QRectF(0, 0, far.width() / dpr, h - fy), g)
    q.end()
    return pm


def _grid(w, h, avail, t1, dpr, light):
    """Rejilla del suelo: las líneas que convergen en el punto de fuga (las filas se pintan vivas)."""
    mx, _ = _margins(w, h)
    fy = chrome.FLOOR * h
    pm, q = _pixmap(w + 2 * mx, h - fy, dpr, not light)
    q.translate(mx, 0)
    cx = avail / 2
    rgb = color.mix(t1, WHITE, 0.25)
    for k in range(-16, 17):
        g = QLinearGradient(0, 0, 0, h - fy)
        g.setColorAt(0, _c(rgb, 10))
        g.setColorAt(1, _c(rgb, 95))
        q.setPen(QPen(QBrush(g), 1.2))
        q.drawLine(QPointF(cx + k * 0.004 * w, 0), QPointF(cx + k * 0.16 * w, h - fy))
    q.end()
    return pm


def _cone(x, w, h, avail, rgb, dpr):
    """Haz de un foco desde el techo hasta el suelo, inclinado hacia la letra, con su charco de luz.
    Devuelve (pixmap, x izquierda lógica)."""
    fy = chrome.FLOOR * h
    top = x * avail
    foot = top + (0.5 * avail - top) * 0.35
    spread = 0.09 * avail
    left = min(top, foot - spread) - 4
    right = max(top, foot + spread) + 4
    pm, q = _pixmap(right - left, fy + 0.07 * h, dpr)
    q.translate(-left, 0)
    for wide, a in ((1.0, 46), (0.45, 64)):  # haz ancho y núcleo
        g = QLinearGradient(0, 0, 0, fy)
        g.setColorAt(0, _c(color.mix(rgb, WHITE, 0.4), a * 2))
        g.setColorAt(0.25, _c(rgb, a))
        g.setColorAt(1, _c(rgb, a * 0.35))
        q.setBrush(g)
        s = spread * wide
        q.drawPolygon(QPolygonF([QPointF(top - 3 * wide, 0.035 * h), QPointF(top + 3 * wide, 0.035 * h),
                                 QPointF(foot + s, fy), QPointF(foot - s, fy)]))
    _ellipse(q, _radial(rgb, 110), foot, fy + 0.025 * h, 1.3 * spread, 0.035 * h)
    q.end()
    return pm, left


def _glow(rgb, a=255):
    """Sprite de luz 64×64: lámpara del foco y mota de polvo."""
    pm, q = _pixmap(64, 64, 1.0)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(WHITE, a))
    g.setColorAt(0.18, _c(color.mix(rgb, WHITE, 0.6), a * 0.8))
    g.setColorAt(0.5, _c(rgb, a * 0.22))
    g.setColorAt(1, _c(rgb, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(32, 32), 32, 32)
    q.end()
    return pm


def _star(rgb):
    """Estrella de 4 puntas largas y finas con halo, 128×128."""
    pm, q = _pixmap(128, 128, 1.0)
    q.setBrush(_radial(color.mix(rgb, WHITE, 0.4), 170))
    q.translate(64, 64)
    q.scale(30, 30)
    q.drawEllipse(QPointF(0, 0), 1, 1)
    q.resetTransform()
    for pts in (((64, 0), (69, 64), (64, 128), (59, 64)), ((0, 64), (64, 69), (128, 64), (64, 59))):
        g = QRadialGradient(64, 64, 64)
        g.setColorAt(0, _c(WHITE))
        g.setColorAt(1, _c(color.mix(rgb, WHITE, 0.5), 0))
        q.setBrush(g)
        q.drawPolygon(QPolygonF([QPointF(*xy) for xy in pts]))
    q.setBrush(_c(WHITE))
    q.drawEllipse(QPointF(64, 64), 4, 4)
    q.end()
    return pm


def _streak():
    """Barrido de brillo de la línea que se va: mancha alargada blanca, 128×32."""
    pm, q = _pixmap(128, 32, 1.0)
    q.scale(4, 1)
    g = QRadialGradient(16, 16, 16)
    g.setColorAt(0, _c(WHITE, 200))
    g.setColorAt(0.4, _c(WHITE, 70))
    g.setColorAt(1, _c(WHITE, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(16, 16), 16, 16)
    q.end()
    return pm


def _mist(w, h, dpr):
    """Niebla baja que se desliza sobre el suelo: banda de manchas claras que se repite cada ancho w."""
    hh = 0.2 * h
    pm, q = _pixmap(w, hh, dpr)
    for i in range(16):
        x = ((i * 0.618034) % 1.0) * w
        y = (0.3 + 0.5 * ((i * 0.381966) % 1.0)) * hh
        rx, ry = (0.08 + 0.06 * ((i * 0.7548) % 1.0)) * w, 0.35 * hh
        for dx in (-w, 0, w):  # se repite sin costura
            _ellipse(q, _radial((150, 152, 168), 30), x + dx, y, rx, ry)
    q.end()
    return pm


def _veil(dpr):
    """Velo oscuro detrás de la letra (radial, 256×128 lógicos; se estira a la línea)."""
    pm, q = _pixmap(256, 128, dpr)
    _ellipse(q, _radial(chrome.VEIL, 150), 128, 64, 128, 64)
    q.end()
    return pm


def _layers(win, st, w, h, avail, t1, t2, dpr, light, first):
    """Capas del plató: el cielo en el primer fotograma (first) y el resto de una en una, al final del fotograma,
    con lo que deje la letra del presupuesto (la palabra activa y su resplandor van antes)."""
    key = (w, h, win.reserved, dpr, t1, t2, light)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        for k in [k for k in st if isinstance(k, str) and k.startswith("L_")]:
            del st[k]
        st["L_far"] = _far(w, h, avail, t1, t2, dpr)
        st["baked"] += 1
    if first:
        return
    xs = chrome.SPOTS + chrome.EXTRA
    jobs = [("L_veil", lambda: _veil(dpr)), ("L_grid", lambda: _grid(w, h, avail, t1, dpr, light)),
            ("L_lamp", lambda: _glow(t1)), ("L_star", lambda: _star(t1)), ("L_streak", _streak)]
    jobs += [(f"L_cone{x}", functools.partial(_cone, x, w, h, avail, t2 if x in chrome.EXTRA else t1, dpr))
             for x in xs if not (light and x in chrome.EXTRA)]
    if not light:
        jobs += [("L_fog", lambda: _fog(st["L_far"], w, h, dpr)), ("L_mist", lambda: _mist(w, h, dpr)),
                 ("L_mote", lambda: _glow((220, 225, 240), 150))]
    for name, make in jobs:
        if st["baked"] >= BAKES:
            return
        if name not in st:
            st[name] = make()
            st["baked"] += 1


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Bahnschrift")  # Windows 10 1709+; si falta, Impact (en todos los Windows)
        f.setWeight(QFont.Bold)
        if "Bahnschrift" not in QFontInfo(f).family():
            f = QFont("Impact")
        f.setPixelSize(max(8, round(px)))
        f.setLetterSpacing(QFont.PercentageSpacing, 103)
        st[key] = f
    return f


def _pad(px):
    """Margen del pixmap: la tilde de una mayúscula sobresale del ascent (~0,17 del cuerpo); ≥ max(6, 0,22·px)."""
    return round(0.24 * px) + 3


def word_pm(st, text, px, kind, tint, dpr, force=True):
    """Palabra horneada. kind: metal (la que suena) | matte (cantada) | brushed (pendiente, metal cepillado)
    | flat (blanco liso: máscara y resplandor). Sin force devuelve None si este fotograma ya horneó BAKES."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint if kind in ("metal", "matte") else None, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    w, h = fm.horizontalAdvance(text) + 2 * pad, fm.ascent() + fm.descent() + 2 * pad
    pm, q = _pixmap(w, h, dpr)
    base = pad + fm.ascent()
    path = QPainterPath()
    path.addText(QPointF(pad, base), font, text)
    if kind == "flat":
        q.fillPath(path, _c(WHITE))
    else:
        top = base - fm.capHeight()
        q.strokePath(path, QPen(_c((6, 6, 8), 235), max(2.0, 0.07 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        bevel = {"metal": 200, "matte": 70, "brushed": 55}[kind]
        q.fillPath(path.translated(0, -max(1.0, 0.025 * px)), _c(WHITE, bevel))
        g = QLinearGradient(0, top, 0, base)
        if kind == "metal":  # cielo (blanco → acero) | horizonte de la carátula (oscuro → claro)
            g.setColorAt(0, _c(WHITE))
            g.setColorAt(0.3, _c((236, 242, 252)))
            g.setColorAt(0.47, _c((178, 190, 210)))
            g.setColorAt(0.5, _c(tint))
            g.setColorAt(0.8, _c(color.mix(tint, WHITE, 0.45)))
            g.setColorAt(1, _c(color.mix(tint, WHITE, 0.8)))
        elif kind == "matte":
            g.setColorAt(0, _c((214, 216, 222)))
            g.setColorAt(0.47, _c((160, 164, 172)))
            g.setColorAt(0.5, _c(color.mix((150, 153, 160), tint, 0.3)))
            g.setColorAt(1, _c((196, 198, 204)))
        else:  # metal cepillado: degradado gris de 2 tonos
            g.setColorAt(0, _c(chrome.BRUSHED[0]))
            g.setColorAt(1, _c(chrome.BRUSHED[1]))
        q.fillPath(path, g)
    q.end()
    if len(cache) >= MAX_PMS:
        cache.pop(next(iter(cache)))  # la más antigua; nunca clear() entero
    cache[key] = pm
    return pm


def _band(st, hh, px, tint, dpr, wide=1.0):
    """Franja diagonal de brillo («/») a la altura de una palabra: blanca en el centro y acento en los bordes."""
    bands = st.setdefault("bands", {})
    key = (round(hh), round(px), tint, dpr, wide)
    pm = bands.get(key)
    if pm is None:
        if len(bands) >= 8:
            bands.pop(next(iter(bands)))
        bw, lean = 0.42 * px * wide, 0.3
        pm, q = _pixmap(bw + lean * hh, hh, dpr)
        k = 1 / (1 + lean * lean)
        g = QLinearGradient(QPointF(0, hh), QPointF(bw * k, hh + lean * bw * k))
        g.setColorAt(0, _c(tint, 0))
        g.setColorAt(0.3, _c(tint, 200))
        g.setColorAt(0.5, _c(WHITE, 250))
        g.setColorAt(0.7, _c(tint, 200))
        g.setColorAt(1, _c(tint, 0))
        q.fillRect(QRectF(0, 0, bw + lean * hh, hh), g)
        q.end()
        bands[key] = pm
    return pm


def _shine(st, p, text, px, r, at, tint, dpr, alpha=0.9, wide=1.0):
    """La franja recorre la palabra: se desplaza un pixmap y se recorta con la máscara de la palabra.
    El lienzo de trabajo se redondea a 64 px para reutilizarlo entre palabras."""
    mask = word_pm(st, text, px, "flat", None, dpr, force=False)
    if mask is None:
        return
    band = _band(st, mask.height() / dpr, px, tint, dpr, wide)
    key = ("scratch", -(-mask.width() // 64) * 64, -(-mask.height() // 64) * 64)
    pm = st.get(key)
    if pm is None:
        old = [k for k in st if isinstance(k, tuple) and k[0] == "scratch"]
        if len(old) >= 6:
            del st[old[0]]
        pm = st[key] = QPixmap(key[1], key[2])
        pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.drawPixmap(QPointF(at * mask.width() / dpr - band.width() / dpr / 2, 0), band)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    q.drawPixmap(0, 0, mask)
    q.end()
    p.setOpacity(min(1.0, alpha))
    p.drawPixmap(r, pm, QRectF(0, 0, mask.width(), mask.height()))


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


def _rows(st, words, bgs, px, maxw, h):
    """(px, fm, escalas, anchos, espacio, filas): 1-2 filas sin palabra huérfana; baja un 8 % si no cabe."""
    while True:
        fm = QFontMetricsF(_font(st, px))
        scale = [0.72 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.26 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= chrome.SIZE_MIN * h:
            break
        px = max(chrome.SIZE_MIN * h, px * 0.92)
    if rows is None:  # al mínimo: una palabra enorme se encoge y se reparte como se pueda
        fit = [min(1.0, maxw / x) if x else 1.0 for x in widths]
        scale = [s * f for s, f in zip(scale, fit)]
        widths = [x * f for x, f in zip(widths, fit)]
        rows = kinetic.wrap(widths, space, maxw)
    return px, fm, scale, widths, space, rows


def _line(win, st, idx, end, w, h, tints, dpr):
    """Composición de la línea idx, una vez: textos, cajas (apoyadas en el suelo), escala y tiempos."""
    lines = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, tints, dpr)
    out = lines.get(key)
    if out is not None:
        return out
    if len(lines) >= MAX_LINES:
        lines.pop(next(iter(lines)))
    words = [x.upper() for x in lyrics.words(win.lines[idx][1])]
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = list(lyrics.word_times(win.lines, idx))
    times += [end] * (len(words) - len(times))
    avail = w - win.reserved
    px, fm, scale, widths, space, rows = _rows(st, words, bgs, chrome.SIZE * h, 0.86 * avail, h)
    lh = 1.12 * fm.capHeight() + 0.3 * px
    pad = _pad(px)
    floor = chrome.FLOOR * h
    boxes = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        base = floor - 0.02 * h - (len(rows) - 1 - r) * lh  # la última fila se apoya en el suelo
        for i in row:
            s = scale[i]
            boxes[i] = QRectF(x - pad * s, base - (pad + fm.ascent()) * s, widths[i] + 2 * pad * s,
                              (fm.ascent() + fm.descent() + 2 * pad) * s)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    agent = model["agent"] if model else None
    placed = [b for b in boxes if b is not None]
    out = lines[key] = {"words": words, "px": px, "boxes": boxes, "scale": scale, "times": times, "ends": ends,
                        "tint": tints[1] if agent == "v2" else tints[0], "n": len(words),
                        "top": min((b.top() for b in placed), default=floor),
                        "left": min((b.left() for b in placed), default=0.0),
                        "right": max((b.right() for b in placed), default=0.0)}
    return out


def _blit(p, pm, r, s, a):
    """Pixmap en la caja r (que ya lleva la escala de la palabra) escalado s alrededor de su centro."""
    if pm is None or a <= 0.004:
        return
    p.setOpacity(min(1.0, a))
    if s == 1.0:
        p.drawPixmap(r, pm, QRectF(pm.rect()))
    else:
        c = r.center()
        p.drawPixmap(QRectF(c.x() - r.width() * s / 2, c.y() - r.height() * s / 2, r.width() * s, r.height() * s),
                     pm, QRectF(pm.rect()))


def _word(st, p, L, i, r, tw, a, dpr, s=1.0, force=True):
    """Una palabra en su estado: pendiente en metal cepillado, la que suena en cromo y cantada en metal mate."""
    text, px, tint = L["words"][i], L["px"], L["tint"]
    dur = L["ends"][i] - L["times"][i]
    k = chrome.lit(tw, dur)
    if k < 1:
        if tw <= dur:
            _blit(p, word_pm(st, text, px, "brushed", None, dpr, force), r, s, a * chrome.PENDING * (1 - k))
        else:
            _blit(p, word_pm(st, text, px, "matte", tint, dpr, force), r, s, a * chrome.SUNG * (1 - k))
    if k > 0:
        _blit(p, word_pm(st, text, px, "metal", tint, dpr, force), r, s, a * k)
        f = chrome.flash(tw) if tw <= dur else 0.0
        flat = word_pm(st, text, px, "flat", None, dpr, force=False) if f else None
        if flat is not None:  # destello del cromo al activarse (solo la palabra, ≤ 0,18)
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            _blit(p, flat, r, s * (1 + 0.25 * f), a * f)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    return k


def _old_line(st, p, L, pos, a, dpr, streak):
    """La vieja sube toda a la vez y se funde, con un barrido de brillo; solo reutiliza pixmaps ya hechos."""
    dy = -chrome.rise(a) * L["px"]
    for i, box in enumerate(L["boxes"]):
        if box is not None:
            _word(st, p, L, i, box.translated(0, dy), pos - L["times"][i], a, dpr, force=False)
    if streak is not None and L["right"] > L["left"]:
        sweep = -0.2 + 1.4 * (1 - a)
        sw, sh = 0.3 * (L["right"] - L["left"]) + 0.1 * L["px"], 1.1 * L["px"]
        mid = L["boxes"][-1].center().y() + dy if L["boxes"][-1] is not None else L["top"]
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity(min(1.0, 1.6 * a * (1 - a) * 2))
        p.drawPixmap(QRectF(L["left"] + sweep * (L["right"] - L["left"]) - sw / 2, mid - sh / 2, sw, sh), streak,
                     QRectF(streak.rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _new_line(win, st, p, L, pos, a, t_in, dpr, dage, sig):
    """La nueva baja del techo palabra a palabra; la que suena brilla, encoge antes y salta al sonar."""
    cur = None
    for i, box in enumerate(L["boxes"]):
        if box is None:
            continue
        ea, es, edy = chrome.enter(i, L["n"], pos - t_in)
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        r = box.translated(0, edy * L["px"])
        s = es * chrome.scale(tw, dur)
        k = chrome.lit(tw, dur)
        if k > 0 and win.bloom_k:  # resplandor común, solo si ya está horneado (lo prepara el prehorneado)
            flat = word_pm(st, L["words"][i], L["px"], "flat", None, dpr, force=False)  # cuenta en BAKES
            if flat is not None and (flat.cacheKey(), L["tint"]) not in win.finish.blooms:
                if st["baked"] >= BAKES:
                    flat = None  # sin presupuesto: el resplandor llega en el fotograma siguiente
                else:
                    st["baked"] += 1
            if flat is not None:
                win.finish.draw_bloom(p, flat, r, L["tint"], 0.45 * k * a * ea * win.bloom_k, 1.05)
        _word(st, p, L, i, r, tw, a * ea, dpr, s)
        if 0 <= tw <= dur:
            cur = (i, r, tw, s)
    if cur:  # franja de brillo al activarse
        at = chrome.sheen(cur[2])
        if at is not None:
            c = cur[1].center()
            rr = QRectF(c.x() - cur[1].width() * cur[3] / 2, c.y() - cur[1].height() * cur[3] / 2,
                        cur[1].width() * cur[3], cur[1].height() * cur[3])
            _shine(st, p, L["words"][cur[0]], L["px"], rr, at, color.mix(L["tint"], WHITE, 0.2), dpr, 0.9 * a)
    at = chrome.band(dage)
    if at is not None and L["right"] > L["left"]:  # firma: la franja especular cruza toda la línea
        gx = L["left"] + at * (L["right"] - L["left"])
        for i, box in enumerate(L["boxes"]):
            if box is not None and box.left() - box.width() < gx < box.right() + box.width():
                _shine(st, p, L["words"][i], L["px"], box, (gx - box.left()) / box.width(), L["tint"], dpr,
                       sig * a, 2.2)
        streak = st.get("L_streak")
        bottom = max(b.bottom() for b in L["boxes"] if b is not None)
        if streak is not None:  # luz que roza el cromo por delante de la franja
            sw, sh = 0.5 * (L["right"] - L["left"]), bottom - L["top"]
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.setOpacity(min(1.0, 0.85 * sig * a * effects.bump(effects.clamp(at))))
            p.drawPixmap(QRectF(gx - sw / 2, L["top"], sw, sh), streak, QRectF(streak.rect()))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _prebake(win, st, L, dpr):
    """Con lo que sobre del presupuesto: cepillado, cromo, máscara + resplandor y mate de cada palabra."""
    for text in L["words"]:
        for kind in ("brushed", "metal", "flat", "matte"):
            if st["baked"] >= BAKES:
                return
            pm = word_pm(st, text, L["px"], kind, L["tint"], dpr, force=False)
            if kind == "flat" and pm is not None and (pm.cacheKey(), L["tint"]) not in win.finish.blooms:
                if st["baked"] >= BAKES:
                    return
                win.finish.bloom(pm, L["tint"])
                st["baked"] += 1


# --- escena viva ---

def _spots(p, st, now, pos, w, h, avail, A, ox, light, dage, sig):
    """Focos del plató: haz, lámpara y fogonazo; el golpe sube su intensidad un 20 % (canal fuerte)."""
    list_ = chrome.spots(pos, A.chorus, A.outro)
    base = (0.42 + 0.28 * A.lift) * (1 + 0.2 * A.beat)
    if not light:
        p.setCompositionMode(QPainter.CompositionMode_Plus)
    lamp = st.get("L_lamp")
    k = 0  # orden de encendido entre los focos visibles
    xs = sorted(chrome.SPOTS + chrome.EXTRA)
    for (x, on, extra), x0 in zip(list_, xs):
        if on <= 0.01 or (light and extra):
            continue
        power = 1 + (chrome.spot_power(k, dage) - 1) * sig
        k += 1
        cone = st.get(f"L_cone{x0}")
        dx = (x - x0) * avail + ox
        flare = max(0.0, power - 1)  # fogonazo al encenderse en el drop
        if cone is not None:
            pm, left = cone
            v = on * base * power * (1 + 1.2 * flare)
            while v > 0.004:  # más de 1: otra pasada (el haz se satura)
                p.setOpacity(min(1.0, v))
                p.drawPixmap(QPointF(left + dx, 0), pm)
                v -= 1
        lx = x0 * avail + dx
        if lamp is not None:
            size = 0.06 * h * (1 + 4 * flare)
            p.setOpacity(min(1.0, on * (0.5 + 0.5 * min(1.0, power)) * (0.7 + 0.3 * A.beat)))
            p.drawPixmap(QRectF(lx - size / 2, 0.035 * h - size / 2, size, size), lamp, QRectF(lamp.rect()))
        star = st.get("L_star")
        if flare > 0.05 and star is not None:  # destello de 4 puntas en la lámpara que se enciende
            size = 0.16 * h * flare
            p.setOpacity(min(1.0, on * flare))
            p.drawPixmap(QRectF(lx - size / 2, 0.035 * h - size / 2, size, size), star, QRectF(star.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _floor(p, st, pos, w, h, A, t1, ox_far, ox, light):
    """Suelo: niebla que tapa el reflejo lejano, rejilla que avanza hacia la cámara y bruma baja."""
    mx, _ = _margins(w, h)
    fy = chrome.FLOOR * h
    fog = st.get("L_fog")
    if fog is not None:
        p.setOpacity(1.0)
        p.drawPixmap(QPointF(ox_far - mx, fy), fog)
    grid = st.get("L_grid")
    glow = 0.55 + 0.45 * A.chorus
    if grid is not None:
        p.setOpacity(min(1.0, glow * (1 - 0.5 * A.outro)))
        p.drawPixmap(QPointF(ox - mx, fy), grid)
    rgb = color.mix(t1, WHITE, 0.25)
    for y, a in chrome.grid_rows(st.get("grid_phase", 0.0)):
        if a > 0.02:
            p.setOpacity(min(1.0, a * glow * (1 - 0.5 * A.outro)))
            p.setPen(QPen(_c(rgb, 150), 1.0 + 1.2 * y))
            yy = fy + 2 + y * (h - fy)
            p.drawLine(QPointF(-mx + ox, yy), QPointF(w + mx + ox, yy))
    p.setPen(Qt.NoPen)
    mist = st.get("L_mist")
    if mist is not None:
        off = (pos * 0.025 * w) % w
        p.setOpacity(min(1.0, 0.8 - 0.35 * A.chorus + 0.3 * A.outro))
        p.drawPixmap(QPointF(-off, fy), mist)
        p.drawPixmap(QPointF(w - off, fy), mist)


def _reflect(st, p, L, pos, a, t_in, dpr, floor, gain):
    """Reflejo invertido de la línea en el suelo de espejo (solo pixmaps ya horneados)."""
    p.save()
    p.translate(0, 2 * floor)
    p.scale(1, -1)
    for i, box in enumerate(L["boxes"]):
        if box is None:
            continue
        ea = chrome.enter(i, L["n"], pos - t_in)[0]
        tw = pos - L["times"][i]
        on = 1 + 1.4 * chrome.lit(tw, L["ends"][i] - L["times"][i])  # la que suena se refleja nítida en el espejo
        _word(st, p, L, i, box, tw, a * ea * chrome.REFLECT * gain * on, dpr, force=False)
    p.restore()


def _motes(p, st, pos, w, h, avail, ox, light, lift):
    """Polvo que flota en los haces, por delante de todo (×1,3); poco sobre la letra."""
    mote = st.get("L_mote")
    if mote is None:
        return
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for x, y, s, a in chrome.motes(pos, 8 if light else 22):
        size = (3 + 7 * s) * h / 720
        p.setOpacity(min(0.35, a * (0.25 + 0.25 * lift)))
        p.drawPixmap(QRectF(x * avail + ox - size / 2, y * h - size / 2, size, size), mote, QRectF(mote.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _signature_star(p, st, L, dage, sig, h):
    """Estrella de 4 puntas de 160 px sobre la última letra: gira 45° y se apaga."""
    s = chrome.star(dage)
    star = st.get("L_star")
    if s is None or star is None or not L["boxes"] or L["boxes"][-1] is None:
        return
    a, k, ang = s
    box = L["boxes"][-1]
    pad = _pad(L["px"]) * L["scale"][-1]
    size = 160 * h / 720 * k
    p.save()
    p.translate(box.right() - pad - 0.05 * L["px"], box.top() + pad + 0.05 * L["px"])
    p.rotate(ang)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.setOpacity(min(1.0, a * sig))
    p.drawPixmap(QRectF(-size / 2, -size / 2, size, size), star, QRectF(star.rect()))
    p.restore()


def _sun_art(p, s, st, t1, t2, w, h, avail):
    """Modo sin letra: la carátula dentro del sol (franjas en el tercio inferior), horneado una vez."""
    side = round(min(0.26 * h, 0.3 * avail))
    pm = s.cover(side)
    key = (pm.cacheKey(), side, t1, t2)
    if st.get("sun_key") != key:
        r, dpr = side / 2, pm.devicePixelRatio()
        sun, q = _pixmap(3.6 * r, 3.6 * r, dpr)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        c = QPointF(1.8 * r, 1.8 * r)
        halo = QRadialGradient(c, 1.8 * r)
        halo.setColorAt(0.5, _c(t1, 150))
        halo.setColorAt(1, _c(t1, 0))
        q.setBrush(halo)
        q.drawEllipse(c, 1.8 * r, 1.8 * r)
        disc = QPainterPath()
        disc.addEllipse(c, r, r)
        cuts = QPainterPath()
        for k in range(4):  # franjas cada vez más gruesas, solo en el tercio de abajo
            cuts.addRect(QRectF(c.x() - r, c.y() + r * (0.36 + 0.16 * k), 2 * r, r * (0.025 + 0.017 * k)))
        q.setClipPath(disc.subtracted(cuts))
        q.drawPixmap(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
        warm = QLinearGradient(0, c.y() - r, 0, c.y() + r)
        warm.setColorAt(0.45, _c(t2, 0))
        warm.setColorAt(1, _c(t1, 170))
        q.fillRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), warm)
        q.end()
        st["sun_key"], st["sun"] = key, sun
    vistas.blit(p, st["sun"], avail / 2, 0.22 * h, 1 + 0.025 * s.beat, s.level)
    p.setOpacity(1.0)


def _waves(p, s, t1, t2, w, h, avail, light):
    """Modo sin letra: ondas sobre la rejilla que siguen la música."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setOpacity(s.level)
    n = 24 if light else 36
    levels = s.levels(n // 2)
    floor = chrome.FLOOR * h
    p.setBrush(Qt.NoBrush)
    for k in range(2 if light else 3):  # ondas de la rejilla, graves en el centro; más altas cuanto más cerca
        base = floor + (0.1 + 0.11 * k) * h
        pts = [QPointF(avail * i / n, base - (0.025 + 0.032 * k) * h * levels[min(n // 2 - 1, abs(i - n // 2))]
                       * (1 + math.sin(1.9 * i - 5 * s.pos + 2 * k)))
               for i in range(n + 1)]
        p.setPen(QPen(_c(t2 if k % 2 else t1, 205), (0.003 + 0.001 * k) * h, Qt.SolidLine, Qt.RoundCap,
                      Qt.RoundJoin))
        for a, b in zip(pts, pts[1:]):  # tramo a tramo: una polilínea ancha se rasteriza mucho más lenta
            p.drawLine(a, b)
    p.restore()


def paint(win, p, now, w, h):
    out = _paint(win, p, now, w, h)
    st = vistas.state(win, "chrome")
    _layers(*st["layer_args"], False)  # capas secundarias con lo que sobre del presupuesto
    return out


def _paint(win, p, now, w, h):
    st = vistas.state(win, "chrome")
    st["baked"] = 0
    light = win.quality.light
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    if st.get("pal") != (pal, tuple(win.rgb)):
        st["pal"] = (pal, tuple(win.rgb))
        t1 = chrome.tint(tuple(win.rgb))
        t2 = chrome.tint(color.duet(list(pal), NIGHT))
        if effects.circ(_hue(t1), _hue(t2)) < 0.04:  # segunda voz igual a la primera: gira 150°
            t2 = chrome.tint(_rotate(t1, 150))
        st["tints"] = (t1, t2)
    t1, t2 = st["tints"]
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    st["layer_args"] = (win, st, w, h, avail, t1, t2, dpr, light)
    _layers(*st["layer_args"], True)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    last = st.get("grid_pos")
    dpos = pos - last if last is not None else 0.0
    st["grid_pos"] = pos
    if 0 < dpos < 0.1:  # la rejilla avanza con la canción (pausa: quieta; salto: no salta)
        st["grid_phase"] = st.get("grid_phase", 0.0) + dpos * chrome.grid_speed(A.energy, A.chorus, A.outro)
    dage = now - win.drop_t
    sig = (st.get("arc_drop") or (0, 1.0))[1]
    if light:
        cam = (0.0, 0.0)
    else:
        dx, dy, _ = arc.camera(pos, A.lift, A.beat, A.drop)
        cam = (dx * w, dy * w)
    mx, my = _margins(w, h)
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(FAR * cam[0] - mx, FAR * cam[1] - my), st["L_far"])
    _spots(p, st, now, pos, w, h, avail, A, MID * cam[0], light, dage, sig)
    floor = chrome.FLOOR * h
    message = color.legible(t1, NIGHT)
    if vistas.status(win, p, message):
        _floor(p, st, pos, w, h, A, t1, FAR * cam[0], NEAR * cam[0], light)
        return _darken(p, w, h, A, dage)
    idx, times, ends = _filtered(win, st)
    old, new = arc.pair(times, ends, pos) if times else (-1, -1)
    if new < 0:
        _floor(p, st, pos, w, h, A, t1, FAR * cam[0], NEAR * cam[0], light)
        _darken(p, w, h, A, dage)
        return win._message(p, "♪", rgb=message)
    tints = (t1, t2)
    L = _line(win, st, idx[new], ends[new], w, h, tints, dpr)
    Lo = _line(win, st, idx[old], ends[old], w, h, tints, dpr) if old >= 0 else None
    if Lo is not None:
        a_old, a_new = arc.crossfade(pos, ends[old], times[new])
        t_in = arc.cross_start(ends[old], times[new]) + 0.1
    else:
        a_old, a_new, t_in = 0.0, 1.0, times[new] - 0.25
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new, t_in = 0.0, a_new * sf, -1e9
    if new == len(times) - 1:  # última línea: se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    s = vistas.solo(win, now)
    if s:  # el título encoge hacia el suelo (mismo apoyo y reflejo) y deja el sol libre
        _sun_art(p, s, st, t1, t2, w, h, avail)
        p.save()
        p.translate(avail / 2, chrome.FLOOR * h)
        k = 1 - s.level * (1 - 0.68 * min(1.0, avail / (1.1 * h)))  # en vertical, más
        p.scale(k, k)
        p.translate(-avail / 2, -chrome.FLOOR * h)
    veil = st.get("L_veil")
    if veil is not None:
        top = min(L["top"], Lo["top"]) if Lo is not None and a_old > 0.01 else L["top"]
        p.setOpacity(1.0)
        p.drawPixmap(QRectF(0.02 * avail, top - 0.12 * h, 0.96 * avail, floor - top + 0.2 * h), veil,
                     QRectF(veil.rect()))
    if not light:
        gain = 1 + 1.5 * chrome.mirror(dage) * sig
        if Lo is not None and a_old > 0.01:
            _reflect(st, p, Lo, pos, a_old, -1e9, dpr, floor, gain)
        if a_new > 0.01:
            _reflect(st, p, L, pos, a_new, t_in, dpr, floor, gain)
    if s:  # el suelo, sin escalar
        world = p.transform()
        p.restore()
        p.save()
    _floor(p, st, pos, w, h, A, t1, FAR * cam[0], NEAR * cam[0], light)
    _darken(p, w, h, A, dage)
    if s:
        _waves(p, s, t1, t2, w, h, avail, light)
        p.setTransform(world)
    glow = chrome.mirror(dage) * sig
    if glow > 0.01 and st.get("L_streak") is not None:  # firma: el suelo de espejo se enciende bajo la línea
        streak = st["L_streak"]
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity(min(1.0, 0.7 * glow))
        p.drawPixmap(QRectF(L["left"] - 0.1 * avail, floor - 0.03 * h, L["right"] - L["left"] + 0.2 * avail,
                            0.12 * h), streak, QRectF(streak.rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if Lo is not None and a_old > 0.01:
        _old_line(st, p, Lo, pos, a_old, dpr, st.get("L_streak"))
    if a_new > 0.01:
        _new_line(win, st, p, L, pos, a_new, t_in, dpr, dage, sig)
        _signature_star(p, st, L, dage, sig, h)
    if s:
        p.restore()
    _motes(p, st, pos, w, h, avail, FRONT * cam[0], light, A.lift)
    p.setOpacity(1.0)
    for Lp in (L,) + ((_line(win, st, idx[new + 1], ends[new + 1], w, h, tints, dpr),)
                      if new + 1 < len(idx) and pos > times[new + 1] - 1.0 else ()):
        _prebake(win, st, Lp, dpr)  # la actual (si faltaba algo) y la siguiente desde 1 s antes


def _darken(p, w, h, A, dage):
    """Final (+30 % de oscuridad) y recogida del drop (−15 % de luz), sobre la escena y bajo la letra."""
    d = 0.3 * A.outro + chrome.gather(dage)
    if d > 0.004:
        p.setOpacity(min(1.0, d))
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0))
    p.setOpacity(1.0)


def _hue(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0]


def _rotate(rgb, deg):
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    r, g, b = colorsys.hls_to_rgb((h + deg / 360) % 1.0, l, s)
    return round(r * 255), round(g * 255), round(b * 255)

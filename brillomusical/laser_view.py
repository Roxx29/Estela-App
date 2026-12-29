"""Láser (pintura): espectáculo láser. Sala con truss, pantallas y humo; dos proyectores al pie lanzan haces
(6 en la estrofa, 12 en el estribillo) y el drop abre el «Abanico Jarre» de 16 haces.

La palabra que suena se traza con un contorno de luz y se rellena; pendientes con relleno al 40 % y contorno al
60 %; cantadas en el color del láser apagado. Cambio de línea (cruce común de arc): la vieja se aplasta en una
raya de láser y la raya se abre en dos y descubre la nueva.
Capas: sala (×0,3) → humo y cabezas móviles (×0,6) → haces y público (×1) → manos (×1,3) → velo → letra (quieta).
Sin tirones: la sala y los sprites de haz en el primer fotograma; el resto de capas, una por fotograma
(WARM); palabras, como mucho BAKES por fotograma, con la línea siguiente prehorneada desde 1 s antes.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from . import arc, color, cubes, kinetic, laser, lyrics, vinyl, vistas

WHITE = (255, 255, 255)
NIGHT = laser.NIGHT
BAKES = 1  # horneados por adelantado (palabra, resplandor o contorno) como mucho por fotograma (~3-4 ms cada uno)
M = 0.05  # margen de la sala para la deriva de la cámara
WARM = ("smoke", "crowd", "hands", "leds", "glow", "scrim", "ray")  # capas horneadas una por fotograma
CACHE = 120  # tope de las cachés de palabras


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, math.ceil(w * dpr)), max(1, math.ceil(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _put(cache, key, value):
    """Guarda en una caché con tope: al pasarse sale la más antigua (nunca clear entero: daría tirones)."""
    if len(cache) >= CACHE:
        cache.pop(next(iter(cache)))
    cache[key] = value
    return value


# --- escena ---

def _glow(size, rgb, core=0.18):
    """Punto de luz blanco con halo del color, 1:1 (se estira al pintarlo)."""
    pm, q = _pixmap(size, size, 1.0)
    g = QRadialGradient(size / 2, size / 2, size / 2)
    g.setColorAt(0, _c(WHITE))
    g.setColorAt(core, _c(rgb, 200))
    g.setColorAt(0.45, _c(rgb, 60))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, size, size), g)
    q.end()
    return pm


def _beam(rgb, h):
    """Sprite de un haz (vertical, el origen abajo): núcleo blanco de 1 px, 2 px del color y halo horneado;
    se apaga a lo largo. Ancho ya el de pantalla: solo se estira a lo largo."""
    wid = max(12, round(0.026 * h)) | 1
    pm, q = _pixmap(wid, 512, 1.0)
    g = QLinearGradient(0, 0, wid, 0)
    mid, px = 0.5, 1 / wid
    for at, al in ((0, 0), (mid - 6 * px, 26), (mid - 2.5 * px, 110), (mid - 1.5 * px, 255)):
        g.setColorAt(at, _c(rgb, al))
        g.setColorAt(1 - at, _c(rgb, al))
    g.setColorAt(mid - 0.5 * px, _c(color.mix(rgb, WHITE, 0.75)))
    g.setColorAt(mid + 0.5 * px, _c(color.mix(rgb, WHITE, 0.75)))
    q.fillRect(QRectF(0, 0, wid, 512), g)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    v = QLinearGradient(0, 512, 0, 0)
    for at, al in ((0, 255), (0.08, 235), (0.4, 120), (0.75, 40), (1, 0)):
        v.setColorAt(at, _c(WHITE, al))
    q.fillRect(QRectF(0, 0, wid, 512), v)
    q.end()
    return pm


def _hall(w, h, avail, c1, dpr):
    """Sala (lejos, con margen): pared con la luz del escenario, truss con focos y pantallas LED apagadas."""
    W, H = w * (1 + 2 * M), h * (1 + 2 * M)
    pm, q = _pixmap(W, H, dpr)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, _c((1, 1, 3)))
    g.setColorAt(0.55, _c(laser.surface(c1, 0.07)))
    g.setColorAt(1, _c(laser.surface(c1, 0.20)))
    q.fillRect(QRectF(0, 0, W, H), g)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    cx = (M * w + avail / 2)
    r = QRadialGradient(cx, H, 0.75 * H)  # resplandor del escenario detrás del público
    r.setColorAt(0, _c(c1, 60))
    r.setColorAt(0.5, _c(c1, 18))
    r.setColorAt(1, _c(c1, 0))
    q.fillRect(QRectF(0, 0.2 * H, W, 0.8 * H), r)
    for ex in laser.EMITTERS:  # charco de luz bajo cada proyector
        x = M * w + ex * avail
        r = QRadialGradient(x, H * 0.95, 0.4 * h)
        r.setColorAt(0, _c(c1, 50))
        r.setColorAt(1, _c(c1, 0))
        q.fillRect(QRectF(x - 0.4 * h, H * 0.55, 0.8 * h, 0.45 * H), r)
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    ty = 0.07 * H  # truss: dos tubos con celosía en zigzag
    q.setPen(QPen(_c((52, 54, 66)), max(1.5, 0.004 * h)))
    q.drawLine(QPointF(0, ty), QPointF(W, ty))
    q.drawLine(QPointF(0, ty + 0.03 * h), QPointF(W, ty + 0.03 * h))
    step = 0.03 * h
    for k in range(int(W / step) + 1):
        x = k * step
        q.drawLine(QPointF(x, ty if k % 2 else ty + 0.03 * h), QPointF(x + step, ty + 0.03 * h if k % 2 else ty))
    q.setPen(Qt.NoPen)
    for k in range(11):  # focos colgados del truss
        x = (k + 0.5) / 11 * W
        q.setBrush(_c((24, 25, 32)))
        q.drawRoundedRect(QRectF(x - 0.012 * h, ty + 0.03 * h, 0.024 * h, 0.035 * h), 3, 3)
        gl = QRadialGradient(x, ty + 0.068 * h, 0.035 * h)
        gl.setColorAt(0, _c(color.mix(c1, WHITE, 0.4), 150))
        gl.setColorAt(0.3, _c(c1, 60))
        gl.setColorAt(1, _c(c1, 0))
        q.setBrush(gl)
        q.drawEllipse(QPointF(x, ty + 0.068 * h), 0.035 * h, 0.035 * h)
    _screens(q, W, H, h, laser.surface(c1, 0.10), (8, 8, 14))
    q.end()
    return pm


def _screens(q, W, H, h, dot, back):
    """Pantallas LED a los lados: rejilla de puntos (back=None: con el pincel que ya tenga q)."""
    cell = max(5.0, 0.012 * h)
    for side in (0, 1):
        x0, sw, sh = (0.03 if side == 0 else 0.81) * W, 0.16 * W, 0.34 * H
        if back:
            q.setBrush(_c(back))
            q.drawRect(QRectF(x0, 0.2 * H, sw, sh))
            q.setBrush(_c(dot))
        y = 0.2 * H + cell
        while y < 0.2 * H + sh - cell:
            x = x0 + cell
            while x < x0 + sw - cell:
                q.drawRect(QRectF(x, y, cell * 0.5, cell * 0.5))
                x += cell
            y += cell


def _leds(w, h, c1, c2, dpr):
    """Capa del estribillo: las pantallas encendidas con un degradado de los dos láseres (misma caja que la sala)."""
    W, H = w * (1 + 2 * M), h * (1 + 2 * M)
    pm, q = _pixmap(W, H, dpr)
    g = QLinearGradient(0, 0.2 * H, 0, 0.54 * H)
    g.setColorAt(0, _c(c1, 210))
    g.setColorAt(1, _c(c2, 150))
    q.setBrush(g)
    _screens(q, W, H, h, None, None)
    q.end()
    return pm


def _crowd(w, h, c1, dpr, hands):
    """Público en silueta al pie (cerca). hands=True: solo los brazos levantados (se pintan detrás)."""
    W, H = w * (1 + 2 * M), 0.26 * h
    pm, q = _pixmap(W, H, dpr)
    rnd = random.Random(23)
    rim = laser.surface(c1, 0.22)
    rim = color.mix(rim, c1, 0.35)
    x = -0.02 * h
    while x < W:
        r = rnd.uniform(0.022, 0.03) * h
        top = H - rnd.uniform(0.09, 0.14) * h
        if hands:
            if rnd.random() < 0.45:  # un brazo arriba, a veces los dos
                for sx in ((-1, 1) if rnd.random() < 0.3 else (rnd.choice((-1, 1)),)):
                    ax = x + sx * 0.9 * r
                    q.setPen(QPen(_c((5, 5, 9)), 0.45 * r, Qt.SolidLine, Qt.RoundCap))
                    q.drawLine(QPointF(ax, top + 1.6 * r), QPointF(ax + sx * 0.4 * r, top - 1.6 * r))
                    q.setPen(Qt.NoPen)
                    q.setBrush(_c((5, 5, 9)))
                    q.drawEllipse(QPointF(ax + sx * 0.4 * r, top - 1.8 * r), 0.32 * r, 0.32 * r)
        else:
            for col, d in ((rim, -1.4), ((4, 4, 8), 0)):  # contraluz de los láseres y silueta
                q.setBrush(_c(col))
                q.drawEllipse(QPointF(x, top + d), r, 1.15 * r)
                q.drawRoundedRect(QRectF(x - 2.1 * r, top + 0.9 * r + d, 4.2 * r, H), r, r)
        x += rnd.uniform(1.6, 2.6) * r
    q.end()
    return pm


def _smoke(w, h, c1, dpr):
    """Humo entero (se repite sin costura en horizontal); bocanadas achatadas."""
    pm, q = _pixmap(w, h, dpr)
    tint = color.mix(color.mix((80, 84, 100), c1, 0.35), WHITE, 0.08)
    for x, y, r, k in laser.SMOKE:
        r *= h
        for dx in (-w, 0, w):  # copia a los lados: se repite sin costura
            cx = x * w + dx
            if cx + 1.6 * r < 0 or cx - 1.6 * r > w:
                continue
            g = QRadialGradient(0, 0, r)
            g.setColorAt(0, _c(tint, 40 * k))
            g.setColorAt(0.5, _c(tint, 16 * k))
            g.setColorAt(1, _c(tint, 0))
            q.save()
            q.translate(cx, y * h)
            q.scale(1.6, 1)
            q.fillRect(QRectF(-r, -r, 2 * r, 2 * r), g)
            q.restore()
    q.end()
    return pm


def _scrim():
    """Velo detrás del bloque de letra: los haces siguen detrás, pero no compiten con la palabra."""
    pm, q = _pixmap(128, 64, 1.0)
    q.scale(1, 0.5)
    g = QRadialGradient(64, 64, 64)
    g.setColorAt(0, _c((0, 0, 0), 235))
    g.setColorAt(0.45, _c((0, 0, 0), 215))
    g.setColorAt(0.75, _c((0, 0, 0), 110))
    g.setColorAt(1, _c((0, 0, 0), 0))
    q.fillRect(QRectF(0, 0, 128, 128), g)
    q.end()
    return pm


def _ray(rgb):
    """Raya de láser horizontal (cambio de línea)."""
    pm, q = _pixmap(256, 32, 1.0)
    g = QLinearGradient(0, 0, 0, 32)
    g.setColorAt(0, _c(rgb, 0))
    g.setColorAt(0.42, _c(rgb, 140))
    g.setColorAt(0.5, _c(WHITE))
    g.setColorAt(0.58, _c(rgb, 140))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 256, 32), g)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    f = QLinearGradient(0, 0, 256, 0)
    for at, al in ((0, 0), (0.12, 255), (0.88, 255), (1, 0)):
        f.setColorAt(at, _c(WHITE, al))
    q.fillRect(QRectF(0, 0, 256, 32), f)
    q.end()
    return pm


def _warm(st, name, w, h, tones, light, dpr):
    """Hornea la capa `name` (una por fotograma tras la sala)."""
    c1, c2 = tones[0], tones[1]
    if name == "smoke":
        st["smoke"] = _smoke(w, h, c1, dpr)
    elif name == "crowd":
        st["crowd"] = _crowd(w, h, c1, dpr, False)
        if light:  # Ligera: el público quieto, dentro de la sala
            q = QPainter(st["bg"])
            q.drawPixmap(QPointF(0, (1 + M) * h - st["crowd"].height() / dpr), st["crowd"])
            q.end()
    elif name == "hands":
        st["hands"] = None if light else _crowd(w, h, c1, dpr, True)
    elif name == "leds":
        st["leds"] = _leds(w, h, c1, c2, dpr)
    elif name == "glow":
        st["glow"], st["glow2"] = _glow(128, c1), _glow(128, c2)
    elif name == "scrim":
        st["scrim"] = _scrim()
    elif name == "ray":
        st["ray"] = _ray(tones[3])


def _drift(p, pm, off, w, h, alpha):
    """Humo desplazado `off` px, repetido sin costura."""
    if alpha <= 0.01:
        return
    p.setOpacity(min(1.0, alpha))
    k = pm.width() / w
    p.drawPixmap(QRectF(0, 0, w - off, h), pm, QRectF(off * k, 0, (w - off) * k, pm.height()))
    if off > 0:
        p.drawPixmap(QRectF(w - off, 0, off, h), pm, QRectF(0, 0, off * k, pm.height()))


def _beams(p, beams, sprites, L, gain, light):
    """Haces con el sprite horneado, girado desde su origen (luz sumada en Alta)."""
    if not beams:
        return
    p.setCompositionMode(QPainter.CompositionMode_SourceOver if light else QPainter.CompositionMode_Plus)
    p.setRenderHint(QPainter.Antialiasing, False)  # el borde del sprite ya es transparente: suavizarlo cuesta ×4
    for x0, y0, a, b, ci in beams:
        al = b * gain
        if al <= 0.01:
            continue
        pm = sprites[ci]
        p.save()
        p.translate(x0, y0)
        p.rotate(math.degrees(a))
        p.setOpacity(min(1.0, al))
        p.drawPixmap(QRectF(-pm.width() / 2, -L, pm.width(), L), pm, QRectF(pm.rect()))
        p.restore()
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _blit(p, pm, rect, a):
    if pm is None or a <= 0.004:
        return
    p.setOpacity(min(1.0, a))
    p.drawPixmap(rect, pm, QRectF(pm.rect()))


# --- letra ---

def _pad(px):
    """Margen del pixmap de palabra (tildes y halo): ≥ max(6, 0,22·px)."""
    return max(6, math.ceil(0.24 * px) + 3)


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Bahnschrift")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.DemiBold)
        f.setLetterSpacing(QFont.PercentageSpacing, 103)
        st[key] = f
    return f


def _path(st, text, px):
    """Contorno de la palabra (con margen para tildes y halo), su tamaño y el contorno más largo."""
    cache = st.setdefault("paths", {})
    key = (text, round(px))
    out = cache.get(key)
    if out is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        pad = _pad(px)
        path = QPainterPath()
        path.addText(QPointF(pad, pad + fm.ascent()), font, text)
        path = path.simplified()  # sin contornos solapados: el trazo no cruza por dentro de la letra
        longest = max((sum(math.dist((a.x(), a.y()), (b.x(), b.y())) for a, b in zip(poly, list(poly)[1:]))
                       for poly in path.toSubpathPolygons()), default=1.0)
        out = _put(cache, key, (path, fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, longest))
    return out


def _word(st, text, px, kind, tint, light, dpr, force=True):
    """Palabra horneada. kind: ghost (pendiente: relleno 40 % y contorno 60 %) | fill (la que suena: blanca con
    halo del láser) | sung (cantada: el color del láser apagado). None si este fotograma ya horneó BAKES."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint, light, dpr)
    pm = cache.get(key)
    if pm is not None:
        return pm
    if not force and st.get("bakes", 0) >= BAKES:
        return None
    st["bakes"] = st.get("bakes", 0) + 1
    path, w, h, _ = _path(st, text, px)
    pm, q = _pixmap(w, h, dpr)
    if kind == "ghost":
        pale = color.mix(tint, WHITE, 0.7)
        q.fillPath(path, _c(pale, 0.40 * 255))
        q.strokePath(path, QPen(_c(pale, 0.60 * 255), max(1.3, 0.028 * px)))
    elif kind == "sung":
        q.fillPath(path, _c(color.mix(tint, WHITE, 0.30)))
    else:
        if not light:  # halo del láser: la palabra en pequeño y estirada (difumina gratis) más un trazo ancho
            k = 0.16
            small = QPixmap(max(1, math.ceil(w * k)), max(1, math.ceil(h * k)))
            small.fill(Qt.transparent)
            sq = QPainter(small)
            sq.setRenderHint(QPainter.Antialiasing)
            sq.scale(small.width() / w, small.height() / h)
            sq.fillPath(path, _c(tint))
            sq.end()
            q.setRenderHint(QPainter.SmoothPixmapTransform)
            q.setOpacity(0.85)
            q.drawPixmap(QRectF(0, 0, w, h), small, QRectF(small.rect()))
            q.setOpacity(1.0)
            q.strokePath(path, QPen(_c(tint, 110), max(1.5, 0.045 * px)))
        g = QLinearGradient(0, h * 0.3, 0, h * 0.75)
        g.setColorAt(0, _c(WHITE))  # blanca con un toque del color abajo
        g.setColorAt(1, _c(color.mix(tint, WHITE, 0.6)))
        q.fillPath(path, g)
        q.strokePath(path, QPen(_c(WHITE, 210), max(1.0, 0.016 * px)))
    q.end()
    return _put(cache, key, pm)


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
    """Composición de la línea idx, una vez: textos, cajas y tiempos. Parte sin palabra huérfana."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, tones[3], dpr)
    out = cache.get(key)
    if out is not None:
        return out
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times += [end] * (len(words) - len(times))
    avail = w - win.reserved
    maxw = 0.84 * avail
    px = laser.SIZE * h
    scale = [0.72 if b else 1.0 for b in bgs]
    while True:  # 1 o 2 filas; si no caben, la letra baja un 8 %
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.27 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= laser.SIZE_MIN * h:
            break
        px = max(laser.SIZE_MIN * h, px * 0.92)
    fit = [min(1.0, 0.92 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    scale = [s * f for s, f in zip(scale, fit)]
    widths = [x * f for x, f in zip(widths, fit)]
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)
    lh = laser.LEADING * px
    pad = _pad(px)
    boxes = [None] * len(words)
    cy = laser.TEXT_Y * h
    left = avail
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        left = min(left, x)
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = scale[i]
            ww, hh = widths[i] + 2 * pad * s, (fm.height() + 2 * pad) * s
            boxes[i] = (QRectF(x - pad * s, mid - hh / 2, ww, hh), s)
            x += widths[i] + space
    half = (len(rows) * lh) / 2 + 0.1 * px
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = {"words": words, "px": px, "boxes": boxes, "times": times, "ends": ends, "start": start,
           "tint": tones[4] if agent == "v2" else tones[3], "cy": cy, "half": half,
           "left": max(0.0, left - 0.3 * px), "right": min(avail, avail - left + 0.3 * px)}
    if len(cache) >= 6:
        cache.pop(next(iter(cache)))
    cache[key] = out
    return out


def _scaled(r, s):
    """El rectángulo r escalado s alrededor de su centro."""
    if s == 1:
        return r
    return QRectF(r.center().x() - r.width() * s / 2, r.center().y() - r.height() * s / 2, r.width() * s,
                  r.height() * s)


def _old_line(st, p, L, sy, a, light, dpr):
    """La línea vieja se aplasta hacia la raya (toda a la vez)."""
    cy = L["cy"]
    for text, box in zip(L["words"], L["boxes"]):
        if box is None:
            continue
        r = box[0]
        pm = st["pms"].get((text, round(L["px"]), "sung", L["tint"], light, dpr))  # nunca un horneado nuevo aquí
        if pm is None:
            pm = st["pms"].get((text, round(L["px"]), "ghost", L["tint"], light, dpr))
        _blit(p, pm, QRectF(r.x(), cy + (r.y() - cy) * sy, r.width(), r.height() * sy), a)


def _rays(st, p, L, width, alpha, split):
    """Raya de láser horizontal; split > 0 la parte en dos que se separan (arriba y abajo del bloque)."""
    pm = st.get("ray")
    if pm is None or alpha <= 0.01 or width <= 0:
        return
    mid = (L["left"] + L["right"]) / 2
    half = (L["right"] - L["left"]) / 2 * width + 20
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for dy in ((0.0,) if split <= 0 else (-split, split)):
        _blit(p, pm, QRectF(mid - half, L["cy"] + dy * 1.3 * L["half"] - 9, 2 * half, 18), alpha)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _new_line(win, st, p, pos, L, la, t_in, light, dpr):
    """Línea que suena: entrada escalonada desde la raya, anticipación, trazado, relleno y enfriado."""
    bright = color.mix(L["tint"], WHITE, 0.55)
    n = len(L["words"])
    cy = L["cy"]
    for i, box in enumerate(L["boxes"]):
        if box is None or i >= len(L["times"]):
            continue
        r, s = box
        text = L["words"][i]
        e = laser.enter(pos, t_in, i, n)
        a = la * e
        if a <= 0.004:
            continue
        if e < 1:  # nace de la raya: se separa del centro del bloque
            r = QRectF(r.x(), r.y() + (cy - r.center().y()) * 0.5 * (1 - e), r.width(), r.height())
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        sc, stroke, fill, cool = laser.word(tw, dur, light)
        rs = _scaled(r, sc)
        if fill < 1:  # pendiente; si aún entra casi transparente y no está horneada, espera a otro fotograma
            ghost = _word(st, text, L["px"], "ghost", L["tint"], light, dpr, force=tw >= 0 or e > 0.5)
            _blit(p, ghost, rs, a * (1 - fill))
        if tw < 0:
            continue
        if 0 < stroke and fill < 1 and not light:  # el láser dibuja cada trazo de la letra
            path, _, _, longest = _path(st, text, L["px"])
            p.save()
            p.setOpacity(a)
            p.translate(rs.x(), rs.y())
            p.scale(s * sc, s * sc)
            p.setRenderHint(QPainter.Antialiasing)
            pen = QPen(_c(bright), max(1.2, 0.03 * L["px"]), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            if stroke < 1:
                pen.setDashPattern([max(0.01, stroke * longest * 1.02 / pen.widthF()), 4000 / pen.widthF()])
            p.strokePath(path, pen)
            p.restore()
        if fill > 0 and cool < 1:
            pm = _word(st, text, L["px"], "fill", L["tint"], light, dpr)
            if win.bloom_k:  # resplandor común de la app (0 en Ligera)
                win.finish.draw_bloom(p, pm, rs, L["tint"], 0.45 * a * fill * (1 - cool) * win.bloom_k, 1.0)
            _blit(p, pm, rs, a * fill * (1 - cool))
        if cool > 0:
            _blit(p, _word(st, text, L["px"], "sung", L["tint"], light, dpr), rs, a * fill * cool * laser.SUNG)


def _prewarm(win, st, L, kinds, light, dpr):
    """Hornea lo que falte de la línea L con lo que sobre del presupuesto (BAKES por fotograma)."""
    for text in L["words"]:
        for kind in kinds:
            pm = _word(st, text, L["px"], kind, L["tint"], light, dpr, force=False)
            if pm is None:
                return False
            if kind == "fill" and win.bloom_k:  # el resplandor común también se hornea la primera vez
                bk = ("bloom", pm.cacheKey())
                if bk not in st.setdefault("blooms", {}):
                    if st["bakes"] >= BAKES:
                        return False
                    st["bakes"] += 1
                    win.finish.bloom(pm, L["tint"])
                    _put(st["blooms"], bk, True)
        if not light and (text, round(L["px"])) not in st.get("paths", {}):
            if st["bakes"] >= BAKES:
                return False
            st["bakes"] += 1
            _path(st, text, L["px"])
    return True


# --- fotograma ---

def _screen(p, st, s, tones, w, h, avail, light):
    """Modo sin letra: la carátula en una pantalla LED colgada del truss y torres de LED a los lados."""
    side = round(min(0.3 * h, 0.3 * avail))
    pm = s.cover(side)
    d = side * (1 + 0.02 * s.beat)
    cx, cy = avail / 2, 0.22 * h
    box = QRectF(cx - d / 2, cy - d / 2, d, d)
    p.save()
    p.setOpacity(s.level)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for x in (box.left() + 0.12 * d, box.right() - 0.12 * d):
        p.fillRect(QRectF(x - 1.5, 0, 3, box.top()), _c((70, 74, 90)))
    m = 0.04 * d
    p.fillRect(box.adjusted(-m, -m, m, m), _c((6, 6, 9)))
    p.drawPixmap(box, pm, QRectF(pm.rect()))
    if st.get("mask_px") is None:  # rejilla de puntos LED, horneada una vez
        cell = max(4, round(h / 140))
        tile = QPixmap(cell, cell)
        tile.fill(_c((0, 0, 0), 150))
        q = QPainter(tile)
        q.setRenderHint(QPainter.Antialiasing)
        q.setCompositionMode(QPainter.CompositionMode_Clear)
        q.setPen(Qt.NoPen)
        q.setBrush(Qt.black)
        q.drawEllipse(QRectF(0.3, 0.3, cell - 0.6, cell - 0.6))
        q.end()
        st["mask_px"] = tile
    p.drawTiledPixmap(box, st["mask_px"])
    n = 4 if light else 7  # columnas por lado; graves junto a la pantalla
    rows, bw = 14, min(0.028 * h, 0.3 * (avail - d) / n / 1.5)
    base, seg = box.bottom() + m, (d + 2 * m) / rows
    for i, v in enumerate(s.levels(n)):
        lit = round(v * rows)
        for sign in (-1, 1):
            x = cx + sign * (d / 2 + m + 0.03 * h + (i + 0.5) * bw * 1.5) - bw / 2
            for j in range(rows):
                rgb = tones[0] if j < rows * 0.65 else tones[1]
                p.fillRect(QRectF(x, base - (j + 1) * seg, bw, seg * 0.7), _c(rgb, 255 if j < lit else 40))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "laser")
    st["bakes"] = 0
    fresh = _frame(win, st, p, now, w, h)
    if not fresh and st["warm"]:  # una capa por fotograma; si este ya horneó, espera (como mucho 3 fotogramas)
        st["wait"] = st.get("wait", 0) + 1
        if not st["bakes"] or st["wait"] > 3:
            st["wait"] = 0
            _warm(st, st["warm"].pop(0), w, h, st["tones"], win.quality.light, win.devicePixelRatioF())


def _frame(win, st, p, now, w, h):
    """Pinta el fotograma; True si ha horneado la sala (primer fotograma)."""
    light = win.quality.light
    pal = tuple(tuple(c) for c in ((win.snap or {}).get("palette") or ()))
    tkey = (tuple(win.rgb), pal)
    if st.get("tkey") != tkey:
        st["tkey"], st["tones"] = tkey, laser.tones(tuple(win.rgb), pal)
    tones = st["tones"]
    c1, c2 = tones[0], tones[1]
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, c1, c2, tones[3], win.reserved, dpr, light)
    fresh = st.get("bg_key") != key
    if fresh:  # primer fotograma: la sala y los haces; el resto de capas, una por fotograma
        st["bg_key"] = key
        st["bg"] = _hall(w, h, avail, c1, dpr)
        st["beam"] = (_beam(c1, h), _beam(c2, h))
        for name in WARM:
            st[name] = None
        st["warm"] = list(WARM)
    p.setOpacity(1.0)
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    drop_age, beat_age = now - win.drop_t, now - win.beat_t

    # sala (×0,3) y pantallas del estribillo
    if light:
        dx = dy = 0.0
        rect = QRectF(-M * w, -M * h, w * (1 + 2 * M), h * (1 + 2 * M))
    else:
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        dx, dy = dx * max(w, h), dy * max(w, h)
        z = min(1.04, zoom)
        bw, bh = w * (1 + 2 * M) * z, h * (1 + 2 * M) * z
        rect = QRectF(w / 2 - bw / 2 + 0.3 * dx, h / 2 - bh / 2 + 0.3 * dy, bw, bh)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.drawPixmap(rect, st["bg"], QRectF(st["bg"].rect()))
    live = 1 - a.outro
    leds = max(a.chorus, 0.8 * a.drop) * live
    _blit(p, st.get("leds"), rect, leds)

    # humo (×0,6): más espeso con la fuerza de la canción
    smoke = st.get("smoke")
    if smoke is not None:
        thick = min(1.0, 0.6 + 0.5 * a.lift) * (1 - 0.6 * a.outro)
        if not light:
            p.save()
            p.translate(0.6 * dx, 0.6 * dy)
        for layer in range(1 if light else 2):
            _drift(p, smoke, round(laser.smoke(pos, layer, w)) % max(1, w), w, h, thick * (1.0 if layer == 0 else 0.6))
        if not light:
            p.restore()
    p.setOpacity(1.0)

    # letra de esta posición (hace falta para apuntar el abanico)
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
    Ln = _line(win, st, idx[new], ends[new], w, h, tones, dpr) if new >= 0 else None

    glow = st.get("glow")
    if glow is not None and not light:  # cabezas móviles: círculos de luz en el humo
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for k, (hx, hy) in enumerate(laser.heads(pos)):
            r = 0.14 * h
            _blit(p, glow if k == 0 else st["glow2"], QRectF(hx * avail - r + 0.6 * dx, hy * h - r + 0.6 * dy, 2 * r, 2 * r),
                  (0.14 + 0.24 * a.lift) * live)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)

    # estribillo: lámina de láser horizontal por encima de la letra
    sheet = a.chorus * live
    if sheet > 0.01:
        y = laser.sheet_y(pos) * h
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        lg = QLinearGradient(0, 0, avail, 0)
        for at, al in ((0, 0), (0.15, 110), (0.85, 110), (1, 0)):
            lg.setColorAt(at, _c(c2, al * sheet))
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, y - 0.014 * h, avail, 0.028 * h), lg)
        p.fillRect(QRectF(0, y - 1, avail, 2), _c(color.mix(c2, WHITE, 0.6), 220 * sheet))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)

    # haces (×1): 6 → 12 con el estribillo, golpe de 4°, abanico del drop
    m = laser.SIDE_LIGHT if light else laser.SIDE
    gather = laser.jarre(drop_age)[0]
    side = laser.side_beams(pos, avail, h, m, laser.lit_count(m, a.lift, a.chorus, a.outro),
                            laser.kick(beat_age, win.beat_t), gather, a.outro, 1 + 1.2 * a.lift)
    side = [(x0 + dx, y0 + dy, ang, b * (1 - gather), e) for x0, y0, ang, b, e in side]
    if Ln is not None:  # el abanico converge por encima de la palabra que suena (o del centro de la línea)
        act = next((i for i in range(len(Ln["times"]) - 1, -1, -1) if Ln["times"][i] <= pos), 0)
        box = Ln["boxes"][act] if act < len(Ln["boxes"]) else None
        px_, py_ = (box[0].center().x() if box else avail / 2), Ln["cy"] - Ln["half"] - 0.12 * h
    else:
        px_, py_ = avail / 2, 0.2 * h
    fanb = laser.fan(drop_age, avail, h, laser.FAN_LIGHT if light else laser.FAN, px_, max(0.08 * h, py_))
    L = 1.15 * math.hypot(w, h)
    gain = (0.85 + 0.15 * a.lift) * (1 + 0.3 * a.beat)
    _beams(p, side + fanb, st["beam"], L, gain, light)
    p.setOpacity(1.0)
    if glow is not None:
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for e, ex in enumerate(laser.EMITTERS):  # bocas de los proyectores
            _blit(p, glow if e == 0 else st["glow2"], QRectF(ex * avail - 0.06 * h + dx, laser.FLOOR * h - 0.05 * h + dy,
                                                             0.12 * h, 0.1 * h), 0.75 + 0.25 * a.beat)
        cg = laser.glow_at(drop_age)
        if cg > 0.01:  # el humo se ilumina donde convergen los haces
            r = (0.16 + 0.1 * cg) * h
            _blit(p, glow, QRectF(px_ - r, max(0.08 * h, py_) - r, 2 * r, 2 * r), cg)
        if fanb and laser.jarre(drop_age)[3] < 0.5:  # origen del abanico
            r = 0.12 * h
            _blit(p, glow, QRectF(avail / 2 - r, laser.FLOOR * h - r, 2 * r, 2 * r), laser.jarre(drop_age)[4])
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)

    # público (×1) y manos (×1,3): más brazos arriba con la fuerza
    if not light and st.get("crowd") is not None:
        ch = st["crowd"].height() / dpr
        base = h - ch + 0.01 * h + dy - 0.004 * h * a.beat
        if st.get("hands") is not None:
            p.drawPixmap(QPointF(-M * w + 1.3 * dx, base + 0.3 * dy + (1 - a.lift) * 0.07 * h), st["hands"])
        p.drawPixmap(QPointF(-M * w + dx, base), st["crowd"])
    f = laser.flash(drop_age)
    if f:  # impacto del drop: pantalla completa, ≤ 0,18 y ≤ 2 fotogramas
        p.fillRect(QRectF(0, 0, w, h), _c(tones[2], 255 * f))
    if a.outro > 0.01:  # final: la sala se apaga
        p.fillRect(QRectF(0, 0, w, h), _c((0, 0, 0), 77 * a.outro))
    p.setOpacity(1.0)

    if vistas.status(win, p, tones[3]):
        return fresh
    if new < 0:
        win._message(p, "♪", rgb=tones[3])
        return fresh
    if fresh and not st.get("pms"):  # primer fotograma de la canción: la letra llega en el siguiente
        return fresh
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    s = vistas.solo(win, now)
    if s:  # el título baja bajo la pantalla
        _screen(p, st, s, tones, w, h, avail, light)
        p.save()
        p.translate(0, s.level * (0.6 - laser.TEXT_Y) * h)
    Lo = _line(win, st, idx[old], ends[old], w, h, tones, dpr) if old >= 0 and a_old > 0.004 else None
    ref = Ln
    _blit(p, st.get("scrim"), QRectF(ref["left"] - 0.12 * avail, ref["cy"] - ref["half"] * 2.1,
                                     ref["right"] - ref["left"] + 0.24 * avail, ref["half"] * 4.2),
          1.0 if old >= 0 else a_new)
    has_old = old >= 0 and sf >= 1
    if Lo is not None:
        sy, rw, ra = laser.squash(a_old)
        _old_line(st, p, Lo, sy, a_old * laser.SUNG, light, dpr)
        if a_new <= 0:
            _rays(st, p, Lo, rw, ra, 0.0)
    if has_old and 0 < a_new < 1:  # la raya se abre en dos y descubre la nueva
        _rays(st, p, Ln, 1.0, 1 - a_new, a_new)
    if a_new > 0.004:
        clip = has_old and a_new < 1
        if clip:
            p.save()
            p.setClipRect(QRectF(0, Ln["cy"] - 1.3 * Ln["half"] * a_new - 4, w, 2.6 * Ln["half"] * a_new + 8))
        _new_line(win, st, p, pos, Ln, a_new, t_in, light, dpr)
        if clip:
            p.restore()
    if s:
        p.restore()
    p.setOpacity(1.0)
    if _prewarm(win, st, Ln, ("ghost", "fill", "sung"), light, dpr) and new + 1 < len(idx) \
            and pos > times[new + 1] - 1.0:
        _prewarm(win, st, _line(win, st, idx[new + 1], ends[new + 1], w, h, tones, dpr), ("ghost", "fill", "sung"),
                 light, dpr)
    return fresh

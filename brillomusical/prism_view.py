"""Prisma (pintura): estudio de grafito, haz blanco, prisma de cristal y espectro; la letra encima, en blanco.

Escena en capas con paralaje (arc.camera): lejos el estudio con un segundo prisma, la mesa y el reflejo del
espectro; en medio el haz, el prisma y el espectro (dibujado en vivo: estrecho en la estrofa, abierto con rebote
en el estribillo, se apaga en el final); cerca motas que se encienden al cruzar el espectro.
Letra: la que suena en blanco limpio (copias RGB solo 0,15 s al activarse); las cantadas toman el color de su
banda; cruce de líneas común de arc (nunca dos legibles ni la vieja descompuesta en colores).
Drop «Abanico espectral»: el espectro se cierra a una raya blanca, se abre a 3× y rebota con muelle.
Ligera: sin cámara, sin motas ni bloom, sin antialiasing; misma letra y mismo abanico.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import arc, color, cubes, kinetic, lyrics, prism, vinyl, vistas
from .effects import out_quint

WHITE = (255, 255, 255)
BG = (18, 18, 22)  # #121216
CHANNELS = {"r": (255, 40, 70), "g": (40, 255, 110), "b": (70, 100, 255)}
PMS_MAX, LINES_MAX, WARM = 160, 6, 3  # topes de caché y pixmaps horneados por fotograma


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _poly(pts):
    return QPolygonF([QPointF(*pt) for pt in pts])


# --- escena: capas horneadas con margen (la cámara las desplaza sin destapar los bordes) ---

M = 0.04  # margen de cada capa móvil por lado (·lado)


def _layer(w, h, dpr):
    mx, my = M * w, M * h
    pm, q = _pixmap(w + 2 * mx, h + 2 * my, dpr)
    q.translate(mx, my)
    return pm, q


def _far(w, h, avail, spec, dpr):
    """Lejos: pared de grafito con foco cenital, paneles, mesa con canto, reflejo del espectro y segundo prisma."""
    pm, q = _layer(w, h, dpr)
    r = QRectF(-M * w, -M * h, w * (1 + 2 * M), h * (1 + 2 * M))
    q.fillRect(r, _c(BG))
    g = QRadialGradient(avail * 0.30, h * 0.05, 0.95 * w)  # foco del estudio arriba a la izquierda
    g.setColorAt(0, _c((44, 44, 54)))
    g.setColorAt(0.45, _c((24, 24, 30)))
    g.setColorAt(1, _c((7, 7, 9)))
    q.fillRect(r, g)
    for i in range(1, 9):  # paneles de la pared: juntas casi invisibles
        x = i * w / 9
        q.fillRect(QRectF(x, -M * h, 1.0, 0.84 * h + M * h), _c(WHITE, 5))
        q.fillRect(QRectF(x + 1, -M * h, 1.0, 0.84 * h + M * h), _c((0, 0, 0), 22))
    for i in range(70):  # polvo lejano, fijo
        x, y = ((i * 0.618034) % 1.0) * w, ((i * 0.381966 + 0.11) % 1.0) * h
        q.setBrush(_c(WHITE, 10 + 18 * ((i * 0.7548) % 1.0)))
        q.drawEllipse(QPointF(x, y), 1.1, 1.1)
    table = QLinearGradient(0, 0.84 * h, 0, h * (1 + M))  # mesa: canto con brillo y fondo que se apaga
    table.setColorAt(0, _c((58, 58, 68)))
    table.setColorAt(0.015, _c((26, 26, 32)))
    table.setColorAt(1, _c((8, 8, 10)))
    q.fillRect(QRectF(-M * w, 0.84 * h, w * (1 + 2 * M), h * (0.16 + M)), table)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    y0, x0 = 0.875 * h, 0.45 * avail  # el espectro cae sobre la mesa: reflejo largo y tenue
    for k in range(len(spec)):
        d = 0.006 * h
        lg = QLinearGradient(QPointF(x0, 0), QPointF(w * 1.05, 0))
        lg.setColorAt(0, _c(spec[k], 0))
        lg.setColorAt(0.6, _c(spec[k], 40))
        lg.setColorAt(1, _c(spec[k], 16))
        q.setBrush(lg)
        q.drawPolygon(_poly(((x0, y0), (w * 1.05, y0 + k * d + 0.01 * h),
                             (w * 1.05, y0 + (k + 1) * d + 0.01 * h), (x0, y0 + 0.002 * h))))
    cx, cy, side = 0.84 * avail, 0.13 * h, 0.075 * h  # segundo prisma lejano con su refracción
    hh = side * math.sqrt(3) / 2
    tri = ((cx, cy - 2 * hh / 3), (cx - side / 2, cy + hh / 3), (cx + side / 2, cy + hh / 3))
    for k in range(len(spec)):
        f0, f1 = k / len(spec), (k + 1) / len(spec)
        lg = QLinearGradient(QPointF(cx, cy), QPointF(w, cy))
        lg.setColorAt(0, _c(spec[k], 34))
        lg.setColorAt(1, _c(spec[k], 4))
        q.setBrush(lg)
        q.drawPolygon(_poly(((cx + side * 0.3, cy - 0.01 * h), (cx + side * 0.3, cy + 0.01 * h),
                             (w * 1.05, cy + (0.04 + 0.08 * f1) * h), (w * 1.05, cy + (0.04 + 0.08 * f0) * h))))
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    q.setBrush(_c(WHITE, 10))
    q.setPen(QPen(_c(WHITE, 60), 1.0))
    q.drawPolygon(_poly(tri))
    q.end()
    return pm


def _mirror(w, h, avail, spec, dpr):
    """Estribillo: el espectro rebota en el borde derecho y vuelve arriba (se suma con Plus)."""
    pm, q = _layer(w, h, dpr)
    for k, band in enumerate(prism.mirror(avail, w, h)):
        lg = QLinearGradient(QPointF(*band[0]), QPointF(*band[3]))
        lg.setColorAt(0, _c(spec[k], 70))
        lg.setColorAt(0.35, _c(spec[k], 33))
        lg.setColorAt(1, _c(spec[k], 8))
        q.setBrush(lg)
        q.drawPolygon(_poly(band))
    q.end()
    return pm


def _beam(w, h, avail, spec, dpr):
    """Medio: haz blanco con halo, dispersión dentro del cristal, prisma con caras, aristas y destellos."""
    pm, q = _layer(w, h, dpr)
    (top, left, right), source, hit, (a, b) = prism.geometry(avail, h)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    source = (source[0] - M * w, source[1] + M * w * (source[1] - hit[1]) / max(1.0, hit[0] - source[0]))
    for half, alpha in ((0.030, 18), (0.016, 30), (0.007, 70), (0.0025, 210)):  # haz blanco con su halo
        d = half * h
        bg = QLinearGradient(QPointF(*source), QPointF(*hit))
        bg.setColorAt(0, _c(WHITE, alpha * 0.4))
        bg.setColorAt(1, _c(WHITE, alpha))
        q.setBrush(bg)
        q.drawPolygon(_poly(((source[0], source[1] - d * 1.6), hit, (source[0], source[1] + d * 1.6))))
    n = len(spec)
    for k in range(n):  # dentro del cristal la luz ya se abre en bandas
        f0, f1 = k / n, (k + 1) / n
        p0, p1 = prism._lerp(a, b, f0), prism._lerp(a, b, f1)
        lg = QLinearGradient(QPointF(*hit), QPointF(*p0))
        lg.setColorAt(0, _c(WHITE, 60))
        lg.setColorAt(1, _c(spec[k], 120))
        q.setBrush(lg)
        q.drawPolygon(_poly((hit, p0, p1)))
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    c = ((top[0] + left[0] + right[0]) / 3, (top[1] + left[1] + right[1]) / 3)
    for (p, r_), alpha in (((top, left), 30), ((left, right), 10), ((right, top), 18)):  # tres caras de cristal
        q.setBrush(_c(WHITE, alpha))
        q.drawPolygon(_poly((c, p, r_)))
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(_c(WHITE, 190), max(1.2, 0.0024 * h), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.drawPolyline(_poly((right, top, left)))  # aristas iluminadas
    q.setPen(QPen(_c(WHITE, 90), max(1.0, 0.0018 * h)))
    q.drawLine(QPointF(*left), QPointF(*right))
    q.setPen(QPen(_c(WHITE, 40), 1.0))
    q.drawPolygon(_poly([(c[0] + (x - c[0]) * 0.86, c[1] + (y - c[1]) * 0.86) for x, y in (top, left, right)]))
    q.setPen(Qt.NoPen)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    for (x, y), rad, alpha in ((hit, 0.03 * h, 200), (top, 0.018 * h, 150), (prism._lerp(a, b, 0.5), 0.02 * h, 120)):
        g = QRadialGradient(x, y, rad)  # destellos: entrada del haz, vértice y salida
        g.setColorAt(0, _c(WHITE, alpha))
        g.setColorAt(1, _c(WHITE, 0))
        q.setBrush(g)
        q.drawEllipse(QPointF(x, y), rad, rad)
    q.end()
    return pm


def _veil(w, h, dpr):
    """Velo fijo detrás de la letra: el espectro y las motas se apagan ahí."""
    pm, q = _pixmap(w, h, dpr)
    shade = QLinearGradient(0, 0, 0, h)
    y = prism.TEXT_Y
    for at, alpha in ((y - 0.24, 0), (y - 0.13, 175), (y + 0.13, 175), (y + 0.24, 0)):
        shade.setColorAt(max(0.0, min(1.0, at)), _c(BG, alpha))
    q.fillRect(QRectF(0, 0, w, h), shade)
    q.end()
    return pm


def _sprite(rgb, dpr, core=0.6):
    pm, q = _pixmap(16, 16, dpr)
    g = QRadialGradient(8, 8, 8)
    g.setColorAt(0, _c(color.mix(rgb, WHITE, core), 255))
    g.setColorAt(0.3, _c(rgb, 110))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 16, 16), g)
    q.end()
    return pm


def _glow(r, rgb, dpr):
    pm, q = _pixmap(2 * r, 2 * r, dpr)
    g = QRadialGradient(r, r, r)
    g.setColorAt(0, _c(WHITE, 180))
    g.setColorAt(0.25, _c(rgb, 100))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 2 * r, 2 * r), g)
    q.end()
    return pm


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Bahnschrift")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.DemiBold)
        st[key] = f
    return f


def _pads(px):
    """Margen lateral y vertical del pixmap: las tildes de las mayúsculas nunca se cortan."""
    return round(0.12 * px) + 2, max(6, math.ceil(0.34 * px)) + 2


def word_pm(st, text, px, kind, dpr, tint=WHITE):
    """Palabra horneada. kind: w (blanca o teñida con tint) | s (cantada en tint) | r | g | b (copias de color)."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint if kind in "ws" else None, dpr)
    pm = cache.get(key)
    if pm is not None:
        return pm
    font = _font(st, px)
    fm = QFontMetricsF(font)
    sx, sy = _pads(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * sx, fm.height() + 2 * sy, dpr)
    path = QPainterPath()
    path.addText(QPointF(sx, sy + fm.ascent()), font, text)
    q.fillPath(path, _c(tint if kind in "ws" else CHANNELS[kind]))
    q.end()
    if len(cache) >= PMS_MAX:  # la más antigua fuera (nunca clear entero: tirones al cambiar de línea)
        cache.pop(next(iter(cache)))
    cache[key] = pm
    return pm


def sung_tint(spec, i, n):
    """Color de la palabra i de n ya cantada: su banda del espectro aclarada (la luz ya pasó por el prisma)."""
    return color.mix(spec[round(i / max(1, n - 1) * (len(spec) - 1))], WHITE, 0.5)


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


def _line(win, st, idx, end, w, h, tints, spec, dpr):
    """Composición de la línea idx, una vez: palabras, cajas, tiempos y tintes."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, tints, spec[0], dpr)
    out = cache.get(key)
    if out is not None:
        return out
    if len(cache) >= LINES_MAX:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times += [end] * (len(words) - len(times))
    avail = w - win.reserved
    maxw = 0.84 * avail
    px = prism.SIZE * h
    while True:  # 1 o 2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        scale = [0.72 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.30 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= prism.SIZE_MIN * h:
            break
        px = max(prism.SIZE_MIN * h, px * 0.92)
    fit = [min(1.0, 0.9 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    scale = [s * f for s, f in zip(scale, fit)]
    widths = [x * f for x, f in zip(widths, fit)]
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)
    sx, sy = _pads(px)
    lh = prism.LH * px
    boxes = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = prism.TEXT_Y * h + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = scale[i]
            hh = (fm.height() + 2 * sy) * s
            boxes[i] = QRectF(x - sx * s, mid - hh / 2, widths[i] + 2 * sx * s, hh)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    v2 = bool(model and model.get("agent") == "v2")
    n = len(words)
    out = cache[key] = {"words": words, "px": px, "boxes": boxes, "times": times, "ends": ends, "bgs": bgs,
                        "tint": tints[1] if v2 else tints[0], "sung": [sung_tint(spec, i, n) for i in range(n)],
                        "start": win.lines[idx][0]}
    return out


def _blit(p, pm, r, a):
    if a <= 0.004:
        return
    p.setOpacity(min(1.0, a))
    p.drawPixmap(r, pm, QRectF(pm.rect()))


def _scaled(box, s, dy):
    dw, dh = box.width() * (s - 1) / 2, box.height() * (s - 1) / 2
    return box.adjusted(-dw, -dh + dy, dw, dh + dy)


def _draw_line(win, p, st, pos, L, accent, light, dpr, alpha, age=None, leave=0.0):
    """Una línea. age: segundos desde que empezó a entrar (None = ya entró). leave 0..1: la vieja sube al irse."""
    px, n = L["px"], len(L["words"])
    live = []
    for i, box in enumerate(L["boxes"]):
        if box is None or i >= len(L["times"]):
            continue
        text, tw, dur = L["words"][i], pos - L["times"][i], L["ends"][i] - L["times"][i]
        a, dy = alpha * (0.8 if L["bgs"][i] else 1.0), -prism.LEAVE_DY * px * out_quint(leave)
        if age is not None:
            k, rise = prism.enter(age, i, n)
            a, dy = a * k, dy + rise * px
        if a <= 0.004:
            continue
        wa, sa, s = prism.word(tw, dur)
        r = _scaled(box, s, dy)
        if 0 <= tw < dur and leave == 0:
            live.append((text, r, tw, a))
            continue
        _blit(p, word_pm(st, text, px, "s", dpr, L["sung"][i]), r, sa * a)
        _blit(p, word_pm(st, text, px, "w", dpr, L["tint"]), r, wa * a)
    for text, r, tw, a in live:  # la que suena: blanca y nítida; tres colores solo al activarse
        white = word_pm(st, text, px, "w", dpr, L["tint"])
        if not light:
            p.setOpacity(1.0)
            win.finish.draw_bloom(p, white, r, accent, 0.5 * min(1.0, tw / 0.1 + 0.3) * a, 1.05)
        f = prism.split(tw)
        if f > 0:
            d = prism.SPLIT * px * f
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            for kind, dx in (("r", -d), ("g", 0.0), ("b", d)):
                _blit(p, word_pm(st, text, px, kind, dpr), r.translated(dx, 0), 0.8 * f * a)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        _blit(p, white, r, a)


def _warm(st, L, dpr, light, budget):
    """Hornea por adelantado unos pocos pixmaps de la línea L (sin pasarse del presupuesto del fotograma)."""
    cache = st.setdefault("pms", {})
    for i, text in enumerate(L["words"]):
        for kind, tint in (("w", L["tint"]), ("s", L["sung"][i]), ("r", None), ("g", None), ("b", None)):
            if budget <= 0:
                return 0
            if (text, round(L["px"]), kind, tint, dpr) not in cache:
                word_pm(st, text, L["px"], kind, dpr, tint or WHITE)
                budget -= 1
    return budget


def _bake(st, w, h, avail, spec, acc, dpr):
    """Capas de la escena: las básicas en el primer fotograma; el rebote del estribillo, en el siguiente."""
    key = (w, h, avail, spec[0], dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["far"] = _far(w, h, avail, spec, dpr)
        st["beam"] = _beam(w, h, avail, spec, dpr)
        st["veil"] = _veil(w, h, dpr)
        st["glow"] = _glow(prism.PRISM_SIDE * h, acc, dpr)
        st["motes"] = [_sprite(c, dpr) for c in spec] + [_sprite((170, 170, 180), dpr)]
        st["mirror"] = None
        return True
    if st["mirror"] is None:
        st["mirror"] = _mirror(w, h, avail, spec, dpr)
    return False


def _put(p, pm, w, h, ox, oy, a=1.0, zoom=1.0):
    vistas.blit(p, pm, w / 2 + ox, h / 2 + oy, zoom, a)


def _fan(p, spec, avail, w, h, s, a, glare):
    """Espectro en vivo con apertura s (sumando luz); glare 0..1 lo cubre de blanco (la raya del drop)."""
    if a > 0.004:
        p0, _, r0, _ = prism.edges(avail, w, h, s)
        dim = 1 / math.sqrt(max(1.0, s))  # abierto reparte la misma luz
        for k, band in enumerate(prism.fan(avail, w, h, s=s)):
            lg = QLinearGradient(QPointF(*p0), QPointF(*r0))
            lg.setColorAt(0, _c(spec[k], 150 * a * dim))
            lg.setColorAt(0.35, _c(spec[k], 70 * a * dim))
            lg.setColorAt(1, _c(spec[k], 18 * a * dim))
            p.setBrush(lg)
            p.drawPolygon(_poly(band))
    if glare > 0.004:
        p0, p1, r0, r1 = prism.edges(avail, w, h, s)
        lg = QLinearGradient(QPointF(*p0), QPointF(*r0))
        lg.setColorAt(0, _c(WHITE, 170 * glare))
        lg.setColorAt(1, _c(WHITE, 40 * glare))
        p.setBrush(lg)
        p.drawPolygon(_poly((p0, p1, r1, r0)))
    p.setBrush(Qt.NoBrush)


def _motes(p, st, pos, w, h, avail, ox, oy, lift, s, bow, outro):
    """Motas cercanas: grises en el aire, del color de la banda al cruzar el espectro; en el drop, arcoíris."""
    n = round(prism.MOTES * (0.4 + 0.6 * lift) * (1 - 0.7 * outro))
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for i, (x, y, z) in enumerate(prism.motes(pos, n)):
        x, y = x * w + ox, y * h + oy
        k = prism.band_at(x, y, avail, w, h, s)
        if k is None and abs(y / h - prism.TEXT_Y) < 0.2:
            continue  # nada brillante detrás de la letra
        on = 1.0 if k is not None else bow
        if k is None:
            k = i % prism.BANDS
        r = (1.5 + 2.5 * z) * (1 + 0.6 * on)
        p.setOpacity(0.25 + 0.65 * on)
        p.drawPixmap(QRectF(x - r, y - r, 2 * r, 2 * r), st["motes"][k if on > 0.05 else -1], QRectF(0, 0, 16, 16))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)


def _pane(p, s, spec, w, h, avail, light):
    """Modo sin letra: la carátula en una lámina de cristal donde cae el espectro, que se abre con la energía."""
    side = round(min(0.3 * h, 0.3 * avail))
    pm = s.cover(side)
    d = side * (1 + 0.02 * s.beat)
    cx, cy = 0.78 * avail, 0.27 * h
    box = QRectF(cx - d / 2, cy - d / 2, d, d)
    m = 0.06 * d
    pane = box.adjusted(-m, -m, m, m)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.fillRect(pane, QColor(255, 255, 255, 34))
    p.drawPixmap(box, pm, QRectF(pm.rect()))
    n = len(spec)
    spread = d * (0.35 + 0.65 * s.energy)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for i, rgb in enumerate(spec):  # las bandas caen sobre el cristal, desde el lado del prisma
        y = cy + (i - n / 2) * spread / n
        g = QLinearGradient(pane.left(), 0, pane.right(), 0)
        g.setColorAt(0, _c(rgb, 110))
        g.setColorAt(1, _c(rgb, 0))
        p.fillRect(QRectF(pane.left(), y, pane.width(), spread / n), g)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setPen(QPen(QColor(255, 255, 255, 170), max(1.0, 0.002 * h)))
    p.setBrush(Qt.NoBrush)
    p.drawRect(pane)
    bars = n if light else 2 * n
    step = pane.width() / bars
    base = pane.bottom() + 0.11 * h
    for i, v in enumerate(s.levels(bars)):  # el espectro como barras bajo la lámina
        p.fillRect(QRectF(pane.left() + i * step, base - (0.006 + 0.085 * v) * h, 0.65 * step,
                          (0.006 + 0.085 * v) * h), _c(spec[i * n // bars], 235))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "prism")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    rgb = tuple(win.rgb)
    if st.get("rgb") != rgb:
        st["rgb"] = rgb
        st["spec"] = prism.spectrum(rgb)
        st["accent"] = prism.accent(rgb)
        st["tints"] = (WHITE, color.mix(color.duet([rgb], BG), WHITE, 0.35))
    spec, acc, tints = st["spec"], st["accent"], st["tints"]
    if _bake(st, w, h, avail, spec, acc, dpr):
        return _put(p, st["far"], w, h, 0, 0)  # el primer fotograma solo hornea la escena
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    drop_age = now - win.drop_t
    strength = st["arc_drop"][1]
    fade = 1 - 0.85 * A.outro  # final: el espectro se apaga y queda el haz blanco
    gap = 0.7 if win.in_gap() else 1.0  # instrumental: la escena sigue, algo más baja
    breath = 0.92 + 0.08 * math.sin(pos * 1.3)
    s = prism.opening(drop_age, prism.base_open(A.chorus), strength) * (1 + 0.10 * A.beat)  # golpe: +10 % de ancho
    glare = prism.white(drop_age) * strength
    if light:
        cx = cy = 0.0
        zoom = 1.0
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        cx, cy = dx * w, dy * w
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing, not light)
    _put(p, st["far"], w, h, 0.25 * cx, 0.25 * cy, 1.0, min(1.04, zoom))
    mx, my = 0.5 * cx, 0.5 * cy
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.save()
    p.translate(mx, my)
    p.setPen(Qt.NoPen)
    p.setOpacity(1.0)
    _fan(p, spec, avail, w, h, s, (0.6 + 0.4 * A.lift) * fade * gap * breath, glare)
    p.restore()
    if A.chorus > 0.01 and st["mirror"] is not None:
        _put(p, st["mirror"], w, h, mx, my, A.chorus * fade)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    _put(p, st["beam"], w, h, mx, my, 1.0)
    (top, left, right), _, _, _ = prism.geometry(avail, h)
    pcx, pcy = (left[0] + right[0]) / 2 + mx, (top[1] + 2 * left[1]) / 3 + my
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    if glare > 0.01:  # el haz blanco se intensifica
        _put(p, st["beam"], w, h, mx, my, 0.8 * glare)
    r = prism.PRISM_SIDE * h
    _blit(p, st["glow"], QRectF(pcx - r, pcy - r, 2 * r, 2 * r),
          (0.18 + 0.35 * A.lift * fade) * breath + 0.12 * A.beat + 0.5 * glare)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if not light:
        _motes(p, st, pos, w, h, avail, cx, cy, A.lift, s, prism.rainbow(drop_age) * strength, A.outro)
    p.setOpacity(min(1.0, 0.85 + 0.15 * A.lift))
    p.drawPixmap(0, 0, st["veil"])
    p.setOpacity(1.0)
    if vistas.status(win, p, color.legible(acc, BG)):
        return
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    if new < 0:
        return win._message(p, "♪", rgb=color.legible(acc, BG))
    s = vistas.solo(win, now)
    if s:  # el título baja un poco, bajo las barras
        _pane(p, s, spec, w, h, avail, light)
        p.save()
        k = 1 - s.level * (1 - min(1.0, avail / (1.1 * h)))  # en vertical, además encoge
        p.translate(avail / 2, (prism.TEXT_Y + s.level * ((prism.TEXT_Y + 0.07) - prism.TEXT_Y)) * h)
        p.scale(k, k)
        p.translate(-avail / 2, -prism.TEXT_Y * h)
    if old >= 0 and a_old > 0.004:
        Lo = _line(win, st, idx[old], ends[old], w, h, tints, spec, dpr)
        _draw_line(win, p, st, pos, Lo, acc, light, dpr, a_old, None, 1 - math.sqrt(a_old))
    Ln = _line(win, st, idx[new], ends[new], w, h, tints, spec, dpr)
    if a_new > 0.004:
        _draw_line(win, p, st, pos, Ln, acc, light, dpr, a_new, pos - t_in)
    if s:
        p.restore()
    p.setOpacity(1.0)
    budget = _warm(st, Ln, dpr, light, WARM)
    if budget and new + 1 < len(idx) and pos > times[new + 1] - 1.0:
        _warm(st, _line(win, st, idx[new + 1], ends[new + 1], w, h, tints, spec, dpr), dpr, light, budget)

"""Vinilo: pintura. Tocadiscos a la derecha sobre madera; a la izquierda, la palabra que suena grande y en cursiva,
debajo la línea entera pequeña (la activa subrayada) y la siguiente al 30 %. Al cantarse, cada palabra vuela al surco.

Capas (paralaje con arc.camera): madera ×0,28 → disco, etiqueta, letras del surco, reflejo, lámpara y brazo ×0,55
(con zoom) → polvo en la luz ×1,3 → letra quieta. Ligera: madera y disco en una sola imagen, sin cámara.
Truco de coste: los surcos son concéntricos, así que el disco entero es estático y va horneado; solo giran la
etiqueta (pixmap pequeño) y las letras del surco.
"""
import bisect
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QConicalGradient, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient, QTransform)

from . import arc, color, kinetic, lyrics, vinyl, vistas
from .effects import clamp, out_quint, smooth, stagger

KEY = "vinyl"
CREAM = (240, 232, 218)
WOOD = (24, 16, 11)  # nogal muy oscuro: el color de la carátula solo lo matiza (≤ 7 %)
NIGHT = (8, 7, 9)
BIG, SMALL, ARC = 0.11, 0.042, 0.026  # tamaños de letra (·alto): palabra que suena, línea, letras del surco
CAP_HIGH, CAP_LIGHT = 60, 30  # letras visibles en el surco
ARC_ALPHA = 0.4  # las del surco son decoración (giran y a ratos van del revés): el foco es la palabra recta
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma
SPARKS_HIGH, SPARKS_LIGHT = 24, 8
DUST_MAX = 26
NEAR, MID, FAR = 1.3, 0.55, 0.28  # paralaje por capa


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _geo(win, w, h):
    """Centro y radio del disco, pivote del brazo y columna de texto (respetando la franja reservada)."""
    avail = w - win.reserved
    R = 0.33 * h
    cx, cy = 0.69 * avail, 0.46 * h
    px, py = min(cx + 1.06 * R, avail - 0.035 * w), cy - 0.78 * R
    x0 = 0.08 * w
    return {"cx": cx, "cy": cy, "R": R, "piv": (px, py), "x0": x0, "maxw": max(0.12 * w, cx - R - 0.04 * w - x0)}


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _font(st, px, italic=False, caps=False):
    key = ("f", round(px), italic, caps)
    f = st.get(key)
    if f is None:
        for fam in ("Georgia", "Sitka Text", "Cambria", None):
            f = QFont(fam) if fam else QFont()
            if fam is None or QFontInfo(f).family().startswith(fam.split()[0]):
                break
        f.setPixelSize(max(8, round(px)))
        f.setItalic(italic)
        if caps:  # letras sueltas en arco: sin hinting (avances enteros = huecos desiguales)
            f.setHintingPreference(QFont.PreferNoHinting)
        st[key] = f
    return f


def _cache(st, name, cap=120):
    """Caché con tope: al pasarse quita la entrada más antigua (nunca clear(): daría tirones)."""
    d = st.setdefault(name, {})
    while len(d) > cap:
        d.pop(next(iter(d)))
    return d


def _pad(px):
    return max(6, math.ceil(0.22 * px))  # tildes de mayúscula (ÁÉÍÓÚÑ) sin cortar


def _text(st, win, text, px, rgb, italic, force=False):
    """Palabra horneada en Georgia con sombra suave; None si este fotograma ya horneó BAKES (salvo force)."""
    pms = _cache(st, "pms")
    key = (text, round(px), rgb, italic)
    pm = pms.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px, italic)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad + 0.2 * px, fm.height() + 2 * pad, win.devicePixelRatioF())
    q.setFont(font)
    base = QPointF(pad, pad + fm.ascent())
    q.setPen(QColor(0, 0, 0, 140))
    q.drawText(base + QPointF(0, max(1.0, px / 26)), text)
    q.setPen(_c(rgb))
    q.drawText(base, text)
    q.end()
    pms[key] = pm
    return pm


def _glyph(st, win, ch, px, rgb):
    """Letra del surco (mayúscula grabada); en caché."""
    gl = _cache(st, "gl", 160)
    key = (ch, round(px), rgb)
    pm = gl.get(key)
    if pm is None:
        font = _font(st, px, caps=True)
        fm = QFontMetricsF(font)
        pad = 3
        pm, q = _pixmap(fm.horizontalAdvance(ch) + 2 * pad, fm.height() + 2 * pad, win.devicePixelRatioF())
        q.setFont(font)
        q.setPen(QColor(0, 0, 0, 150))  # surco: sombra hacia dentro, como letra grabada
        q.drawText(QPointF(pad, pad + fm.ascent() + 1), ch)
        q.setPen(_c(rgb))
        q.drawText(QPointF(pad, pad + fm.ascent()), ch)
        q.end()
        gl[key] = pm
    return pm


# --- capas horneadas ---

def _wedge(cx, cy, peak, mid, rgb, spread=1.0):
    """Reflejo cónico de dos lados (pajarita) en el eje fijo de la luz."""
    g = QConicalGradient(QPointF(cx, cy), -vinyl.LIGHT_DEG)  # Qt mide en sentido antihorario
    c = color.mix((255, 244, 228), rgb, 0.15)
    a, b = 0.03 * spread, 0.09 * spread
    for base in (0.0, 0.5, 1.0):
        for off, al in ((-b, 0), (-a, mid), (0, peak), (a, mid), (b, 0)):
            t = base + off
            if 0 <= t <= 1:
                g.setColorAt(t, QColor(*c, al))
    return g


def _wood(q, x, y, w, h, G, wood, accent):
    """Madera de nogal en tablas horizontales con veta, luz cálida tras el plato y viñeta (en el rectángulo dado)."""
    q.fillRect(QRectF(x, y, w, h), _c(wood))
    rnd = random.Random(11)
    ph = 0.19 * h
    yy, k = y, 0
    while yy < y + h:  # tablas: cada una con su tono y su veta
        tone = color.mix(wood, (0, 0, 0) if k % 2 else (60, 40, 26), 0.10 + 0.08 * rnd.random())
        q.fillRect(QRectF(x, yy, w, ph), _c(tone))
        for _ in range(16):
            gy = yy + rnd.uniform(0.05, 0.95) * ph
            amp, fr, phs = rnd.uniform(1, 4), rnd.uniform(0.004, 0.012), rnd.uniform(0, 6.3)
            path = QPainterPath(QPointF(x, gy))
            for s in range(0, int(w) + 40, 40):
                path.lineTo(x + s, gy + amp * math.sin(fr * s + phs))
            q.strokePath(path, QPen(QColor(0, 0, 0, rnd.randint(14, 34)) if rnd.random() < 0.6
                                    else QColor(255, 220, 180, rnd.randint(4, 10)), rnd.uniform(0.6, 1.4)))
        q.fillRect(QRectF(x, yy + ph - 1.5, w, 1.5), QColor(0, 0, 0, 90))  # junta entre tablas
        yy += ph
        k += 1
    cx, cy, R = G["cx"], G["cy"], G["R"]
    glow = QRadialGradient(QPointF(cx, cy), 1.8 * R)  # luz cálida de la portada tras el plato
    green = 50 <= 360 * color._hue(accent) <= 160  # verde + luz cálida = oliva: ahí la luz tira a frío
    gc, peak = (color.mix(accent, (30, 110, 140), 0.35), 26) if green else (color.mix(accent, (255, 210, 160), 0.35), 60)
    for t, al in ((0, peak), (0.45, 0.43 * peak), (0.75, 0.13 * peak), (1, 0)):
        glow.setColorAt(t, _c(gc, al))
    q.fillRect(QRectF(x, y, w, h), glow)
    side = QLinearGradient(x, 0, x + 0.5 * w, 0)  # la columna de texto, más oscura: el foco es la palabra
    side.setColorAt(0, QColor(0, 0, 0, 120))
    side.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(QRectF(x, y, 0.5 * w, h), side)
    vig = QRadialGradient(QPointF(x + w / 2, y + h / 2), 0.75 * math.hypot(w, h))
    vig.setColorAt(0.45, QColor(0, 0, 0, 0))
    vig.setColorAt(1, QColor(0, 0, 0, 170))
    q.fillRect(QRectF(x, y, w, h), vig)


def _disc(q, cx, cy, R, accent):
    """Sombra, vinilo, reflejo cónico grabado, surcos, separaciones entre pistas y canto (centrado en cx, cy)."""
    sh = QRadialGradient(QPointF(cx + 0.03 * R, cy + 0.06 * R), 1.14 * R)
    sh.setColorAt(0.80, QColor(0, 0, 0, 170))
    sh.setColorAt(1, QColor(0, 0, 0, 0))
    q.setPen(Qt.NoPen)
    q.setBrush(sh)
    q.drawEllipse(QPointF(cx + 0.03 * R, cy + 0.06 * R), 1.14 * R, 1.14 * R)
    base = QRadialGradient(QPointF(cx, cy), R)
    base.setColorAt(0, _c(color.mix(accent, (14, 14, 16), 0.94)))
    base.setColorAt(1, QColor(9, 9, 10))
    q.setBrush(base)
    q.drawEllipse(QPointF(cx, cy), R, R)
    ring = QPainterPath()  # zona grabada (sin etiqueta)
    ring.addEllipse(QPointF(cx, cy), 0.99 * R, 0.99 * R)
    ring.addEllipse(QPointF(cx, cy), (vinyl.LABEL + 0.03) * R, (vinyl.LABEL + 0.03) * R)
    q.setBrush(_wedge(cx, cy, 80, 30, accent))
    q.drawPath(ring)
    q.setBrush(_wedge(cx, cy, 22, 9, accent, 2.6))  # halo ancho del reflejo
    q.drawPath(ring)
    q.setBrush(Qt.NoBrush)
    rnd = random.Random(7)
    gaps = (0.52, 0.68, 0.81)  # separaciones entre pistas: bandas lisas y brillantes
    r = (vinyl.LABEL + 0.035) * R
    while r < 0.985 * R:
        f = r / R
        if any(abs(f - g) < 0.008 for g in gaps):
            r += 1.6
            continue
        if rnd.random() < 0.55:
            q.setPen(QPen(QColor(0, 0, 0, rnd.randint(40, 90)), 0.8))
        else:
            q.setPen(QPen(QColor(255, 255, 255, rnd.randint(5, 15)), 0.7))
        q.drawEllipse(QPointF(cx, cy), r, r)
        r += rnd.uniform(1.2, 2.1)
    for g in gaps:
        q.setPen(QPen(QColor(255, 255, 255, 16), 2.2))
        q.drawEllipse(QPointF(cx, cy), g * R, g * R)
        q.setPen(QPen(QColor(0, 0, 0, 120), 0.8))
        q.drawEllipse(QPointF(cx, cy), g * R + 1.6, g * R + 1.6)
    q.setPen(QPen(QColor(255, 255, 255, 34), 1.4))  # canto del disco
    q.drawEllipse(QPointF(cx, cy), R - 0.7, R - 0.7)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(0, 0, 0, 140))  # hueco de la etiqueta
    q.drawEllipse(QPointF(cx, cy), (vinyl.LABEL + 0.012) * R, (vinyl.LABEL + 0.012) * R)


def _far(w, h, G, wood, accent, dpr):
    """Alta: madera con margen para la cámara (el disco va en su propia capa)."""
    m = math.ceil(0.024 * max(w, h)) + 0.03 * max(w, h)
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    _wood(q, -m, -m, w + 2 * m, h + 2 * m, G, wood, accent)
    q.end()
    return pm


def _disc_pm(G, accent, dpr):
    S = 2.4 * G["R"]
    pm, q = _pixmap(S, S, dpr)
    _disc(q, S / 2, S / 2, G["R"], accent)
    q.end()
    return pm


def _flat(w, h, G, wood, accent, dpr):
    """Ligera: madera y disco en una sola imagen."""
    pm, q = _pixmap(w, h, dpr)
    _wood(q, 0, 0, w, h, G, wood, accent)
    _disc(q, G["cx"], G["cy"], G["R"], accent)
    q.end()
    return pm


def _sheen(G, accent, dpr):
    """Reflejo cónico de encima: brillo suave sobre etiqueta y letras, que no gira con el disco."""
    R = G["R"]
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    q.setBrush(_wedge(R, R, 40, 14, accent, 1.6))
    q.drawEllipse(QPointF(R, R), R - 1, R - 1)
    q.end()
    return pm


def _label(st, win, G, accent):
    """Etiqueta del color de la carátula (acento): papel con anillos, título en arco, «33⅓» y eje metálico."""
    Rl, dpr = vinyl.LABEL * G["R"], win.devicePixelRatioF()
    s = 2 * Rl
    pm, q = _pixmap(s, s, dpr)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    g = QRadialGradient(QPointF(0.75 * Rl, 0.65 * Rl), 1.4 * Rl)
    g.setColorAt(0, _c(color.mix(accent, (255, 255, 255), 0.16)))
    g.setColorAt(1, _c(color.mix(accent, (0, 0, 0), 0.38)))
    q.setBrush(g)
    q.drawEllipse(QPointF(Rl, Rl), Rl, Rl)
    edge = QRadialGradient(QPointF(Rl, Rl), Rl)  # borde algo más oscuro: la etiqueta está pegada, no flota
    edge.setColorAt(0.8, QColor(0, 0, 0, 0))
    edge.setColorAt(1, QColor(0, 0, 0, 90))
    q.setBrush(edge)
    q.drawEllipse(QPointF(Rl, Rl), Rl, Rl)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(QColor(0, 0, 0, 70), 0.18 * Rl))  # banda bajo el título
    q.drawEllipse(QPointF(Rl, Rl), 0.80 * Rl, 0.80 * Rl)
    q.setPen(QPen(QColor(255, 255, 255, 50), 0.8))
    q.drawEllipse(QPointF(Rl, Rl), 0.90 * Rl, 0.90 * Rl)
    q.drawEllipse(QPointF(Rl, Rl), 0.42 * Rl, 0.42 * Rl)
    title = (win.snap or {}).get("title", "") or ""
    tc = color.legible(CREAM, color.mix(accent, (0, 0, 0), 0.5), 4.5)
    if title:
        text = title.upper()[:28]
        font = _font(st, 0.12 * Rl, caps=True)
        fm = QFontMetricsF(font)
        q.setFont(font)
        track = 0.14 * font.pixelSize()
        advs = [fm.horizontalAdvance(c) + track for c in text]
        rr = 0.80 * Rl - 0.5 * (fm.ascent() - fm.descent())
        a = -math.pi / 2 - sum(advs) / rr / 2  # centrado arriba, leyendo en sentido horario
        q.setPen(_c(tc))
        for c, adv in zip(text, advs):
            ang = a + adv / 2 / rr
            q.setTransform(QTransform(-math.sin(ang), math.cos(ang), -math.cos(ang), -math.sin(ang),
                                      Rl + rr * math.cos(ang), Rl + rr * math.sin(ang)))
            q.drawText(QPointF(-(adv - track) / 2, 0), c)
            a += adv / rr
        q.resetTransform()
    q.setFont(_font(st, 0.10 * Rl, italic=True))
    q.setPen(_c(tc, 200))
    q.drawText(QRectF(0, 1.18 * Rl, s, 0.3 * Rl), Qt.AlignHCenter | Qt.AlignTop, "33⅓")
    hole = QRadialGradient(QPointF(Rl, Rl), 0.11 * Rl)  # eje metálico y agujero
    hole.setColorAt(0, QColor(30, 30, 32))
    hole.setColorAt(0.5, QColor(50, 50, 54))
    hole.setColorAt(0.75, QColor(200, 200, 205))
    hole.setColorAt(1, QColor(90, 90, 95))
    q.setPen(Qt.NoPen)
    q.setBrush(hole)
    q.drawEllipse(QPointF(Rl, Rl), 0.11 * Rl, 0.11 * Rl)
    q.end()
    return pm


def _lamp(G, h, warm, second, dpr):
    """Capa del estribillo: flexo arriba, cono de luz al 10 %, charco de luz en el disco y luz de canto (2.º color).

    Devuelve (pixmap, x, y) con el origen de la caja en coordenadas de pantalla."""
    cx, cy, R = G["cx"], G["cy"], G["R"]
    x, y = cx - 1.7 * R, -0.05 * h
    bw, bh = 3.0 * R, cy + 1.2 * R - y
    pm, q = _pixmap(bw, bh, dpr)
    q.translate(-x, -y)
    lx, ly = cx - 0.35 * R, 0.035 * h  # boca del flexo
    pool = (cx - 0.12 * R, cy - 0.08 * R)
    cone = QPolygonF([QPointF(lx - 0.10 * R, ly), QPointF(lx + 0.10 * R, ly),
                      QPointF(pool[0] + 1.05 * R, pool[1] + 0.2 * R), QPointF(pool[0] - 1.05 * R, pool[1] + 0.2 * R)])
    g = QLinearGradient(0, ly, 0, pool[1] + 0.2 * R)
    g.setColorAt(0, _c(warm, 46))
    g.setColorAt(0.6, _c(warm, 22))
    g.setColorAt(1, _c(warm, 0))
    q.setBrush(g)
    q.drawPolygon(cone)
    pg = QRadialGradient(QPointF(*pool), 1.1 * R)
    pg.setColorAt(0, _c(warm, 40))
    pg.setColorAt(0.6, _c(warm, 14))
    pg.setColorAt(1, _c(warm, 0))
    q.setBrush(pg)
    q.drawEllipse(QPointF(*pool), 1.1 * R, 0.85 * R)
    q.setBrush(QColor(14, 12, 12))  # pantalla del flexo (se intuye arriba)
    q.drawPolygon(QPolygonF([QPointF(lx - 0.07 * R, ly - 0.16 * R), QPointF(lx + 0.07 * R, ly - 0.16 * R),
                             QPointF(lx + 0.13 * R, ly), QPointF(lx - 0.13 * R, ly)]))
    q.setPen(QPen(_c(color.mix(warm, (255, 255, 255), 0.5), 230), 2.0))
    q.drawLine(QPointF(lx - 0.12 * R, ly), QPointF(lx + 0.12 * R, ly))
    rim = QConicalGradient(QPointF(cx, cy), 95)  # luz de canto del segundo color, que se apaga en las puntas
    for t, al in ((0.0, 0), (0.08, 120), (0.17, 160), (0.26, 120), (0.31, 0), (1.0, 0)):
        rim.setColorAt(t, _c(second, al))
    q.setPen(QPen(rim, 2.4))
    q.setBrush(Qt.NoBrush)
    q.drawEllipse(QPointF(cx, cy), R - 1.2, R - 1.2)
    q.end()
    return pm, x, y


def _ring_pm(accent, dpr):
    """Anillo de luz del drop (radio 0,97 del pixmap): resplandor del acento y núcleo claro."""
    S = 256
    pm, q = _pixmap(2 * S, 2 * S, 1)
    q.setBrush(Qt.NoBrush)
    for wd, a in ((22, 30), (11, 70)):
        q.setPen(QPen(_c(accent, a), wd))
        q.drawEllipse(QPointF(S, S), 0.93 * S, 0.93 * S)
    q.setPen(QPen(_c(color.mix(accent, (255, 255, 255), 0.6), 235), 3))
    q.drawEllipse(QPointF(S, S), 0.93 * S, 0.93 * S)
    q.end()
    return pm


def _glow(rgb):
    """Punto de luz 64×64 (polvo, chispas, fogonazo)."""
    pm, q = _pixmap(64, 64, 1)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(color.mix(rgb, (255, 255, 255), 0.7)))
    g.setColorAt(0.3, _c(rgb, 110))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 64, 64), g)
    q.end()
    return pm


def _veil(rx, ry, dpr):
    """Sombra suave detrás de la columna de letra."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    q.translate(rx, ry)
    q.scale(1, ry / rx)
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, QColor(0, 0, 0, 150))
    g.setColorAt(0.6, QColor(0, 0, 0, 80))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


def _arm(G, accent, dpr):
    """Brazo estilizado en coordenadas locales: pivote en (0, 0) y aguja en (L, 0). Con su sombra."""
    px, py = G["piv"]
    D = math.hypot(G["cx"] - px, G["cy"] - py)
    L, R = 0.82 * D, G["R"]
    left, hh = 0.24 * R, 0.30 * R
    wpx = L + left + 0.08 * R
    out = []
    for shadow in (False, True):
        pm, q = _pixmap(wpx, hh, dpr)
        q.translate(left, hh / 2)
        metal = QLinearGradient(0, -0.02 * R, 0, 0.02 * R)
        metal.setColorAt(0, QColor(235, 235, 238))
        metal.setColorAt(0.5, QColor(150, 150, 156))
        metal.setColorAt(1, QColor(70, 70, 76))
        q.setBrush(QColor(28, 28, 30))  # contrapeso
        q.drawRoundedRect(QRectF(-0.22 * R, -0.045 * R, 0.12 * R, 0.09 * R), 0.02 * R, 0.02 * R)
        q.setBrush(metal)
        q.drawRoundedRect(QRectF(-0.11 * R, -0.011 * R, 0.86 * L + 0.11 * R, 0.022 * R), 0.01 * R, 0.01 * R)
        q.save()
        q.translate(0.86 * L, 0)
        q.rotate(-18)  # cápsula en ángulo, como un brazo en S simplificado
        q.setBrush(QColor(24, 24, 26))
        hl = (L - 0.86 * L) / math.cos(math.radians(18))
        q.drawRoundedRect(QRectF(-0.01 * R, -0.032 * R, hl + 0.05 * R, 0.064 * R), 0.012 * R, 0.012 * R)
        q.setBrush(_c(accent))  # filo del color de la portada
        q.drawRect(QRectF(0.02 * R, -0.032 * R, hl, 0.008 * R))
        q.restore()
        pv = QRadialGradient(QPointF(-0.02 * R, -0.02 * R), 0.10 * R)  # pivote
        pv.setColorAt(0, QColor(210, 210, 215))
        pv.setColorAt(1, QColor(45, 45, 50))
        q.setBrush(pv)
        q.drawEllipse(QPointF(0, 0), 0.075 * R, 0.075 * R)
        q.setBrush(QColor(20, 20, 22))
        q.drawEllipse(QPointF(0, 0), 0.025 * R, 0.025 * R)
        if shadow:
            q.resetTransform()
            q.setCompositionMode(QPainter.CompositionMode_SourceIn)
            q.fillRect(QRectF(0, 0, wpx, hh), QColor(0, 0, 0, 255))
        q.end()
        out.append(pm)
    return out[0], out[1], left, hh, L, D


def _layers(st, win, w, h, G, accent, second, wood, light):
    """Hornea las capas: las principales en el primer fotograma, las secundarias una por fotograma."""
    dpr = win.devicePixelRatioF()
    title = (win.snap or {}).get("title", "")
    key = (w, h, accent, second, win.reserved, light, dpr, title)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        if light:
            st["flat"] = _flat(w, h, G, wood, accent, dpr)
        else:
            st["far"], st["disc"] = _far(w, h, G, wood, accent, dpr), _disc_pm(G, accent, dpr)
        st["label"] = _label(st, win, G, accent)
        st["arm"] = _arm(G, accent, dpr)
        st["glow"] = _glow(color.mix(accent, (255, 230, 200), 0.4))
        st["veil"] = _veil(0.30 * w, 0.30 * h, dpr)
        st["sheen"] = st["lamp"] = st["ring"] = None
        return
    if st["sheen"] is None:
        st["sheen"] = _sheen(G, accent, dpr)
    elif st["ring"] is None:
        st["ring"] = _ring_pm(accent, dpr)
    elif st["lamp"] is None:
        st["lamp"] = _lamp(G, h, color.mix((255, 232, 200), second, 0.15), second, dpr)
    elif st.get("sleeve") is None or st.get("sleeve_img") != _cover_key(win):
        st["sleeve_img"] = _cover_key(win)
        st["sleeve"] = _sleeve(win, h, accent, dpr)


def _cover_key(win):
    img = getattr(win.cover, "img", None)
    return img.cacheKey() if isinstance(img, QImage) and not img.isNull() else None


SLEEVE, SLEEVE_TILT = 0.40, -7.0  # lado de la funda (·alto) y su giro


def _sleeve(win, h, accent, dpr):
    """Funda del disco apoyada abajo a la izquierda (la carátula de verdad, o cartón del acento) y el disco que
    asoma de ella. Devuelve (disco, funda): el disco se pinta debajo y se desliza fuera con el estribillo."""
    S = SLEEVE * h
    r = 0.47 * S
    rec, q = _pixmap(2 * r, 2 * r, dpr)  # disco que asoma: surcos y etiqueta del acento
    q.setBrush(QColor(10, 10, 11))
    q.drawEllipse(QPointF(r, r), r, r)
    q.setBrush(Qt.NoBrush)
    for k in range(18):
        q.setPen(QPen(QColor(255, 255, 255, 10 + 8 * (k % 3 == 0)), 0.8))
        q.drawEllipse(QPointF(r, r), r * (0.4 + 0.033 * k), r * (0.4 + 0.033 * k))
    q.setPen(Qt.NoPen)
    q.setBrush(_c(color.mix(accent, (0, 0, 0), 0.15)))
    q.drawEllipse(QPointF(r, r), 0.32 * r, 0.32 * r)
    q.setBrush(QColor(20, 20, 22))
    q.drawEllipse(QPointF(r, r), 0.04 * r, 0.04 * r)
    q.end()
    D = S * 1.2  # caja con sitio para el giro
    sl, q = _pixmap(D, D, dpr)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    q.translate(D / 2, D / 2)
    q.rotate(SLEEVE_TILT)
    box = QRectF(-S / 2, -S / 2, S, S)
    q.setBrush(QColor(0, 0, 0, 120))  # sombra sobre la madera
    q.drawRect(box.translated(0.03 * S, 0.04 * S))
    img = getattr(win.cover, "img", None)
    if _cover_key(win) is not None:
        q.drawImage(box, img)
        q.fillRect(box, QColor(0, 0, 0, 105))  # cartón viejo: algo apagada, no compite con la letra
    else:
        g = QLinearGradient(box.topLeft(), box.bottomRight())
        g.setColorAt(0, _c(color.mix(NIGHT, accent, 0.40)))
        g.setColorAt(1, _c(color.mix(NIGHT, accent, 0.15)))
        q.fillRect(box, g)
        q.setPen(QPen(_c(accent, 120), 1.2))
        q.setBrush(Qt.NoBrush)
        for k in range(4):
            q.drawEllipse(QPointF(0, 0), (0.12 + 0.08 * k) * S, (0.12 + 0.08 * k) * S)
        q.setPen(Qt.NoPen)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(QColor(255, 240, 220, 40), 1.0))  # canto gastado
    q.drawRect(box.adjusted(1, 1, -1, -1))
    q.setPen(Qt.NoPen)
    q.fillRect(QRectF(S / 2 - 0.035 * S, -S / 2, 0.035 * S, S), QColor(0, 0, 0, 90))  # boca de la funda
    q.end()
    return rec, sl


# --- letra ---

def _lines(st, win):
    """Líneas con palabras: (inicios, finales, índice en win.lines). Una vez por letra."""
    key = (id(win.lines), len(win.lines))
    F = st.get("F")
    if F is None or F[0] != key:
        js = [j for j, ln in enumerate(win.lines) if lyrics.words(ln[1])]
        times = [win.lines[j][0] for j in js]
        ends = []
        for j in js:
            m = win.model[j] if j < len(win.model) else None
            nxt = win.lines[j + 1][0] if j + 1 < len(win.lines) else win.lines[j][0] + 6
            ends.append(m["end"] if m and m.get("end", 0) > win.lines[j][0] else nxt)
        F = st["F"] = (key, times, ends, js)
    return F[1], F[2], F[3]


def _line(st, win, k, h, R, dur, tones):
    """Datos fijos de la línea con palabras k: tiempos, caídas, filas de la línea pequeña y letras en el disco."""
    lines = _cache(st, "lines", 12)
    d = lines.get(k)
    if d is not None:
        return d
    times_f, ends_f, js = _lines(st, win)
    j = js[k]
    start, text = win.lines[j]
    words = lyrics.words(text)
    nxt = times_f[k + 1] if k + 1 < len(times_f) else start + 6
    times = list(lyrics.word_times(win.lines, j))
    if len(times) != len(words):
        times = [start] * len(words)
    falls = vinyl.fall_times(times, nxt)
    m = win.model[j] if j < len(win.model) else None
    agent = m["agent"] if m else None
    voice = tones[1] if agent == "v2" else color.mix(tones[0], tones[1], 0.5) if agent == "v1000" else tones[0]
    bgs = [x[3] for x in m["words"]] if m and len(m["words"]) == len(words) else [False] * len(words)
    arc_rgb = color.mix((226, 220, 210), voice, 0.28)
    # letras del surco: cada palabra en su vuelta de la espiral, centrada donde aterrizó
    fa = QFontMetricsF(_font(st, ARC * h, caps=True))
    track = 0.14 * _font(st, ARC * h, caps=True).pixelSize()
    advs = [[fa.horizontalAdvance(c) + track for c in wd.upper()] for wd in words]
    halves = [sum(a) / 2 for a in advs]
    radii = [vinyl.spiral(f) * R for f in falls]
    centers = vinyl.word_centers(falls, halves, radii, 0.5 * ARC * h, dur)
    glyphs, owner, angles, rrs = [], [], [], []
    for i, wd in enumerate(words):
        start_deg = centers[i] + math.degrees(halves[i] / radii[i])
        for c, a in zip(wd.upper(), vinyl.arc_layout(advs[i], radii[i], start_deg)):
            if c.strip():
                glyphs.append(c)
                owner.append(i)
                angles.append(a)
                rrs.append(radii[i])
    # línea pequeña: 1 o 2 filas partidas por el 55 % (sin palabra huérfana); si no cabe, letra un 8 % menor
    sp, maxw = SMALL * h, st["maxw"]
    for _ in range(6):
        fm = QFontMetricsF(_font(st, sp))
        widths = [fm.horizontalAdvance(wd) for wd in words]
        rows = vinyl.split_rows(widths, 0.28 * sp, maxw)
        if rows is not None:
            break
        sp *= 0.92
    if rows is None:
        rows = kinetic.wrap(widths, 0.28 * sp, maxw)
    place = [None] * len(words)
    for r, row in enumerate(rows):
        x = 0.0
        for i in row:
            place[i] = (x, r)
            x += widths[i] + 0.28 * sp
    d = {"words": words, "times": times, "falls": falls, "voice": voice, "bgs": bgs, "arc_rgb": arc_rgb,
         "glyphs": glyphs, "owner": owner, "angles": angles, "rrs": rrs, "short": nxt - start < 1.0,
         "mid": centers, "radii": radii, "sp": sp, "widths": widths, "place": place, "rows": len(rows),
         "ascent": fm.ascent(), "start": start}
    lines[k] = d
    return d


def _row(p, st, win, d, pos, x0, y, alpha, dy, t_in, accent):
    """Línea pequeña: pendientes 0,5 (suben antes de sonar), activa entera y subrayada, cantadas 0,38."""
    if alpha <= 0.004:
        return
    sp, n = d["sp"], len(d["words"])
    lh = 1.12 * sp
    pad = _pad(sp)
    for i, wd in enumerate(d["words"]):
        pm = _text(st, win, wd, sp, CREAM, False)
        if pm is None:
            continue
        e = out_quint((pos - t_in - stagger(i, n, 0.24)) / 0.22)  # ola: huecos que se acortan
        tw, tf = pos - d["times"][i], pos - d["falls"][i]
        a = alpha * e * vinyl.row_alpha(tw, tf)
        if a <= 0.004:
            continue
        x, r = d["place"][i]
        top = y + r * lh + dy + 0.3 * sp * (1 - e)
        p.setOpacity(a)
        p.drawPixmap(QPointF(x0 + x - pad, top - pad), pm)
        if 0 <= tw and tf < 0:  # subrayado de la activa: la aguja de la palabra
            prog = clamp(tw / max(0.05, d["falls"][i] - d["times"][i]))
            uy = top + d["ascent"] + 0.2 * sp
            p.setOpacity(0.25 * a)
            p.fillRect(QRectF(x0 + x, uy, d["widths"][i], 1.6), _c(CREAM))
            p.setOpacity(a)
            p.fillRect(QRectF(x0 + x, uy, d["widths"][i] * prog, 1.6), _c(accent))


def _prebake(st, win, d, voice):
    """Con lo que sobre del presupuesto: la línea siguiente (pequeña) y su primera palabra grande."""
    for wd in d["words"]:
        if st.get("baked", 0) >= BAKES:
            return
        _text(st, win, wd, d["sp"], CREAM, False)
    if d["words"]:
        _text(st, win, d["words"][0], BIG * st["h"] * (0.7 if d["bgs"][0] else 1.0), voice, True)


def _round_cover(st, s, side):
    """La carátula recortada en círculo (galleta del disco), en caché."""
    pm = s.cover(side)
    got = st.get("solo_label")
    if got is None or got[0] != pm.cacheKey():
        c, q = _pixmap(side, side, pm.devicePixelRatio())
        path = QPainterPath()
        path.addEllipse(QRectF(0, 0, side, side))
        q.setRenderHint(QPainter.Antialiasing)
        q.setClipPath(path)
        q.drawPixmap(QRectF(0, 0, side, side), pm, QRectF(pm.rect()))
        q.setClipping(False)
        q.setBrush(QColor(20, 20, 22))
        q.setPen(QPen(QColor(200, 200, 205), 0.02 * side))
        q.drawEllipse(QPointF(side / 2, side / 2), 0.04 * side, 0.04 * side)
        q.end()
        got = st["solo_label"] = (pm.cacheKey(), c)
    return got[1]


def _solo_disc(st, p, s, G, accent, light):
    """Sin letra: los surcos se iluminan con la música (graves dentro) y la galleta es la carátula."""
    cx, cy, R = G["cx"], G["cy"], G["R"]
    n = 5 if light else 10
    r0, r1 = vinyl.LABEL * R * 1.18, 0.90 * R
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setBrush(Qt.NoBrush)
    c = color.mix(accent, (255, 235, 215), 0.35)
    for i, lv in enumerate(s.levels(n)):
        rr = r0 + (r1 - r0) * i / (n - 1)
        p.setPen(QPen(_c(c), (0.006 + 0.016 * lv) * R))
        p.setOpacity(s.level * min(1.0, 0.1 + 0.9 * lv * lv))
        p.drawEllipse(QPointF(cx, cy), rr, rr)
    p.restore()


def _solo_sleeve(win, p, s, G, h):
    """La funda sube entera y enseña la carátula a todo color."""
    S = min(0.34 * h, 0.28 * (win.width() - win.reserved))
    pm = s.cover(S)
    k = 1 + 0.02 * s.beat
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.translate(G["x0"] + 0.5 * S, 0.74 * h)
    p.rotate(SLEEVE_TILT * 0.6)
    p.scale(k, k)
    p.setOpacity(s.level)
    p.fillRect(QRectF(-S / 2 + 0.03 * S, -S / 2 + 0.04 * S, S, S), QColor(0, 0, 0, 120))
    p.drawPixmap(QRectF(-S / 2, -S / 2, S, S), pm, QRectF(pm.rect()))
    p.fillRect(QRectF(S / 2 - 0.035 * S, -S / 2, 0.035 * S, S), QColor(0, 0, 0, 90))  # boca de la funda
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, KEY)
    st["baked"] = 0
    light = win.quality.light
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    if st.get("pal") != (pal, tuple(win.rgb)):
        st["pal"] = (pal, tuple(win.rgb))
        accent = vinyl.tone(tuple(win.rgb))
        second = vinyl.tone(color.duet(list(pal), NIGHT))
        green = 50 <= 360 * color._hue(accent) <= 160  # verdes y amarillos sobre madera: menos, o sale oliva
        wood = color.mix(WOOD, accent, 0.04 if green else 0.07)
        st["tones"] = (accent, second, wood, color.mix(wood, (0, 0, 0), 0.55))
    accent, second, wood, veil_rgb = st["tones"]
    G = _geo(win, w, h)
    st["maxw"], st["h"] = G["maxw"], h
    cx, cy, R = G["cx"], G["cy"], G["R"]
    _layers(st, win, w, h, G, accent, second, wood, light)
    snap = win.snap
    pos = win.position() if snap else 0.0
    dur = (snap or {}).get("duration") or 0
    A = arc.read(win, st, now, pos)
    ddt = now - win.drop_t
    col = vinyl.collect(ddt)
    rot = vinyl.rotation(pos, dur, ddt)
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing, not light)
    # --- capas: madera (lejos) y disco (medio, con zoom) ---
    if light:
        p.drawPixmap(0, 0, st["flat"])
        M = QTransform()
        cam = (0.0, 0.0)
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        vistas.blit(p, st["far"], w / 2 + FAR * dx * w, h / 2 + FAR * dy * w, min(1.04, zoom), 1.0)
        zm = 1 + 0.6 * (zoom - 1) - 0.015 * col
        M = QTransform().translate(cx + MID * dx * w, cy + MID * dy * w).scale(zm, zm).translate(-cx, -cy)
        cam = (dx * w, dy * w)
        p.setTransform(M)
        vistas.blit(p, st["disc"], cx, cy)
    so = vistas.solo(win, now)
    if st.get("sleeve") is not None:  # funda abajo a la izquierda (capa media): el disco asoma más en el estribillo
        rec, sl = st["sleeve"]
        S = SLEEVE * h
        fx, fy = G["x0"] + 0.30 * S + MID * cam[0], 0.98 * h + MID * cam[1]
        out = (0.22 + 0.16 * A.chorus - 0.08 * A.outro) * S
        t = math.radians(SLEEVE_TILT)
        p.resetTransform()
        keep = 1.0 - so.level if so else 1.0  # sin letra sube la funda grande (_solo_sleeve)
        vistas.blit(p, rec, fx + out * math.cos(t), fy - 0.03 * S + out * math.sin(t), 1.0, keep)
        vistas.blit(p, sl, fx, fy, 1.0, 0.85 * keep)
    p.setTransform(QTransform().translate(cx, cy).rotate(rot) * M)
    vistas.blit(p, st["label"], 0, 0)
    if so:
        vistas.blit(p, _round_cover(st, so, 2 * vinyl.LABEL * R), 0, 0, 1.0, so.level)
    # --- letras en el surco: de la más nueva a la más vieja, con tope ---
    times_f, ends_f, js = _lines(st, win) if win.lines else ([], [], [])
    tones = (accent, second)
    newest = bisect.bisect_right(times_f, pos) - 1  # las palabras caen al surco después de empezar su línea
    cap = CAP_LIGHT if light else CAP_HIGH
    rank = 0
    px_arc = ARC * h
    for k in range(newest, max(-1, newest - 8), -1):
        if rank >= cap:
            break
        d = _line(st, win, k, h, R, dur, tones)
        for g in range(len(d["glyphs"]) - 1, -1, -1):
            if rank >= cap:
                break
            i = d["owner"][g]
            dt = pos - d["falls"][i]
            if dt < 0:
                continue
            arrive = smooth((vinyl.fall(dt, d["short"]) - 0.55) / 0.45)
            a = ARC_ALPHA * vinyl.letter_alpha(rank, cap) * arrive
            rank += 1
            if a <= 0.01:
                continue
            phi = d["angles"][g] + rot
            if not light:
                a = min(1.0, a * (0.75 + 0.6 * vinyl.glint(phi)))  # brilla al pasar por el reflejo
            pm = _glyph(st, win, d["glyphs"][g], px_arc, d["arc_rgb"])
            r = math.radians(phi)
            s, c = math.sin(r), math.cos(r)
            rr = d["rrs"][g]
            p.setTransform(QTransform(s, -c, c, s, cx + rr * c, cy + rr * s) * M)
            vistas.blit(p, pm, 0, 0, 1.0, a)
    p.setTransform(M)
    if so:
        _solo_disc(st, p, so, G, accent, light)
    # --- drop: anillos de luz que recorren los surcos hacia dentro ---
    if st["ring"] is not None:
        for sc, a in vinyl.rings(ddt):
            vistas.blit(p, st["ring"], cx, cy, sc * 0.97 * R / (0.93 * 256), a)
    # --- estribillo: el flexo se enciende (parpadeo corto al prender); final: se apaga ---
    lamp_on = A.chorus * (1 - A.outro)
    if 0.05 < A.chorus < 0.5:
        lamp_on *= 0.6 + 0.4 * (math.sin(pos * 37) > -0.3)  # el fluorescente duda al encenderse
    if st["lamp"] is not None and lamp_on > 0.01:
        lp, lx, ly = st["lamp"]
        p.setOpacity(lamp_on)
        p.drawPixmap(QPointF(lx, ly), lp)
    # --- reflejo cónico de encima: gira +3° con el golpe; brilla más en el estribillo y tras el drop ---
    if st["sheen"] is not None:
        tail = clamp((ddt - 0.12) / 0.2) * (1 - smooth((ddt - 0.4) / 1.2)) if ddt >= 0 else 0.0
        p.setTransform(QTransform().translate(cx, cy).rotate(vinyl.sheen_turn(A.beat)) * M)
        vistas.blit(p, st["sheen"], 0, 0, 1.0, 0.7 + 0.3 * A.lift + 0.8 * tail)
        if tail > 0.01:  # etiqueta encendida tras la caída de la aguja
            vistas.blit(p, st["glow"], 0, 0, 2.6 * vinyl.LABEL * R / 32, 0.35 * tail)
        p.setTransform(M)
    _draw_arm(p, st, G, pos, dur, ddt, M)
    _sparks(p, st, G, pos, dur, ddt, light, M)
    f = vinyl.flash(ddt)
    if f:
        vistas.blit(p, st["glow"], cx, cy, 2.6 * R / 32, f / 0.16 * 0.9)
    p.resetTransform()
    # --- polvo en la luz (cerca, ×1,3): más en el estribillo, poco en el final ---
    n = round((10 + 16 * A.chorus) * (1 - 0.7 * A.outro) * (0.3 if light else 1.0))
    if n:
        bx, by, bw, bh = cx - 1.3 * R + NEAR * cam[0], 0.05 * h + NEAR * cam[1], 2.2 * R, cy + 0.6 * R
        glow = st["glow"]
        for k in range(min(DUST_MAX, n)):
            x, y, a = vinyl.dust(k, pos, n)
            a *= 0.22 + 0.45 * lamp_on
            if a > 0.01:
                s = (1.5 + 2.5 * ((k * 0.381966) % 1)) / 32
                vistas.blit(p, glow, bx + x * bw, by + y * bh, s, a)
    dim = 0.15 * col + 0.30 * A.outro + 0.12 * (1 - A.lift) * (1 - A.chorus)  # recogida, final y penumbra de estrofa
    if dim > 0.005:
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * min(0.5, dim))))
    p.setOpacity(1.0)
    if vistas.status(win, p, color.legible(accent, veil_rgb)):
        return
    up = 0.0
    if so:
        p.resetTransform()
        _solo_sleeve(win, p, so, G, h)
        p.setTransform(M)
        up = 0.14 * h * so.level
    _lyrics(p, st, win, pos, h, G, accent, veil_rgb, tones, dur, ddt, M, A.lift, up)
    p.resetTransform()
    p.setOpacity(1.0)


def _draw_arm(p, st, G, pos, dur, ddt, M):
    pm, shadow, left, hh, L, D = st["arm"]
    px, py = G["piv"]
    R = G["R"]
    tc = math.degrees(math.atan2(G["cy"] - py, G["cx"] - px))
    rest = vinyl.arm_reach(D, L, 1.16 * R)
    play = vinyl.arm_reach(D, L, vinyl.needle(pos, dur) * R)
    k = vinyl.arm_in(pos, dur)
    kick = vinyl.arm_kick(ddt)
    ang = tc - (rest + (play - rest) * k) - kick
    lift = max(1 - k, 0.25 * max(0.0, kick))
    dpr = pm.devicePixelRatio()
    src = QRectF(pm.rect())
    dst = QRectF(-left, -hh / 2, pm.width() / dpr, pm.height() / dpr)
    so = 0.02 * R + 0.05 * R * lift  # en el aire la sombra se separa
    sc = 1 + 0.03 * lift
    p.setTransform(QTransform().translate(px + so, py + 1.4 * so).rotate(ang).scale(sc, sc) * M)
    p.setOpacity(0.45 - 0.15 * lift)
    p.drawPixmap(dst, shadow, src)
    p.setTransform(QTransform().translate(px, py).rotate(ang).scale(sc, sc) * M)
    p.setOpacity(1.0)
    p.drawPixmap(dst, pm, src)
    st["tip"] = (px + L * math.cos(math.radians(ang)), py + L * math.sin(math.radians(ang)))
    p.setTransform(M)


def _sparks(p, st, G, pos, dur, ddt, light, M):
    """Chispas que saltan de la aguja al caer (drop)."""
    if not 0.12 <= ddt < 1.5 or "tip" not in st:
        return
    tx, ty = st["tip"]
    out = math.atan2(ty - G["cy"], tx - G["cx"])
    R = G["R"]
    for k in range(SPARKS_LIGHT if light else SPARKS_HIGH):
        b = vinyl.burst(k, ddt)
        if b is None:
            continue
        off, dist, a, size = b
        ang = out + off
        vistas.blit(p, st["glow"], tx + dist * R * math.cos(ang), ty + dist * R * math.sin(ang),
                    (3 + 6 * size) / 32, a)


def _lyrics(p, st, win, pos, h, G, accent, veil_rgb, tones, dur, ddt, M, lift, up=0.0):
    """Columna de letra: palabra grande, línea pequeña (cruce común de arc) y siguiente al 30 %; vuelos al surco."""
    times_f, ends_f, js = _lines(st, win)
    x0, maxw, R, cx, cy = G["x0"], G["maxw"], G["R"], G["cx"], G["cy"]
    big = BIG * h
    yb = 0.40 * h - up
    yl = yb + 0.62 * big  # arriba de la línea pequeña
    vistas.blit(p, st["veil"], x0 + 0.5 * maxw, yb + 0.5 * big, 1.0, 0.75 + 0.25 * lift)
    snap = win.snap
    cpx = max(14.0, 0.021 * h)
    cap_pm = _text(st, win, f"{snap['title']}  ·  {snap['artist']}".upper(), cpx, CREAM, False)
    if cap_pm is not None:  # pie de etiqueta, arriba a la izquierda
        p.setOpacity(0.45)
        p.drawPixmap(QPointF(x0 - _pad(cpx), 0.08 * h), cap_pm)
    if not times_f:
        return
    oi, ni = arc.pair(times_f, ends_f, pos)
    sf = arc.seek_fade(st, pos)
    ao, an = 0.0, 0.0
    if ni >= 0:
        if oi >= 0:
            ao, an = arc.crossfade(pos, ends_f[oi], times_f[ni])
        else:
            an = 1.0
        if ni == len(times_f) - 1 and pos > ends_f[ni] + 1.0:  # última línea: se queda y se funde
            an *= 1 - smooth((pos - ends_f[ni] - 1.0) / 1.8)
    if sf < 1:
        ao, an = 0.0, an * sf
    L = {k: _line(st, win, k, h, R, dur, tones) for k in (oi, ni) if k >= 0}
    lh_rows = 0.0
    if oi >= 0:
        d = L[oi]
        _row(p, st, win, d, pos, x0, yl, ao, -0.25 * d["sp"] * (1 - ao), -1e9, accent)
    if ni >= 0:
        d = L[ni]
        t_in = arc.cross_start(ends_f[oi], times_f[ni]) + 0.1 if oi >= 0 else times_f[ni] - 0.05
        _row(p, st, win, d, pos, x0, yl, an, 0.0, t_in, accent)
        lh_rows = d["rows"] * 1.12 * d["sp"]
    # siguiente línea al 30 %: la de después de la nueva (o la primera, antes de empezar)
    nk = ni + 1 if ni >= 0 else 0
    if nk < len(times_f) and times_f[nk] - pos < 8:
        dn = _line(st, win, nk, h, R, dur, tones)
        text = " ".join(dn["words"])
        npx = max(14.0, SMALL * h * 0.9)
        pm = _text(st, win, text, npx, CREAM, True)
        if pm is not None:
            dpr = pm.devicePixelRatio()
            pw, pph = pm.width() / dpr, pm.height() / dpr
            sc = min(1.0, (maxw + 12) / pw)
            yn = yl + max(lh_rows, 1.12 * SMALL * h) + 0.45 * SMALL * h
            p.setOpacity(0.30 * an if ni >= 0 else 0.6)  # antes de la primera línea, más visible
            p.drawPixmap(QRectF(x0 - _pad(npx), yn - _pad(npx) * sc, pw * sc, pph * sc), pm,
                         QRectF(pm.rect()))
    # --- palabra grande: la que suena (de la nueva o, hasta que empiece, la última de la vieja) ---
    cur = None
    for k in (ni, oi):
        if k < 0 or cur is not None:
            continue
        d = L[k]
        for i, t in enumerate(d["times"]):
            if t <= pos < d["falls"][i]:
                cur = (d, i)
    if cur is not None:
        d, i = cur
        bigpx = big * (0.7 if d["bgs"][i] else 1.0)
        voice = color.legible(d["voice"], veil_rgb, 4.5)
        pm = _text(st, win, d["words"][i], bigpx, voice, True, force=True)
        dpr = pm.devicePixelRatio()
        pw, pph = pm.width() / dpr, pm.height() / dpr
        sc0 = min(1.0, (maxw + 2 * _pad(bigpx)) / pw)
        dxe, s, a = vinyl.big_word(pos - d["times"][i], pos - d["falls"][i], d["short"])
        s *= sc0
        sx = vinyl.tape(ddt)
        rect = QRectF(x0 - _pad(bigpx) * s + dxe * bigpx, yb - pph * s / 2, pw * s * sx, pph * s)
        if win.bloom_k:
            win.finish.draw_bloom(p, pm, rect, d["voice"], a * win.bloom_k)
        p.setOpacity(a * sf)
        p.drawPixmap(rect, pm, QRectF(pm.rect()))
        nx = i + 1  # la siguiente palabra grande, ya horneada cuando le toque
        if nx < len(d["words"]):
            _text(st, win, d["words"][nx], big * (0.7 if d["bgs"][nx] else 1.0), voice, True)
    if ni + 1 < len(times_f) and times_f[ni + 1] - pos < 1.0:
        dn = _line(st, win, ni + 1, h, R, dur, tones)
        _prebake(st, win, dn, color.legible(dn["voice"], veil_rgb, 4.5))
    # --- palabras en vuelo: de la columna al surco de las 9 en punto, en arco, tumbándose al surco ---
    rot = vinyl.rotation(pos, dur, ddt)
    for k in (oi, ni):
        if k < 0:
            continue
        d = L[k]
        gone = 1.0  # cambio de línea: lo que aún vuela de una línea anterior se apaga en 150 ms
        if k + 1 < len(times_f) and pos >= times_f[k + 1]:
            gone = 1 - smooth((pos - times_f[k + 1]) / 0.15)
        if gone <= 0.004:
            continue
        for i, wd in enumerate(d["words"]):
            dt = pos - d["falls"][i]
            if dt < 0:
                continue
            t = vinyl.fall(dt, d["short"])
            if t >= 1:
                continue
            bigpx = big * (0.7 if d["bgs"][i] else 1.0)
            voice = color.legible(d["voice"], veil_rgb, 4.5)
            pm = _text(st, win, wd, bigpx, voice, True)
            if pm is None:
                continue
            dpr = pm.devicePixelRatio()
            pw, pph = pm.width() / dpr, pm.height() / dpr
            sc0 = min(1.0, (maxw + 2 * _pad(bigpx)) / pw) * 0.97
            phi = d["mid"][i] + rot
            rr = d["radii"][i]
            end = M.map(QPointF(cx + rr * math.cos(math.radians(phi)), cy + rr * math.sin(math.radians(phi))))
            sx, sy = x0 - _pad(bigpx) * sc0 - 0.05 * bigpx + pw * sc0 / 2, yb
            ax = 1 - (1 - t) ** 3  # sale rápido: deja libre la casilla de la palabra nueva
            x = sx + (end.x() - sx) * ax
            y = sy + (end.y() - sy) * t - 0.07 * h * math.sin(math.pi * t)  # arco: sube y cae al surco
            target = (phi - 90.0 + 180.0) % 360.0 - 180.0
            ang = target * smooth(t) ** 2
            s = sc0 + (0.42 * sc0 - sc0) * smooth(t)
            p.setTransform(QTransform().translate(x, y).rotate(ang).scale(s, s))
            p.setOpacity(sf * gone * (1.0 - smooth(t / 0.45)))  # un lanzamiento corto: no se queda flotando
            p.drawPixmap(QRectF(-pw / 2, -pph / 2, pw, pph), pm, QRectF(pm.rect()))
    p.resetTransform()


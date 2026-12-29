"""Jardín nocturno (pintura): cielo, colinas con luz de luna, niebla y prado horneados; tallos y flores (sprites
por fases) bajo la letra, nunca cruzándola; letra encima; pétalos, polen y luciérnagas delante.

Capas con paralaje: cielo 0,28 · colinas y niebla 0,5 · prado 0,75 · tallos y hierba 1 · pétalos y luciérnagas 1,3.
La letra no se mueve con la cámara. Ligera: fondo en una sola imagen quieta, menos partículas, sin suavizado.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from . import arc, color, cubes, effects, garden, kinetic, lyrics, vinyl, vistas

WHITE = (255, 255, 255)
NIGHT = (14, 14, 38)
LEAF = (52, 122, 82)
STEM = (74, 146, 92)
POLLEN = (255, 224, 130)
MOONLIGHT = (190, 205, 235)
PHASES = 8
SPRITE_R = 64  # radio lógico de los sprites de flor; se reducen al pintar
FLY = (222, 255, 150)
BAKES = 3  # palabras horneadas como mucho por fotograma al prehornear la línea siguiente
VEIL = (6, 6, 20)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _petal_path(length, width):
    """Pétalo hacia arriba desde (0, 0)."""
    path = QPainterPath(QPointF(0, 0))
    path.cubicTo(-width, -0.25 * length, -width, -1.02 * length, -0.12 * width, -length)
    path.quadTo(0, -0.9 * length, 0.12 * width, -length)
    path.cubicTo(width, -1.02 * length, width, -0.25 * length, 0, 0)
    return path


def _flower(rgb, phase, dpr):
    """Fase 0 (capullo) .. PHASES-1 (abierta), con nervios y un filo de luz de luna en los pétalos."""
    o = phase / (PHASES - 1)
    r = SPRITE_R
    pm, q = _pixmap(2.3 * r, 2.3 * r, dpr)
    q.translate(1.15 * r, 1.15 * r)
    spread = math.radians(22 + (180 - 22) * o ** 1.2)  # de capullo apuntando arriba a corola completa
    layers = ((8, 1.0, 0.36, color.mix(rgb, NIGHT, 0.30), color.mix(rgb, WHITE, 0.12), 0.5),
              (6, 0.72, 0.31, color.mix(rgb, WHITE, 0.08), color.mix(rgb, WHITE, 0.62), 0.0))
    vein = QPen(QColor(*color.mix(rgb, NIGHT, 0.35), 90), 1.0)
    rim = QPen(QColor(*color.mix(rgb, WHITE, 0.75), 120), 1.2)
    for n, ln, wd, deep, tip, shift in layers:
        length = r * ln * (0.55 + 0.45 * o)
        g = QLinearGradient(0, 0, 0, -length)
        g.setColorAt(0, QColor(*deep))
        g.setColorAt(0.6, QColor(*color.mix(deep, tip, 0.7)))
        g.setColorAt(1, QColor(*tip))
        width = r * wd * (0.7 + 0.3 * o)
        # de fuera hacia arriba: los pétalos centrales quedan delante
        angles = [-spread + 2 * spread * (k + shift) / n for k in range(n)]
        for a in sorted(angles, key=lambda a: -abs(a)):
            q.save()
            q.rotate(math.degrees(a))
            path = _petal_path(length, width)
            q.setBrush(g)
            q.setPen(QPen(QColor(*color.mix(rgb, NIGHT, 0.5), 150), 1.6))
            q.drawPath(path)
            q.setBrush(Qt.NoBrush)
            q.setPen(vein)
            q.drawLine(QPointF(0, -0.12 * length), QPointF(0, -0.8 * length))
            q.setPen(rim)  # filo iluminado arriba a la izquierda (la luna)
            q.drawArc(QRectF(-0.8 * width, -1.0 * length, 1.6 * width, 0.9 * length), 100 * 16, 60 * 16)
            q.restore()
    q.setPen(Qt.NoPen)
    if o < 0.6:  # sépalos del capullo
        q.setBrush(QColor(*LEAF))
        for a in (-48, 0, 48):
            q.save()
            q.rotate(a)
            q.drawPath(_petal_path(r * 0.45 * (1 - o), r * 0.16))
            q.restore()
    if o > 0.35:
        c = r * 0.23 * min(1.0, (o - 0.35) / 0.5)
        g = QRadialGradient(-c * 0.3, -c * 0.3, c * 1.5)
        g.setColorAt(0, QColor(255, 244, 180))
        g.setColorAt(1, QColor(226, 142, 40))
        q.setBrush(g)
        q.drawEllipse(QPointF(0, 0), c, c)
        q.setBrush(QColor(255, 250, 215))
        for k in range(10):
            a = k * 2.4
            d = c * (0.35 + 0.085 * k)
            q.drawEllipse(QPointF(d * math.cos(a), d * math.sin(a)), c * 0.11, c * 0.11)
    q.end()
    return pm


def _leaf(side, dpr):
    pm, q = _pixmap(64, 64, dpr)
    q.translate(32, 32)
    q.rotate(58 * side)
    g = QLinearGradient(-9, 0, 9, 0)
    g.setColorAt(0, QColor(*color.mix(LEAF, NIGHT, 0.25)))
    g.setColorAt(1, QColor(*color.mix(LEAF, (170, 230, 140), 0.35)))
    q.setBrush(g)
    q.drawPath(_petal_path(30, 14))
    q.setPen(QPen(QColor(*color.mix(LEAF, NIGHT, 0.45)), 1.2))
    q.drawLine(QPointF(0, -2), QPointF(0, -24))
    q.end()
    return pm


def _dot(rgb, radius, dpr, core=0.5):
    pm, q = _pixmap(2 * radius, 2 * radius, dpr)
    g = QRadialGradient(radius, radius, radius)
    g.setColorAt(0, QColor(*color.mix(rgb, WHITE, core), 255))
    g.setColorAt(0.28, QColor(*rgb, 200))
    g.setColorAt(0.45, QColor(*rgb, 60))
    g.setColorAt(1, QColor(*rgb, 0))
    q.fillRect(QRectF(0, 0, 2 * radius, 2 * radius), g)
    q.end()
    return pm


def _halo(rgb, dpr):
    """Resplandor suave de flor (bioluminiscencia), sin núcleo."""
    pm, q = _pixmap(64, 64, dpr)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, QColor(*rgb, 150))
    g.setColorAt(0.4, QColor(*rgb, 60))
    g.setColorAt(1, QColor(*rgb, 0))
    q.fillRect(QRectF(0, 0, 64, 64), g)
    q.end()
    return pm


def _sprites(st, c1, c2, dpr):
    key = (c1, c2, dpr)
    if st.get("sp_key") != key:
        st["sp_key"] = key
        petals = []
        for rgb in (c1, c2):
            turns = []
            for t in range(8):
                pm, q = _pixmap(28, 28, dpr)
                q.translate(14, 14)
                q.rotate(45 * t)
                g = QLinearGradient(0, 9, 0, -9)
                g.setColorAt(0, QColor(*color.mix(rgb, NIGHT, 0.15)))
                g.setColorAt(1, QColor(*color.mix(rgb, WHITE, 0.40)))
                q.setBrush(g)
                q.translate(0, 9)
                q.drawPath(_petal_path(18, 9))
                q.end()
                turns.append(pm)
            petals.append(turns)
        st["sp"] = {"flower": [[_flower(rgb, k, dpr) for k in range(PHASES)] for rgb in (c1, c2)],
                    "petal": petals, "leaf": (_leaf(-1, dpr), _leaf(1, dpr)), "scaled": {},
                    "halo": (_halo(c1, dpr), _halo(c2, dpr)), "pollen": _dot(POLLEN, 8, dpr),
                    "fly": _dot(FLY, 14, dpr), "star": _dot((230, 236, 255), 6, dpr, 0.9)}
    return st["sp"]


# --- fondo ---

def _blades(q, rnd, w, base, height, count, rgb, jitter, tip=None):
    """Briznas curvas; `tip` = color de la luz de luna en la punta (degradado vertical)."""
    for i in range(count):
        x = w * (i + rnd.random()) / count
        hh = height * (0.35 + 0.65 * rnd.random() ** 1.5)
        lean = rnd.uniform(-0.45, 0.45) * hh
        b = base + rnd.uniform(-jitter, jitter)
        wd = 2.0 + 0.05 * hh
        if tip:
            g = QLinearGradient(0, b, 0, b - hh)
            g.setColorAt(0, QColor(*rgb))
            g.setColorAt(1, QColor(*tip))
            q.setBrush(g)
        else:
            q.setBrush(QColor(*rgb))
        path = QPainterPath(QPointF(x - wd, b))
        path.quadTo(x - wd * 0.3 + lean * 0.2, b - hh * 0.65, x + lean, b - hh)
        path.quadTo(x + wd * 0.5 + lean * 0.3, b - hh * 0.55, x + wd, b)
        q.drawPath(path)


def _margin(w, h):
    """Aire de las capas que se mueven con la cámara (deriva máxima ~0,018 del lado mayor, ×1,3 delante)."""
    return round(0.03 * max(w, h)) + 2


def _scene(w, h, avail, c1, c2, light, dpr):
    """Capas horneadas de lejos a cerca: cielo, colinas, niebla, prado y hierba delantera (+ luna llena, amanecer,
    velo de lectura y viñeta). Colinas y hierba en tonos fríos fijos: la carátula solo tiñe el horizonte (≤ 0,18).

    Cielo del tamaño de la pantalla (se pinta algo ampliado: lleva el zoom); las demás con `m` px de aire a cada
    lado (x = 0 de la capa es x = −m en pantalla). Ligera: todo junto en una sola imagen quieta.
    """
    m = 0 if light else _margin(w, h)
    W2 = w + 2 * m
    horizon = color.mix((92, 66, 118), c1, 0.18)
    rnd = random.Random(21)
    mx, my, mr = 0.865 * avail, 0.15 * h, 0.055 * h
    # 1 · cielo, estrellas, vía láctea tenue y luna creciente
    sky, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, 0.80 * h)
    g.setColorAt(0, QColor(8, 10, 30))
    g.setColorAt(0.45, QColor(*color.mix((30, 26, 64), c2, 0.08)))
    g.setColorAt(0.78, QColor(*color.mix((62, 44, 92), c1, 0.12)))
    g.setColorAt(1, QColor(*horizon))
    q.fillRect(QRectF(0, 0, w, h), g)
    if not light:  # banda de vía láctea en diagonal
        q.save()
        q.translate(0.35 * w, 0.18 * h)
        q.rotate(-14)
        mw = QRadialGradient(0, 0, 1)
        mw.setColorAt(0, QColor(170, 160, 220, 34))
        mw.setColorAt(1, QColor(170, 160, 220, 0))
        q.scale(0.55 * w, 0.06 * h)
        q.setBrush(mw)
        q.drawEllipse(QPointF(0, 0), 1, 1)
        q.restore()
    for _ in range(60 if light else 190):
        y = rnd.random() ** 1.6 * 0.5 * h
        q.setBrush(QColor(236, 236, 255, round(rnd.randint(50, 210) * (1 - y / (0.62 * h)))))
        r = 0.6 if rnd.random() < 0.92 else 1.3
        q.drawEllipse(QPointF(rnd.uniform(0, w), y), r, r)
    halo = QRadialGradient(mx, my, mr * 7)
    halo.setColorAt(0, QColor(255, 236, 205, 110))
    halo.setColorAt(0.18, QColor(*color.mix(MOONLIGHT, c1, 0.15), 48))
    halo.setColorAt(1, QColor(*MOONLIGHT, 0))
    q.fillRect(QRectF(mx - 7 * mr, my - 7 * mr, 14 * mr, 14 * mr), halo)
    disc = QPainterPath()
    disc.addEllipse(QPointF(mx, my), mr, mr)
    bite = QPainterPath()
    bite.addEllipse(QPointF(mx - 0.55 * mr, my - 0.28 * mr), 0.92 * mr, 0.92 * mr)
    q.setBrush(QColor(255, 240, 208))
    q.drawPath(disc.subtracted(bite))
    q.end()
    # luna llena del estribillo (se pinta encima de la creciente, con el cielo)
    full, q = _pixmap(2.4 * mr, 2.4 * mr, dpr)
    mg = QRadialGradient(1.2 * mr, 1.2 * mr, 1.2 * mr)
    mg.setColorAt(0, QColor(255, 246, 222))
    mg.setColorAt(0.8, QColor(255, 236, 200))
    mg.setColorAt(0.84, QColor(255, 236, 200, 70))
    mg.setColorAt(1, QColor(255, 236, 200, 0))
    q.setBrush(mg)
    q.drawEllipse(QPointF(1.2 * mr, 1.2 * mr), 1.2 * mr, 1.2 * mr)
    q.setBrush(QColor(226, 210, 180, 110))
    for dx, dy, s in ((0.25, -0.2, 0.22), (-0.3, 0.15, 0.17), (0.1, 0.35, 0.12)):
        q.drawEllipse(QPointF(1.2 * mr + dx * mr, 1.2 * mr + dy * mr), s * mr, s * mr)
    q.end()
    # nubes finas que cruzan el cielo (franja que se repite sin costura), con el borde de abajo iluminado
    clouds, q = _pixmap(w, 0.36 * h, dpr)
    tint = color.mix(color.mix((140, 120, 170), c1, 0.15), NIGHT, 0.35)
    for _ in range(0 if light else 26):
        x, y = rnd.uniform(0, w), rnd.uniform(0.04, 0.30) * h
        rx, ry = rnd.uniform(0.06, 0.16) * w, rnd.uniform(0.008, 0.02) * h
        cg = QRadialGradient(0, 0, 1)
        cg.setColorAt(0, QColor(*tint, rnd.randint(40, 85)))
        cg.setColorAt(1, QColor(*tint, 0))
        for sx in (x - w, x, x + w):
            q.save()
            q.translate(sx, y)
            q.scale(rx, ry)
            q.setBrush(cg)
            q.drawEllipse(QPointF(0, 0), 1, 1)
            q.restore()
    q.end()
    # 2 · colinas y arboledas en dos planos, fríos y con el filo iluminado por la luna
    hills, q = _pixmap(W2, h + 2 * m, dpr)
    q.translate(0, m)
    for k, (top, amp, rgb) in enumerate(((0.69, 0.10, (34, 34, 64)), (0.765, 0.07, (18, 24, 44)))):
        rgb = color.mix(rgb, horizon, 0.12)
        path = QPainterPath(QPointF(0, h + m))
        ys = []
        for i in range(121):
            x = i / 120
            y = h * (top - amp * effects.noise(x * (5 + 2 * k) + 17 * k))
            ys.append(y)
            path.lineTo(x * W2, y)
        path.lineTo(W2, h + m)
        hg = QLinearGradient(0, h * (top - amp), 0, h * (top + 0.12))
        hg.setColorAt(0, QColor(*color.mix(rgb, MOONLIGHT, 0.10)))
        hg.setColorAt(1, QColor(*color.mix(rgb, (4, 6, 14), 0.4)))
        q.setBrush(hg)
        q.drawPath(path)
        q.setBrush(QColor(*rgb))
        for _ in range(9 + 5 * k):  # copas redondas, sobre todo hacia los lados
            x = rnd.choice((rnd.uniform(0, 0.24), rnd.uniform(0.76, 1.0)))
            y = ys[round(x * 120)]
            r = h * rnd.uniform(0.018, 0.038)
            for dx, dy, s in ((0, -0.9, 1.0), (-0.8, -0.2, 0.75), (0.8, -0.25, 0.7)):
                q.drawEllipse(QPointF(x * W2 + dx * r, y + dy * r), r * s, r * s)
        q.setBrush(Qt.NoBrush)  # filo de luz de luna
        q.setPen(QPen(QColor(*MOONLIGHT, 70 - 25 * k), 1.4))
        q.drawPolyline([QPointF(W2 * i / 120, ys[i]) for i in range(121)])
        q.setPen(Qt.NoPen)
    q.end()
    # niebla baja entre las colinas y el prado (franja que se repite sin costura)
    mist, q = _pixmap(w, 0.16 * h, dpr)
    for _ in range(0 if light else 18):
        x, y = rnd.uniform(0, w), rnd.uniform(0.35, 0.65) * 0.16 * h
        rx, ry = rnd.uniform(0.10, 0.22) * w, rnd.uniform(0.02, 0.04) * h
        cg = QRadialGradient(0, 0, 1)
        cg.setColorAt(0, QColor(*MOONLIGHT, rnd.randint(18, 34)))
        cg.setColorAt(1, QColor(*MOONLIGHT, 0))
        for sx in (x - w, x, x + w):
            q.save()
            q.translate(sx, y)
            q.scale(rx, ry)
            q.setBrush(cg)
            q.drawEllipse(QPointF(0, 0), 1, 1)
            q.restore()
    q.end()
    # 3 · valla y césped (verdes fríos fijos, no del acento: sin oliva ni ocre)
    lawn, q = _pixmap(W2, h + 2 * m, dpr)
    q.translate(0, m)
    fence = QColor(*color.mix(horizon, (10, 12, 28), 0.62))
    q.setBrush(fence)
    y = 0.775 * h
    for i in range(int(W2 / 26) + 1):
        ph = h * 0.055
        q.drawRoundedRect(QRectF(i * 26.0, y - ph, 7, ph + 0.05 * h), 3.5, 3.5)
    for dy in (0.040, 0.015):
        q.drawRect(QRectF(0, y - dy * h, W2, 3.5))
    q.setBrush(QColor(*MOONLIGHT, 40))  # luz en el canto de los postes
    for i in range(int(W2 / 26) + 1):
        q.drawRect(QRectF(i * 26.0 + 1, y - h * 0.055 + 2, 1.6, 0.045 * h))
    for i, (base, height, rgb) in enumerate(((0.80, 0.045, (30, 62, 66)), (0.84, 0.06, (22, 54, 50)),
                                            (0.885, 0.07, (15, 42, 38)))):
        q.setBrush(QColor(*rgb))
        ground = QPainterPath(QPointF(0, h + m))  # lomas suaves, no franjas rectas
        for k in range(81):
            ground.lineTo(W2 * k / 80, h * (base - 0.022 * effects.noise(k * 0.11 + 31 * i) + 0.008))
        ground.lineTo(W2, h + m)
        q.drawPath(ground)
        tip = None if light else color.mix(rgb, MOONLIGHT, 0.28 - 0.07 * i)
        _blades(q, rnd, W2, base * h, height * h, int(W2 / (16 if light else 8)), rgb, 0.006 * h, tip)
        for _ in range(int(W2 / 70)):  # florecillas quietas entre la hierba
            x, fy = rnd.uniform(0, W2), base * h + rnd.uniform(-0.6, 0.3) * height * h
            q.setBrush(QColor(*color.mix(rnd.choice((c1, c2, WHITE)), rgb, 0.35), 210))
            for a in range(5):
                q.drawEllipse(QPointF(x + 2.6 * math.cos(a * 1.257), fy + 2.6 * math.sin(a * 1.257)), 1.8, 1.8)
            q.setBrush(QColor(236, 196, 100))
            q.drawEllipse(QPointF(x, fy), 1.4, 1.4)
    shade = QLinearGradient(0, 0.86 * h, 0, h)
    shade.setColorAt(0, QColor(5, 8, 16, 0))
    shade.setColorAt(1, QColor(5, 8, 16, 220))
    q.fillRect(QRectF(0, 0.86 * h, W2, 0.14 * h + m), shade)
    q.end()
    # 4 · hierba delantera (por delante de los tallos)
    fy = round(0.80 * h)
    fh = h - fy
    front, q = _pixmap(W2, fh + m, dpr)
    _blades(q, rnd, W2, fh - 0.075 * h, 0.065 * h, int(W2 / (26 if light else 12)), (12, 32, 30), 0.012 * h,
            None if light else (40, 74, 70))
    g = QLinearGradient(0, fh - 0.085 * h, 0, fh)
    g.setColorAt(0, QColor(12, 32, 30))
    g.setColorAt(1, QColor(5, 10, 16))
    q.fillRect(QRectF(0, fh - 0.078 * h, W2, 0.078 * h + m), g)
    q.end()
    # amanecer del final: el horizonte se enciende de rosa
    dawn, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, 0.8 * h)
    g.setColorAt(0, QColor(80, 70, 140, 0))
    g.setColorAt(0.55, QColor(170, 110, 150, 120))
    g.setColorAt(1, QColor(255, 170, 130, 230))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.end()
    # velo de lectura: elipse oscura y difusa detrás de la letra
    vw, vh = 0.96 * avail, 0.52 * h
    veil, q = _pixmap(vw, vh, dpr)
    vg = QRadialGradient(0, 0, 1)
    vg.setColorAt(0, QColor(*VEIL, 200))
    vg.setColorAt(0.55, QColor(*VEIL, 120))
    vg.setColorAt(1, QColor(*VEIL, 0))
    q.translate(vw / 2, vh / 2)
    q.scale(vw / 2, vh / 2)
    q.setBrush(vg)
    q.drawEllipse(QPointF(0, 0), 1, 1)
    q.end()
    veil = (veil, avail / 2 - vw / 2, (garden.BASE - 0.07) * h - vh / 2)
    # noche y viñeta en una sola pasada (su opacidad baja con la fuerza de la escena)
    vig, q = _pixmap(w, h, dpr)
    vgr = QRadialGradient(avail / 2, 0.45 * h, 0.78 * max(w, h))
    vgr.setColorAt(0, QColor(4, 4, 18, 70))
    vgr.setColorAt(0.55, QColor(4, 4, 18, 110))
    vgr.setColorAt(1, QColor(4, 4, 18, 215))
    q.fillRect(QRectF(0, 0, w, h), vgr)
    q.end()
    out = {"clouds": clouds, "sky": sky, "moon": (full, mx, my, mr), "hills": hills, "lawn": lawn, "front": front,
           "fy": fy, "m": m, "dawn": dawn, "veil": veil, "mist": mist, "vig": vig}
    if light:  # una sola capa quieta: cielo, colinas y prado
        q = QPainter(sky)
        for layer in (hills, lawn):
            q.drawPixmap(0, 0, layer)
        q.end()
        out.update(hills=None, lawn=None)
    return out


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = st[key] = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
    return f


def _word_pm(st, text, px, rgb, dpr, force=True):
    """Palabra con sombra suave y borde oscuro (se lee sobre tallos y cielo), en caché con tope.

    Sin force (prehorneado) devuelve None si este fotograma ya horneó BAKES palabras. El margen vertical deja sitio
    a las tildes de las mayúsculas.
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = max(6, math.ceil(0.22 * px))
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    q.setBrush(Qt.NoBrush)
    for width, alpha in ((0.22, 45), (0.13, 75), (0.065, 190)):
        q.setPen(QPen(QColor(10, 8, 28, alpha), px * width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.drawPath(path)
    q.fillPath(path, QColor(*rgb))
    q.end()
    if len(cache) >= 120:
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


def _line(win, st, idx, end, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: sitios, tamaños, flores y tiempos (las imágenes se hornean aparte)."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, c1, dpr)
    out = cache.get(key)
    if out is not None:
        return out
    if len(cache) >= 6:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    v2 = (model or {}).get("agent") == "v2"
    tint = color.mix(WHITE, c2, 0.38) if v2 else color.mix((255, 246, 232), c1, 0.10)
    hot = color.mix((255, 233, 150), c2 if v2 else c1, 0.12)  # la que suena: dorada
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    maxw = 0.80 * avail
    px = garden.SIZE * h
    while True:  # 1-2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        space = 0.30 * px
        widths = [fm.horizontalAdvance(t) * (0.72 if b else 1.0) for t, b in zip(words, bgs)]
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= garden.SIZE_MIN * h:
            break
        px *= 0.92
    scale = [0.72 if b else 1.0 for b in bgs]
    if rows is None:  # una palabra enorme se encoge; si aun así no cabe en 2 filas, más filas
        fit = min(1.0, maxw / max(widths)) if widths else 1.0
        widths = [x * fit for x in widths]
        scale = [s * fit for s in scale]
        rows = vinyl.split_rows(widths, space, maxw) or kinetic.wrap(widths, space, maxw)
    lh = garden.LH * px
    n = min(len(words), len(times))
    boxes, flowers = [None] * len(words), [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        cy = garden.BASE * h - (len(rows) - 1 - r) * lh - 0.5 * px
        low = r == len(rows) - 1
        for i in row:
            cx = x + widths[i] / 2
            boxes[i] = (cx, cy, scale[i])
            seed = idx * 17 + i
            fx = min(0.95 * avail, max(0.05 * avail, cx + 0.5 * px * (garden.jit(seed, 1) - 0.5)))
            fy = h * (garden.BASE + garden.FLOWER_Y + (0.0 if low else 0.05) + 0.02 * garden.jit(seed, 2))
            radius = px * (0.44 if low else 0.30) * scale[i] ** 0.5
            flowers[i] = (fx, fy, radius, fx + 0.45 * px * math.sin(seed * 3.3), 0.5 * px * math.sin(seed * 1.3))
            x += widths[i] + space
    start = win.lines[idx][0]
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = cache[key] = {
        "idx": idx, "start": start, "px": px, "words": words[:n], "boxes": boxes[:n], "flowers": flowers[:n],
        "times": times, "ends": ends, "bgs": bgs, "tint": tint, "hot": hot, "glow": c2 if v2 else c1,
        "tone": [(i + (1 if v2 else 0) + idx) % 2 for i in range(n)]}
    return out


def _prebake(st, L, dpr):
    """Hornea con lo que sobre del presupuesto las palabras de la línea siguiente (las dos tintas)."""
    for rgb in (L["tint"], L["hot"]):
        for t in L["words"]:
            if _word_pm(st, t, L["px"], rgb, dpr, force=False) is None:
                return


# --- plantas ---

def _stamp(p, sp, src, name, cx, cy, size, live=False):
    """Pinta `src` a `size` px desde una copia ya reducida (tamaños de 2 en 2): mucho más barato que escalar.

    live (tamaño animándose, p. ej. en el drop): escala al vuelo y no llena la caché de copias.
    """
    if live:
        p.drawPixmap(QRectF(cx - size / 2, cy - size / 2, size, size), src, QRectF(src.rect()))
        return
    size = max(2, 2 * round(size / 2))
    cache = sp["scaled"]
    pm = cache.get((name, size))
    if pm is None:
        if len(cache) >= 400:
            cache.pop(next(iter(cache)))
        dpr = src.devicePixelRatio()
        pm = cache[name, size] = src.scaled(round(size * dpr), round(size * dpr), Qt.IgnoreAspectRatio,
                                            Qt.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
    p.drawPixmap(QPointF(cx - size / 2, cy - size / 2), pm)


def _sprite_flower(p, sp, tone, cx, cy, radius, opening, alpha=1.0, glow=0.0, live=False):
    """Flor por fases; `glow` = resplandor de la flor (la que suena brilla más)."""
    if radius < 1 or alpha <= 0.01:
        return
    if glow > 0.01:
        vistas.blit(p, sp["halo"][tone], cx, cy, 3.2 * radius / 32, glow * alpha)
    phase = min(PHASES - 1, max(0, round(opening * (PHASES - 1))))
    p.setOpacity(min(1.0, alpha))
    _stamp(p, sp, sp["flower"][tone][phase], (tone, phase), cx, cy, 2.3 * radius, live)


def _stem(p, sp, h, x0, x1, y1, grown, bend, px, leaves, alpha):
    """Tallo curvo desde el suelo hasta (x1, y1), crecido `grown`; devuelve su punta."""
    y0 = garden.SOIL * h
    cx, cy = x0 + bend, (y0 + y1) / 2

    def at(t):
        u = 1 - t
        return u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1

    pts = [QPointF(*at(grown * k / 10)) for k in range(11)]
    p.setOpacity(alpha)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(*STEM), max(2.0, px * 0.05), Qt.SolidLine, Qt.RoundCap))
    p.drawPolyline(pts)
    p.setPen(Qt.NoPen)
    for k in range(leaves):
        t = (0.30, 0.55, 0.75)[k]
        g = min(1.0, max(0.0, (grown - t) / 0.2))
        if g > 0:
            lx, ly = at(t)
            _stamp(p, sp, sp["leaf"][k % 2], ("leaf", k % 2), lx, ly, px * (1.0 - 0.18 * k) * g)  # nace del tallo
    return at(grown)


def _plants(win, p, sp, now, h, L, pos, gone, alpha, wave_age, cx0, light, close, lift):
    """Tallos y flores de una línea; `gone` = segundos desde que empezó a irse (None si es la actual).

    Devuelve por palabra (x, y, tw, tamaño) de la flor o None.
    """
    px = L["px"]
    out = []
    for i, (fx, fy, radius, base, bend) in enumerate(L["flowers"]):
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        seed = L["idx"] * 17 + i
        sw = garden.sway(pos, now - win.beat_t, seed * 1.7) * px * 0.12  # brisa por posición
        if gone is not None and pos - gone < L["times"][i]:  # la que no llegó a sonar no brota al irse
            out.append(None)
            continue
        if tw < 0:  # brote esperando
            _stem(p, sp, h, base, base + sw * 0.3, garden.SOIL * h - px * 0.55, 1.0, sw * 0.2, px * 0.7, 2,
                  0.75 * alpha)
            out.append(None)
            continue
        grown = garden.stem(tw)
        if gone is not None:
            grown *= 1 - (min(1.0, gone / garden.LEAVE)) ** 1.5  # el tallo vuelve a la tierra
        tip = _stem(p, sp, h, base, fx + sw, fy, grown, bend + sw, px, 1 if light else 3, alpha) if grown > 0.01 \
            else None
        opening, size = garden.bloom(tw, dur)
        wo, boost = garden.drop_wave(wave_age, abs(fx - cx0))
        opening *= wo * close
        size *= 1 + boost
        live = tw < 1.0 or garden.waving(wave_age, abs(fx - cx0))
        active = gone is None and 0 <= tw < dur and not L["bgs"][i]
        glow = 0.0 if light else (0.15 + 0.25 * lift + (0.55 if active else 0.0)) * opening
        if gone is None and tip:
            _sprite_flower(p, sp, L["tone"][i], tip[0], tip[1], radius * size, opening, alpha, glow, live)
        elif gone is not None and gone < 0.12 and size > 0:
            _sprite_flower(p, sp, L["tone"][i], fx + sw, fy, radius * size, opening, (1 - gone / 0.12) * alpha,
                           live=True)
        out.append((fx + sw, fy, tw, size))
    return out


def _air(p, sp, L, plants, gone, light):
    """Polen de la que suena y pétalos al viento de la línea que se va (en coordenadas de las plantas)."""
    px = L["px"]
    for i, flower in enumerate(plants):
        if flower is None:
            continue
        fx, fy, tw, size = flower
        if gone is None:
            if tw >= L["ends"][i] - L["times"][i] + 0.2 or L["bgs"][i]:
                continue
            r = px * 0.45
            for k in range(5 if light else 12):
                m = garden.pollen(tw, k)
                if m:
                    vistas.blit(p, sp["pollen"], fx + m[0] * r, fy + m[1] * r, 0.85 + 0.2 * (k % 4), m[2])
        elif size > 0:
            for k in range(3 if light else 7):
                m = garden.petal(gone, k, L["idx"] * 17 + i)
                if m:
                    vistas.blit(p, sp["petal"][L["tone"][i]][int(m[2] * 8) % 8], fx + m[0] * px / 75,
                                fy + m[1] * px / 75, px / 70, m[3])


def _kisses(p, sp, L, plants, pos, cam, a_line):
    """Al cantarse una palabra, un pétalo sale de su flor y sube hasta ella (seguimiento de la palabra)."""
    px = L["px"]
    for i, flower in enumerate(plants):
        if flower is None or L["bgs"][i]:
            continue
        m = garden.kiss(pos - L["times"][i])
        if m is None:
            continue
        u, a = m
        fx, fy = flower[0] + cam[0], flower[1] + cam[1] - 0.4 * px
        cx, cy = L["boxes"][i][0], L["boxes"][i][1] + 0.45 * px
        x = fx + (cx - fx) * u + 0.35 * px * math.sin(math.pi * u) * (1 if i % 2 else -1)
        y = fy + (cy - fy) * u
        vistas.blit(p, sp["petal"][L["tone"][i]][int(4 * u + i) % 8], x, y, px / 62, a * a_line)


def _drop(win, p, sp, st, age, avail, h, light):
    """Momento firma: flores de los márgenes que brotan con la ola y luz en el frente de la ola."""
    if not 0 <= age < garden.DROP_LIFE:
        return
    n = 14 if light else 26
    if len(st.get("margin", ())) != n:
        st["margin"] = garden.margin_flowers(n)
    cx0 = avail / 2
    for i, (x, y, size, tone) in enumerate(st["margin"]):
        fx = x * avail
        delay = garden.CLOSE + garden.WAVE * abs(fx - cx0)
        m = garden.drop_bloom(age, delay)
        if not m:
            continue
        grow, alpha = m
        live = age - delay < 0.35 or age > garden.DROP_LIFE - 0.5  # solo mientras crece o se encoge
        r = h * 0.042 * size
        fy = y * h
        side = 1 if i % 4 < 2 else -1
        rx, ry = fx - side * r * 0.9, 0.89 * h
        top = ry + min(1.0, max(0.0, grow)) * (fy - ry)  # el tallo crece desde la hierba
        bx = rx + side * r * (1.3 + 0.5 * (i % 3))  # punto de control: tallo curvo
        p.setOpacity(alpha)
        p.setPen(QPen(QColor(*STEM), 2.5, Qt.SolidLine, Qt.RoundCap))

        def at(t):
            u = 1 - t
            return QPointF(u * u * rx + 2 * u * t * bx + t * t * fx, u * u * ry + 2 * u * t * (ry + top) / 2 + t * t * top)

        p.drawPolyline([at(k / 8) for k in range(9)])
        p.setPen(Qt.NoPen)
        if not light:
            for k, t in enumerate((0.35, 0.6)[:1 + i % 2]):
                leaf = at(t)
                _stamp(p, sp, sp["leaf"][k % 2], ("leaf", k % 2), leaf.x(), leaf.y(),
                       r * 1.5 * min(1.0, max(0.0, grow)), live)
        _sprite_flower(p, sp, tone, fx, top, r * grow, min(1.0, grow), alpha, 0.0, live)
        if 0 <= age - delay < 0.3:  # chispa de polen al abrirse: la ola se ve avanzar
            vistas.blit(p, sp["pollen"], fx, top, r / 10, 0.8 * effects.bump((age - delay) / 0.3))


def _river(p, sp, age, avail, h, light):
    """Cola del drop: un río de pétalos que cruza bajo la letra en una banda sinusoidal."""
    if not 0.25 <= age < garden.DROP_LIFE:
        return
    for k in range(18 if light else garden.RIVER):
        m = garden.river(k, age)
        if m:
            x, y, turn, a = m
            vistas.blit(p, sp["petal"][k % 2][int(turn * 8) % 8], x * avail, y * h, 0.0019 * h * (0.7 + 0.6 * garden.jit(k, 4)), a)


def _fireflies(p, sp, pos, avail, h, n, beat, cam):
    """Luciérnagas: el golpe las enciende (el canal fuerte del golpe en este estilo)."""
    for i in range(n):
        a, b = 2.399 * i, 0.618 * i % 1.0
        x = ((0.137 + 0.381 * i) % 1.0) * avail + 34 * math.sin(0.23 * pos + a) + 12 * math.sin(0.71 * pos + 2 * a)
        y = h * (0.58 + 0.28 * b) + 22 * math.sin(0.31 * pos + 3 * a)
        glow = 0.5 + 0.5 * math.sin((0.9 + b) * pos + a)
        vistas.blit(p, sp["fly"], x + 1.3 * cam[0], y + 1.3 * cam[1], (0.55 + 0.35 * b) * (1 + 0.7 * beat),
                    0.15 + 0.85 * glow ** 2 + 0.9 * beat)


def _wind(p, sp, pos, avail, h, n, cam):
    """Pétalos que cruza el viento (estribillo e instrumental), detrás de la letra."""
    for i in range(n):
        x, y, turn = garden.drift(i, pos)
        vistas.blit(p, sp["petal"][i % 2][int(turn * 8) % 8], x * avail + 1.3 * cam[0], y * h + 1.3 * cam[1],
                    0.0016 * h * (0.7 + 0.5 * (i % 3)), 0.30 + 0.25 * ((i * 7) % 3) / 2)


def _twinkle(p, sp, pos, w, h, lift):
    """Estrellas que titilan sobre el cielo horneado (por posición)."""
    for i in range(14):
        x, y = garden.jit(i, 8) * w, (0.03 + 0.36 * garden.jit(i, 9) ** 1.4) * h
        t = 0.5 + 0.5 * math.sin((1.3 + garden.jit(i, 10)) * pos + 6.28 * garden.jit(i, 11))
        vistas.blit(p, sp["star"], x, y, 0.6 + 0.5 * t, (0.25 + 0.5 * lift) * t ** 3)


def _backdrop(p, S, sp, w, h, a, cam, light, pos):
    """Fondo en capas con paralaje: cielo (con zoom) 0,28 · colinas y niebla 0,5 · prado 0,75; luna llena, amanecer
    y la noche con viñeta en una sola pasada."""
    cdx, cdy, zoom = cam
    m = S["m"]
    p.setOpacity(1.0)
    z, sx, sy = 1.0, 0.0, 0.0
    if light:
        p.drawPixmap(0, 0, S["sky"])
    else:
        z = 1.02 + min(0.04, zoom - 1)
        sx, sy = (w - w * z) / 2 + 0.28 * cdx, (h - h * z) / 2 + 0.28 * cdy
        p.drawPixmap(QRectF(sx, sy, w * z, h * z), S["sky"], QRectF(S["sky"].rect()))
        _twinkle(p, sp, pos, w, h, a.lift)
    full, mx, my, mr = S["moon"]
    if a.chorus > 0.01:  # estribillo: luna llena
        p.setOpacity(a.chorus)
        p.drawPixmap(QRectF(sx + (mx - 1.2 * mr) * z, sy + (my - 1.2 * mr) * z, 2.4 * mr * z, 2.4 * mr * z), full,
                     QRectF(full.rect()))
    p.setOpacity(1.0)
    if not light:
        cl = S["clouds"]  # nubes: cruzan despacio (por posición: en pausa, quietas)
        x = -((0.006 * pos * w) % w) + 0.3 * cdx
        for k in (0, 1):
            p.drawPixmap(QPointF(x + k * w, 0.3 * cdy), cl)
        p.drawPixmap(QPointF(-m + 0.5 * cdx, -m + 0.5 * cdy), S["hills"])
        mist = S["mist"]  # niebla que se arrastra entre las colinas
        x = -((0.012 * pos * w) % w) + 0.5 * cdx
        p.setOpacity(0.7 + 0.3 * a.lift)
        for k in (0, 1):
            p.drawPixmap(QPointF(x + k * w, 0.66 * h + 0.5 * cdy), mist)
        p.setOpacity(1.0)
        p.drawPixmap(QPointF(-m + 0.75 * cdx, -m + 0.75 * cdy), S["lawn"])
    if a.outro > 0.01:  # final: asoma el amanecer
        p.setOpacity(garden.DAWN * a.outro)
        p.drawPixmap(0, 0, S["dawn"])
    p.setOpacity(min(1.0, 0.35 + 0.65 * (1 - a.lift) + 0.3 * a.outro))  # estrofa: más noche; final: se apaga
    p.drawPixmap(0, 0, S["vig"])
    p.setOpacity(1.0)


def _front(p, S, cam, kick, w, h, gust):
    cdx, cdy, _ = cam
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(-S["m"] + cdx + 0.008 * w * gust, S["fy"] + cdy + 0.004 * h * kick), S["front"])


def _words(win, st, p, L, pos, age_in, a_line, dy_line, light, dpr):
    """Palabras de una línea: `age_in` = edad de la entrada (None en la que se va)."""
    px = L["px"]
    n = len(L["boxes"])
    for i, (cx, cy, sc) in enumerate(L["boxes"]):
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        dy, a, k = garden.word(tw, dur)
        if age_in is not None:
            ea, edy = garden.entry(age_in, i, n)
            a, dy = a * ea, dy + edy
        a *= a_line * (0.85 if L["bgs"][i] else 1.0)
        dy += dy_line
        if a <= 0.01:
            continue
        cur = age_in is not None and 0 <= tw < dur and not L["bgs"][i]
        pm = _word_pm(st, L["words"][i], px, L["hot"] if cur else L["tint"], dpr)
        s = sc * k
        wd, hh = pm.width() / dpr * s, pm.height() / dpr * s
        rect = QRectF(cx - wd / 2, cy + dy * px - hh / 2, wd, hh)
        if cur and not light:  # halo cálido de la que suena
            p.setOpacity(1.0)
            win.finish.draw_bloom(p, pm, rect, L["glow"], min(1.0, tw / 0.15) * a, 1.1)
        p.setOpacity(min(1.0, a))
        p.drawPixmap(rect, pm, QRectF(pm.rect()))


def _solo(p, sp, s, h, avail, light):
    """Sin letra: carátula en un óvalo con enredadera; las flores de alrededor se abren con la música."""
    side = min(0.20 * h, 0.30 * avail, 0.17 * h if avail < h else h)
    pm = s.cover(round(side))
    k = 1 + 0.025 * s.beat
    cx, cy = avail / 2, (0.14 if avail < h else 0.165) * h
    rx, ry = 0.55 * side * k, 0.50 * side * k
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    oval = QPainterPath()
    oval.addEllipse(QPointF(cx, cy), rx, ry)
    p.save()
    p.setClipPath(oval)
    p.drawPixmap(QRectF(cx - rx, cy - rx, 2 * rx, 2 * rx), pm, QRectF(pm.rect()))
    p.restore()
    vine = QPainterPath()
    for i in range(97):  # tallo que serpentea alrededor del óvalo
        a = 2 * math.pi * i / 96
        d = 1.02 + 0.035 * math.sin(11 * a)
        pt = QPointF(cx + rx * d * math.cos(a), cy + ry * d * math.sin(a))
        vine.lineTo(pt) if i else vine.moveTo(pt)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(92, 150, 92), max(2.0, 0.006 * h)))
    p.drawPath(vine)
    p.setPen(Qt.NoPen)
    n = 7 if light else 14
    lv = s.levels(n // 2 + 1)
    for i in range(n):
        a = math.pi / 2 + 2 * math.pi * (i + 0.5) / n
        x, y = cx + 1.04 * rx * math.cos(a), cy + 1.04 * ry * math.sin(a)
        v = lv[min(i, n - 1 - i)]  # simétrico: graves abajo
        if not light:
            leaf = sp["leaf"][i % 2]
            p.setOpacity(s.level)
            p.drawPixmap(QPointF(x - leaf.width() / leaf.devicePixelRatio() / 2, y - 4), leaf)
        _sprite_flower(p, sp, i % 2, x, y, (0.014 + 0.016 * v) * h, min(1.0, 0.15 + 1.1 * v), s.level, 0.0, True)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "garden")
    st["baked"] = 0
    light = win.quality.light
    c1, c2 = garden.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, w - win.reserved, c1, c2, light, dpr)
    S = st["scene"]
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    age = now - win.drop_t
    wave_age = age if 0 <= age < garden.DROP_LIFE else None
    M = max(w, h)
    if light:
        cam, kick = (0.0, 0.0, 1.0), 0.0
    else:
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        cam, kick = (dx * M, dy * M, zoom), 0.3 * a.beat * a.lift
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform, not light)
    sp = _sprites(st, c1, c2, dpr)
    _backdrop(p, S, sp, w, h, a, cam, light, pos)
    avail = w - win.reserved
    cx0 = avail / 2
    close = garden.closing(a.outro)
    message = color.legible(c1, NIGHT)
    flies = garden.fireflies(a.lift, light, a.outro)
    gap = win.in_gap() if win.snap and win.lines else False
    for x, y, size, tone in garden.MEADOW[:garden.meadow(a.chorus, a.outro) // (2 if light else 1)]:
        fx = x * avail
        wo, boost = garden.drop_wave(wave_age, abs(fx - cx0))
        _sprite_flower(p, sp, tone, fx + 0.75 * cam[0], y * h + 0.75 * cam[1], 0.016 * h * size * (1 + boost),
                       (0.3 + 0.7 * a.chorus) * close * wo, 1.0, 0.0,
                       garden.waving(wave_age, abs(fx - cx0)))
    n = garden.petals(a.lift, light, gap)
    if n:
        _wind(p, sp, pos, avail, h, n, cam)
    if not light:  # velo de lectura detrás de la letra
        p.setOpacity((0.30 + 0.25 * a.lift) * 0.85)
        p.drawPixmap(QPointF(S["veil"][1], S["veil"][2]), S["veil"][0])
    dark, flash = garden.drop_light(age)

    def stage_light():
        if dark or flash:  # recogida del drop y destello al florecer (≤ 0,16, 2 fotogramas)
            p.setOpacity(1.0)
            p.fillRect(QRectF(0, 0, w, h), QColor(4, 4, 18, round(255 * dark)) if dark > flash
                       else QColor(255, 226, 236, round(255 * flash)))

    def finish():
        _front(p, S, cam, kick, w, h, 0.0)
        stage_light()
        _fireflies(p, sp, pos, avail, h, flies, a.beat, cam)
        p.setOpacity(1.0)

    if vistas.status(win, p, message):
        finish()
        return
    s = vistas.solo(win, now)
    idxs, times, ends = _filtered(win, st)
    old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        old, a_new = -1, a_new * sf
    if new < 0:
        finish()
        return win._message(p, "♪", rgb=message)
    Ln = _line(win, st, idxs[new], ends[new], w, h, c1, c2, dpr)
    Lo, gone = None, None
    if old >= 0:
        gone = pos - arc.cross_start(ends[old], times[new])
        if 0 <= gone < garden.LEAVE or a_old > 0.01:
            Lo = _line(win, st, idxs[old], ends[old], w, h, c1, c2, dpr)
    if not light:
        p.save()
        p.translate(cam[0], cam[1])
    if wave_age is not None:
        _drop(win, p, sp, st, age, avail, h, light)
    drawn_old = _plants(win, p, sp, now, h, Lo, pos, max(0.0, gone), 1.0, wave_age, cx0, light, close, a.lift) \
        if Lo and gone < garden.LEAVE else None
    drawn = _plants(win, p, sp, now, h, Ln, pos, None, min(1.0, a_new * 1.5), wave_age, cx0, light, close, a.lift)
    if drawn_old:
        _air(p, sp, Lo, drawn_old, max(0.0, gone), light)
    _air(p, sp, Ln, drawn, None, light)
    if not light:
        p.restore()
    _front(p, S, cam, kick, w, h, 0.0 if light else effects.env(pos - times[new], 0.06, 0.4))
    stage_light()
    if Lo and a_old > 0.01:
        _words(win, st, p, Lo, pos, None, a_old, garden.leave(a_old), light, dpr)
    _words(win, st, p, Ln, pos, pos - t_in, a_new, 0.0, light, dpr)
    _kisses(p, sp, Ln, drawn, pos, cam, a_new)
    if wave_age is not None:
        _river(p, sp, age, avail, h, light)
    _fireflies(p, sp, pos, avail, h, flies, a.beat, cam)
    if s:  # arriba, libre de la letra
        _solo(p, sp, s, h, avail, light)
    if new + 1 < len(idxs) and pos > times[new + 1] - 1.0:
        _prebake(st, _line(win, st, idxs[new + 1], ends[new + 1], w, h, c1, c2, dpr), dpr)
    p.setOpacity(1.0)

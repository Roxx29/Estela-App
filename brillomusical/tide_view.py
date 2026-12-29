"""Marea nocturna (pintura): bahía de noche con luna, faro, oleaje y la letra posada en la línea de agua.

Capas (paralaje de arc.camera): cielo con luna y estrellas ×0,27 (con zoom) → orilla con faro ×0,55 (solo en x, se
apoya en el horizonte) → agua, rizos, camino de la luna, reflejo de la letra, anillos y la ola del drop ×1 → letra
(quieta) → bruma de primer plano ×1,3. Lo estático va horneado; la capa principal en el primer fotograma y las
demás de una en una en los siguientes (sin tirones). Ligera: todo el fondo en una imagen, sin paralaje ni bruma.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QTransform)

from . import arc, color, effects, lyrics, tide, vistas

WHITE = (255, 255, 255)
MOON = (255, 250, 236)
Q = 4  # el reflejo se compone a 1/4
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma
HALO = 6  # px del halo de la que suena
MOON_X, MOON_Y, MOON_R = 0.78, 0.17, 0.052  # luna (·ancho útil, ·alto, ·alto)
LIGHTHOUSE = 0.032  # faro en la orilla izquierda (·ancho útil)


def _c(rgb, a=255):
    return QColor(rgb[0], rgb[1], rgb[2], max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _margin(w, h):
    return math.ceil(0.024 * max(w, h))


def _ridge(x, far):
    """Alto relativo 0..1 del perfil de la orilla en x (0..1): más alta a los lados, bahía abierta en el centro."""
    n = effects.noise(x * (4 if far else 9) + (3 if far else 40)) * 0.75 + 0.25 * effects.noise(x * 31)
    return n * (0.25 + 0.75 * min(1.0, abs(x - 0.45) * 2.4))


# --- capas horneadas ---

def _sky(w, h, m, avail, c1, c2, base, light, dpr):
    """Cielo (pantalla entera + margen): degradado, nubes finas, estrellas y la luna con su halo."""
    y0 = tide.SURFACE * h
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    g = QLinearGradient(0, 0, 0, y0)
    g.setColorAt(0, _c(color.mix(base, c2, 0.04)))
    g.setColorAt(0.6, _c(color.mix(base, c2, 0.10)))
    g.setColorAt(1, _c(color.mix(base, c1, 0.22)))
    q.fillRect(QRectF(-m, -m, w + 2 * m, y0 + m), g)
    q.fillRect(QRectF(-m, y0 - 1, w + 2 * m, h - y0 + m + 1), _c(color.mix(base, c1, 0.22)))
    rnd = random.Random(11)
    band = QTransform().translate(0.35 * avail, 0.2 * h).rotate(-18)  # Vía Láctea tenue en diagonal
    for _ in range(0 if light else 220):
        u, v = rnd.uniform(-0.7, 0.7) * w, rnd.gauss(0, 0.05 * h)
        pt = band.map(QPointF(u, v))
        if 0 < pt.y() < y0 * 0.95:
            q.setBrush(_c(color.mix(WHITE, c2, 0.3), rnd.randint(18, 60)))
            q.drawEllipse(pt, 0.5, 0.5)
    for _ in range(60 if light else 150):
        y = rnd.random() ** 1.4 * y0 * 0.93
        fade = 1 - 0.75 * y / y0
        r = 0.6 if rnd.random() < 0.85 else 1.1
        q.setBrush(_c(color.mix(WHITE, c2 if rnd.random() < 0.2 else WHITE, 0.35), rnd.randint(60, 210) * fade))
        x = rnd.uniform(-m, w + m)
        q.drawEllipse(QPointF(x, y), r, r)
        if r > 1 and rnd.random() < 0.4:  # las más brillantes con cruz
            q.setBrush(_c(WHITE, 70 * fade))
            q.drawRect(QRectF(x - 4, y - 0.3, 8, 0.6))
            q.drawRect(QRectF(x - 0.3, y - 4, 0.6, 8))
    mx, my, mr = MOON_X * avail, MOON_Y * h, MOON_R * h
    moon = color.mix(MOON, c1, 0.15)  # la luna nunca toma el color entero
    halo = QRadialGradient(mx, my, mr * 12)
    halo.setColorAt(0, _c(c1, 38))
    halo.setColorAt(1, _c(c1, 0))
    q.fillRect(QRectF(mx - 12 * mr, my - 12 * mr, 24 * mr, 24 * mr), halo)
    halo = QRadialGradient(mx, my, mr * 5)
    halo.setColorAt(0, _c(color.mix(WHITE, c1, 0.3), 120))
    halo.setColorAt(0.25, _c(color.mix(WHITE, c1, 0.45), 45))
    halo.setColorAt(1, _c(c1, 0))
    q.fillRect(QRectF(mx - 5 * mr, my - 5 * mr, 10 * mr, 10 * mr), halo)
    disc = QRadialGradient(mx - 0.3 * mr, my - 0.3 * mr, 1.5 * mr)
    disc.setColorAt(0, _c(moon))
    disc.setColorAt(1, _c(color.mix(moon, c1, 0.22)))
    q.setBrush(disc)
    q.drawEllipse(QPointF(mx, my), mr, mr)
    q.setBrush(_c(color.mix(moon, c1, 0.45), 40))  # mares
    for dx, dy, r in ((0.25, -0.15, 0.28), (-0.2, 0.3, 0.2), (0.35, 0.35, 0.13), (-0.35, -0.25, 0.12)):
        q.drawEllipse(QPointF(mx + dx * mr, my + dy * mr), r * mr, r * mr)
    for k in range(3):  # nubes suaves bajo la luna, iluminadas por abajo
        cx, cy = mx + (k - 1) * 2.4 * mr + rnd.uniform(-mr, mr), my + rnd.uniform(1.2, 2.6) * mr
        rx, ry = rnd.uniform(3.0, 4.5) * mr, rnd.uniform(0.45, 0.7) * mr
        g = QRadialGradient(cx, cy, rx)
        g.setColorAt(0, _c(color.mix(base, moon, 0.22), 70))
        g.setColorAt(1, _c(base, 0))
        q.setBrush(g)
        q.setTransform(QTransform().translate(m, m).translate(cx, cy).scale(1, ry / rx).translate(-cx, -cy))
        q.drawEllipse(QPointF(cx, cy), rx, rx)
    q.end()
    return pm


def _shore(w, h, m, avail, c1, base, dpr):
    """Orilla (dos perfiles) con el faro y luces de casas; el pie queda justo sobre la línea de agua."""
    y0 = tide.SURFACE * h
    top = 0.14 * h
    pm, q = _pixmap(w + 2 * m, top + 2, dpr)
    q.translate(m, top)  # y = 0 es la línea de agua
    horizon = color.mix(base, c1, 0.22)
    for far, amp, rgb in ((True, 0.085, color.mix(horizon, base, 0.40)), (False, 0.045, color.mix(horizon, base, 0.75))):
        path = QPainterPath(QPointF(-m, 1))
        for k in range(161):
            x = -m + k / 160 * (w + 2 * m)
            path.lineTo(x, -amp * h * _ridge(x / w, far))
        path.lineTo(w + m, 1)
        q.setBrush(_c(rgb))
        q.drawPath(path)
        if far:  # luces de casas en la orilla lejana
            rnd = random.Random(5)
            for _ in range(14):
                x = rnd.uniform(0.15, 0.95) * w
                yy = -amp * h * _ridge(x / w, far) * rnd.uniform(0.1, 0.7)
                q.setBrush(_c((255, 196, 120), rnd.randint(110, 200)))
                q.drawEllipse(QPointF(x, yy), 0.9, 0.9)
    lx = LIGHTHOUSE * avail  # faro sobre la orilla cercana
    ly = -0.045 * h * _ridge(lx / w, False)
    th, tw = 0.07 * h, 0.012 * h
    tower = color.mix(horizon, base, 0.85)
    q.setBrush(_c(tower))
    path = QPainterPath(QPointF(lx - tw, ly + 2))
    path.lineTo(lx - 0.6 * tw, ly - th)
    path.lineTo(lx + 0.6 * tw, ly - th)
    path.lineTo(lx + tw, ly + 2)
    q.drawPath(path)
    q.setBrush(_c(color.mix(tower, (255, 230, 180), 0.25)))
    for k in range(2):  # bandas
        yy = ly - th * (0.35 + 0.3 * k)
        q.drawRect(QRectF(lx - 0.8 * tw, yy, 1.6 * tw, 0.08 * th))
    q.setBrush(_c(tower))
    q.drawRect(QRectF(lx - 0.75 * tw, ly - th - 0.16 * th, 1.5 * tw, 0.16 * th))
    q.drawEllipse(QPointF(lx, ly - th - 0.16 * th), 0.75 * tw, 0.35 * tw)
    q.end()
    return pm, top, (lx, y0 + ly - th - 0.08 * th)


def _water(w, h, avail, c1, base, dpr):
    """Agua bajo la línea de horizonte (con un poco por encima para la retirada del drop)."""
    y0 = tide.SURFACE * h
    hh = h - y0
    pm, q = _pixmap(w, hh, dpr)
    g = QLinearGradient(0, 0, 0, hh)
    g.setColorAt(0, _c(color.mix(base, c1, 0.20)))
    g.setColorAt(0.35, _c(color.mix(base, c1, 0.09)))
    g.setColorAt(1, _c(color.mix(base, (0, 0, 0), 0.5)))
    q.fillRect(QRectF(0, 0, w, hh), g)
    mx, mr = MOON_X * avail, MOON_R * h
    col = QRadialGradient(mx, 0, hh * 0.9)  # columna de luz de la luna, suave
    col.setColorAt(0, _c(color.mix(MOON, c1, 0.3), 60))
    col.setColorAt(1, _c(c1, 0))
    q.setBrush(col)
    q.setTransform(QTransform().translate(mx, 0).scale(2.2 * mr / (hh * 0.9), 1).translate(-mx, 0))
    q.drawEllipse(QPointF(mx, 0), hh * 0.9, hh * 0.9)
    q.setTransform(QTransform())
    q.setBrush(_c(color.mix(c1, WHITE, 0.4), 70))
    q.drawRect(QRectF(0, 0, w, 1.0))  # filo de luz del horizonte
    q.end()
    return pm


def _ripples(w, h, c1, near, light, dpr):
    """Rizos del agua en una tira que se repite en x (se desplaza con la fase del oleaje)."""
    y0 = tide.SURFACE * h
    hh = h - y0
    pm, q = _pixmap(w, hh, dpr)
    rnd = random.Random(31 if near else 17)
    for _ in range((26 if light else 55) if near else (40 if light else 90)):
        t = rnd.random() ** (1.0 if near else 1.6)
        if near:
            t = 0.25 + 0.75 * t
        y = 3 + t * (hh - 3)
        ln = (0.012 + 0.06 * t) * w * (0.4 + rnd.random())
        a = rnd.randint(14, 40) if near else rnd.randint(8, 26)
        x = rnd.uniform(0, w)
        q.setBrush(_c(color.mix(c1, WHITE, 0.3), a))
        for dx in (-w, 0, w):
            q.drawRoundedRect(QRectF(x + dx, y, ln, 0.8 + 1.4 * t), 1, 1)
    q.end()
    return pm


PRUSSIAN = (22, 58, 118)  # azul de Prusia de Hokusai: la ola es agua, no se tiñe entera con la carátula


def _crest(avail, h, c1, c2, base, dpr):
    """Ola Hokusai: cuerpo azul de Prusia con vetas, labio que se riza y garras de espuma; el pie se funde."""
    W, H = 0.58 * avail, 0.28 * h
    pm, q = _pixmap(W, H, dpr)
    path = QPainterPath(QPointF(0, H))
    path.cubicTo(0.25 * W, H, 0.35 * W, 0.55 * H, 0.52 * W, 0.22 * H)
    path.cubicTo(0.60 * W, 0.06 * H, 0.80 * W, 0.00 * H, 0.90 * W, 0.12 * H)
    path.cubicTo(0.97 * W, 0.20 * H, 0.95 * W, 0.36 * H, 0.86 * W, 0.36 * H)
    path.cubicTo(0.80 * W, 0.36 * H, 0.78 * W, 0.28 * H, 0.82 * W, 0.24 * H)
    path.cubicTo(0.74 * W, 0.30 * H, 0.72 * W, 0.55 * H, 0.80 * W, 0.75 * H)
    path.cubicTo(0.86 * W, 0.90 * H, 0.95 * W, H, W, H)
    path.closeSubpath()
    body = color.mix(PRUSSIAN, c1, 0.22)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, _c(color.mix(body, WHITE, 0.32)))
    g.setColorAt(0.3, _c(body))
    g.setColorAt(1, _c(color.mix(base, body, 0.45)))
    q.fillPath(path, g)
    q.save()
    q.setClipPath(path)
    q.setBrush(Qt.NoBrush)
    for k in range(7):  # vetas que siguen el lomo
        o = 0.06 + 0.10 * k
        vein = QPainterPath(QPointF(0.05 * W + o * 0.4 * W, H))
        vein.cubicTo(0.30 * W + o * 0.2 * W, (0.95 - 0.1 * k) * H, 0.40 * W + o * 0.3 * W, (0.6 + 0.4 * o) * H,
                     0.55 * W + o * 0.35 * W, (0.30 + 0.6 * o) * H)
        q.setPen(QPen(_c(color.mix(body, WHITE, 0.6), 90 - 9 * k), max(1.2, 0.010 * H)))
        q.drawPath(vein)
    q.restore()
    foam = color.mix(WHITE, c1, 0.06)
    lip = QPainterPath(QPointF(0.44 * W, 0.32 * H))
    lip.cubicTo(0.60 * W, 0.06 * H, 0.80 * W, 0.00 * H, 0.90 * W, 0.12 * H)
    lip.cubicTo(0.97 * W, 0.20 * H, 0.95 * W, 0.36 * H, 0.86 * W, 0.36 * H)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(_c(foam, 110), 0.075 * H, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.drawPath(lip)
    q.setPen(QPen(_c(foam, 245), 0.04 * H, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.drawPath(lip)
    q.setPen(Qt.NoPen)
    q.setBrush(_c(foam, 240))
    for k in range(14):  # garras de espuma: dedos que salen del labio y se curvan hacia delante
        t = 0.30 + 0.68 * k / 13
        pt = lip.pointAtPercent(t)
        a = math.radians(-lip.angleAtPercent(t))  # Qt da el ángulo en sentido antihorario
        tx, ty = math.cos(a), math.sin(a)
        nx, ny = -ty, tx  # normal hacia fuera (abajo y delante)
        r = (0.020 + 0.010 * math.sin(math.pi * t)) * H
        for j in range(4):
            d = j * 1.25 * r
            q.drawEllipse(QPointF(pt.x() + nx * d + tx * 0.35 * j * j * r, pt.y() + ny * d + ty * 0.35 * j * j * r),
                          r * (1 - 0.2 * j), r * (1 - 0.2 * j))
    rnd = random.Random(3)
    for _ in range(50):  # salpicón horneado sobre el lomo
        t = rnd.random()
        pt = lip.pointAtPercent(0.2 + 0.7 * t)
        q.setBrush(_c(foam, rnd.randint(120, 230)))
        q.drawEllipse(QPointF(pt.x() + rnd.uniform(-0.02, 0.02) * W, max(1.5, pt.y() - rnd.uniform(0.02, 0.09) * H)),
                      1.3, 1.3)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)  # el pie se funde con el agua
    fade = QLinearGradient(0, 0, 0, H)
    fade.setColorAt(0.65, QColor(0, 0, 0, 255))
    fade.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(QRectF(0, 0, W, H), fade)
    q.end()
    return pm


def _sprite(st, rgb, kind="dot"):
    """Luz suave en caché: dot (radial 64×64) o dash (destello alargado 48×10)."""
    key = ("sprite", kind, rgb)
    pm = st.get(key)
    if pm is None:
        w, h = (64, 64) if kind == "dot" else (48, 10)
        img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        q = QPainter(img)
        g = QRadialGradient(w / 2, h / 2, w / 2)
        g.setColorAt(0, _c(color.mix(rgb, WHITE, 0.6), 255))
        g.setColorAt(0.3, _c(rgb, 120))
        g.setColorAt(1, _c(rgb, 0))
        q.setTransform(QTransform().translate(w / 2, h / 2).scale(1, h / w).translate(-w / 2, -h / 2))
        q.fillRect(QRectF(0, h / 2 - w / 2, w, w), g)
        q.end()
        pm = st[key] = QPixmap.fromImage(img)
    return pm


def _veil(w, h, dpr):
    """Velo de lectura: elipse oscura suave (se escala con las filas)."""
    pm, q = _pixmap(w, h, dpr)
    g = QRadialGradient(w / 2, h / 2, w / 2)
    g.setColorAt(0, QColor(0, 0, 0, 200))
    g.setColorAt(0.6, QColor(0, 0, 0, 110))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.setTransform(QTransform().translate(w / 2, h / 2).scale(1, h / w).translate(-w / 2, -h / 2))
    q.fillRect(QRectF(0, h / 2 - w / 2, w, w), g)
    q.end()
    return pm


def _bake(win, st, w, h, c1, c2, light, dpr):
    """Cielo, agua y velo en el primer fotograma; orilla, rizos, ola y (Ligera) la imagen única, una por fotograma."""
    key = (w, h, c1, win.reserved, light, dpr)
    avail = w - win.reserved
    base = tide.dark(tuple(win.rgb))
    m = _margin(w, h)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["m"] = m
        st["sky"] = _sky(w, h, m, avail, c1, c2, base, light, dpr)
        st["water"] = _water(w, h, avail, c1, base, dpr)
        st["veil"] = _veil(0.9 * avail, 0.30 * h, dpr)
        st["shore"] = st["ripA"] = st["ripB"] = st["crest"] = st["flat"] = None
        return
    if st["shore"] is None:
        st["shore"] = _shore(w, h, m, avail, c1, base, dpr)
    elif st["ripA"] is None:
        st["ripA"] = _ripples(w, h, c1, False, light, dpr)
    elif st["ripB"] is None:
        st["ripB"] = _ripples(w, h, c1, True, light, dpr)
    elif st["crest"] is None:
        st["crest"] = _crest(avail, h, c1, c2, base, dpr)
    elif light and st["flat"] is None:  # Ligera: cielo, orilla, agua y rizos en una sola imagen
        flat, q = _pixmap(w, h, dpr)
        y0 = tide.SURFACE * h
        q.drawPixmap(QPointF(-m, -m), st["sky"])
        shore, top, _ = st["shore"]
        q.drawPixmap(QPointF(-m, y0 - top), shore)
        q.drawPixmap(QPointF(0, y0), st["water"])
        q.drawPixmap(QPointF(0, y0), st["ripA"])
        q.drawPixmap(QPointF(0, y0), st["ripB"])
        q.end()
        st["flat"] = flat


# --- escena por fotograma ---

def _scene(win, st, p, now, pos, w, h, c1, c2, A, light):
    """Fondo con paralaje, faro, destellos, estrellas fugaces y oscurecido de estrofa/final. Devuelve el estado
    del drop y el desplazamiento de la cámara."""
    dpr = win.devicePixelRatioF()
    y0 = tide.SURFACE * h
    avail = w - win.reserved
    side = max(w, h)
    m = st["m"]
    dx, dy, zoom = (0.0, 0.0, 1.0) if light else arc.camera(pos, A.lift, A.beat, A.drop)
    k = st.get("arc_drop", (0, 1.0))[1]
    D = tide.drop(now - win.drop_t, k)
    sea = 0.0 if light else D[0] * tide.RETREAT_PX * h / 720
    last = st.get("phase_pos")
    st["phase"] = tide.advance(st.get("phase", 0.0), pos - last if last is not None else 0.0,
                               tide.speed(A.energy, A.chorus, A.outro))
    st["phase_pos"] = pos
    ph = st["phase"]
    amp = tide.swell(A.chorus, A.outro)
    sky_x, sky_y = 0.27 * dx * side, 0.27 * dy * side
    if light and st.get("flat") is not None:
        p.drawPixmap(0, 0, st["flat"])
    else:
        sky = st["sky"]
        z = min(1.04, zoom)
        sw, sh = sky.width() / dpr, sky.height() / dpr
        p.drawPixmap(QRectF(sky_x + sw / 2 - m - sw * z / 2, sky_y + sh / 2 - m - sh * z / 2, sw * z, sh * z), sky,
                     QRectF(sky.rect()))
        if st["shore"] is not None:
            shore, top, _ = st["shore"]
            p.drawPixmap(QPointF(0.55 * dx * side - m, y0 - top + sea), shore)
        p.drawPixmap(QPointF(0, y0 + sea), st["water"])
        for key, rate, bob, ph0 in (("ripA", 0.006, 0.0012, 1.0), ("ripB", 0.016, 0.0028, 0.0)):
            rp = st[key]
            if rp is None:
                continue
            ox = (dx * side - ph * rate * w) % w - w
            oy = y0 + sea + amp * bob * h * math.sin(1.3 * ph + ph0)
            p.setOpacity(min(1.0, 0.75 + 0.25 * (amp - 1)) if key == "ripB" else 1.0)
            p.drawPixmap(QPointF(ox, oy), rp)
            p.drawPixmap(QPointF(ox + w, oy), rp)
        p.setOpacity(1.0)
    mx, my, mr = MOON_X * avail + sky_x, MOON_Y * h + sky_y, MOON_R * h
    glow = _sprite(st, color.mix(WHITE, c1, 0.4))
    vistas.blit(p, glow, mx, my, 9 * mr / 64, 0.10 + 0.22 * A.chorus + 0.08 * A.beat)  # la luna respira
    if st["shore"] is not None:  # faro: destello que gira (haz horizontal que se estrecha)
        lx, ly = st["shore"][2]
        lx += (0 if light else 0.55 * dx * side)
        ang = 2 * math.pi * pos / 6.0
        c = math.cos(ang)
        warm = (255, 214, 150)
        lamp = _sprite(st, warm)
        beam = 0.35 + 0.45 * A.lift
        vistas.blit(p, lamp, lx, ly + sea, (0.6 + 0.8 * max(0.0, math.sin(ang)) ** 8) * 0.02 * h / 64 * 2.4, 0.9)
        if not light:
            dash = _sprite(st, warm, "dash")
            bw = 0.45 * avail * abs(c)
            p.setOpacity(min(1.0, (beam + 0.3 * A.chorus) * (0.3 + 0.7 * abs(c)) * (1 - 0.6 * A.outro)))
            p.drawPixmap(QRectF(lx - (bw if c < 0 else 0), ly + sea - 0.008 * h, bw, 0.016 * h), dash,
                         QRectF(dash.rect()))
        # firma de Marea: el faro también se refleja, un reguero cálido bajo él que late con su destello
        flash = (0.35 + 0.65 * max(0.0, math.sin(ang)) ** 4) * (0.6 + 0.4 * A.lift) * (1 - 0.6 * A.outro)
        dash = _sprite(st, warm, "dash")
        for k in range(7 if not light else 4):
            ln = (0.030 - 0.003 * k) * h
            p.setOpacity(min(1.0, 0.75 * flash * (1 - k / 7)))
            p.drawPixmap(QRectF(lx - ln / 2 + 2 * tide.shimmer(k, pos), y0 + sea + 3 + k * (4 + 2.2 * k), ln, 2.5),
                         dash, QRectF(dash.rect()))
        p.setOpacity(1.0)
    dash = _sprite(st, color.mix(MOON, c1, 0.3), "dash")  # camino de la luna en destellos
    n = tide.SPARKS if not light else 12
    bright = (0.85 + 0.5 * A.chorus) * (1 - 0.6 * A.outro)
    for i in range(n):
        sx, d, a, ln = tide.sparkle(i * (tide.SPARKS // n), pos)
        a *= bright
        if a < 0.03:
            continue
        L = ln * mr
        p.setOpacity(min(1.0, a))
        p.drawPixmap(QRectF(mx + sx * mr - L / 2, y0 + sea + 4 + d * (h - y0) * 0.9, L, 2 + 3 * d), dash,
                     QRectF(dash.rect()))
    p.setOpacity(1.0)
    if A.chorus > 0.05:  # estrellas fugaces del estribillo
        p.setRenderHint(QPainter.Antialiasing, not light)
        for j in range(1 if light else tide.METEORS):
            me = tide.meteor(j, pos, A.chorus)
            if me is None:
                continue
            x, y, ldx, ldy, a = me
            hx, hy = x * avail + sky_x, y * h + sky_y
            tx, ty = hx + ldx * avail, hy - ldy * h
            g = QLinearGradient(hx, hy, tx, ty)
            g.setColorAt(0, _c(color.mix(WHITE, c2, 0.2), 230 * a))
            g.setColorAt(1, _c(c2, 0))
            p.setPen(QPen(g, 1.6))
            p.drawLine(QPointF(hx, hy), QPointF(tx, ty))
        p.setPen(Qt.NoPen)
    darken = 0.22 * (1 - A.lift) + 0.3 * A.outro + 0.15 * D[0]  # estrofa en penumbra; final apagado; recogida
    if darken > 0.01:
        p.fillRect(QRectF(0, 0, w, h), _c(tide.NIGHT, 255 * min(0.6, darken)))
    return D, sea, dx * side


def _wave(win, st, p, now, w, h, D, sea, cam_x, light):
    """La cresta de la Ola Hokusai cruzando bajo la línea, con sus gotas de espuma."""
    _, x, height, _ = D
    crest = st.get("crest")
    if x is None or height < 0.01 or crest is None:
        return
    dpr = crest.devicePixelRatio()
    avail = w - win.reserved
    y0 = tide.SURFACE * h
    Wc, Hc = crest.width() / dpr, crest.height() / dpr
    X = x * avail + cam_x
    base = y0 + 0.04 * h + Hc + sea
    age = now - win.drop_t
    _, x2, h2, _ = tide.drop(age - 0.14, st.get("arc_drop", (0, 1.0))[1])
    if x2 is not None and h2 > 0.01:  # una ola menor detrás, más lejos y más oscura: profundidad
        s2 = 0.6
        p.setOpacity(0.55)
        p.drawPixmap(QRectF(x2 * avail - 0.30 * avail + 0.6 * cam_x - 0.86 * Wc * s2, base - 0.04 * h - Hc * s2 * h2,
                            Wc * s2, Hc * s2 * h2), crest, QRectF(crest.rect()))
    p.setOpacity(1.0)
    p.drawPixmap(QRectF(X - 0.86 * Wc, base - Hc * height, Wc, Hc * height), crest, QRectF(crest.rect()))
    top = base - Hc * height * 0.96
    foam = _sprite(st, (235, 245, 255))
    for j in range(0, tide.SPRAY, 3 if light else 1):
        s = tide.spray(j, age)
        if s is None:
            continue
        sx, up, a, r = s
        vistas.blit(p, foam, sx * avail + cam_x, top - up * h, r * 0.006 * h / 64 * 2.6, a * height)


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setLetterSpacing(QFont.PercentageSpacing, 103)
        st[key] = f
    return f


def _pad(px):
    return max(6, math.ceil(0.22 * px)) + HALO  # tildes de mayúscula (ÁÉÍÓÚÑ) y halo caben


def word_pm(st, text, px, kind, rgb, dpr, force=False):
    """Palabra horneada. kind: plain (relleno con sombra fina; hornea también su reflejo «refl» a 1/4 volteado) |
    live (blanca con halo del acento) | refl. Las dos primeras, mismo tamaño. None si el fotograma ya horneó BAKES."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, rgb, dpr)
    pm = cache.get(key)
    if pm is not None or kind == "refl" or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    q.setBrush(Qt.NoBrush)
    if kind == "live":
        for wd, a in ((2 * HALO, 20), (1.3 * HALO, 38), (0.7 * HALO, 75), (0.3 * HALO, 140)):
            q.strokePath(path, QPen(_c(rgb, a), wd, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.fillPath(path, _c(WHITE))
    else:
        q.strokePath(path, QPen(QColor(0, 0, 0, 120), max(1.5, 0.035 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.fillPath(path, _c(rgb))
    q.end()
    while len(cache) > 120:
        cache.pop(next(iter(cache)))  # la más antigua; nunca clear() entero
    cache[key] = pm
    if kind == "plain":
        small = pm.toImage().scaled(max(1, round(pm.width() / dpr / Q)), max(1, round(pm.height() / dpr / Q)),
                                    Qt.IgnoreAspectRatio, Qt.SmoothTransformation).transformed(QTransform(1, 0, 0, -1, 0, 0))
        small.setDevicePixelRatio(1)
        cache[(text, round(px), "refl", rgb, dpr)] = small
    return pm


def _ends(win, st):
    """(inicios, finales) de todas las líneas, una vez por letra."""
    key = (id(win.lines), len(win.lines))
    out = st.get("ends")
    if out is None or out[0] != key:
        times = [ln[0] for ln in win.lines]
        ends = []
        for i, t in enumerate(times):
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            mo = win.model[i] if i < len(win.model) else None
            ends.append(mo["end"] if mo and mo.get("end", 0) > t else nxt)
        out = st["ends"] = (key, times, ends)
    return out[1], out[2]


def _line(win, st, idx, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: tamaño, filas sin huérfana, sitio de cada palabra y tiempos."""
    key = ("line", idx, w, h, win.reserved, c1, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line" and abs(k[1] - idx) > 1]
    for k in old[:-4] if len(old) > 4 else ():
        del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = color.mix(WHITE, c2, 0.35) if agent == "v2" else color.mix(WHITE, c1, 0.12)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    px, limit = tide.SIZE * h, 0.86 * avail

    def measure(px):
        fm = QFontMetricsF(_font(st, px))
        return [fm.horizontalAdvance(x) * (0.75 if b else 1.0) for x, b in zip(words, bgs)], 0.28 * px

    widths, space = measure(px)
    total = sum(widths) + space * (len(widths) - 1)
    if limit < total <= limit / 0.92:  # casi cabe: un 8 % más pequeña antes de partir
        px *= 0.92
        widths, space = measure(px)
    rows = tide.split(widths, space, limit)
    while px > tide.SIZE_MIN * h and max((sum(widths[i] for i in r) + space * (len(r) - 1) for r in rows),
                                         default=0) > limit:
        px = max(tide.SIZE_MIN * h, px * 0.9)
        widths, space = measure(px)
        rows = tide.split(widths, space, limit)
    fit = [min(1.0, 0.94 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge, no se sale
    fm = QFontMetricsF(_font(st, px))
    lh = 1.10 * fm.height()
    boxes = [None] * len(words)  # (centro x, pie del texto, escala)
    for r, row in enumerate(rows):
        ws = [widths[i] * fit[i] for i in row]
        x = (avail - sum(ws) - space * (len(row) - 1)) / 2
        foot = (tide.SURFACE - 0.006) * h - (len(rows) - 1 - r) * lh
        for i, ww in zip(row, ws):
            boxes[i] = (x + ww / 2, foot, (0.75 if bgs[i] else 1.0) * fit[i])
            x += ww + space
    wends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    return st.setdefault(key, {"px": px, "words": words, "boxes": boxes, "times": times, "ends": wends,
                               "fast": nxt - start < 1.0, "bgs": bgs, "tint": tint, "rows": len(rows), "lh": lh,
                               "glow": c2 if agent == "v2" else c1, "pad": _pad(px), "fh": fm.height()})


def _place(st, L, pos, line_a, sink, age, dpr):
    """[(i, rect de la palabra, opacidad, brillo, peso del reflejo, es la que suena, tw)] de las palabras visibles."""
    out = []
    n = len(L["words"])
    px, pad = L["px"], L["pad"]
    for i in range(min(n, len(L["times"]))):
        if L["boxes"][i] is None:
            continue
        pm = word_pm(st, L["words"][i], px, "plain", L["tint"], dpr)
        if pm is None:
            continue
        cx, foot, s = L["boxes"][i]
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        dy, ws, a, g, ref = tide.word(tw, dur)
        a0 = a
        if age is not None:  # línea que entra: baja hasta el agua en ola
            edy, ea = tide.enter(age, i, n, L["fast"])
            dy, a = dy + edy, a * ea
        dy += sink
        a *= line_a
        if a <= 0.004:
            continue
        if L["bgs"][i]:
            a *= 0.8
            g = 0.0
        sc = s * ws
        W, H = pm.width() / dpr * sc, pm.height() / dpr * sc
        bottom = foot + dy * px + pad * sc  # el pie del pixmap (el texto acaba pad px más arriba)
        rect = QRectF(cx - W / 2, bottom - H, W, H)
        out.append((i, rect, a, g, ref * a / a0, sink == 0 and age is not None and tide.is_current(tw, dur)
                    and not L["bgs"][i], tw))
    return out


def _reflection(win, st, p, pos, w, h, drawn, wob, sea, dpr, light, cuts=()):
    """Reflejo a 1/4: las palabras volteadas, difuminado hacia abajo; en Alta ondula en franjas sin huecos."""
    y0 = tide.SURFACE * h
    bw, bh = max(1, round(w / Q)), max(1, round(min(0.27 * h, h - y0) / Q))
    buf = st.get("buf")
    if buf is None or buf.width() != bw or buf.height() != bh:
        buf = st["buf"] = QImage(bw, bh, QImage.Format_ARGB32_Premultiplied)
        fade = st["fade"] = QLinearGradient(0, 0, 0, bh)
        fade.setColorAt(0, QColor(0, 0, 0, 200))
        fade.setColorAt(0.5, QColor(0, 0, 0, 120))
        fade.setColorAt(1, QColor(0, 0, 0, 0))
    buf.fill(Qt.transparent)
    q = QPainter(buf)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    any_ = False
    for L, words in drawn:
        for i, rect, a, g, ref, _, _ in words:
            img = word_pm(st, L["words"][i], L["px"], "refl", L["tint"], dpr)
            if img is None or ref <= 0.01:
                continue
            any_ = True
            q.setOpacity(min(1.0, ref * 1.3))  # el degradado de abajo se come ~1/4
            q.drawImage(QRectF(rect.x() / Q, (y0 - rect.bottom()) / Q, rect.width() / Q, rect.height() / Q), img)
    q.setOpacity(1.0)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    q.fillRect(buf.rect(), st["fade"])
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    for x0, x1, k in cuts:  # donde pasa la ola el reflejo se borra: la ola va delante, sin cruzarse
        x0, x1, ramp = x0 / Q, x1 / Q, 0.25 * (x1 - x0) / Q
        g = QLinearGradient(x0 - ramp, 0, x0, 0)
        g.setColorAt(0, QColor(0, 0, 0, 0))
        g.setColorAt(1, QColor(0, 0, 0, round(255 * k)))
        q.fillRect(QRectF(x0 - ramp, 0, ramp, bh), g)
        q.fillRect(QRectF(x0, 0, x1 - x0, bh), QColor(0, 0, 0, round(255 * k)))
    q.end()
    if not any_:
        return
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if light:
        p.drawImage(QRectF(0, y0 + sea, bw * Q, bh * Q), buf)
        return
    step = 2
    for n, sy in enumerate(range(0, bh, step)):
        sh = min(step, bh - sy)
        depth = sy / bh
        off = tide.shimmer(n, pos) * h * 0.0025 * (0.3 + 1.6 * depth)
        off += wob * 10 * h / 720 * math.sin(0.9 * n - 9 * pos)  # cola del drop: ondula con un muelle
        p.drawImage(QRectF(off, y0 + sea + sy * Q, bw * Q, sh * Q), buf, QRectF(0, sy, bw, sh))


def _cuts(win, st, now, w, D, cam_x):
    """Tramos (x0, x1, fuerza) de pantalla que tapa la ola (principal y la de detrás) para borrar el reflejo."""
    crest = st.get("crest")
    if crest is None or D[1] is None:
        return ()
    avail = w - win.reserved
    Wc = crest.width() / crest.devicePixelRatio()
    out = [(D[1] * avail + cam_x - 0.55 * Wc, D[1] * avail + cam_x + 0.14 * Wc, min(1.0, 1.2 * D[2]))]
    _, x2, h2, _ = tide.drop(now - win.drop_t - 0.14, st.get("arc_drop", (0, 1.0))[1])
    if x2 is not None and h2 > 0.01:
        X2 = x2 * avail - 0.30 * avail + 0.6 * cam_x
        out.append((X2 - 0.33 * Wc, X2 + 0.08 * Wc, 0.6 * h2))
    return out


def _ellipse(p, rgb, cx, cy, rx, alpha, width):
    if alpha <= 0.01 or rx < 1:
        return
    p.setPen(QPen(_c(rgb, 255 * min(1.0, alpha)), width))
    p.drawEllipse(QPointF(cx, cy), rx, rx * 0.16)


def _rings(win, p, now, h, cur, L, c1, A, sea, light):
    """Anillos en el agua bajo la palabra que suena; el golpe abre uno grande (el canal fuerte del golpe)."""
    if cur is None:
        return
    i, rect, a, _, _, _, tw = cur
    y = tide.SURFACE * h + 0.014 * h + sea
    rgb = color.mix(c1, WHITE, 0.55)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setBrush(Qt.NoBrush)
    base = max(rect.width() * 0.35, 0.4 * L["px"])
    for radius, ra in tide.rings(tw):
        _ellipse(p, rgb, rect.center().x(), y, base * radius, 0.45 * ra * a, 1.5)
    br = tide.beat_ring(now - win.beat_t)
    if br:
        _ellipse(p, rgb, rect.center().x(), y + 0.004 * h, base * br[0], (0.5 + 0.4 * A.lift) * br[1] * a, 2.2)
        _ellipse(p, rgb, rect.center().x(), y + 0.004 * h, base * br[0] * 0.72, 0.3 * br[1] * a, 1.2)
    p.setPen(Qt.NoPen)


def _draw_words(win, st, p, L, words, dpr, light):
    """Las palabras; la que suena encima, con halo horneado y resplandor."""
    for item in words:
        i, rect, a, g, _, is_cur, _ = item
        if is_cur:
            continue
        pm = word_pm(st, L["words"][i], L["px"], "plain", L["tint"], dpr)
        p.setOpacity(min(1.0, a * (1 - g)))
        p.drawPixmap(rect, pm, QRectF(pm.rect()))
        if g > 0.01:  # se enfría: la encendida se apaga sobre la cantada
            live = word_pm(st, L["words"][i], L["px"], "live", L["glow"], dpr)
            if live is not None:
                p.setOpacity(min(1.0, a * g))
                p.drawPixmap(rect, live, QRectF(live.rect()))
    for item in words:
        i, rect, a, g, _, is_cur, tw = item
        if not is_cur:
            continue
        plain = word_pm(st, L["words"][i], L["px"], "plain", L["tint"], dpr)
        live = word_pm(st, L["words"][i], L["px"], "live", L["glow"], dpr, force=True)
        if not light and tw > 0.05:
            win.finish.draw_bloom(p, live, rect, L["glow"], min(1.0, (tw - 0.05) / 0.2) * a * 0.9, 1.15)
        p.setOpacity(min(1.0, a * (1 - g)))
        p.drawPixmap(rect, plain, QRectF(plain.rect()))
        p.setOpacity(min(1.0, a * g))
        p.drawPixmap(rect, live, QRectF(live.rect()))


def _prebake(st, L, dpr):
    """Hornea con lo que sobre del presupuesto la línea siguiente (plain y su reflejo, y luego live)."""
    for kind, rgb in (("plain", L["tint"]), ("live", L["glow"])):
        for text in L["words"]:
            if st.get("baked", 0) >= BAKES:
                return
            word_pm(st, text, L["px"], kind, rgb, dpr)


def _solo(win, st, p, s, w, h, avail, light, c1, c2, now):
    """Sin letra: la carátula en el sitio de la luna, su reflejo ondulado, anillos al golpe y una ola de señal."""
    side = min(0.24 * h, 0.24 * avail)
    pm = s.cover(side)
    got = st.get("solo_moon")
    if got is None or got[0] != (pm.cacheKey(), c1):
        dpr = pm.devicePixelRatio()
        moon = QPixmap(pm.size())
        moon.setDevicePixelRatio(dpr)
        moon.fill(Qt.transparent)
        q = QPainter(moon)
        q.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addEllipse(QRectF(0, 0, side, side))
        q.setClipPath(path)
        q.drawPixmap(QRectF(0, 0, side, side), pm, QRectF(pm.rect()))
        q.end()
        halo = QPixmap(round(2 * side * dpr), round(2 * side * dpr))
        halo.setDevicePixelRatio(dpr)
        halo.fill(Qt.transparent)
        q = QPainter(halo)
        g = QRadialGradient(QPointF(side, side), side)
        g.setColorAt(0.45, QColor(*c1, 120))
        g.setColorAt(1, QColor(*c1, 0))
        q.fillRect(QRectF(0, 0, 2 * side, 2 * side), g)
        q.end()
        got = st["solo_moon"] = ((pm.cacheKey(), c1), moon, halo)
    _, moon, halo = got
    cx, cy, sea = 0.78 * avail, 0.22 * h, tide.SURFACE * h
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.setRenderHint(QPainter.Antialiasing, not light)
    vistas.blit(p, halo, cx, cy, 1.0, s.level)
    vistas.blit(p, moon, cx, cy, 1 + 0.02 * s.beat, s.level)
    p.setBrush(Qt.NoBrush)
    if not light:  # reflejo en franjas que ondean
        n, dpr = 18, moon.devicePixelRatio()
        sh, dh = moon.height() / n, 0.62 * side / n
        for i in range(n):
            p.setOpacity(s.level * 0.45 * (1 - i / n))
            dx = math.sin(s.pos * 2.0 + i * 0.9) * (2 + 0.5 * i)
            p.drawPixmap(QRectF(cx - side / 2 + dx, sea + 0.02 * h + i * dh, side, dh * 0.75), moon,
                         QRectF(0, moon.height() - (i + 1) * sh, moon.width(), sh))
    age = now - win.beat_t
    if 0 <= age < 1.2:  # anillos en el agua
        for k in range(1 if light else 2):
            t = age / 1.2 - 0.18 * k
            if t > 0:
                p.setPen(QPen(QColor(*c2), 1.6))
                p.setOpacity(s.level * 0.7 * (1 - t))
                p.drawEllipse(QPointF(cx, sea + 0.09 * h), side * (0.3 + 0.9 * t), side * (0.06 + 0.17 * t))
    n = 32 if light else 64  # la ola: crece con la energía
    lv = s.levels(n)
    base = 0.93 * h
    path = QPainterPath(QPointF(0, base))
    crest = QPainterPath()
    for i, v in enumerate(lv):
        x = avail * i / (n - 1)
        y = base - (0.012 + 0.13 * v) * h * (0.55 + 0.45 * math.sin(i * 0.55 + s.pos * 2.4))
        path.lineTo(x, y)
        crest.lineTo(x, y) if i else crest.moveTo(x, y)
    path.lineTo(avail, base)
    path.closeSubpath()
    p.setOpacity(s.level * 0.4)
    p.fillPath(path, QColor(*c1))
    p.setOpacity(s.level * 0.85)
    p.strokePath(crest, QPen(QColor(*color.mix(c2, (255, 255, 255), 0.45)), 2.4))
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "tide")
    st["baked"] = 0
    light = win.quality.light
    c1, c2 = tide.palette(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    _bake(win, st, w, h, c1, c2, light, dpr)
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing, not light)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    D, sea, cam_x = _scene(win, st, p, now, pos, w, h, c1, c2, A, light)
    message = color.legible(c1, tide.NIGHT)
    if vistas.status(win, p, message):
        _wave(win, st, p, now, w, h, D, sea, cam_x, light)
        p.setOpacity(1.0)
        return
    times, ends = _ends(win, st)
    old, new, a_old, a_new, t_in = tide.lines_at(times, ends, pos)
    if new < 0:
        _wave(win, st, p, now, w, h, D, sea, cam_x, light)
        p.setOpacity(1.0)
        return win._message(p, "♪", rgb=message)
    fade = arc.seek_fade(st, pos)
    if fade < 1:  # salto: sin línea vieja y la actual con un fundido de 0,12 s
        a_old, a_new = 0.0, a_new * fade
    Ln = _line(win, st, new, w, h, c1, c2, dpr)
    Lo = _line(win, st, old, w, h, c1, c2, dpr) if old >= 0 and a_old > 0.004 else None
    avail = w - win.reserved
    y0 = tide.SURFACE * h
    rows = max(Ln["rows"], Lo["rows"] if Lo else 1)
    veil = st["veil"]
    vistas.blit(p, veil, avail / 2, y0 - 0.5 * rows * Ln["lh"], max(1.0, rows * Ln["lh"] / (0.16 * h)) ** 0.5,
                0.30 + 0.25 * A.lift)
    drawn = []
    if Lo:
        drawn.append((Lo, _place(st, Lo, pos, a_old, tide.leave(a_old), None, dpr)))
    if Ln["words"]:
        drawn.append((Ln, _place(st, Ln, pos, a_new, 0.0, pos - t_in, dpr)))
    _reflection(win, st, p, pos, w, h, drawn, D[3], sea, dpr, light, _cuts(win, st, now, w, D, cam_x))
    cur = next(((L, it) for L, words in drawn for it in words if it[5]), None)
    if cur:
        _rings(win, p, now, h, cur[1], cur[0], c1, A, sea, light)
    _wave(win, st, p, now, w, h, D, sea, cam_x, light)
    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, w, h, avail, light, c1, c2, now)
    p.save()
    p.setClipRect(QRectF(0, 0, w, y0 + 0.5))  # la línea que se hunde queda cortada por el agua
    for L, words in drawn:
        _draw_words(win, st, p, L, words, dpr, light)
    p.restore()
    if not light:  # bruma de primer plano (×1,3), nunca más de 0,35 sobre la letra
        mist = _sprite(st, color.mix(tide.NIGHT, c1, 0.25 + 0.15 * A.lift))
        for k in range(6):
            x, y, r, a = tide.mote(k, pos, A.lift)
            vistas.blit(p, mist, x * avail + 1.3 * cam_x, y * h, r * 0.16 * h / 64 * 4, a * (1 - 0.5 * A.outro))
    if new + 1 < len(times) and pos > times[new + 1] - 1.0:
        _prebake(st, _line(win, st, new + 1, w, h, c1, c2, dpr), dpr)
    p.setOpacity(1.0)

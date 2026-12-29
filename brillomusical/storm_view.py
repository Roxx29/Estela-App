"""Tormenta (pintura): nubes en capas y horizonte horneados, rayo horneado con halo por palabra y lluvia en tesela.

Orden: cielo y banco lejano (lejos, zoom) → banco medio y cercano que derivan con el viento → brillo del golpe →
claro con estrellas del final → horizonte, suelo mojado y faro (medio) → rayos → relámpago → lluvia lejana → velo →
letra y arco → aguacero cercano. La escena sigue el arco de la canción (arc.py): llovizna en la estrofa, aguacero,
viento y rayos de fondo en el estribillo, trueno que sacude la cámara en el drop y al cambiar de línea, y en el
final la tormenta se aleja y se abre un claro. Todo se mueve con la posición de la canción (en pausa, quieto).
Momento firma del drop («Silueta contra el cielo», storm.signature): la lluvia se para, el cielo y las nubes se
encienden por dentro y el horizonte y el faro quedan en negro puro a contraluz; luego trueno y ráfaga lateral.
Cruce de líneas con arc.pair/crossfade/seek_fade: la vieja se va antes de que entre la nueva.
Ligera: un fondo quieto con las nubes dentro, llovizna de líneas, sin paralaje, sin suavizado ni modo Plus.
"""
import math
import random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient, QTransform)

from . import arc, color, effects, kinetic, lyrics, storm, vinyl, vistas

WHITE = (255, 255, 255)
HOT = (255, 253, 244)  # incandescente
NIGHT = (7, 9, 18)
BAKES = 3  # palabras horneadas como mucho por fotograma al prehornear la línea siguiente


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _glow_pm(rgb, rx, ry, alpha, dpr):
    """Mancha de luz elíptica."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    g = QRadialGradient(0, 0, 1)
    for at, a in ((0, 1.0), (0.3, 0.5), (0.65, 0.14), (1, 0.0)):
        g.setColorAt(at, QColor(*rgb, round(alpha * a)))
    q.translate(rx, ry)
    q.scale(rx, ry)
    q.fillRect(QRectF(-1, -1, 2, 2), g)
    q.end()
    return pm


# --- escenario ---

def _cloud_image(seed, cells, cover, body, belly, lit_rgb, soft_top=False):
    """(nubes, sus panzas iluminadas) a baja resolución; se amplían en dos pasos suavizados (sin escalera)."""
    cols, rows = 320, 120
    d = storm.clouds(seed, cols, rows, cells)
    for r, row in enumerate(d):
        fade = min(1.0, (rows - 1 - r) / (rows * 0.45))  # se deshacen hacia abajo
        if soft_top:  # banco que no arranca en el borde de la pantalla
            fade *= min(1.0, r / (rows * 0.4))
        for c, v in enumerate(row):
            a = max(0.0, min(1.0, (v - cover + 0.22 * (1 - r / rows)) / 0.26))
            row[c] = a * a * (3 - 2 * a) * fade
    base, lit = bytearray(cols * rows * 4), bytearray(cols * rows * 4)
    k = 0
    for r in range(rows):
        below = d[min(rows - 1, r + 8)]
        for c in range(cols):
            a = d[r][c]
            if a > 0:
                edge = max(0.0, min(1.0, (a - below[c]) * 1.6))  # panza: debajo hay menos nube
                rgb = color.mix(body, belly, edge)
                base[k:k + 4] = bytes((round(rgb[2] * a), round(rgb[1] * a), round(rgb[0] * a), round(255 * a)))
                b = a * (0.45 + 0.55 * edge)  # por dentro también se ilumina (relámpago entre nubes)
                lit[k:k + 4] = bytes((round(lit_rgb[2] * b), round(lit_rgb[1] * b), round(lit_rgb[0] * b),
                                      round(255 * b)))
            k += 4
    out = []
    for x in (base, lit):
        img = QImage(bytes(x), cols, rows, QImage.Format_ARGB32_Premultiplied).copy()
        out.append(img.scaled(cols * 3, rows * 3, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    return out


def _cloud_layer(img, w, h, dpr):
    pm, q = _pixmap(w, h, dpr)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    # tres copias: al suavizar, los bordes de la del centro casan entre sí
    for k in (-1, 0, 1):
        q.drawImage(QRectF(k * w, 0, w, h), img)
    q.end()
    return pm


def _rain_tile(rgb, n, length, width, alpha, dpr, seed):
    size = 256
    pm, q = _pixmap(size, size, dpr)
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, ln = rnd.uniform(0, size), rnd.uniform(0, size), length * rnd.uniform(0.6, 1.3)
        q.setPen(QPen(QColor(*rgb, rnd.randint(alpha // 2, alpha)), width, Qt.SolidLine, Qt.RoundCap))
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                q.drawLine(QPointF(x + dx, y + dy), QPointF(x + dx - 0.18 * ln, y + dy + ln))
    q.end()
    return pm


RIDGES = ((0.075, 0.0, 3), (0.045, 0.028, 41))  # (altura, bajada, semilla): cordillera lejana y cabo cercano
CAPE = 0.86  # el faro, en el cabo de la derecha (· ancho útil)


def _ridge_y(k, x, y0, h):
    """Altura del perfil k en x (0..1 sobre el ancho con margen)."""
    amp, off, seed = RIDGES[k]
    n = 0.8 * effects.noise(x * 5 + seed) + 0.2 * effects.noise(x * 23 + seed)
    return y0 + off * h - amp * h * n


def _tower(q, x, y, h, rgb):
    """Faro en silueta: torre que se estrecha, galería y linterna."""
    tw, th = 0.011 * h, 0.075 * h
    q.setBrush(QColor(*rgb))
    q.drawPolygon(QPolygonF([QPointF(x - tw, y + 2), QPointF(x - 0.6 * tw, y - th), QPointF(x + 0.6 * tw, y - th),
                             QPointF(x + tw, y + 2)]))
    q.drawRect(QRectF(x - 1.0 * tw, y - th - 0.12 * tw, 2.0 * tw, 0.35 * tw))  # galería
    q.drawRect(QRectF(x - 0.45 * tw, y - th - 0.95 * tw, 0.9 * tw, 0.85 * tw))  # linterna
    q.drawPolygon(QPolygonF([QPointF(x - 0.6 * tw, y - th - 0.95 * tw), QPointF(x, y - th - 1.6 * tw),
                             QPointF(x + 0.6 * tw, y - th - 0.95 * tw)]))
    return y - th - 0.55 * tw  # altura de la luz


def _land(w, h, m, y0, night, steel, avail, dpr, black=False):
    """Perfiles del horizonte y el faro; con black, en negro puro y cortados en la orilla (silueta del drop)."""
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    shore = y0 + 0.034 * h
    for k, rgb in enumerate((color.mix(night, steel, 0.55), color.mix(night, (2, 3, 8), 0.5))):
        path = QPainterPath(QPointF(-m, shore if black else h + m))
        for i in range(181):
            x = i / 180
            path.lineTo(-m + x * (w + 2 * m), _ridge_y(k, x, y0, h))
        path.lineTo(w + m, shore if black else h + m)
        q.setBrush(QColor(0, 0, 0) if black else QColor(*rgb))
        q.drawPath(path)
    fx = CAPE * avail
    top = _tower(q, fx, _ridge_y(1, (fx + m) / (w + 2 * m), y0, h), h, (0, 0, 0) if black else (3, 4, 9))
    q.end()
    return pm, (fx, top)


def _scene(win, w, h, c1, light, dpr):
    y0 = storm.HORIZON * h
    night, steel, belly, glow = storm.sky(c1)
    s = {}
    m = 0 if light else round(0.04 * max(w, h))  # margen para la deriva de cámara
    s["m"] = m
    avail = w - win.reserved
    bg, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    sky = QLinearGradient(0, 0, 0, y0)
    sky.setColorAt(0, QColor(*night))
    sky.setColorAt(0.55, QColor(*color.mix(night, steel, 0.55)))
    sky.setColorAt(1, QColor(*color.mix(steel, belly, 0.55)))
    q.fillRect(QRectF(-m, -m, w + 2 * m, y0 + 2 + m), sky)
    ch = 0.56 * h
    far, _ = _cloud_image(5, 5, 0.50, color.mix(night, steel, 0.7), belly, glow, True)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    q.drawImage(QRectF(-m, 0.16 * h, w + 2 * m, ch), far)  # banco lejano, bajo y tenue
    near, lit = _cloud_image(23, 4, 0.45, color.mix(night, (2, 3, 8), 0.4), color.mix(steel, belly, 0.6), glow)
    s["near"] = _cloud_layer(near, w, ch, dpr)
    s["lit"] = _cloud_layer(lit, w, ch, dpr)
    s["mid"] = s["near"].transformed(QTransform.fromScale(-1, 1))  # banco medio: el cercano dado la vuelta
    if m:  # el horizonte y el suelo van en su propia capa (paralaje)
        q.end()
        s["sky"] = bg
        bg, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
        q.translate(m, m)
    # claridad del horizonte y cortinas de agua a lo lejos
    q.drawPixmap(QPointF(0.62 * w - 0.45 * w, y0 - 0.2 * h), _glow_pm(color.mix(belly, glow, 0.35), 0.45 * w, 0.2 * h,
                                                                     130, dpr))
    rnd = random.Random(7)
    for _ in range(5):
        x, ww = rnd.uniform(0, w), rnd.uniform(0.04, 0.11) * w
        g = QLinearGradient(0, 0.4 * h, 0, y0)
        g.setColorAt(0, QColor(*steel, 0))
        g.setColorAt(1, QColor(*belly, 90))
        q.setBrush(g)
        q.drawPolygon(QPolygonF([QPointF(x + 0.06 * w, 0.4 * h), QPointF(x + 0.06 * w + ww, 0.4 * h),
                                 QPointF(x + ww, y0), QPointF(x, y0)]))
    land, s["lamp"] = _land(w, h, m, y0, night, steel, avail, dpr)
    q.drawPixmap(QPointF(-m, -m), land)
    # lago: reflejos del horizonte y unas luces lejanas
    wet = QLinearGradient(0, y0 + 0.02 * h, 0, h)
    wet.setColorAt(0, QColor(*belly, 0))
    wet.setColorAt(0.25, QColor(*belly, 60))
    wet.setColorAt(1, QColor(*belly, 12))
    q.fillRect(QRectF(-m, y0 + 0.02 * h, w + 2 * m, h - y0 + m), wet)
    for _ in range(60 if light else 120):
        t = rnd.random() ** 1.3
        y = y0 + 0.035 * h + t * (h - y0 - 0.035 * h)
        ln = (0.008 + 0.06 * t) * w * (0.4 + rnd.random())
        q.setBrush(QColor(*glow, rnd.randint(16, 60)))
        q.drawRoundedRect(QRectF(rnd.gauss(0.62, 0.2) * w, y, ln, 1.0 + t), 1, 1)
    for _ in range(26):  # luces lejanas y su estela en el lago
        x, y = rnd.uniform(0.04, 0.96) * w, y0 + rnd.uniform(-0.004, 0.022) * h
        warm = (255, 205, 130) if rnd.random() < 0.75 else glow
        q.setBrush(QColor(*warm, rnd.randint(140, 235)))
        q.drawEllipse(QPointF(x, y), 1.4, 1.4)
        ty, alpha = y + 0.012 * h, 120
        for _ in range(rnd.randint(3, 8)):
            ln = rnd.uniform(3, 11)
            q.setBrush(QColor(*warm, alpha))
            q.drawRoundedRect(QRectF(x - ln / 2 + rnd.uniform(-2, 2), ty, ln, 1.4), 0.7, 0.7)
            ty += rnd.uniform(0.008, 0.016) * h
            alpha = round(alpha * 0.8)
    if light:  # nubes quietas, dentro del fondo
        q.drawPixmap(0, 0, s["near"])
    q.end()
    s["bg" if light else "land"] = bg
    s["sil"] = _land(w, h, m, y0, night, steel, avail, dpr, True)[0]
    # contraluz del drop: claridad blanca tras el horizonte (y su reflejo en el lago)
    s["back"] = _glow_pm(color.mix(glow, WHITE, 0.5), 0.7 * w, 0.3 * h, 235, dpr)
    s["sheet"] = _glow_pm(color.mix(glow, WHITE, 0.3), 0.62 * w, 0.42 * h, 210, dpr)
    s["clear"] = _clear(w, h, c1, dpr)
    s["beam"] = _beam_pm(color.mix(glow, (255, 236, 190), 0.6), 0.3 * w, 0.022 * h, dpr)
    s["veil"] = _veil(w, h, avail, dpr)
    s["mirror"] = _mirror(color.mix(c1, WHITE, 0.6), 0.14 * w, h - y0, dpr)
    s["flare"] = _glow_pm(glow, 0.14 * w, 0.14 * h, 170, dpr)
    s["impact"] = _glow_pm(color.mix(c1, WHITE, 0.4), 0.09 * w, 0.075 * h, 190, dpr)
    if not light:
        drop = color.mix(glow, WHITE, 0.3)
        s["rain"] = [_rain_tile(drop, 46, 14, 1.0, 62, dpr, 1), _rain_tile(drop, 11, 34, 1.5, 92, dpr, 2)]
    return s


def _clear(w, h, c1, dpr):
    """Final: se abre un claro en lo alto con estrellas (la franja de la letra queda oscura)."""
    pm, q = _pixmap(w, h, dpr)
    g = QRadialGradient(0.38 * w, 0.0, 0.55 * w)
    g.setColorAt(0, QColor(*storm.sky(c1)[2], 150))
    g.setColorAt(1, QColor(20, 26, 44, 0))
    q.fillRect(QRectF(0, 0, w, 0.5 * h), g)
    rnd = random.Random(31)
    for _ in range(90):
        x, y = rnd.gauss(0.38, 0.2) * w, rnd.random() ** 1.5 * 0.34 * h
        q.setBrush(QColor(255, 255, 255, rnd.randint(60, 200)))
        r = 0.5 + rnd.random() ** 3
        q.drawEllipse(QPointF(x, y), r, r)
    q.end()
    return pm


def _beam_pm(rgb, length, half, dpr):
    """Haz del faro: cuña de luz que se apaga hacia la punta (se gira al pintarlo)."""
    pm, q = _pixmap(length, 2 * half, dpr)
    g = QLinearGradient(0, 0, length, 0)
    g.setColorAt(0, QColor(*rgb, 120))
    g.setColorAt(1, QColor(*rgb, 0))
    q.setBrush(g)
    q.drawPolygon(QPolygonF([QPointF(0, half - 1), QPointF(length, 0), QPointF(length, 2 * half),
                             QPointF(0, half + 1)]))
    q.end()
    return pm


def _veil(w, h, avail, dpr):
    """Velo oscuro suave detrás de la franja de la letra."""
    pm, q = _pixmap(w, h, dpr)
    rx, ry = 0.52 * avail, 0.2 * h
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, QColor(*NIGHT, 235))
    g.setColorAt(0.6, QColor(*NIGHT, 160))
    g.setColorAt(1, QColor(*NIGHT, 0))
    q.translate(avail / 2, storm.MIDDLE * h)
    q.scale(1.0, ry / rx)
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


def _mirror(rgb, width, height, dpr):
    """Reflejo de un rayo en el suelo mojado: columna de trazos quebrados."""
    pm, q = _pixmap(width, height, dpr)
    rnd = random.Random(19)
    y = 0.12 * height
    while y < height:
        t = y / height
        ln = width * (0.08 + 0.5 * t) * rnd.uniform(0.3, 1.0)
        x = width / 2 - ln / 2 + rnd.uniform(-0.12, 0.12) * width
        q.setBrush(QColor(*rgb, round(190 * (1 - 0.7 * t))))
        q.drawRoundedRect(QRectF(x, y, ln, 1.4 + 1.6 * t), 1, 1)
        y += rnd.uniform(3, 7)
    q.end()
    return pm


def _drizzle(p, ry, rx, w, h, rgb, density):
    """Ligera: gotas sueltas (80 por defecto) en lugar de las teselas."""
    lines = []
    for i in range(round(80 * density)):
        x = (i * 0.618034 % 1) * w * 1.1
        y = (i * 0.754877 * h + ry * (560 + 40 * (i % 7))) % (h + 30) - 30
        x -= 0.18 * y + (rx - ry) * 500 % (w * 1.1)
        if x < -40:
            x += w * 1.1
        lines.append(QLineF(x, y, x - 3.2, y + 18))
    p.setOpacity(1.0)
    p.setPen(QPen(QColor(*rgb, 105), 1.2))
    p.drawLines(lines)
    p.setPen(Qt.NoPen)


def _rain(p, st, w, h, k, alpha=1.0, shift=0.0):
    """Cortina de lluvia en tesela; avanza con las fases de lluvia (se para y racha en el drop)."""
    if alpha <= 0.01:
        return
    tile = st["scene"]["rain"][k]
    speed = (520, 1050)[k]
    y = st["rain_y"] * speed + shift
    x = 0.18 * st["rain_x"] * speed + shift
    p.setOpacity(min(1.0, alpha))
    p.drawTiledPixmap(QRectF(0, 0, w, h), tile, QPointF(x % 256, (-y) % 256))


def _splashes(p, now, w, h, rgb, n=16):
    """Gotas que chapotean en el lago: cada una con su ciclo, sale de la posición."""
    y0 = storm.HORIZON * h
    p.setOpacity(1.0)
    p.setBrush(Qt.NoBrush)
    for i in range(n):
        cycle = now * (1.7 + 0.13 * (i % 5)) + i * 0.618
        c, t = int(cycle), cycle % 1
        x = ((c * 0.7548 + i * 0.2) % 1) * w
        y = y0 + (0.05 + 0.15 * ((c * 0.5698 + i * 0.37) % 1)) * h
        r = 2 + 11 * t
        p.setPen(QPen(QColor(*rgb, round(130 * (1 - t))), 1))
        p.drawEllipse(QPointF(x, y), r, r * 0.25)
    p.setPen(Qt.NoPen)


# --- rayos ---

def _bolt_pm(st, key, seed, a, b, rgb, width, light, dpr):
    """(imagen del rayo, esquina) horneado una vez; caché con tope."""
    cache = st.setdefault("bolts", {})
    out = cache.get(key)
    if out is None:
        paths = storm.bolt(seed, *a, *b)
        xs = [x for pts, _ in paths for x, _ in pts]
        ys = [y for pts, _ in paths for _, y in pts]
        pad = 6 * width
        x0, y0 = min(xs) - pad, min(ys) - pad
        pm, q = _pixmap(max(xs) - x0 + pad, max(ys) - y0 + pad, dpr)
        q.translate(-x0, -y0)
        q.setBrush(Qt.NoBrush)
        passes = [(1.0, HOT, 255)] if light else [(8.0, rgb, 24), (4.0, rgb, 58), (2.1, color.mix(rgb, WHITE, 0.4), 150),
                                                  (0.9, HOT, 255)]
        for mult, tint, alpha in passes:
            for pts, k in paths:
                q.setPen(QPen(QColor(*tint, round(alpha * min(1.0, 0.35 + k))), max(1.0, width * mult * k),
                              Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                q.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pts]))
        q.end()
        if len(cache) >= 16:
            del cache[next(iter(cache))]
        out = cache[key] = (pm, QPointF(x0, y0), a, b)
    return out


def _draw_bolt(p, st, baked, state, text, h, mirror=True):
    """El rayo, su nube y su reflejo. Nunca cruza la letra: dentro de `text` + 30 px no se pinta (rampa suave)."""
    pm, at, origin, end = baked
    frac, alpha = state
    dpr = pm.devicePixelRatio()
    vistas.blit(p, st["scene"]["flare"], origin[0], origin[1], 1.0, 0.8 * alpha)  # la nube de donde sale
    pw, ph = pm.width() / dpr, pm.height() / dpr
    x, y0, shown = round(at.x()), round(at.y()), ph * frac
    zone = None if text is None else QRectF(text).adjusted(-30, -30, 30, 30)
    if zone is None or x > zone.right() or x + pw < zone.left():
        p.setOpacity(alpha)
        p.drawPixmap(QRectF(x, y0, pw, shown), pm, QRectF(0, 0, pm.width(), shown * dpr))
    else:  # por franjas, con rampa suave: el trazo se esconde tras la letra, sin caja de bordes duros
        ramp = 0.06 * h
        for k in range(0, int(shown), 6):
            sh = min(6, shown - k)
            y = y0 + k + sh / 2
            away = max(zone.top() - y, y - zone.bottom(), 0)
            a = alpha * min(1.0, away / ramp)
            if a > 0.01:
                p.setOpacity(a)
                p.drawPixmap(QRectF(x, y0 + k, pw, sh), pm, QRectF(0, k * dpr, pm.width(), sh * dpr))
    if mirror:
        m = st["scene"]["mirror"]
        p.setOpacity(alpha * frac)
        p.drawPixmap(QPointF(end[0] - m.width() / dpr / 2, storm.HORIZON * h), m)


def _drop_bolts(win, st, p, now, w, h, c1, light, dpr, text):
    """Los 3 rayos del drop caen detrás del horizonte (la silueta los tapa abajo)."""
    age = now - win.drop_t
    if not 0 <= age < storm.DROP_AT[-1] + storm.BOLT_LIFE:
        return
    avail = w - win.reserved
    seed = int(win.drop_t * 1000) % 100000
    for k, (at, x) in enumerate(zip(storm.DROP_AT, (0.17, 0.83, 0.5))):
        state = storm.bolt_state(age - at)
        if state:
            end = x * avail + (((seed + 37 * k) % 100) - 50) / 100 * 0.1 * avail, (storm.HORIZON + 0.01) * h
            baked = _bolt_pm(st, ("drop", seed, k), seed + k, (x * avail + (0.06 - 0.06 * k) * avail, 0.02 * h), end,
                             c1, max(1.6, h / 260), light, dpr)
            _draw_bolt(p, st, baked, state, text, h, False)


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setWeight(QFont.Bold)
        f.setPixelSize(max(8, round(px)))
        st[key] = f
    return f


def _pad(px):
    """Margen del pixmap de palabra: las tildes de las mayúsculas (Á, Ñ) caben enteras."""
    return max(6, math.ceil(0.22 * px))


def _word_pm(st, text, px, rgb, dpr, force=True):
    """Palabra con sombra para separarla de las nubes y los rayos; caché con tope (sale la más antigua).

    Sin force (prehorneado) devuelve None si este fotograma ya horneó BAKES palabras.
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setFont(font)
    base = QPointF(pad, pad + fm.ascent())
    off = max(1.0, px * 0.035)
    q.setPen(QColor(0, 0, 8, 65))
    for dx, dy in ((-off, 0), (off, 0), (0, -off), (0, 2 * off), (off, off), (-off, off)):
        q.drawText(base + QPointF(dx, dy), text)
    q.setPen(QColor(*rgb))
    q.drawText(base, text)
    q.end()
    while len(cache) >= 90:
        del cache[next(iter(cache))]
    cache[key] = pm
    return pm


def _strikes(win, st):
    """Palabras con rayo de toda la canción, una vez (así el tope de destellos vale también entre líneas)."""
    out = st.get("strikes")
    if out is None or st.get("strikes_of") is not win.lines:
        seq = []
        for idx in range(len(win.lines)):
            seq += [((idx, i), t) for i, t in enumerate(lyrics.word_times(win.lines, idx)) if not _is_bg(win, idx, i)]
        out = st["strikes"] = storm.strikes(seq)
        st["strikes_of"] = win.lines
    return out


def _is_bg(win, idx, i):
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    return bool(model and i < len(model["words"]) and model["words"][i][3])


def _filtered(win, st):
    """(índices, inicios, finales) de las líneas con letra, una vez por letra; ends[i] = fin o inicio de la siguiente."""
    f = st.get("filtered")
    if f is None or f[0] is not win.lines:
        idx = [i for i, ln in enumerate(win.lines) if lyrics.words(ln[1])]
        times = [win.lines[i][0] for i in idx]
        ends = []
        for i in idx:
            model = win.model[i] if 0 <= i < len(win.model) else None
            nxt = win.lines[i + 1][0] if i + 1 < len(win.lines) else win.lines[i][0] + 6
            ends.append(model["end"] if model and model.get("end", 0) > win.lines[i][0] else nxt)
        flashes = storm.strikes(list(enumerate(times)))  # relámpagos de cambio de línea: ≤ 3 por segundo
        # para el cruce, la vieja «acaba» como tarde 0,2 s antes de la nueva: así ya se ha ido cuando entra
        xends = [min(e, times[k + 1] - storm.LEAVE) if k + 1 < len(times) else e for k, e in enumerate(ends)]
        f = st["filtered"] = (win.lines, idx, times, ends, flashes, xends)
    return f[1:]


def _line(win, st, idx, end, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: palabras, colores, sitios y tiempos (las imágenes, aparte)."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, c1, dpr)
    out = cache.get(key)
    if out is not None:
        return out
    while len(cache) >= 6:  # sale la más antigua, nunca todas
        del cache[next(iter(cache))]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    glow = c2 if agent == "v2" else c1
    start = win.lines[idx][0]
    times = lyrics.word_times(win.lines, idx)
    bgs = [_is_bg(win, idx, i) for i in range(len(words))]
    avail = w - win.reserved
    px = storm.SIZE * h
    while True:  # como mucho 2 filas, partidas cerca del 55 % y sin palabra huérfana; si no, letra más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * (0.72 if b else 1.0) for x, b in zip(words, bgs)]
        space = 0.27 * px
        rows = vinyl.split_rows(widths, space, 0.86 * avail)
        if rows is not None or px <= storm.SIZE_MIN * h:
            break
        px = max(storm.SIZE_MIN * h, px * 0.92)
    widest = max(widths, default=0)
    fit = min(1.0, 0.9 * avail / widest) if widest else 1.0  # una palabra enorme se encoge
    widths = [x * fit for x in widths]
    if rows is None:
        rows = kinetic.wrap(widths, space, 0.9 * avail)
    lh = 1.12 * px
    pad = _pad(px)
    ph0 = fm.height() + 2 * pad
    y = storm.MIDDLE * h - lh * len(rows) / 2
    boxes = [None] * len(words)
    for row in rows:
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            s = fit * (0.72 if bgs[i] else 1.0)
            pw, ph = (widths[i] / s + 2 * pad) * s, ph0 * s
            base = y + lh - 0.2 * px  # línea base de la fila
            boxes[i] = QRectF(x + widths[i] / 2 - pw / 2, base - (pad + fm.ascent()) * s - (0.04 * px if bgs[i] else 0),
                              pw, ph)
            x += widths[i] + space
        y += lh
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    tints = (storm.PEND, glow, HOT)
    out = cache[key] = {"idx": idx, "px": px, "words": words, "tints": tints, "boxes": boxes, "times": times,
                        "ends": ends, "bgs": bgs, "glow": glow, "start": start}
    area = QRectF()
    for box in boxes:
        if box is not None:
            area = area.united(box.adjusted(pad, pad, -pad, -pad))
    out["area"] = area.toAlignedRect()
    return out


def _pm(st, L, i, k, dpr, force=True):
    return _word_pm(st, L["words"][i], L["px"], L["tints"][k], dpr, force)


def _prebake(st, L, dpr):
    """Hornea con lo que sobre del presupuesto las palabras de la línea siguiente."""
    for k in (0, 1, 2):
        for i in range(len(L["words"])):
            if _pm(st, L, i, k, dpr, False) is None:
                return


def _bolts(win, st, p, pos, now, w, h, L, light, dpr):
    """El rayo de cada palabra que acaba de empezar: cae hasta encima de la línea, sin cruzar la letra."""
    if 0 <= now - win.drop_t < storm.DROP_QUIET:
        return
    hit = _strikes(win, st)
    top = L["area"].top() - 0.16 * L["px"]
    for i, t in enumerate(L["times"][:len(L["boxes"])]):
        state = storm.bolt_state(pos - t)
        if not state or (L["idx"], i) not in hit or L["boxes"][i] is None:
            continue
        box = L["boxes"][i]
        rnd = random.Random(L["idx"] * 131 + i)
        end = box.center().x() + rnd.uniform(-0.2, 0.2) * box.width() * 0.6, top
        start = end[0] + rnd.choice((-1, 1)) * rnd.uniform(0.04, 0.16) * w, 0.03 * h
        start = max(0.04 * w, min(w - win.reserved - 0.04 * w, start[0])), start[1]
        baked = _bolt_pm(st, (L["idx"], i, w, h, win.reserved, L["glow"], dpr), L["idx"] * 977 + i, start, end,
                         L["glow"], max(1.4, h / 330), light, dpr)
        _draw_bolt(p, st, baked, state, None, h, False)


def _impact(p, st, pos, L, alpha):
    """Fogonazo local y chispas donde cae el rayo (encima de la línea)."""
    hit = st["strikes"] if "strikes" in st else ()
    cy = L["area"].top() - 0.16 * L["px"]
    for i, t in enumerate(L["times"][:len(L["boxes"])]):
        tw = pos - t
        if not 0 <= tw < 0.4 or (L["idx"], i) not in hit or L["boxes"][i] is None:
            continue
        box = L["boxes"][i]
        k = (1 - tw / 0.4) * alpha
        cx = box.center().x()
        vistas.blit(p, st["scene"]["impact"], cx, cy, 1.0, 0.6 * k * k)
        rnd = random.Random(L["idx"] * 59 + i)
        p.setOpacity(k)
        p.setPen(QPen(QColor(*HOT), 1.6, Qt.SolidLine, Qt.RoundCap))
        for _ in range(9):
            vx, vy = rnd.uniform(-1, 1) * L["px"] * 2.2, -rnd.uniform(0.3, 1.3) * L["px"]
            a, b = tw, max(0.0, tw - 0.04)
            p.drawLine(QPointF(cx + vx * a, cy + vy * a + 4.5 * L["px"] * a * a),
                       QPointF(cx + vx * b, cy + vy * b + 4.5 * L["px"] * b * b))
        p.setPen(Qt.NoPen)


def _arc(p, L, box, i, tw, light, alpha):
    """Arco eléctrico blanco bajo la palabra que suena."""
    pad = _pad(L["px"]) + 2
    x0, x1 = box.left() + pad, box.right() - pad
    y = box.bottom() - _pad(L["px"]) + 0.08 * L["px"]
    ys = storm.arc(L["idx"] * 7919 + i * 613 + int(tw / storm.ARC_STEP))
    grow = min(1.0, tw / 0.1)
    n = len(ys) - 1
    poly = QPolygonF([QPointF(x0 + (x1 - x0) * grow * k / n, y + v * 0.07 * L["px"]) for k, v in enumerate(ys)])
    p.setOpacity(alpha)
    p.setBrush(Qt.NoBrush)
    for width, rgb, a in (((2.0, HOT, 255),) if light else ((7.0, L["glow"], 80), (3.2, L["glow"], 190),
                                                            (1.3, HOT, 255))):
        p.setPen(QPen(QColor(*rgb, a), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(poly)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*HOT))
    for end in (poly.at(0), poly.at(n)):
        p.drawEllipse(end, 2.4, 2.4)


def _scaled(box, s, dy):
    cx, cy = box.center().x(), box.center().y() + dy
    return QRectF(cx - box.width() * s / 2, cy - box.height() * s / 2, box.width() * s, box.height() * s)


def _words(win, st, p, pos, L, light, dpr, line_a, age):
    """La línea que entra o suena: entrada escalonada (+0,2 em, out_quint) × alfa del cruce."""
    cur = None
    n = len(L["boxes"])
    for i, box in enumerate(L["boxes"][:len(L["times"])]):
        if box is None:
            continue
        dy_em, ea = storm.enter(age, i, n)
        la = line_a * ea
        if la <= 0.005:
            continue
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        a, heat = storm.word(tw, dur)
        r = _scaled(box, storm.scale(tw, dur), dy_em * L["px"])
        if tw < 0:
            pm = _pm(st, L, i, 0, dpr)
            p.setOpacity(a * la)
            p.drawPixmap(r, pm, QRectF(pm.rect()))
            continue
        tint = _pm(st, L, i, 1, dpr)
        is_cur = tw < dur and not L["bgs"][i]
        if is_cur:
            cur = (i, tw, r)
            if not light:
                p.setOpacity(1.0)
                win.finish.draw_bloom(p, tint, r, L["glow"], (0.55 + 0.45 * heat) * la, 1.1)
        p.setOpacity(a * la * (0.85 if L["bgs"][i] else 1.0))
        p.drawPixmap(r, tint, QRectF(tint.rect()))
        if heat > 0.01:
            hot = _pm(st, L, i, 2, dpr)
            p.setOpacity(heat * la)
            p.drawPixmap(r, hot, QRectF(hot.rect()))
    if cur:
        _arc(p, L, cur[2], cur[0], cur[1], light, line_a)


def _washed(st, p, L, a_old, dpr):
    """La línea vieja: la lluvia la estira y se la lleva hacia abajo, toda a la vez ((1−t)² del cruce)."""
    dy, stretch = storm.wash(a_old)
    for i, box in enumerate(L["boxes"]):
        if box is None:
            continue
        pm = _word_pm(st, L["words"][i], L["px"], L["tints"][1], dpr, True)
        p.setOpacity(storm.SUNG * a_old * a_old)  # se apaga antes que el cruce: nunca se lee bajo la nueva
        p.drawPixmap(QRectF(box.x(), box.y() + dy * L["px"], box.width(), box.height() * stretch), pm,
                     QRectF(pm.rect()))


def _beat_count(win, st):
    """Golpes contados (para el rayo de fondo cada 4 golpes del estribillo)."""
    if win.beat_t != st.get("beat_seen"):
        st["beat_seen"] = win.beat_t
        st["beats"] = st.get("beats", 0) + 1
    return st.get("beats", 0)


def _far_bolt(win, st, p, now, w, h, c1, light, dpr, text, sc, off):
    """Estribillo: cada 4 golpes cae un rayo lejano en un lado, del cielo a detrás del horizonte."""
    n = _beat_count(win, st)
    if sc["far_bolts"] and n % 4 == 0 and st.get("far_n") != n:
        st["far_n"], st["far_t"] = n, win.beat_t
    age = now - st.get("far_t", -1e9)
    state = storm.bolt_state(age)
    if not state or 0 <= now - win.drop_t < storm.DROP_QUIET:
        return
    k = st["far_n"] // 4
    x = (0.07 + 0.1 * (k % 3)) if k % 2 else (0.93 - 0.1 * (k % 3))
    avail = w - win.reserved
    ox, oy = off(0.6)
    baked = _bolt_pm(st, ("far", k % 6, w, h), 5000 + k % 6, (x * avail + 0.03 * avail, 0.2 * h),
                     (x * avail, (storm.HORIZON + 0.01) * h), color.mix(c1, (150, 150, 170), 0.3), max(1.0, h / 520),
                     light, dpr)
    p.save()
    p.translate(ox, oy)
    _draw_bolt(p, st, baked, (state[0], 0.55 * state[1]), text, h, False)
    p.restore()


def _cross(win, st, pos):
    """Cruce de líneas del fotograma (arc.pair/crossfade/seek_fade): una vez por fotograma."""
    idx, times, ends, flashes, xends = _filtered(win, st)
    if not times:
        return None
    old, new = arc.pair(times, xends, pos)
    if new < 0:
        return None
    if old >= 0:
        a_old, a_new = arc.crossfade(pos, xends[old], times[new])
        t_in = arc.cross_start(xends[old], times[new])
        if times[new] - xends[old] >= 12:  # instrumental: la escena sin letra hasta que llegue la nueva
            t_in = times[new] - 0.25
            a_new *= effects.smooth((pos - t_in) / 0.2)
    else:
        a_old, a_new, t_in = 0.0, 1.0, times[new] - 0.25
    if new == len(times) - 1:  # la última línea se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    return {"idx": idx, "times": times, "ends": ends, "old": old, "new": new, "a_old": a_old, "a_new": a_new,
            "t_in": t_in, "flash": new in flashes and new > 0}


def _solo(p, s, h, avail, rgb, light):
    """Sin letra: carátula redonda en un claro de las nubes; a los lados, cortinas de lluvia según los niveles."""
    side = min(0.26 * h, 0.30 * avail)
    pm = s.cover(round(side))
    r = side / 2 * (1 + 0.025 * s.beat)
    cx, cy = avail / 2, 0.23 * h
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.setPen(Qt.NoPen)
    g = QRadialGradient(cx, cy, 2.1 * r)  # el claro
    g.setColorAt(0.4, QColor(*color.mix(rgb, WHITE, 0.4), 150))
    g.setColorAt(1, QColor(*rgb, 0))
    p.setBrush(g)
    p.drawEllipse(QPointF(cx, cy), 2.1 * r, 2.1 * r)
    n = 6 if light else 12
    step = min(0.022 * h, (avail / 2 - 1.3 * r) / n)
    top = cy - 0.8 * r
    for i, v in enumerate(s.levels(n)):
        tall = (0.02 + 0.24 * v) * h
        for sign in (-1, 1):
            x = cx + sign * (1.3 * r + i * step)
            line = QLinearGradient(0, top, 0, top + tall)
            line.setColorAt(0, QColor(*rgb, 0))
            line.setColorAt(1, QColor(*color.mix(rgb, WHITE, 0.55), 230))
            p.setPen(QPen(line, max(1.5, 0.004 * h), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, top), QPointF(x - 0.12 * tall, top + tall))
    clip = QPainterPath()
    clip.addEllipse(QPointF(cx, cy), r, r)
    p.save()
    p.setClipPath(clip)
    p.drawPixmap(QRectF(cx - r, cy - r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(*color.mix(rgb, WHITE, 0.6), 220), max(2.0, 0.005 * h)))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "storm")
    st["baked"] = 0
    light = win.quality.light
    c1, c2 = storm.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, dpr, win.reserved, c1, light)
    if st.get("key") != key:
        st["key"] = key
        st["scene"] = _scene(win, w, h, c1, light, dpr)
        st.pop("bolts", None)
    s = st["scene"]
    glow = storm.sky(c1)[3]
    pos = win.position()
    a = arc.read(win, st, now, pos)
    sig = storm.signature(now - win.drop_t)
    sc = storm.scene(a.lift, a.chorus, a.drop, a.beat * (0.25 + 0.75 * a.lift), a.outro)
    last = st.get("last", pos)
    st["phase"] = storm.advance(st.get("phase", 0.0), last, pos, sc["speed"])
    rs = sig["rain"] * (1 + 0.5 * a.energy)  # la lluvia se para en la recogida del drop y racha en la cola
    st["rain_y"] = storm.advance(st.get("rain_y", 0.0), last, pos, rs)
    st["rain_x"] = storm.advance(st.get("rain_x", 0.0), last, pos, rs * (1 + 4 * sig["gust"]))
    st["last"] = pos
    phase = st["phase"]
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setPen(Qt.NoPen)
    cx = None if win.snap and win.snap["ad"] else _cross(win, st, pos)
    line_age = pos - cx["times"][cx["new"]] if cx and cx["new"] > 0 else 1e9
    text = None
    if cx and cx["a_new"] > 0.01:
        n = cx["new"]
        text = _line(win, st, cx["idx"][n], cx["ends"][n], w, h, c1, c2, dpr)["area"]
    if light:
        def off(depth):
            return 0.0, 0.0
        p.drawPixmap(0, 0, s["bg"])
    else:
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        side = max(w, h)
        quake = storm.shake(now - win.drop_t - 0.12, 0.006) + storm.shake(line_age, 0.003)  # trueno del drop y del verso

        def off(depth):
            return (dx * depth + quake * depth) * side, dy * depth * side
        m = s["m"]
        z = min(zoom, 1.04)
        ox, oy = off(0.25)
        W, H = w + 2 * m, h + 2 * m
        p.drawPixmap(QRectF(w / 2 + ox - W * z / 2, h / 2 + oy - H * z / 2, W * z, H * z), s["sky"],
                     QRectF(s["sky"].rect()))
        if sig["lit"] > 0.01:  # relámpago de lámina: el cielo se enciende detrás de las nubes (quedan a contraluz)
            ox, oy = off(0.3)
            vistas.blit(p, s["sheet"], 0.5 * w + ox, 0.2 * h + oy, 1.0, 2.2 * sig["lit"])
        for name, depth, speed, alpha in (("mid", 0.4, 5, 0.55), ("near", 0.55, 9, 1.0)):  # bancos que derivan
            ox, oy = off(depth)
            x = -((phase * speed) % w) + ox
            y = oy + (0.03 * h if name == "mid" else 0)
            p.setOpacity(alpha * (1 - 0.15 * sig["gather"]))
            for k in ((-1, 0, 1) if x > 0 else (0, 1)):
                p.drawPixmap(QPointF(round((x + k * w) * dpr) / dpr, y), s[name])
        p.setOpacity(1.0)
    if win.beat_t - st.get("beat", -1e9) >= storm.MIN_GAP:  # tope de destellos por segundo
        st["beat"] = win.beat_t
    lit = 0.5 * sc["lit"] * storm.glow(now - st.get("beat", -1e9)) + sig["lit"]  # golpe flojo; el drop, fuerte
    if lit > 0.005:
        p.setOpacity(min(1.0, lit))
        ox, oy = off(0.55)
        x = 0 if light else -((phase * 9) % w) + ox
        if not light:  # Alta: la luz se suma (las nubes se encienden por dentro)
            p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.drawPixmap(QPointF(x, oy), s["lit"])
        if x:
            p.drawPixmap(QPointF(x + w, oy), s["lit"])
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if sc["clear"] > 0.01:
        p.setOpacity(sc["clear"])
        p.drawPixmap(0, 0, s["clear"])
    if not light:
        _far_bolt(win, st, p, now, w, h, c1, light, dpr, text, sc, off)
    _drop_bolts(win, st, p, now, w, h, c1, light, dpr, text)  # detrás del horizonte
    ox, oy = off(0.6)
    m = s["m"]
    if not light:
        p.setOpacity(1.0)
        p.drawPixmap(QPointF(ox - m, oy - m), s["land"])
    if sig["back"] > 0.01:  # contraluz: el cielo del horizonte se enciende y el lago lo refleja
        p.setOpacity(min(1.0, sig["back"]))
        vistas.blit(p, s["back"], 0.55 * w + ox, storm.HORIZON * h + oy, 1.0, sig["back"])
    if sig["sil"] > 0.01:  # horizonte y faro en negro puro
        p.setOpacity(sig["sil"])
        p.drawPixmap(QPointF(ox - m, oy - m), s["sil"])
    fx, fy = s["lamp"][0] + ox, s["lamp"][1] + oy
    on = 1 - sig["sil"]
    if not light and on > 0.01:  # el faro: su haz barre el horizonte
        ang = storm.beam(pos)
        toward = 0.5 + 0.5 * math.cos(ang - math.pi / 2)
        p.save()
        p.translate(fx, fy)
        p.scale(math.cos(ang), 1.0)
        p.setOpacity(on * sc["beam"] * (0.35 + 0.65 * toward))
        bm = s["beam"]
        p.drawPixmap(QPointF(0, -bm.height() / dpr / 2), bm)
        p.restore()
    if on > 0.01:
        p.setOpacity(on * (0.6 + 0.4 * (0.5 + 0.5 * math.cos(storm.beam(pos) - math.pi / 2))))
        p.setBrush(QColor(255, 236, 190))
        p.drawEllipse(QPointF(fx, fy), 2.0, 2.0)
    p.setOpacity(1.0)
    # fogonazos de pantalla: el del drop (2 fotogramas, ≤ 0,18) o el del cambio de línea (≤ 3 por segundo)
    f = sig["flash"] or (storm.flash(line_age) if cx and cx["flash"] and not 0 <= now - win.drop_t < storm.SIGN
                         else 0.0)
    if f > 0.005:
        if light:  # Ligera: sin modo Plus a pantalla completa
            p.setOpacity(0.7 * f)
            p.fillRect(QRectF(0, 0, w, h), QColor(*glow))
            p.setOpacity(1.0)
        else:
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.fillRect(QRectF(0, 0, w, h), QColor(*color.mix(glow, WHITE, 0.4), round(255 * f)))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    drop_rgb = color.mix(glow, WHITE, 0.3)
    dens = 1 + 0.4 * a.beat  # golpe: un canal fuerte, la densidad de la lluvia
    if light:
        _drizzle(p, st["rain_y"], st["rain_x"], w, h, drop_rgb, min(1.4, (0.6 + 0.4 * sc["rain"]) * dens))
    else:
        _rain(p, st, w, h, 0, sc["rain"] * dens)
        _splashes(p, pos, w, h, drop_rgb, round(16 * dens))
        if text is not None:
            p.setOpacity(sc["veil"])
            p.drawPixmap(0, 0, s["veil"])
    s = vistas.solo(win, now)
    if s:
        _solo(p, s, h, w - win.reserved, glow, light)
    _text(win, st, p, now, w, h, c1, c2, light, dpr, cx)
    if not light:
        _rain(p, st, w, h, 1, (0.25 + 0.75 * sc["pour"]) * dens)
        _rain(p, st, w, h, 1, sc["pour"], 97.0)  # aguacero: una segunda cortina desfasada
    p.setOpacity(1.0)


def _text(win, st, p, now, w, h, c1, c2, light, dpr, cx):
    p.setOpacity(1.0)
    message = color.legible(c1, NIGHT)
    if vistas.status(win, p, message):
        return
    if cx is None:
        return win._message(p, "♪", rgb=message)
    pos = win.position()
    idx, times, ends = cx["idx"], cx["times"], cx["ends"]
    old, new = cx["old"], cx["new"]
    if old >= 0 and cx["a_old"] > 0.01:  # la vieja reutiliza sus pixmaps (ya horneados)
        _washed(st, p, _line(win, st, idx[old], ends[old], w, h, c1, c2, dpr), cx["a_old"], dpr)
    if cx["a_new"] > 0.005:
        L = _line(win, st, idx[new], ends[new], w, h, c1, c2, dpr)
        _bolts(win, st, p, pos, now, w, h, L, light, dpr)
        _impact(p, st, pos, L, cx["a_new"])
        _words(win, st, p, pos, L, light, dpr, cx["a_new"], pos - cx["t_in"])
    if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
        _prebake(st, _line(win, st, idx[new + 1], ends[new + 1], w, h, c1, c2, dpr), dpr)

"""Eclipse (pintura): noche de eclipse sobre un desierto; una luna negra con corona se desliza detrás de la palabra.

Orden: cielo con estrellas y Vía Láctea (lejos, ×0,25) → amanecer del final → sierra lejana (×0,4) → crepúsculo
del horizonte y desierto con su perfil encendido (×0,6) → polvo solar (×1,3) → velo tras la letra → corona y luna
→ línea vieja → línea nueva.
Arco: estrofa con corona pequeña y penumbra; estribillo con dos coronas de serpentinas que giran en sentidos
opuestos y el perfil encendido; drop con el anillo de diamante; final con la luna apartándose y el cielo aclarando.
Horneado repartido: el cielo en el primer fotograma y una capa por fotograma después (todo listo en ~12
fotogramas); al cambiar de carátula se siguen pintando las capas viejas hasta tener las nuevas, y no se hornea
durante un drop ni en la subida de un estribillo si hay con qué pintar.
Ligera: un solo fondo quieto, sin halo, sin giro de rayos, sin suavizado ni modo Plus; misma letra y mismo drop.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import arc, color, lyrics, vinyl, vistas
from . import eclipse as ecl

WHITE = ecl.WHITE
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, math.ceil(w * dpr)), max(1, math.ceil(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _bounded(cache, cap):
    while len(cache) >= cap:
        cache.pop(next(iter(cache)))


def _margin(w, h):
    return math.ceil(0.04 * max(w, h))


# --- capas del escenario (horneadas) ---

def _sky(w, h, avail, tint, dpr):
    """Capa lejana con margen: noche, leve luz del eclipse, Vía Láctea en diagonal y estrellas."""
    m = _margin(w, h)
    W, H = w + 2 * m, h + 2 * m
    pm, q = _pixmap(W, H, dpr)
    q.fillRect(QRectF(0, 0, W, H), _c(ecl.NIGHT))
    z = QLinearGradient(0, 0, 0, H)  # cielo de eclipse: cenit índigo, no negro de noche
    z.setColorAt(0, _c((16, 14, 38)))
    z.setColorAt(0.55, _c((6, 6, 14)))
    z.setColorAt(1, _c((10, 7, 10)))
    q.fillRect(QRectF(0, 0, W, H), z)
    g = QRadialGradient(m + avail / 2, m + ecl.TEXT_Y * h, 0.75 * max(avail, h))
    g.setColorAt(0, _c(color.mix(ecl.NIGHT, tint, 0.10)))
    g.setColorAt(1, _c(ecl.NIGHT, 0))
    q.fillRect(QRectF(0, 0, W, H), g)
    rnd = random.Random(7)
    band = color.mix(tint, WHITE, 0.7)
    for k in range(14):  # nubes de la Vía Láctea (dos tonos: blanco frío y un poco de la corona)
        u = (k + rnd.random()) / 14
        x, y = u * W, (0.08 + 0.55 * (1 - u) + 0.05 * math.sin(k * 1.7)) * H
        rad = (0.07 + 0.07 * rnd.random()) * W
        g = QRadialGradient(x, y, rad)
        g.setColorAt(0, _c(band if k % 3 else (200, 210, 235), 16 + 10 * rnd.random()))
        g.setColorAt(1, _c(band, 0))
        q.setBrush(g)
        q.drawEllipse(QPointF(x, y), rad, rad)
    for k in range(520):
        x, y = rnd.random() * W, rnd.random() * 0.86 * H
        near = math.exp(-((y / H - (0.08 + 0.55 * (1 - x / W))) / 0.12) ** 2)  # más densas en la banda
        if rnd.random() > 0.45 + 0.55 * near:
            continue
        r = 0.4 + 1.1 * rnd.random() ** 3
        q.setBrush(_c(color.mix(WHITE, (170, 190, 255) if k % 4 else tint, 0.3 * rnd.random()),
                      40 + 200 * rnd.random() ** 2))
        q.drawEllipse(QPointF(x, y), r, r)
    vx, vy = m + 0.5 * avail + 0.16 * w, m + 0.24 * h  # Venus, el único «planeta» que se ve en pleno eclipse
    vg = QRadialGradient(vx, vy, 9)
    vg.setColorAt(0, _c(WHITE))
    vg.setColorAt(0.25, _c((255, 248, 225), 200))
    vg.setColorAt(1, _c((255, 240, 210), 0))
    q.setBrush(vg)
    q.drawEllipse(QPointF(vx, vy), 9, 9)
    for k in range(12):  # unas pocas brillantes con destello en cruz
        x, y = rnd.random() * W, rnd.random() * 0.7 * H
        q.setBrush(_c(WHITE, 230))
        q.drawEllipse(QPointF(x, y), 1.4, 1.4)
        for dx, dy in ((6, 0.5), (0.5, 6)):
            q.setBrush(_c(WHITE, 60))
            q.drawRect(QRectF(x - dx, y - dy, 2 * dx, 2 * dy))
    q.end()
    return pm


def _ridge_pts(fn, W, H, n=120):
    return [QPointF(k / n * W, fn(k / n) * H) for k in range(n + 1)]


def _far(w, h, tint, dpr):
    """Sierra lejana, azulada y apenas encendida por el crepúsculo (perspectiva aérea)."""
    m = _margin(w, h)
    W, H = w + 2 * m, h + 2 * m
    pm, q = _pixmap(W, H, dpr)
    g = QLinearGradient(0, 0.76 * H, 0, 0.9 * H)
    g.setColorAt(0, _c(color.mix((22, 22, 32), tint, 0.12)))
    g.setColorAt(1, _c((9, 9, 13)))
    q.setBrush(g)
    q.drawPolygon(QPolygonF(_ridge_pts(ecl.far_ridge_y, W, H) + [QPointF(W, H), QPointF(0, H)]))
    q.end()
    return pm


def _land(w, h, dpr):
    """Desierto en silueta, con un leve degradado y matas sueltas en la cresta."""
    m = _margin(w, h)
    W, H = w + 2 * m, h + 2 * m
    pm, q = _pixmap(W, H, dpr)
    g = QLinearGradient(0, 0.78 * H, 0, H)
    g.setColorAt(0, _c((10, 9, 11)))
    g.setColorAt(1, _c((3, 3, 4)))
    q.setBrush(g)
    q.drawPolygon(QPolygonF(_ridge_pts(ecl.ridge_y, W, H) + [QPointF(W, H), QPointF(0, H)]))
    q.setBrush(_c((4, 4, 5)))
    for k in range(18):  # matas y cactus diminutos sobre el perfil
        u = (k * 0.6180339 + 0.07) % 1.0
        x, y = u * W, ecl.ridge_y(u) * H
        hh = (0.004 + 0.008 * ((k * 0.37) % 1.0)) * H
        if k % 4 == 0:  # saguaro
            q.drawRoundedRect(QRectF(x - 1.5, y - 2.2 * hh, 3, 2.2 * hh + 2), 1.5, 1.5)
            q.drawRoundedRect(QRectF(x - 6, y - 1.5 * hh, 2.5, 0.8 * hh), 1.2, 1.2)
            q.drawRect(QRectF(x - 6, y - 0.9 * hh, 6, 2))
        else:
            q.drawEllipse(QPointF(x, y), 1.6 * hh, hh)
    q.end()
    return pm


def _rim(w, h, tint, dpr):
    """Perfil encendido del desierto: línea de luz sobre la cresta."""
    m = _margin(w, h)
    W, H = w + 2 * m, h + 2 * m
    pm, q = _pixmap(W, H, dpr)
    q.setBrush(Qt.NoBrush)
    pts = QPolygonF(_ridge_pts(ecl.ridge_y, W, H))
    for width, a, f in ((9, 26, 0.3), (4, 70, 0.4), (1.6, 230, 0.6)):
        q.setPen(QPen(_c(color.mix(tint, WHITE, f), a), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.drawPolyline(pts)
    q.end()
    return pm


def _glow(w, h, tint, dpr):
    """Crepúsculo de 360° del eclipse: banda de luz sobre el horizonte, del color de la corona."""
    m = _margin(w, h)
    W, H = w + 2 * m, h + 2 * m
    pm, q = _pixmap(W, H, dpr)
    g = QLinearGradient(0, 0.58 * H, 0, 0.9 * H)
    g.setColorAt(0, _c(tint, 0))
    g.setColorAt(0.6, _c(color.mix(tint, (255, 140, 50), 0.5), 80))  # atardecer de 360°: firma del eclipse
    g.setColorAt(1, _c(color.mix((255, 170, 90), WHITE, 0.25), 170))
    q.fillRect(QRectF(0, 0.58 * H, W, 0.32 * H), g)
    q.end()
    return pm


def _dawn(w, h, dpr):
    """Final: el cielo aclara a azul pizarra con el horizonte rosado (oscuro en la franja de la letra)."""
    pm, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, _c((44, 58, 84), 200))
    g.setColorAt(0.5, _c((22, 28, 40), 150))
    g.setColorAt(0.82, _c((120, 86, 96), 190))
    g.setColorAt(1, _c((60, 50, 60), 200))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.end()
    return pm


def _veil(w, h, avail, dpr):
    """Velo oscuro suave detrás de la franja de la letra (elipse difuminada)."""
    pm, q = _pixmap(w, h, dpr)
    rx, ry = 0.55 * avail, 0.2 * h
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, _c(ecl.NIGHT, 255))
    g.setColorAt(0.6, _c(ecl.NIGHT, 190))
    g.setColorAt(1, _c(ecl.NIGHT, 0))
    q.translate(avail / 2, ecl.TEXT_Y * h)
    q.scale(1.0, ry / rx)
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


def _still(w, h, avail, tint, dpr):
    """Ligera: cielo, sierra, desierto y velo en un solo fondo quieto."""
    pm, q = _pixmap(w, h, dpr)
    m = _margin(w, h)
    for layer, a in ((_sky(w, h, avail, tint, dpr), 1.0), (_far(w, h, tint, dpr), 1.0),
                     (_glow(w, h, tint, dpr), 0.5), (_land(w, h, dpr), 1.0)):
        q.setOpacity(a)
        q.drawPixmap(QPointF(-m, -m), layer)
    q.setOpacity(0.4)
    q.drawPixmap(QPointF(0, 0), _veil(w, h, avail, dpr))
    q.end()
    return pm


# --- corona, luna, serpentinas y diamante (horneados a tamaño máximo; se pintan escalados) ---

def _corona(r, tint, peak, dpr):
    """Corona sin disco (lado 2·CORONA·r): anillo blanco caliente y halo del color de la carátula."""
    R = ecl.CORONA * r
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    q.translate(R, R)
    rim = color.mix(tint, WHITE, 0.45)
    g = QRadialGradient(0, 0, R)
    f = 1 / ecl.CORONA
    for at, rgb, a in ((0, tint, 0), (f * 0.85, tint, peak * 0.3), (f * 0.98, rim, peak), (f * 1.04, rim, peak),
                       (f * 1.14, tint, peak * 0.6), (f * 1.45, tint, peak * 0.36), (f * 1.85, tint, peak * 0.13),
                       (1.0, tint, 0)):
        g.setColorAt(at, _c(rgb, 255 * a))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), R, R)
    q.end()
    return pm


def _disc(r, dpr):
    """Luna negra con un leve reflejo de tierra y un filo fino de luz."""
    pm, q = _pixmap(2 * r + 4, 2 * r + 4, dpr)
    q.translate(r + 2, r + 2)
    g = QRadialGradient(-0.25 * r, -0.3 * r, 1.3 * r)
    g.setColorAt(0, _c((16, 15, 20)))
    g.setColorAt(1, _c((1, 1, 2)))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), r, r)
    q.end()
    return pm


def _rays(r, tint, peak, dpr, n=26, reach=(1.6, 1.1), salt=0.0, a=0.45):
    """Serpentinas de la corona (sin disco): se giran y se encienden en el estribillo y el drop."""
    R = r * (reach[0] + reach[1]) * 1.04
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    q.translate(R, R)
    rim = color.mix(tint, WHITE, 0.35)
    for k in range(n):
        ang = k / n * math.tau + 0.11 * math.sin(k * 2.3 + salt)
        far = r * (reach[0] + reach[1] * abs(math.sin(k * 1.7 + 0.4 + salt)))
        half = 0.04 + 0.035 * abs(math.cos(k * 0.9 + salt))
        sg = QRadialGradient(0, 0, far)
        sg.setColorAt(r / far, _c(rim, 255 * peak * a))
        sg.setColorAt(1, _c(tint, 0))
        q.setBrush(sg)
        bend = 0.08 * math.sin(k * 3.1 + salt)  # serpentinas algo curvas, no radios de bici
        path = QPainterPath(QPointF(r * 0.9 * math.cos(ang - half), r * 0.9 * math.sin(ang - half)))
        path.quadTo(QPointF(0.6 * far * math.cos(ang + bend), 0.6 * far * math.sin(ang + bend)),
                    QPointF(far * math.cos(ang + 1.5 * bend), far * math.sin(ang + 1.5 * bend)))
        path.lineTo(QPointF(r * 0.9 * math.cos(ang + half), r * 0.9 * math.sin(ang + half)))
        q.drawPath(path)
    q.end()
    return pm


def _diamond(h, tint, dpr):
    """Destello del anillo de diamante: estrella de 4 puntas (120 px a 720 de alto) con brillo horneado."""
    R = 60 / 720 * h
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    q.translate(R, R)
    g = QRadialGradient(0, 0, R)
    g.setColorAt(0, _c(WHITE))
    g.setColorAt(0.08, _c(WHITE, 250))
    g.setColorAt(0.2, _c(color.mix(tint, WHITE, 0.7), 150))
    g.setColorAt(0.5, _c(tint, 45))
    g.setColorAt(1, _c(tint, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), R, R)
    for k in range(8):
        ang = k * math.pi / 4
        reach, wid = (R, 0.05 * R) if k % 2 == 0 else (0.45 * R, 0.03 * R)
        rg = QRadialGradient(0, 0, reach)
        rg.setColorAt(0, _c(WHITE, 250))
        rg.setColorAt(1, _c(WHITE, 0))
        q.setBrush(rg)
        q.drawPolygon(QPolygonF([QPointF(wid * math.cos(ang + 1.57), wid * math.sin(ang + 1.57)),
                                 QPointF(reach * math.cos(ang), reach * math.sin(ang)),
                                 QPointF(wid * math.cos(ang - 1.57), wid * math.sin(ang - 1.57))]))
    q.end()
    return pm


def _r0(h):
    """Radio del disco al que se hornean corona y serpentinas (el máximo posible)."""
    return ecl.DISC_MAX * ecl.SIZE * h


def _bake_list(w, h, avail, tones, peaks, light, dpr):
    """Capas por orden de horneado: la primera en el primer fotograma, el resto de una en una."""
    t0, t1 = tones
    r0 = _r0(h)
    if light:
        order = [("still", lambda: _still(w, h, avail, t0, dpr))]
    else:
        order = [("sky", lambda: _sky(w, h, avail, t0, dpr)), ("land", lambda: _land(w, h, dpr)),
                 ("far", lambda: _far(w, h, t0, dpr)), ("veil", lambda: _veil(w, h, avail, dpr)),
                 ("glow", lambda: _glow(w, h, t0, dpr))]
    order += [("corona0", lambda: _corona(r0, t0, peaks[0], dpr)), ("disc", lambda: _disc(r0, dpr)),
              ("rays0", lambda: _rays(r0, t0, peaks[0], dpr)),
              ("diamond", lambda: _diamond(h, t0, dpr)), ("rim", lambda: _rim(w, h, t0, dpr))]
    if not light:
        order.append(("outer0", lambda: _rays(r0, color.mix(t0, t1, 0.4), peaks[0], dpr, 18, (2.4, 1.5), 1.3,
                                              0.3)))
    order += [("dawn", lambda: _dawn(w, h, dpr)), ("corona1", lambda: _corona(r0, t1, peaks[1], dpr)),
              ("rays1", lambda: _rays(r0, t1, peaks[1], dpr))]
    if not light:
        order.append(("outer1", lambda: _rays(r0, color.mix(t1, t0, 0.4), peaks[1], dpr, 18, (2.4, 1.5), 1.3,
                                              0.3)))
    return order


def _layers(st, w, h, avail, tones, light, dpr, busy):
    """Hornea como mucho una capa por fotograma (la primera vez, la principal). Devuelve un lector de capas.

    Al cambiar la clave (carátula, tamaño, calidad) se sigue pintando con las capas viejas hasta tener las nuevas.
    busy (drop o subida del estribillo): no hornea si la capa vieja puede sustituirla.
    """
    key = (w, h, avail, tones, light, dpr)
    if st.get("lay_key") != key:
        old = dict(st.get("lay_old") or {})
        old.update(st.get("lay") or {})
        if st.get("lay_light", light) != light:
            old = {}  # Alta y Ligera no comparten capas
        st["lay_key"], st["lay"], st["lay_old"], st["lay_light"] = key, {}, old, light
    lay, old = st["lay"], st["lay_old"]
    for name, make in _bake_list(w, h, avail, tones, st["peak"], light, dpr):
        if name in lay:
            continue
        if busy and name in old:
            break
        lay[name] = make()
        old.pop(name, None)
        break
    return lambda name: lay.get(name) or old.get(name)


def _scene(win, p, st, get, a, sc, dz, w, h, light, pos):
    """Escenario con paralaje (todo sale de la posición: en pausa, quieto)."""
    m = _margin(w, h)
    side = max(w, h)
    W, H = w + 2 * m, h + 2 * m
    dx, dy, zoom = (0.0, 0.0, 1.0) if light else arc.camera(pos, a.lift, a.beat, a.drop)
    zoom = min(zoom, 1.04)
    if a.drop and dz["dim"] < 1:  # recogida del drop: un instante hacia dentro
        zoom *= 0.985 + 0.015 * (dz["dim"] - 0.85) / 0.15
    dim = dz["dim"]

    def frame(depth, z=1.0):
        cx, cy = w / 2 + dx * depth * side, h / 2 + dy * depth * side
        return QRectF(cx - W * z / 2, cy - H * z / 2, W * z, H * z)

    def put(name, depth, alpha, z=1.0):
        pm = get(name)
        if pm is not None and alpha > 0.01:
            p.setOpacity(min(1.0, alpha))
            p.drawPixmap(frame(depth, z), pm, QRectF(pm.rect()))

    if light:
        pm = get("still")
        if pm is not None:
            p.setOpacity(1.0)
            p.drawPixmap(0, 0, pm)
    else:
        p.fillRect(QRectF(0, 0, w, h), _c(ecl.NIGHT))
        put("sky", 0.25, 1.0, zoom)
        if sc["stars"] < 1:  # el final apaga las estrellas
            p.setOpacity(0.6 * (1 - sc["stars"]))
            p.fillRect(QRectF(0, 0, w, h), _c(ecl.NIGHT))
    if sc["dawn"] > 0.01:
        put_full = get("dawn")
        if put_full is not None:
            p.setOpacity(0.75 * sc["dawn"])
            p.drawPixmap(0, 0, put_full)
    if not light:
        put("far", 0.4, 1.0, min(zoom, 1.02))
    if not light:  # en Ligera el crepúsculo va horneado en el fondo (por encima taparía el desierto)
        put("glow", 0.6, sc["glow"] * dim)
        put("land", 0.6, 1.0)
    rect = frame(0.6)
    put("rim", 0.6, sc["rim"] * dim)
    if dz["sweep"] > 0 and dz["rays"] > 0.01:  # drop: el perfil se enciende de izquierda a derecha
        front = rect.left() + dz["sweep"] * rect.width()
        rim = get("rim")
        if rim is not None:
            p.save()
            p.setClipRect(QRectF(0, 0, front, h))
            p.setOpacity(dz["rays"])
            p.drawPixmap(rect, rim, QRectF(rim.rect()))
            p.restore()
        spark = get("diamond")
        if spark is not None and dz["sweep"] < 1:
            u = (front - rect.left()) / rect.width()
            vistas.blit(p, spark, front, rect.top() + ecl.ridge_y(u) * rect.height(), 0.35, dz["rays"])
    if not light:
        p.setOpacity(1.0)
        p.setPen(Qt.NoPen)
        tint = color.mix(st["tones"][0], WHITE, 0.5)
        for x, y, r, al in ecl.dust(26, w, h, pos, a.lift * (1 - 0.6 * a.outro)):
            p.setBrush(_c(tint, 255 * al * (0.6 + 0.4 * a.lift) * dim))
            p.drawEllipse(QPointF(x + 1.3 * dx * side, y + 1.3 * dy * side), r, r)
    p.setOpacity(1.0)


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = st[key] = QFont("Segoe UI")
        f.setPixelSize(max(4, round(px)))
        f.setWeight(QFont.Normal)  # regular: las pendientes al 50 % se leen
    return f


def _pad(px):
    return max(6, math.ceil(0.22 * px))  # tildes de mayúscula (ÚÑÉÍ) y halo caben


def _word_pm(st, text, px, dpr, force=False):
    """Palabra en blanco con sombra oscura de ~2 px (se lee sobre la corona). None si se acabó el presupuesto."""
    cache = st.setdefault("ink", {})
    key = (text, round(px), dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    q.setBrush(Qt.NoBrush)
    sh = QPainterPath(path)
    sh.translate(0, max(1.0, 0.015 * px))
    q.strokePath(sh, QPen(QColor(0, 0, 0, 120), max(3.0, 0.07 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.strokePath(path, QPen(QColor(0, 0, 0, 200), max(2.0, 0.035 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.fillPath(path, _c(WHITE))
    q.end()
    _bounded(cache, 160)
    cache[key] = pm
    return pm


def _halo_pm(st, text, px, tint, dpr):
    """Halo fino de la palabra que suena: la palabra difuminada (reducir y ampliar) del color de la corona."""
    cache = st.setdefault("halo", {})
    key = (text, round(px), tint, dpr)
    pm = cache.get(key)
    if pm is not None or st.get("baked", 0) >= BAKES + 1:
        return pm
    ink = _word_pm(st, text, px, dpr, force=True)
    st["baked"] = st.get("baked", 0) + 1
    k = max(2, round(0.06 * px * dpr))  # radio del difuminado en px físicos
    small = ink.scaled(max(1, ink.width() // k), max(1, ink.height() // k), Qt.IgnoreAspectRatio,
                       Qt.SmoothTransformation)
    q = QPainter(small)
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    q.fillRect(small.rect(), _c(color.mix(tint, WHITE, 0.3)))
    q.end()
    pm = small.scaled(ink.width(), ink.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    pm.setDevicePixelRatio(dpr)
    _bounded(cache, 24)
    cache[key] = pm
    return pm


def _timeline(win, st):
    """(inicios, finales) de todas las líneas, para el cruce común de arc.py."""
    key = (id(win.lines), len(win.lines))
    tl = st.get("timeline")
    if tl is None or tl[0] != key:
        times = [l[0] for l in win.lines]
        ends = []
        for i, t in enumerate(times):
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            model = win.model[i] if i < len(win.model) else None
            ends.append(model["end"] if model and model.get("end", 0) > t else nxt)
        tl = st["timeline"] = (key, times, ends)
    return tl[1], tl[2]


def _line(win, st, idx, w, h, tones):
    """Composición de la línea idx, una vez: tamaño, cajas, centros, radios y tiempos (sin hornear nada)."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved)
    L = cache.get(key)
    if L is not None:
        return L
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    end = _timeline(win, st)[1][idx]
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times += [end] * (len(words) - len(times))
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    avail = w - win.reserved
    maxw = 0.84 * avail
    px = ecl.SIZE * h
    while True:  # 1 o 2 filas sin palabra huérfana; si no cabe, la letra baja un 8 %
        sizes = [round(px * (0.72 if b else 1.0)) for b in bgs]
        widths = [QFontMetricsF(_font(st, s)).horizontalAdvance(x) for x, s in zip(words, sizes)]
        space = 0.3 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= ecl.SIZE_MIN * h:
            break
        px = max(ecl.SIZE_MIN * h, px * 0.92)
    for i, ww in enumerate(widths):  # una palabra enorme se encoge hasta caber
        while ww > 0.92 * avail and sizes[i] > 4:
            sizes[i] = max(4, round(sizes[i] * 0.9 * avail / ww))
            ww = widths[i] = QFontMetricsF(_font(st, sizes[i])).horizontalAdvance(words[i])
    rows = vinyl.split_rows(widths, space, maxw) or _greedy(widths, space, maxw)
    lh = ecl.ROW * px
    centers, boxes, radii = [None] * len(words), [None] * len(words), [0.0] * len(words)
    cy = ecl.TEXT_Y * h
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            f = QFontMetricsF(_font(st, sizes[i]))
            pad = _pad(sizes[i])
            top = mid + f.capHeight() / 2 - f.ascent() - pad  # el centro de las mayúsculas en `mid`
            boxes[i] = QRectF(x - pad, top, widths[i] + 2 * pad, f.height() + 2 * pad)
            centers[i] = (x + widths[i] / 2, mid + 0.08 * px)  # en el centro de las minúsculas
            radii[i] = ecl.radius(widths[i], px)
            x += widths[i] + space
    agent = model["agent"] if model else None
    _bounded(cache, 6)
    L = cache[key] = {"words": words, "sizes": sizes, "px": px, "boxes": boxes, "centers": centers, "radii": radii,
                      "times": times, "ends": ends, "bgs": bgs, "start": start, "rows": len(rows), "lh": lh,
                      "ti": 1 if agent == "v2" and tones[1] != tones[0] else 0}
    return L


def _greedy(widths, space, maxw):
    """Reparto en filas cuando no cabe en 2 (letra ya al mínimo): las que hagan falta, sin perder palabras."""
    rows, cur, x = [], [], 0.0
    for i, ww in enumerate(widths):
        if cur and x + space + ww > maxw:
            rows.append(cur)
            cur, x = [], 0.0
        x += (space if cur else 0) + ww
        cur.append(i)
    return rows + [cur] if cur else rows


def _blit(p, pm, rect, a):
    if pm is not None and a > 0.004:
        p.setOpacity(min(1.0, a))
        p.drawPixmap(rect, pm, QRectF(pm.rect()))


def _scaled(box, k, dy=0.0):
    c = box.center()
    return QRectF(c.x() - box.width() * k / 2, c.y() + dy - box.height() * k / 2, box.width() * k, box.height() * k)


def _words(win, p, st, L, pos, alpha, dpr, light, tones, rise=0.0, entering=True, live=True):
    """Pinta la línea L: entrada en ola, anticipación, asomo con pasada, halo y enfriado a cantada."""
    n = len(L["words"])
    age = pos - L["start"] + ecl.ANTICIP + 0.15  # la ola empieza al aparecer, antes del inicio
    tint = tones[L["ti"]]
    bloom = win.bloom_k if live and not light else 0.0
    for i, text in enumerate(L["words"]):
        box = L["boxes"][i]
        if box is None:
            continue
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        a = ecl.word_alpha(tw, dur) * (0.8 if L["bgs"][i] else 1.0)
        k, drop = ecl.word_enter(age, i, n) if entering else (1.0, 0.0)
        dy = (drop - rise) * L["px"]
        r = _scaled(box, ecl.word_scale(tw) if live else 1.0, dy)
        if live and not light and 0 <= tw < dur + ecl.SUNG_FADE:
            fade = min(1.0, tw / 0.1, max(0.0, 1 - (tw - dur) / ecl.SUNG_FADE))
            _blit(p, _halo_pm(st, text, L["sizes"][i], tint, dpr), r, alpha * k * fade)
        pm = _word_pm(st, text, L["sizes"][i], dpr, force=live and 0 <= tw < dur)
        _blit(p, pm, r, alpha * k * a)
        if bloom and pm is not None and 0 <= tw < dur:  # resplandor común de la app, suave
            win.finish.draw_bloom(p, pm, r, tint, 0.4 * alpha * bloom, 1.0)


def _prebake(st, L, pos, dpr):
    """Con lo que sobre del presupuesto, hornea las palabras de la línea siguiente desde 1 s antes."""
    if pos < L["start"] - 1.0:
        return
    for text, s in zip(L["words"], L["sizes"]):
        if st.get("baked", 0) >= BAKES:
            return
        _word_pm(st, text, s, dpr)


def _sun(win, st, p, get, now, pos, moon, L, alpha, sc, dz, light, tones):
    """Corona y luna en (x, y, r): golpe (destello), estribillo (serpentinas), drop (anillo de diamante)."""
    x, y, r = moon
    ti = L["ti"]
    grow, flash = ecl.pulse(now - win.beat_t)
    glow = ecl.glow_of(pos, L["times"], L["ends"])
    r *= (1 + grow) * sc["scale"]
    x += ecl.moon_away(sc["dawn"], r)
    r0 = _r0(st["h"])
    rc = r * min(1.0, dz["scale"])  # recogida del drop: la corona se encoge; la luna no
    k = r * dz["scale"] / r0  # las serpentinas se abren con el drop (1,6×)
    rays_a = max(sc["rays"], dz["rays"]) * alpha * glow
    for name, spin, amount in (("outer%d" % ti, -0.6 * ecl.SPIN, sc["outer"] * alpha * 0.8),
                               ("rays%d" % ti, ecl.SPIN, rays_a)):
        pm = get(name)
        if pm is None or amount <= 0.01:
            continue
        p.save()
        p.translate(x, y)
        if not light:
            p.rotate(spin * pos + dz["turn"] * (1 if spin > 0 else -1))
        p.scale(k, k)
        vistas.blit(p, pm, 0, 0, 1.0, amount)
        p.restore()
    cor = get("corona%d" % ti)
    R = ecl.CORONA * rc
    rect = QRectF(x - R, y - R, 2 * R, 2 * R)
    _blit(p, cor, rect, alpha * glow)
    if flash:
        _blit(p, cor, rect, alpha * flash * 2)  # golpe: un destello de la corona (~15 %)
    if dz["scale"] > 1.01:  # cola del drop: la corona se expande en una onda que se desvanece
        e = (dz["scale"] - 1) / 0.6
        R2 = ecl.CORONA * r * dz["scale"]
        _blit(p, cor, QRectF(x - R2, y - R2, 2 * R2, 2 * R2), alpha * 0.8 * min(1.0, e) * (1 - 0.5 * e))
    if dz["flare"] and not light:  # el anillo se enciende un instante
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        _blit(p, cor, rect, 0.4 * dz["flare"] * alpha)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    disc = get("disc")
    if disc is not None:
        d = r * disc.width() / disc.devicePixelRatio() / (2 * r0)
        _blit(p, disc, QRectF(x - d, y - d, 2 * d, 2 * d), min(1.0, 1.4 * alpha))
    dm = get("diamond")
    if dz["flare"] and dm is not None:  # punto de diamante a las 2 en punto del borde
        a = ecl.DIAMOND_ANG
        dx, dy = x + r * math.cos(a), y + r * math.sin(a)
        vistas.blit(p, dm, dx, dy, dz["flare_s"], dz["flare"] * alpha)
        if not light:  # el núcleo quema un poco más (modo Plus, solo el sprite)
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            vistas.blit(p, dm, dx, dy, 0.6 * dz["flare_s"], 0.6 * dz["flare"] * alpha)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)


def _cover_moon(win, st, p, s, get, now, N, sc, dz, w, h, avail, light, tones):
    """Modo sin letra: la carátula es la luna (un 20 % más oscura), con su corona y rayos según la música."""
    side = round(min(0.34 * h, 0.3 * avail))
    pm = st.get("moon_pm")
    cov = s.cover(side)
    if pm is None or st.get("moon_key") != cov.cacheKey():
        st["moon_key"], dpr = cov.cacheKey(), cov.devicePixelRatio()
        pm, q = _pixmap(side, side, dpr)
        path = QPainterPath()
        path.addEllipse(QRectF(0, 0, side, side))
        q.setClipPath(path)
        q.drawPixmap(QRectF(0, 0, side, side), cov, QRectF(cov.rect()))
        q.fillRect(QRectF(0, 0, side, side), _c((0, 0, 0), 51))
        q.end()
        st["moon_pm"] = pm
    cx, cy, r = avail / 2, 0.3 * h, side / 2
    n = 36 if light else 72
    levels = s.levels(n // 2)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setOpacity(s.level)
    p.setPen(QPen(_c(color.mix(tones[0], WHITE, 0.35), 190), max(1.5, 0.004 * h), Qt.SolidLine, Qt.RoundCap))
    for k in range(n):  # espejo izquierda/derecha, graves abajo
        ang = math.pi / 2 + (k + 0.5) / n * math.tau
        v = levels[min(k, n - 1 - k)]
        c, d = math.cos(ang), math.sin(ang)
        a, b = 1.06 * r, (1.12 + 0.55 * v) * r
        p.drawLine(QPointF(cx + a * c, cy + a * d), QPointF(cx + b * c, cy + b * d))
    p.restore()
    if N is not None:
        _sun(win, st, p, get, now, s.pos, (cx, cy, r), N, s.level, sc, dz, light, tones)
    d = r * (1 + 0.025 * s.beat) * sc["scale"]
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    _blit(p, pm, QRectF(cx - d, cy - d, 2 * d, 2 * d), s.level)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "eclipse")
    st["baked"], st["h"] = 0, h
    light = win.quality.light
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    if st.get("pal") != (pal, tuple(win.rgb)):
        st["pal"] = (pal, tuple(win.rgb))
        st["tones"] = ecl.tones(tuple(win.rgb), pal[1] if len(pal) > 1 else None)
        st["peak"] = ecl.peak_alpha(st["tones"][0]), ecl.peak_alpha(st["tones"][1])
    tones = st["tones"]
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    pos = win.position()
    a = arc.read(win, st, now, pos)
    dz = ecl.drop(now - win.drop_t, (st.get("arc_drop") or (0, 1.0))[1])
    busy = 0 <= now - win.drop_t < ecl.DROP_LIFE or 0.02 < a.chorus < 0.98
    get = _layers(st, w, h, avail, tones, light, dpr, busy)
    sc = ecl.scene(a.lift, a.chorus, a.drop, a.beat * (0.25 + 0.75 * a.lift), a.outro)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    _scene(win, p, st, get, a, sc, dz, w, h, light, pos)
    message = color.legible(tones[0], ecl.NIGHT)
    if vistas.status(win, p, message):
        return
    if win.line_index(pos) < 0:
        return win._message(p, "♪", rgb=message)
    times, ends = _timeline(win, st)
    old, new = arc.pair(times, ends, pos)
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    fade = arc.seek_fade(st, pos)
    if fade < 1:
        a_old, a_new = 0.0, a_new * fade
    if new == len(times) - 1:
        a_new *= ecl.last_fade(pos, ends[new])
    O = _line(win, st, old, w, h, tones) if old >= 0 and a_old > 0.004 and lyrics.words(win.lines[old][1]) else None
    N = _line(win, st, new, w, h, tones) if new >= 0 and lyrics.words(win.lines[new][1]) else None
    veil = get("veil")
    if veil is not None:
        p.setOpacity(sc["veil"])
        p.drawPixmap(0, 0, veil)
    # la luna: viaja de la última palabra de la vieja a la nueva sin apagarse; tras un silencio entra deslizándose
    # desde la izquierda con la nueva, y si no hay nueva se va con la vieja
    s = vistas.solo(win, now)
    moon_a = 1 - s.level if s else 1.0  # sin letra, la luna que sigue las palabras cede a la carátula
    if s:
        _cover_moon(win, st, p, s, get, now, N, sc, dz, w, h, avail, light, tones)
    prev = None
    if N is not None and old >= 0 and fade >= 1 and lyrics.words(win.lines[old][1]):
        P = _line(win, st, old, w, h, tones)
        if P["centers"][-1] is not None:
            prev, t0, ma = P["centers"][-1] + (P["radii"][-1],), arc.cross_start(ends[old], times[new]), 1.0
    if N is not None and prev is None and a_new > 0 and N["centers"][0] is not None:
        (cx, cy), r = N["centers"][0], N["radii"][0]
        prev, ma = (cx - 1.2 * r, cy, 0.7 * r), a_new
        t0 = arc.cross_start(ends[old], times[new]) if old >= 0 else N["start"] - 0.3
    if prev is not None:
        moon = ecl.follow(pos, N["times"], N["centers"], N["radii"], t0, prev)
        _sun(win, st, p, get, now, pos, moon, N, ma * moon_a, sc, dz, light, tones)
    elif O is not None:
        moon = ecl.follow(pos, O["times"], O["centers"], O["radii"], O["times"][0])
        _sun(win, st, p, get, now, pos, moon, O, a_old * moon_a, sc, dz, light, tones)
    if s:  # el título baja bajo la carátula
        p.save()
        p.translate(0, s.level * (0.66 - ecl.TEXT_Y) * h)
    if O is not None:
        _words(win, p, st, O, pos, a_old, dpr, light, tones, rise=ecl.leave_rise(a_old), entering=False, live=False)
    if N is not None and a_new > 0.004:
        _words(win, p, st, N, pos, a_new, dpr, light, tones)
    if s:
        p.restore()
    p.setOpacity(1.0)
    if new + 1 < len(times) and lyrics.words(win.lines[new + 1][1]):
        _prebake(st, _line(win, st, new + 1, w, h, tones), pos, dpr)

"""Escarcha (pintura): una ventana empañada de noche. Tras el cristal, la carátula como luces de ciudad muy
desenfocadas, farolas en bokeh, nieve y faros; en el cristal, el vaho, la escarcha que crece desde los bordes y las
gotas. La palabra que suena se desempaña como escrita con el dedo: dentro de sus letras se ve la carátula nítida.

Capas (paralaje con arc.camera): lejos ×0,28 (carátula) · medio ×0,5 (farolas, faros) · cerca ×0,7 (nieve) ·
cristal ×0 (vaho, hielo, grietas, gotas y letra). Momento firma del drop, «Cristalización»: el cristal cruje, las
dendritas crecen desde los 4 bordes hacia la línea y un círculo detrás de ella se desempaña del todo.

Horneado repartido (§9 de docs/animacion.md): el primer fotograma solo hace el fondo lejano; el resto de capas se
hornea de una en una en los fotogramas siguientes y no se muestra hasta estar completa. ≤ 3 palabras por fotograma.
"""
import math
import random

from PySide6.QtCore import QLineF, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient, QRegion)

from . import arc, color, effects, frost, kinetic, lyrics, vinyl, vistas

WHITE = (255, 255, 255)
FONTS = ("Segoe Print", "Ink Free", "Segoe UI")
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma
M = 0.05  # margen de las capas de detrás del cristal (deriva de la cámara)
SEG = 450  # trazos de escarcha por tanda de horneado


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _painter(pm):
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    q.setPen(Qt.NoPen)
    return q


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    return pm, _painter(pm)


def _blit(p, pm, rect, a=1.0, src=None):
    if pm is None or a <= 0.003:
        return
    p.setOpacity(min(1.0, a))
    p.drawPixmap(rect, pm, src if src is not None else QRectF(pm.rect()))


# --- detrás del cristal ---

def _cover(win):
    img = win.cover.img
    return img if img is not None and not img.isNull() else None


def _cover_src(img, w, h):
    """Trozo de la carátula que llena la pantalla sin deformarse (centrado)."""
    side = min(img.width(), img.height())
    sw, sh = side * min(1.0, w / h), side * min(1.0, h / w)
    return QRectF((img.width() - sw) / 2, (img.height() - sh) / 2, sw, sh)


def _far_img(win, w, h, accent, res, clean=False):
    """Carátula diminuta pasada a luz de ciudad (S ≤ 0,35, L ≤ 0,25) y ampliada en dos pasos: desenfoque barato.

    Con carátulas saturadas no tiñe: cada píxel pasa por frost.far_rgb antes de ampliar."""
    th = max(2, round(res * h / w))
    img = _cover(win)
    if img is not None:
        tiny = img.copy(_cover_src(img, w, h).toRect()).scaled(res, th, Qt.IgnoreAspectRatio,
                                                                Qt.SmoothTransformation)
        tiny = tiny.convertToFormat(QImage.Format_RGB32)
        for y in range(th):
            for x in range(res):
                c = tiny.pixelColor(x, y)
                rgb = frost.far_rgb((c.red(), c.green(), c.blue()))
                if clean:  # a través del cristal limpio se ve algo más claro
                    rgb = color.mix(rgb, (200, 215, 235), 0.14)
                tiny.setPixelColor(x, y, _c(rgb))
    else:  # sin carátula: noche con una bruma del acento
        tiny = QImage(res, th, QImage.Format_RGB32)
        rnd = random.Random(5)
        for y in range(th):
            for x in range(res):
                k = 0.06 + 0.16 * rnd.random() * (y / th)
                tiny.setPixelColor(x, y, _c(color.mix(frost.NIGHT, accent, k)))
    return tiny.scaled(res * 6, th * 6, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _far(win, w, h, accent, light, dpr):
    """Fondo lejano: carátula desenfocada, cielo más oscuro arriba y viñeta. Alta: con margen para la deriva."""
    m = 0 if light else M
    W, H = w * (1 + 2 * m), h * (1 + 2 * m)
    pm, q = _pixmap(W, H, dpr)
    q.drawImage(QRectF(0, 0, W, H), _far_img(win, w, h, accent, 24))
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, _c(frost.NIGHT, 150))
    g.setColorAt(0.45, _c(frost.NIGHT, 30))
    g.setColorAt(1, _c(frost.NIGHT, 90))
    q.fillRect(QRectF(0, 0, W, H), g)
    v = QRadialGradient(W / 2, H * frost.TEXT_Y, 0.75 * max(W, H))
    v.setColorAt(0.35, _c((0, 0, 0), 0))
    v.setColorAt(1, _c((0, 0, 0), 190))
    q.fillRect(QRectF(0, 0, W, H), v)
    q.end()
    return pm


def _lights(win, accent):
    """Farolas y ventanas: (x, y, radio ·alto, color, núcleo) lejos de la franja de la letra."""
    rnd = random.Random(21)
    tones = ((255, 190, 110), (255, 214, 160), accent, color.mix(accent, WHITE, 0.45), (190, 212, 255))
    out = []
    for k in range(42):
        band = rnd.random()
        y = rnd.uniform(0.0, 0.26) if band < 0.4 else rnd.uniform(0.66, 1.0)
        r = 0.018 + 0.075 * rnd.random() ** 2
        out.append((rnd.uniform(0, 1), y, r, tones[k % len(tones)], 0.5 + 0.5 * rnd.random()))
    return out


def _bokeh(win, w, h, accent, dpr):
    """Bokeh de la calle, horneado con margen (transparente): discos con núcleo claro, de verdad luminosos."""
    W, H = w * (1 + 2 * M), h * (1 + 2 * M)
    pm, q = _pixmap(W, H, dpr)
    for x, y, r, rgb, core in _lights(win, accent):
        x, y, r = x * W, y * H, r * h
        g = QRadialGradient(x, y, r)
        g.setColorAt(0, _c(color.mix(rgb, WHITE, 0.35), 150 * core))
        g.setColorAt(0.55, _c(rgb, 110 * core))
        g.setColorAt(0.85, _c(rgb, 60 * core))
        g.setColorAt(1, _c(rgb, 0))
        q.setBrush(g)
        q.drawEllipse(QPointF(x, y), r, r)
    q.end()
    return pm


def _snow_tile(n, big):
    pm, q = _pixmap(n, n, 1)
    rnd = random.Random(31 + big)
    for _ in range(16 if big else 44):
        x, y, r = rnd.uniform(0, n), rnd.uniform(0, n), rnd.uniform(1.8, 3.4) if big else rnd.uniform(0.7, 1.6)
        q.setBrush(QColor(235, 242, 255, 170 if big else 130))
        for dx in (-n, 0, n):
            for dy in (-n, 0, n):
                q.drawEllipse(QPointF(x + dx, y + dy), r, r)
    q.end()
    return pm


# --- el cristal ---

def _fog_steps(st, w, h, light, dpr):
    """Vaho del cristal: azul pizarra con nubes de condensación más claras y más denso hacia los bordes."""
    pm, q = _pixmap(w, h, dpr)
    q.fillRect(QRectF(0, 0, w, h), _c(frost.FOG))
    g = QRadialGradient(w * 0.5, h * frost.TEXT_Y, 0.7 * max(w, h))
    g.setColorAt(0.25, _c(frost.ICE, 0))
    g.setColorAt(1, _c(frost.ICE, 70))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.end()
    yield
    rnd = random.Random(11)
    for n, size, alpha in ((14, 0.24, 26), (0 if light else 40, 0.07, 22)):
        q = _painter(pm)
        for _ in range(n):
            x, y, r = rnd.random() * w, rnd.random() * h, size * h * (0.4 + rnd.random())
            gr = QRadialGradient(x, y, r)
            gr.setColorAt(0, _c(frost.ICE, alpha * (0.4 + 0.6 * rnd.random())))
            gr.setColorAt(1, _c(frost.ICE, 0))
            q.fillRect(QRectF(x - r, y - r, 2 * r, 2 * r), gr)
        q.end()
        yield
    grain, gq = _pixmap(256, 256, 1)  # grano: una tesela de puntos repetida
    for k in range(5):
        gq.setPen(QPen(QColor(235, 244, 255, 30 + 22 * k), 1.0 + (k % 3 == 0)))
        gq.drawPoints([QPointF(rnd.random() * 256, rnd.random() * 256) for _ in range(40 if light else 90)])
    gq.end()
    q = _painter(pm)
    q.fillRect(QRectF(0, 0, w, h), QBrush(grain))
    q.end()
    st["fog"] = pm


def _branch(out, x, y, ang, length, depth, rnd):
    """Dendrita: tallo con púas alternas a ±60° que a su vez llevan púas, como un helecho de hielo.
    Solo junta los trazos en out[depth]; se dibujan luego en tandas (drawLines)."""
    ex, ey = x + math.cos(ang) * length, y + math.sin(ang) * length
    out[depth].append(QLineF(x, y, ex, ey))
    if depth <= 0 or length < 4:
        return
    n = 5 + depth * 2
    for k in range(1, n):
        t = k / n
        side = 1 if k % 2 else -1
        if rnd.random() < 0.9:
            _branch(out, x + (ex - x) * t, y + (ey - y) * t, ang + side * (1.0 + 0.12 * rnd.random()),
                    length * 0.36 * (1 - 0.6 * t), depth - 1, rnd)


def _ice_steps(st, w, h, light, dpr):
    """Escarcha de los 4 bordes hacia dentro (se revela por regiones al crecer): helechos de hielo con un trazo
    ancho y suave debajo de uno fino y brillante. Sin bruma rellena: el recorte dejaría formas redondas."""
    pm, q = _pixmap(w, h, dpr)
    q.end()
    rnd = random.Random(41)
    s = h / 720
    deep = 1 if light else 2
    lines = {0: [], 1: [], 2: []}
    for x, y, a in ((0, 0, 0.785), (w, 0, 2.356), (0, h, -0.785), (w, h, -2.356)):
        for j in range(5 if light else 9):
            _branch(lines, x, y, a + (j - 4) * 0.19 + (rnd.random() - 0.5) * 0.15,
                    s * 330 * (0.55 + 0.5 * rnd.random()), deep, rnd)
    yield
    step = (120 if light else 62) * s
    for k in range(int(w / step)):
        f = (k + rnd.random()) * step
        for y, a in ((0, math.pi / 2), (h, -math.pi / 2)):
            _branch(lines, f, y, a + (rnd.random() - 0.5) * 0.9, s * (40 + 140 * rnd.random() ** 1.5), deep, rnd)
    for k in range(int(h / step)):
        f = (k + rnd.random()) * step
        for x, a in ((0, 0.0), (w, math.pi)):
            _branch(lines, x, f, a + (rnd.random() - 0.5) * 0.9, s * (40 + 150 * rnd.random() ** 1.5), deep, rnd)
    yield
    passes = [(1.4, 1)] if light else [(3.2, 0), (1.0, 1)]  # (ancho, capa): halo suave y trazo fino
    for wide, crisp in passes:
        for depth, segs in lines.items():
            n = SEG // 6 ** depth  # los tallos son largos y gruesos: tandas más cortas
            for k in range(0, len(segs), n):
                q = _painter(pm)
                a = (90 + 50 * depth) if crisp else (16 + 8 * depth)
                q.setPen(QPen(_c(frost.ICE, a), max(0.6, wide * 1.4 * s * 0.7 ** (2 - depth)), Qt.SolidLine,
                              Qt.RoundCap))
                q.drawLines(segs[k:k + n])
                q.end()
                yield
    st["ice"] = pm


def _cracks(w, h, dpr):
    """Dos grietas finas desde las esquinas (arriba a la izquierda y abajo a la derecha)."""
    pm, q = _pixmap(w, h, dpr)
    rnd = random.Random(7)
    s = h / 720
    segs = []

    def walk(x, y, ang, n, step):
        for _ in range(n):
            ang += (rnd.random() - 0.5) * 0.7
            nx, ny = x + math.cos(ang) * step, y + math.sin(ang) * step
            segs.append(QLineF(x, y, nx, ny))
            if rnd.random() < 0.16 and n > 4:
                walk(nx, ny, ang + (0.7 if rnd.random() < 0.5 else -0.7), n // 3, step * 0.7)
            x, y = nx, ny

    walk(0, 0.12 * h, 0.5, 18, 14 * s)
    walk(0.08 * w, 0, 1.1, 14, 14 * s)
    walk(w, 0.86 * h, math.pi + 0.45, 18, 14 * s)
    walk(0.9 * w, h, -math.pi / 2 - 0.5, 12, 14 * s)
    q.translate(1, 1.2)
    q.setPen(QPen(QColor(0, 0, 0, 120), 2.2 * s, Qt.SolidLine, Qt.RoundCap))
    q.drawLines(segs)
    q.translate(-1, -1.2)
    q.setPen(QPen(QColor(245, 250, 255, 235), 1.2 * s, Qt.SolidLine, Qt.RoundCap))
    q.drawLines(segs)
    q.end()
    return pm


def _hole_geom(w, h, avail):
    """Elipse del círculo que se desempaña: centrada en la letra."""
    rx, ry = 0.44 * avail, 0.34 * h
    return QRectF(avail / 2 - rx, frost.TEXT_Y * h - ry, 2 * rx, 2 * ry)


def _hole(win, st, w, h, avail, accent, clean, dpr):
    """Cristal limpio detrás de la línea: la calle más nítida (carátula a más resolución y farolas), con un borde
    húmedo y una caída suave hacia el vaho."""
    r = _hole_geom(w, h, avail)
    pm, q = _pixmap(r.width(), r.height(), dpr)
    q.translate(-r.x(), -r.y())
    q.drawImage(QRectF(0, 0, w, h), clean)
    bk = st.get("bokeh")
    if bk is not None:
        q.drawPixmap(QPointF(-M * w, -M * h), bk)
    W, H = w * (1 + 2 * M), h * (1 + 2 * M)
    for x, y, rad, rgb, core in _lights(win, accent):  # con el cristal limpio, las farolas se ven enfocadas
        q.setBrush(_c(color.mix(rgb, WHITE, 0.5), 230 * core))
        q.drawEllipse(QPointF(x * W - M * w, y * H - M * h), 0.1 * rad * h + 1.2, 0.1 * rad * h + 1.2)
    q.resetTransform()
    g = QRadialGradient(r.width() / 2, r.width() / 2, r.width() / 2)  # en el espacio escalado (círculo)
    g.setColorAt(0, QColor(0, 0, 0, 255))
    g.setColorAt(0.72, QColor(0, 0, 0, 255))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    q.scale(1, r.height() / r.width())
    q.fillRect(QRectF(0, 0, r.width(), r.width()), g)
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    q.setBrush(Qt.NoBrush)  # borde del agua: la condensación se acumula en el filo
    q.setPen(QPen(_c(frost.ICE, 28), 4.0))
    inset = 0.1 * r.width()
    q.drawEllipse(QRectF(inset, inset, r.width() - 2 * inset, r.width() - 2 * inset))
    q.end()
    return pm


def _veil(dpr):
    pm, q = _pixmap(256, 128, dpr)
    g = QRadialGradient(128, 128, 128)
    g.setColorAt(0, QColor(4, 8, 14, 225))
    g.setColorAt(0.6, QColor(4, 8, 14, 150))
    g.setColorAt(1, QColor(4, 8, 14, 0))
    q.scale(1, 0.5)
    q.fillRect(QRectF(0, 0, 256, 256), g)
    q.end()
    return pm


def _sprites(st, h, accent, dpr):
    """Gota, brillo del dedo y aura del acento, horneados por tamaño."""
    r = 0.016 * h
    pm, q = _pixmap(2 * r, 2.6 * r, dpr)  # gota: cuerpo transparente, borde oscuro abajo y brillo arriba
    body = QRadialGradient(r * 0.85, r * 1.5, r * 1.1)
    body.setColorAt(0, QColor(220, 235, 255, 40))
    body.setColorAt(0.75, QColor(170, 195, 225, 80))
    body.setColorAt(1, QColor(6, 12, 22, 190))
    q.setBrush(body)
    path = QPainterPath(QPointF(r, 0.1 * r))
    path.cubicTo(QPointF(r * 1.25, r * 0.9), QPointF(r * 1.95, r * 1.35), QPointF(r * 1.95, r * 1.65))
    path.cubicTo(QPointF(r * 1.95, r * 2.25), QPointF(r * 1.5, r * 2.55), QPointF(r, r * 2.55))
    path.cubicTo(QPointF(r * 0.5, r * 2.55), QPointF(r * 0.05, r * 2.25), QPointF(r * 0.05, r * 1.65))
    path.cubicTo(QPointF(r * 0.05, r * 1.35), QPointF(r * 0.75, r * 0.9), QPointF(r, 0.1 * r))
    q.drawPath(path)
    q.setBrush(QColor(255, 255, 255, 235))
    q.drawEllipse(QPointF(r * 0.7, r * 1.45), r * 0.22, r * 0.32)
    q.end()
    st["drop"] = pm
    for key, core, rgb in (("glint", (255, 255, 255), (210, 235, 255)), ("aura", color.mix(accent, WHITE, 0.4), accent)):
        pm, q = _pixmap(32, 32, dpr)
        g = QRadialGradient(16, 16, 16)
        g.setColorAt(0, _c(core, 230 if key == "glint" else 170))
        g.setColorAt(0.35, _c(rgb, 110 if key == "glint" else 90))
        g.setColorAt(1, _c(rgb, 0))
        q.fillRect(QRectF(0, 0, 32, 32), g)
        q.end()
        st[key] = pm


def _jobs(win, st, w, h, avail, accent, light, dpr):
    """Horneado repartido: una tanda por fotograma; cada capa aparece solo cuando está completa."""
    _sprites(st, h, accent, dpr)
    st["veil"] = _veil(dpr)
    yield
    if not light:
        st["snow"], st["storm"] = _snow_tile(160, False), _snow_tile(220, True)
        yield
    bokeh = _bokeh(win, w, h, accent, dpr)
    if light:
        st["bokeh_l"] = bokeh
    else:
        st["bokeh"] = bokeh
    yield
    yield from _fog_steps(st, w, h, light, dpr)
    if light:  # Ligera: lejos, farolas y vaho en una sola imagen sin paralaje
        pm = QPixmap(st["far"])
        q = _painter(pm)
        q.drawPixmap(QPointF(-M * w, -M * h), st.pop("bokeh_l"))
        q.setOpacity(frost.scene(0.4, 0, 0)[0])
        q.drawPixmap(0, 0, st.pop("fog"))
        q.end()
        st["far"] = pm
        yield
    st["cracks"] = _cracks(w, h, dpr)
    yield
    clean = _far_img(win, w, h, accent, 40, clean=True)
    yield
    st["hole"] = _hole(win, st, w, h, avail, accent, clean, dpr)
    yield
    yield from _ice_steps(st, w, h, light, dpr)


def _reset(win, st, key, w, h, light, dpr):
    st["key"] = key
    accent = frost.tone(tuple(win.rgb))
    st["accent"] = accent
    st["rim2"] = color.legible(accent, frost.FOG)
    st["lines"] = {}
    st["regions"] = {}
    for k in ("fog", "ice", "cracks", "hole", "bokeh", "snow", "storm", "veil", "drop", "glint", "aura"):
        st.pop(k, None)
    st["far"] = _far(win, w, h, accent, light, dpr)  # lo único del primer fotograma
    st["job"] = _jobs(win, st, w, h, w - win.reserved, accent, light, dpr)
    st["fresh"] = True


def _bake(st, playing):
    """Una tanda por fotograma mientras suena; en pausa, todo de una vez (no hay prisa ni más fotogramas)."""
    job = st.get("job")
    if job is None:
        return
    if st.pop("fresh", False) and playing:
        return  # el primer fotograma ya ha hecho el fondo
    for _ in job:
        if playing:
            return
    st["job"] = None


def _region(st, w, h, r, edges, text, avail):
    """Dónde se ve la escarcha: racimos de elipses en las 4 esquinas; en el drop, también un festón por los bordes.
    Nunca en el centro (círculo limpio de 0,35 del semieje diagonal) ni en la caja de la letra. En caché."""
    r = max(8, 6 * round(r / 6))
    key = (r, edges, text)
    reg = st["regions"].get(key)
    if reg is None:
        reg = QRegion()
        pts = [(x, y, 1.0) for x in (0, w) for y in (0, h)]
        for x, y in ((0, 0), (w, 0), (0, h), (w, h)):  # esquinas en racimo, no un cuarto de círculo
            sx, sy = (1 if x == 0 else -1), (1 if y == 0 else -1)
            pts += [(x + sx * 0.8 * r, y, 0.6), (x, y + sy * 0.7 * r, 0.55)]
        if edges:
            n = max(4, round(w / (0.11 * w + 40)))
            for k in range(n):  # arriba y abajo
                f = (k + 0.5) / n
                pts += [((f + 0.3 * effects.jit(k, 5) / n) * w, 0, 0.2 + 0.5 * effects.jit(k, 1) ** 1.5),
                        ((f - 0.3 * effects.jit(k, 6) / n) * w, h, 0.2 + 0.5 * effects.jit(k, 2) ** 1.5)]
            m = max(3, round(n * h / w))
            for k in range(m):  # los lados
                f = (k + 0.5) / m
                pts += [(0, f * h, 0.25 + 0.5 * effects.jit(k, 3) ** 1.5),
                        (w, f * h, 0.25 + 0.5 * effects.jit(k, 4) ** 1.5)]
        for x, y, k in pts:
            rad = r * k
            reg = reg.united(QRegion(QRect(round(x - rad), round(y - rad), round(2 * rad), round(2 * rad)),
                                     QRegion.Ellipse))
        c = round(0.35 * math.hypot(w, h) / 2)  # centro limpio
        cy = round(frost.TEXT_Y * h)
        reg = reg.subtracted(QRegion(QRect(round(avail / 2) - c, cy - c, 2 * c, 2 * c), QRegion.Ellipse))
        if text:
            reg = reg.subtracted(QRegion(QRect(*text)))
        if len(st["regions"]) > 80:
            st["regions"].pop(next(iter(st["regions"])))
        st["regions"][key] = reg
    return reg


def _world(win, st, p, now, pos, w, h, A, light):
    """Detrás del cristal y el cristal: lejos, farolas, faros, nieve, vaho, círculo limpio, escarcha y grietas."""
    fog, reach, lamps, storm, speed, dark = frost.scene(A.lift, A.chorus, A.outro)
    gather, crack, dreach, hole, flash = frost.crystal(now - win.drop_t, st.get("arc_drop", (0, 1.0))[1])
    avail = w - win.reserved
    last, st["pos_last"] = st.get("pos_last"), pos
    if last is not None and 0 < pos - last < 0.1:  # fase acumulada: la nieve frena en el final
        st["snow_t"] = st.get("snow_t", 0.0) + (pos - last) * speed * (0.8 + 0.5 * A.energy)
    t = st.get("snow_t", 0.0)
    p.setOpacity(1.0)
    if light:
        p.drawPixmap(0, 0, st["far"])
    else:
        dx, dy, _ = arc.camera(pos, A.lift, A.beat, A.drop)
        W = max(w, h)
        p.drawPixmap(QPointF(round(-M * w + 0.28 * dx * W), round(-M * h + 0.28 * dy * W)), st["far"])
        bk = st.get("bokeh")
        if bk is not None:
            _blit(p, bk, QRectF(QPointF(round(-M * w + 0.5 * dx * W), round(-M * h + 0.5 * dy * W)),
                                bk.rect().size() / bk.devicePixelRatio()), lamps)
            car = frost.headlights(pos)
            if car:  # faros de un coche que cruza la calle
                x, k = car
                s = 0.2 * h
                for off in (0.0, 0.07):
                    _blit(p, st["glint"], QRectF((x + off) * w - s / 2 + 0.5 * dx * W, 0.8 * h - s / 2, s, s),
                          0.55 * k * (1 - 0.6 * A.outro))
        if st.get("snow") is not None:
            p.setOpacity((0.3 + 0.25 * A.lift) * (1 - 0.5 * A.outro))
            p.drawTiledPixmap(QRectF(0, 0, w, h), st["snow"],
                              QPointF(round(-0.7 * dx * W + 6 * math.sin(0.4 * t)) % 160,
                                      round(-t * 0.05 * h - 0.7 * dy * W) % 160))
            if storm > 0.01:  # ventisca del estribillo: copos grandes en diagonal
                p.setOpacity(storm * 0.75)
                p.drawTiledPixmap(QRectF(0, 0, w, h), st["storm"], QPointF(round(-t * 0.14 * w) % 220,
                                                                            round(-t * 0.24 * h) % 220))
    shade = max(dark, 0.15 * gather)  # final y recogida del drop: la escena se apaga
    if shade > 0.01:
        p.setOpacity(shade)
        p.fillRect(QRectF(0, 0, w, h), _c(frost.NIGHT))
    if not light and st.get("fog") is not None:
        _blit(p, st["fog"], QRectF(0, 0, w, h), fog)
    if hole > 0.01 and st.get("hole") is not None:
        _blit(p, st["hole"], _hole_geom(w, h, avail), hole)
    ice = st.get("ice")
    r = max(reach, 0.45 * dreach) * w
    if ice is not None and r > 4:  # escarcha tenue (0,35); en el drop crece y se aviva, sin tocar la letra
        p.setClipRegion(_region(st, w, h, r, dreach > 0.05, st.get("text_rect"), avail))
        _blit(p, ice, QRectF(0, 0, w, h), 0.35 + 0.3 * dreach)
        p.setClipping(False)
    if crack > 0.01:
        _blit(p, st.get("cracks"), QRectF(0, 0, w, h), crack)
    p.setOpacity(1.0)
    return hole, flash


# --- letra ---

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


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont()
        f.setFamilies(list(FONTS))
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
        st[key] = f
    return f


def _pad(px):
    return max(6, math.ceil(0.22 * px)) + 2  # las tildes de ÚÑÉÍ nunca se cortan (Segoe Print es alta)


def _path(st, text, px):
    """Trazado del texto y tamaño de su caja (con margen)."""
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    return path, fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad


def _holes(st, px):
    """Tesela de huecos: la escarcha granulada (al 25 %) sobre el relleno blanco."""
    size = 8 * max(1, round(px / 40))
    key = ("holes", size)
    pm = st.get(key)
    if pm is None:
        pm, q = _pixmap(128, 128, 1)
        rnd = random.Random(size)
        for _ in range(220):
            q.setBrush(QColor(0, 0, 0, rnd.randint(30, 90)))
            r = 0.4 + 0.3 * size * rnd.random()
            q.drawEllipse(QPointF(rnd.random() * 128, rnd.random() * 128), r, r)
        q.end()
        st[key] = pm
    return pm


def frost_pm(st, text, px, dpr):
    """Pendiente: blanco sólido con grano de escarcha al 25 %, filo de hielo y sombra para leerse sobre el bokeh."""
    path, w, h = _path(st, text, px)
    pm, q = _pixmap(w, h, dpr)
    q.fillPath(path, _c(WHITE))
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    q.fillRect(QRectF(0, 0, w, h), QBrush(_holes(st, px)))
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    q.strokePath(path, QPen(_c(frost.ICE, 140), max(1.0, 0.02 * px)))
    q.setCompositionMode(QPainter.CompositionMode_DestinationOver)
    q.strokePath(path, QPen(QColor(2, 6, 12, 110), max(3.0, 0.1 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.end()
    return pm


def clear_pm(st, win, text, px, rect, rim, accent, w, h, dpr):
    """Palabra desempañada: la carátula nítida (aclarada para leerse) dentro de las letras y un borde húmedo de 2 px."""
    path, pw, ph = _path(st, text, px)
    pm, q = _pixmap(pw, ph, dpr)
    q.fillPath(path, _c(WHITE))  # máscara
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    img = _cover(win)
    if img is not None:
        src = _cover_src(img, w, h)
        sx, sy = src.width() / w, src.height() / h
        crop = img.copy(QRectF(src.x() + rect.x() * sx, src.y() + rect.y() * sy, rect.width() * sx,
                               rect.height() * sy).toRect())
        q.drawImage(QRectF(0, 0, pw, ph), crop)
        tiny = crop.scaled(3, 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        dark = min((tiny.pixelColor(x, y) for x in range(tiny.width()) for y in range(tiny.height())),
                   key=lambda c: c.red() * 0.3 + c.green() * 0.59 + c.blue() * 0.11)
        k = max(0.3, frost.lift((dark.red(), dark.green(), dark.blue()), frost.FOG_REF))
        q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        q.fillRect(QRectF(0, 0, pw, ph), _c(WHITE, 255 * k))
    else:
        g = QLinearGradient(0, 0, pw, ph)
        g.setColorAt(0, _c(color.mix(accent, WHITE, 0.75)))
        g.setColorAt(1, _c(color.mix(accent, WHITE, 0.55)))
        q.fillRect(QRectF(0, 0, pw, ph), g)
    q.setCompositionMode(QPainter.CompositionMode_SourceOver)
    q.strokePath(path, QPen(_c(rim, 240), 2.0))  # el borde del agua
    q.setCompositionMode(QPainter.CompositionMode_DestinationOver)
    q.strokePath(path, QPen(QColor(2, 6, 12, 120), max(3.0, 0.12 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.end()
    return pm


def _rows(st, words, scale, maxw, px, px_min):
    """Filas sin palabra huérfana (vinyl.split_rows); si no cabe en 2, la letra baja un 8 % y se vuelve a probar."""
    while True:
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.3 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None:
            return px, widths, space, rows
        if px <= px_min:
            return px, widths, space, kinetic.wrap(widths, space, maxw)
        px = max(px_min, px * 0.92)


def _line(win, st, i, end, w, h):
    """Composición de la línea i, una vez: textos, cajas y tiempos (sus pixmaps se hornean aparte)."""
    cache = st["lines"]
    L = cache.get(i)
    if L is not None:
        return L
    if len(cache) >= 6:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[i][1])
    model = win.model[i] if 0 <= i < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[i][0]
    times = list(lyrics.word_times(win.lines, i)) if words else []
    times += [end] * (len(words) - len(times))
    avail = w - win.reserved
    scale = [0.72 if b else 1.0 for b in bgs]
    px, widths, space, rows = _rows(st, words, scale, 0.84 * avail, frost.SIZE * h, frost.SIZE_MIN * h)
    fit = [min(1.0, 0.92 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    sizes = [px * s * f for s, f in zip(scale, fit)]
    widths = [x * f for x, f in zip(widths, fit)]
    lh = 1.1 * px
    boxes = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[k] for k in row) - space * (len(row) - 1)) / 2
        mid = frost.TEXT_Y * h + (r - (len(rows) - 1) / 2) * lh
        for k in row:
            fm = QFontMetricsF(_font(st, sizes[k]))
            pad = _pad(sizes[k])
            bw, bh = fm.horizontalAdvance(words[k]) + 2 * pad, fm.height() + 2 * pad
            boxes[k] = QRectF(round(x - pad), round(mid - bh / 2), bw, bh)
            x += widths[k] + space
    ends = [min(times[k + 1] if k + 1 < len(times) else end, times[k] + 2.0) for k in range(len(times))]
    L = cache[i] = {"words": words, "sizes": sizes, "boxes": boxes, "times": times, "ends": ends, "start": start,
                    "px": px, "rows": len(rows), "f": {}, "c": {},
                    "rim": WHITE if not model or model.get("agent") != "v2" else st["rim2"]}
    return L


def _word(win, st, L, k, kind, w, h, dpr, force=False):
    """Pixmap de la palabra k ('f' escarchada o 'c' desempañada); None si ya se hornearon BAKES en este fotograma."""
    pm = L[kind].get(k)
    if pm is not None or (not force and st["baked"] >= BAKES):
        return pm
    st["baked"] += 1
    if kind == "f":
        pm = frost_pm(st, L["words"][k], L["sizes"][k], dpr)
    else:
        pm = clear_pm(st, win, L["words"][k], L["sizes"][k], L["boxes"][k], L["rim"], st["accent"], w, h, dpr)
    L[kind][k] = pm
    return pm


def _scaled(box, s, dy=0.0):
    cx, cy = box.center().x(), box.center().y() + dy
    return QRectF(cx - box.width() * s / 2, cy - box.height() * s / 2, box.width() * s, box.height() * s)


def _draw_line(win, st, p, L, pos, alpha, t_in, w, h, light, dpr, live, leaving):
    """Pinta la línea L con opacidad alpha. Entrada: cada palabra condensa (escala 0,92 → 1, sube 0,25 em)
    escalonada; salida: toda a la vez, se empaña y se abre un poco. Devuelve en live las que suenan."""
    n = len(L["words"])
    for k, box in enumerate(L["boxes"]):
        if box is None:
            continue
        e = 1.0 if leaving else frost.word_in(pos - t_in, k, n)
        a = alpha * e
        if a <= 0.004:
            continue
        s = 1.0 + 0.03 * (1 - alpha) if leaving else 0.92 + 0.08 * e
        dy = 0.0 if leaving else (1 - e) * 0.25 * L["px"]
        tw = pos - L["times"][k]
        dur = L["ends"][k] - L["times"][k]
        if tw < 0:  # pendiente; anticipación: se aviva y encoge un 3 % antes de desempañarse
            an = frost.antic(tw)
            fpm = _word(win, st, L, k, "f", w, h, dpr)
            if an > 0 and not light:
                gw, gh = box.width() * 1.3, box.height() * 1.4
                _blit(p, st.get("glint"), QRectF(box.center().x() - gw / 2, box.center().y() - gh / 2, gw, gh),
                      0.22 * an * a)
            _blit(p, fpm, _scaled(box, s * (1 - 0.03 * an), dy), a * (frost.PEND + 0.3 * an))
            continue
        active = tw <= dur
        cpm = _word(win, st, L, k, "c", w, h, dpr, force=active and not leaving)
        if cpm is None:  # aún sin hornear (solo al salir o con el presupuesto gastado): la escarchada
            _blit(p, _word(win, st, L, k, "f", w, h, dpr), _scaled(box, s, dy), a * frost.PEND)
            continue
        if active:
            u = frost.wipe(tw)
            R = _scaled(box, s * (1 + 0.02 * u), dy)
            gw, gh = R.width() * 1.35, R.height() * 1.6  # el vaho de alrededor se aclara con el color del acento
            _blit(p, st.get("aura"), QRectF(R.center().x() - gw / 2, R.center().y() - gh / 2, gw, gh),
                  0.4 * a * min(1.0, 1.5 * u))
            if win.bloom_k:  # resplandor común de la palabra que suena (0 en Ligera)
                p.setOpacity(1.0)
                win.finish.draw_bloom(p, cpm, R, L["rim"], 0.5 * a * min(1.0, 1.5 * u) * win.bloom_k, 1.05)
            if u < 1:  # el dedo escribe: a su izquierda limpio, a su derecha aún escarcha
                fpm = _word(win, st, L, k, "f", w, h, dpr)
                cut = R.width() * u
                if fpm is not None:
                    sw = fpm.width() * u
                    _blit(p, fpm, QRectF(R.x() + cut, R.y(), R.width() - cut, R.height()), a * frost.PEND,
                          QRectF(sw, 0, fpm.width() - sw, fpm.height()))
                _blit(p, cpm, QRectF(R.x(), R.y(), cut, R.height()), a, QRectF(0, 0, cpm.width() * u, cpm.height()))
            else:
                _blit(p, cpm, R, a)
            live.append((R, u, tw))
            continue
        c = frost.clarity(tw, dur)  # cantada: el vaho la vuelve a cubrir despacio
        R = _scaled(box, s, dy)
        _blit(p, cpm, R, a * c)
        if c < 1:
            _blit(p, L["f"].get(k), R, a * (1 - c) * 0.5)


def _drop_at(p, st, x, y, scale, a, trail, h):
    pm = st.get("drop")
    if pm is None:
        return
    dw, dh = pm.width() / pm.devicePixelRatio() * scale, pm.height() / pm.devicePixelRatio() * scale
    if trail > 0:  # la estela que deja limpia
        tl = trail * 0.24 * h
        g = QLinearGradient(0, y - tl, 0, y)
        g.setColorAt(0, QColor(200, 225, 255, 0))
        g.setColorAt(1, QColor(200, 225, 255, 70))
        p.setOpacity(a)
        p.fillRect(QRectF(x - dw * 0.16, y - tl, dw * 0.32, tl), g)
    _blit(p, pm, QRectF(x - dw / 2, y - dh * 0.3, dw, dh), a)


def _drips(win, st, p, now, w, h, live, light):
    """Golpe (canal fuerte): gotas nuevas que resbalan; y la yema del dedo sobre la palabra que se escribe."""
    beats = sorted(set(win.beats))[-(1 if light else 3):]
    for x, y, scale, a, trail in frost.drips(beats, now, 1 if light else 2):
        _drop_at(p, st, x * (w - win.reserved), y * h, scale, a * 0.95, trail, h)
    if light:
        return
    for R, u, tw in live:
        if u < 1:
            gx, gy, s = R.x() + R.width() * u, R.center().y(), 0.11 * h
            _blit(p, st.get("glint"), QRectF(gx - s / 2, gy - s / 2, s, s), 0.55 * (1 - u * 0.5))


def _prebake(win, st, L, w, h, dpr):
    """Con lo que sobre del presupuesto: escarchadas de la línea y desempañada de su primera palabra."""
    for k, box in enumerate(L["boxes"]):
        if box is not None:
            _word(win, st, L, k, "f", w, h, dpr)
    if L["boxes"] and L["boxes"][0] is not None:
        _word(win, st, L, 0, "c", w, h, dpr)


def _porthole(p, s, w, h, avail, light):
    """Modo sin letra: la carátula tras un círculo desempañado, con gotas; bokeh abajo que sigue la música."""
    side = round(min(0.3 * h, 0.3 * avail))
    pm = s.cover(side)
    r = side / 2 * (1 + 0.02 * s.beat)
    c = QPointF(avail / 2, 0.24 * h)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.setPen(Qt.NoPen)
    halo = QRadialGradient(c, 1.5 * r)  # borde difuso del vaho retirado
    for at, a in ((0.6, 0), (0.68, 120), (1.0, 0)):
        halo.setColorAt(at, _c(frost.ICE, a))
    p.setBrush(halo)
    p.drawEllipse(c, 1.5 * r, 1.5 * r)
    glass = QPainterPath()
    glass.addEllipse(c, r, r)
    p.save()
    p.setClipPath(glass)
    p.drawPixmap(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(_c(WHITE, 130), max(1.5, 0.004 * h)))
    p.drawEllipse(c, r, r)
    p.setPen(Qt.NoPen)
    for k in range(3 if light else 6):  # gotas que resbalan del borde
        ang = math.pi * (0.18 + 0.64 * ((k * 0.618) % 1))
        x, y0 = c.x() + r * math.cos(ang), c.y() + r * math.sin(ang)
        run = (s.pos * (0.11 + 0.03 * (k % 3)) + 0.37 * k) % 1
        y = y0 + 0.09 * h * run * run
        fade = 1 - run
        p.setBrush(_c(frost.ICE, 90 * fade))
        p.drawRoundedRect(QRectF(x - 1, y0, 2, y - y0), 1, 1)
        p.setBrush(_c(WHITE, 210 * fade))
        p.drawEllipse(QPointF(x, y), 0.005 * h, 0.0075 * h)
    n = 7 if light else 14
    step = 0.84 * avail / n
    tint = color.mix(tuple(s.win.rgb), WHITE, 0.45)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for i, v in enumerate(s.levels(n)):  # luces de ciudad desenfocadas: suben y crecen con su banda
        x = 0.08 * avail + (i + 0.5) * step
        y = (0.9 - 0.11 * v) * h
        br = min(0.55 * step, (0.016 + 0.034 * v) * h)
        g = QRadialGradient(x, y, br)
        for at, a in ((0, 90 + 110 * v), (0.75, 70 + 100 * v), (1, 0)):
            g.setColorAt(at, _c(tint if i % 3 else (255, 196, 120), a))
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), br, br)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "frost")
    st["baked"] = 0
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    img = _cover(win)
    key = (w, h, tuple(win.rgb), img.cacheKey() if img is not None else 0, light, dpr, win.reserved)
    if st.get("key") != key:
        _reset(win, st, key, w, h, light, dpr)
    playing = bool(win.snap and win.snap.get("playing"))
    if not playing:  # en pausa no hay prisa: todo de una vez, y dos fotogramas iguales dan la misma imagen
        st["baked"] = -10 ** 6
    _bake(st, playing)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    hole, flash = _world(win, st, p, now, pos, w, h, A, light)
    avail = w - win.reserved
    message = color.legible(color.mix(st["accent"], WHITE, 0.3), frost.FOG)
    if vistas.status(win, p, message):
        return _flash(p, flash, w, h)
    idx, times, ends = _filtered(win, st)
    old, new = arc.pair(times, ends, pos) if times else (-1, -1)
    if new < 0:  # antes de la primera línea: aparece 0,3 s antes
        old, new = -1, 0 if times else -1
    if new < 0:
        return win._message(p, "♪", rgb=message)
    if old >= 0:
        a_old, a_new = arc.crossfade(pos, ends[old], times[new])
        t_in = arc.cross_start(ends[old], times[new]) + 0.08
    else:
        a_old, a_new = 0.0, effects.out_quint((pos - times[new] + 0.3) / 0.3)
        t_in = times[new] - 0.3
    fade = arc.seek_fade(st, pos)
    if fade < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * fade
    if new == len(times) - 1:  # última línea: se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    if a_new <= 0.004 and a_old <= 0.004:
        return win._message(p, "♪", rgb=message)
    L = _line(win, st, idx[new], ends[new], w, h)
    boxes = [b for b in L["boxes"] if b is not None]
    if boxes:  # caja de la letra (con aire) que la escarcha nunca pisa
        x0, y0 = min(b.left() for b in boxes), min(b.top() for b in boxes)
        x1, y1 = max(b.right() for b in boxes), max(b.bottom() for b in boxes)
        m = round(0.04 * h)
        st["text_rect"] = (round(x0) - m, round(y0) - m, round(x1 - x0) + 2 * m, round(y1 - y0) + 2 * m)
    s = vistas.solo(win, now)
    if s:  # el título baja bajo el círculo
        _porthole(p, s, w, h, avail, light)
        p.save()
        k = 1 - s.level * (1 - min(1.0, avail / (1.1 * h)))  # en vertical, además encoge
        p.translate(avail / 2, (frost.TEXT_Y + s.level * (0.6 - frost.TEXT_Y)) * h)
        p.scale(k, k)
        p.translate(-avail / 2, -frost.TEXT_Y * h)
    rows = max(L["rows"], 1)
    vh = (0.3 + 0.17 * rows) * h  # velo detrás de la letra: más denso con el círculo limpio
    _blit(p, st.get("veil"), QRectF(0.03 * avail, frost.TEXT_Y * h - vh / 2, 0.94 * avail, vh),
          min(1.0, 0.45 + 0.25 * A.lift + 0.2 * hole))
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    live = []
    if old >= 0 and a_old > 0.004:
        _draw_line(win, st, p, _line(win, st, idx[old], ends[old], w, h), pos, a_old, 0.0, w, h, light, dpr, [], True)
    if a_new > 0.004:
        _draw_line(win, st, p, L, pos, a_new, t_in, w, h, light, dpr, live, False)
    _drips(win, st, p, now, w, h, live, light)
    for M_ in [L] + ([_line(win, st, idx[new + 1], ends[new + 1], w, h)]
                     if new + 1 < len(times) and pos > times[new + 1] - 1.0 else []):
        _prebake(win, st, M_, w, h, dpr)
    for k in range(len(L["boxes"])):  # y las desempañadas que falten de la línea actual
        if L["boxes"][k] is not None:
            _word(win, st, L, k, "c", w, h, dpr)
    if s:
        p.restore()
    _flash(p, flash, w, h)


def _flash(p, flash, w, h):
    """Fogonazo del impacto del drop: ≤ 0,18 y ≤ 2 fotogramas."""
    if flash > 0:
        p.setOpacity(flash)
        p.fillRect(QRectF(0, 0, w, h), _c(frost.ICE))
    p.setOpacity(1.0)

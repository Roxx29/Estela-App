"""Nueva York (pintura): graffiti nocturno. Cielo con niebla de sodio, rascacielos con ventanas que se encienden
con la música, lluvia oblicua y gotas desenfocadas delante; la letra se pega palabra a palabra en placas negras
(crucigrama, lógica en nyc.py) y cada palabra entra como un trazo de spray.

Orden: cielo → torres altas (estribillo) → rascacielos y ventanas → lluvia → nube de spray → placas y letra
(con chorretones) → gotas delanteras → banda de estación. Momento firma del drop: «tag con chorretones».
"""
import bisect
import math
import random
import zlib

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF, QRadialGradient, QTransform)

from . import arc, backdrop, effects, lyrics, nyc, vistas

PAD, RADIUS, BAND, STRIP = 0.16, 0.18, 0.19, 0.07  # placa (unidades); banda de estación (·alto) y su franja
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma
M = 0.03  # margen de las capas con paralaje (·lado)
WHITE = (255, 255, 255)
RAIN = (190, 205, 230)
SKY_TOP, SKY_MID = (4, 5, 11), (13, 13, 22)


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _hash(i, s=0):
    """Aleatorio determinista 0..1 sin el patrón regular de effects.jit (ventanas vecinas distintas)."""
    return ((i * 2654435761 + s * 40503 + 12345) >> 7 & 1023) / 1023


def _pixmap(w, h, dpr, fill=Qt.transparent):
    pm = QPixmap(max(1, math.ceil(w * dpr)), max(1, math.ceil(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(fill)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    q.setPen(Qt.NoPen)
    return pm, q


def _mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


# --- escena (horneada) ---

def _sky(w, h, dpr, img, margin):
    """Cielo con niebla de sodio y nubes bajas; con fondo «portada», la portada en gris oscurecida."""
    mx, my = (M * w, M * h) if margin else (0.0, 0.0)
    W, H = w + 2 * mx, h + 2 * my
    pm, q = _pixmap(W, H, dpr, QColor(*SKY_TOP))
    if img is not None:  # portada en blanco y negro, oscurecida: la ciudad y las placas mandan
        g = img.convertToFormat(QImage.Format_Grayscale8)
        x, y, cw, ch = backdrop.cover_rect(W / max(1.0, H), 1.15)
        q.drawImage(QRectF(0, 0, W, H), g, QRectF(x * g.width(), y * g.height(), cw * g.width(), ch * g.height()))
        q.fillRect(QRectF(0, 0, W, H), QColor(0, 0, 0, 170))
    else:
        g = QLinearGradient(0, 0, 0, H)
        g.setColorAt(0, _c(SKY_TOP))
        g.setColorAt(0.45, _c(SKY_MID))
        g.setColorAt(0.78, _c(_mix(SKY_MID, nyc.SODIUM, 0.20)))
        g.setColorAt(1, _c(_mix(SKY_MID, nyc.SODIUM, 0.10)))
        q.fillRect(QRectF(0, 0, W, H), g)
        mx_, my_, mr = 0.80 * W, 0.17 * H, 0.032 * h  # luna tras la neblina
        halo = QRadialGradient(mx_, my_, 6 * mr)
        halo.setColorAt(0, _c((255, 236, 210), 60))
        halo.setColorAt(1, _c((255, 236, 210), 0))
        q.fillRect(QRectF(0, 0, W, H), halo)
        q.setBrush(_c((236, 226, 210), 210))
        q.drawEllipse(QPointF(mx_, my_), mr, mr)
        rnd = random.Random(7)
        for _ in range(7):  # nubes bajas iluminadas desde abajo por la ciudad
            cx, cy = rnd.uniform(0, W), rnd.uniform(0.18, 0.5) * H
            rx, ry = rnd.uniform(0.18, 0.34) * W, rnd.uniform(0.04, 0.08) * H
            n = QRadialGradient(0, 0, 1)
            n.setColorAt(0, _c(_mix(SKY_MID, nyc.SODIUM, 0.16), 120))
            n.setColorAt(1, _c(SKY_MID, 0))
            q.save()
            q.translate(cx, cy)
            q.scale(rx, ry)
            q.setBrush(n)
            q.drawEllipse(QPointF(0, 0), 1, 1)
            q.restore()
    glow = QRadialGradient(W / 2, 0.86 * H, 0.6 * W)  # resplandor de la ciudad sobre el horizonte
    glow.setColorAt(0, _c(nyc.SODIUM, 46))
    glow.setColorAt(1, _c(nyc.SODIUM, 0))
    q.fillRect(QRectF(0, 0, W, H), glow)
    q.end()
    return pm


def _towers(w, h, dpr, tall, margin):
    """Silueta de rascacielos con depósitos de agua y agujas; devuelve (pixmap, y de arriba, ventanas).

    tall: la capa alta del estribillo (más lejana: más clara por la niebla, con sus ventanas horneadas)."""
    rnd = random.Random(29 if tall else 11)
    mx = M * w if margin else 0.0
    W = w + 2 * mx
    base = h * (1 - BAND) + (M * h if margin else 0.0)
    top0 = (0.16 if tall else 0.40) * h
    hb = base - top0
    pm, q = _pixmap(W, hb, dpr)
    body = (14, 15, 24) if tall else (5, 6, 10)
    wins, beacons = [], []
    x = -rnd.uniform(0, 0.05) * w
    while x < W:
        bw = rnd.uniform(0.06, 0.13 if tall else 0.10) * w
        bh = (rnd.uniform(0.34, 0.62) if tall else rnd.uniform(0.12, 0.30) * (1.35 if rnd.random() < 0.15 else 1)) * h
        bh = min(bh, hb - 0.06 * h)
        top = hb - bh
        q.setBrush(_c(body))
        q.drawRect(QRectF(x, top, bw - 2, bh + 2))
        if tall and rnd.random() < 0.6:  # escalonados art déco y aguja (siluetas de Manhattan)
            for k in (1, 2):
                sw = bw * (1 - 0.28 * k)
                q.drawRect(QRectF(x + (bw - sw) / 2, top - 0.035 * h * k, sw - 2, 0.035 * h * k + 2))
            q.drawRect(QRectF(x + bw / 2 - 1.5, top - 0.07 * h - 0.06 * h, 3, 0.06 * h))
            beacons.append((x + bw / 2, top - 0.13 * h))
        elif not tall and rnd.random() < 0.32:  # depósito de agua en la azotea
            tx = x + rnd.uniform(0.15, 0.6) * bw
            tw = 0.018 * h
            q.drawRect(QRectF(tx, top - 0.012 * h, 2, 0.012 * h))
            q.drawRect(QRectF(tx + tw - 2, top - 0.012 * h, 2, 0.012 * h))
            q.drawRect(QRectF(tx - 1, top - 0.034 * h, tw + 2, 0.022 * h))
            q.drawPolygon(QPolygonF([QPointF(tx - 2, top - 0.034 * h), QPointF(tx + tw / 2, top - 0.046 * h),
                                     QPointF(tx + tw + 2, top - 0.034 * h)]))
        elif not tall and bh > 0.26 * h:
            q.drawRect(QRectF(x + bw / 2 - 1.5, top - 0.05 * h, 3, 0.05 * h))
            beacons.append((x + bw / 2, top - 0.05 * h))
        ww, wh = max(2.5, 0.0055 * w), max(3.5, 0.0085 * h)
        sx, sy = ww * 2.3, wh * 2.2
        cols, rows = int((bw - 10) / sx), int((bh - 10) / sy)
        for cx in range(cols):
            for cy in range(rows):
                wins.append((x + 6 + cx * sx, top + 6 + cy * sy, ww, wh))
        x += bw
    if tall:  # ventanas lejanas, tenues, dentro de la misma capa
        for i, r in enumerate(wins):
            if _hash(i, 3) < 0.22:
                q.fillRect(QRectF(*r), _c(nyc.SODIUM, 50 + 60 * _hash(i, 4)))
        wins = []
    haze = QLinearGradient(0, hb, 0, hb - 0.16 * h)  # niebla de sodio al pie de los edificios
    haze.setColorAt(0, _c(nyc.SODIUM, 60 if tall else 44))
    haze.setColorAt(1, _c(nyc.SODIUM, 0))
    q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    q.fillRect(QRectF(0, 0, W, hb), haze)
    q.end()
    return pm, top0, wins, beacons


def _lit(w, h, dpr, wins, lo, hi, margin):
    """Ventanas encendidas cuyo azar cae en [lo, hi): sodio cálido y alguna azul de televisor."""
    mx = M * w if margin else 0.0
    base = h * (1 - BAND) + (M * h if margin else 0.0)
    pm, q = _pixmap(w + 2 * mx, base - 0.40 * h, dpr)
    for i, r in enumerate(wins):
        k = _hash(i)
        if lo <= k < hi:
            tv = _hash(i, 9) < 0.12
            q.fillRect(QRectF(*r), _c((170, 200, 255) if tv else nyc.SODIUM, 150 + 90 * _hash(i, 5)))
    q.end()
    return pm


def _sprite(rgb, a=255, core=0.0):
    """Punto de luz difuso 64×64 (nube de spray, gotas desenfocadas, niebla del spray)."""
    pm, q = _pixmap(64, 64, 1)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(_mix(rgb, WHITE, core), a))
    g.setColorAt(0.45, _c(rgb, a * 0.55))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 64, 64), g)
    q.end()
    return pm


def _build(win, st, w, h, light, dpr, accent):
    """Hornea la escena repartida en fotogramas: el cielo en el primero; ciudad y capa alta en los siguientes."""
    mode = win.nyc_bg
    tex = win.backdrop.tex if mode == "cover" else None
    img = tex[0] if tex is not None else None
    key = (w, h, light, dpr, mode, img.cacheKey() if img is not None else None, win.reserved)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["sky"] = _sky(w, h, dpr, img, not light) if mode != "city" else None
        st["towers"] = st["tall"] = st["flat"] = None
        return
    if st.get("acc") != accent:
        st["acc"] = accent
        st["mist"] = _sprite(accent, 200, 0.3)
        st["beacon"] = _sprite((255, 50, 40), 255, 0.6)
        st["bokeh"] = (_sprite(nyc.SODIUM, 120), _sprite(accent, 110))
    if mode == "city":
        return
    margin = not light
    if st["towers"] is None:
        st["towers"] = _towers(w, h, dpr, False, margin)
        wins = st["towers"][2]
        st["lit_v"] = _lit(w, h, dpr, wins, 0.0, 0.12, margin)
        both = QPixmap(st["towers"][0])  # silueta con las ventanas de la estrofa: un solo volcado por fotograma
        q = QPainter(both)
        q.drawPixmap(0, 0, st["lit_v"])
        q.end()
        st["towers_v"] = both
        st["lit_x"] = _lit(w, h, dpr, wins, 0.12, 0.35, margin)
        st["off_order"] = sorted((r for i, r in enumerate(wins) if _hash(i) < 0.35), key=lambda r: _hash(int(r[0] * 7 + r[1] * 13), 6))
    elif st["tall"] is None:
        st["tall"] = _towers(w, h, dpr, True, margin)
    elif light and st["flat"] is None:  # Ligera: estrofa y estribillo en dos imágenes opacas, sin paralaje
        flats = []
        for chorus in (False, True):
            pm, q = _pixmap(w, h, dpr, QColor(0, 0, 0))
            q.drawPixmap(0, 0, st["sky"])
            if chorus:
                q.drawPixmap(QPointF(0, st["tall"][1]), st["tall"][0])
            q.drawPixmap(QPointF(0, st["towers"][1]), st["towers"][0])
            q.drawPixmap(QPointF(0, st["towers"][1]), st["lit_v"])
            if chorus:
                q.drawPixmap(QPointF(0, st["towers"][1]), st["lit_x"])
            q.end()
            flats.append(pm)
        st["flat"] = flats


def _city(win, p, w, h, pos, cam, light):
    """Fondo «Ciudad»: plano de Manhattan girado 29° con coches por las avenidas (se paran con la pausa)."""
    p.fillRect(QRectF(0, 0, w, h), QColor(18, 18, 22))
    p.save()
    p.translate(w / 2 + 0.5 * cam[0], h / 2 + 0.5 * cam[1])
    p.rotate(29)
    k = h / 1080
    av, sg = 300 * k, 64 * k
    reach = math.hypot(w, h) / 2 + av
    p.setPen(QPen(QColor(255, 255, 255, 8), 1))
    for i in range(-int(reach / sg) - 2, int(reach / sg) + 3):
        p.drawLine(QPointF(-reach, i * sg), QPointF(reach, i * sg))
    p.setPen(QPen(QColor(255, 255, 255, 20), 2))
    n_av = int(reach / av) + 2
    for i in range(-n_av, n_av + 1):
        p.drawLine(QPointF(i * av, -reach), QPointF(i * av, reach))
    p.setPen(Qt.NoPen)
    for c in range(8 if light else 24):
        lane = (c * 7919) % (2 * n_av + 1) - n_av
        down = c % 2 == 0
        y = ((pos * (90 + c % 5 * 25) * k + c * 977) % (2 * reach)) - reach
        y = y if down else -y
        x = lane * av + (-4 if down else 4) * k
        p.setBrush(QColor(255, 244, 220, 200) if down else QColor(255, 60, 50, 200))
        p.drawEllipse(QPointF(x - 3 * k, y), 2.2 * k, 2.2 * k)
        p.drawEllipse(QPointF(x + 3 * k, y), 2.2 * k, 2.2 * k)
        p.setBrush(QColor(255, 244, 220, 40) if down else QColor(255, 60, 50, 40))
        p.drawRect(QRectF(x - 5 * k, y - (30 * k if down else 0), 10 * k, 30 * k))
    p.restore()


def _scene(win, st, p, now, pos, w, h, A, light, cam, zoom):
    """Cielo, torres altas (estribillo), rascacielos con ventanas (golpe, drop y final) y lluvia."""
    if win.nyc_bg == "city":
        _city(win, p, w, h, pos, cam, light)
    elif st["sky"] is not None:
        dt = now - win.drop_t
        strength = st.get("arc_drop", (0, 1.0))[1]
        dim = 1 - (1 - nyc.gather(dt)) * strength
        lit = max(A.chorus, nyc.hold(dt) * strength)  # ventanas del estribillo (y las que enciende el drop)
        r = nyc.wave(dt) if dt < 3.6 else 1e9
        towers = st["towers"]
        if light:
            flat = st["flat"]
            if flat is None:
                p.drawPixmap(0, 0, st["sky"])
            else:
                p.drawPixmap(0, 0, flat[0])
                c = A.chorus if r >= w else lit
                if c > 0.01:
                    p.save()
                    if r < w and A.chorus < 0.99:
                        p.setClipRect(QRectF(w / 2 - r, 0, 2 * r, h))
                    p.setOpacity(c)
                    p.drawPixmap(0, 0, flat[1])
                    p.restore()
            ox, oy = 0.0, towers[1] if towers else 0.0
        else:
            p.drawPixmap(QPointF(-M * w + 0.25 * cam[0], -M * h + 0.25 * cam[1]), st["sky"])  # sin escalar: barato
            tall = st["tall"]
            if tall is not None and A.chorus > 0.01:
                p.setOpacity(A.chorus)
                p.drawPixmap(QPointF(-M * w + 0.4 * cam[0], tall[1] + 0.4 * cam[1]), tall[0])
            ox, oy = -M * w + 0.55 * cam[0], (towers[1] + 0.55 * cam[1]) if towers else 0.0
            if towers is not None:
                p.setOpacity(1.0)
                p.drawPixmap(QPointF(ox, oy), st["towers_v"])
                off = 1 - dim * (1 - 0.5 * A.outro)
                if off > 0.01:  # recogida del drop y final: la silueta sin ventanas encima las apaga
                    p.setOpacity(off)
                    p.drawPixmap(QPointF(ox, oy), towers[0])
                if lit > 0.01:
                    p.save()
                    if r < w:
                        p.setClipRect(QRectF(w / 2 - r, 0, 2 * r, h))
                    p.setOpacity(dim * lit * (1 - 0.5 * A.outro))
                    p.drawPixmap(QPointF(ox, oy), st["lit_x"])
                    p.restore()
        p.setOpacity(1.0)
        if towers is not None:
            wins = towers[2]
            if A.beat > 0.02 and wins:  # golpe: parpadeo de un 6 % de ventanas al azar
                n = max(1, len(wins) * 6 // 100)
                seed = int(win.beat_t * 1000)
                a = 230 * A.beat * dim
                for j in range(n if not light else n // 2):
                    x, y, ww, wh = wins[(seed * 7919 + j * 104729) % len(wins)]
                    p.fillRect(QRectF(x + ox, y + oy, ww, wh), _c(nyc.SODIUM, a))
            on = [(bx + ox, by + oy, 1.0) for bx, by in towers[3]]
            tall = st.get("tall")
            if tall is not None and A.chorus > 0.01:
                tx, ty = (0.0, tall[1]) if light else (-M * w + 0.4 * cam[0], tall[1] + 0.4 * cam[1])
                on += [(bx + tx, by + ty, A.chorus) for bx, by in tall[3]]
            beacon = st.get("beacon")
            for j, (bx, by, f) in enumerate(on):  # balizas rojas de las agujas: 0,4 s de cada 1,6 s
                ph = (pos + 0.37 * j) % 1.6
                if ph < 0.4 and beacon is not None:
                    s = 0.012 * h
                    p.setOpacity(f * math.sin(math.pi * ph / 0.4) * (1 - A.outro))
                    p.drawPixmap(QRectF(bx - s, by - s, 2 * s, 2 * s), beacon, QRectF(0, 0, 64, 64))
            p.setOpacity(1.0)
            if A.outro > 0.01:  # final: las ventanas se apagan de una en una
                order = st["off_order"]
                for x, y, ww, wh in order[:int(A.outro * len(order))]:
                    p.fillRect(QRectF(x + ox - 0.5, y + oy - 0.5, ww + 1, wh + 1), QColor(5, 6, 10))
    _rain(st, p, w, h, pos, A, light, cam)


def _rain(st, p, w, h, pos, A, light, cam):
    """Lluvia oblicua (viento de 12°), por posición: en pausa queda quieta. Más densa con la energía."""
    n = int((22 if light else 80) * (0.6 + 0.6 * A.energy + 0.3 * A.chorus) * (1 - 0.7 * A.outro))
    if n <= 0:
        return
    tilt = 0.21
    a = 64 * (0.7 + 0.3 * A.lift)
    p.setRenderHint(QPainter.Antialiasing, False)
    span = w + 0.3 * h
    for layer, (pen, k) in enumerate(((QPen(_c(RAIN, 0.6 * a), 1), 0.7), (QPen(_c(RAIN, a), 1.4), 1.0))):
        p.setPen(pen)
        segs = []
        for i in range(layer, n, 2):
            r1, r2 = _hash(i, 21), _hash(i, 22)
            ln = (0.025 + 0.045 * r1) * h * k
            y = ((pos * (1.0 + 0.6 * r2) * h * k + r1 * h * 3) % (h + ln)) - ln
            x = (r2 * span - 0.15 * h + y * tilt + k * cam[0]) % span - 0.15 * h
            segs.append(QLineF(x, y, x - ln * tilt, y + ln))
        p.drawLines(segs)  # una llamada por capa
    p.setPen(Qt.NoPen)
    p.setRenderHint(QPainter.Antialiasing)


def _bokeh(st, p, w, h, pos, A, cam):
    """Seis gotas grandes desenfocadas delante (paralaje 1,3): bajan despacio y brillan con el estribillo."""
    sprites = st.get("bokeh")
    if not sprites:
        return
    sized = st.get("bokeh_px")
    if sized is None or sized[0] != (h, sprites):  # horneadas a su tamaño: se vuelcan sin escalar
        sized = st["bokeh_px"] = ((h, sprites), [sprites[i % 2].scaled(round(2 * (0.07 + 0.07 * _hash(i, 31)) * h),
                                                                        round(2 * (0.07 + 0.07 * _hash(i, 31)) * h),
                                                                        Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                                                 for i in range(6)])
    for i, pm in enumerate(sized[1]):
        s = pm.width() / 2
        x = (_hash(i, 32) * 1.1 - 0.05) * w + 1.3 * cam[0]
        y = ((_hash(i, 33) + pos * (0.006 + 0.01 * _hash(i, 34))) % 1.2 - 0.1) * h + 1.3 * cam[1]
        p.setOpacity((0.10 + 0.14 * A.lift) * (1 - 0.6 * A.outro))
        p.drawPixmap(QPointF(round(x - s), round(y - s)), pm)
    p.setOpacity(1.0)


# --- letra ---

def word_pm(win, st, text, px, force=False):
    """Palabra blanca horneada: (pixmap, margen x, margen y) con los márgenes en fracción del texto.

    Margen vertical max(6, 0,22·px): las tildes de las mayúsculas (ÁÉÍÓÚÑ) no se cortan. None si este
    fotograma ya horneó BAKES (salvo force)."""
    font = win._font(px, True, "heavy")
    fm = QFontMetricsF(font)
    px = min(px, px * 1.5 * max(1, win.width()) / max(1.0, fm.horizontalAdvance(text)))  # 4K o título largo
    dpr = win.devicePixelRatioF()
    key = (text, round(px), dpr)
    cache = st.setdefault("pms", {})
    out = cache.get(key)
    if out is not None or (not force and st.get("baked", 0) >= BAKES):
        return out
    st["baked"] = st.get("baked", 0) + 1
    font = win._font(px, True, "heavy")
    fm = QFontMetricsF(font)
    adv, fh = max(1.0, fm.horizontalAdvance(text)), fm.height()
    pad, padx = max(6, math.ceil(0.22 * px)), math.ceil(0.05 * px)
    pm, q = _pixmap(adv + 2 * padx, fh + 2 * pad, dpr)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setFont(font)
    q.setPen(QColor(255, 255, 255))
    q.drawText(QPointF(padx, pad + fm.ascent()), text)
    q.end()
    out = (pm, padx / adv, pad / fh)
    while len(cache) >= 90:  # nunca clear(): fuera la más antigua
        cache.pop(next(iter(cache)))
    cache[key] = out
    st["head"] = pad / fh
    return out


def box(r, ex, ey):
    """Rectángulo donde pintar la imagen de word_pm para que las letras caigan en r."""
    return QRectF(r.x() - r.width() * ex, r.y() - r.height() * ey, r.width() * (1 + 2 * ex), r.height() * (1 + 2 * ey))


def _lines(win, st):
    """Líneas con texto (no «♪») y sus inicios; una vez por letra."""
    c = st.get("tl")
    if c is None or c[0] is not win.lines:
        tl = [i for i, (_, x) in enumerate(win.lines) if any(ch.isalnum() for ch in x)]
        c = st["tl"] = (win.lines, tl, [win.lines[i][0] for i in tl])
    return c[1], c[2]


def _line(win, st, pos, fm):
    """Bloque que toca, una vez por línea: palabras, inicios, rectángulos, inicio de la siguiente, fin…"""
    title = win.snap["title"].upper()
    tl, starts_tl = _lines(win, st)
    k = bisect.bisect_right(starts_tl, pos) - 1
    key = (tl[k] if k >= 0 else None, title)
    cur = st.get("line")
    if cur and cur[0] == key and cur[1] is win.lines:
        return cur[2]
    fh = fm.height()
    if k < 0:  # antes de la primera línea: el título solo
        ws, starts = [title], [0.0]
    else:
        i = tl[k]
        ws = [x.upper() for x in lyrics.words(win.lines[i][1])]
        starts = lyrics.word_times(win.lines, i)
        if k > 0:  # abre con la protagonista de la anterior: el paso entre líneas es un corte en continuidad
            pw = lyrics.words(win.lines[tl[k - 1]][1])
            ws.insert(0, pw[nyc.hero([False] + [nyc.paren(x) for x in pw]) - 1].upper())
        else:
            ws.insert(0, title)
        starts.insert(0, min(win.lines[i][0], starts[0]) - 1e-3)
    t_next = (min(win.lines[tl[k + 1]][0], lyrics.word_times(win.lines, tl[k + 1])[0]) - 1e-3
              if k + 1 < len(tl) else None)
    durs = [max(0.0, min(1.5, b - a)) for a, b in zip(starts, starts[1:] + [t_next or starts[-1] + 1.0])]
    info = [(fm.horizontalAdvance(x) / fh, d, len(x), nyc.paren(x)) for x, d in zip(ws, durs)]
    first = None
    if k > 0:
        prev_last = lyrics.word_times(win.lines, tl[k - 1])[-1]
        first = nyc.size(len(ws[0]), max(0.0, min(1.5, starts[0] - prev_last))) * 0.6
    rects = nyc.place(info, zlib.crc32(f"{title}|{key[0]}".encode()), first)
    model = win.model[tl[k]] if 0 <= k and tl[k] < len(win.model) else None
    end = model["end"] if model and model.get("end", 0) > starts[0] else (t_next if t_next is not None else starts[-1] + 1.0)
    prev_end = None
    if k > 0:
        pm_ = win.model[tl[k - 1]] if tl[k - 1] < len(win.model) else None
        prev_end = pm_["end"] if pm_ and pm_.get("end") else win.lines[tl[k - 1]][0]
    nxt = " ".join(lyrics.words(win.lines[tl[k + 1]][1])) if k + 1 < len(tl) else ""
    data = {"ws": ws, "starts": starts, "rects": rects, "t_next": t_next, "start": starts[0] + 1e-3,
            "line": key[0], "nxt": nxt, "end": end, "k": k,
            "gap_before": prev_end is not None and starts[0] - prev_end >= nyc.GAP_LONG,
            "link_gap": prev_end is not None and len(starts) > 1 and starts[1] - prev_end > nyc.LINK_GAP,
            "next_words": [x.upper() for x in lyrics.words(win.lines[tl[k + 1]][1])] if k + 1 < len(tl) else []}
    st["line"] = (key, win.lines, data)
    st["plates"] = {}
    return data


def _plate(st, rects, n, lo=0):
    """Una sola placa negra para las n primeras palabras (unión de rectángulos redondeados), en unidades."""
    plates = st["plates"]
    if (lo, n) not in plates:  # la unión aplana las curvas con tolerancia fija: se hace a ×100 (esquinas redondas)
        path = QPainterPath()
        for r in rects[lo:n]:
            q = QPainterPath()
            q.addRoundedRect(QRectF(100 * (r[0] - PAD), 100 * (r[1] - PAD), 100 * (r[2] + 2 * PAD), 100 * (r[3] + 2 * PAD)),
                             100 * RADIUS, 100 * RADIUS)
            path = path.united(q)
        plates[(lo, n)] = QTransform.fromScale(0.01, 0.01).map(path.simplified())
    return plates[(lo, n)]


def _title(win, p, r, text, pos):
    """Título de entrada: las letras empiezan separadas y se juntan en 2 s (créditos de cine)."""
    e = 1 - (1 - min(1.0, pos / 2.0)) ** 4
    font = QFont(win._font(100, True, "heavy"))
    font.setLetterSpacing(QFont.PercentageSpacing, 100 + 60 * (1 - e))
    fm = QFontMetricsF(font)
    p.save()
    p.translate(r[0] + r[2] / 2, r[1] + r[3] / 2)
    k = r[3] / fm.height()
    p.scale(k, k)
    p.setFont(font)
    p.setPen(QColor(255, 255, 255))
    p.setOpacity(min(1.0, pos / 0.4))
    p.drawText(QPointF(-fm.horizontalAdvance(text) / 2, fm.ascent() - fm.height() / 2), text)
    p.restore()


def _band(win, st, p, w, h, accent, nxt, dpr):
    """Banda de estación de metro (horneada por línea): filete blanco, círculo de línea, título y verso siguiente."""
    snap = win.snap
    metro = nyc.mta(win.rgb)
    key = (w, h, dpr, snap["title"], snap["artist"], nxt, metro)
    if st.get("band_key") != key:
        st["band_key"] = key
        bh = BAND * h
        pm, q = _pixmap(w, bh, dpr, QColor(0, 0, 0))
        band = STRIP * h
        q.fillRect(QRectF(0, 0.12 * band, w, max(2.0, 0.035 * band)), QColor(255, 255, 255))
        d = 0.5 * band
        c = QPointF(0.03 * h + d / 2, 0.58 * band)
        q.setBrush(QColor(*metro))
        q.drawEllipse(c, d / 2, d / 2)
        q.setPen(QColor(0, 0, 0) if QColor(*metro).lightnessF() > 0.6 else QColor(255, 255, 255))
        q.setFont(win._font(0.6 * d, True, "heavy"))
        q.drawText(QRectF(c.x() - d / 2, c.y() - d / 2, d, d), Qt.AlignCenter, (snap["artist"] or "?")[:1].upper())
        font = win._font(0.36 * band, True)
        fm = QFontMetricsF(font)
        tx = c.x() + d / 2 + 0.4 * d
        q.setPen(QColor(255, 255, 255))
        q.setFont(font)
        q.drawText(QRectF(tx, 0.2 * band, 0.42 * w, 0.76 * band), Qt.AlignVCenter | Qt.AlignLeft,
                   fm.elidedText(snap["title"].upper(), Qt.ElideRight, 0.4 * w))
        if nxt:
            small = win._font(0.26 * band, False)
            fs = QFontMetricsF(small)
            q.setPen(QColor(255, 255, 255, 150))
            q.setFont(small)
            q.drawText(QRectF(w - 0.03 * h - 0.46 * w, 0.2 * band, 0.46 * w, 0.76 * band), Qt.AlignVCenter | Qt.AlignRight,
                       fs.elidedText(f"SIGUIENTE  ·  {nxt.upper()}", Qt.ElideRight, 0.44 * w))
        q.end()
        st["band"] = pm
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(0, h - BAND * h), st["band"])


def _drips(p, r, dt, sc, accent, light):
    """Cinco chorretones del borde inferior de la placa r (unidades): 60-150 px, de 5 px que afinan a 1,6."""
    a = nyc.drip_alpha(dt)
    if a <= 0.01:
        return
    p.setOpacity(a * p.opacity())
    p.setBrush(_c(accent, 235))
    p.setPen(Qt.NoPen)
    y0 = r[1] + r[3] + PAD - 0.02
    for i in range(3 if light else 5):
        f = nyc.drip(dt, i)
        if f <= 0:
            continue
        x = r[0] - PAD + 0.2 + (r[2] + 2 * PAD - 0.4) * (0.08 + 0.84 * _hash(i, 41))
        ln = (60 + 90 * _hash(i, 42)) / sc * f
        w0, w1 = 5.0 / sc, (5.0 - 3.4 * f) / sc
        p.drawPolygon(QPolygonF([QPointF(x - w0 / 2, y0), QPointF(x + w0 / 2, y0),
                                 QPointF(x + w1 / 2, y0 + ln), QPointF(x - w1 / 2, y0 + ln)]))
        p.drawEllipse(QPointF(x, y0 + ln), 1.6 * w1 + 0.6 / sc, 1.9 * w1 + 0.8 / sc)  # gota en la punta
    p.setOpacity(1.0)


def _spray(st, p, R, dt, light, accent):
    """Nube de spray que estalla alrededor de la placa activa R (pantalla): halo, 40 bocanadas pegadas al borde
    (Ligera 12) y salpicaduras sólidas que vuelan más lejos."""
    spread, a = nyc.spray(dt)
    mist = st.get("mist")
    if a <= 0.01 or mist is None:
        return
    cx, cy, rw, rh = R.center().x(), R.center().y(), R.width(), R.height()
    S = min(rw, rh)
    k = 1.25 + 0.35 * spread  # halo: la pared pintada detrás del cartel
    p.setOpacity(0.6 * a)
    p.drawPixmap(QRectF(cx - k * rw / 2 - 0.3 * S, cy - k * rh / 2 - 0.3 * S, k * rw + 0.6 * S, k * rh + 0.6 * S), mist,
                 QRectF(0, 0, 64, 64))
    per = 2 * (rw + rh)

    def edge(t, out):
        d = (t % 1.0) * per  # punto del borde a la distancia d y su normal hacia fuera
        if d < rw:
            return R.left() + d, R.top() - out
        if d < rw + rh:
            return R.right() + out, R.top() + d - rw
        if d < 2 * rw + rh:
            return R.right() - (d - rw - rh), R.bottom() + out
        return R.left() - out, R.bottom() - (d - 2 * rw - rh)

    for i in range(12 if light else 40):
        x, y = edge(_hash(i, 51), (0.05 + 0.5 * _hash(i, 52)) * S * spread)
        s = S * (0.22 + 0.4 * _hash(i, 53)) * (0.6 + 0.5 * spread)
        p.setOpacity(0.55 * a * (0.5 + 0.5 * _hash(i, 54)))
        p.drawPixmap(QRectF(x - s, y - s, 2 * s, 2 * s), mist, QRectF(0, 0, 64, 64))
    p.setOpacity(a)
    p.setBrush(_c(accent))
    for i in range(6 if light else 22):  # salpicaduras
        x, y = edge(_hash(i, 55), (0.5 + 0.9 * _hash(i, 56)) * S * spread)
        r = 1.5 + 3.5 * _hash(i, 57)
        p.drawEllipse(QPointF(x, y), r, r)
    p.setOpacity(1.0)


def _prebake(win, st, L, ref):
    """Con lo que sobre del presupuesto, hornea la línea siguiente desde 1 s antes."""
    if L["t_next"] is None or win.position() < L["t_next"] - 1.0:
        return
    for x in L["next_words"]:
        if st.get("baked", 0) >= BAKES:
            return
        word_pm(win, st, x, ref)


def _solo(win, st, p, s, w, h, view, light, accent):
    """Sin letra: la carátula como cartel pegado con cinta y los rascacielos hechos vúmetro."""
    avail = w - win.reserved
    side = min(0.30 * h, 0.30 * avail)
    pm = s.cover(side)
    card = st.get("solo_card")
    if card is None or card[0] != pm.cacheKey():
        dpr, b = pm.devicePixelRatio(), 0.04 * side
        full = side + 2 * b + 0.14 * side
        c, q = _pixmap(full, full, dpr)
        o = (full - side) / 2
        q.fillRect(QRectF(o - b + 0.03 * side, o - b + 0.04 * side, side + 2 * b, side + 2 * b), QColor(0, 0, 0, 130))
        q.fillRect(QRectF(o - b, o - b, side + 2 * b, side + 2 * b), QColor(240, 238, 232))
        q.drawPixmap(QRectF(o, o, side, side), pm, QRectF(pm.rect()))
        for x, ang in ((o, -40), (o + side, 40)):  # cinta en las esquinas de arriba
            q.save()
            q.translate(x, o)
            q.rotate(ang)
            q.fillRect(QRectF(-0.13 * side, -0.035 * side, 0.26 * side, 0.07 * side), QColor(215, 200, 150, 190))
            q.restore()
        q.end()
        card = st["solo_card"] = (pm.cacheKey(), c)
    cx, cy = 0.17 * avail, 0.38 * h
    p.save()
    n = 12 if light else 24  # vúmetro de ventanas en la línea de los tejados
    step, ch = avail / n, 0.014 * h
    cw = step * 0.55
    for i, lv in enumerate(s.levels(n)):
        x = i * step + (step - cw) / 2
        for k in range(1 + int(lv * 11)):
            p.setOpacity(s.level * (0.9 if k < 8 else 1.0))
            p.fillRect(QRectF(x, view - 0.012 * h - (k + 1) * 1.6 * ch, cw, ch),
                       _c(accent) if k >= 7 else QColor(255, 196, 96))
    mist = st.get("mist")
    if mist is not None and s.beat > 0.02 and not light:  # spray al golpe
        p.setOpacity(0.7 * s.level * s.beat)
        p.drawPixmap(QRectF(cx - side, cy - side, 2 * side, 2 * side), mist, QRectF(0, 0, 64, 64))
    p.setOpacity(s.level)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.translate(cx, cy)
    p.rotate(-3)
    k = 1 + 0.025 * s.beat
    p.scale(k, k)
    vistas.blit(p, card[1], 0, 0, 1.0, s.level)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "nyc")
    st["baked"] = 0
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    snap = win.snap
    pos = win.position() if snap else 0.0
    A = arc.read(win, st, now, pos)
    accent = nyc.tone(tuple(win.rgb))
    _build(win, st, w, h, light, dpr, accent)
    if light:
        cam, zoom = (0.0, 0.0), 1.0
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        cam = (dx * w, dy * w)
    p.setOpacity(1.0)
    _scene(win, st, p, now, pos, w, h, A, light, cam, zoom)
    if not snap or snap["ad"]:
        return win._message(p, "Pon música en tu reproductor ♪" if not snap else "Anuncio · la música vuelve enseguida",
                            rgb=WHITE)
    ref = 0.3 * h  # tamaño al que se hornea cada palabra (luego se escala con la cámara de la letra)
    fm = QFontMetricsF(win._font(ref, True, "heavy"))
    L = _line(win, st, pos, fm)
    ws, starts, rects, t_next, line_start = L["ws"], L["starts"], L["rects"], L["t_next"], L["start"]
    view = h * (1 - BAND)
    top = nyc.hero([nyc.paren(x) for x in ws])
    s = vistas.solo(win, now)
    tw_ = w - s.level * (0.34 * (w - win.reserved) + win.reserved) if s else w  # sin letra: el texto, a la derecha
    ox = w - tw_ - (s.level * win.reserved if s else 0.0)
    cx, cy, sc, others = nyc.camera(pos, starts, rects, t_next, tw_, view, top)
    # la protagonista de la línea anterior (palabra 0) ya salió con su bloque: la cámara encuadra solo esta línea
    u = 1.0 if L["k"] > 0 and len(rects) > 1 else 0.0  # el enlace ya no se ve: el bloque viejo sale entero antes
    if u > 0:
        bx_, by_, bs_, _ = nyc.camera(pos, starts[1:], rects[1:], t_next, tw_, view, top - 1)
        cx, cy = cx + (bx_ - cx) * u, cy + (by_ - cy) * u
        sc = math.exp(math.log(sc) + (math.log(bs_) - math.log(sc)) * u)
    lo = 1 if u > 0 else 0
    end = t_next if t_next is not None else line_start + 4.0
    sc *= 1 + 0.04 * math.sin(math.pi * effects.clamp((pos - line_start) / max(0.1, end - line_start)))
    if not light:
        cx += math.sin(pos * 0.23) * 0.006 * w / sc
    k = max(0, bisect.bisect_right(starts, pos) - 1)
    # salida de la línea: el bloque entero (protagonista incluida) a alfa 0 antes de que caiga el siguiente
    fade = others if t_next is None else min(others, arc.crossfade(pos, L["end"], t_next)[0])
    block = arc.seek_fade(st, pos) * nyc.block_alpha(pos, line_start, L["end"], t_next, L["gap_before"])
    if L["k"] < 0:
        block = arc.seek_fade(st, pos)
    dt = now - win.drop_t
    drop_on = 0 <= dt < 3.0 and st.get("arc_drop", (0, 1.0))[1] > 0
    if drop_on and st.get("drip_key", (None,))[0] != win.drop_t:
        st["drip_key"] = (win.drop_t, L["line"], k)  # los chorretones salen de la placa que sonaba
    chorus = A.chorus > 0.5
    rot = 0.8 * math.sin(pos * 0.17) if not light else 0.0

    def screen(ux, uy):
        return ox + tw_ / 2 + (ux - cx) * sc, view / 2 + (uy - cy) * sc

    _band(win, st, p, w, h, accent, L["nxt"], dpr)  # antes que la letra: los chorretones caen por encima
    if s:
        _solo(win, st, p, s, w, h, view, light, accent)
    r = rects[k]
    if drop_on and block > 0.01:  # nube de spray detrás de la placa activa
        x0, y0 = screen(r[0] - PAD, r[1] - PAD)
        x1, y1 = screen(r[0] + r[2] + PAD, r[1] + r[3] + PAD)
        _spray(st, p, QRectF(x0, y0, x1 - x0, y1 - y0), dt, light, accent)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.translate(ox + tw_ / 2, view / 2)
    p.rotate(rot)
    p.scale(sc, sc)
    p.translate(-cx, -cy)
    plate = QColor(5, 5, 5)
    rim = QPen(QColor(255, 255, 255, 46), 1.3)
    rim.setCosmetic(True)  # trazo en píxeles de pantalla: mucho más barato que uno escalado
    if lo and k > 0 and (1 - u) * fade * block > 0.004:  # placa de la palabra de enlace, que se va
        lp = QPainterPath()
        lp.addRoundedRect(QRectF(*rects[0][:4]).adjusted(-PAD, -PAD, PAD, PAD), RADIUS, RADIUS)
        p.setOpacity((1 - u) * fade * block)
        p.fillPath(lp, plate)
    if k > lo and fade * block > 0.004:  # las ya puestas, en una sola placa
        path = _plate(st, rects, k, lo)
        p.setOpacity(fade * block)
        p.fillPath(path, plate)
        p.setRenderHint(QPainter.Antialiasing, False)  # filete tenue: sin suavizado cuesta la mitad y no se nota
        p.strokePath(path, rim)
        p.setRenderHint(QPainter.Antialiasing)
    tw = pos - starts[k]
    stamp_t = effects.clamp(tw / 0.14) if k else 1.0
    stamp = (1 + 0.35 * (1 - stamp_t) ** 3) * 1.03  # se estampa y queda a 1,03 mientras suena
    appear = effects.clamp(tw / 0.04) if k else 1.0
    bx = QRectF(r[0], r[1], r[2], r[3]).adjusted(-PAD, -PAD, PAD, PAD)
    a_k = block * appear * fade * (1 - u if k == 0 else 1.0)
    p.setOpacity(a_k)
    p.save()
    p.translate(bx.center())
    p.scale(stamp, stamp)
    p.translate(-bx.center())
    path = QPainterPath()
    path.addRoundedRect(bx, RADIUS, RADIUS)
    p.fillPath(path, plate)
    ring = QPainterPath()  # contorno del acento de la que suena, algo por dentro: no cruza las vecinas
    ring.addRoundedRect(bx.adjusted(0.45 * PAD, 0.45 * PAD, -0.45 * PAD, -0.45 * PAD), 0.7 * RADIUS, 0.7 * RADIUS)
    edge = QPen(_c(accent), 3.0)
    edge.setCosmetic(True)
    p.strokePath(ring, edge)
    p.restore()
    if chorus and block > 0.01:  # estribillo: el bloque entero con borde de neón, que se enciende parpadeando
        flick = (1, 0, 1, 0, 1, 1)[min(5, int(max(0.0, pos - line_start) / 0.22 * 6))]
        if flick:
            outline = _plate(st, rects, k + 1 if appear > 0.5 else max(1, k), lo if k >= 1 else 0)
            p.setOpacity(block * min(1.0, A.chorus))
            if not light:
                p.strokePath(outline, QPen(_c(accent, 60), 0.12))
            p.strokePath(outline, QPen(_c(accent), 0.03))
    dk = st.get("drip_key")
    if drop_on and dk and dk[1] == L["line"] and dk[2] <= k and block > 0.01:  # tag con chorretones
        p.setOpacity(block)
        _drips(p, rects[dk[2]], dt, sc, accent, light)
    intro = L["line"] is None and pos < 2.5 and not light  # antes de la primera línea: título de cine
    mist = st.get("mist")
    if k + 1 < len(rects) and mist is not None:  # anticipación: niebla del spray donde va a caer la siguiente
        tn = starts[k + 1] - pos
        if 0 < tn <= 0.08:
            rn = rects[k + 1]
            s = 0.8 * max(rn[2], rn[3])
            p.setOpacity(0.25 * effects.smooth((0.08 - tn) / 0.08) * block)
            p.drawPixmap(QRectF(rn[0] + rn[2] / 2 - s, rn[1] + rn[3] / 2 - 0.6 * s, 2 * s, 1.2 * s), mist, QRectF(0, 0, 64, 64))
    for i in range(k + 1):
        ri = rects[i]
        if intro and i == 0:
            _title(win, p, ri, ws[0], pos)
            continue
        got = word_pm(win, st, ws[i], ref, force=i == k)
        if got is None:
            continue
        pm, ex, ey = got
        alpha = block * fade * (appear if i == k else 1.0) * (1 - u if i == 0 else 1.0)
        if alpha <= 0.004:
            continue
        p.save()
        bxi = QRectF(ri[0], ri[1], ri[2], ri[3])
        if i != top and fade < 1:  # al salir sube 6 px
            p.translate(0, -6.0 / sc * (1 - fade))
        s = stamp if i == k else 1 + 0.03 * (1 - effects.smooth((pos - starts[min(i + 1, len(starts) - 1)]) / 0.25))
        p.translate(bxi.center())
        p.scale(s, s)
        if ri[4]:
            p.rotate(-90)  # vertical, leyendo hacia arriba
            bxi = QRectF(-ri[3] / 2, -ri[2] / 2, ri[3], ri[2])
        else:
            bxi = QRectF(-ri[2] / 2, -ri[3] / 2, ri[2], ri[3])
        dst = box(bxi, ex, ey)
        src = QRectF(pm.rect())
        if i < k:  # cantada: blanca al 55 %
            p.setOpacity(0.55 * alpha)
            p.drawPixmap(dst, pm, src)
        else:  # la que suena: trazo de spray de izquierda a derecha en 150 ms
            rev = 1.0 if i == 0 else effects.out_quint(tw / 0.15)
            if win.bloom_k and dst.height() * sc < 0.3 * h:  # una palabra que llena la pantalla no necesita halo
                win.finish.draw_bloom(p, pm, dst, accent, 0.7 * alpha * win.bloom_k)
            p.setOpacity(alpha)
            p.drawPixmap(QRectF(dst.x(), dst.y(), dst.width() * rev, dst.height()), pm,
                         QRectF(0, 0, src.width() * rev, src.height()))
            if rev < 1 and mist is not None:  # niebla en la cabeza del trazo
                s2 = 0.7 * bxi.height()
                p.setOpacity(0.45 * (1 - rev) * alpha)
                hx = bxi.x() + bxi.width() * rev
                p.drawPixmap(QRectF(hx - s2, bxi.center().y() - s2, 2 * s2, 2 * s2), mist, QRectF(0, 0, 64, 64))
        p.restore()
    p.restore()
    p.setOpacity(1.0)
    if not light:
        _bokeh(st, p, w, h, pos, A, cam)
    if A.outro > 0.01:  # final: la ciudad se apaga
        p.fillRect(QRectF(0, 0, w, view), QColor(0, 0, 0, round(77 * A.outro)))
    _prebake(win, st, L, ref)
    if not win.lines and win.status:
        win._message(p, win.status, y=0.80, alpha=0.5, size=0.022 * h, rgb=WHITE)
    p.setOpacity(1.0)

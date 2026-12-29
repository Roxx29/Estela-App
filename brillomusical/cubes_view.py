"""Cubos (pintura): bloques de palabra en falso 3D sobre un suelo de cubos isométricos en penumbra.

Capas: cielo con horizonte (×0,25 y zoom), ciudad de torres con ventanas (×0,5; versión alta en el estribillo),
suelo (×1, ola del golpe), cubos sueltos delante (×1,3). Todo lo estático va horneado; en Alta solo se repintan
los cubos que se mueven. Drop: «line clear» (una franja del suelo se ilumina, se borra en blanco y entra otra).
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF,
                           QRadialGradient, QTransform)

from . import arc, color, cubes, kinetic, lyrics, vinyl, vistas
from .effects import out_quint

WHITE = (255, 255, 255)
NIGHT = cubes.NIGHT
INK = (14, 10, 26)
BAKES = 3  # caras de bloque horneadas como mucho por fotograma al prehornear la línea siguiente
BAND = 4  # medias filas del suelo que borra el line clear (una franja de dos cubos de alto)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _pts(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _poly(p, rgb, *pts):
    p.setBrush(QColor(*rgb))
    p.drawPolygon(_pts(*pts))


def _column(p, x, y, hw, hh, side, rgb, base=NIGHT):
    """Cubo isométrico rápido (por fotograma): tapa en (x, y) y las dos caras de delante con `side` de alto."""
    if side > 0.5:
        _poly(p, color.mix(rgb, base, 0.45), (x - hw, y), (x, y + hh), (x, y + hh + side), (x - hw, y + side))
        _poly(p, color.mix(rgb, base, 0.68), (x + hw, y), (x, y + hh), (x, y + hh + side), (x + hw, y + side))
    _poly(p, rgb, (x, y - hh), (x + hw, y), (x, y + hh), (x - hw, y))


def _grad(y0, y1, a, b):
    g = QLinearGradient(0, y0, 0, y1)
    g.setColorAt(0, QColor(*a))
    g.setColorAt(1, QColor(*b))
    return g


def _cube(q, x, y, hw, hh, side, rgb, base, rim=55):
    """Cubo con acabado (solo en horneados): caras con degradado de oclusión, tapa con luz y filo de luz."""
    if side > 0.5:
        q.setBrush(_grad(y, y + hh + side, color.mix(rgb, base, 0.34), color.mix(rgb, base, 0.66)))
        q.drawPolygon(_pts((x - hw, y), (x, y + hh), (x, y + hh + side), (x - hw, y + side)))
        q.setBrush(_grad(y, y + hh + side, color.mix(rgb, base, 0.58), color.mix(rgb, base, 0.84)))
        q.drawPolygon(_pts((x + hw, y), (x, y + hh), (x, y + hh + side), (x + hw, y + side)))
    q.setBrush(_grad(y - hh, y + hh, color.mix(rgb, WHITE, 0.12), rgb))
    q.drawPolygon(_pts((x, y - hh), (x + hw, y), (x, y + hh), (x - hw, y)))
    if rim:
        q.setPen(QPen(QColor(255, 255, 255, rim), 1.0))
        q.drawPolyline(_pts((x - hw, y), (x, y - hh), (x + hw, y)))
        q.setPen(QPen(QColor(255, 255, 255, rim // 2), 1.0))
        q.drawPolyline(_pts((x - hw, y), (x, y + hh), (x + hw, y)))
        q.setPen(Qt.NoPen)


# --- fondo: cielo lejano (zoom), ciudad de torres (media), suelo (cerca), cubos sueltos delante ---

def _margin(w, h):
    """Margen de las capas horneadas: cubre la deriva de la cámara (y el zoom del cielo)."""
    return math.ceil(0.024 * max(w, h))


def _towers(w, h, m, c1, c2, base, gt, tw, dpr, tall):
    """Ciudad de torres de cubos en el horizonte, con ventanas; `tall`: la del estribillo, más alta y encendida."""
    s = 0.42 * tw
    y0 = 0.70 * h
    crop = y0 - 0.02 * h - 6.6 * s  # recortada a la franja de la ciudad: menos píxeles que pegar
    pm, q = _pixmap(w + 2 * m, 8.4 * s + 0.02 * h, dpr)
    q.translate(m, -crop)
    rnd = random.Random(11)
    x = -m - s
    lit = 0.35 if tall else 0.12
    while x < w + m + s:
        n = rnd.choice((1, 2, 2, 3, 3, 4))
        if tall:
            n = min(6, round(n * 1.5 + 0.4))
        far = rnd.random()
        body = color.mix(base, gt, 0.10 + 0.10 * far)
        y = y0 - 0.02 * h * far
        for k in range(n):
            top = k == n - 1
            hi = c2 if tall and top and rnd.random() < 0.4 else c1
            rgb = color.mix(body, hi, (0.6 if hi == c2 else 0.35) if tall and top else 0.0)
            yy = y - k * s
            _cube(q, x, yy, s, s / 2, s, rgb, base, 30)
            for f in (0, 1):  # ventanas: una en cada cara, encendidas al azar
                if rnd.random() < lit:
                    wx = x - 0.62 * s if f == 0 else x + 0.38 * s
                    wy = yy + (0.30 if f == 0 else 0.30) * s + 0.25 * s * rnd.random()
                    sl = 0.5 if f == 0 else -0.5
                    win = color.mix(c1, WHITE, 0.55) if tall else color.mix(gt, WHITE, 0.25)
                    q.setBrush(QColor(*win, 220 if tall else 150))
                    ww = 0.22 * s
                    q.drawPolygon(_pts((wx, wy), (wx + ww, wy + sl * ww), (wx + ww, wy + sl * ww + 0.26 * s),
                                       (wx, wy + 0.26 * s)))
        x += s * rnd.uniform(1.0, 1.9)
    q.end()
    return pm, crop


def _scene(w, h, avail, c1, c2, base, gt, dpr):
    """Capas horneadas y lista de cubos del suelo (la franja del line clear aparte)."""
    m = _margin(w, h)
    sky, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), _grad(0, h, base, base))
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*base))
    g.setColorAt(0.64, QColor(*color.mix(base, gt, 0.20)))
    g.setColorAt(1, QColor(*base))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), g)
    halo = QRadialGradient(avail / 2, 0.42 * h, 0.55 * avail)
    halo.setColorAt(0, QColor(*c1, 46))
    halo.setColorAt(1, QColor(*c1, 0))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), halo)
    hz = QLinearGradient(0, 0.60 * h, 0, 0.72 * h)  # resplandor del horizonte detrás de la ciudad
    hz.setColorAt(0, QColor(*c1, 0))
    hz.setColorAt(0.75, QColor(*color.mix(c1, WHITE, 0.3), 40))
    hz.setColorAt(1, QColor(*c1, 0))
    q.fillRect(QRectF(-m, 0.60 * h, w + 2 * m, 0.12 * h), hz)
    rnd = random.Random(7)
    for x, y, r, tint in ((0.07, 0.16, 0.050, c1), (0.17, 0.52, 0.022, c2), (0.91, 0.12, 0.034, c2),
                          (0.94, 0.47, 0.058, c1), (0.77, 0.05, 0.016, c1), (0.30, 0.09, 0.013, c2),
                          (0.04, 0.38, 0.015, c1), (0.66, 0.13, 0.010, c1)):  # cubos flotando lejos
        rr = r * h
        _cube(q, x * w, y * h, rr, rr / 2, rr, color.mix(base, tint, 0.30 if tint == c1 else 0.55), base, 35)
    for _ in range(70):
        q.setBrush(QColor(*color.mix(c1, WHITE, 0.6), rnd.randint(20, 90)))
        q.drawRect(QRectF(rnd.uniform(-m, w + m), rnd.uniform(-m, 0.6 * h), 1.5, 1.5))
    q.end()

    tw = max(48.0, w / 15)
    th = tw / 2
    y0 = 0.68 * h
    band0 = max(2, round(0.10 * h / (th / 2)))  # primera media fila de la franja (≈ 0,78 del alto)
    tiles = []  # (x, y, distancia al centro, color, tinte de la ola, media fila, distancia en la franja)
    cx, cy = avail / 2, y0 + 0.16 * h
    for j in range(int((h + m - y0) / (th / 2)) + 3):
        depth = min(1.0, j * th / 2 / (h - y0))
        for i in range(-1, int((w + m) / tw) + 2):
            x = i * tw + (j % 2) * tw / 2
            y = y0 + j * th / 2 + rnd.choice((0, 0, 0.1, 0.22, 0.4)) * th
            dist = math.hypot(x - cx, (y - cy) * 2) / (0.62 * w)
            r = rnd.random()
            if r < 0.05:  # cubos encendidos (poca área: color puro permitido)
                rgb, tint = color.mix(base, c1, 0.46), c1
            elif r < 0.08:
                rgb, tint = color.mix(base, c2, 0.58), c2  # el 2.º color vivo, nunca oscurecido (oliva)
            else:
                lit = 0.06 + 0.11 * depth + 0.05 * rnd.random() + 0.08 * max(0.0, 1 - dist)
                rgb, tint = color.mix(base, gt, round(lit * 25) / 25), c1  # pocos tonos: imágenes reutilizables
            tiles.append((x, y, dist, rgb, tint, j, min(1.0, abs(x - cx) / (0.55 * avail))))
    hw, hh = tw / 2 - 1.5, th / 2 - 0.8
    band = [t for t in tiles if band0 <= t[5] < band0 + BAND]
    blocks = {}  # un cubo horneado por color de la franja (el line clear pega imágenes, no polígonos)
    for t in band + [(0, 0, 0, WHITE, None, 0, 0)]:
        rgb = t[3]
        if rgb not in blocks:
            pm, q = _pixmap(2 * hw + 2, 2 * hh + th * 0.5 + 2, dpr)
            _cube(q, hw + 1, hh + 1, hw, hh, th * 0.5, rgb, base if rgb != WHITE else (200, 200, 210))
            q.end()
            blocks[rgb] = pm
    floor = _floor(tiles, w, h, m, y0 - hh - 2, h + m, hw, hh, th, base, dpr)
    veil, q = _pixmap(w, h, dpr)  # velo de lectura detrás de la letra
    g = QRadialGradient(avail / 2, 0.42 * h, 0.5 * avail)
    g.setColorAt(0, QColor(*base, 255))
    g.setColorAt(0.55, QColor(*base, 170))
    g.setColorAt(1, QColor(*base, 0))
    q.setTransform(QTransform().translate(avail / 2, 0.42 * h).scale(1, 0.5).translate(-avail / 2, -0.42 * h))
    q.fillRect(QRectF(-w, -2 * h, 3 * w, 6 * h), g)
    q.end()
    spot, q = _pixmap(0.4 * w, 0.17 * w, dpr)  # foco cenital que barre el suelo (en blanco: se tiñe al pintarlo)
    g = QRadialGradient(0.2 * w, 0.085 * w, 0.2 * w)
    g.setColorAt(0, QColor(255, 255, 255, 120))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    q.setTransform(QTransform().translate(0.2 * w, 0.085 * w).scale(1, 0.4).translate(-0.2 * w, -0.085 * w))
    q.fillRect(QRectF(-w, -w, 3 * w, 3 * w), g)
    q.end()
    ys = [t[1] for t in band] or [0.8 * h]
    return {"sky": sky, "towers": _towers(w, h, m, c1, c2, base, gt, tw, dpr, False),
            "tall": None, "floor": floor, "back": None, "front": None, "blocks": blocks, "veil": veil,
            "spot": spot, "tiles": tiles, "band": band, "band0": band0, "band_y": (min(ys) - hh, max(ys) + hh + th / 2),
            "hw": hw, "hh": hh, "th": th, "m": m, "y0": y0, "base": base, "args": (w, h, m, c1, c2, base, gt, tw, dpr)}


def _floor(tiles, w, h, m, top, bottom, hw, hh, th, base, dpr):
    """Suelo horneado entre `top` y `bottom` (recortado: menos píxeles que pegar). Devuelve (pixmap, top)."""
    pm, q = _pixmap(w + 2 * m, bottom - top, dpr)
    q.translate(m, -top)
    for x, y, _, rgb, *_ in tiles:
        _cube(q, x, y, hw, hh, th * 0.5, rgb, base, 40)
    q.end()
    return pm, top


def _prepare(S):
    """Capas secundarias, una por fotograma tras crear la escena (nunca al empezar un drop o un estribillo)."""
    if S["tall"] is None:
        S["tall"] = _towers(*S["args"], True)
        return
    w, h, m = S["args"][:3]
    b0 = S["band0"]
    if S["back"] is None:
        S["back"] = _floor([t for t in S["tiles"] if t[5] < b0], w, h, m, S["y0"] - S["hh"] - 2,
                           S["band_y"][1], S["hw"], S["hh"], S["th"], S["base"], S["args"][8])
    elif S["front"] is None:
        S["front"] = _floor([t for t in S["tiles"] if t[5] >= b0 + BAND], w, h, m, S["band_y"][0], h + m,
                            S["hw"], S["hh"], S["th"], S["base"], S["args"][8])


def _layer(p, pm, m, dx, dy, zoom=1.0):
    """Capa horneada con margen m desplazada (dx, dy); con zoom, escalada desde el centro."""
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr, pm.height() / dpr
    if zoom == 1.0:
        p.drawPixmap(QPointF(dx - m, dy - m), pm)
    else:
        p.drawPixmap(QRectF(dx + w / 2 - m - w * zoom / 2, dy + h / 2 - m - h * zoom / 2, w * zoom, h * zoom), pm,
                     QRectF(pm.rect()))


def _tint_spot(st, spot, rgb):
    key = ("spot", rgb)
    pm = st.get(key)
    if pm is None:
        pm = QPixmap(spot)
        q = QPainter(pm)
        q.setCompositionMode(QPainter.CompositionMode_SourceIn)
        q.fillRect(pm.rect(), QColor(*rgb))
        q.end()
        st[key] = pm
    return pm


def _line_clear(p, S, age, avail, h, fx, fy):
    """Momento firma en Alta: suelo de detrás, franja que se borra (cubos, esquirlas y barrido) y suelo de delante."""
    m, hw, hh = S["m"], S["hw"], S["hh"]
    back, btop = S["back"]
    p.drawPixmap(QPointF(fx - m, fy + btop), back)
    blocks, white = S["blocks"], S["blocks"][WHITE]
    fall = cubes.FALL * h
    p.save()
    p.translate(fx, fy)
    k = cubes.pit(age)
    if k > 0.01:  # hueco oscuro con filo de luz donde estaba la franja
        y0, y1 = S["band_y"]
        y0 += hh
        ww = S["args"][0] + 2 * m
        p.setOpacity(0.9 * k)
        p.fillRect(QRectF(-m, y0, ww, y1 - y0), QColor(*S["base"]))
        p.setOpacity(0.5 * k)
        p.fillRect(QRectF(-m, y0, ww, 2), QColor(*color.mix(WHITE, S["args"][3], 0.4)))
    for x, y, _, rgb, _, _, d in S["band"]:
        s = cubes.clear(age, d)
        if s is None or s[1] <= 0.01:
            continue
        dy, al, wh = s
        pt = QPointF(x - hw - 1, y + dy * fall - hh - 1)
        p.setOpacity(al)
        p.drawPixmap(pt, blocks[rgb])
        if wh > 0.01:
            p.setOpacity(al * wh)
            p.drawPixmap(pt, white)
    yc = (S["band_y"][0] + S["band_y"][1]) / 2
    band = S["band"]
    for k in range(24):  # esquirlas blancas que saltan del borrado
        sh = cubes.shard(k, age)
        if sh is None or not band:
            continue
        x, y = band[(k * 7) % len(band)][:2]
        sx, sy, al = sh
        r = (0.25 + 0.2 * ((k * 0.37) % 1)) * hw
        p.setOpacity(al)
        p.drawPixmap(QRectF(x + sx * h - r, y + sy * h - r, 2 * r, 2 * r), white, QRectF(white.rect()))
    sw = cubes.sweep(age)
    if sw is not None:  # barrido blanco de 6 px con su resplandor
        half, al = sw
        x0, x1 = avail / 2 - half * 0.62 * avail, avail / 2 + half * 0.62 * avail
        p.setOpacity(0.22 * al)
        p.fillRect(QRectF(x0, yc - 11, x1 - x0, 22), QColor(*color.mix(WHITE, S["args"][3], 0.3)))
        p.setOpacity(al)
        p.fillRect(QRectF(x0, yc - 3, x1 - x0, 6), QColor(*WHITE))
    p.restore()
    p.setOpacity(1.0)
    front, ftop = S["front"]
    p.drawPixmap(QPointF(fx - m, fy + ftop), front)


def _line_clear_light(p, S, age, avail):
    """Ligera: el mismo gesto en 2D (franja que se enciende, se vacía y vuelve, y el barrido)."""
    y0, y1 = S["band_y"]
    s = cubes.clear(age, 0.5)
    if s is None:
        return
    _, al, wh = s
    if wh > 0.01:
        p.setOpacity(wh * al * 0.6)
        p.fillRect(QRectF(0, y0, avail, y1 - y0), QColor(*WHITE))
    if al < 0.99:
        p.setOpacity(0.85 * (1 - al))
        p.fillRect(QRectF(0, y0, avail, y1 - y0), QColor(*S["base"]))
    sw = cubes.sweep(age)
    if sw is not None:
        half, a = sw
        p.setOpacity(a)
        p.fillRect(QRectF(avail / 2 - half * 0.62 * avail, (y0 + y1) / 2 - 3, half * 1.24 * avail, 6),
                   QColor(*WHITE))
    p.setOpacity(1.0)


def _background(win, st, p, now, w, h, c1, c2, base, gt, light, a, pos):
    dpr = win.devicePixelRatioF()
    key = (w, h, c1, win.reserved, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, w - win.reserved, c1, c2, base, gt, dpr)
    S = st["scene"]
    m, tiles, hw, hh = S["m"], S["tiles"], S["hw"], S["hh"]
    avail = w - win.reserved
    side = max(w, h)
    drop = now - win.drop_t
    clearing = 0 <= drop < cubes.CLEAR
    if light:  # Ligera: cielo, ciudad y suelo en una sola imagen, sin ola ni cámara
        flat = S.get("flat")
        if flat is None:
            flat = S["flat"] = QPixmap(S["sky"])
            q = QPainter(flat)
            q.drawPixmap(QPointF(0, S["towers"][1] + m), S["towers"][0])
            q.drawPixmap(QPointF(0, S["floor"][1] + m), S["floor"][0])
            q.end()
        _layer(p, flat, m, 0, 0)
        if clearing:
            _line_clear_light(p, S, drop, avail)
        dark = 0.28 * (1 - a.lift) + 0.3 * a.outro + 0.15 * cubes.gather(drop)
    else:
        if not clearing:
            _prepare(S)
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        zoom *= 1 - 0.015 * cubes.gather(drop)  # recogida: la cámara se aleja antes del impacto
        kick = a.beat * (0.25 + 0.75 * a.lift)
        sink = 0.03 * h * a.outro
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # cielo difuso: el escalado rápido no se nota
        sky_zoom = min(1.04, zoom) if a.drop > 0.02 or a.beat > 0.02 else 1.0  # escalar el cielo cuesta
        _layer(p, S["sky"], m, 0.25 * dx * side, 0.25 * dy * side, sky_zoom)
        fade = 1 - 0.65 * a.outro  # el final: la ciudad se hunde y se apaga
        tall = S["tall"]
        chorus = a.chorus if tall is not None else 0.0
        if chorus < 0.99:
            p.setOpacity((1 - chorus) * fade)
            p.drawPixmap(QPointF(0.5 * dx * side - m, 0.5 * dy * side + 3 * sink + S["towers"][1]), S["towers"][0])
        if chorus > 0.01:
            p.setOpacity(chorus * fade)
            p.drawPixmap(QPointF(0.5 * dx * side - m, 0.5 * dy * side + 3 * sink + tall[1]), tall[0])
        p.setOpacity(1.0)
        fx, fy = dx * side, dy * side + sink + 0.004 * h * kick
        if clearing and S["front"] is not None:
            _line_clear(p, S, drop, avail, h, fx, fy)
        else:
            floor, top = S["floor"]
            p.drawPixmap(QPointF(fx - m, fy + top), floor)
            age = now - win.beat_t
            ring = cubes.ring(pos, a.chorus, win.in_gap() or st.get("idle", False))
            beat_on = 0 <= age < cubes.BEAT
            if beat_on or ring is not None:
                p.save()
                p.translate(fx, fy)
                p.setRenderHint(QPainter.Antialiasing)
                p.setPen(Qt.NoPen)
                strength = 0.6 + 0.6 * a.lift
                for x, y, dist, rgb, tint, _, _ in tiles:
                    v = cubes.wave(dist, age) * strength if beat_on else 0.0
                    if ring is not None:
                        v = max(v, (0.8 * a.chorus if a.chorus > 0.05 else 0.45) * cubes.wave(dist, ring))
                    if v > 0.05:  # las caras llegan justo hasta la tapa en reposo: nunca tapa a los de delante
                        up = v * hh * 1.3
                        _column(p, x, y - up, hw, hh, up, color.mix(rgb, tint, min(0.8, 0.55 * v)), base)
                p.restore()
        spot = _tint_spot(st, S["spot"], c2 if a.stanza % 2 else c1)  # foco cenital; cambia con la estrofa
        u = (pos / 8.0) % 1.0
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity((0.25 + 0.45 * a.lift) * (1 - 0.6 * a.outro))
        sw, sh = spot.width() / dpr, spot.height() / dpr
        p.drawPixmap(QPointF(fx + (u * 1.4 - 0.2) * w - sw / 2, fy + 0.83 * h - sh / 2), spot)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setOpacity(1.0)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for k in range(26):  # cubos sueltos de primer plano (en el drop, lluvia)
            d = cubes.debris(k, pos, a.lift, a.drop)
            if d is None:
                break
            x, y, r = d
            rr = r * h
            _column(p, x * avail + 1.3 * dx * side, y * h + 1.3 * dy * side, rr, rr / 2, rr,
                    color.mix(base, c2 if k % 3 == 0 else c1, 0.42), base)
        dark = 0.28 * (1 - a.lift) + 0.3 * a.outro + 0.15 * cubes.gather(drop)  # estrofa en penumbra
    if dark > 0.01:
        p.fillRect(QRectF(0, 0, w, h), QColor(*base, round(255 * min(0.6, dark))))
    p.setOpacity(min(1.0, 0.30 + 0.25 * a.lift))
    p.drawPixmap(0, 0, S["veil"])
    p.setOpacity(1.0)


# --- bloques ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
        st[key] = f
    return f


def _face_colors(tint, state):
    """(arriba, abajo, letra, filo) de la cara frontal según el estado (las oscuras, con el tinte girado)."""
    g = cubes.ground(tint)[1]
    return {
        "off": (color.mix(NIGHT, g, 0.30), color.mix(NIGHT, g, 0.18), color.mix(tint, WHITE, 0.45),
                color.mix(NIGHT, g, 0.60)),
        "cur": (color.mix(tint, WHITE, 0.72), color.mix(tint, WHITE, 0.34), INK, WHITE),
        "sung": (color.mix(g, NIGHT, 0.36), color.mix(g, NIGHT, 0.54), WHITE, color.mix(tint, WHITE, 0.35)),
    }[state]


def _face(st, text, px, tint, state, dpr, force=True):
    """Cara frontal de un bloque (pendiente, sonando o cantada), en caché con tope.

    Sin force (prehorneado) devuelve None si este fotograma ya horneó BAKES caras.
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), tint, state, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    w, h = fm.horizontalAdvance(text) + 0.44 * px, max(1.34 * px, fm.height() + 0.06 * px)  # tildes dentro
    top, bottom, ink, rim = _face_colors(tint, state)
    pm, q = _pixmap(w, h, dpr)
    q.setBrush(_grad(0, h, top, bottom))
    r = 0.09 * px
    q.drawRoundedRect(QRectF(0, 0, w, h), r, r)
    if state == "cur":  # brillo de cristal en la mitad de arriba
        q.setBrush(_grad(0, h * 0.5, (255, 255, 255), top))
        q.setOpacity(0.35)
        q.drawRoundedRect(QRectF(1, 1, w - 2, h * 0.48), r, r)
        q.setOpacity(1.0)
    q.setBrush(QColor(*rim, 190))  # bisel: filo de luz arriba
    q.drawRoundedRect(QRectF(r, 0.8, w - 2 * r, max(1.5, 0.035 * px)), 1, 1)
    q.setBrush(QColor(0, 0, 0, 70))
    q.drawRoundedRect(QRectF(r, h - 0.06 * px, w - 2 * r, 0.05 * px), 1, 1)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(QColor(*rim, 70), 1.0))  # filo interior
    q.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)
    q.setFont(font)
    x, y = 0.22 * px, (h - fm.height()) / 2 + fm.ascent()
    if state != "cur":
        q.setPen(QColor(0, 0, 0, 120))
        q.drawText(QPointF(x, y + 0.04 * px), text)
    q.setPen(QColor(*ink))
    q.drawText(QPointF(x, y), text)
    q.end()
    if len(cache) > 90:  # la más antigua fuera (nunca clear entero: daría tirones al cambiar de línea)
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
    """Composición de la línea idx, una vez: tamaño, sitio de cada bloque y tiempos."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, c1, dpr)
    out = cache.get(key)
    if out is not None:
        return out
    if len(cache) > 6:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = c2 if agent == "v2" else c1
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    maxw = 0.84 * avail
    px = cubes.SIZE * h
    while True:  # 1 o 2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        widths = [(QFontMetricsF(_font(st, px)).horizontalAdvance(x) + 0.44 * px) * (0.75 if b else 1.0)
                  for x, b in zip(words, bgs)]
        space = 0.30 * px
        rows = vinyl.split_rows(widths, space, maxw)
        if rows is not None or px <= cubes.SIZE_MIN * h:
            break
        px = max(cubes.SIZE_MIN * h, px * 0.92)
    fit = [min(1.0, 0.86 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge, no se sale
    widths = [x * f for x, f in zip(widths, fit)]
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)[:3]
    lh = cubes.LH * px
    boxes = [None] * len(words)  # (cx, cy, escala)
    top = 0.42 * h - (len(rows) - 1) * lh / 2
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            boxes[i] = (x + widths[i] / 2, top + r * lh, (0.75 if bgs[i] else 1.0) * fit[i])
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = cache[key] = {"px": px, "words": words, "boxes": boxes, "times": times, "ends": ends, "tint": tint,
                        "start": win.lines[idx][0]}
    return out


def _prebake(st, L, dpr):
    """Hornea con lo que sobre del presupuesto las caras de la línea siguiente."""
    for state in ("off", "cur"):
        for word in L["words"]:
            if _face(st, word, L["px"], L["tint"], state, dpr, force=False) is None:
                return


def _quad(p, pm, x0, x1, y_top, y_bottom, top_grow, bottom_grow, alpha, shade=None):
    """Cara en perspectiva: el borde más cercano se ensancha. shade = (rgb, alfa) la oscurece al girar."""
    if y_bottom - y_top < 1:
        return
    sw, sh = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
    src = QPolygonF([QPointF(0, 0), QPointF(sw, 0), QPointF(sw, sh), QPointF(0, sh)])
    dst = QPolygonF([QPointF(x0 - top_grow, y_top), QPointF(x1 + top_grow, y_top),
                     QPointF(x1 + bottom_grow, y_bottom), QPointF(x0 - bottom_grow, y_bottom)])
    t = QTransform()
    if QTransform.quadToQuad(src, dst, t):
        p.save()
        p.setTransform(t, True)
        p.setOpacity(alpha)
        p.drawPixmap(0, 0, pm)
        p.restore()
    if shade and shade[1] > 0.02:  # la cara que gira hacia la tapa se vuelve tapa (no una palabra repetida)
        p.setOpacity(alpha * shade[1])
        p.setBrush(QColor(*shade[0]))
        p.drawPolygon(dst)


def _put(p, rect, pm):
    """Cara en su rectángulo: a tamaño real y en píxel entero sin escalar (camino rápido de Qt)."""
    dpr = pm.devicePixelRatio()
    if abs(rect.width() - pm.width() / dpr) < 0.05 and abs(rect.height() - pm.height() / dpr) < 0.05:
        p.drawPixmap(QPointF(round(rect.x()), round(rect.y())), pm)
    else:
        p.drawPixmap(rect, pm, QRectF(pm.rect()))


def _slab(p, x0, x1, y0, y1, d, tint, lit, alpha):
    """Caras superior y lateral (hacia arriba a la derecha) que dan volumen al bloque."""
    p.setOpacity(alpha)
    _poly(p, color.mix(NIGHT, tint, 0.45 + 0.5 * lit), (x0, y0), (x0 + d, y0 - d), (x1 + d, y0 - d), (x1, y0))
    _poly(p, color.mix(NIGHT, tint, 0.16 + 0.4 * lit), (x1, y0), (x1 + d, y0 - d), (x1 + d, y1 - d), (x1, y1))


def _block(win, st, p, L, i, pos, dpr, light, out, inn, fade):
    """Bloque de la palabra i. out: salida 0..1 (línea vieja) o None; inn: entrada 0..1; fade: alfa del cruce."""
    cx, cy, scale = L["boxes"][i]
    tw = pos - L["times"][i]
    dur = L["ends"][i] - L["times"][i]
    angle = cubes.roll(tw)
    cool = cubes.cooled(tw, dur) if tw > 0 else 0.0
    hot = min(1.0, max(0.0, tw / 0.10)) * (1 - cool) if out is None else 0.0
    px, tint, word = L["px"], L["tint"], L["words"][i]
    off = _face(st, word, px, tint, "off", dpr)
    cur = _face(st, word, px, tint, "cur", dpr)
    w, h = cur.width() / dpr * scale, cur.height() / dpr * scale
    grow = 1 + min(0.10, 0.24 * px / w) * hot  # la que suena sobresale
    alpha = inn * fade
    ant = cubes.anticip(tw) if out is None else 0.0
    cy += cubes.land(inn) * px - 0.10 * px * hot + 0.05 * px * ant  # cae desde arriba y rebota; se agacha antes
    top_rgb = color.mix(NIGHT, tint, 0.50)
    if out is not None:  # gira otros 90°, sube y se apaga
        cy -= out_quint(out) * 0.9 * px
    w, h = w * grow * (1 + 0.02 * ant), h * grow * (1 - 0.05 * ant)
    x0, x1 = cx - w / 2, cx + w / 2
    d = (0.15 + 0.07 * hot + 0.05 * ant) * px * scale
    p.setPen(Qt.NoPen)
    if out is not None:  # cara actual subiendo hacia la tapa; debajo asoma la cara lisa que llega
        a = out * math.pi / 2
        face = _face(st, word, px, tint, "sung", dpr) if tw > 0 else off
        fh, nh = h * math.cos(a), h * math.sin(a)
        top = cy - (fh + nh) / 2
        _slab(p, x0, x1, top, top + fh + nh, d * (1 - out), tint, 0.1, alpha)
        _quad(p, face, x0, x1, top, top + fh, 0, 0.08 * h * math.sin(2 * a), alpha, (top_rgb, 0.9 * math.sin(a)))
        p.setOpacity(alpha)
        p.fillRect(QRectF(x0, top + fh, w, nh), QColor(*color.mix(NIGHT, tint, 0.38)))
        return
    if tw <= 0 or angle <= 0:
        rect = QRectF(x0, cy - h / 2, w, h)
        _slab(p, x0, x1, rect.top(), rect.bottom(), d, tint, 0.25 * ant, alpha)
        p.setOpacity(alpha)
        _put(p, rect, off)
        return
    if tw < cubes.ROLL:  # rodando
        if light:  # volteo 2D
            k = angle / 90
            face, sq = (off, 1 - 2 * k) if k < 0.5 else (cur, min(1.08, 2 * k - 1))
            rect = QRectF(x0, cy - h * sq / 2, w, max(1.0, h * sq))
            _slab(p, x0, x1, rect.top(), rect.bottom(), d * 0.6, tint, hot, alpha)
            p.setOpacity(alpha)
            _put(p, rect, face)
            return
        a = math.radians(angle)
        fh, nh = h * max(0.0, math.cos(a)), h * math.sin(a)
        rest = h * max(0.0, -math.cos(a))  # al pasarse de 90° asoma la cara de abajo
        top = cy - (fh + nh + rest) / 2
        bulge = 0.09 * h * max(0.0, math.sin(2 * a))
        _slab(p, x0, x1, top, top + fh + nh + rest, d, tint, angle / 90, alpha)
        _quad(p, off, x0, x1, top, top + fh, 0, bulge, alpha, (top_rgb, 0.95 * min(1.0, 1.3 * math.sin(a))))
        _quad(p, cur, x0, x1, top + fh, top + fh + nh, bulge, 0, alpha, (NIGHT, 0.55 * max(0.0, math.cos(a))))
        if rest > 0.5:
            p.setOpacity(alpha)
            p.fillRect(QRectF(x0, top + fh + nh, w, rest), QColor(*color.mix(NIGHT, tint, 0.5)))
        return
    rect = QRectF(x0, cy - h / 2, w, h)
    _slab(p, x0, x1, rect.top(), rect.bottom(), d, tint, max(hot, 0.5 * (1 - cool)), alpha)
    if not light and hot > 0.05:
        p.setOpacity(1.0)
        win.finish.draw_bloom(p, cur, rect, tint, hot * alpha, 1.25)
    p.setOpacity(alpha)
    if cool <= 0:
        _put(p, rect, cur)
        return
    sung = _face(st, word, px, tint, "sung", dpr)
    _put(p, rect, sung)
    if cool < 1:  # se enfría: la encendida se desvanece pronto sobre la cantada (poco rato de letra gris)
        p.setOpacity(alpha * (1 - cool) ** 2)
        _put(p, rect, cur)


def _draw_line(win, st, p, L, pos, dpr, light, out, fade, age):
    """Línea entera: la vieja (out 0..1) toda a la vez; la nueva cae bloque a bloque desde `age` = pos − entrada."""
    n = len(L["boxes"])
    last = None  # la que suena se pinta la última, por encima
    for i in range(min(len(L["times"]), n)):
        if L["boxes"][i] is None:
            continue
        inn = 1.0
        if out is None:
            inn = cubes.enter(age, i, n)
            if inn <= 0:
                continue
            tw = pos - L["times"][i]
            if 0 <= tw < L["ends"][i] - L["times"][i]:
                last = (i, inn)
                continue
        _block(win, st, p, L, i, pos, dpr, light, out, inn, fade)
    if last:
        _block(win, st, p, L, last[0], pos, dpr, light, None, last[1], fade)


def _solo(p, s, w, h, avail, c1, c2, light):
    """Sin letra: carátula en la cara de un cubo grande y columnas de cubos al pie según los niveles."""
    side = min(0.28 * h, 0.30 * avail)
    pm = s.cover(round(side))
    p.save()
    p.setPen(Qt.NoPen)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    n = 10 if light else 20
    hw = 0.36 * avail / n
    for i, v in enumerate(s.levels(n)):
        x = avail * (0.10 + 0.80 * (i + 0.5) / n)
        tall = (0.015 + 0.17 * v) * h
        _column(p, x, 0.90 * h - tall, hw, hw * 0.55, tall, c1 if i % 2 == 0 else c2)
    side *= 1 + 0.02 * s.beat
    d = 0.14 * side
    x0, y0 = avail / 2 - side / 2 - d / 2, 0.23 * h - side / 2 + d / 2
    x1, y1 = x0 + side, y0 + side
    _poly(p, color.mix(c1, WHITE, 0.15), (x0, y0), (x0 + d, y0 - d), (x1 + d, y0 - d), (x1, y0))
    _poly(p, color.mix(c1, NIGHT, 0.55), (x1, y0), (x1 + d, y0 - d), (x1 + d, y1 - d), (x1, y1))
    p.drawPixmap(QRectF(x0, y0, side, side), pm, QRectF(pm.rect()))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(*color.mix(c1, WHITE, 0.4)), 2.0))
    p.drawRect(QRectF(x0, y0, side, side))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "cubes")
    st["baked"] = 0
    light = win.quality.light
    c1, c2 = cubes.tones(tuple(win.rgb))
    base, gt = cubes.ground(c1)
    c2 = cubes.ground(c2)[1]  # el 2.º color tampoco cae en amarillo oscuro (oliva)
    p.setOpacity(1.0)
    pos = win.position()
    _background(win, st, p, now, w, h, c1, c2, base, gt, light, arc.read(win, st, now, pos), pos)
    message = color.legible(c1, base)
    if vistas.status(win, p, message):
        return
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    st["idle"] = new < 0 or (a_new < 0.05 and a_old < 0.05)
    dpr = win.devicePixelRatioF()
    s = vistas.solo(win, now)
    if s:  # carátula y columnas; el texto baja para dejarles sitio
        _solo(p, s, w, h, w - win.reserved, c1, c2, light)
        p.save()
        p.translate(0, 0.15 * h * s.level)
    if new < 0:
        win._message(p, "♪", rgb=message)
    else:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform, not light)
        if old >= 0 and a_old > 0.01:
            Lo = _line(win, st, idx[old], ends[old], w, h, c1, c2, dpr)
            _draw_line(win, st, p, Lo, pos, dpr, light, cubes.leave(a_old), a_old, 99.0)
        if a_new > 0.001:
            Ln = _line(win, st, idx[new], ends[new], w, h, c1, c2, dpr)
            _draw_line(win, st, p, Ln, pos, dpr, light, None, a_new, pos - t_in)
        if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
            _prebake(st, _line(win, st, idx[new + 1], ends[new + 1], w, h, c1, c2, dpr), dpr)
    if s:
        p.restore()
    f = cubes.flash(now - win.drop_t)
    if f:
        p.setOpacity(f)
        p.fillRect(QRectF(0, 0, w, h), QColor(*WHITE))
    p.setOpacity(1.0)

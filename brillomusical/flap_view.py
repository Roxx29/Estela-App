"""Tablero Solari (pintura): vestíbulo de estación por capas y, colgado en medio, el tablero horneado con sus
fichas vacías (letra tenue); encima solo las fichas con letra o en movimiento.

Ficha pendiente: letra gris. La que suena: ficha encendida con el color de la carátula. Cantada: letra de color.
Drop: «Onda Solari», una ola diagonal de volteo por todas las fichas vacías (las de la letra no se mueven).
"""
import colorsys
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QRadialGradient)

from . import arc, color, flap, lyrics, vistas
from .effects import bump, clamp, env, out_back

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
FACE = (34, 37, 46)  # cara de la ficha apagada
BLANK = ((27, 29, 37), (23, 25, 32))  # ficha vacía (aletas de arriba y de abajo)
INK = (164, 170, 186)  # letra pendiente
NIGHT = (8, 9, 13)
FALLBACK = (255, 176, 0)  # #FFB000, ámbar Solari: carátula gris, negra o blanca
WARM = (255, 214, 168)  # luz de amanecer de la estación: fija, no depende de la carátula
BAKES = 3  # fichas horneadas como mucho por fotograma al prehornear la línea siguiente
TILES = 320  # tope de la caché de fichas


def _tones(rgb):
    """Acento: color de la carátula con L 0,52-0,65 y S ≥ 0,65 (verdes y amarillos L ≥ 0,55); gris: ámbar Solari."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s < 0.18 or not 0.04 < l < 0.97:
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in FALLBACK))
    lo = 0.56 if 50 / 360 <= h <= 160 / 360 else 0.53
    rgb = tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, min(0.65, max(lo, l)), min(1.0, max(0.65, s))))
    return color.legible(rgb, FACE, 5.0)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _glyph(th, small):
    """(fuente, métrica, línea base) de la letra de una ficha de alto th: las tildes de mayúscula caben."""
    font = QFont("Bahnschrift")
    font.setPixelSize(max(6, round(th * 0.66 * (0.74 if small else 1.0))))
    font.setWeight(QFont.DemiBold)
    fm = QFontMetricsF(font)
    return font, fm, th / 2 + fm.capHeight() / 2 + th * 0.02


def _face(q, x, y, tw, th, top, bottom, sheen=30):
    """Las dos aletas de una ficha, con brillo arriba y sombra abajo."""
    r, mid = 0.09 * tw, y + th / 2
    for rect, rgb in ((QRectF(x, y, tw, th / 2), top), (QRectF(x, mid, tw, th / 2), bottom)):
        g = QLinearGradient(0, rect.top(), 0, rect.bottom())
        g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.08)))
        g.setColorAt(1, QColor(*color.mix(rgb, BLACK, 0.12)))
        q.setBrush(g)
        q.drawRoundedRect(rect, r, r)
    q.fillRect(QRectF(x + 0.3, y + 0.8, tw - 0.6, 1.0), QColor(255, 255, 255, sheen))
    q.fillRect(QRectF(x + 0.3, y + th - 1.2, tw - 0.6, 1.0), QColor(0, 0, 0, 60))


def _hinge(q, x, y, tw, th):
    """Bisagra fina: la letra se lee entera en las dos mitades."""
    mid, line = y + th / 2, max(1.0, th * 0.011)
    q.fillRect(QRectF(x, mid - line / 2, tw, line), QColor(0, 0, 0, 115))
    q.fillRect(QRectF(x, mid + line / 2, tw, 0.7), QColor(255, 255, 255, 18))
    pw, ph = max(1.0, tw * 0.05), th * 0.11
    for px in (x, x + tw - pw):  # los ejes a los lados
        q.fillRect(QRectF(px, mid - ph / 2, pw, ph), QColor(5, 6, 9, 230))


def _tile(st, ch, kind, small, tw, th, accent, dpr):
    """Ficha completa (cara, letra y bisagra) en caché con tope.

    kind: ghost (vacía, letra al 8 %), wait (pendiente), next (a punto de sonar), live, sung, flash (ola del drop).
    """
    cache = st.setdefault("tiles", {})
    if kind in ("ghost", "wait", "next"):
        accent = None  # no dependen de la carátula: una sola copia
    key = (ch, kind, small, round(tw, 2), accent, dpr)
    pm = cache.get(key)
    if pm is not None:
        return pm
    st["baked"] = st.get("baked", 0) + 1
    top, bottom, ink, sheen = FACE, FACE, INK, 30
    if kind == "ghost":
        top, bottom = BLANK
        ink = color.mix(BLANK[0], INK, 0.07)
    elif kind == "next":
        top, bottom, ink = color.mix(FACE, WHITE, 0.09), color.mix(FACE, WHITE, 0.05), (232, 235, 244)
    elif kind == "live":
        top, bottom, ink, sheen = color.mix(accent, WHITE, 0.14), color.mix(accent, BLACK, 0.08), (12, 12, 16), 90
    elif kind == "sung":
        top = bottom = color.mix(FACE, accent, 0.13)
        ink = accent
    elif kind == "flash":
        top, bottom = color.mix(BLANK[0], accent, 0.42), color.mix(BLANK[1], accent, 0.30)
        ink, sheen = color.mix(top, WHITE, 0.16), 70  # letra apenas visible: la ola no compite con la letra
    pm, q = _pixmap(tw, th, dpr)
    _face(q, 0, 0, tw, th, top, bottom, sheen)
    if ch != " ":
        font, fm, base = _glyph(th, small)
        adv = fm.horizontalAdvance(ch)
        q.translate(tw / 2, base)
        if adv > 0.82 * tw:
            q.scale(0.82 * tw / adv, 1)
        q.setFont(font)
        q.setPen(QColor(*ink))
        q.drawText(QPointF(-adv / 2, 0), ch)
        q.resetTransform()
        q.setPen(Qt.NoPen)
    _hinge(q, 0, 0, tw, th)
    q.end()
    if len(cache) >= TILES:
        cache.pop(next(iter(cache)))
    cache[key] = pm
    return pm


def _frame(cols, nrows, w, h, reserved):
    """Marco del tablero: (QRectF, margen)."""
    x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, reserved)
    bw, bh = cols * (tw + gap) - gap, nrows * (th + gap) - gap
    pad = min(0.03 * h, x0 * 0.8)
    return QRectF(x0 - pad, y0 - pad * 1.5, bw + 2 * pad, bh + 2.5 * pad), pad


def _board(st, w, h, reserved, cols, nrows, accent, dpr):
    """Tablero colgado: varillas, halo, marco de metal, rótulo y todas las fichas vacías con su letra tenue."""
    x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, reserved)
    frame, pad = _frame(cols, nrows, w, h, reserved)
    pm, q = _pixmap(w, h, dpr)  # transparente: detrás va el vestíbulo de la estación
    for x in (frame.left() + 0.18 * frame.width(), frame.right() - 0.18 * frame.width()):  # varillas del techo
        q.fillRect(QRectF(x - 1.5, 0, 3, frame.top()), QColor(12, 12, 16, 230))
    halo = QRadialGradient(0.5, 0.5, 0.5)
    halo.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
    halo.setColorAt(0, QColor(*color.mix(WARM, accent, 0.4), 55))
    halo.setColorAt(1, QColor(*accent, 0))
    q.fillRect(frame.adjusted(-0.10 * w, -0.16 * h, 0.10 * w, 0.16 * h), halo)
    for i in range(6):  # sombra del panel
        q.setBrush(QColor(0, 0, 0, 24))
        q.drawRoundedRect(frame.adjusted(-i * 2, -i, i * 2, i * 3), 14, 14)
    metal = QLinearGradient(0, frame.top(), 0, frame.bottom())
    metal.setColorAt(0, QColor(70, 72, 82))
    metal.setColorAt(0.06, QColor(36, 37, 44))
    metal.setColorAt(1, QColor(15, 16, 21))
    q.setBrush(metal)
    q.setPen(QPen(QColor(*color.mix((96, 98, 110), WARM, 0.25)), 1.4))
    q.drawRoundedRect(frame, 10, 10)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(7, 8, 11))
    q.drawRoundedRect(QRectF(x0 - pad * 0.5, y0 - pad * 0.5, frame.width() - pad, frame.bottom() - y0 - pad * 0.5), 5, 5)
    font = QFont("Bahnschrift")  # rótulo de la estación en el larguero de arriba
    font.setPixelSize(max(7, round(pad * 0.62)))
    font.setWeight(QFont.DemiBold)
    font.setLetterSpacing(QFont.AbsoluteSpacing, max(1.0, pad * 0.18))
    q.setFont(font)
    q.setPen(QColor(*color.mix(WARM, (120, 120, 130), 0.45)))
    q.drawText(QRectF(x0, frame.top(), frame.width(), pad * 1.0), Qt.AlignLeft | Qt.AlignVCenter, "SALIDAS")
    q.drawText(QRectF(frame.left(), frame.top(), frame.width() - pad, pad * 1.0), Qt.AlignRight | Qt.AlignVCenter,
               "ANDÉN 1")
    q.setPen(Qt.NoPen)
    for x in (frame.left() + pad * 0.3, frame.right() - pad * 0.3):  # tornillos
        for y in (frame.top() + pad * 0.3, frame.bottom() - pad * 0.3):
            q.setBrush(QColor(120, 124, 136))
            q.drawEllipse(QPointF(x, y), pad * 0.12, pad * 0.12)
    for r in range(nrows):
        for c in range(cols):
            q.drawPixmap(QPointF(x0 + c * (tw + gap), y0 + r * (th + gap)),
                         _tile(st, flap.ghost(c, r), "ghost", False, tw, th, accent, dpr))
    q.end()
    return pm


def _hall(w, h, avail, accent, light, dpr):
    """Vestíbulo horneado: bóveda de hierro, ventanales con luz de amanecer y suelo (lejos); reflejo del tablero
    (acento); haces de sol, viajeros y humo (solo Alta); lámpara y reloj."""
    out = {}
    warm = (58, 44, 34)
    pm, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(16, 18, 30))
    g.setColorAt(0.45, QColor(*color.mix(NIGHT, warm, 0.75)))
    g.setColorAt(0.70, QColor(*color.mix(NIGHT, warm, 0.45)))
    g.setColorAt(1, QColor(5, 5, 8))
    q.fillRect(QRectF(0, 0, w, h), g)
    wins = []
    n, fy = 6, 0.70 * h
    for k in range(n):  # ventanales altos con arco y parteluces: amanecer frío arriba, cálido abajo
        cx = avail * (k + 0.5) / n
        ww, top, bot = 0.085 * avail, 0.05 * h, 0.68 * h
        path = QPainterPath(QPointF(cx - ww / 2, bot))
        path.lineTo(cx - ww / 2, top + ww / 2)
        path.arcTo(QRectF(cx - ww / 2, top, ww, ww), 180, -180)
        path.lineTo(cx + ww / 2, bot)
        path.closeSubpath()
        lg = QLinearGradient(0, top, 0, bot)
        lg.setColorAt(0, QColor(150, 170, 205, 110))
        lg.setColorAt(0.6, QColor(*color.mix((190, 170, 170), WARM, 0.5), 110))
        lg.setColorAt(1, QColor(*WARM, 130))
        q.setBrush(lg)
        q.drawPath(path)
        q.setPen(QPen(QColor(10, 10, 14, 220), max(1.5, 0.004 * h)))
        q.setBrush(Qt.NoBrush)
        q.drawPath(path)
        for j in range(1, 6):
            y = top + ww / 2 + (bot - top - ww / 2) * j / 6
            q.drawLine(QPointF(cx - ww / 2, y), QPointF(cx + ww / 2, y))
        q.drawLine(QPointF(cx, top), QPointF(cx, bot))
        q.setPen(Qt.NoPen)
        wins.append((cx, top, ww, bot))
    q.setPen(QPen(QColor(14, 14, 20, 230), max(2.0, 0.006 * h)))
    q.setBrush(Qt.NoBrush)
    for k in range(-1, 8):  # costillas de la bóveda
        x = avail * k / 6
        q.drawArc(QRectF(x - 0.02 * w, -0.25 * h, avail / 6 + 0.04 * w, 0.62 * h), 0, 180 * 16)
    q.drawLine(QPointF(0, fy), QPointF(w, fy))
    q.setPen(Qt.NoPen)
    fg = QLinearGradient(0, fy, 0, h)  # suelo de piedra con juntas en perspectiva
    fg.setColorAt(0, QColor(*color.mix((40, 33, 28), WARM, 0.08)))
    fg.setColorAt(1, QColor(8, 8, 10))
    q.fillRect(QRectF(0, fy, w, h - fy), fg)
    q.setPen(QPen(QColor(0, 0, 0, 90), 1.0))
    for k in range(-14, 15):
        q.drawLine(QPointF(avail / 2 + k * 0.05 * w, fy), QPointF(avail / 2 + k * 0.16 * w, h))
    for k in range(1, 6):
        y = fy + (h - fy) * (k / 6) ** 1.6
        q.drawLine(QPointF(0, y), QPointF(w, y))
    q.end()
    out["far"] = pm
    rw, rh = 0.80 * avail, 0.26 * h  # reflejo del tablero en el suelo pulido: lo único con el acento
    refl, q = _pixmap(rw, rh, dpr)
    rg = QRadialGradient(0.5, 0.0, 0.5)
    rg.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
    rg.setColorAt(0, QColor(*accent, 70))
    rg.setColorAt(0.6, QColor(*accent, 22))
    rg.setColorAt(1, QColor(*accent, 0))
    q.fillRect(QRectF(0, 0, rw, rh), rg)
    q.end()
    out["refl"] = refl
    r = 0.045 * h  # reloj de estación (cara)
    clock, q = _pixmap(2.6 * r, 2.6 * r, dpr)
    q.translate(1.3 * r, 1.3 * r)
    q.setBrush(QColor(20, 20, 26))
    q.drawEllipse(QPointF(0, 0), 1.16 * r, 1.16 * r)
    cg = QRadialGradient(0, -0.3 * r, 1.2 * r)
    cg.setColorAt(0, QColor(252, 248, 236))
    cg.setColorAt(1, QColor(206, 198, 178))
    q.setBrush(cg)
    q.drawEllipse(QPointF(0, 0), r, r)
    for k in range(60):
        a = math.radians(6 * k)
        big = k % 5 == 0
        q.setPen(QPen(QColor(30, 30, 36), max(0.8, (0.09 if big else 0.03) * r)))
        r0 = 0.70 if big else 0.86
        q.drawLine(QPointF(r0 * r * math.sin(a), -r0 * r * math.cos(a)),
                   QPointF(0.93 * r * math.sin(a), -0.93 * r * math.cos(a)))
    q.end()
    out["clock"] = clock
    lw = 0.09 * h  # lámpara colgante
    lamp, q = _pixmap(lw, 0.30 * h, dpr)
    q.fillRect(QRectF(lw / 2 - 1, 0, 2, 0.17 * h), QColor(12, 12, 16))
    lg = QRadialGradient(lw / 2, 0.235 * h, 0.045 * h)
    lg.setColorAt(0, QColor(*WARM, 150))
    lg.setColorAt(1, QColor(*WARM, 0))
    q.setBrush(lg)
    q.drawEllipse(QPointF(lw / 2, 0.235 * h), 0.045 * h, 0.045 * h)
    q.setBrush(QColor(18, 18, 22))
    q.drawPolygon(QPolygonF([QPointF(lw / 2 - 0.012 * h, 0.17 * h), QPointF(lw / 2 + 0.012 * h, 0.17 * h),
                             QPointF(lw / 2 + 0.03 * h, 0.225 * h), QPointF(lw / 2 - 0.03 * h, 0.225 * h)]))
    q.setBrush(QColor(255, 236, 190))
    q.drawEllipse(QPointF(lw / 2, 0.226 * h), 0.014 * h, 0.006 * h)
    q.end()
    out["lamp"] = lamp
    if light:
        return out
    rays, q = _pixmap(w, h, dpr)  # haces de sol de los ventanales hacia el suelo
    for cx, top, ww, bot in wins:
        rg = QLinearGradient(cx, top, cx + 0.25 * w, h)
        rg.setColorAt(0, QColor(*WARM, 64))
        rg.setColorAt(1, QColor(*WARM, 0))
        q.setBrush(rg)
        q.drawPolygon(QPolygonF([QPointF(cx - ww / 2, top + ww / 2), QPointF(cx + ww / 2, top + ww / 2),
                                 QPointF(cx + ww / 2 + 0.30 * w, h), QPointF(cx - ww / 2 + 0.18 * w, h)]))
    q.end()
    out["rays"] = rays
    sil = (10, 10, 14)  # viajeros: dos siluetas (abrigo; con maleta), a dos tamaños
    figs = []
    for kind in (0, 1):
        for size in (0.10 * h, 0.17 * h):
            fw = size * 0.55
            f, q = _pixmap(fw, size, dpr)
            q.setBrush(QColor(*sil, 235 if size > 0.12 * h else 190))
            hr = size * 0.075
            q.drawEllipse(QPointF(fw / 2, hr * 1.1), hr, hr * 1.1)
            q.drawRoundedRect(QRectF(fw / 2 - size * 0.12, hr * 2.2, size * 0.24, size * 0.42), size * 0.05, size * 0.05)
            q.drawRect(QRectF(fw / 2 - size * 0.08, hr * 2.2 + size * 0.40, size * 0.065, size * 0.40))
            q.drawRect(QRectF(fw / 2 + size * 0.015, hr * 2.2 + size * 0.40, size * 0.065, size * 0.40))
            if kind:
                q.drawRoundedRect(QRectF(fw / 2 + size * 0.13, size * 0.55, size * 0.13, size * 0.20), 2, 2)
            q.end()
            figs.append(f)
    out["figs"] = figs
    smoke, q = _pixmap(96, 96, 1)  # bocanada de humo de tren
    sg = QRadialGradient(48, 48, 48)
    sg.setColorAt(0, QColor(214, 208, 200, 90))
    sg.setColorAt(0.5, QColor(190, 184, 178, 40))
    sg.setColorAt(1, QColor(180, 176, 170, 0))
    q.fillRect(QRectF(0, 0, 96, 96), sg)
    q.end()
    out["smoke"] = smoke
    return out


def _walkers(p, S, pos, w, h, dx, dy, n, near_layer):
    figs = S["figs"]
    for i in range(n):
        x, near, side, step = flap.walker(i, pos)
        if bool(near) != near_layer:
            continue
        f = figs[(i % 2) * 2 + (1 if near else 0)]
        fw, fh = f.width() / f.devicePixelRatio(), f.height() / f.devicePixelRatio()
        k = 1.0 if near else 0.5  # paralaje
        bob = abs(math.sin(math.pi * step)) * 0.012 * fh
        p.save()
        p.translate(x * w + k * dx, (0.975 if near else 0.80) * h - fh - bob + k * dy)
        if side < 0:
            p.scale(-1, 1)
        p.drawPixmap(QPointF(-fw / 2, 0), f)
        p.restore()


def _back(win, st, p, now, pos, w, h, a, light, frame):
    """Fondo de la estación con paralaje, reflejo del tablero, haces de sol, viajeros lejanos y humo."""
    S = st["hall"]
    if light:
        p.drawPixmap(0, 0, S["far"])
        dx = dy = 0.0
    else:
        M = max(w, h)
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        dx, dy = dx * M, dy * M
        z = 1.02 + min(0.04, zoom - 1)
        p.drawPixmap(QRectF((w - w * z) / 2 + 0.25 * dx, (h - h * z) / 2 + 0.25 * dy, w * z, h * z), S["far"],
                     QRectF(S["far"].rect()))
    refl = S["refl"]
    rw = refl.width() / refl.devicePixelRatio()
    p.setOpacity(clamp((0.40 + 0.45 * a.lift + 0.4 * a.drop) * (1 - 0.8 * a.outro)))
    p.drawPixmap(QPointF(frame.center().x() - rw / 2, 0.70 * h), refl)
    p.setOpacity(1.0)
    if not light:
        shift = arc.ramp(st, "rays_x", (max(0, a.stanza) % 3) * 0.035 * w, now, 2.5)  # la luz gira cada estrofa
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity(clamp((0.35 + 0.5 * a.lift + 0.2 * a.energy + 0.4 * a.drop) * (1 - 0.8 * a.outro)))
        p.drawPixmap(QPointF(shift + 0.3 * dx, 0.3 * dy), S["rays"])
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setOpacity(1.0)
        _walkers(p, S, pos, w, h, dx, dy, flap.walkers(a.chorus, a.outro, light), False)
        smoke = a.chorus * (1 - a.outro)
        if smoke > 0.01:  # estribillo: humo de tren que sube por los dos lados
            sm, avail = S["smoke"], w - win.reserved
            for j in range(flap.PUFFS):
                side, rise, drift = flap.puff(j, pos)
                size = (0.12 + 0.30 * rise) * h
                x = (0.08 if side == 0 else 0.92) * avail + drift * 0.08 * w * rise + 0.6 * dx
                y = 0.86 * h - rise * 0.55 * h + 0.6 * dy
                p.setOpacity(0.8 * smoke * bump(rise))
                p.drawPixmap(QRectF(x - size / 2, y - size / 2, size, size), sm, QRectF(sm.rect()))
            p.setOpacity(1.0)
    p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * (0.22 * (1 - a.lift) + 0.45 * a.outro))))


def _hands(p, cx, cy, r, ang):
    """Agujas del reloj suizo de estación: horario, minutero y segundero rojo con su disco."""
    p.setRenderHint(QPainter.Antialiasing)
    sec, mins, hour = ang
    for t, ln, wd in ((hour, 0.52, 0.11), (mins, 0.80, 0.08)):
        t = math.radians(t)
        p.setPen(QPen(QColor(24, 24, 28), max(1.2, wd * r), Qt.SolidLine, Qt.FlatCap))
        p.drawLine(QPointF(cx - 0.18 * r * math.sin(t), cy + 0.18 * r * math.cos(t)),
                   QPointF(cx + ln * r * math.sin(t), cy - ln * r * math.cos(t)))
    t = math.radians(sec)
    red = QColor(200, 32, 30)
    p.setPen(QPen(red, max(0.8, 0.03 * r)))
    tip = QPointF(cx + 0.62 * r * math.sin(t), cy - 0.62 * r * math.cos(t))
    p.drawLine(QPointF(cx - 0.25 * r * math.sin(t), cy + 0.25 * r * math.cos(t)), tip)
    p.setPen(Qt.NoPen)
    p.setBrush(red)
    p.drawEllipse(tip, 0.10 * r, 0.10 * r)
    p.drawEllipse(QPointF(cx, cy), 0.05 * r, 0.05 * r)
    p.setBrush(Qt.NoBrush)


def _clock_jumps(win, st, now):
    """Minutos que ha saltado el reloj: uno por drop, con un salto seco en la cola de la Onda Solari."""
    if st.get("drop_seen") != win.drop_t:
        if "drop_seen" in st and win.drop_t > -1e8:
            st["jumps"] = st.get("jumps", 0) + 1
        st["drop_seen"] = win.drop_t
    n = st.get("jumps", 0)
    return n - 1 + out_back(clamp((now - win.drop_t - 0.7) / 0.18), 1.7) if n else 0.0


def _front(win, st, p, now, pos, w, h, a, light, frame):
    """Reloj grande colgado sobre el tablero, viajeros cercanos, lámpara y reloj lateral."""
    S = st["hall"]
    ang = flap.hands(pos, _clock_jumps(win, st, now))
    clock = S["clock"]
    cw = clock.width() / clock.devicePixelRatio()
    r = cw / 2.6
    cx, cy = frame.center().x(), max(1.25 * r, frame.top() - 1.45 * r)
    p.fillRect(QRectF(cx - 1.5, 0, 3, cy - r), QColor(12, 12, 16, 230))
    p.drawPixmap(QPointF(cx - cw / 2, cy - cw / 2), clock)
    _hands(p, cx, cy, r, ang)
    dx = dy = 0.0
    if not light:
        M = max(w, h)
        dx, dy, _ = arc.camera(pos, a.lift, a.beat, a.drop)
        dx, dy = dx * M, dy * M
        _walkers(p, S, pos, w, h, dx, dy, flap.walkers(a.chorus, a.outro, light), True)
    edge = frame.left()
    lamp = S["lamp"]
    lw = lamp.width() / lamp.devicePixelRatio()
    p.setOpacity(1 - 0.7 * a.outro)  # el final apaga las luces
    p.drawPixmap(QPointF(edge / 2 - lw / 2 + dx + 0.006 * h * math.sin(0.9 * pos), -0.02 * h + dy), lamp)
    p.setOpacity(1.0)
    sx, sy, sr = w - win.reserved - edge / 2 + dx, 0.34 * h + dy, 0.7 * r
    p.drawPixmap(QRectF(sx - 1.3 * sr, sy - 1.3 * sr, 2.6 * sr, 2.6 * sr), clock, QRectF(clock.rect()))
    _hands(p, sx, sy, sr, ang)


def _scene(win, st, w, h, cols, nrows, accent, dpr):
    cache = st.setdefault("boards", {})
    key = (w, h, win.reserved, cols, nrows, accent, dpr)
    pm = cache.get(key)
    if pm is None:
        if len(cache) >= 3:
            cache.pop(next(iter(cache)))
        pm = cache[key] = _board(st, w, h, win.reserved, cols, nrows, accent, dpr)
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


def pair(times, ends, pos):
    """(vieja, nueva, t0) con el cruce común de arc; la última línea se vacía LAST s después de acabar."""
    if not times:
        return -1, -1, 0.0
    o, n = arc.pair(times, ends, pos)
    last = len(times) - 1
    if n == last and pos >= ends[last] + flap.LAST:
        return last, -1, ends[last] + flap.LAST
    if n < 0:  # antes de la primera: llega 0,25 s antes de sonar
        return (-1, 0, times[0] - 0.25) if pos >= times[0] - 0.25 else (-1, -1, 0.0)
    if o < 0:
        return -1, n, times[n] - 0.25
    return o, n, arc.cross_start(ends[o], times[n])


def _line(win, st, idx, end, accent, accent2):
    """Composición de la línea idx, una vez."""
    cache = st.setdefault("lines", {})
    key = (idx, end, accent)
    L = cache.get(key)
    if L is None:
        if len(cache) >= 6:
            cache.pop(next(iter(cache)))
        words = lyrics.words(win.lines[idx][1])
        model = win.model[idx] if 0 <= idx < len(win.model) else None
        bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
        times = list(lyrics.word_times(win.lines, idx)) if words else []
        times += [end] * (len(words) - len(times))
        ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
        cols, nrows, cells = flap.layout(words)
        first = {}
        for _, i, k in cells.values():
            first[i] = min(k, first.get(i, k))
        L = cache[key] = {"cols": cols, "nrows": nrows, "cells": cells, "times": times, "ends": ends, "bgs": bgs,
                          "first": first, "delays": flap.delays(len(cells)),
                          "accent": accent2 if model and model["agent"] == "v2" else accent}
    return L


def _halves(p, old, new, rect, t, light):
    """Ficha a medio giro de `old` a `new` (pixmaps): cae la aleta de arriba y descubre la nueva."""
    if light:  # Ligera: la ficha entera se cierra y se abre
        pm = old if t < 0.5 else new
        s = abs(1 - 2 * t)
        p.drawPixmap(QRectF(rect.x(), rect.center().y() - rect.height() * s / 2, rect.width(), rect.height() * s),
                     pm, QRectF(pm.rect()))
        return
    x, y, tw, th = rect.x(), rect.y(), rect.width(), rect.height()
    sw, sh = new.width(), new.height() / 2
    p.drawPixmap(QRectF(x, y, tw, th / 2), new, QRectF(0, 0, sw, sh))
    p.drawPixmap(QRectF(x, y + th / 2, tw, th / 2), old, QRectF(0, sh, old.width(), old.height() / 2))
    s = abs(1 - 2 * t)
    if s < 0.06:
        return  # de canto: la aleta no se ve (sin raya oscura en medio de la letra)
    if t < 0.5:
        flap_rect = QRectF(x, y + th / 2 * (1 - s), tw, th / 2 * s)
        p.drawPixmap(flap_rect, old, QRectF(0, 0, old.width(), old.height() / 2))
    else:
        flap_rect = QRectF(x, y + th / 2, tw, th / 2 * s)
        p.drawPixmap(flap_rect, new, QRectF(0, sh, sw, sh))
    p.fillRect(flap_rect, QColor(0, 0, 0, round(80 * (1 - s))))  # la aleta se oscurece de canto


def _draw(win, st, p, now, w, h, pos, Ln, Lo, t0, light, a):
    """Fichas de la línea nueva Ln (y las de la vieja Lo que vuelven a vacías), golpe y Onda Solari."""
    dpr = win.devicePixelRatioF()
    same = Lo is not None and Ln is not None and (Lo["cols"], Lo["nrows"]) == (Ln["cols"], Ln["nrows"])
    B = Ln or Lo  # rejilla del tablero
    x0, y0, tw, th, gap = flap.geometry(B["cols"], B["nrows"], w, h, win.reserved)

    def rect(c, r, g=None):
        gx, gy, gw, gh, gg = g or (x0, y0, tw, th, gap)
        return QRectF(gx + c * (gw + gg), gy + r * (gh + gg), gw, gh)

    def tile(ch, kind="wait", small=False, tint=None, size=None):
        sw, sh = size or (tw, th)
        return _tile(st, ch, kind, small, sw, sh, tint or B["accent"], dpr)

    used = set(Ln["cells"]) if Ln else set()
    if Lo is not None:  # la vieja: sus fichas vuelven a su letra tenue, de izquierda a derecha
        g = flap.geometry(Lo["cols"], Lo["nrows"], w, h, win.reserved)
        for (c, r), (ch, i, _) in Lo["cells"].items():
            if same and (c, r) in used:
                continue  # la nueva la voltea desde aquí
            u = flap.leave(pos, t0, c, Lo["cols"])
            if u >= 1:
                continue
            if same or not Ln:
                used.add((c, r))
            pm = tile(ch, "sung", Lo["bgs"][i], Lo["accent"], g[2:4])
            if u <= 0:
                p.drawPixmap(rect(c, r, g), pm, QRectF(pm.rect()))
            else:
                _halves(p, pm, tile(flap.ghost(c, r), "ghost", size=g[2:4]), rect(c, r, g), u, light)

    _free(win, st, p, now, w, h, B, used, rect, tile, light, a)
    if Ln is None:
        return

    # resplandor detrás de la palabra que suena
    spans = {}
    for (c, r), (_, i, _) in Ln["cells"].items():
        if Ln["times"][i] <= pos < Ln["ends"][i] and not Ln["bgs"][i]:
            spans[i] = spans.get(i, rect(c, r)).united(rect(c, r))
    for i, span in spans.items():
        glow = st.get("glow")
        if glow is None or st["glow_tint"] != Ln["accent"]:
            glow, q = _pixmap(128, 128, 1)
            g = QRadialGradient(64, 64, 64)
            g.setColorAt(0, QColor(*Ln["accent"], 150))
            g.setColorAt(1, QColor(*Ln["accent"], 0))
            q.fillRect(QRectF(0, 0, 128, 128), g)
            q.end()
            st["glow"], st["glow_tint"] = glow, Ln["accent"]
        p.setOpacity(clamp((pos - Ln["times"][i]) / 0.15))
        p.drawPixmap(span.adjusted(-tw, -0.5 * th, tw, 0.5 * th), glow, QRectF(glow.rect()))
    p.setOpacity(1.0)

    arrive = pos - t0 - flap.NEW_AT
    for (c, r), (ch, i, k) in Ln["cells"].items():
        tint, small = Ln["accent"], Ln["bgs"][i]
        tw_ = pos - Ln["times"][i]
        kind = "wait" if tw_ < 0 else "live" if pos < Ln["ends"][i] else "sung"
        area = rect(c, r)
        src = Lo["cells"][c, r] if same and (c, r) in Lo["cells"] else None
        seq = flap.sequence(src[0] if src else flap.ghost(c, r), ch, k + 3 * r, light)
        f = flap.flip(arrive - Ln["delays"][k], len(seq) - 1)
        if f:  # la ficha viaja por 1-2 letras hasta la suya
            j, t = f
            if j == 0:
                start = (tile(src[0], "sung", Lo["bgs"][src[1]], Lo["accent"]) if src
                         else tile(seq[0], "ghost"))
                if not t:
                    if src:
                        p.drawPixmap(area, start, QRectF(start.rect()))
                    continue
            else:
                start = tile(seq[j], "wait", small)
            end = tile(ch, "next" if kind == "wait" else kind, small, tint) if j + 2 == len(seq) else \
                tile(seq[j + 1], "wait", small)
            _halves(p, start, end, area, t, light)
            continue
        if kind == "wait":
            pm = tile(ch, "wait", small)
            p.drawPixmap(area, pm, QRectF(pm.rect()))
            cu = flap.cue(tw_)
            if cu:  # anticipación: la ficha se aclara justo antes de sonar
                p.setOpacity(cu)
                nx = tile(ch, "next", small)
                p.drawPixmap(area, nx, QRectF(nx.rect()))
                p.setOpacity(1.0)
        elif kind == "live":
            on = flap.onset(tw_, k - Ln["first"][i], Ln["ends"][i] - Ln["times"][i])
            live = tile(ch, "live", small, tint)
            if on >= 1:
                p.drawPixmap(area, live, QRectF(live.rect()))
            elif on <= 0:
                nx = tile(ch, "next", small)
                p.drawPixmap(area, nx, QRectF(nx.rect()))
            else:  # al sonar, la ficha da la vuelta y se enciende
                _halves(p, tile(ch, "next", small), live, area, on, light)
        else:
            pm = tile(ch, "sung", small, tint)
            p.drawPixmap(area, pm, QRectF(pm.rect()))
            fade = 1 - (pos - Ln["ends"][i]) / 0.25
            if fade > 0:  # se apaga suavemente
                p.setOpacity(fade * fade)
                on = tile(ch, "live", small, tint)
                p.drawPixmap(area, on, QRectF(on.rect()))
                p.setOpacity(1.0)


def _free(win, st, p, now, w, h, B, used, rect, tile, light, a):
    """Fichas vacías: Onda Solari en el drop (recogida, ola diagonal y rebote) o aleteo con el golpe."""
    cols, nrows = B["cols"], B["nrows"]
    drop = now - win.drop_t
    x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, win.reserved)
    if 0 <= drop < flap.ONDA_END:
        power = (st.get("arc_drop") or (0, 1.0))[1]  # un drop repetido va a media fuerza (arc)
        bw, bh = cols * (tw + gap), nrows * (th + gap)
        rows = {r for _, r in used}
        dark = flap.onda_dark(drop) * power
        if dark:  # recogida: el tablero vacío se oscurece
            p.fillRect(QRectF(x0, y0, bw - gap, bh - gap), QColor(0, 0, 0, round(255 * dark)))
        for r in range(nrows):
            for c in range(cols):
                if (c, r) in used:
                    continue  # las fichas de la letra no se mueven
                k = c * 31 + r * 7
                o = flap.onda(drop, c * (tw + gap), r * (th + gap), bw, bh, k, 1280 / w)
                if o is None:
                    continue
                u, nf, force = o
                j, t = int(u), u - int(u)
                g = " " if r in rows else flap.ghost(c, r)  # junto a la letra, sin letra tenue: no se lee
                if j >= nf:  # ya volteó: sigue encendida y se apaga
                    p.setOpacity(force * power)
                    pm = tile(g, "flash")
                    p.drawPixmap(rect(c, r), pm, QRectF(pm.rect()))
                    continue
                m = " " if r in rows else flap.ghost(c + 3, r + 1)  # 2 volteos: vacía → encendida (otra letra) → encendida (la suya)
                pair_ = ((tile(m, "flash"), tile(g, "flash")) if j else
                         (tile(flap.ghost(c, r), "ghost"), tile(m if nf > 1 else g, "flash")))
                p.setOpacity(force * power)
                _halves(p, *pair_, rect(c, r), t, light)
        p.setOpacity(1.0)
        return
    age = now - win.beat_t
    if not 0 <= age < flap.FLUTTER:
        return
    rows = {r for _, r in used}  # nunca en las filas de la letra
    taken = used | {(c, r) for r in rows for c in range(cols)}
    n = flap.flutters(cols * nrows - len(taken), a.lift, a.chorus)
    t = age / flap.FLUTTER
    p.setOpacity(1 - 0.4 * t)
    for m, (c, r) in enumerate(flap.shaken(win.beat_t, cols, nrows, taken, n)):
        u = clamp(t * 1.25 - 0.05 * m)
        if 0 < u < 1:  # aleteo: vacía → encendida → vacía
            g, x = flap.ghost(c, r), flap.ghost(c + 5, r + 2)
            pair_ = (tile(g, "ghost"), tile(x, "flash")) if u < 0.5 else (tile(x, "flash"), tile(g, "ghost"))
            _halves(p, *pair_, rect(c, r), (2 * u) % 1.0, light)
    p.setOpacity(1.0)


def _lamps(win, p, now, frame, pad, accent):
    """Pilotos en el larguero de arriba: avance de la canción; laten con el golpe."""
    snap = win.snap
    dur = snap.get("duration") or 0 if snap else 0
    done = win.position() / dur if dur else 0.0
    beat = env(now - win.beat_t, 0.04, 0.25)
    n = 24
    y = frame.top() + pad * 0.5
    r = max(1.2, 0.16 * pad)
    p.setPen(Qt.NoPen)
    for i in range(n):
        on = i / n < done
        p.setBrush(QColor(*accent, round(180 + 75 * beat)) if on else QColor(255, 255, 255, 34))
        p.drawEllipse(QPointF(frame.left() + frame.width() * (0.32 + 0.36 * i / (n - 1)), y), r, r)


def _prebake(win, st, L, accent, light, dpr):
    """Hornea con lo que sobra del fotograma (≤ BAKES fichas) la rejilla y las fichas de la línea siguiente."""
    w, h = win.width(), win.height()
    if (w, h, win.reserved, L["cols"], L["nrows"], accent, dpr) not in st.get("boards", {}):
        if st.get("baked", 0) == 0:
            _scene(win, st, w, h, L["cols"], L["nrows"], accent, dpr)
        return
    _, _, tw, th, _ = flap.geometry(L["cols"], L["nrows"], w, h, win.reserved)
    for (c, r), (ch, i, k) in L["cells"].items():
        small = L["bgs"][i]
        need = [(x, "wait") for x in flap.sequence(" ", ch, k + 3 * r, light)[1:]]
        need += [(ch, "next"), (ch, "live"), (ch, "sung")]
        for x, kind in need:
            if st.get("baked", 0) >= BAKES:
                return
            _tile(st, x, kind, small, tw, th, L["accent"], dpr)


def _solo(p, s, h, avail, accent, light):
    """Sin letra: anuncio de estación bajo el tablero y, a los lados, fichas que se encienden como medidor."""
    side = min(0.22 * h, 0.30 * avail)
    pm = s.cover(round(side))
    k = side * (1 + 0.02 * s.beat)
    cx, cy = avail / 2, 0.76 * h
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.setPen(Qt.NoPen)
    m = 0.045 * side
    p.setBrush(QColor(15, 16, 21))
    p.drawRoundedRect(QRectF(cx - k / 2 - m, cy - k / 2 - m, k + 2 * m, k + 2 * m), 8, 8)
    p.drawPixmap(QRectF(cx - k / 2, cy - k / 2, k, k), pm, QRectF(pm.rect()))
    p.fillRect(QRectF(cx - k / 2, cy - 0.75, k, 1.5), QColor(0, 0, 0, 120))  # bisagra de la ficha
    cols, rows = 4 if light else 8, 6
    th = side / rows
    tw = min(th * 0.85, (avail / 2 - side / 2 - 0.06 * avail) / cols - 3)
    on, off = QColor(*accent), QColor(*FACE)
    for i, v in enumerate(s.levels(cols)):  # graves junto a la carátula
        lit = max(1, round(v * rows))
        for sign in (-1, 1):
            x = cx + sign * (side / 2 + m + 0.02 * h + i * (tw + 3) + tw / 2) - tw / 2
            for j in range(rows):
                y = cy + side / 2 - (j + 1) * th
                p.fillRect(QRectF(x, y + 1, tw, th - 2), on if j < lit else off)
                p.fillRect(QRectF(x, y + th / 2 - 0.5, tw, 1), QColor(0, 0, 0, 130))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "flap")
    st["baked"] = 0
    light = win.quality.light
    accent = _tones(tuple(win.rgb))
    accent2 = color.duet([accent], FACE)
    dpr = win.devicePixelRatioF()
    pos = win.position() if win.snap else 0.0
    idx, times, ends = _filtered(win, st) if win.snap and win.lines else ([], [], [])
    o, n, t0 = pair(times, ends, pos)
    if arc.seek_fade(st, pos) < 1 or (o >= 0 and pos - t0 > 0.7):
        o = -1  # salto (sin línea fantasma) o la vieja ya se fue
    Lo = _line(win, st, idx[o], ends[o], accent, accent2) if o >= 0 else None
    Ln = _line(win, st, idx[n], ends[n], accent, accent2) if n >= 0 else None
    B = Ln or Lo
    grid = (B["cols"], B["nrows"]) if B else flap.GRIDS[0]
    hk = (w, h, win.reserved, accent, light, dpr)
    if st.get("hall_key") != hk:
        st["hall_key"], st["hall"] = hk, _hall(w, h, w - win.reserved, accent, light, dpr)
    a = arc.read(win, st, now, pos)
    frame, pad = _frame(*grid, w, h, win.reserved)
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    _back(win, st, p, now, pos, w, h, a, light, frame)
    if Lo and Ln and (Lo["cols"], Lo["nrows"]) != grid:  # cambia el tamaño del tablero: fundido corto
        m = clamp((pos - t0 - 0.03) / 0.15)
        p.setOpacity(1 - m)
        p.drawPixmap(0, 0, _scene(win, st, w, h, Lo["cols"], Lo["nrows"], accent, dpr))
        p.setOpacity(m)
    p.drawPixmap(0, 0, _scene(win, st, w, h, *grid, accent, dpr))
    p.setOpacity(1.0)
    _front(win, st, p, now, pos, w, h, a, light, frame)
    if not (win.snap and not win.snap["ad"] and win.lines and not win.in_gap()):  # habrá aviso: tablero en penumbra
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, 90))
    if vistas.status(win, p, accent):
        return
    p.setRenderHint(QPainter.Antialiasing)
    _lamps(win, p, now, frame, pad, accent)
    s = vistas.solo(win, now)
    if s:
        _solo(p, s, h, w - win.reserved, accent, light)
    if B is None:
        return win._message(p, "♪", rgb=accent)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    _draw(win, st, p, now, w, h, pos, Ln, Lo, t0, light, a)
    p.setOpacity(1.0)
    if n >= 0 and n + 1 < len(times) and pos > times[n + 1] - 1.0:
        _prebake(win, st, _line(win, st, idx[n + 1], ends[n + 1], accent, accent2), accent, light, dpr)

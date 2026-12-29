"""Farolillos (pintura): noche de festival sobre un pueblo junto al río; cada palabra va en su farolillo.

Orden (de lejos a cerca, con paralaje de arc.camera): cielo con luna velada y nubes (0,25) → montañas con bruma
(0,45) → farolillos del cielo en 3 capas → pueblo con pagoda, río y guirnaldas (0,6) → ventanas → suelta masiva del
drop y sus reflejos en el río → farolillos grandes desenfocados (1,3) → tinte ámbar → velo → líneas (quietas).
Estrofa: ~30 farolillos y penumbra. Estribillo: 60, cielo algo ámbar. Drop: «suelta masiva» (lantern.swarm).
Final: se alejan y frenan, el pueblo apaga las ventanas y la noche se oscurece.
Ligera: mismo cuadro en una imagen quieta, farolillos ×0,3, sin desenfocados ni resplandor sumado.
Horneado repartido: como mucho 3 horneados por fotograma (una capa de fondo cuenta 2), fondo principal en el primer
fotograma y el resto en los siguientes; si la carátula o el tamaño cambian en un drop o en plena rampa de estribillo,
se sigue con las capas viejas hasta que pase.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, \
    QRadialGradient

from . import arc, color, lantern as lt, lyrics, vistas

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
NIGHT = lt.NIGHT
BAKES = 3  # horneados como mucho por fotograma (una capa de fondo cuenta 2)
PMS_MAX, LINES_MAX, HALOS_MAX = 100, 6, 8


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


def _font(px):
    f = QFont("Segoe UI")
    f.setPixelSize(max(6, round(px)))
    f.setWeight(QFont.Bold)
    return f


def _margin(w, h):
    return math.ceil(0.03 * max(w, h))


# --- fondo ---

def _sky(q, w, h, accent, m):
    """Cielo: degradado del oscuro de la escena, resplandor del horizonte, estrellas, luna velada y nubes finas."""
    base = lt.shade(accent)
    g = QLinearGradient(0, -m, 0, h)
    g.setColorAt(0, _c(color.mix(base, BLACK, 0.3)))
    g.setColorAt(0.5, _c(lt.surface(accent, 0.10)))
    g.setColorAt(1, _c(lt.surface(accent, 0.20)))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), g)
    glow = QRadialGradient(w / 2, h * 1.02, w * 0.62)  # resplandor del festival en el horizonte
    glow.setColorAt(0, _c(lt.haze(accent), 62))
    glow.setColorAt(0.55, _c(lt.haze(accent), 18))
    glow.setColorAt(1, _c(lt.haze(accent), 0))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), glow)
    rnd = random.Random(3)
    for _ in range(190):  # estrellas, más en lo alto y alguna con brillo de cruz
        x, y = (w + 2 * m) * rnd.random() - m, h * 0.72 * rnd.random() ** 1.7 - m
        r, a = 0.35 + 1.0 * rnd.random() ** 3, (35 + 130 * rnd.random()) * (1 - y / h)
        q.setBrush(_c((236, 240, 255), a))
        q.drawEllipse(QPointF(x, y), r, r)
        if r > 1.1:
            q.fillRect(QRectF(x - 3 * r, y - 0.25, 6 * r, 0.5), _c(WHITE, a * 0.4))
            q.fillRect(QRectF(x - 0.25, y - 3 * r, 0.5, 6 * r), _c(WHITE, a * 0.4))
    mx, my, mr = 0.80 * w, 0.16 * h, 0.042 * h  # luna velada por la bruma
    mg = QRadialGradient(mx, my, mr * 5)
    mg.setColorAt(0, _c((255, 238, 210), 70))
    mg.setColorAt(0.3, _c((255, 238, 210), 22))
    mg.setColorAt(1, _c((255, 238, 210), 0))
    q.setBrush(mg)
    q.drawEllipse(QPointF(mx, my), mr * 5, mr * 5)
    disc = QRadialGradient(mx - 0.3 * mr, my - 0.3 * mr, mr * 1.3)
    disc.setColorAt(0, _c((255, 246, 226), 235))
    disc.setColorAt(1, _c((226, 210, 186), 200))
    q.setBrush(disc)
    q.drawEllipse(QPointF(mx, my), mr, mr)
    for dx, dy, r in ((0.3, -0.2, 0.22), (-0.35, 0.25, 0.16), (0.1, 0.45, 0.12)):  # mares de la luna
        q.setBrush(_c((200, 184, 164), 70))
        q.drawEllipse(QPointF(mx + dx * mr, my + dy * mr), r * mr, r * mr)
    for k, (cx, cy, cw) in enumerate(((0.78, 0.18, 0.30), (0.25, 0.10, 0.36), (0.55, 0.27, 0.42))):  # nubes finas
        cg = QRadialGradient(0, 0, 1)
        tone = color.mix(lt.surface(accent, 0.15), (150, 140, 150), 0.25)
        cg.setColorAt(0, _c(tone, 70 - 12 * k))
        cg.setColorAt(1, _c(tone, 0))
        q.save()
        q.translate(cx * w, cy * h)
        q.scale(cw * w, 0.018 * h)
        q.setBrush(cg)
        q.drawEllipse(QPointF(0, 0), 1, 1)
        q.restore()


def _hills(q, w, h, accent, m):
    """Montañas en dos crestas, con una banda de bruma entre ellas."""
    for k, (base, amp, tone) in enumerate(((0.76, 0.07, 0.12), (0.85, 0.045, 0.06))):
        path = QPainterPath(QPointF(-m, h + m))
        for i in range(49):
            x = -m + (w + 2 * m) * i / 48
            path.lineTo(x, h * (base - amp * (0.55 * math.sin(i * 0.33 + k * 2) + 0.3 * math.sin(i * 0.87 + k)
                                              + 0.15 * math.sin(i * 2.1 + 3 * k))))
        path.lineTo(w + m, h + m)
        g = QLinearGradient(0, h * (base - amp), 0, h)
        top = color.mix(lt.surface(accent, tone), BLACK, 0.35 + 0.3 * k)
        g.setColorAt(0, _c(top))
        g.setColorAt(1, _c(color.mix(top, BLACK, 0.5)))
        q.fillPath(path, g)
        mist = QLinearGradient(0, h * (base - 0.01), 0, h * (base + 0.06))  # bruma que sube del valle
        mist.setColorAt(0, _c(lt.surface(accent, 0.2), 0))
        mist.setColorAt(0.6, _c(color.mix(lt.surface(accent, 0.2), lt.haze(accent), 0.15), 70))
        mist.setColorAt(1, _c(lt.surface(accent, 0.2), 0))
        q.fillRect(QRectF(-m, h * (base - 0.01), w + 2 * m, 0.07 * h), mist)


def _houses(w, h):
    """Casas del pueblo: [(x, ancho, alto del muro, alto del tejado)] deterministas."""
    rnd = random.Random(5)
    out, x = [], -0.06 * w
    while x < 1.06 * w:
        bw = (0.035 + 0.05 * rnd.random()) * w
        out.append((x, bw, (0.025 + 0.035 * rnd.random()) * h, (0.012 + 0.02 * rnd.random()) * h))
        x += bw + 0.004 * w * rnd.random()
    return out


PAGODA = 0.17  # x (·ancho) de la pagoda


def _roof(q, x, y, bw, rh, wall, rim):
    roof = QPainterPath(QPointF(x - 0.08 * bw, y))
    roof.quadTo(QPointF(x + 0.25 * bw, y - 0.2 * rh), QPointF(x + bw / 2, y - rh))
    roof.quadTo(QPointF(x + 0.75 * bw, y - 0.2 * rh), QPointF(x + 1.08 * bw, y))
    roof.closeSubpath()
    q.fillPath(roof, _c(wall))
    q.strokePath(roof, QPen(_c(rim, 70), 1.2))


def _village(q, w, h, accent, m):
    """Pueblo en silueta con tejados curvos y una pagoda, sobre la orilla; el río con el reflejo de la luna."""
    wall = color.mix(lt.shade(accent), BLACK, 0.5)
    rim = color.mix(lt.haze(accent), WHITE, 0.15)  # el festival perfila los tejados
    base = lt.BANK * h
    px, pw = PAGODA * w, 0.05 * w
    for k in range(4):  # pagoda de 4 pisos
        fw = pw * (1 - 0.16 * k)
        y = base - 0.05 * h - k * 0.034 * h
        q.setBrush(_c(wall))
        q.drawRect(QRectF(px - 0.36 * fw, y, 0.72 * fw, 0.036 * h))
        _roof(q, px - fw / 2, y + 0.002 * h, fw, 0.018 * h, wall, rim)
    q.fillRect(QRectF(px - 1, base - 0.05 * h - 4 * 0.034 * h - 0.03 * h, 2, 0.03 * h), _c(wall))
    for x, bw, wh, rh in _houses(w, h):
        if abs(x + bw / 2 - px) < pw * 0.8:
            continue
        q.setBrush(_c(wall))
        q.drawRect(QRectF(x + 0.08 * bw, base - wh, 0.84 * bw, wh + 1))
        _roof(q, x, base - wh, bw, rh, wall, rim)
    g = QLinearGradient(0, base, 0, h + m)  # río
    g.setColorAt(0, _c(lt.surface(accent, 0.16)))
    g.setColorAt(1, _c(color.mix(lt.shade(accent), BLACK, 0.4)))
    q.fillRect(QRectF(-m, base, w + 2 * m, h - base + m), g)
    q.fillRect(QRectF(-m, base, w + 2 * m, 1.2), _c(rim, 60))
    rnd = random.Random(7)
    for k in range(16):  # el río ondula el reflejo de la luna
        y = base + (0.006 + 0.06 * k / 16) * h
        hw = (0.012 + 0.03 * rnd.random()) * w * (1 + k / 10)
        q.fillRect(QRectF(0.80 * w - hw / 2 + (rnd.random() - 0.5) * 0.02 * w, y, hw, 1.4), _c((255, 240, 214), 70 - 3 * k))


def _windows(q, w, h, accent):
    """Ventanas encendidas, su reflejo en el río y guirnaldas de farolillos entre tejados."""
    rnd = random.Random(9)
    base = lt.BANK * h
    for x, bw, wh, rh in _houses(w, h):
        if abs(x + bw / 2 - PAGODA * w) < 0.04 * w:
            continue
        for _ in range(1 + int(rnd.random() * 2.5)):
            ww, wy = 0.11 * bw, base - wh * (0.35 + 0.35 * rnd.random())
            wx = x + bw * (0.2 + 0.6 * rnd.random())
            q.setBrush(_c(lt.WARM, 150 + 90 * rnd.random()))
            q.drawRect(QRectF(wx, wy, ww, ww * 1.2))
            q.setBrush(_c(lt.WARM, 34))
            q.drawRect(QRectF(wx - 1, 2 * base - wy + 2, ww + 2, ww * 2.6))
    for k in range(4):  # ventanas de la pagoda
        y = base - 0.05 * h - k * 0.034 * h + 0.012 * h
        q.setBrush(_c(lt.WARM, 200))
        q.drawRect(QRectF(PAGODA * w - 0.006 * w, y, 0.012 * w, 0.012 * h))
    houses = _houses(w, h)
    q.setPen(QPen(_c((40, 30, 26), 150), 1.0))
    for i in range(0, len(houses) - 2, 3):  # guirnaldas: un cordel colgado con farolillos diminutos
        x0, b0, w0, r0 = houses[i]
        x1, b1, w1, r1 = houses[i + 2]
        a = QPointF(x0 + b0 / 2, base - w0 - r0 * 0.6)
        b = QPointF(x1 + b1 / 2, base - w1 - r1 * 0.6)
        sag = 0.018 * h
        path = QPainterPath(a)
        path.quadTo(QPointF((a.x() + b.x()) / 2, max(a.y(), b.y()) + sag), b)
        q.setBrush(Qt.NoBrush)
        q.drawPath(path)
        for j in range(1, 8):
            pt = path.pointAtPercent(j / 8)
            tone = lt.WARM if j % 3 else accent
            q.setBrush(_c(tone, 70))
            q.setPen(Qt.NoPen)
            q.drawEllipse(pt, 4.0, 4.0)
            q.setBrush(_c(color.mix(tone, WHITE, 0.3), 230))
            q.drawEllipse(pt, 1.6, 2.0)
            q.setPen(QPen(_c((40, 30, 26), 150), 1.0))
    q.setPen(Qt.NoPen)


def _layer(w, h, dpr, draw, margin=True):
    """Capa (con margen para el paralaje si margin): draw(q, m) pinta en coordenadas de pantalla."""
    m = _margin(w, h) if margin else 0
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    draw(q, m)
    q.end()
    return pm


def _flat(w, h, accent, dpr):
    """Ligera: todo el fondo quieto en una imagen (cielo, montañas y pueblo)."""
    def draw(q, m):
        _sky(q, w, h, accent, 0)
        _hills(q, w, h, accent, 0)
        _village(q, w, h, accent, 0)
    return _layer(w, h, dpr, draw, False)


def _amber(w, h, accent, dpr):
    """Tinte ámbar del cielo (estribillo y cola del drop): fuerte abajo y arriba, casi nada en la franja de la letra.
    Con el cielo frío (verdes) va más rojo y más suave: el ámbar sobre verde oscuro da caqui."""
    cold = lt.shade(accent) == lt.COLD
    tone, k = ((255, 112, 60), 0.7) if cold else (lt.AMBER, 1.0)
    pm, q = _pixmap(w, h, dpr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, _c(tone, 50 * k))
    g.setColorAt(0.3, _c(tone, 14 * k))
    g.setColorAt(0.6, _c(tone, 14 * k))
    g.setColorAt(1, _c(tone, 110 * k))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.end()
    return pm


def _veil(w, h, avail, accent, dpr):
    pm, q = _pixmap(w, h, dpr)
    rx, ry = 0.5 * avail, 0.22 * h
    dark = color.mix(lt.shade(accent), BLACK, 0.3)
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, _c(dark, 220))
    g.setColorAt(0.6, _c(dark, 140))
    g.setColorAt(1, _c(dark, 0))
    q.translate(avail / 2, lt.TEXT_Y * h)
    q.scale(1.0, ry / rx)
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


# --- sprites ---

def _barrel(r, inset):
    """Silueta de farolillo: bordes de arriba y abajo rectos, laterales abombados."""
    path = QPainterPath(QPointF(r.left() + inset, r.top()))
    path.lineTo(r.right() - inset, r.top())
    path.cubicTo(QPointF(r.right() + 0.25 * inset, r.top() + 0.18 * r.height()),
                 QPointF(r.right() + 0.25 * inset, r.bottom() - 0.18 * r.height()), QPointF(r.right() - inset, r.bottom()))
    path.lineTo(r.left() + inset, r.bottom())
    path.cubicTo(QPointF(r.left() - 0.25 * inset, r.bottom() - 0.18 * r.height()),
                 QPointF(r.left() - 0.25 * inset, r.top() + 0.18 * r.height()), QPointF(r.left() + inset, r.top()))
    return path


def _small(paper, dpr):
    """Farolillo del cielo, 40×52 (se escala): papel con la llama abajo, tapas oscuras y su luz alrededor."""
    pm, q = _pixmap(40, 52, dpr)
    g = QRadialGradient(20, 30, 20)
    g.setColorAt(0, _c(paper, 110))
    g.setColorAt(1, _c(paper, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(20, 30), 20, 22)
    body = QRectF(12, 16, 16, 24)
    fill = QRadialGradient(20, 36, 16)
    fill.setColorAt(0, _c(color.mix(lt.WARM, WHITE, 0.7)))
    fill.setColorAt(0.45, _c(color.mix(paper, WHITE, 0.25)))
    fill.setColorAt(1, _c(color.mix(paper, BLACK, 0.3)))
    q.setBrush(fill)
    q.drawPath(_barrel(body, 3.5))
    q.setBrush(_c((30, 20, 16)))
    q.drawRect(QRectF(14.5, 14.5, 11, 2))
    q.drawRect(QRectF(15.5, 39.5, 9, 1.6))
    q.end()
    return pm


def _bokeh(paper, dpr):
    """Farolillo grande desenfocado: el de cielo pintado pequeño y ampliado suavizado (desenfoque horneado)."""
    tiny = _small(paper, 1.0).scaled(10, 13, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    big = tiny.scaled(round(80 * dpr), round(104 * dpr), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    big.setDevicePixelRatio(dpr)
    return big


def _halo(rgb, dpr):
    pm, q = _pixmap(128, 128, dpr)
    g = QRadialGradient(64, 64, 64)
    g.setColorAt(0, _c(rgb, 190))
    g.setColorAt(0.35, _c(rgb, 80))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 128, 128), g)
    q.end()
    return pm


# --- farolillo de palabra ---

def _pad(px):
    return max(6, math.ceil(0.22 * px))  # tildes de mayúscula (ÁÉÍÓÚÑ) y cordel caben de sobra


def word_pm(text, px, kind, tint, dpr):
    """Farolillo de papel con la palabra dentro. kind: wait | lit | sung. Centrado en el cuerpo.

    wait: papel apagado (L 0,30 del acento) y letra crema. lit: papel del acento oscurecido hasta que la letra
    blanca tenga ≥ 4,6:1, con la llama cálida abajo (lejos de la letra). sung: templado, letra del acento clara.
    """
    font = _font(px)
    fm = QFontMetricsF(font)
    tw = fm.horizontalAdvance(text)
    bw, bh = max(tw + 2 * lt.BODY_PAD * px, lt.BODY_H * px / lt.ASPECT), lt.BODY_H * px
    m, ext = 0.2 * px + 2, _pad(px) + 0.3 * px
    pm, q = _pixmap(bw + 2 * m, bh + 2 * ext, dpr)
    body = QRectF(m, ext, bw, bh)
    cx, cy = body.center().x(), body.center().y()
    lit_paper = lt.lit_paper(tint)
    if kind == "lit":
        paper, ink = lit_paper, WHITE
        rim = color.mix(tint, WHITE, 0.35)
    elif kind == "sung":
        paper = color.mix(lit_paper, lt.shade(tint), 0.4)
        rim, ink = color.mix(tint, BLACK, 0.3), color.mix(tint, WHITE, 0.62)
    else:
        paper, ink = lt.papers(tint)
        rim = color.mix(paper, lt.CREAM, 0.25)
    lit = kind == "lit"
    dark = (30, 20, 16)
    q.setPen(QPen(_c((80, 66, 56), 200), max(1.0, 0.04 * px)))  # cordel (no toca el borde del pixmap)
    q.drawLine(QPointF(cx, 2 + 0.04 * px), QPointF(cx, ext))
    q.setPen(QPen(_c(rim, 220), max(1.0, 0.07 * px)))  # borla
    q.drawLine(QPointF(cx, body.bottom()), QPointF(cx, body.bottom() + 0.75 * (ext - 2)))
    q.setPen(Qt.NoPen)
    inset = min(0.16 * bw, 0.22 * bh)
    shape = _barrel(body, inset)
    g = QLinearGradient(body.left(), 0, body.right(), 0)  # el papel es más oscuro en los costados (volumen)
    g.setColorAt(0, _c(color.mix(paper, BLACK, 0.35)))
    g.setColorAt(0.22, _c(paper))
    g.setColorAt(0.78, _c(paper))
    g.setColorAt(1, _c(color.mix(paper, BLACK, 0.35)))
    q.setBrush(g)
    q.drawPath(shape)
    if kind != "wait":  # la llama cálida abajo, de dentro afuera; arriba la luz escapa por el borde
        fl = QRadialGradient(cx, body.bottom() - 0.18 * bh, 0.55 * bh)
        warm = lt.WARM if lit else color.mix(lt.WARM, paper, 0.5)
        fl.setColorAt(0, _c(color.mix(warm, WHITE, 0.4), 200 if lit else 90))
        fl.setColorAt(0.4, _c(warm, 90 if lit else 35))
        fl.setColorAt(1, _c(warm, 0))
        q.save()
        q.setClipPath(shape)
        q.fillRect(QRectF(body.left(), cy + 0.05 * bh, bw, bh / 2), fl)
        top = QLinearGradient(0, body.top(), 0, body.top() + 0.22 * bh)
        top.setColorAt(0, _c(color.mix(rim, WHITE, 0.3), 150 if lit else 60))
        top.setColorAt(1, _c(rim, 0))
        q.fillRect(QRectF(body.left(), body.top(), bw, 0.22 * bh), top)
        q.restore()
    n = max(3, round(bw / (0.55 * px)))  # costillas de bambú
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(_c(color.mix(paper, BLACK, 0.45), 100 if lit else 140), max(1.0, 0.03 * px)))
    for k in range(1, n):
        x = body.left() + bw * k / n
        bulge = (x - cx) * 0.22
        path = QPainterPath(QPointF(x + (cx - x) * 2 * inset / bw, body.top() + 1))
        path.quadTo(QPointF(x + bulge, cy), QPointF(x + (cx - x) * 2 * inset / bw, body.bottom() - 1))
        q.drawPath(path)
    q.setPen(QPen(_c(rim, 220 if lit else 140), max(1.0, 0.045 * px)))
    q.drawPath(shape)
    q.setPen(Qt.NoPen)
    capw, caph = bw - 2 * inset + 0.1 * px, 0.13 * bh  # tapas oscuras
    for y in (body.top() - caph * 0.5, body.bottom() - caph * 0.5):
        q.setBrush(_c(dark))
        q.drawRoundedRect(QRectF(cx - capw / 2, y, capw, caph), caph * 0.3, caph * 0.3)
        q.fillRect(QRectF(cx - capw / 2 + 2, y + caph * 0.18, capw - 4, max(1.0, caph * 0.14)),
                   _c(color.mix(rim, WHITE, 0.2), 190 if lit else 70))
    path = QPainterPath()
    path.addText(QPointF(cx - tw / 2, cy + (fm.ascent() - fm.descent()) / 2), font, text)
    if lit:
        q.fillPath(path.translated(0, 0.05 * px), _c(BLACK, 110))
        q.strokePath(path, QPen(_c(color.mix(paper, BLACK, 0.5), 200), max(1.5, 0.07 * px)))
    q.fillPath(path, _c(ink))
    q.end()
    return pm


def _get(st, text, px, kind, tint, dpr, force=False, bake=True):
    """Farolillo de la caché; si no está, se hornea si quedan horneados en este fotograma (o si force)."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint, dpr)
    pm = cache.get(key)
    if pm is None and bake and (force or st["baked"] < BAKES):
        st["baked"] += 1
        pm = word_pm(text, px, kind, tint, dpr)
        while len(cache) >= PMS_MAX:
            cache.pop(next(iter(cache)))
        cache[key] = pm
    return pm


def _line_ends(win, st):
    """ends[i] para arc.pair: fin de la línea i (o el inicio de la siguiente), una vez por letra."""
    key = (id(win.lines), len(win.lines))
    if st.get("ends_key") != key:
        times = [ln[0] for ln in win.lines]
        ends = []
        for i, t in enumerate(times):
            model = win.model[i] if i < len(win.model) else None
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            ends.append(model["end"] if model and model.get("end", 0) > t else nxt)
        st["ends_key"], st["times"], st["ends"] = key, times, ends
    return st["times"], st["ends"]


def _line(win, st, idx, w, h, tints):
    """Composición de la línea idx, una vez: palabras, cajas y tiempos."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, tints)
    L = cache.get(key)
    if L is not None:
        return L
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    end = _line_ends(win, st)[1][idx]
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times += [end] * (len(words) - len(times))
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    fm = QFontMetricsF(_font(100))
    px, boxes = lt.fit([fm.horizontalAdvance(x) / 100 for x in words], bgs, w - win.reserved, h)
    while len(cache) >= LINES_MAX:
        cache.pop(next(iter(cache)))
    L = cache[key] = {"words": words, "bgs": bgs, "times": times, "ends": ends, "px": px, "boxes": boxes,
                      "start": start, "end": end, "tint": tints[1] if model and model["agent"] == "v2" else tints[0]}
    return L


def _blit(p, pm, cx, cy, scale, a):
    if pm is not None and a > 0.004:
        vistas.blit(p, pm, cx, cy, scale, a)


def _halo_of(st, rgb, dpr):
    halos = st.setdefault("halos", {})
    pm = halos.get(rgb)
    if pm is None:
        while len(halos) >= HALOS_MAX:
            halos.pop(next(iter(halos)))
        pm = halos[rgb] = _halo(rgb, dpr)
    return pm


def _draw_line(win, st, p, now, pos, L, dy, fade, h, light, dpr, entering, old):
    """Farolillos de la línea L desplazados dy px, con opacidad fade. entering: s desde que empezó a entrar (o None).

    old: la línea que se va solo usa farolillos ya horneados (nunca uno nuevo en el fotograma del cambio).
    """
    if fade <= 0.004:
        return
    tint = L["tint"]
    flame = 1 + lt.BEAT_FLAME * lt.flicker(now - win.beat_t, win.beat_t)
    halo = _halo_of(st, color.mix(tint, WHITE, 0.15), dpr)
    em = L["px"]
    n = len(L["words"])
    for i, box in enumerate(L["boxes"]):
        if box is None:
            continue
        cx, cy, bw, bh, s = box
        text, fpx = L["words"][i], L["px"] * s
        bx, by = lt.bob(pos, i)
        a = fade * (0.85 if L["bgs"][i] else 1.0)
        down = 0.0
        if entering is not None:
            ea, down = lt.enter(entering, i, n)
            a *= ea
        if a <= 0.004:
            continue
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        on, cool, scale, wdy = lt.word(tw, dur)
        live = on * (1 - cool)
        x = cx + bx * 0.003 * h
        y = cy + by * 0.004 * h + dy + (down + wdy) * em
        if on > 0 and not (light and cool >= 1):  # la llama prende de dentro afuera (suma luz)
            k = lt.glow_scale(tw) if tw < 0.4 else 1.0
            glow = live * (0.75 * flame) + (0.0 if light else 0.14) * cool
            gw, gh = (bw * 1.2 + bh * 1.1) * k, bh * 2.3 * k
            if not light:
                p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.setOpacity(min(1.0, a * glow * (1.0 if not light else 0.6)))
            p.drawPixmap(QRectF(x - gw / 2, y - gh / 2, gw, gh), halo, QRectF(halo.rect()))
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        bake = not old
        if on < 1:
            wait_a = lt.WAIT_A + (1 - lt.WAIT_A) * (1 - scale) / 0.04 if tw < 0 else lt.WAIT_A  # se aviva al agacharse
            _blit(p, _get(st, text, fpx, "wait", tint, dpr, bake=bake), x, y, scale, a * wait_a * (1 - on))
        if on <= 0:
            continue
        if cool > 0:
            _blit(p, _get(st, text, fpx, "sung", tint, dpr, bake=bake), x, y, scale, a * lt.SUNG_A * (cool if cool < 1 else 1))
        if cool >= 1:
            continue
        pm = _get(st, text, fpx, "lit", tint, dpr, force=not old, bake=bake)
        _blit(p, pm, x, y, scale, a * on * (1 - cool))
        if pm is not None and win.bloom_k and live > 0:  # resplandor común de la app (0 en Ligera)
            k = scale / pm.devicePixelRatio()
            pw, ph = pm.width() * k, pm.height() * k
            win.finish.draw_bloom(p, pm, QRectF(x - pw / 2, y - ph / 2, pw, ph), tint, 0.3 * live * a * win.bloom_k, 0.9)


def _prewarm(win, st, pos, idx, w, h, tints, dpr):
    """Con los horneados que sobren: la línea actual (todos sus estados) y, desde 1 s antes, la siguiente."""
    for j, kinds in ((idx, ("wait", "lit", "sung")), (idx + 1, ("wait", "lit")), (idx + 1, ("sung",))):
        if not 0 <= j < len(win.lines) or st["baked"] >= BAKES:
            return
        if j > idx and pos < win.lines[j][0] - 1.0:
            return
        L = _line(win, st, j, w, h, tints)
        for i, box in enumerate(L["boxes"]):
            if box is None:
                continue
            for kind in kinds:
                if j == idx and kind == "wait" and pos > L["times"][i]:
                    continue
                if _get(st, L["words"][i], L["px"] * box[4], kind, L["tint"], dpr) is None:
                    return


# --- cielo vivo ---

def _sprite(p, pm, x, y, sh, a):
    if a > 0.01:
        sw = sh * 40 / 52
        p.setOpacity(min(1.0, a))
        p.drawPixmap(QRectF(x - sw / 2, y - sh / 2, sw, sh), pm, QRectF(pm.rect()))


def _skies(st, p, phase, w, h, light, sc, off):
    """Farolillos del cielo en 3 capas (cálidos; uno de cada cuatro del color de la carátula)."""
    warm, tinted = st["small"]
    flame = sc["flame"]
    for layer, (n, size, _, alpha) in enumerate(lt.LAYERS):
        ox, oy = off(0.3 + 0.2 * layer)
        sh = size * h * 2.3 * sc["shrink"]
        for i in range(round(n * sc["count"] * (0.3 if light else 1.0))):
            x, y, a = lt.sky(layer, i, phase)
            _sprite(p, tinted if i % 4 == 1 else warm, x * w + ox, y * h + oy, sh, a * alpha * flame)
    p.setOpacity(1.0)


def _swarm(win, st, p, now, w, h, light, flame):
    """Suelta masiva del drop: 90 farolillos (30 en Ligera) en 3 capas, con su reflejo en el río."""
    age = now - win.drop_t
    if not 0 <= age < lt.GATHER + 0.3 + lt.SWARM_LIFE:
        return
    strength = st.get("arc_drop", (0, 1.0))[1]
    warm, tinted = st["small"]
    avail = w - win.reserved
    bank = lt.BANK * h
    for i in range(30 if light else lt.SWARM_N):
        f = lt.swarm(i, age)
        if f is None:
            continue
        x, y, layer, a = f
        sh = (0.02 + 0.075 * lt.SWARM_SIZE[layer] * (0.8 + 0.4 * lt.hash01(i, 5))) * h
        pm = tinted if i % 5 == 2 else warm
        a *= strength * flame * (1.0, 0.85, 0.65)[layer]
        _sprite(p, pm, x * avail, y * h, sh, a)
        ry = 2 * bank - y * h
        if not light and ry < h and a > 0.05:  # reflejo en el río, aplastado y más tenue
            p.setOpacity(min(1.0, 0.3 * a))
            sw = sh * 40 / 52
            p.drawPixmap(QRectF(x * avail - sw / 2, ry - sh * 0.3, sw, sh * 0.6), pm, QRectF(pm.rect()))
    p.setOpacity(1.0)


def _near(st, p, pos, w, h, lift, off):
    """Farolillos grandes desenfocados que cruzan despacio por delante (nunca por la franja de la letra)."""
    pm = st["layers"].get("bokeh")
    if pm is None:
        return
    ox, oy = off(1.3)
    for i in range(1 + round(2 * lift)):
        x = ((0.23 + 0.41 * i + 0.012 * pos * (1 + 0.3 * i)) % 1.3 - 0.15) * w
        y = 0.12 + 0.62 * ((0.37 + 0.53 * i) % 1.0)
        if 0.25 < y < 0.68:
            y = 0.16 if y < 0.46 else 0.8
        sh = (0.18 + 0.05 * i) * h
        sw = sh * 80 / 104
        p.setOpacity(0.30)
        p.drawPixmap(QRectF(x - sw / 2 + ox, y * h - sh / 2 + oy, sw, sh), pm, QRectF(pm.rect()))
    p.setOpacity(1.0)


def _bake_layers(st, w, h, accent, avail, light, dpr):
    """Hornea como mucho una capa que falte por fotograma (cuenta 2 horneados); la principal, en el primero."""
    lay = st["layers"]
    if light:
        order = (("flat", lambda: _flat(w, h, accent, dpr)),
                 ("windows", lambda: _layer(w, h, dpr, lambda q, m: _windows(q, w, h, accent), False)),
                 ("amber", lambda: _amber(w, h, accent, dpr)))
    else:
        order = (("far", lambda: _layer(w, h, dpr, lambda q, m: _sky(q, w, h, accent, m))),
                 ("hills", lambda: _layer(w, h, dpr, lambda q, m: _hills(q, w, h, accent, m))),
                 ("village", lambda: _layer(w, h, dpr, lambda q, m: _village(q, w, h, accent, m))),
                 ("windows", lambda: _layer(w, h, dpr, lambda q, m: _windows(q, w, h, accent))),
                 ("veil", lambda: _veil(w, h, avail, accent, dpr)),
                 ("amber", lambda: _amber(w, h, accent, dpr)),
                 ("bokeh", lambda: _bokeh(lt.WARM, dpr)))
    for name, make in order:
        if name not in lay:
            if st["baked"] == 0:
                lay[name] = make()
                st["baked"] += 2
            break
    return lay


def _put(p, lay, name, w, h, off, depth, alpha=1.0, zoom=1.0, top=0.0, bottom=1.0):
    """Capa centrada con paralaje; solo la franja de pantalla top..bottom (·alto): lo transparente no se pinta."""
    pm = lay.get(name)
    if pm is None or alpha <= 0.01:
        return
    dpr = pm.devicePixelRatio()
    W, H = pm.width() / dpr, pm.height() / dpr
    m = (H - h) / 2  # margen de la capa
    y0, y1 = max(0.0, top * h + m), min(H, bottom * h + m)
    ox, oy = off(depth)
    p.setOpacity(min(1.0, alpha))
    p.drawPixmap(QRectF(w / 2 + ox - W * zoom / 2, h / 2 + oy + (y0 - H / 2) * zoom, W * zoom, (y1 - y0) * zoom), pm,
                 QRectF(0, y0 * dpr, pm.width(), (y1 - y0) * dpr))
    p.setOpacity(1.0)


def _glow_river(st, p, w, h, k, accent, dpr):
    """Impacto del drop: el río se enciende cálido donde salen los farolillos (no es un fogonazo de pantalla)."""
    if k <= 0.01:
        return
    pm = _halo_of(st, color.mix(lt.WARM, WHITE, 0.1), dpr)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.setOpacity(min(1.0, 0.8 * k))
    p.drawPixmap(QRectF(-0.1 * w, lt.BANK * h - 0.22 * h, 1.2 * w, 0.44 * h), pm, QRectF(pm.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)


def _big_lantern(p, s, w, h, avail, light):
    """Modo sin letra: farolillo grande con la carátula (tapas y borla) y sus reflejos en el río según la música."""
    side = round(min(0.26 * h, 0.3 * avail))
    pm = s.cover(side)
    d = side * (1 + 0.025 * s.beat)
    cx, cy = avail / 2, 0.22 * h
    box = QRectF(cx - d / 2, cy - d / 2, d, d)
    body = QPainterPath()
    body.moveTo(box.left() + 0.1 * d, box.top())
    body.lineTo(box.right() - 0.1 * d, box.top())
    body.cubicTo(box.right() + 0.1 * d, box.top() + 0.2 * d, box.right() + 0.1 * d, box.bottom() - 0.2 * d,
                 box.right() - 0.1 * d, box.bottom())
    body.lineTo(box.left() + 0.1 * d, box.bottom())
    body.cubicTo(box.left() - 0.1 * d, box.bottom() - 0.2 * d, box.left() - 0.1 * d, box.top() + 0.2 * d,
                 box.left() + 0.1 * d, box.top())
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.setPen(Qt.NoPen)
    if not light:
        glow = QRadialGradient(cx, cy, d)
        glow.setColorAt(0, _c(lt.WARM, 120 + 60 * s.beat))
        glow.setColorAt(1, _c(lt.WARM, 0))
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), d, d)
    p.fillRect(QRectF(cx - 1, 0, 2, box.top()), _c(BLACK, 180))
    p.save()
    p.setClipPath(body)
    p.drawPixmap(box.adjusted(-0.05 * d, 0, 0.05 * d, 0), pm, QRectF(pm.rect()))
    shade = QLinearGradient(box.left() - 0.05 * d, 0, box.right() + 0.05 * d, 0)  # volumen y luz de vela
    for at, rgb, a in ((0, BLACK, 190), (0.22, BLACK, 40), (0.5, lt.WARM, 45), (0.78, BLACK, 40), (1, BLACK, 190)):
        shade.setColorAt(at, _c(rgb, a))
    p.fillRect(box.adjusted(-0.1 * d, 0, 0.1 * d, 0), shade)
    p.setPen(QPen(_c(BLACK, 55), 1.5))
    p.setBrush(Qt.NoBrush)
    for k in (0.18, 0.4):  # varillas
        p.drawEllipse(QPointF(cx, cy), k * d, 0.75 * d)
    p.restore()
    cap = 0.055 * d
    for y in (box.top() - cap, box.bottom()):
        p.fillRect(QRectF(cx - 0.44 * d, y, 0.88 * d, cap), _c((38, 16, 12)))
        p.fillRect(QRectF(cx - 0.44 * d, y + cap / 2 - 1, 0.88 * d, 2), _c((232, 180, 90)))
    ty = box.bottom() + cap
    sway = 0.02 * d * math.sin(1.7 * s.pos)
    p.setPen(QPen(_c((214, 60, 50)), max(1.5, 0.008 * d)))
    for k in range(-3, 4):
        p.drawLine(QPointF(cx, ty), QPointF(cx + k * 0.014 * d + sway, ty + 0.17 * d))
    p.setPen(Qt.NoPen)
    n = 9 if light else 18
    bank, step = lt.BANK * h - 0.02 * h, 0.8 * avail / n
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    for i, v in enumerate(s.levels(n)):  # reflejos: trazos cálidos partidos que bajan desde la orilla
        x = avail / 2 + (-1 if i % 2 else 1) * (i // 2 + 0.5) * step
        for j in range(round(1 + 5 * v)):
            p.fillRect(QRectF(x - (0.2 - 0.02 * j) * step, bank + j * 0.013 * h, (0.4 - 0.04 * j) * step, 0.006 * h),
                       _c(lt.WARM, 190 - 26 * j))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "lantern")
    st["baked"] = 0
    light = win.quality.light
    accent = lt.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    if st.get("tints_key") != accent:
        st["tints_key"] = accent
        st["tints"] = (accent, lt.tones(color.duet([accent], NIGHT)))
    tints = st["tints"]
    avail = w - win.reserved
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    key = (w, h, accent, light, avail, dpr)
    busy = 0 <= now - win.drop_t < 2.0 or 0.02 < a.chorus < 0.98  # nada de rehornear el fondo en un drop o una rampa de estribillo
    if st.get("bg_key") != key and not (busy and st.get("layers")):
        st["bg_key"] = key
        st["layers"] = {}
        st["small"] = (_small(lt.WARM, dpr), _small(color.mix(accent, WHITE, 0.15), dpr))  # 40×52: no cuentan
    lay = _bake_layers(st, w, h, accent, avail, light, dpr)
    sc = lt.scene(a.lift, a.chorus, a.beat * (0.25 + 0.75 * a.lift), a.outro, a.energy)
    sc["flame"] = 1 + lt.BEAT_FLAME * lt.flicker(now - win.beat_t, win.beat_t) * (0.5 + 0.5 * a.lift)
    dpos = pos - st.get("ppos", pos)
    st["ppos"] = pos
    st["phase"] = lt.advance(st.get("phase", pos), dpos, sc["speed"])
    dim, win_k, river, amber = lt.drop_fx(now - win.drop_t, st.get("arc_drop", (0, 1.0))[1])
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setOpacity(1.0)
    if light:
        def off(depth):
            return 0.0, 0.0
        if "flat" in lay:
            p.drawPixmap(0, 0, lay["flat"])
        else:
            p.fillRect(QRectF(0, 0, w, h), _c(lt.shade(accent)))
        _skies(st, p, st["phase"], w, h, light, sc, off)
        _put(p, lay, "windows", w, h, off, 0, sc["windows"] * win_k, top=0.66)
    else:
        dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop)
        side = max(w, h)

        def off(depth):
            return dx * depth * side, dy * depth * side
        p.fillRect(QRectF(0, 0, w, h), _c(lt.shade(accent)))
        _put(p, lay, "far", w, h, off, 0.25, 1.0, min(zoom, 1.04))
        _put(p, lay, "hills", w, h, off, 0.45, top=0.6)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        _skies(st, p, st["phase"], w, h, light, sc, off)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        _put(p, lay, "village", w, h, off, 0.6, top=0.66)
        _put(p, lay, "windows", w, h, off, 0.6, sc["windows"] * win_k, top=0.66)
    _glow_river(st, p, w, h, river if not light else 0.6 * river, accent, dpr)
    p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # farolillos pequeños: el suavizado no se nota y cuesta
    _swarm(win, st, p, now, w, h, light, sc["flame"])
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if not light:
        _near(st, p, pos, w, h, a.lift, off)
    _put(p, lay, "amber", w, h, lambda d: (0.0, 0.0), 0, max(sc["warm"], amber))
    shade_k = max(dim, sc["dark"])
    if shade_k > 0.005:
        p.fillRect(QRectF(0, 0, w, h), _c(BLACK, 255 * shade_k))
    message = color.legible(accent, NIGHT)
    if vistas.status(win, p, message):
        return
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=message)
    times, ends = _line_ends(win, st)
    old_i, new_i = arc.pair(times, ends, pos)
    seek = arc.seek_fade(st, pos)
    if seek < 1:
        old_i = -1
    if not light:
        _put(p, lay, "veil", w, h, lambda d: (0.0, 0.0), 0, sc["veil"], top=lt.TEXT_Y - 0.23, bottom=lt.TEXT_Y + 0.23)
    if old_i >= 0:  # cruce: la vieja sube 0,4 em mientras se funde; la nueva entra en ola desde abajo
        old_a, new_a = arc.crossfade(pos, ends[old_i], times[new_i])
        t0 = arc.cross_start(ends[old_i], times[new_i])
    else:
        old_a, new_a, t0 = 0.0, 1.0, times[new_i] if new_i >= 0 else pos
    if new_i == len(times) - 1 and new_i >= 0:  # última línea: se queda y se funde despacio
        new_a *= 1 - lt.smooth((pos - ends[new_i] - 1.0) / 1.8)
    s = vistas.solo(win, now)
    if s:  # los farolillos con el título cuelgan debajo del grande
        _big_lantern(p, s, w, h, avail, light)
        p.save()
        k = 1 - s.level * (1 - min(1.0, avail / (1.1 * h)))  # en vertical, además encoge
        p.translate(avail / 2, (lt.TEXT_Y + s.level * (0.58 - lt.TEXT_Y)) * h)
        p.scale(k, k)
        p.translate(-avail / 2, -lt.TEXT_Y * h)
    if old_i >= 0 and old_a > 0.004:
        O = _line(win, st, old_i, w, h, tints)
        up = lt.drift(pos - O["start"]) * h + lt.exit_rise(old_a) * O["px"]
        _draw_line(win, st, p, now, pos, O, -up, old_a, h, light, dpr, None, True)
    if new_i >= 0:
        L = _line(win, st, new_i, w, h, tints)
        if L["words"]:
            _draw_line(win, st, p, now, pos, L, -lt.drift(pos - L["start"]) * h, new_a * seek, h, light, dpr,
                       pos - t0, False)
    if s:
        p.restore()
    _prewarm(win, st, pos, max(idx, new_i), w, h, tints, dpr)
    p.setOpacity(1.0)

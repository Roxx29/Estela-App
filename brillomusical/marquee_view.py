"""Marquesina (pintura): telón y cartel horneados, marco que corre y letras-canal llenas de bombillas.

Cada palabra se compone una vez en tres estados (apagada, cantada, encendida); por fotograma solo se pegan.
Momento firma (drop): el marco se apaga, la persecución acelera hasta 40 pasos/s y se enciende todo el cartel;
en la cola el telón se abre un poco y los dos cañones barren la sala.
"""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient, QTransform)

from . import arc, color, effects, kinetic, lyrics, marquee, vinyl, vistas

WHITE = (255, 255, 255)
WARM = (255, 232, 170)
NIGHT = (10, 6, 10)
AMBER = (255, 197, 107)  # cantada
FILAMENT = (255, 150, 40)
SIZE, SIZE_MIN = 0.2, 0.065  # cuerpo de letra (·alto)
BAKES = 3  # palabras horneadas por fotograma como mucho (salvo las que hay que pintar ya)
WORDS_MAX = 48  # palabras en caché (3 imágenes cada una)


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _bulb(r, rgb, dpr, halo=0.0, lit=True):
    """Sprite de una bombilla de radio r: casquillo, vidrio con reflejo y, encendida en Alta, halo."""
    R = r * (2.3 if halo else 1.25)
    pm, q = _pixmap(2 * R, 2 * R, dpr)
    c = QPointF(R, R)
    if halo:
        g = QRadialGradient(c, R)
        g.setColorAt(0.3, QColor(*color.mix(rgb, FILAMENT, 0.35), round(255 * halo)))
        g.setColorAt(1, QColor(*rgb, 0))
        q.setBrush(g)
        q.drawEllipse(c, R, R)
    q.setBrush(QColor(0, 0, 0, 120))  # casquillo: aro oscuro que separa la bombilla del fondo
    q.drawEllipse(c, 1.18 * r, 1.18 * r)
    g = QRadialGradient(R - 0.25 * r, R - 0.3 * r, 1.3 * r)
    g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.95 if lit else 0.3)))
    g.setColorAt(0.55, QColor(*rgb))
    g.setColorAt(1, QColor(*color.mix(rgb, NIGHT, 0.2 if lit else 0.45)))
    q.setBrush(g)
    q.drawEllipse(c, r, r)
    q.setBrush(QColor(255, 255, 255, 200 if lit else 70))  # chispa especular
    q.drawEllipse(QPointF(R - 0.38 * r, R - 0.42 * r), 0.22 * r, 0.16 * r)
    q.end()
    return pm


def _layout(w, h, avail):
    """Rectángulo del cartel: deja sitio arriba para el copete y abajo para los controles."""
    mx = 0.055 * avail
    return QRectF(mx, 0.14 * h, avail - 2 * mx, 0.68 * h)


# --- fondo ---

def _curtain(w, h, m, c1, dpr):
    """Telón rojo de teatro (el acento lo tiñe ≤ 20 %) con caída, pliegues y bambalina festoneada."""
    red = color.mix(marquee.THEATER, c1, 0.2)
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), QColor(*NIGHT))
    n = max(6, round(w / (0.14 * h)))
    sw = w / n
    for i in range(-1, n + 1):  # paños con pliegue: luz en la cresta, sombra profunda en el valle
        base = color.mix(NIGHT, red, 0.78 if i % 2 else 0.5)
        g = QLinearGradient(i * sw, 0, (i + 1) * sw, 0)
        g.setColorAt(0, QColor(*color.mix(base, NIGHT, 0.7)))
        g.setColorAt(0.38, QColor(*color.mix(base, WARM, 0.08)))
        g.setColorAt(0.5, QColor(*base))
        g.setColorAt(1, QColor(*color.mix(base, NIGHT, 0.75)))
        q.fillRect(QRectF(i * sw, 0, sw + 1, h), g)
    shade = QLinearGradient(0, 0, 0, h)
    for at, a in ((0, 110), (0.3, 0), (0.62, 40), (1, 220)):
        shade.setColorAt(at, QColor(*NIGHT, a))
    q.fillRect(QRectF(-m, -m, w + 2 * m, h + 2 * m), shade)
    v = 0.065 * h
    pen = QPen(QColor(*color.mix(WARM, (255, 196, 92), 0.5), 190), max(1.0, 0.004 * h))
    for i in range(-1, n + 1):  # bambalina festoneada con ribete dorado
        path = QPainterPath(QPointF(i * sw, 0))
        path.lineTo(i * sw, v * 0.6)
        path.quadTo((i + 0.5) * sw, v * 1.55, (i + 1) * sw, v * 0.6)
        path.lineTo((i + 1) * sw, 0)
        g = QLinearGradient(0, 0, 0, v * 1.4)
        g.setColorAt(0, QColor(*color.mix(NIGHT, red, 0.45)))
        g.setColorAt(1, QColor(*color.mix(NIGHT, red, 0.85 if i % 2 else 0.7)))
        q.setPen(pen)
        q.setBrush(g)
        q.drawPath(path)
    q.end()
    return pm


def _scene(w, h, avail, c1, light, dpr):
    """Capas: estrellas (al abrirse el telón), telón con margen para la cámara, candilejas del estribillo,
    cartel fijo (va con la letra), público delante, cañón de seguimiento; y el marco de bombillas."""
    m = 0 if light else math.ceil(0.024 * max(w, h))
    back, q = _pixmap(w, h, dpr)  # detrás del telón: noche con estrellas
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*color.mix(NIGHT, c1, 0.14)))
    g.setColorAt(1, QColor(*NIGHT))
    q.fillRect(QRectF(0, 0, w, h), g)
    rnd = random.Random(4)
    for _ in range(160):
        q.setBrush(QColor(255, 240, 210, rnd.randint(50, 220)))
        r = rnd.choice((0.7, 0.7, 1.0, 1.6))
        q.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(0, 0.8 * h)), r, r)
    q.end()
    curtain = _curtain(w, h, m, c1, dpr)

    pm, q = _pixmap(w, h, dpr)  # cartel: fijo, como la letra
    board = _layout(w, h, avail)
    cx, gold = board.center().x(), color.mix((255, 196, 92), c1, 0.12)
    if not light:  # resplandor cálido del cartel sobre el telón
        g = QRadialGradient(cx, board.center().y(), 0.68 * board.width())
        g.setColorAt(0.4, QColor(*color.mix(WARM, c1, 0.2), 90))
        g.setColorAt(1, QColor(*WARM, 0))
        q.fillRect(QRectF(0, 0, w, h), g)
    q.setBrush(QColor(0, 0, 0, 120))
    q.drawRoundedRect(board.translated(0, 0.02 * h), 0.04 * h, 0.04 * h)

    crest = QPointF(cx, board.top())  # copete: medio sol con rayos
    r = 0.125 * h
    half = QRectF(cx - r, crest.y() - r * 0.95, 2 * r, 1.9 * r)
    q.setPen(QPen(QColor(*gold), 0.008 * h))
    q.setBrush(QColor(*color.mix(NIGHT, c1, 0.5)))
    q.drawPie(half, 0, 180 * 16)
    q.setPen(Qt.NoPen)
    for i in range(9):
        if i % 2 == 0:
            q.setBrush(QColor(*color.mix(c1, gold, 0.45), 150))
            q.drawPie(half.adjusted(7, 7, -7, -7), i * 20 * 16, 20 * 16)

    g = QLinearGradient(0, board.top(), 0, board.bottom())  # moldura dorada con brillo arriba
    g.setColorAt(0, QColor(*color.mix(gold, WHITE, 0.3)))
    g.setColorAt(0.08, QColor(*gold))
    g.setColorAt(0.5, QColor(*color.mix(gold, NIGHT, 0.5)))
    g.setColorAt(0.92, QColor(*color.mix(gold, NIGHT, 0.25)))
    g.setColorAt(1, QColor(*color.mix(gold, WHITE, 0.15)))
    q.setBrush(g)
    q.drawRoundedRect(board, 0.04 * h, 0.04 * h)
    band = 0.052 * h
    q.setBrush(QColor(*color.mix(NIGHT, c1, 0.42)))  # carril de las bombillas: el acento vive en el marco
    q.drawRoundedRect(board.adjusted(5, 5, -5, -5), 0.035 * h, 0.035 * h)
    face = board.adjusted(band, band, -band, -band)
    q.setPen(QPen(QColor(*gold), max(2.0, 0.006 * h)))
    g = QRadialGradient(face.center(), face.width() * 0.6)
    g.setColorAt(0, QColor(*color.mix(NIGHT, c1, 0.14)))
    g.setColorAt(1, QColor(*NIGHT))
    q.setBrush(g)
    q.drawRoundedRect(face, 0.02 * h, 0.02 * h)
    q.setPen(Qt.NoPen)
    sheen = QLinearGradient(face.topLeft(), face.bottomRight())  # reflejo diagonal del cristal del cartel
    sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
    sheen.setColorAt(0.18, QColor(255, 255, 255, 14))
    sheen.setColorAt(0.26, QColor(255, 255, 255, 0))
    q.setBrush(sheen)
    q.drawRoundedRect(face, 0.02 * h, 0.02 * h)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(QColor(*gold, 90), 1.2))
    q.drawRoundedRect(face.adjusted(9, 9, -9, -9), 0.012 * h, 0.012 * h)
    q.setPen(Qt.NoPen)
    for sx in (face.left() + 0.03 * h, face.right() - 0.03 * h):  # tornillos de las esquinas
        for sy in (face.top() + 0.03 * h, face.bottom() - 0.03 * h):
            q.setBrush(QColor(*color.mix(gold, NIGHT, 0.2)))
            q.drawEllipse(QPointF(sx, sy), 0.006 * h, 0.006 * h)

    star = QPainterPath()  # estrella del copete
    sc = QPointF(cx, board.top() - 0.052 * h)
    for k in range(10):
        rr = 0.043 * h * (1 if k % 2 == 0 else 0.45)
        pt = QPointF(sc.x() + rr * math.sin(k * math.pi / 5), sc.y() - rr * math.cos(k * math.pi / 5))
        star.lineTo(pt) if k else star.moveTo(pt)
    star.closeSubpath()
    q.setBrush(QColor(*color.mix(WARM, gold, 0.3)))
    q.drawPath(star)

    br = 0.0115 * h
    rail = board.adjusted(band / 2 + 1, band / 2 + 1, -band / 2 - 1, -band / 2 - 1)
    frame = marquee.frame_points(rail.x(), rail.y(), rail.width(), rail.height(), br * (4.6 if light else 3.3))
    off = _bulb(br, color.mix(NIGHT, gold, 0.42), dpr, lit=False)
    on = _bulb(br, WARM, dpr, 0.0 if light else 0.5)
    on2 = _bulb(br, color.mix(c1, WHITE, 0.3), dpr, 0.0 if light else 0.5)  # luz del acento (estribillo)
    for x, y, _ in frame:
        vistas.blit(q, off, x, y)
    for k in range(9):  # bombillas quietas del copete
        a = math.pi * (k + 0.5) / 9
        vistas.blit(q, on, cx + 0.95 * r * math.cos(a), crest.y() - 0.9 * r * math.sin(a), 0.75)
    q.end()

    seats, q = _pixmap(w + 2 * m, 0.16 * h + m, dpr)  # butacas y cabezas del público, en silueta
    q.translate(m, 0)
    r2 = random.Random(6)
    people = QPainterPath()
    for row, (y, sz) in enumerate(((0.07, 0.020), (0.115, 0.026))):
        x = -m - r2.uniform(0, 0.05) * h
        while x < w + m:
            u = sz * h
            people.addRoundedRect(QRectF(x - 1.6 * u, y * h, 3.2 * u, 0.2 * h), 0.8 * u, 0.8 * u)
            if r2.random() < 0.45:  # alguien sentado
                people.addEllipse(QPointF(x, y * h - 0.7 * u), 0.85 * u, u)
            x += 3.6 * u
    people.setFillRule(Qt.WindingFill)  # las figuras se solapan: unión, sin huecos
    people = people.simplified()
    q.fillPath(people.translated(0, -0.003 * h), QColor(*color.mix(NIGHT, WARM, 0.4), 150))  # contraluz
    q.fillPath(people, QColor(3, 1, 3))
    q.end()
    S = {"back": back, "curtain": curtain, "board": pm, "frame": frame, "on": on, "on2": on2, "m": m,
         "seats": seats}
    if light:
        return S
    foot, q = _pixmap(w, 0.2 * h, dpr)  # candilejas: luz cálida que sube desde el proscenio (estribillo)
    g = QLinearGradient(0, 0.2 * h, 0, 0)
    g.setColorAt(0, QColor(*FILAMENT, 120))
    g.setColorAt(0.35, QColor(*WARM, 40))
    g.setColorAt(1, QColor(*WARM, 0))
    q.fillRect(QRectF(0, 0, w, 0.2 * h), g)
    q.end()
    spot, q = _pixmap(0.36 * h, 0.36 * h, dpr)  # cañón de seguimiento (blanco cálido, se suma)
    sg = QRadialGradient(0.18 * h, 0.18 * h, 0.18 * h)
    sg.setColorAt(0, QColor(*WARM, 150))
    sg.setColorAt(0.6, QColor(*WARM, 60))
    sg.setColorAt(1, QColor(*WARM, 0))
    q.setBrush(sg)
    q.drawEllipse(QRectF(0, 0, 0.36 * h, 0.36 * h))
    q.end()
    S.update(spot=spot, foot=foot)
    return S


def _frame(p, S, phase, drop, chorus, outro, beat):
    """Marco: persecución cálida; en el estribillo otra luz del acento corre al revés; el golpe hace una ola leve."""
    half = S["on"].width() / S["on"].devicePixelRatio() / 2
    for i, (x, y, d) in enumerate(S["frame"]):
        if outro and marquee.burnt(i, outro):
            continue
        a_ = max(marquee.chase(i, phase, drop), 0.3 * marquee.wave(d, beat))
        b_ = chorus * marquee.counter(i, phase) if chorus > 0.02 and not 0 <= drop < marquee.GATHER else 0.0
        if b_ > a_:
            p.setOpacity(b_)
            p.drawPixmap(QPointF(x - half, y - half), S["on2"])
        elif a_ > 0.02:
            p.setOpacity(min(1.0, a_))
            p.drawPixmap(QPointF(x - half, y - half), S["on"])
    p.setOpacity(1.0)


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Black)
        f.setLetterSpacing(QFont.PercentageSpacing, 108)
        st[key] = f
    return f


def _pads(px):
    """(margen horizontal, margen vertical) del pixmap de palabra: el vertical deja sitio a las tildes."""
    return round(px * 0.14) + 2, max(6, math.ceil(0.22 * px))


def _tile(st, P, rgb, dpr, lit):
    """Tesela de P×P píxeles de dispositivo con una bombilla centrada (casquillo, vidrio y chispa), en caché."""
    cache = st.setdefault("tiles", {})
    key = (P, rgb, dpr, lit)
    pm = cache.get(key)
    if pm is None:
        if len(cache) > 24:
            cache.pop(next(iter(cache)))
        pitch = P / dpr
        pm, q = _pixmap(pitch, pitch, dpr)
        c, r = QPointF(pitch / 2, pitch / 2), 0.47 * pitch
        q.setBrush(QColor(0, 0, 0, 120))
        q.drawEllipse(c, 0.5 * pitch, 0.5 * pitch)
        g = QRadialGradient(c.x() - 0.25 * r, c.y() - 0.3 * r, 1.3 * r)
        g.setColorAt(0, QColor(*color.mix(rgb, WHITE, 0.95 if lit else 0.3)))
        g.setColorAt(0.55, QColor(*rgb))
        g.setColorAt(1, QColor(*color.mix(rgb, NIGHT, 0.2 if lit else 0.45)))
        q.setBrush(g)
        q.drawEllipse(c, r, r)
        q.setBrush(QColor(255, 255, 255, 200 if lit else 70))
        q.drawEllipse(QPointF(c.x() - 0.38 * r, c.y() - 0.42 * r), 0.22 * r, 0.16 * r)
        q.end()
        cache[key] = pm
    return pm


def _cells(pts, pitch, y0, ww, hh):
    """Máscara de celdas (una por bombilla): QImage diminuta que, escalada sin suavizar, recorta el mosaico."""
    cols, rows = math.ceil(ww / pitch) + 1, math.ceil(hh / pitch) + 2
    stride = (cols + 3) // 4 * 4
    buf = bytearray(stride * rows)
    for x, y in pts:
        buf[round((y - y0) / pitch + 1) * stride + int(x / pitch)] = 255
    img = QImage(bytes(buf), cols, rows, stride, QImage.Format_Alpha8).copy()
    return img, QRectF(0, y0 - 1.5 * pitch, cols * pitch, rows * pitch)


def _geometry(st, text, px, light, dpr):
    """Trazado, rejilla de bombillas y máscara de celdas de una palabra (primer paso del horneado)."""
    font = _font(st, px)
    fm = QFontMetricsF(font)
    P = max(4, round(max(3.6, px * (0.085 if light else 0.062)) * dpr))  # paso entero en píxeles de dispositivo
    pitch = P / dpr
    padx, pady = _pads(px)
    ww, hh = fm.horizontalAdvance(text) + 2 * padx, fm.height() + 2 * pady
    path = QPainterPath()
    path.addText(QPointF(padx, pady + fm.ascent()), font, text)
    mask = QImage(max(1, round(ww)), max(1, round(hh)), QImage.Format_Alpha8)
    mask.fill(0)
    q = QPainter(mask)
    q.setRenderHint(QPainter.Antialiasing)
    q.fillPath(path, QColor(0, 0, 0))
    q.end()
    pts = marquee.sample(bytes(mask.constBits()), mask.bytesPerLine(), mask.width(), mask.height(), pitch,
                         pady + fm.ascent())
    y0 = (pady + fm.ascent() - pitch / 2) % pitch  # primera fila de la rejilla (la de sample)
    cells, cell_rect = _cells(pts, pitch, y0, ww, hh)
    return {"path": path, "P": P, "pitch": pitch, "y0": y0, "ww": ww, "hh": hh, "cells": cells, "rect": cell_rect}


def _state(st, g, k, px, tint, c1, light, dpr):
    """Imagen del estado k (0 apagada, 1 cantada, 2 encendida) a partir de la geometría."""
    rim = max(1.2, px * 0.022)
    body, edge, glass, halo, lit, ba = (  # (cuerpo, filo, bombilla, halo, encendida, opacidad de las bombillas)
        # pendiente: letra rellena al 45 % y bombillas apagadas tenues encima, para que se lea
        (color.mix(NIGHT, tint, 0.45), color.mix(NIGHT, tint, 0.72), color.mix(NIGHT, tint, 0.62), 0.0, False, 0.45),
        (color.mix(NIGHT, AMBER, 0.34), color.mix(NIGHT, AMBER, 0.9), AMBER, 0.0, True, 1.0),
        (color.mix(NIGHT, FILAMENT, 0.5), color.mix(tint, WHITE, 0.6), color.mix(tint, WHITE, 0.6),
         0.0 if light else 0.42, True, 1.0))[k]
    path, ww, hh, pitch = g["path"], g["ww"], g["hh"], g["pitch"]
    pm, q = _pixmap(ww, hh, dpr)
    if halo:  # aura cálida alrededor de la palabra que suena
        q.strokePath(path, QPen(QColor(*color.mix(FILAMENT, c1, 0.2), 95), px * 0.13, Qt.SolidLine, Qt.RoundCap,
                                Qt.RoundJoin))
    q.strokePath(path, QPen(QColor(*edge), 2 * rim, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.fillPath(path, QColor(*body))
    layer, lq = _pixmap(ww, hh, dpr)  # bombillas: mosaico de teselas recortado a las celdas que caen en la letra
    brush = QBrush(_tile(st, g["P"], glass, dpr, lit))
    brush.setTransform(QTransform.fromTranslate(0, g["y0"] - 0.5 * pitch))
    lq.fillRect(QRectF(0, 0, ww, hh), brush)
    lq.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    lq.drawImage(g["rect"], g["cells"])
    lq.end()
    q.setOpacity(ba)
    q.drawPixmap(0, 0, layer)
    q.end()
    return pm


def word_pm(st, text, px, tint, c1, light, dpr, force=True):
    """(apagada, cantada, encendida) de una palabra, en caché con tope.

    Sin force se hornea por pasos (geometría y un estado por paso, como mucho BAKES pasos y ~6 ms por fotograma) y
    devuelve None hasta tenerla entera."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), tint, c1, light, dpr)
    out = cache.get(key)
    if isinstance(out, tuple):
        return out
    work = st.setdefault("work", {})
    job = work.get(key) or [None]
    while len(job) < 4:
        n = st.get("baked", 0)
        if not force and n and (n >= BAKES or time.perf_counter() - st.get("t_frame", 0) > 0.006):
            if len(work) > 8:
                work.pop(next(iter(work)))
            work[key] = job
            return None  # presupuesto del fotograma agotado: sigue en el siguiente
        st["baked"] = n + 1
        if job[0] is None:
            job[0] = _geometry(st, text, px, light, dpr)
        else:
            job.append(_state(st, job[0], len(job) - 1, px, tint, c1, light, dpr))
    work.pop(key, None)
    while len(cache) >= WORDS_MAX:  # en 4K ~1 MB por imagen: fuera la más antigua, nunca todas
        cache.pop(next(iter(cache)))
    out = cache[key] = tuple(job[1:])
    return out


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


def _line(win, st, idx, w, h, c1, c2, light, dpr):
    """Composición de la línea idx, una vez: sitios y tiempos (las imágenes se hornean aparte, con presupuesto)."""
    key = ("line", idx, w, h, win.reserved, c1, light, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) >= 4:  # vieja, actual y siguiente caben; fuera la más antigua
        del st[old[0]]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = color.mix(WARM, c2, 0.5) if agent == "v2" else color.mix(WARM, c1, 0.25) if agent == "v1000" else WARM
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = lyrics.word_times(win.lines, idx)
    _, ends = _ends(win, st)
    end = ends[idx]
    avail = w - win.reserved
    board = _layout(w, h, avail)
    room = board.width() - 0.19 * h
    px = SIZE * h
    scale = [0.72 if b else 1.0 for b in bgs]
    while True:  # 1 o 2 filas partidas cerca del 55 %; si no caben, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        slots = [x * marquee.POP for x in widths]  # el hueco ya incluye el crecimiento de la que suena
        space = 0.3 * px
        lh = 1.08 * px
        rows = vinyl.split_rows(slots, space, room)
        if rows and len(rows) * lh <= board.height() - 0.16 * h:
            break
        if px <= SIZE_MIN * h:
            widest = max(slots, default=0)
            fit = min(1.0, room / widest) if widest else 1.0  # una palabra enorme se encoge, no se sale
            widths, slots, scale = [x * fit for x in widths], [x * fit for x in slots], [s * fit for s in scale]
            rows = kinetic.wrap(slots, space, room)[:3]
            break
        px = max(SIZE_MIN * h, px * 0.92)
    padx, pady = _pads(px)
    hh = fm.height() + 2 * pady
    boxes = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(slots[i] for i in row) - space * (len(row) - 1)) / 2
        cy = board.center().y() + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            pw, ph = widths[i] + 2 * padx * scale[i], hh * scale[i]
            boxes[i] = QRectF(x + slots[i] / 2 - pw / 2, cy - ph / 2, pw, ph)
            x += slots[i] + space
    wends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"words": words, "boxes": boxes, "times": times, "ends": wends, "px": px, "tint": tint,
                     "n": len(words)}
    return out


def _prebake(st, L, c1, light, dpr):
    for text in L["words"]:
        if word_pm(st, text, L["px"], L["tint"], c1, light, dpr, force=False) is None:
            return


def _part(p, pm, rect, x0, x1, alpha):
    """La franja x0..x1 (0..1) de una imagen, en su sitio."""
    if x1 <= x0 or alpha <= 0.01:
        return
    p.setOpacity(min(1.0, alpha))
    p.drawPixmap(QRectF(rect.x() + x0 * rect.width(), rect.y(), (x1 - x0) * rect.width(), rect.height()), pm,
                 QRectF(x0 * pm.width(), 0, (x1 - x0) * pm.width(), pm.height()))


def _words(p, st, L, pos, alpha, age_in, lift, sweep, full, c1, light, dpr):
    """Pinta una línea. age_in: edad de la entrada (None = ya entró); full: todo encendido del drop."""
    n = L["n"]
    for i, box in enumerate(L["boxes"]):
        if box is None or i >= len(L["times"]):
            continue
        a_w = alpha * (marquee.entry(age_in, i, n) if age_in is not None else 1.0)
        if a_w <= 0.01:
            continue
        pms = word_pm(st, L["words"][i], L["px"], L["tint"], c1, light, dpr, force=a_w > 0.3)  # legible: ya
        if pms is None:  # aún sin hornear (salto o primera vez): aparece uno o dos fotogramas después, en su fundido
            continue
        off, sung, lit = pms
        rect = box.translated(0, -lift) if lift else box
        tw = pos - L["times"][i]
        dur = L["ends"][i] - L["times"][i]
        frac, a, done = marquee.ignite(tw, dur, len(L["words"][i]))
        if not light:  # crece desde su centro dentro del hueco reservado (no se come el espacio)
            s = marquee.pop(tw, dur) - 1
            if abs(s) > 0.001:
                rect = rect.adjusted(-s * rect.width() / 2, -s * rect.height() / 2, s * rect.width() / 2,
                                     s * rect.height() / 2)
        if done:
            _part(p, sung, rect, 0, 1, 0.9 * a_w)
            _part(p, lit, rect, 0, 1, a * a_w)
        else:
            _part(p, off, rect, frac, 1, a_w)
            _part(p, lit, rect, 0, frac, a_w)
            if frac == 0:
                _part(p, lit, rect, 0, 1, 0.35 * marquee.warm(tw) * a_w)  # el filamento se calienta
        if full > 0.01:
            _part(p, lit, rect, 0, 1, 0.9 * full * a_w)
        if sweep and done and a < 0.6:
            cx, half, age = sweep
            _part(p, lit, rect, 0, 1, 0.3 * marquee.wave(abs(rect.center().x() - cx) / half, age) * a_w)


def _stage(win, p, S, now, pos, w, h, a, light):
    """Telón (se abre en el estribillo y en la cola del drop), candilejas, focos, apagón, cartel, marco, público."""
    m = S["m"]
    drop = now - win.drop_t
    dx, dy, zoom = arc.camera(pos, a.lift, a.beat, a.drop) if not light else (0.0, 0.0, 1.0)
    side = max(w, h)
    opening = marquee.curtain_gap(a.chorus, drop) * w
    if opening > 0.5:
        p.drawPixmap(0, 0, S["back"])
    cur = S["curtain"]
    dpr = cur.devicePixelRatio()
    cw, ch = cur.width() / dpr, cur.height() / dpr
    p.save()
    if not light:
        p.translate(w / 2, h / 2)
        p.scale(min(1.04, zoom), min(1.04, zoom))
        p.translate(-w / 2, -h / 2)
    x0, y0 = -m + 0.3 * dx * side, -m + 0.3 * dy * side
    if opening > 0.5:  # dos mitades que se apartan
        p.drawPixmap(QRectF(x0 - opening, y0, cw / 2, ch), cur, QRectF(0, 0, cur.width() / 2, cur.height()))
        p.drawPixmap(QRectF(x0 + cw / 2 + opening, y0, cw / 2, ch), cur,
                     QRectF(cur.width() / 2, 0, cur.width() / 2, cur.height()))
    else:
        p.drawPixmap(QPointF(x0, y0), cur)
    p.restore()
    dark = 0.4 * (1 - a.lift) + 0.35 * a.outro  # estrofa en penumbra; el final apaga la sala
    if dark > 0.01:
        p.fillRect(QRectF(0, 0, w, h), QColor(*NIGHT, round(255 * min(0.6, dark))))
    if not light and a.chorus > 0.02:  # candilejas del estribillo
        foot = S["foot"]
        p.setOpacity(a.chorus * (1 - a.outro))
        p.drawPixmap(QPointF(0, h - foot.height() / foot.devicePixelRatio()), foot)
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, S["board"])
    if not light:  # los focos caen sobre el cartel; la letra va encima y sigue nítida
        avail = w - win.reserved
        spot = S["spot"]  # dos cañones de seguimiento; en la cola del drop barren la sala
        sw = spot.width() / dpr
        sweep = 0.0
        if marquee.IMPACT <= drop < marquee.DROP:
            sweep = 2 * math.pi * effects.out_cubic((drop - marquee.IMPACT) / (marquee.DROP - marquee.IMPACT))
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for k in range(2):
            fade = 1 - (0.7 if k == 0 else 1.0) * a.outro  # en el final queda un solo foco
            if fade <= 0.02:
                continue
            ph = 2 * math.pi * pos / 6 + k * math.pi + sweep * (1 if k else -1)
            x = avail * (0.5 + 0.4 * math.sin(ph))
            y = h * (0.42 + 0.22 * math.cos(1.3 * ph + k))
            size = 1.0 + 0.4 * a.drop
            op = min(0.7, (0.15 + 0.35 * a.lift + 0.25 * a.drop) * fade)
            src = QPointF(avail * (0.08 if k == 0 else 0.92), -0.02 * h)  # haz desde la cabina, por la neblina
            beam = QPainterPath(src)
            r_ = 0.12 * h * size
            beam.lineTo(x - r_, y)
            beam.lineTo(x + r_, y)
            beam.closeSubpath()
            g = QLinearGradient(src, QPointF(x, y))
            g.setColorAt(0, QColor(*WARM, 0))
            g.setColorAt(1, QColor(*WARM, round(40 * op)))
            p.setOpacity(1.0)
            p.fillPath(beam, g)
            p.setOpacity(op)
            p.drawPixmap(QRectF(x - sw * size / 2, y - sw * size / 2, sw * size, sw * size), spot, QRectF(spot.rect()))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if 0 <= drop < marquee.GATHER:  # recogida: la sala baja la luz antes de que se encienda todo
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, 110))
    p.setOpacity(1.0)
    seats = S["seats"]
    p.drawPixmap(QPointF(-m + dx * side, h - seats.height() / seats.devicePixelRatio() + m + dy * side), seats)


def _solo(p, s, S, h, avail, light):
    """Sin letra: póster de teatro en el cartel; su marco de bombillas se llena de abajo arriba con la energía."""
    side = min(0.22 * h, 0.30 * avail)
    pm = s.cover(round(side))
    side *= 1 + 0.02 * s.beat
    cx, cy = avail / 2, 0.31 * h
    r = QRectF(cx - side / 2, cy - side / 2, side, side)
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.fillRect(r.adjusted(-0.012 * h, -0.012 * h, 0.012 * h, 0.012 * h), QColor(*WARM))
    p.drawPixmap(r, pm, QRectF(pm.rect()))
    on = S["on"]
    size = 0.028 * h
    ring = r.adjusted(-0.028 * h, -0.028 * h, 0.028 * h, 0.028 * h)
    per = 6 if light else 11
    pts = []
    for k in range(per):
        f = k / per
        pts += [(ring.left() + f * ring.width(), ring.top()), (ring.right(), ring.top() + f * ring.height()),
                (ring.right() - f * ring.width(), ring.bottom()), (ring.left(), ring.bottom() - f * ring.height())]
    fill = 0.12 + 0.88 * min(1.0, s.energy + 0.25 * s.beat)
    for x, y in pts:
        d = (ring.bottom() - y) / ring.height()
        p.setOpacity(s.level * (1.0 if d <= fill else 0.22))
        half = size * (1.0 if d <= fill else 0.62)
        p.drawPixmap(QRectF(x - half, y - half, 2 * half, 2 * half), on, QRectF(on.rect()))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "marquee")
    st["baked"], st["t_frame"] = 0, time.perf_counter()
    light = win.quality.light
    c1, c2 = marquee.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, avail, c1, light, dpr)
    pos = win.position() if win.snap else 0.0
    a = arc.read(win, st, now, pos)
    drop = now - win.drop_t
    dpos = pos - st.get("ppos", pos)  # fase acumulada de la persecución: velocidad por energía, drop y golpe
    st["ppos"] = pos
    if 0 < dpos < 0.1:
        st["phase"] = st.get("phase", 0.0) + dpos * marquee.rate(a.lift, drop) * (1 - 0.7 * a.outro)
    if st.get("beat_seen") != win.beat_t:
        if "beat_seen" in st:
            st["phase"] = st.get("phase", 0.0) + 1  # golpe: un paso de la persecución (canal fuerte)
        st["beat_seen"] = win.beat_t
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    S = st["scene"]
    _stage(win, p, S, now, pos, w, h, a, light)
    _frame(p, S, st.get("phase", 0.0), drop, a.chorus, a.outro, now - win.beat_t)
    message = color.legible(color.mix(c1, WARM, 0.6), NIGHT)
    if vistas.status(win, p, message):
        return
    times, ends = _ends(win, st)
    old, new, a_old, a_new, t_in = marquee.lines_at(times, ends, pos)
    if new < 0:
        return win._message(p, "♪", rgb=message)
    fade = arc.seek_fade(st, pos)
    if fade < 1:  # salto: sin línea vieja y la actual con un fundido de 0,12 s
        a_old, a_new = 0.0, a_new * fade
    full = marquee.allon(drop)
    s = vistas.solo(win, now)
    if s:  # póster arriba; el rótulo baja y se achica para caber debajo
        _solo(p, s, S, h, avail, light)
        k = 1 - 0.22 * s.level
        mid = _layout(w, h, avail).center().y()
        p.save()
        p.translate(avail / 2, mid + (0.625 * h - mid) * s.level)
        p.scale(k, k)
        p.translate(-avail / 2, -mid)
        p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if old >= 0 and a_old > 0.004 and lyrics.words(win.lines[old][1]):  # la vieja sube un poco y se apaga
        L = _line(win, st, old, w, h, c1, c2, light, dpr)
        _words(p, st, L, pos, a_old, None, 0.3 * L["px"] * effects.out_quint(1 - a_old), None, full, c1, light,
               dpr)
    if lyrics.words(win.lines[new][1]):
        L = _line(win, st, new, w, h, c1, c2, light, dpr)
        sweep = None if light else (avail / 2, avail / 2, now - win.beat_t)
        _words(p, st, L, pos, a_new, pos - t_in, 0, sweep, full, c1, light, dpr)
    if s:
        p.restore()
    nxt = new + 1  # prehornear la siguiente línea con letra (saltando huecos instrumentales)
    while nxt < len(times) and not lyrics.words(win.lines[nxt][1]) and times[nxt] < pos + 1.0:
        nxt += 1
    if nxt < len(times) and pos > times[nxt] - 1.0 and lyrics.words(win.lines[nxt][1]):
        _prebake(st, _line(win, st, nxt, w, h, c1, c2, light, dpr), c1, light, dpr)
    p.setOpacity(1.0)

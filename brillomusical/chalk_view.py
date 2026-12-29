"""Pizarra (pintura): escena por capas con la letra escrita en tiza.

Capas (paralaje con arc.camera): pizarra con marcas de borrado y garabatos ×0,28 → marco, repisa, tizas y
borrador ×0,5 → letra (quieta) → motas de tiza de primer plano ×1,3. Plano: sin resplandor.
Horneado: pizarra, marco, palabras (≤ 3 por fotograma, la línea siguiente se prepara antes), tiza y borrador.
Por fotograma: imágenes, unas pocas polilíneas con pincel de tiza (garabatos, subrayado, óvalo) y motas.
Momento firma (drop): «Círculo de tiza», la tiza se separa, rodea la palabra con un óvalo a mano y suelta polvo.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPen, QPixmap, QPolygonF, QRadialGradient)

from . import arc, chalk, color, lyrics, vistas
from .effects import clamp, jit, out_quint, smooth, stagger

FONTS = ("Segoe Print", "Ink Free", "Comic Sans MS")
WOOD = (112, 76, 46)
BAKES = 3  # palabras horneadas como mucho por fotograma
PADX = 6  # margen horizontal del pixmap de palabra (px)
MAX_PMS, MAX_LINES = 120, 6
FAR, MID, NEAR = 0.28, 0.5, 1.3  # paralaje de pizarra, marco y motas de delante


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        for name in FONTS:
            f = QFont(name)
            if QFontInfo(f).family() == name:
                break
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
        st[key] = f
    return f


def _pad(px):
    """Margen vertical del pixmap de palabra: deja sitio a las tildes de las mayúsculas."""
    return max(6, math.ceil(0.22 * px))


def _grain(st):
    """Loseta de grano: huecos de alfa aleatorio que se le quitan a la tiza."""
    tile = st.get("grain")
    if tile is None:
        rnd = random.Random(5)
        table = bytes(0 if v < 175 else min(255, (v - 175) * 2) for v in range(256))
        data = rnd.randbytes(192 * 192).translate(table)
        tile = st["grain"] = QPixmap.fromImage(QImage(data, 192, 192, 192, QImage.Format_Alpha8)
                                               .convertToFormat(QImage.Format_ARGB32_Premultiplied))
    return tile


def _grainy(st, pm, rect):
    q = QPainter(pm)
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    q.drawTiledPixmap(rect, _grain(st))
    q.end()


def _stroke(st, rgb):
    """Pincel de tiza (color con grano) para trazos."""
    key = ("stroke", rgb)
    br = st.get(key)
    if br is None:
        pm = QPixmap(192, 192)
        pm.fill(QColor(*rgb))
        _grainy(st, pm, pm.rect())
        br = st[key] = QBrush(pm)
    return br


def _pen(st, rgb, width):
    return QPen(_stroke(st, rgb), max(1.5, width), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def word_pm(st, text, px, rgb, dpr, force=False):
    """Palabra de tiza (trazo engordado y con grano), en caché con tope. None si ya se hornearon BAKES."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    width, height = fm.horizontalAdvance(text) + 2 * PADX, fm.height() + 2 * pad
    pm = QPixmap(max(1, round(width * dpr)), max(1, round(height * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setFont(font)
    q.setPen(QColor(*rgb))
    d = px * 0.012
    for ox, oy, a in ((-d, 0, 0.7), (d, d * 0.5, 0.7), (0, 0, 1.0)):
        q.setOpacity(a)
        q.drawText(QPointF(PADX + ox, pad + fm.ascent() + oy), text)
    q.end()
    _grainy(st, pm, QRectF(0, 0, width, height))
    while len(cache) >= MAX_PMS:
        cache.pop(next(iter(cache)))
    cache[key] = pm
    return pm


# --- horneados ---

def _wood(q, rect, horizontal, rnd):
    """Listón de madera: base, luz de canto y vetas."""
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft() if horizontal else rect.topRight())
    g.setColorAt(0, QColor(*color.mix(WOOD, (255, 225, 180), 0.22)))
    g.setColorAt(0.5, QColor(*WOOD))
    g.setColorAt(1, QColor(*color.mix(WOOD, (0, 0, 0), 0.4)))
    q.fillRect(rect, g)
    long, thick = (rect.width(), rect.height()) if horizontal else (rect.height(), rect.width())
    for _ in range(int(long * thick / 260)):
        a, b, ln = rnd.uniform(0, long), rnd.uniform(1, max(2, thick - 1)), rnd.uniform(0.03, 0.14) * long
        ln = min(ln, long - a)
        c = QColor(50, 28, 12, rnd.randint(30, 90)) if rnd.random() < 0.7 else QColor(220, 170, 110, rnd.randint(20, 55))
        r = QRectF(rect.x() + a, rect.y() + b, ln, 1) if horizontal else QRectF(rect.x() + b, rect.y() + a, 1, ln)
        q.fillRect(r, c)


def _stick_shape(q, x, y, length, thick, rgb):
    """Barrita de tiza tumbada (extremo izquierdo en x, y)."""
    g = QLinearGradient(0, y - thick / 2, 0, y + thick / 2)
    g.setColorAt(0, QColor(*color.mix(rgb, (255, 255, 255), 0.5)))
    g.setColorAt(0.55, QColor(*rgb))
    g.setColorAt(1, QColor(*color.mix(rgb, (60, 50, 50), 0.45)))
    q.setPen(Qt.NoPen)
    q.setBrush(g)
    q.drawRoundedRect(QRectF(x, y - thick / 2, length, thick), thick * 0.3, thick * 0.3)


def _surface(q, x0, y0, w, h, board, light, rnd):
    """Tablero mate: degradado, nubes y arcos de borrados antiguos, motas sueltas."""
    g = QRadialGradient(QPointF(x0 + w * 0.45, y0 + h * 0.4), max(w, h) * 0.75)
    g.setColorAt(0, QColor(*color.mix(board, (255, 255, 255), 0.05)))
    g.setColorAt(1, QColor(*color.mix(board, (0, 0, 0), 0.38)))
    q.fillRect(QRectF(x0, y0, w, h), g)
    q.setPen(Qt.NoPen)
    for _ in range(12 if light else 34):  # nubes de polvo
        rx, ry = rnd.uniform(0.06, 0.2) * w, rnd.uniform(0.03, 0.09) * h
        q.save()
        q.translate(x0 + rnd.uniform(0, w), y0 + rnd.uniform(0, h * chalk.LEDGE))
        q.rotate(rnd.uniform(-14, 14))
        q.scale(rx, ry)
        haze = QRadialGradient(QPointF(0, 0), 1)
        haze.setColorAt(0, QColor(225, 228, 222, rnd.randint(5, 13)))
        haze.setColorAt(1, QColor(225, 228, 222, 0))
        q.setBrush(haze)
        q.drawEllipse(QPointF(0, 0), 1, 1)
        q.restore()
    q.setBrush(Qt.NoBrush)
    for _ in range(4 if light else 9):  # arcos del borrador: barridos anchos y muy tenues
        cx, cy, r = x0 + rnd.uniform(0.1, 0.9) * w, y0 + rnd.uniform(0.2, 0.8) * h, rnd.uniform(0.12, 0.3) * h
        q.setPen(QPen(QColor(225, 228, 222, rnd.randint(4, 8)), rnd.uniform(0.04, 0.08) * h, Qt.SolidLine, Qt.FlatCap))
        q.drawArc(QRectF(cx - 2 * r, cy - r, 4 * r, 2 * r), rnd.randint(20, 60) * 16, rnd.randint(50, 110) * 16)
    q.setPen(Qt.NoPen)
    for _ in range(int(w * h / 900)):  # textura mate
        q.fillRect(QRectF(x0 + rnd.uniform(0, w), y0 + rnd.uniform(0, h), 1, 1), QColor(230, 232, 226, rnd.randint(10, 55)))


def _frame(q, w, h, avail, acc, acc2, m, rnd):
    """Marco, sombra sobre el tablero, repisa con polvo y tizas. (0, 0) del tablero en (m, m)."""
    f, ledge = chalk.FRAME * h + m, chalk.LEDGE * h + m
    W, H = w + 2 * m, h + 2 * m
    q.setBrush(Qt.NoBrush)
    for k in range(8):  # sombra del marco sobre el tablero
        e = f + k * 2
        q.setPen(QPen(QColor(0, 0, 0, 70 - k * 8), 2))
        q.drawRect(QRectF(e, e, W - 2 * e, ledge - e))
    _wood(q, QRectF(0, 0, W, f), True, rnd)
    _wood(q, QRectF(0, f, f, ledge - f), False, rnd)
    _wood(q, QRectF(W - f, f, f, ledge - f), False, rnd)
    lip = 0.028 * h  # repisa: cara superior clara, canto y sombra; debajo, el faldón (lo tapa el dock)
    _wood(q, QRectF(0, ledge + lip, W, H - ledge - lip), True, rnd)
    q.fillRect(QRectF(0, ledge + lip, W, H - ledge - lip), QColor(20, 10, 4, 110))
    _wood(q, QRectF(0, ledge, W, lip), True, rnd)
    q.fillRect(QRectF(0, ledge, W, 1.5), QColor(255, 225, 185, 150))
    q.fillRect(QRectF(0, ledge + lip, W, 0.012 * h), QColor(0, 0, 0, 90))
    for _ in range(220):  # polvo caído en la repisa
        q.fillRect(QRectF(m + rnd.uniform(0.04, 0.96) * avail, ledge + rnd.uniform(1, lip * 0.45), rnd.uniform(1, 3), 1),
                   QColor(240, 238, 230, rnd.randint(40, 150)))
    for fx, ln, rgb in ((0.10, 0.052, chalk.CHALK), (0.158, 0.028, acc), (0.19, 0.044, acc2)):
        _stick_shape(q, m + fx * avail, ledge + 0.001 * h, ln * h * 1.4, 0.016 * h, rgb)


def _canvas(w, h, dpr, transparent):
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    if transparent:
        pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    return pm, q


def _scene(w, h, avail, board, acc, acc2, light, dpr):
    """Alta: pizarra lejana y marco por separado (con margen m para la cámara). Ligera: una sola imagen."""
    rnd = random.Random(31)
    if light:
        pm, q = _canvas(w, h, dpr, False)
        _surface(q, 0, 0, w, h, board, True, rnd)
        _frame(q, w, h, avail, acc, acc2, 0, rnd)
        q.end()
        return {"far": pm, "m": 0}
    m = math.ceil(0.024 * max(w, h))
    far, q = _canvas(w + 2 * m, h + 2 * m, dpr, False)
    _surface(q, 0, 0, w + 2 * m, h + 2 * m, board, False, rnd)
    q.end()
    frame, q = _canvas(w + 2 * m, h + 2 * m, dpr, True)
    _frame(q, w, h, avail, acc, acc2, m, rnd)
    q.end()
    return {"far": far, "frame": frame, "m": m}


def _stick(h, rgb, dpr):
    """La tiza que escribe: la punta en el centro de la imagen y el cuerpo hacia abajo a la derecha (no tapa la letra)."""
    length, thick = 0.085 * h, 0.021 * h
    side = 2 * (length + thick)
    pm, q = _canvas(side, side, dpr, True)
    q.translate(side / 2, side / 2)
    q.rotate(62)
    _stick_shape(q, 0, 0, length, thick, rgb)
    q.setBrush(QColor(70, 90, 120, 150))  # funda de papel
    q.drawRect(QRectF(length * 0.52, -thick / 2, length * 0.3, thick))
    q.end()
    return pm


def _eraser(h, acc, dpr):
    """Borrador visto de frente: lomo de madera, franja del color de la portada y fieltro."""
    ew, eh = 0.085 * h, 0.15 * h
    pm, q = _canvas(ew, eh, dpr, True)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(62, 60, 64))
    q.drawRoundedRect(QRectF(0, 0, ew, eh), ew * 0.16, ew * 0.16)
    g = QLinearGradient(0, 0, ew, 0)
    g.setColorAt(0, QColor(*color.mix(WOOD, (255, 225, 180), 0.45)))
    g.setColorAt(1, QColor(*color.mix(WOOD, (0, 0, 0), 0.2)))
    q.setBrush(g)
    q.drawRoundedRect(QRectF(ew * 0.12, eh * 0.05, ew * 0.76, eh * 0.9), ew * 0.14, ew * 0.14)
    q.fillRect(QRectF(ew * 0.12, eh * 0.42, ew * 0.76, eh * 0.16), QColor(*acc))
    q.end()
    return pm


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


def _layout(win, st, idx, w, h, acc, acc2, dpr):
    """Composición de la línea idx, una vez: tamaño, filas, rectángulos, líneas base y tiempos (sin hornear)."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, acc, dpr)
    L = cache.get(key)
    if L is not None:
        return L
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = {"v2": color.mix(chalk.CHALK, acc2, 0.75), "v1000": color.mix(chalk.CHALK, acc, 0.45)}.get(agent, chalk.CHALK)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    scale = [0.72 if b else 1.0 for b in bgs]
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)[:len(words)]
    avail = w - win.reserved
    room, px = 0.84 * avail, chalk.SIZE * h
    while True:  # 1 o 2 filas partidas al 55 %; si no caben, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.26 * px
        rows = chalk.split_rows(widths, space, room)
        if rows is not None or px <= 0.05 * h:
            break
        px = max(0.05 * h, px * 0.92)
    if rows is None:  # ni con la letra mínima: filas normales y cada palabra larga encogida
        from . import kinetic
        for i, ww in enumerate(widths):
            if ww > room:
                scale[i] *= room / ww
                widths[i] = room
        rows = kinetic.wrap(widths, space, room)
    lh = chalk.LEADING * px
    fit = min(1.0, 0.68 * h / max(1.0, lh * len(rows)))  # muchas filas: todo el bloque se encoge
    scale, widths, space, lh = [s * fit for s in scale], [v * fit for v in widths], space * fit, lh * fit
    pad = _pad(px)
    full_h, ascent = fm.height() + 2 * pad, fm.ascent()
    top = chalk.CENTER * h - lh * len(rows) / 2
    top = max(0.1 * h, min(top, 0.82 * h - lh * len(rows)))
    rects, bases = [None] * len(words), [0.0] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        base = top + r * lh + 0.5 * lh + 0.36 * px * fit  # línea base de la fila
        for i in row:
            s = scale[i]
            rects[i] = QRectF(x - PADX * s, base - (pad + ascent) * s, widths[i] + 2 * PADX * s, full_h * s)
            bases[i] = base
            x += widths[i] + space
    box = QRectF(rects[0])
    for rc in rects[1:]:
        box = box.united(rc)
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    while len(cache) >= MAX_LINES:
        cache.pop(next(iter(cache)))
    L = cache[key] = {"px": px, "fit": fit, "words": words, "tint": tint, "rects": rects, "bases": bases, "box": box,
                      "rows": len(rows), "times": times, "durs": [max(0.0, e - t) for e, t in zip(ends, times)],
                      "start": start, "bgs": bgs, "chars": [len(x) for x in words]}
    return L


def _pm(st, L, i, dpr, force=True):
    return word_pm(st, L["words"][i], L["px"], L["tint"], dpr, force)


def _scaled(rect, s):
    c = rect.center()
    return QRectF(c.x() - rect.width() * s / 2, c.y() - rect.height() * s / 2, rect.width() * s, rect.height() * s)


def _split(p, pm, rect, frac, a_left, a_right):
    """Vuelca lo escrito (izquierda, frac) y la guía (derecha) de una palabra."""
    sw, sh = pm.width(), pm.height()
    if frac > 0 and a_left > 0:
        p.setOpacity(min(1.0, a_left))
        p.drawPixmap(QRectF(rect.x(), rect.y(), rect.width() * frac, rect.height()), pm, QRectF(0, 0, sw * frac, sh))
    if frac < 1 and a_right > 0:
        p.setOpacity(min(1.0, a_right))
        p.drawPixmap(QRectF(rect.x() + rect.width() * frac, rect.y(), rect.width() * (1 - frac), rect.height()), pm,
                     QRectF(sw * frac, 0, sw * (1 - frac), sh))


def _tip(L, i, frac):
    """Punta de la tiza: por delante de lo ya escrito y TIP_LIFT px por encima de la línea base."""
    r, px = L["rects"][i], L["px"] * L["fit"]
    return (r.x() + PADX + (r.width() - 2 * PADX) * frac + (0.09 * frac - 0.06) * px,  # antes de empezar, a su izquierda
            L["bases"][i] - chalk.TIP_LIFT - chalk.tip_y(frac, L["chars"][i]) * px)


def _underline(st, p, rect, base, px, rgb, rgb2, u1, u2, a, seed):
    """Subrayado doble de tiza: dos pasadas algo torcidas que se dibujan en 0,2 s."""
    x0, x1 = rect.x() + PADX + 2, rect.right() - PADX - 2
    for k, (u, dy, wd, op, c) in enumerate(((u1, 0.14, 0.06, 1.0, rgb), (u2, 0.22, 0.032, 0.75, rgb2))):
        if u <= 0:
            continue
        n = max(2, int(12 * u) + 1)
        pts = [QPointF(x0 + (x1 - x0) * u * j / (n - 1),
                       base + px * (dy + 0.02 * math.sin(seed + 7 * u * j / (n - 1) + 2 * k) - 0.02 * u * j / (n - 1)))
               for j in range(n)]
        p.setOpacity(a * op)
        p.setPen(_pen(st, c, px * wd))
        p.drawPolyline(QPolygonF(pts))


def _draw_line(st, p, L, pos, alpha, enter_t, dpr, acc, acc2, chorus):
    """Línea que suena (o recién llegada): guía, escritura, anticipación y subrayado doble."""
    n, px = len(L["words"]), L["px"] * L["fit"]
    p.setBrush(Qt.NoBrush)
    for i, t in enumerate(L["times"]):
        if L["rects"][i] is None:
            continue
        e = out_quint((pos - enter_t - stagger(i, n, 0.25)) / 0.22)  # las palabras se asoman en ola
        if e <= 0:
            continue
        pm = _pm(st, L, i, dpr)
        tw, dur, ch = pos - t, L["durs"][i], L["chars"][i]
        sc, a_w, a_g = chalk.look(tw, dur, ch)
        frac = chalk.written(tw, dur, ch)
        bg = 0.75 if L["bgs"][i] else 1.0
        rect = _scaled(L["rects"][i], sc).translated(0, 0.15 * px * (1 - e))
        _split(p, pm, rect, frac, a_w * bg * alpha, a_g * bg * alpha * e)
        if not L["bgs"][i]:
            u = chalk.underline(tw, dur, ch)
            if u:
                _underline(st, p, rect, L["bases"][i], px, acc, acc2 if chorus > 0.5 else acc, *u[:2], u[2] * alpha, i)


def _erase_old(st, p, L, ao, age, dpr, h, eraser, light):
    """La línea vieja: el borrador la cruza (avance según su alfa de cruce) y deja una nube de 20 motas."""
    k = chalk.wipe(ao)
    box = L["box"]
    ew = eraser.width() / eraser.devicePixelRatio()
    done = box.left() - ew * 0.5 + (box.width() + ew) * k
    if ao > 0.003:
        p.save()
        p.setClipRect(QRectF(done, box.top() - h, box.width() + 2 * ew + h, box.height() + 2 * h))
        for i, rect in enumerate(L["rects"]):
            if rect is None:
                continue
            pm = _pm(st, L, i, dpr)
            p.setOpacity(chalk.SUNG * (0.75 if L["bgs"][i] else 1.0) * min(1.0, 0.35 + ao))
            p.drawPixmap(rect, pm, QRectF(pm.rect()))
        p.restore()
    if 0 < k < 1:
        swing = max(0.0, box.height() - eraser.height() / eraser.devicePixelRatio() * 0.8) / 2 + 0.012 * h
        y = box.center().y() + swing * math.sin(k * math.pi * (5 if L["rows"] > 1 else 3))
        vistas.blit(p, eraser, done, y, 1.0, min(1.0, k / 0.12, (1 - k) / 0.12))
    px = L["px"] * L["fit"]
    for j, (u, dy, s, a) in enumerate(chalk.cloud(age)):
        if light and j % 3:
            continue
        p.setOpacity(a)
        p.fillRect(QRectF(box.left() + box.width() * u, box.center().y() + dy * box.height(), s * px * 0.03,
                          s * px * 0.03), QColor(*chalk.CHALK))


def _motes(p, L, pos, h, step):
    k = h / 720
    for i, frac, age, seed in chalk.dust(pos, L["times"], L["durs"], L["chars"], step):
        x, y = _tip(L, i, frac)
        n, m = jit(seed, 1) - 0.5, jit(seed, 2)
        x += (n * 26 + n * 34 * age) * k
        y += (m * 10 + (18 + 40 * m) * age + 150 * age * age) * k
        s = (1.2 + 2.2 * m * m) * k
        p.setOpacity(0.85 * (1 - age / chalk.DUST_LIFE))
        p.fillRect(QRectF(x, y, s, s), QColor(*chalk.CHALK))


def _writer(p, st, L, pos, alpha, beat_age, sig_pt):
    """La tiza en la punta del trazo (o viajando a la siguiente), con el soplo de polvo del golpe."""
    at = chalk.chalk_at(pos, L["times"], L["durs"], L["start"], L["chars"])
    px = L["px"] * L["fit"]
    if at is None and sig_pt is None:
        return
    if at is not None:
        i, frac, hop, a = at
        x, y = _tip(L, i, frac)
        if hop < 1 and frac == 0:
            if i:
                k = smooth(hop)
                x0, y0 = _tip(L, i - 1, 1.0)
                x, y = x0 + (x - x0) * k, y0 + (y - y0) * k
            y += math.sin(math.pi * hop) * px * 0.12  # salta por debajo de la línea: nunca cruza las letras
    else:
        x, y, a = 0.0, 0.0, 0.0
    if sig_pt is not None:  # drop: la tiza se aparta y dibuja el óvalo
        sx, sy, f = sig_pt
        x, y, a = x + (sx - x) * f, y + (sy - y) * f, max(a, f)
    if a * alpha <= 0.01:
        return
    stick = st["stick"]
    vistas.blit(p, stick, x, y, 1.0, a * alpha)
    for dx, dy, s, al in chalk.puff(beat_age):
        p.setOpacity(al * alpha)
        p.fillRect(QRectF(x + dx * px, y + dy * px, s * px, s * px), QColor(*chalk.CHALK))


def _poly(p, pts, cx, cy, rx, ry):
    p.drawPolyline(QPolygonF([QPointF(cx + rx * x, cy + ry * y) for x, y in pts]))


def _signature(win, st, p, now, L, li, pos, alpha, acc, acc2, light):
    """«Círculo de tiza» alrededor de la palabra que sonaba al llegar el drop. Devuelve el punto de la tiza."""
    sig = st.get("sig")
    if sig is None or sig[0] != win.drop_t:
        if not 0 <= now - win.drop_t < 0.3 or L is None:
            return None
        i = max(0, sum(t <= pos for t in L["times"]) - 1)
        sig = st["sig"] = (win.drop_t, li, i)
    ph = chalk.drop_phase(now - win.drop_t)
    if ph is None or L is None or sig[1] != li:
        return None
    r, px = L["rects"][sig[2]], L["px"] * L["fit"]
    cx, cy = r.center().x(), L["bases"][sig[2]] - 0.36 * px
    rx, ry = (r.width() / 2 - PADX) * 1.13 + 0.2 * px, 0.7 * px
    a = ph["alpha"] * alpha
    p.setBrush(Qt.NoBrush)
    pts = chalk.oval(48 if light else 72, sig[2])
    shown = chalk.partial([pts], ph["oval"])
    p.setOpacity(a)
    p.setPen(_pen(st, acc, 0.06 * px))
    for s in shown:
        _poly(p, s, cx, cy, rx, ry)
    p.setPen(_pen(st, chalk.CHALK, 0.045 * px))
    for side in (-1, 1):
        for s in chalk.partial(chalk.arrow(side), ph["marks"]):
            _poly(p, s, cx + side * rx, cy, ry, ry)
    p.setPen(_pen(st, acc2, 0.06 * px))
    for s in chalk.partial(chalk.bangs(), ph["marks"]):
        _poly(p, s, cx + 0.55 * rx, cy, ry, ry)
    x0, y0 = cx + rx * pts[0][0], cy + ry * pts[0][1]
    p.setPen(_pen(st, chalk.CHALK, 0.025 * px))
    for dx, dy, ln, al in chalk.sparks(ph["sparks"]):
        p.setOpacity(al * a)
        p.drawLine(QPointF(x0 + dx * rx, y0 + dy * ry), QPointF(x0 + (dx * 1.4 + ln) * rx, y0 + dy * 1.4 * ry))
    for j, (u, dy, al) in enumerate(chalk.falling(ph["fall"], 8 if light else 18)):
        p.setOpacity(al * a)
        s = (0.025 + 0.02 * jit(j, 3)) * px
        p.fillRect(QRectF(cx + u * rx, cy + dy * ry, s, s), QColor(*chalk.CHALK))
    if ph["retreat"] > 0:  # recogida: la tiza se aparta abajo a la derecha
        tx, ty = _tip(L, sig[2], 1.0)
        return tx + 0.5 * px * ph["retreat"], ty + 0.4 * px * ph["retreat"], ph["retreat"]
    if ph["oval"] < 1 and shown:
        x, y = shown[-1][-1]
        return cx + rx * x, cy + ry * y, min(1.0, ph["oval"] * 8)
    back = 1 - smooth((now - win.drop_t - chalk.RETREAT - chalk.OVAL_T) / 0.2)  # vuelve a escribir
    if back > 0:
        return cx + rx * pts[-1][0], cy + ry * pts[-1][1], back
    return None


def _doodles(st, p, pos, avail, h, acc, acc2, A, ox, oy):
    size = 0.052 * h
    p.setBrush(Qt.NoBrush)
    for born, kind, slot, voice, extra in chalk.doodles(pos, A.chorus):
        frac, a = chalk.fade(pos - born)
        sx, sy = chalk.SLOTS[slot]
        a *= extra * chalk.scrubbed(sx, A.outro)
        if frac <= 0 or a <= 0.01:
            continue
        cx, cy = sx * avail + ox, sy * h + oy
        r = size * (1.0 + 0.25 * jit(slot, 4))
        tilt = (jit(slot, 6) - 0.5) * 0.5
        ca, sa = math.cos(tilt), math.sin(tilt)
        p.setOpacity(a)
        p.setPen(_pen(st, (chalk.CHALK, acc, acc2)[voice], 0.0065 * h))
        for s in chalk.partial(chalk.shape(kind), frac):
            p.drawPolyline(QPolygonF([QPointF(cx + r * (x * ca - y * sa), cy + r * (x * sa + y * ca)) for x, y in s]))


def _front(p, pos, A, avail, h, cx, cy):
    """Motas de tiza de primer plano (×1,3), más en el estribillo."""
    k = h / 720
    for x, y, s, a in chalk.front(pos, max(A.chorus, 0.6 * A.energy), A.outro):
        p.setOpacity(a)
        d = (1.5 + 3.5 * s) * k
        p.fillRect(QRectF(x * avail + cx, y * h + cy, d, d), QColor(*chalk.CHALK))


def _prebake(win, st, li, lf, pos, w, h, acc, acc2, dpr):
    """Con lo que sobre del presupuesto, hornea la línea siguiente desde 1 s antes de que toque."""
    idx, times, _ = lf
    if li + 1 < len(idx) and pos > times[li + 1] - 1.0:
        L = _layout(win, st, idx[li + 1], w, h, acc, acc2, dpr)
        for i in range(len(L["words"])):
            if st.get("baked", 0) >= BAKES:
                return
            _pm(st, L, i, dpr, force=False)


def _solo(win, st, p, s, h, avail, light, acc, acc2):
    """Sin letra: foto pegada con celo en un marco de tiza y barras de tiza sobre la repisa."""
    side = min(0.28 * h, 0.27 * avail)
    pm = s.cover(side)
    cx, cy, k = 0.81 * avail, 0.29 * h, 1 + 0.02 * s.beat
    p.save()
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setOpacity(s.level)
    p.translate(cx, cy)
    p.rotate(2.5)
    b = 0.045 * side
    p.fillRect(QRectF(-side / 2 - b, -side / 2 - b, side + 2 * b, side + 2 * b), QColor(228, 226, 216))
    p.drawPixmap(QRectF(-k * side / 2, -k * side / 2, k * side, k * side), pm, QRectF(pm.rect()))
    for x, ang in ((-side / 2, -42), (side / 2, 42)):  # celo
        p.save()
        p.translate(x, -side / 2)
        p.rotate(ang)
        p.fillRect(QRectF(-0.15 * side, -0.04 * side, 0.30 * side, 0.08 * side), QColor(240, 232, 190, 140))
        p.restore()
    p.rotate(-2.5)
    p.setPen(_pen(st, chalk.CHALK, 0.006 * h))
    o = side / 2 + 2.4 * b
    for i, (a, c) in enumerate(((QPointF(-o, -o), QPointF(o, -o)), (QPointF(o, -o), QPointF(o, o)),
                                (QPointF(o, o), QPointF(-o, o)), (QPointF(-o, o), QPointF(-o, -o)))):
        d = 4.0 * (1 if i % 2 else -1)  # trazo a mano: las esquinas se pasan un poco
        p.drawLine(a * 1.03 + QPointF(d, -d), c * 1.03 - QPointF(d, -d))
    p.translate(-cx, -cy)
    n = 10 if light else 20
    step, foot = 0.66 * avail / n, chalk.LEDGE * h - 0.02 * h
    wd = 0.45 * step
    for i, lv in enumerate(s.levels(n)):
        x = 0.14 * avail + i * step
        hh = (0.015 + 0.17 * lv) * h
        rgb = (chalk.CHALK, acc, acc2)[i % 3]
        p.setPen(_pen(st, rgb, 0.006 * h))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(x, foot - hh, wd, hh))
        y = foot - 0.012 * h
        while y > foot - hh + 0.006 * h:  # relleno rayado
            p.drawLine(QPointF(x, y), QPointF(x + wd, y - 0.008 * h))
            y -= 0.014 * h
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "chalk")
    st["baked"] = 0
    light = win.quality.light
    board, acc, acc2 = chalk.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    key = (w, h, board, acc, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["scene"] = _scene(w, h, avail, board, acc, acc2, light, dpr)
        st["stick"] = _stick(h, chalk.CHALK, dpr)
        st["eraser"] = _eraser(h, acc, dpr)
        for c in (chalk.CHALK, acc, acc2):  # pinceles listos antes del drop o el estribillo
            _stroke(st, c)
    S = st["scene"]
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    side = max(w, h)
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if light:
        p.drawPixmap(0, 0, S["far"])
        fx = fy = mx = my = nx = ny = 0.0
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        fx, fy, mx, my, nx, ny = (FAR * dx * side, FAR * dy * side, MID * dx * side, MID * dy * side,
                                  NEAR * dx * side, NEAR * dy * side)
        vistas.blit(p, S["far"], w / 2 + fx, h / 2 + fy, min(1.04, zoom), 1.0)
    _doodles(st, p, pos, avail, h, acc, acc2, A, fx, fy)
    eraser = st["eraser"]
    lf = _filtered(win, st) if win.snap and win.lines else ([], [], [])
    idx, times, ends = lf
    oi, ni = arc.pair(times, ends, pos) if times else (-1, -1)
    ao, an = 0.0, 0.0
    if ni >= 0:
        ao, an = arc.crossfade(pos, ends[oi], times[ni]) if oi >= 0 else (0.0, 1.0)
        if ni == len(times) - 1 and pos > ends[ni] + 1.0:  # última línea: se queda y se funde
            an *= 1 - smooth((pos - ends[ni] - 1.0) / 1.8)
    sf = arc.seek_fade(st, pos)
    if sf < 1:
        ao, an = 0.0, an * sf
    erasing = oi >= 0 and 0 < chalk.wipe(ao) < 1
    if not light:
        p.drawPixmap(QPointF(mx - S["m"], my - S["m"]), S["frame"])
    rest = 1.0 if not erasing else 1 - min(1.0, chalk.wipe(ao) / 0.12, (1 - chalk.wipe(ao)) / 0.12)
    p.save()  # borrador en la repisa (o limpiando la pizarra en el final)
    scrub = A.outro
    if 0.02 < scrub < 0.98:
        ex = (1.25 * scrub - 0.08) * avail
        p.translate(ex + fx, (0.42 + 0.28 * math.sin(scrub * 38)) * h + fy)
        vistas.blit(p, eraser, 0, 0, 1.3, clamp(min(scrub, 0.98 - scrub) / 0.05))
    else:
        p.translate(0.86 * avail + mx, (chalk.LEDGE - 0.006) * h + my)
        p.rotate(90)
        vistas.blit(p, eraser, -eraser.width() / eraser.devicePixelRatio() * 0.5, 0, 1.0, rest)
    p.restore()
    dark = 0.22 * (1 - A.lift) + 0.3 * A.outro
    ph = chalk.drop_phase(now - win.drop_t)
    if ph:
        dark += ph["dim"]
    if dark > 0.01:
        p.setOpacity(min(0.6, dark))
        p.fillRect(QRectF(0, 0, w, h), QColor(4, 6, 6))
    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, h, avail, light, acc, acc2)
    ink = color.legible(acc, board)
    if vistas.status(win, p, ink) or not times:
        if not light:
            _front(p, pos, A, avail, h, nx, ny)
        p.setOpacity(1.0)
        return
    if ni < 0:
        win._message(p, "♪", rgb=ink)
        p.setOpacity(1.0)
        return
    Lo = _layout(win, st, idx[oi], w, h, acc, acc2, dpr) if oi >= 0 and ao > 0 else None
    Ln = _layout(win, st, idx[ni], w, h, acc, acc2, dpr)
    enter_t = arc.cross_start(ends[oi], times[ni]) + 0.05 if oi >= 0 else times[ni] - 0.25
    p.save()
    if s:  # el texto se arrima a la izquierda de la foto
        k = 1 - 0.3 * s.level
        p.translate(0, 0.47 * h * (1 - k))
        p.scale(k, k)
    sig_pt = _signature(win, st, p, now, Ln, ni, pos, an, acc, acc2, light)
    if Lo:
        _erase_old(st, p, Lo, ao, pos - arc.cross_start(ends[oi], times[ni]), dpr, h, eraser, light)
    if an > 0.003:
        _draw_line(st, p, Ln, pos, an, enter_t, dpr, acc, acc2, A.chorus)
        _motes(p, Ln, pos, h, 3 if light else 1)
        _writer(p, st, Ln, pos, an, now - win.beat_t, sig_pt)
    p.restore()
    _prebake(win, st, ni, lf, pos, w, h, acc, acc2, dpr)
    if not light:
        _front(p, pos, A, avail, h, nx, ny)
    p.setOpacity(1.0)

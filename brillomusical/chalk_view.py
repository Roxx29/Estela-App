"""Pizarra (pintura): tablero mate con marco y repisa, letra de tiza, tiza, polvo, garabatos y borrador.

El tablero, las palabras, la tiza y el borrador se hornean; por fotograma se vuelcan imágenes, unas pocas
polilíneas (garabatos y subrayado) y hasta 80 motas. Plano: sin resplandor.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPen, QPixmap, QPolygonF, QRadialGradient)

from . import chalk, color, effects, kinetic, lyrics, vistas

FONTS = ("Segoe Print", "Ink Free", "Comic Sans MS")
WOOD = (112, 76, 46)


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
    """Pincel de tiza (color con grano) para trazos: subrayado y garabatos."""
    key = ("stroke", rgb)
    br = st.get(key)
    if br is None:
        pm = QPixmap(192, 192)
        pm.fill(QColor(*rgb))
        _grainy(st, pm, pm.rect())
        br = st[key] = QBrush(pm)
    return br


def _word_pm(st, text, px, rgb, dpr):
    """Palabra de tiza (trazo engordado y con grano), en caché con tope. Margen de 6 px."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        pad = 6
        width, height = fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad
        pm = QPixmap(round(width * dpr), round(height * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        q.setPen(QColor(*rgb))
        d = px * 0.012
        for ox, oy, a in ((-d, 0, 0.7), (d, d * 0.5, 0.7), (0, 0, 1.0)):
            q.setOpacity(a)
            q.drawText(QPointF(pad + ox, pad + fm.ascent() + oy), text)
        q.end()
        _grainy(st, pm, QRectF(0, 0, width, height))
        if len(cache) > 60:
            cache.clear()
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


def _board(st, w, h, avail, board, acc, acc2, light, dpr):
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    g = QRadialGradient(QPointF(avail * 0.45, h * 0.4), max(w, h) * 0.75)
    g.setColorAt(0, QColor(*color.mix(board, (255, 255, 255), 0.045)))
    g.setColorAt(1, QColor(*color.mix(board, (0, 0, 0), 0.35)))
    q.fillRect(QRectF(0, 0, w, h), g)
    rnd = random.Random(31)
    q.setPen(Qt.NoPen)
    for _ in range(12 if light else 34):  # nubes de polvo de borrados antiguos
        rx, ry = rnd.uniform(0.06, 0.2) * w, rnd.uniform(0.03, 0.09) * h
        q.save()
        q.translate(rnd.uniform(0, w), rnd.uniform(0, h * chalk.LEDGE))
        q.rotate(rnd.uniform(-14, 14))
        q.scale(rx, ry)
        haze = QRadialGradient(QPointF(0, 0), 1)
        haze.setColorAt(0, QColor(225, 228, 222, rnd.randint(5, 13)))
        haze.setColorAt(1, QColor(225, 228, 222, 0))
        q.setBrush(haze)
        q.drawEllipse(QPointF(0, 0), 1, 1)
        q.restore()
    for _ in range(int(w * h / 900)):  # motas sueltas: la textura mate
        q.fillRect(QRectF(rnd.uniform(0, w), rnd.uniform(0, h), 1, 1), QColor(230, 232, 226, rnd.randint(10, 55)))
    f, ledge = chalk.FRAME * h, chalk.LEDGE * h
    for k in range(8):  # sombra del marco sobre el tablero
        e = f + k * 2
        q.setPen(QPen(QColor(0, 0, 0, 70 - k * 8), 2))
        q.setBrush(Qt.NoBrush)
        q.drawRect(QRectF(e, e, w - 2 * e, ledge - e))
    _wood(q, QRectF(0, 0, w, f), True, rnd)
    _wood(q, QRectF(0, f, f, ledge - f), False, rnd)
    _wood(q, QRectF(w - f, f, f, ledge - f), False, rnd)
    lip = 0.028 * h  # repisa: cara superior clara, canto y sombra; debajo, el faldón (lo tapa el dock)
    _wood(q, QRectF(0, ledge + lip, w, h - ledge - lip), True, rnd)
    q.fillRect(QRectF(0, ledge + lip, w, h - ledge - lip), QColor(20, 10, 4, 110))
    _wood(q, QRectF(0, ledge, w, lip), True, rnd)
    q.fillRect(QRectF(0, ledge, w, 1.5), QColor(255, 225, 185, 150))
    q.fillRect(QRectF(0, ledge + lip, w, 0.012 * h), QColor(0, 0, 0, 90))
    for _ in range(220):  # polvo caído en la repisa
        q.fillRect(QRectF(rnd.uniform(0.04, 0.96) * avail, ledge + rnd.uniform(1, lip * 0.45), rnd.uniform(1, 3), 1),
                   QColor(240, 238, 230, rnd.randint(40, 150)))
    for fx, ln, rgb in ((0.10, 0.052, chalk.CHALK), (0.158, 0.028, acc), (0.19, 0.044, acc2)):
        _stick_shape(q, fx * avail, ledge + 0.001 * h, ln * h * 1.4, 0.016 * h, rgb)
    q.end()
    return pm


def _stick(h, rgb, dpr):
    """La tiza que escribe: inclinada, con la punta abajo a la izquierda (en el centro de la imagen)."""
    length, thick = 0.085 * h, 0.023 * h
    side = 2 * (length + thick)
    pm = QPixmap(round(side * dpr), round(side * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.translate(side / 2, side / 2)
    q.rotate(-52)
    _stick_shape(q, 0, 0, length, thick, rgb)
    q.setBrush(QColor(70, 90, 120, 150))  # funda de papel
    q.drawRect(QRectF(length * 0.52, -thick / 2, length * 0.3, thick))
    q.end()
    return pm


def _eraser(h, acc, dpr):
    """Borrador visto de frente: lomo de madera, franja del color de la portada y fieltro."""
    ew, eh = 0.085 * h, 0.15 * h
    pm = QPixmap(round(ew * dpr), round(eh * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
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

def _line(win, st, idx, w, h, acc, acc2, dpr):
    """Composición de la línea idx, una vez: imágenes, posiciones y tiempos."""
    key = ("line", idx, w, h, win.reserved, acc, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) > 6:
        for k in old:
            del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = {"v2": color.mix(chalk.CHALK, acc2, 0.75), "v1000": color.mix(chalk.CHALK, acc, 0.45)}.get(agent, chalk.CHALK)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)[:len(words)]
    avail = w - win.reserved
    room, px = 0.82 * avail, chalk.SIZE * h
    while True:  # como mucho 2 filas; si no caben, letra más pequeña (sin bajar del 6 % del alto)
        pms = [_word_pm(st, x, px, tint, dpr) for x in words]
        scale = [0.72 if b else 1.0 for b in bgs]
        widths = [(pm.width() / dpr - 12) * s for pm, s in zip(pms, scale)]
        space = 0.26 * px
        rows = kinetic.wrap(widths, space, room)
        if (len(rows) <= 2 and max(widths, default=0) <= room) or px <= 0.06 * h:
            break
        px = max(0.06 * h, px * 0.88)
    for i, ww in enumerate(widths):  # una palabra sola más ancha que la pizarra: se encoge ella
        if ww > room:
            scale[i] *= room / ww
            widths[i] = room
    # filas que no caben en el tablero (líneas enormes): todo el bloque se encoge
    lh = 1.12 * px
    fit = min(1.0, 0.68 * h / max(1.0, lh * len(rows)))
    if fit < 1:
        scale, widths, space, lh = [s * fit for s in scale], [v * fit for v in widths], space * fit, lh * fit
        rows = kinetic.wrap(widths, space, room)
    top = chalk.CENTER * h - lh * len(rows) / 2
    top = max(0.1 * h, min(top, 0.82 * h - lh * len(rows)))
    rects = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            s = scale[i]
            ph = pms[i].height() / dpr * s
            rects[i] = QRectF(x - 6 * s, top + r * lh + (lh - ph) / 2, widths[i] + 12 * s, ph)
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px * min(1.0, fit), "pms": pms, "rects": rects, "rows": rows, "times": times,
                     "durs": [max(0.0, e - t) for e, t in zip(ends, times)], "start": start, "fast": nxt - start < 1.0,
                     "bgs": bgs, "chars": [len(x) for x in words]}
    return out


def _line_box(L):
    box = QRectF(L["rects"][0])
    for r in L["rects"][1:]:
        box = box.united(r)
    return box


def _part(p, pm, rect, frac, a):
    """Vuelca la parte izquierda (frac) de una palabra."""
    p.setOpacity(a)
    p.drawPixmap(QRectF(rect.x(), rect.y(), rect.width() * frac, rect.height()), pm,
                 QRectF(0, 0, pm.width() * frac, pm.height()))


def _underline(st, p, rect, px, acc, frac, a, seed):
    """Subrayado de tiza pastel: dos pasadas algo torcidas que avanzan con la escritura."""
    y = rect.y() + rect.height() * 0.86
    x0, x1 = rect.x() + 4, rect.right() - 4
    n = max(2, int(14 * frac) + 1)
    p.setBrush(Qt.NoBrush)
    for k, (dy, wd, op) in enumerate(((0.0, 0.065, 1.0), (0.06, 0.03, 0.7))):
        pts = [QPointF(x0 + (x1 - x0) * frac * j / (n - 1),
                       y + px * (dy + 0.018 * math.sin(seed + 9 * frac * j / (n - 1) + 2 * k) - 0.02 * frac * j / (n - 1)))
               for j in range(n)]
        p.setOpacity(a * op)
        p.setPen(QPen(_stroke(st, acc), max(2.0, px * wd), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(QPolygonF(pts))


def _current(st, p, L, pos, acc):
    px = L["px"]
    for i, t in enumerate(L["times"]):
        pm, rect, tw, dur = L["pms"][i], L["rects"][i], pos - t, L["durs"][i]
        bg = 0.75 if L["bgs"][i] else 1.0
        frac = chalk.written(tw, dur)
        if frac < 1:  # guía tenue de lo que viene
            p.setOpacity(chalk.PENDING * bg)
            p.drawPixmap(rect, pm, QRectF(pm.rect()))
        if tw < 0:
            continue
        over = tw - max(dur, chalk.write_time(dur))
        current = over < 0
        a = chalk.CURRENT if current else chalk.CURRENT + (chalk.SUNG - chalk.CURRENT) * min(1.0, over / 0.25)
        _part(p, pm, rect, frac, a * bg)
        if not L["bgs"][i] and over < 0.3:
            _underline(st, p, rect, px, acc, frac, 1.0 - max(0.0, over) / 0.3, i)


def _tip_point(L, i, frac):
    r = L["rects"][i]
    fx, fy = chalk.tip(frac, L["chars"][i])
    return r.x() + r.width() * fx, r.y() + r.height() * 0.52 + fy * r.height() * 0.17


def _dust(p, L, pos, h, rgb):
    k = h / 720
    for i, frac, age, seed in chalk.dust(pos, L["times"], L["durs"]):
        x, y = _tip_point(L, i, frac)
        n = effects._NOISE[seed] - 0.5
        m = effects._NOISE[(seed + 101) % 256]
        x += (n * 26 + n * 34 * age) * k
        y += (m * 10 + (18 + 40 * m) * age + 150 * age * age) * k
        s = (1.2 + 2.2 * m * m) * k
        p.setOpacity(0.85 * (1 - age / chalk.DUST_LIFE))
        p.fillRect(QRectF(x, y, s, s), QColor(*rgb))


def _writer(p, st, L, pos, beat, limit):
    """La tiza visible en la punta del trazo (o viajando a la palabra siguiente)."""
    at = chalk.chalk_at(pos, L["times"], L["durs"], L["start"])
    if at is None:
        return
    i, frac, hop, a = at
    x, y = _tip_point(L, i, frac)
    if hop < 1 and frac == 0:
        if i:
            k = chalk.smooth(hop)
            x0, y0 = _tip_point(L, i - 1, 1.0)
            x, y = x0 + (x - x0) * k, y0 + (y - y0) * k
        y -= math.sin(math.pi * hop) * L["px"] * 0.22
    if x > limit:  # aún no ha pasado por ahí el borrador
        return
    off = 0.18 * L["px"]  # arriba y a la derecha: no tapa la palabra que suena
    vistas.blit(p, st["stick"], x + off, y - off - beat * 0.04 * L["px"], 1.0, a)


def _eraser_x(st, L, k):
    """Centro del borrador (y borde de lo ya borrado) con avance k sobre la línea L."""
    box, eraser = _line_box(L), st["eraser"]
    ew = eraser.width() / eraser.devicePixelRatio()
    return box.left() - ew + (box.width() + 2 * ew) * k


def _eraser_alpha(k):
    """Aparece y se va fundido (no salta de la repisa a la línea)."""
    return max(0.0, min(1.0, k / 0.15, (1 - k) / 0.15))


def _erase_old(p, st, L, age, h):
    """La línea vieja: el borrador la cruza dejando restos corridos a su izquierda."""
    k = chalk.erase(age, L["fast"])
    ghost = chalk.residue(age)
    if k is None and ghost <= 0.003:
        return
    box = _line_box(L)
    eraser = st["eraser"]
    done = _eraser_x(st, L, 1.0 if k is None else k)  # lo que queda a la izquierda ya está borrado
    for i, rect in enumerate(L["rects"]):
        pm, src = L["pms"][i], QRectF(L["pms"][i].rect())
        cut = max(0.0, min(1.0, (done - rect.x()) / max(1.0, rect.width())))
        if cut > 0 and ghost > 0:  # restos: la letra arrastrada en horizontal
            for off, al in ((0.0, 1.0), (0.09, 0.55)):
                p.setOpacity(ghost * al)
                p.drawPixmap(QRectF(rect.x() + off * L["px"], rect.y(), rect.width() * cut, rect.height()), pm,
                             QRectF(0, 0, src.width() * cut, src.height()))
        if cut < 1:
            p.setOpacity(chalk.SUNG * (0.75 if L["bgs"][i] else 1.0))
            p.drawPixmap(QRectF(rect.x() + rect.width() * cut, rect.y(), rect.width() * (1 - cut), rect.height()), pm,
                         QRectF(src.width() * cut, 0, src.width() * (1 - cut), src.height()))
    if k is not None:
        eh = eraser.height() / eraser.devicePixelRatio()
        swing = max(0.0, box.height() - eh * 0.8) / 2 + 0.012 * h
        y = box.center().y() + swing * math.sin(k * math.pi * (5 if len(L["rows"]) > 1 else 3))
        vistas.blit(p, eraser, done, y, 1.0, _eraser_alpha(k))


def _doodles(win, st, p, now, pos, w, h, acc, acc2, light):
    d = st.setdefault("doodles", chalk.Doodles())
    avail = w - win.reserved
    for name, burst in (("drop_t", 3), ("beat_t", 1)):
        t = getattr(win, name)
        if t != st.get(name):
            st[name] = t
            if 0 <= now - t < 0.3:  # un golpe viejo (al entrar en el estilo) no dibuja nada
                d.hit(pos, light, burst)
    size = 0.052 * h
    punch = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.22)
    p.setBrush(Qt.NoBrush)
    for born, kind, slot in d.alive(pos):
        frac, a = chalk.fade(pos - born)
        if frac <= 0:
            continue
        sx, sy = chalk.SLOTS[slot]
        cx, cy = sx * avail, sy * h
        r = size * (1.0 + 0.25 * effects._NOISE[slot * 29 % 256]) * (1 + 0.07 * punch)
        tilt = (effects._NOISE[(slot * 53 + 7) % 256] - 0.5) * 0.5
        ca, sa = math.cos(tilt), math.sin(tilt)
        strokes = chalk.shape(kind)
        left = frac * sum(len(s) - 1 for s in strokes)
        p.setOpacity(a)
        p.setPen(QPen(_stroke(st, (acc, chalk.CHALK, acc2)[slot % 3]), max(2.0, 0.0065 * h), Qt.SolidLine,
                      Qt.RoundCap, Qt.RoundJoin))
        for s in strokes:
            if left <= 0:
                break
            n = min(len(s) - 1, left)
            pts = s[:int(n) + 1]
            if n < len(s) - 1:  # el segmento a medias
                (x0, y0), (x1, y1), f = s[int(n)], s[int(n) + 1], n - int(n)
                pts = pts + [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)]
            left -= n
            p.drawPolyline(QPolygonF([QPointF(cx + r * (x * ca - y * sa), cy + r * (x * sa + y * ca)) for x, y in pts]))


def paint(win, p, now, w, h):
    st = vistas.state(win, "chalk")
    light = win.quality.light
    board, acc, acc2 = chalk.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    key = (w, h, board, acc, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _board(st, w, h, w - win.reserved, board, acc, acc2, light, dpr)
        st["stick"] = _stick(h, chalk.CHALK, dpr)
        st["eraser"] = _eraser(h, acc, dpr)
    p.drawPixmap(0, 0, st["bg"])
    idle = (0.86 * (w - win.reserved), chalk.LEDGE * h - 0.006 * h)  # sitio del borrador en la repisa
    pos = win.position() if win.snap else 0.0
    idx = win.line_index(pos) if win.snap and win.lines else -1
    old = None
    if idx > 0 and lyrics.words(win.lines[idx - 1][1]):
        old = _line(win, st, idx - 1, w, h, acc, acc2, dpr)
    age = pos - win.lines[idx][0] if idx >= 0 else 0.0
    k = chalk.erase(age, old["fast"]) if old else None
    rest = 1.0 if k is None else 1 - _eraser_alpha(k)  # en la repisa mientras no borra (fundido cruzado)
    if rest > 0:
        er = st["eraser"]
        p.save()
        p.translate(*idle)
        p.rotate(90)
        vistas.blit(p, er, -er.width() / er.devicePixelRatio() * 0.5, 0, 1.0, rest)
        p.restore()
        p.setOpacity(1.0)
    if vistas.status(win, p, color.legible(acc, board)):
        return
    if idx < 0:
        return win._message(p, "♪", rgb=color.legible(acc, board))
    _doodles(win, st, p, now, pos, w, h, acc, acc2, light)
    cur = _line(win, st, idx, w, h, acc, acc2, dpr) if lyrics.words(win.lines[idx][1]) else None
    if cur:
        p.save()
        if k is not None:  # la línea nueva aparece por donde ya pasó el borrador (no se pisan)
            p.setClipRect(QRectF(0, 0, _eraser_x(st, old, k), h))
        _current(st, p, cur, pos, acc)
        p.restore()
    if old:
        _erase_old(p, st, old, age, h)
    if cur:
        if not light:
            _dust(p, cur, pos, h, chalk.CHALK)
        _writer(p, st, cur, pos, 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.2),
                w if k is None else _eraser_x(st, old, k))
    p.setOpacity(1.0)

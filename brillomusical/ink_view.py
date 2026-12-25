"""Tinta: pintura del estilo (lógica en ink.py). Papel washi horneado, palabras a pincel, gotas, sello y pincelada.

Estilo plano: nada de luz (draw_bloom). Cachés en vistas.state(win, "ink"): papel, pincelada, sello, fuentes,
palabras (tinta y tinta corrida) y un lienzo de trabajo para escribir la palabra que suena.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)

from . import effects, ink, kinetic, vistas

CAP = 150  # tope de cada caché
WORDS = 60  # palabras horneadas (dos imágenes cada una; en 4K ~3,5 MB): las de las 3 líneas a la vista
MARGIN = 0.2  # margen de las palabras horneadas (·tamaño de letra)


def _put(cache, key, val, cap=CAP):
    cache[key] = val
    if len(cache) > cap:
        cache.pop(next(iter(cache)))
    return val


def _font(st, px):
    """Gabriola (caligráfica, en Windows 7+); si falta, Segoe Script y si no, Georgia cursiva."""
    fonts = st.setdefault("fonts", {})
    key = round(px)
    f = fonts.get(key)
    if f is None:
        for fam, italic in (("Gabriola", False), ("Segoe Script", False), ("Georgia", True)):
            f = QFont(fam)
            if fam.lower() in QFontInfo(f).family().lower():
                break
        f.setItalic(italic)
        f.setPixelSize(max(8, key))
        f = _put(fonts, key, f)
    return f


def _word(st, text, px, rgb, dpr):
    """(tinta, tinta corrida, ox, oy, avance): la palabra horneada a pincel; (ox, oy) = origen de la línea base."""
    words = st.setdefault("words", {})
    key = (text, round(px), rgb, dpr)
    hit = words.get(key)
    if hit:
        return hit
    f = _font(st, px)
    path = QPainterPath()
    path.addText(0, 0, f, text)
    r = path.boundingRect()
    m = MARGIN * px  # margen para el grosor del pincel y la tinta corrida
    pm = QPixmap(max(1, math.ceil((r.width() + 2 * m) * dpr)), max(1, math.ceil((r.height() + 2 * m) * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    ox, oy = m - r.x(), m - r.y()
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.translate(ox, oy)
    col = QColor(*rgb)
    q.fillPath(path, col)  # trazo engordado: Gabriola es fina; el pincel carga más tinta
    q.strokePath(path, QPen(col, 0.03 * px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.end()
    # tinta corrida: la palabra a 1/5 y vuelta a su tamaño (desenfoque barato), dos veces para que se expanda
    small = pm.scaled(max(1, pm.width() // 5), max(1, pm.height() // 5), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    bl = QPixmap(pm.size())
    bl.setDevicePixelRatio(dpr)
    bl.fill(Qt.transparent)
    q = QPainter(bl)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    dst = QRectF(0, 0, pm.width() / dpr, pm.height() / dpr)
    for d in (-0.02 * px, 0.02 * px):
        q.drawPixmap(dst.translated(d, d * 0.6), small, QRectF(small.rect()))
    q.end()
    adv = QFontMetricsF(f).horizontalAdvance(text)
    return _put(words, key, (pm, bl, ox, oy, adv), WORDS)


def _paper(st, w, h, light, dpr):
    """Papel washi: manchas suaves, fibras largas y cortas y motas; una vez por tamaño."""
    key = (w, h, light, dpr)
    if st.get("paper_key") == key:
        return st["paper"]
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(*ink.PAPER))
    rnd = random.Random(7)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    for _ in range(16):  # nubes de pulpa más densas o más claras
        c = QPointF(rnd.uniform(0, w), rnd.uniform(0, h))
        g = QRadialGradient(c, rnd.uniform(0.15, 0.45) * w)
        dark = rnd.random() < 0.5
        g.setColorAt(0, QColor(222, 212, 195, rnd.randint(22, 40)) if dark else QColor(252, 250, 244, rnd.randint(40, 70)))
        g.setColorAt(1, QColor(243, 238, 228, 0))
        q.setBrush(g)
        q.drawRect(QRectF(0, 0, w, h))
    q.setBrush(Qt.NoBrush)
    for n in range(300 if light else 1100):  # fibras: casi todas cortas, alguna larga
        x, y = rnd.uniform(-40, w), rnd.uniform(0, h)
        ln = rnd.uniform(120, 300) if n % 25 == 0 else rnd.uniform(8, 55)
        a = rnd.uniform(-0.5, 0.5) + (math.pi if rnd.random() < 0.5 else 0)
        path = QPainterPath(QPointF(x, y))
        ex, ey = x + ln * math.cos(a), y + ln * math.sin(a)
        path.quadTo(QPointF((x + ex) / 2 + rnd.uniform(-0.3, 0.3) * ln, (y + ey) / 2 + rnd.uniform(-0.3, 0.3) * ln),
                    QPointF(ex, ey))
        pale = rnd.random() < 0.55
        col = QColor(255, 254, 250, rnd.randint(70, 140)) if pale else QColor(196, 184, 164, rnd.randint(18, 48))
        q.setPen(QPen(col, rnd.uniform(0.5, 1.4), Qt.SolidLine, Qt.RoundCap))
        q.drawPath(path)
    q.setPen(Qt.NoPen)
    for _ in range(260):  # motas de corteza
        q.setBrush(QColor(120, 100, 80, rnd.randint(14, 40)))
        r = rnd.uniform(0.4, 1.3)
        q.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(0, h)), r, r * rnd.uniform(0.5, 1.0))
    q.end()
    st["paper_key"], st["paper"] = key, pm
    return pm


def _brush(st, bw, bh, rgb, dpr):
    """Pincelada ancha del drop: cerdas a lo largo de una curva, gruesa al empezar y seca al final."""
    key = (round(bw), round(bh), rgb, dpr)
    if st.get("brush_key") == key:
        return st["brush"]
    s = 0.5  # a media resolución: es un fondo al 13 %
    pm = QPixmap(max(1, round(bw * dpr * s)), max(1, round(bh * dpr * s)))
    pm.setDevicePixelRatio(dpr * s)
    pm.fill(Qt.transparent)
    rnd = random.Random(11)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    cy, half = bh / 2, 0.36 * bh
    for b in range(90):
        o = rnd.uniform(-1, 1)
        t_end = 1 - abs(o) ** 2 * rnd.uniform(0.1, 0.5) - rnd.uniform(0, 0.12)  # las de fuera se secan antes
        t0 = rnd.uniform(0, 0.04)
        path = QPainterPath()
        for k in range(25):
            t = t0 + (t_end - t0) * k / 24
            x = bw * (0.02 + 0.96 * t)
            y = cy + 0.18 * bh * math.sin(math.pi * t * 1.1 - 0.4) + o * half * (1.1 - 0.5 * t)
            path.lineTo(x, y) if k else path.moveTo(x, y)
        q.setPen(QPen(QColor(*rgb, rnd.randint(70, 255)), rnd.uniform(1.5, 6), Qt.SolidLine, Qt.RoundCap))
        q.drawPath(path)
    q.end()
    st["brush_key"], st["brush"] = key, pm
    return pm


def _seal(st, char, rgb, s, dpr):
    """Sello hanko: cuadrado del color del acento, girado un poco, con la letra y el marco en blanco del papel."""
    key = (char, rgb, round(s), dpr)
    if st.get("seal_key") == key:
        return st["seal"]
    side = math.ceil(s * 1.3)
    pm = QPixmap(round(side * dpr), round(side * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.translate(side / 2, side / 2)
    q.rotate(-5)
    sq = QRectF(-s / 2, -s / 2, s, s)
    path = QPainterPath()
    path.addRoundedRect(sq, 0.1 * s, 0.1 * s)
    q.fillPath(path, QColor(*rgb))
    paper = QColor(*ink.PAPER)
    q.setPen(QPen(paper, 0.045 * s))
    q.drawRoundedRect(sq.adjusted(0.1 * s, 0.1 * s, -0.1 * s, -0.1 * s), 0.05 * s, 0.05 * s)
    f = QFont("Georgia")
    f.setBold(True)
    f.setPixelSize(max(6, round(0.5 * s)))
    q.setFont(f)
    q.setPen(paper)
    q.drawText(sq, Qt.AlignCenter, char)
    q.setCompositionMode(QPainter.CompositionMode_DestinationOut)  # textura del estampado: tinta que no agarró
    rnd = random.Random(char)
    q.setPen(Qt.NoPen)
    for _ in range(140):
        q.setBrush(QColor(0, 0, 0, rnd.randint(60, 255)))
        r = rnd.uniform(0.004, 0.02) * s
        q.drawEllipse(QPointF(rnd.uniform(-0.5, 0.5) * s, rnd.uniform(-0.5, 0.5) * s), r, r)
    for _ in range(3):  # una veta sin tinta
        y = rnd.uniform(-0.4, 0.4) * s
        q.setPen(QPen(QColor(0, 0, 0, 90), rnd.uniform(0.01, 0.025) * s))
        q.drawLine(QPointF(-0.5 * s, y), QPointF(rnd.uniform(-0.2, 0.5) * s, y + rnd.uniform(-0.05, 0.05) * s))
    q.end()
    st["seal_key"], st["seal"] = key, pm
    return pm


def _layout(st, idx, texts, px0, avail, h):
    """(px, [(x, línea base)], arriba, abajo) de una línea: centrada, 2 filas como mucho; una vez por línea."""
    lays = st.setdefault("lays", {})
    key = (idx, round(px0), round(avail), h)
    hit = lays.get(key)
    if hit:
        return hit
    px = px0
    for _ in range(10):
        fm = QFontMetricsF(QFont(_font(st, px)))
        widths = [fm.horizontalAdvance(t) for t in texts]
        space = 0.26 * px
        rows = kinetic.wrap(widths, space, 0.84 * avail)
        if (len(rows) <= ink.MAX_ROWS and max(widths) <= 0.84 * avail) or px < 0.06 * h:
            break
        px *= 0.88
    lh = ink.LINE_H * px
    top = ink.CENTER_Y * h - len(rows) * lh / 2
    pos = [None] * len(texts)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            pos[i] = (x, top + r * lh + 0.78 * lh)
            x += widths[i] + space
    return _put(lays, key, (px, pos, top, top + len(rows) * lh))


def _ink_of(win, line):
    return ink.voice_ink(line["agent"], tuple(win.rgb)) if win.duet else ink.INK


def _draw_still(p, pm, x, y, scale, alpha):
    """Palabra quieta: (x, y) = esquina del pixmap a escala 1."""
    if alpha <= 0.005:
        return
    dpr = pm.devicePixelRatio()
    p.setOpacity(min(1.0, alpha))
    p.drawPixmap(QRectF(x, y, pm.width() / dpr * scale, pm.height() / dpr * scale), pm, QRectF(pm.rect()))


def _draw_moved(p, st, win, idx, px0, avail, h, k, alpha_of, slot_bottom, lift, dpr):
    """Línea `idx` subiendo de su sitio al hueco de arriba (k 0→1), pequeña y aclarada."""
    line = win.model[idx]
    texts = [wd[2] for wd in line["words"]]
    px, pos, top, bottom = _layout(st, idx, texts, px0, avail, h)
    s = 1 + (ink.PREV_SCALE - 1) * k
    ty = slot_bottom - (bottom - top) * ink.PREV_SCALE - lift  # arriba del bloque en el hueco
    rgb = _ink_of(win, line)
    for i, (t, wend, text, bg) in enumerate(line["words"]):
        pm, _, ox, oy, _ = _word(st, text, px, rgb, dpr)
        x, b = pos[i]
        x1 = avail / 2 + (x - avail / 2) * ink.PREV_SCALE
        b1 = ty + (b - top) * ink.PREV_SCALE
        xx, bb = x + (x1 - x) * k, b + (b1 - b) * k
        _draw_still(p, pm, xx - ox * s, bb - oy * s, s, alpha_of(i, t, wend))


def _write_word(p, st, pm, bl, x, y, m, wp, bleed_a, light, dpr):
    """La palabra que suena, escrita hasta `wp`: borde suave con máscara (Alta) o recorte duro (Ligera)."""
    pw, ph = pm.width() / dpr, pm.height() / dpr
    if light:
        p.setClipRect(QRectF(x, y, m + wp * (pw - 2 * m), ph))
        _draw_still(p, pm, x, y, 1.0, 1.0)
        p.setClipping(False)
        return
    cv = st.get("canvas")  # QImage con alfa: un QPixmap puede no tenerlo y la máscara no recortaría
    if cv is None or cv.width() < pm.width() or cv.height() < pm.height() or cv.devicePixelRatio() != dpr:
        cv = QImage(max(pm.width(), cv.width() if cv else 0), max(pm.height(), cv.height() if cv else 0),
                    QImage.Format_ARGB32_Premultiplied)
        cv.setDevicePixelRatio(dpr)
        st["canvas"] = cv
    cv.fill(Qt.transparent)
    q = QPainter(cv)
    if bleed_a > 0.01:
        q.setOpacity(bleed_a)
        q.drawPixmap(QPointF(0, 0), bl)
        q.setOpacity(1.0)
    q.drawPixmap(QPointF(0, 0), pm)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    feather = 0.28 * ph  # borde húmedo del pincel
    front = m - feather + wp * (pw - 2 * m + feather)
    g = QLinearGradient(front, 0, front + feather, 0)
    g.setColorAt(0, QColor(0, 0, 0, 255))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(QRectF(0, 0, pw, ph), g)
    q.end()
    p.setOpacity(1.0)
    p.drawImage(QPointF(x, y), cv, QRectF(0, 0, pm.width(), pm.height()))


def paint(win, p, now, w, h):
    st = vistas.state(win, "ink")
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    p.drawPixmap(0, 0, _paper(st, w, h, light, dpr))
    if vistas.status(win, p, ink.INK):
        return
    pos = win.position()
    avail = w - win.reserved
    rgb = tuple(win.rgb)
    acc = ink.accent(rgb)
    px0 = ink.SIZE * h

    dt = now - win.drop_t  # drop: pincelada ancha detrás de la letra
    sweep, ba = ink.brush(dt)
    if ba > 0.005:
        bw, bh = 0.86 * avail, 0.24 * h
        pm = _brush(st, bw, bh, acc, dpr)
        x0, y0 = (avail - bw) / 2, ink.CENTER_Y * h - bh / 2
        p.save()
        p.setClipRect(QRectF(x0, y0 - bh, sweep * bw, 3 * bh))
        p.setOpacity(ba)
        p.drawPixmap(QRectF(x0, y0, bw, bh), pm, QRectF(pm.rect()))
        p.restore()

    idx = win.line_index(pos)
    cur = idx
    if idx < 0 and win.model and pos > win.model[0]["t"] - 1.5:  # la primera línea asoma como guía
        cur = 0
    line = win.model[cur] if 0 <= cur < len(win.model) else None
    start = win.lines[cur][0] if line else 0.0
    age = pos - start
    slot_bottom = ink.CENTER_Y * h - ink.LINE_H * px0 - 0.02 * h  # hueco de la línea anterior, sobre dos filas

    def dried(prev):  # opacidad de las palabras de una línea que se va: hacia PREV_ALPHA según sube
        def f(i, t, wend, prev=prev):
            a = ink.word_alpha(pos - t, wend - t)
            return a + (ink.PREV_ALPHA * a / ink.DRY - a) * prev
        return f

    if cur >= 2 and win.model[cur - 2]["words"]:  # dos atrás: ya arriba, se va subiendo un poco más
        fade = ink.older_fade(age)
        if fade > 0.01:
            _draw_moved(p, st, win, cur - 2, px0, avail, h, 1.0, lambda i, t, e: ink.PREV_ALPHA * fade,
                        slot_bottom, 0.04 * h * (1 - fade), dpr)
    if cur >= 1 and win.model[cur - 1]["words"]:
        k, fk = (ink.prev_move(age), ink.prev_fade(age)) if idx >= 0 else (1.0, 1.0)
        _draw_moved(p, st, win, cur - 1, px0, avail, h, k, dried(fk), slot_bottom, 0.0, dpr)

    if line and line["words"]:
        texts = [wd[2] for wd in line["words"]]
        px, lay, _, _ = _layout(st, cur, texts, px0, avail, h)
        ink_rgb = _ink_of(win, line)
        short = line["end"] - line["t"] < 1.0
        beat = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.2)
        live = []  # gotas de las palabras ya empezadas
        for i, (t, wend, text, bg) in enumerate(line["words"]):
            pm, bl, ox, oy, adv = _word(st, text, px, ink_rgb, dpr)
            x, b = lay[i]
            s = 0.82 if bg else 1.0  # coros: más pequeños
            xx, yy = x - ox * s + (1 - s) * adv / 2, b - oy * s
            tw, dur = pos - t, max(0.0, wend - t)
            wp = ink.write(tw, dur)
            if wp < 1.0:  # guía de lápiz debajo, aún sin escribir (entra escalonada)
                _draw_still(p, pm, xx, yy, s, ink.GHOST * ink.enter(age, i, short))
            if tw < 0:
                continue
            fresh = 1 - ink.out_cubic((tw - dur) / 0.5)  # la tinta corrida se seca con la palabra
            if wp < 1.0 and s == 1.0:
                _write_word(p, st, pm, bl, xx, yy, MARGIN * px, wp, ink.BLEED * ink.bleed(tw) * fresh * (not light), light, dpr)
            elif wp < 1.0:
                p.setClipRect(QRectF(xx, yy - 2 * px, ox * s + wp * adv * s, 5 * px))
                _draw_still(p, pm, xx, yy, s, 1.0)
                p.setClipping(False)
            else:
                if not light and fresh > 0.01:
                    _draw_still(p, bl, xx, yy, s, ink.BLEED * ink.bleed(tw) * fresh)
                _draw_still(p, pm, xx, yy, s, ink.word_alpha(tw, dur))
            live.append((i, x, b, adv * s, tw, 0 <= tw < dur))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*ink_rgb))
        for i, x, b, adv, tw, now_on in live:  # gota al empezar cada palabra; la que suena late con el golpe
            (u, dy, r), sats = ink.splash_shape(ink.seed(win.snap["title"], cur, i))
            rk, a = (1.0, 0.24) if light else ink.splash(tw)
            if a <= 0.01 or rk <= 0.01:
                continue
            cx, cy = x + u * adv, b + dy * px
            p.setOpacity(a)
            rr = r * px * rk * (1 + 0.08 * beat * now_on)
            p.drawEllipse(QPointF(cx, cy), rr, rr * 0.92)
            fly = 1.0 if light else ink.out_expo((tw - 0.02) / 0.35)
            for dx, dy2, r2 in sats:
                if fly > 0.02:
                    p.drawEllipse(QPointF(cx + dx * px * fly, cy + dy2 * px * fly), r2 * px * fly, r2 * px * fly)

    # sello del artista abajo a la derecha (sobre el dock): se estampa al empezar cada línea
    s = ink.SEAL * h
    seal = _seal(st, ink.seal_char(win.snap.get("artist", "")), acc, s, dpr)
    sc, sa = ink.stamp(age if line and line["words"] and idx >= 0 else -1)
    vistas.blit(p, seal, avail - 0.06 * w - s / 2, h * 0.88 - 0.035 * h - s / 2, sc, 0.92 * sa)
    p.setOpacity(1.0)

"""Origami (pintura): hoja con pliegues, bandada de grullas en dos alturas, tiras de papel y tarjetas de papel.

Capas: hoja lejana (paralaje ×0,28, horneada con su dorso de color para la ola del drop), grullas lejanas (×0,5),
grullas cerca (×1), tiras de papel delante (×1,3). La letra no se mueve con la cámara. Las grullas son fotogramas
de aleteo horneados; las tarjetas, un pixmap por (palabra, papel). Como mucho BAKES horneados de tarjeta por
fotograma y la línea siguiente se prehornea con lo que sobre.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPixmap, QPolygonF, QRadialGradient,
                           QTransform)

from . import arc, color, kinetic, origami, vistas
from .effects import bump, jit, smooth

WHITE, BLACK = (255, 255, 255), (0, 0, 0)
PAD_X, EAR = 0.34, 0.34  # margen lateral y esquina doblada de la tarjeta (·px)
MAX_CARDS = 90
BAKES, CRANE_BAKES = 3, 8  # horneados por fotograma (tarjetas y fotogramas de grulla)
CRANE_PX = 40  # media envergadura de la grulla horneada
FAR, MID, NEAR, FRONT = 0.28, 0.5, 1.0, 1.3  # paralaje de cada capa


def _pixmap(w, h, dpr, aa=True):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing, aa)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _shade(rgb, k):
    """Faceta: k > 0 aclara, k < 0 oscurece."""
    return color.mix(rgb, WHITE if k > 0 else BLACK, abs(k))


def _poly(p, pts, rgb, alpha=255):
    p.setBrush(QColor(*rgb, round(alpha)))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = st[key] = QFont("Bahnschrift")
        f.setFamilies(["Bahnschrift", "Segoe UI"])
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.DemiBold)
    return f


def _pad(px):
    return max(6, math.ceil(0.22 * px))  # tildes de mayúscula (ÁÉÍÓÚÑ) dentro de la tarjeta


def card_h(st, px):
    """Alto de la tarjeta: margen de tildes arriba, ascendente, descendente y medio margen abajo."""
    fm = QFontMetricsF(_font(st, px))
    return _pad(px) + fm.ascent() + fm.descent() + 0.5 * _pad(px)


def _outline(w, h, px):
    e = EAR * px
    return ((0, 0), (w - e, 0), (w, e), (w, h), (0, h))


def _card(st, text, px, face, light, dpr, force=False):
    """Tarjeta de papel horneada (Alta: facetas y pliegue en diagonal; Ligera: dos caras). None si no hay
    presupuesto en este fotograma (salvo force)."""
    cache = st.setdefault("cards", {})
    key = (text, round(px), face, light, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    w, h, e = fm.horizontalAdvance(text) + 2 * PAD_X * px, card_h(st, px), EAR * px
    pm, q = _pixmap(w, h, dpr)
    _poly(q, _outline(w, h, px), face)
    if light:
        _poly(q, ((0, h / 2), (w, h / 2), (w, h), (0, h)), _shade(face, -0.07))
    else:
        _poly(q, ((0, 0), (w - e, 0), (0, h * 0.78)), _shade(face, 0.09))
        _poly(q, ((w, e), (w, h), (w * 0.42, h)), _shade(face, -0.08))
        _poly(q, ((w, h * 0.55), (w, h), (w * 0.42, h)), _shade(face, -0.13))
    _poly(q, ((w - e, 0), (w - e, e), (w, e)), _shade(face, -0.28))  # esquina doblada: el dorso
    q.setFont(font)
    q.setPen(QColor(*origami.ink(face)))
    q.drawText(QPointF((w - fm.horizontalAdvance(text)) / 2, _pad(px) + fm.ascent()), text)
    q.end()
    if len(cache) >= MAX_CARDS:
        cache.pop(next(iter(cache)))  # la más antigua; nunca clear() entero
    cache[key] = pm
    return pm


# --- escena ---

def _paper(w, h, m, base, light, dpr):
    """Hoja con pliegues: cuadrícula de cuadrados partidos en diagonal (patrón de plegado), con margen m."""
    cell = h / (3.6 if light else 5.2)
    W, H = w + 2 * m, h + 2 * m
    pm = QPixmap(round(W * dpr), round(H * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(*base))
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing, not light)
    q.setPen(Qt.NoPen)
    cols, rows = math.ceil(W / cell), math.ceil(H / cell)
    for j in range(rows):
        for i in range(cols):
            x, y, k = i * cell, j * cell, i * 31 + j * 17
            a, b, c, d = (x, y), (x + cell, y), (x + cell, y + cell), (x, y + cell)
            tris = ((a, b, d), (b, c, d)) if (i + j) % 2 else ((a, b, c), (a, c, d))
            for t, tri in enumerate(tris):
                _poly(q, tri, _shade(base, -0.20 + 0.25 * jit(k, t)))
    if not light:  # pliegues: valle (claro) y monte (oscuro)
        for j in range(rows + 1):
            q.fillRect(QRectF(0, j * cell - 0.5, W, 1.0), QColor(255, 255, 255, 14))
        for i in range(cols + 1):
            q.fillRect(QRectF(i * cell - 0.5, 0, 1.0, H), QColor(0, 0, 0, 30))
    g = QRadialGradient(W / 2, H / 2, 0.75 * max(W, H))  # viñeta
    g.setColorAt(0.45, QColor(0, 0, 0, 0))
    g.setColorAt(1, QColor(0, 0, 0, 150))
    q.fillRect(QRectF(0, 0, W, H), g)
    q.end()
    return pm, cell


def _veil(w, h, dpr):
    """Velo de lectura detrás de la letra (elipse oscura, horneada)."""
    pm, q = _pixmap(w, h, dpr)
    g = QRadialGradient(w / 2, h / 2, w / 2)
    g.setColorAt(0, QColor(0, 0, 0, 200))
    g.setColorAt(0.6, QColor(0, 0, 0, 110))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.setTransform(QTransform().translate(w / 2, h / 2).scale(1, h / w).translate(-w / 2, -h / 2))
    q.fillRect(QRectF(-w, -w, 3 * w, 3 * w), g)
    q.end()
    return pm


def _crane_pm(st, rgb, fi, side, dpr, light):
    """Fotograma de aleteo fi de la grulla (sentido side), horneado; None si no hay presupuesto aún."""
    cache = st.setdefault("cranes", {})
    key = (rgb, fi, side, dpr, light)
    pm = cache.get(key)
    if pm is not None or st.get("cbaked", 0) >= CRANE_BAKES:
        return pm
    st["cbaked"] = st.get("cbaked", 0) + 1
    S = CRANE_PX
    f = origami.F_LO + (origami.F_HI - origami.F_LO) * fi / (origami.FRAMES - 1)
    pm, q = _pixmap(2.4 * S, 1.8 * S, dpr, not light)
    ox = 1.2 * S
    for k, pts in origami.crane(f):
        _poly(q, [(ox + x * S * side, 1.35 * S + y * S) for x, y in pts], _shade(rgb, k * 0.6))
    q.end()
    if len(cache) > 160:
        cache.pop(next(iter(cache)))
    cache[key] = pm
    return pm


def _crane(p, st, x, y, size, rgb, f, side, alpha, dpr, light, angle=0.0):
    """Grulla de media envergadura `size` px con el cuerpo en (x, y)."""
    pm = _crane_pm(st, rgb, origami.frame(f), side, dpr, light)
    if pm is None or alpha <= 0.01:
        return
    k = size / CRANE_PX
    S = CRANE_PX * k
    p.setOpacity(min(1.0, alpha))
    if angle:
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        p.drawPixmap(QRectF(-1.2 * S, -1.35 * S, 2.4 * S, 1.8 * S), pm, QRectF(pm.rect()))
        p.restore()
    else:
        p.drawPixmap(QRectF(x - 1.2 * S, y - 1.35 * S, 2.4 * S, 1.8 * S), pm, QRectF(pm.rect()))


def _flip_tiles(p, front, back, cell, dt, H, keep):
    """Ola del drop: cada faceta se voltea (escala x 1 → −1 → 1) enseñando el dorso de color.

    keep: caja de la letra en pantalla (+40 px); las facetas que la tocan no se voltean (nunca cruzan la letra).
    """
    dpr = front.devicePixelRatio()
    W = front.width() / dpr
    tr = p.transform()
    for j in range(math.ceil(H / cell)):
        for i in range(math.ceil(W / cell)):
            x, y = i * cell, j * cell
            c = origami.flip(dt, x + (H - y))
            if c >= 0.999 or (keep is not None and tr.mapRect(QRectF(x, y, cell, cell)).intersects(keep)):
                continue
            src = back if c < 0 else front
            p.fillRect(QRectF(x, y, cell, cell), QColor(0, 0, 0, round(70 * (1 - abs(c)))))  # hueco: el papel en sombra
            cw = cell * abs(c)
            if cw > 0.5:
                p.drawPixmap(QRectF(x + (cell - cw) / 2, y, cw, cell), src,
                             QRectF(x * dpr, y * dpr, cell * dpr, cell * dpr))
            x1 = x + (cell - cw) / 2
            p.fillRect(QRectF(x1, y, cw, cell), QColor(0, 0, 0, round(90 * (1 - abs(c)))))
            p.fillRect(QRectF(x1, y, 1.5, cell), QColor(255, 255, 255, round(110 * (1 - abs(c)))))  # filo del papel
            p.fillRect(QRectF(x1 + cw - 1.5, y, 1.5, cell), QColor(255, 255, 255, round(60 * (1 - abs(c)))))


def _scene(win, st, p, now, pos, w, h, A, light, pal, avail, dpr):
    """Fondo, bandada y tiras de papel. Devuelve la fuerza de la recogida del drop (para oscurecer)."""
    m = 0 if light else math.ceil(0.024 * max(w, h))
    key = (w, h, pal["bg"], light, dpr, win.reserved)
    if st.get("bg_key") != key:  # capa principal en este fotograma; el dorso de la ola, en el siguiente
        st["bg_key"] = key
        st["front"], st["cell"] = _paper(w, h, m, pal["bg"], light, dpr)
        st["back"] = None
        st["veil"] = _veil(0.92 * avail, 0.46 * h, dpr)
    elif st["back"] is None:
        st["back"] = _paper(w, h, m, pal["back"], light, dpr)[0]
    dt = now - win.drop_t
    side = max(w, h)
    dx, dy, zoom = (0.0, 0.0, 1.0) if light else arc.camera(pos, A.lift, A.beat, A.drop)
    if 0 <= dt < 0.24:
        zoom *= 1 - 0.015 * bump(dt / 0.24)  # recogida: la cámara se encoge un poco antes del golpe
    # lejos: la hoja con pliegues (y la ola de facetas en el drop)
    p.save()
    z = min(1.04, zoom)
    p.translate(w / 2 + FAR * dx * side, h / 2 + FAR * dy * side)
    if z != 1.0:
        p.scale(z, z)
    p.translate(-w / 2 - m, -h / 2 - m)
    p.drawPixmap(0, 0, st["front"])
    if 0 <= dt < origami.DROP_END + 0.2 and st["back"] is not None:
        _flip_tiles(p, st["front"], st["back"], st["cell"], dt, h + 2 * m, st.get("text_box"))
    p.restore()
    # bandada: fase acumulada por posición (pausa = quieta); el hueco instrumental va a ×0,6
    dpos = pos - st.get("ppos", pos)
    st["ppos"] = pos
    v = (0.6 + 0.8 * A.energy) * (0.7 + 0.6 * A.lift) * (0.6 if win.in_gap() else 1.0) * (1 - 0.5 * A.outro)
    if 0 < dpos < 0.1:
        st["phase"] = st.get("phase", 0.0) + dpos * v
    phase = st.get("phase", 0.0)
    near_n, far_n = origami.flock_count(A.lift, A.chorus, A.outro, light)
    pull, vis = origami.gather(dt)
    cx, cy = avail / 2, 0.45 * h
    beat = A.beat * (0.5 + 0.5 * A.lift)
    shrink, rise = 1 - 0.5 * A.outro, 0.12 * A.outro  # final: se alejan y empequeñecen
    for layer, count, depth, alpha in ((1, far_n, MID, 0.75 * A.chorus), (0, near_n, NEAR, 1.0)):
        ox, oy = depth * dx * side, depth * dy * side
        for i in range(count):
            x, y, s, sd = origami.flock(i, phase, layer)
            x, y = x * w, (y - rise) * h
            x, y = x + (cx - x) * pull, y + (cy - y) * pull
            if layer:
                rgb = color.mix(pal["bg"], pal["v2"], 0.5) if i % 2 else color.mix(pal["bg"], pal["sung"], 0.3)
            else:
                rgb = color.mix(pal["bg"], pal["v1"], 0.75) if i % 3 == 0 else color.mix(pal["bg"], pal["sung"], 0.6)
            f = origami.flap(pos * (1.0 + 0.3 * jit(i, layer)) + 0.4 * A.energy * phase, i)
            f = f * (1 - beat) + 1.2 * beat  # golpe: todas las alas arriba a la vez
            _crane(p, st, x + ox, y + oy, s * h * shrink, rgb, f, sd, alpha * vis, dpr, light)
    # momento firma: la bandada sale en V hacia arriba a la derecha
    n = origami.VEE_LIGHT if light else origami.VEE
    for i in range(n):
        at = origami.vee(dt, i, n)
        if at:
            x, y, sc, a = at
            rgb = pal["sung"] if i else color.mix(pal["sung"], pal["v1"], 0.5)
            _crane(p, st, x * avail + NEAR * dx * side, y * h + NEAR * dy * side, 0.07 * h * sc, rgb,
                   origami.flap(pos * 2.6, i), 1, a, dpr, light, -12.0)
    # delante: tiras de papel que caen girando
    count = origami.STRIPS_LIGHT if light else round(origami.STRIPS + 4 * A.chorus)
    p.setOpacity(1.0)
    fx, fy = FRONT * dx * side, FRONT * dy * side
    for k in range(round(count * (1 - 0.6 * A.outro))):
        x, y, rot, wd = origami.strip(k, phase)
        rgb = pal["v2"] if k % 2 else pal["v1"]
        if wd < 0:
            rgb = _shade(rgb, -0.35)  # el dorso
        r = (0.018 + 0.010 * jit(k, 6)) * h  # cuadrado de papel plegado por la diagonal que gira al caer
        sx = r * max(0.12, abs(wd))
        a = 0.3 if 0.3 < y < 0.8 else 0.6  # sobre la letra, apenas
        p.save()
        p.translate(x * w + fx, y * h + fy)
        p.rotate(rot)
        _poly(p, ((-sx, -r), (sx, -r), (-sx, r)), rgb, 255 * a)
        _poly(p, ((sx, -r), (sx, r), (-sx, r)), _shade(rgb, -0.25), 255 * a)
        p.restore()
    gath = bump(dt / 0.24) if 0 <= dt < 0.24 else 0.0
    dark = 0.26 * (1 - A.lift) + 0.3 * A.outro + 0.15 * gath  # estrofa en penumbra; el final se apaga
    if dark > 0.01:
        p.setOpacity(1.0)
        p.fillRect(QRectF(0, 0, w, h), QColor(*origami.NIGHT, round(255 * min(0.6, dark))))


# --- letra ---

def _index(win, st):
    """Líneas con palabras (los huecos no cuentan): (índices del modelo, inicios, finales)."""
    model = getattr(win, "model", None) or []
    key = id(model), len(model)
    if st.get("index_key") != key:
        idxs = [i for i, ln in enumerate(model) if ln["words"]]
        times = [model[i]["t"] for i in idxs]
        ends = []
        for k, i in enumerate(idxs):
            e = model[i].get("end") or 0.0
            nxt = times[k + 1] if k + 1 < len(times) else times[k] + 6.0
            ends.append(e if e > times[k] else nxt)
        st["index_key"], st["index"] = key, (idxs, times, ends)
    return st["index"]


def _line(win, st, li, w, h, pal, dpr):
    """Composición de la línea li del modelo, una vez: tamaño, filas sin huérfanas, sitio y tiempos."""
    lines = st.setdefault("lines", {})
    avail = w - win.reserved
    key = (li, w, h, win.reserved, dpr, pal["v1"], pal["v2"])
    out = lines.get(key)
    if out is not None:
        return out
    line = win.model[li]
    words = line["words"]
    texts = [x[2] for x in words]
    scale = [0.72 if x[3] else 1.0 for x in words]
    maxw = origami.FIT * avail
    px = origami.SIZE * h
    while True:  # 2 filas como mucho y sin huérfana; si no, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [(fm.horizontalAdvance(t) + 2 * PAD_X * px) * s for t, s in zip(texts, scale)]
        space = 0.2 * px
        rows = origami.split(widths, space, maxw)
        if rows is not None or px <= origami.MIN_SIZE * h:
            break
        px = max(origami.MIN_SIZE * h, px * 0.92)
    if rows is None:
        rows = kinetic.wrap(widths, space, maxw)
    ch = card_h(st, px)
    lh = min(1.10 * ch, 0.62 * h / len(rows))
    fit = min(1.0, lh / (1.10 * ch))
    top = origami.CENTER * h - lh * len(rows) / 2
    n = len(words)
    cards, k = [None] * n, 0
    for r, row in enumerate(rows):
        sizes = [min(1.0, maxw / widths[i]) * fit for i in row]
        total = sum(widths[i] * s for i, s in zip(row, sizes)) + space * fit * (len(row) - 1)
        x = (avail - total) / 2
        for j, (i, s) in enumerate(zip(row, sizes)):
            cw = widths[i] * s
            t, e = words[i][0], words[i][1]
            nxt = words[i + 1][0] if i + 1 < n else line.get("end") or t + 1.0
            end = min(e if e > t else nxt, t + 2.0)
            step = (j - (len(row) - 1) / 2) * 0.05 * px * fit  # escalera en diagonal, muy leve
            cards[i] = {"text": texts[i], "x": x + cw / 2, "y": top + lh * (r + 0.5) + step,
                        "s": scale[i] * s, "t": t, "end": max(end, t + 0.08), "delay": origami.delay(k, n), "cw": cw}
            x += cw + space * fit
            k += 1
    out = {"px": px, "cards": cards, "face": pal.get(line.get("agent"), pal["v1"]), "avail": avail,
           "rows_h": lh * len(rows)}
    if len(lines) >= 8:
        lines.pop(next(iter(lines)))
    lines[key] = out
    return out


def _blank(p, x0, top, cw, ch, hh, face, alpha):
    """Tarjeta sin letra a medio abrir: mitad de arriba de frente y la de abajo aún girando (en sombra)."""
    p.setOpacity(alpha)
    half = ch / 2
    _poly(p, ((x0, top), (x0 + cw, top), (x0 + cw, top + half), (x0, top + half)), face)
    low = max(0.0, hh - half)
    if low > 0.5:
        _poly(p, ((x0, top + half), (x0 + cw, top + half), (x0 + cw, top + half + low), (x0, top + half + low)),
              _shade(face, -0.45 * (1 - low / half)))


def _card_draw(p, pm, x, top, cw, hh, alpha):
    p.setOpacity(alpha)
    p.drawPixmap(QRectF(x, top, cw, hh), pm, QRectF(pm.rect()))


def _new_line(win, st, p, L, a, show, pos, light, dpr, pal):
    """La línea que suena: despliegue en ola, anticipación, cara de color que se abre, levantado y enfriado."""
    if a <= 0.004:
        return
    px = L["px"]
    ch0 = card_h(st, px)
    top_card = None
    for c in L["cards"]:
        if c is None:
            continue
        sy = origami.hinge(pos - show - c["delay"])
        if sy is None:
            continue
        tw, dur = pos - c["t"], c["end"] - c["t"]
        item = (c, sy, tw, dur)
        if 0 <= tw < dur + 0.1:  # la que suena, la última (encima); la anterior se pinta ya
            item, top_card = top_card, item
        if item:
            _card_one(st, p, L, item, a, px, ch0, light, dpr, pal)
    if top_card:
        _card_one(st, p, L, top_card, a, px, ch0, light, dpr, pal)


def _card_one(st, p, L, item, a, px, ch0, light, dpr, pal):
    c, sy, tw, dur = item
    dip, sc = origami.anticipate(tw)
    wipe, up, cool = origami.activate(tw, dur)
    s = c["s"] * sc * (1 + 0.05 * up)
    pend = _card(st, c["text"], px, pal["pending"], light, dpr, force=tw > -0.6)
    dpr_pm = pend.devicePixelRatio() if pend is not None else dpr
    cw = (pend.width() / dpr_pm if pend is not None else 2 * PAD_X * px) * s
    ch = ch0 * s
    x0 = c["x"] - cw / 2
    top = c["y"] - ch / 2 + dip * px - 0.10 * px * up
    k = (sy - 0.6) / 0.4
    off = px * (0.06 + 0.10 * up) * c["s"] * max(0.0, min(1.0, k))  # la sombra dura se alarga al abrirse
    hh = ch * sy
    if off > 0.5:
        p.setOpacity(a)
        _poly(p, [(x0 + x + off, top + y * sy + off) for x, y in _outline(cw, ch, px * s)], BLACK, 105)
    if sy < origami.TEXT_AT or pend is None:  # aún sin letra: nunca texto aplastado
        _blank(p, x0, top, cw, ch, hh, pal["pending"], a)
        return
    cur = _card(st, c["text"], px, L["face"], light, dpr, force=tw > -origami.PRE) if wipe > 0 or tw > -0.3 else None
    sung = _card(st, c["text"], px, pal["sung"], light, dpr, force=True) if cool > 0 else None
    if cool >= 1 and sung is not None:
        _card_draw(p, sung, x0, top, cw, hh, a)
        return
    _card_draw(p, pend, x0, top, cw, hh, a)
    if cur is not None and wipe > 0:  # la cara de color se despliega desde la esquina doblada (derecha → izquierda)
        p.save()
        edge = x0 + cw * (1 - wipe)
        p.setClipRect(QRectF(edge, top - 2, cw * wipe + 2, hh + 4))
        _card_draw(p, cur, x0, top, cw, hh, a)
        p.restore()
        if wipe < 1:
            p.setOpacity(a)
            p.fillRect(QRectF(edge - 1.5, top, 3, hh), QColor(255, 255, 255, 170))  # el pliegue que avanza
    if sung is not None and cool > 0:
        _card_draw(p, sung, x0, top, cw, hh, a * cool)


def _old_line(st, p, L, a, pos, light, dpr, pal):
    """La línea que se va: toda a la vez, cada tarjeta se pliega hacia arriba; la letra se va antes del pliegue."""
    if a <= 0.004:
        return
    px = L["px"]
    ch0 = card_h(st, px)
    sy = origami.fold_out(a)
    cache = st.get("cards", {})
    for c in L["cards"]:
        if c is None:
            continue
        tw, dur = pos - c["t"], c["end"] - c["t"]
        face = pal["sung"] if tw >= dur else L["face"] if tw >= 0 else pal["pending"]
        pm = cache.get((c["text"], round(px), face, light, dpr))  # ya horneada: nunca una nueva en el cambio
        if pm is None:
            pm = cache.get((c["text"], round(px), pal["pending"], light, dpr))
            face = pal["pending"]
        s = c["s"]
        cw = (pm.width() / pm.devicePixelRatio() if pm is not None else 2 * PAD_X * px) * s
        ch = ch0 * s
        x0, top = c["x"] - cw / 2, c["y"] - ch / 2
        hh = ch * sy
        if pm is not None:  # se pliega hasta el 60 % con la letra a la vista mientras se apaga (sin barras vacías)
            _card_draw(p, pm, x0, top, cw, hh, a)


def _old_cranes(st, p, L, age, h, pos, light, dpr, pal):
    """De cada tarjeta que se pliega sale una grulla de papel que se une a la bandada (decoración)."""
    fly = origami.leave_fly(age)
    if fly is None:
        return
    px = L["px"]
    for i, c in enumerate(L["cards"]):
        if c is None or (light and i % 2):
            continue
        sd = -1 if c["x"] < L["avail"] / 2 else 1
        dx, dy, sc, ang = origami.arc_path(fly, i, sd)
        size = 0.5 * px * sc * c["s"] * (0.6 + 0.4 * min(1.0, fly / 0.25))
        a = 0.75 * min(1.0, fly / 0.08) * (1 - fly ** 2)
        _crane(p, st, c["x"] + dx * h, c["y"] + dy * h, size, color.mix(pal["sung"], L["face"], 0.3),
               origami.flap(pos * 3.0, i), sd, a, dpr, light, ang)


def _prebake(st, L, light, dpr, pal):
    """Con lo que sobre del presupuesto, las tarjetas de la línea siguiente (pendiente y la primera en color)."""
    for c in L["cards"]:
        if c is not None:
            _card(st, c["text"], L["px"], pal["pending"], light, dpr)
    first = next((c for c in L["cards"] if c is not None), None)
    if first:
        _card(st, first["text"], L["px"], L["face"], light, dpr)


def _solo(p, s, w, h, avail, pal, light):
    """Sin letra: carátula en una tarjeta de papel con la esquina doblada y detrás un abanico de tiras plegadas."""
    side = min(0.27 * h, 0.30 * avail)
    pm = s.cover(round(side))
    k = 1 + 0.02 * s.beat
    side *= k
    cx, cy = avail / 2, 0.24 * h
    p.save()
    p.setPen(Qt.NoPen)
    p.setRenderHint(QPainter.Antialiasing)
    p.setOpacity(s.level)
    n = 11 if light else 22
    spread = math.radians(100 + 130 * s.energy)
    base_y = cy + 0.30 * side
    for i, v in enumerate(s.levels(n)):  # abanico: más energía, más abierto; cada tira crece con su nivel
        a0 = -math.pi / 2 - spread / 2 + spread * i / n
        a1 = a0 + spread / n
        r = side * (0.78 + 0.42 * v)
        am = (a0 + a1) / 2
        tip = (cx + r * 1.04 * math.cos(am), base_y + r * 1.04 * math.sin(am))
        for edge, shade in ((a0, 0.12), (a1, -0.28)):  # dos caras: el pliegue
            _poly(p, [(cx, base_y), (cx + r * math.cos(edge), base_y + r * math.sin(edge)), tip],
                  _shade(pal["v1"] if i % 2 else pal["sung"], shade), 235)
    m, ear = 0.055 * side, 0.17 * side
    x0, y0 = cx - side / 2 - m, cy - side / 2 - m
    x1, y1 = cx + side / 2 + m, cy + side / 2 + m
    _poly(p, [(x0 + 5, y0 + 7), (x1 + 5, y0 + 7), (x1 + 5, y1 + 7), (x0 + 5, y1 + 7)], BLACK, 90)
    _poly(p, [(x0, y0), (x1 - ear, y0), (x1, y0 + ear), (x1, y1), (x0, y1)], pal["sung"])
    p.save()
    clip = QPainterPath()
    clip.addPolygon(QPolygonF([QPointF(cx - side / 2, cy - side / 2), QPointF(x1 - ear - m * 0.4, cy - side / 2),
                               QPointF(cx + side / 2, y0 + ear + m * 0.4), QPointF(cx + side / 2, cy + side / 2),
                               QPointF(cx - side / 2, cy + side / 2)]))
    p.setClipPath(clip)
    p.drawPixmap(QRectF(cx - side / 2, cy - side / 2, side, side), pm, QRectF(pm.rect()))
    p.restore()
    _poly(p, [(x1 - ear, y0), (x1 - ear, y0 + ear), (x1, y0 + ear)], _shade(pal["sung"], -0.22))
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "origami")
    st["baked"] = st["cbaked"] = 0
    light = win.quality.light
    pal_key = (tuple(win.rgb), tuple(tuple(c) for c in (win.snap or {}).get("palette") or ()))
    if st.get("pal_key") != pal_key:
        st["pal_key"] = pal_key
        second = color.duet(list(pal_key[1]), origami.NIGHT) if pal_key[1] else None
        st["pal"] = origami.palette(*origami.tones(tuple(win.rgb), second))
    pal = st["pal"]
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setPen(Qt.NoPen)
    p.setOpacity(1.0)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    _scene(win, st, p, now, pos, w, h, A, light, pal, avail, dpr)
    p.setOpacity(1.0)
    idxs, times, ends = _index(win, st)
    o, a_old, n, a_new = origami.cross(times, ends, pos)
    nxt = n + 1 if n >= 0 else 0
    if nxt < len(times) and pos > times[nxt] - 2.0 and win.lines:  # también en el instrumental
        _prebake(st, _line(win, st, idxs[nxt], w, h, pal, dpr), light, dpr, pal)
    msg = color.legible(pal["v1"], pal["bg"])
    if vistas.status(win, p, msg):
        return
    if n < 0 and times and pos > times[0] - 0.6:  # la primera asoma un poco antes
        n, a_new = 0, smooth((pos - times[0] + 0.6) / 0.25)
    if n < 0:
        return win._message(p, "♪", rgb=msg)
    fade = arc.seek_fade(st, pos)
    if fade < 1.0:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * fade
    show = arc.cross_start(ends[o], times[n]) + arc.SHOW * arc.OUT if o >= 0 else times[0] - 0.6
    Ln = _line(win, st, idxs[n], w, h, pal, dpr)
    cs = [c for c in Ln["cards"] if c is not None]
    if cs:  # caja de la letra (+40 px): la ola del drop no la cruza (se usa en el fotograma siguiente)
        ch = card_h(st, Ln["px"])
        st["text_box"] = QRectF(min(c["x"] - c["cw"] / 2 for c in cs) - 40, min(c["y"] for c in cs) - ch / 2 - 40,
                                max(c["x"] + c["cw"] / 2 for c in cs) - min(c["x"] - c["cw"] / 2 for c in cs) + 80,
                                max(c["y"] for c in cs) - min(c["y"] for c in cs) + ch + 80)
    vistas.blit(p, st["veil"], avail / 2, origami.CENTER * h, max(1.0, Ln["rows_h"] / (0.30 * h)),
                min(1.0, 0.45 + 0.25 * A.lift))
    s = vistas.solo(win, now)
    if s:
        _solo(p, s, w, h, avail, pal, light)
    if o >= 0:
        Lo = _line(win, st, idxs[o], w, h, pal, dpr)
        _old_line(st, p, Lo, a_old, pos, light, dpr, pal)
        _old_cranes(st, p, Lo, pos - arc.cross_start(ends[o], times[n]) - 0.06, h, pos, light, dpr, pal)
    _new_line(win, st, p, Ln, a_new, show, pos, light, dpr, pal)
    p.setOpacity(1.0)

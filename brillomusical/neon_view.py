"""Neón (pintura): rótulo de neón sobre una pared de ladrillo, con un marco y una flecha de tubo que se encienden
en el estribillo y un suelo mojado que refleja la línea entera. Cada palabra se enciende como un tubo.

Orden: pared (iluminada por el rótulo) → tubos decorativos → suelo y reflejo → halos → tubos de la letra →
destello del suelo → motas delanteras. Momento firma del drop: «apagón y reencendido».
"""
import math
import zlib

from PySide6.QtCore import QPointF, QRectF, Qt, QLineF
from PySide6.QtGui import (QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from . import arc, color, effects, layout, lyrics, neon, vistas

BAKES = 3
M = 0.03
WHITE = (255, 255, 255)
WALL = (16, 11, 13)  # ladrillo oscuro (L ≈ 0,06)


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr, fill=Qt.transparent):
    pm = QPixmap(max(1, math.ceil(w * dpr)), max(1, math.ceil(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(fill)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _hash(i, s=0):
    return ((i * 2654435761 + s * 40503 + 12345) >> 7 & 1023) / 1023


def wall_rgb(tint):
    """Color medio de la pared (el que hay detrás de la letra): para comprobar contrastes."""
    return color.mix(WALL, tint, 0.06)


# --- escena (horneada) ---

def _wall(w, h, avail, tint, dpr, margin, lit):
    """Pared de ladrillo con viñeta y suelo mojado. lit: la misma pared iluminada por el rótulo (solo la luz)."""
    mx, my = (M * w, M * h) if margin else (0.0, 0.0)
    W, H = w + 2 * mx, h + 2 * my
    hy = neon.HORIZON * h + my
    pm, q = _pixmap(W, H, dpr, Qt.transparent if lit else QColor(*WALL))
    bh = 0.034 * h
    bw = 2.3 * bh
    base = wall_rgb(tint)
    rows = int(hy / bh) + 1
    for r in range(rows):
        off = (bw / 2) * (r % 2)
        n = int(W / bw) + 2
        for c in range(n):
            k = _hash(r * 131 + c, 1)
            if lit:
                col, a = color.mix(tint, WHITE, 0.15), 55 + 50 * k
            else:
                col, a = color.mix(base, (0, 0, 0), 0.35 * k), 255
            q.setBrush(_c(col, a))
            q.drawRect(QRectF(c * bw - off + 1.5, r * bh + 1.5, bw - 3, bh - 3))
    if lit:  # la luz del rótulo cae desde el centro del letrero
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QRadialGradient(avail / 2 + mx, 0.42 * h + my, 0.62 * w)
        g.setColorAt(0, QColor(0, 0, 0, 255))
        g.setColorAt(0.5, QColor(0, 0, 0, 110))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        q.fillRect(QRectF(0, 0, W, H), g)
        q.setCompositionMode(QPainter.CompositionMode_Clear)  # el suelo no lo ilumina la pared
        q.fillRect(QRectF(0, hy, W, H - hy), QColor(0, 0, 0, 0))
        q.end()
        return pm
    floor = QLinearGradient(0, hy, 0, H)  # asfalto mojado: brillo junto a la pared que se pierde hacia delante
    floor.setColorAt(0, _c(color.mix((8, 8, 11), tint, 0.10)))
    floor.setColorAt(0.35, _c((6, 6, 9)))
    floor.setColorAt(1, _c((3, 3, 5)))
    q.fillRect(QRectF(0, hy, W, H - hy), floor)
    q.fillRect(QRectF(0, hy - 2, W, 3), _c(color.mix((10, 10, 12), tint, 0.25)))  # zócalo
    v = QRadialGradient(W / 2, 0.45 * H, 0.75 * math.hypot(W, H) / 2)  # viñeta
    v.setColorAt(0.55, QColor(0, 0, 0, 0))
    v.setColorAt(1, QColor(0, 0, 0, 200))
    q.fillRect(QRectF(0, 0, W, H), v)
    q.end()
    return pm


def _frame_geo(w, h, avail, mx, my):
    """Marco y flecha decorativos (en coordenadas del pixmap con margen)."""
    x0, x1 = 0.07 * avail + mx, 0.93 * avail + mx
    y0, y1 = 0.19 * h + my, neon.HORIZON * h - 0.035 * h + my
    frame = QPainterPath()
    frame.addRoundedRect(QRectF(x0, y0, x1 - x0, y1 - y0), 0.03 * h, 0.03 * h)
    ay = 0.105 * h + my
    ax0, ax1 = 0.60 * avail + mx, 0.86 * avail + mx
    arrow = QPainterPath()
    arrow.moveTo(ax1, ay)
    arrow.lineTo(ax0, ay)
    arrow.moveTo(ax0 + 0.035 * h, ay - 0.03 * h)
    arrow.lineTo(ax0, ay)
    arrow.lineTo(ax0 + 0.035 * h, ay + 0.03 * h)
    for k in range(3):  # bombillas de persecución de la flecha
        arrow.addEllipse(QPointF(ax1 - (0.15 + 0.3 * k) * (ax1 - ax0), ay - 0.045 * h), 0.006 * h, 0.006 * h)
    return frame, arrow, (x0, y0, x1, y1), (ax0, ay, ax1)


def _deco(w, h, avail, tint, second, dpr, margin, on):
    """Tubos decorativos: apagados (cristal oscuro) o encendidos (resplandor y núcleo blanco)."""
    mx, my = (M * w, M * h) if margin else (0.0, 0.0)
    pm, q = _pixmap(w + 2 * mx, h + 2 * my, dpr)
    frame, arrow, _, _ = _frame_geo(w, h, avail, mx, my)
    q.setBrush(Qt.NoBrush)
    for path, rgb in ((frame, tint), (arrow, second)):
        if on:
            for wd, a in ((22, 18), (12, 40), (6, 120)):
                q.setPen(QPen(_c(rgb, a), wd, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                q.drawPath(path)
            q.setPen(QPen(_c(color.mix(rgb, WHITE, 0.7)), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        else:
            q.setPen(QPen(_c(color.mix(rgb, (20, 20, 24), 0.7), 150), 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            q.drawPath(path)
            q.setPen(QPen(_c(WHITE, 26), 1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))  # brillo del cristal
        q.drawPath(path)
    q.end()
    return pm


def _deco_strips(w, h, avail, margin):
    """Zonas del pixmap decorativo con algo dibujado (el resto es transparente: no se vuelca)."""
    mx, my = (M * w, M * h) if margin else (0.0, 0.0)
    _, _, (x0, y0, x1, y1), (ax0, ay, ax1) = _frame_geo(w, h, avail, mx, my)
    g = 14
    return [QRectF(x0 - g, y0 - g, x1 - x0 + 2 * g, 2 * g), QRectF(x0 - g, y1 - g, x1 - x0 + 2 * g, 2 * g),
            QRectF(x0 - g, y0 + g, 2 * g, y1 - y0 - 2 * g), QRectF(x1 - g, y0 + g, 2 * g, y1 - y0 - 2 * g),
            QRectF(ax0 - g, ay - 0.06 * h - g, ax1 - ax0 + 2 * g, 0.09 * h + 2 * g)]


def _glow(rgb):
    pm, q = _pixmap(64, 64, 1)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(color.mix(rgb, WHITE, 0.5), 220))
    g.setColorAt(0.4, _c(rgb, 110))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 64, 64), g)
    q.end()
    return pm


def _build(win, st, w, h, avail, tint, second, light, dpr):
    """Hornea la escena repartida: la pared en el primer fotograma; su luz y los tubos en los siguientes."""
    key = (w, h, avail, tint, second, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["wall"] = _wall(w, h, avail, tint, dpr, not light, False)
        st["lit"] = st["deco_off"] = st["deco_on"] = None
        st["strips"] = _deco_strips(w, h, avail, not light)
        st["glow"], st["glow2"] = _glow(tint), _glow(second)
    elif st["lit"] is None:
        st["lit"] = _wall(w, h, avail, tint, dpr, not light, True)
    elif st["deco_off"] is None:
        st["deco_off"] = _deco(w, h, avail, tint, second, dpr, not light, False)
    elif st["deco_on"] is None:
        st["deco_on"] = _deco(w, h, avail, tint, second, dpr, not light, True)


def _strips(p, pm, rects, x, y):
    """Vuelca solo las zonas con tubo del pixmap decorativo, desplazado (x, y)."""
    dpr = pm.devicePixelRatio()
    for r in rects:
        p.drawPixmap(r.translated(x, y), pm, QRectF(r.x() * dpr, r.y() * dpr, r.width() * dpr, r.height() * dpr))


# --- letra ---

def word_pms(win, st, text, px, rgb, force=False):
    """(cristal apagado, tubo de color, núcleo casi blanco, margen x, margen y) de una palabra, horneados juntos.

    Margen vertical max(6, 0,22·px): las tildes de las mayúsculas no se cortan."""
    dpr = win.devicePixelRatioF()
    key = (text, round(px), rgb, dpr)
    cache = st.setdefault("pms", {})
    out = cache.get(key)
    if out is not None or (not force and st.get("baked", 0) >= BAKES):
        return out
    st["baked"] = st.get("baked", 0) + 1
    font = win._font(px, False, "neon")
    fm = QFontMetricsF(font)
    pad, padx = max(6, math.ceil(0.22 * px)), math.ceil(0.08 * px)
    adv, fh = fm.horizontalAdvance(text), fm.height()
    path = QPainterPath()
    path.addText(QPointF(padx, pad + fm.ascent()), font, text)
    pms = []
    for kind in ("glass", "tube", "core"):
        pm, q = _pixmap(adv + 2 * padx, fh + 2 * pad, dpr)
        if kind == "glass":  # cristal del tubo apagado: solo el contorno
            q.strokePath(path, QPen(_c(color.mix(rgb, WHITE, 0.4)), max(1.2, 0.035 * px), Qt.SolidLine, Qt.RoundCap,
                                    Qt.RoundJoin))
        else:
            q.fillPath(path, _c(rgb if kind == "tube" else color.mix(WHITE, rgb, 0.15)))
        q.end()
        pms.append(pm)
    out = (*pms, padx, pad)
    while len(cache) >= 120:
        cache.pop(next(iter(cache)))
    cache[key] = out
    return out


def _ends(win, st):
    """Inicios y fines de todas las líneas, una vez por letra (las vacías acaban donde empiezan)."""
    c = st.get("ends")
    if c is None or c[0] is not win.lines:
        times = [t for t, _ in win.lines]
        ends = []
        for i, (t, text) in enumerate(win.lines):
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            m = win.model[i] if i < len(win.model) else None
            if not lyrics.words(text):
                ends.append(t)
            elif m and m.get("end", 0) > t:
                ends.append(m["end"])
            else:
                ends.append(nxt)
        c = st["ends"] = (win.lines, times, neon.cross_ends(times, ends))
    return c[1], c[2]


def _stutters(win):
    """Tartamudeos de toda la canción, de una vez (el límite de 0,35 s vale también entre líneas)."""
    st = win.kin.get("neon_st")
    if st is None:
        st, last = [], None
        for j in range(len(win.lines)):
            ts = lyrics.word_times(win.lines, j) if lyrics.words(win.lines[j][1]) else []
            st.append(neon.stutters(ts, last))
            last = next((t for t, on in zip(reversed(ts), reversed(st[-1])) if on), last)
        win.kin["neon_st"] = st
    return st


def _line(win, st, idx, w, h, avail, base, dpr):
    """Composición de la línea idx, una vez: palabras, tamaño, cajas y tiempos."""
    key = ("line", idx, w, h, avail, base, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k and k[0] == "line"]
    if len(old) > 4:  # solo las vecinas (nunca clear(): la que sale sigue en pantalla)
        for k in old:
            if abs(k[1] - idx) > 2:
                del st[k]
    words = [x.upper() for x in lyrics.words(win.lines[idx][1])]
    model = win.model[idx] if idx < len(win.model) else None
    tint = neon.tube(win._voice(model["agent"]) if model else tuple(win.rgb))
    chorus = layout.stanza_of(win.groups, idx) in getattr(win, "chorus", set()) if win.groups else False
    if chorus:
        tint = neon.accent(tint)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times_, ends_ = _ends(win, st)
    end = ends_[idx] if words else times_[idx]
    times += [end] * (len(words) - len(times))
    px = neon.SIZE * h
    maxw = 0.80 * avail
    while True:
        fm = QFontMetricsF(win._font(px, False, "neon"))
        widths = [fm.horizontalAdvance(x) * (0.8 if b else 1.0) for x, b in zip(words, bgs)]
        space = 0.32 * px
        rows = neon.rows(widths, space, maxw) if words else []
        if rows is not None or px <= neon.SIZE_MIN * h:
            break
        px *= 0.88
    if rows is None:  # ni al mínimo: palabras enormes, una por fila y encogidas
        rows = [[i] for i in range(len(words))][:3]
    fh = fm.height()
    pad, padx = max(6, math.ceil(0.22 * px)), math.ceil(0.08 * px)
    lh = 1.12 * px
    cy = 0.42 * h
    rects = [None] * len(words)
    for r, row in enumerate(rows):
        rw = sum(widths[i] for i in row) + space * (len(row) - 1)
        x = (avail - rw) / 2
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            s = (0.8 if bgs[i] else 1.0) * min(1.0, maxw / max(1.0, widths[i]))
            ww = widths[i] / (0.8 if bgs[i] else 1.0) * s
            rects[i] = QRectF(x + (widths[i] - ww) / 2 - padx * s, mid - fh * s / 2 - pad * s, ww + 2 * padx * s,
                              (fh + 2 * pad) * s)
            x += widths[i] + space
    stut = _stutters(win)
    sts = stut[idx] if idx < len(stut) and len(stut[idx]) == len(words) else neon.stutters(times)
    wends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 1.5) for i in range(len(times))]
    out = st[key] = {"words": words, "px": px, "rects": rects, "times": times, "ends": wends, "bgs": bgs,
                     "tint": tint, "stut": sts, "end": end, "seed": zlib.crc32(f"{idx}".encode())}
    return out


def _levels(L, pos, dt, strength, vis_lit):
    """Brillo de cada palabra (0..1) con el drop: apagón, parpadeos y todas encendidas a la vez."""
    bo, re = neon.blackout(dt, strength), neon.relight(dt, strength)
    out = []
    for i, t in enumerate(L["times"]):
        b = neon.brightness(pos - t, L["ends"][i] - t, L["stut"][i])
        b = max(b, re) * bo
        out.append(b * (0.6 if L["bgs"][i] else 1.0) * vis_lit)
    return out


def _draw_line(win, st, p, L, lv, vis, enter, beat, boost, light, force, pos, ghost=0.0):
    """Halos, cristal, tubo y núcleo de cada palabra de la línea L."""
    got = [word_pms(win, st, x, L["px"], L["tint"], force=force) for x in L["words"]]
    tint = L["tint"]
    core = color.mix(WHITE, tint, 0.15)
    for i, g in enumerate(got):  # halos: corto e intenso; en Alta, además uno largo en la que suena
        if g is None or L["rects"][i] is None or lv[i] < 0.04:
            continue
        r = L["rects"][i]
        tw = pos - L["times"][i]
        active = 0 <= tw < L["ends"][i] - L["times"][i]
        k = (1 + 0.25 * beat) if active else 1.0
        win.finish.draw_bloom(p, g[1], r, tint, 1.6 * lv[i] ** 1.5 * k * boost * vis)
        if active and not light:
            hot = 1 - effects.out_cubic(tw / 0.25)  # recién encendido: el halo sale blanco y se tiñe
            if hot > 0.02:
                win.finish.draw_bloom(p, g[2], r, core, 1.1 * hot * vis)
            win.finish.draw_bloom(p, g[1], r, tint, 0.6 * lv[i] * k * boost * vis, 1.8)
    for i, g in enumerate(got):
        if g is None or L["rects"][i] is None:
            continue
        r = L["rects"][i]
        glass = neon.GLASS * enter[i] * max(vis * (1 - min(1.0, 1.5 * lv[i])), ghost)  # ghost: tubo apagado
        if glass > 0.01:
            p.setOpacity(glass)
            p.drawPixmap(r, g[0], QRectF(g[0].rect()))
        if lv[i] > 0.01:
            p.setOpacity(min(1.0, 1.6 * lv[i]) * vis)
            p.drawPixmap(r, g[1], QRectF(g[1].rect()))
            if lv[i] > 0.45:
                p.setOpacity(min(1.0, (lv[i] - 0.45) / 0.55) ** 1.5 * vis)
                p.drawPixmap(r, g[2], QRectF(g[2].rect()))
    p.setOpacity(1.0)


def _reflection(win, st, p, lines, w, h, pos, now, light):
    """Suelo mojado: la línea entera volteada, a 0,22, con ondulado de 2 px por franjas (Alta)."""
    hy = neon.HORIZON * h
    rh = int(h - hy)
    if rh < 8:
        return
    if light:
        p.save()
        p.translate(0, 2 * hy)
        p.scale(1, -1)
        for L, lv, vis, enter in lines:
            for i, x in enumerate(L["words"]):
                g = st.get("pms", {}).get((x, round(L["px"]), L["tint"], win.devicePixelRatioF()))
                r = L["rects"][i]
                if g is None or r is None:
                    continue
                a = max(min(1.0, 1.6 * lv[i]), 0.5 * neon.GLASS * enter[i]) * vis * 0.22
                p.setOpacity(a)
                p.drawPixmap(r, g[1] if lv[i] > 0.01 else g[0], QRectF(g[0].rect()))
        p.restore()
        p.setOpacity(1.0)
        return
    sw = max(1, w // 2)
    refl = st.get("refl")
    if refl is None or refl.width() != sw or refl.height() != rh:
        refl = st["refl"] = QPixmap(sw, rh)
    refl.fill(Qt.transparent)
    q = QPainter(refl)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    q.scale(sw / w, -1)
    q.translate(0, -hy)
    for L, lv, vis, enter in lines:
        for i, x in enumerate(L["words"]):
            g = st.get("pms", {}).get((x, round(L["px"]), L["tint"], win.devicePixelRatioF()))
            r = L["rects"][i]
            if g is None or r is None:
                continue
            if lv[i] > 0.04:
                win.finish.draw_bloom(q, g[1], r, L["tint"], 1.4 * lv[i] * vis)
                q.setOpacity(min(1.0, 1.6 * lv[i]) * vis)
                q.drawPixmap(r, g[1], QRectF(g[1].rect()))
            else:
                q.setOpacity(neon.GLASS * vis * enter[i])
                q.drawPixmap(r, g[0], QRectF(g[0].rect()))
    q.resetTransform()
    q.setOpacity(1.0)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)  # se pierde hacia delante
    fade = QLinearGradient(0, 0, 0, rh)
    fade.setColorAt(0, QColor(0, 0, 0, 255))
    fade.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(refl.rect(), fade)
    q.end()
    p.setOpacity(0.42)
    age = now - win.beat_t
    low = max((r.bottom() for L, *_ in lines for r in L["rects"] if r is not None), default=hy)
    y0 = max(0, int(hy - low - 0.06 * h)) // 6 * 6  # arriba del reflejo no hay nada: esas franjas no se vuelcan
    for y in range(y0, rh, 6):
        dx = neon.ripple(y, pos, age) * (0.3 + 0.7 * y / rh)
        p.drawPixmap(QRectF(dx, hy + y, w, 6), refl, QRectF(0, y, sw, 6))
    p.setOpacity(1.0)


def _motes(st, p, w, h, pos, A, level, light, cam):
    """Motas de vapor que suben del suelo delante (paralaje 1,3); brillan con el rótulo."""
    g = st.get("glow")
    if g is None:
        return
    n = 4 if light else 14
    hy = neon.HORIZON * h
    for i in range(n):
        sp = 0.02 + 0.03 * _hash(i, 61)
        t = (_hash(i, 62) + pos * sp * (0.6 + 0.8 * A.energy)) % 1.0
        x = (_hash(i, 63) * 1.1 - 0.05) * w + 1.3 * cam[0] + 0.02 * w * math.sin(pos * 0.7 + i)
        y = hy + 0.25 * h - t * 0.55 * h + 1.3 * cam[1]
        s = (2.5 + 4 * _hash(i, 64)) * (1 + 0.4 * A.chorus)
        p.setOpacity((0.12 + 0.2 * level) * math.sin(math.pi * t) * (1 - 0.7 * A.outro))
        p.drawPixmap(QRectF(x - s, y - s, 2 * s, 2 * s), g, QRectF(0, 0, 64, 64))
    p.setOpacity(1.0)


def _prebake(win, st, L):
    for x in L["words"]:
        if st.get("baked", 0) >= BAKES:
            return
        word_pms(win, st, x, L["px"], L["tint"])


def _solo(win, st, p, s, w, h, avail, light, base, second):
    """Sin letra: la carátula en un marco de tubo (con reflejo) y una fila de tubos en el suelo."""
    side = min(0.28 * h, 0.27 * avail)
    pm = s.cover(side)
    src = QRectF(pm.rect())
    k = 1 + 0.025 * s.beat
    cx, cy, hy = 0.17 * avail, 0.40 * h, neon.HORIZON * h
    r = QRectF(cx - k * side / 2, cy - k * side / 2, k * side, k * side)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setOpacity(s.level)
    p.drawPixmap(r, pm, src)
    frame = r.adjusted(-0.012 * h, -0.012 * h, 0.012 * h, 0.012 * h)
    on = 0.45 + 0.55 * s.beat
    p.setBrush(Qt.NoBrush)
    for wd, a, rgb in ((0.022, 0.22, base), (0.009, 0.8, base), (0.003, 1.0, (255, 245, 245))):
        p.setPen(QPen(_c(rgb), wd * h))
        p.setOpacity(s.level * a * on)
        p.drawRoundedRect(frame, 0.02 * h, 0.02 * h)
    if not light:  # reflejo en el suelo mojado
        p.save()
        p.translate(0, 0.825 * h)
        p.scale(1, -0.5)
        for i in range(8):  # en franjas: el reflejo se apaga según baja
            p.setOpacity(0.25 * s.level * (1 - i / 8))
            p.drawPixmap(QRectF(r.x(), -(i + 1) * r.height() / 8, r.width(), r.height() / 8), pm,
                         QRectF(0, src.height() * (7 - i) / 8, src.width(), src.height() / 8))
        p.restore()
    n = 12 if light else 24
    step, foot = 0.88 * avail / n, hy + 0.17 * h
    for i, lv in enumerate(s.levels(n)):
        x = 0.06 * avail + (i + 0.5) * step
        line = QLineF(x, foot, x, foot - (0.01 + 0.12 * lv) * h)
        rgb = base if i % 2 == 0 else second
        for wd, a, c in ((0.016, 0.22, rgb), (0.006, 0.95, rgb)):
            p.setPen(QPen(_c(c), wd * h, Qt.SolidLine, Qt.RoundCap))
            p.setOpacity(s.level * a * (0.5 + 0.5 * lv))
            p.drawLine(line)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "neon")
    st["baked"] = 0
    win.neon_rects = []
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    snap = win.snap
    pos = win.position() if snap else 0.0
    A = arc.read(win, st, now, pos)
    avail = w - win.reserved
    base = neon.tube(tuple(win.rgb))
    pal = tuple(tuple(c) for c in (snap or {}).get("palette") or (win.rgb,))
    if st.get("pal") != (pal, base):
        st["pal"] = (pal, base)
        st["second"] = neon.tube(color.duet(list(pal), WALL))
    _build(win, st, w, h, avail, base, st["second"], light, dpr)
    dt = now - win.drop_t
    strength = st.get("arc_drop", (0, 1.0))[1]
    bo = neon.blackout(dt, strength)
    re = neon.relight(dt, strength)
    gap = arc.ramp(st, "neon_gap", 0.7 if (win.lines and win.in_gap()) else 0.0, now, 0.8)
    deco = max(A.chorus, re, gap) * neon.buzz(pos, A.outro) * bo
    if light:
        cam, zoom = (0.0, 0.0), 1.0
        ox, oy = 0.0, 0.0
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        cam = (dx * w, dy * w)
        ox, oy = -M * w + 0.25 * cam[0], -M * h + 0.25 * cam[1]
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(ox, oy), st["wall"])
    wash = bo * min(0.75, 0.18 + 0.2 * A.lift + 0.3 * deco + 0.06 * A.beat) * (1 - 0.3 * A.outro)
    if st["lit"] is not None and wash > 0.01:
        p.setOpacity(wash)
        p.drawPixmap(QPointF(ox, oy), st["lit"])
    dox, doy = (0.0, 0.0) if light else (-M * w + 0.5 * cam[0], -M * h + 0.5 * cam[1])
    if st["deco_off"] is not None:
        p.setOpacity(1.0)
        _strips(p, st["deco_off"], st["strips"], dox, doy)
    if st["deco_on"] is not None and deco > 0.01:
        p.setOpacity(min(1.0, deco))
        _strips(p, st["deco_on"], st["strips"], dox, doy)
    if st.get("glow2") is not None:  # bombillas de la flecha: persecución continua (la escena nunca queda quieta)
        mx, my = (0.0, 0.0) if light else (M * w, M * h)
        _, _, _, (ax0, ay, ax1) = _frame_geo(w, h, avail, mx, my)
        r = 0.016 * h
        for k in range(3):
            on = int(pos / 0.22) % 3 == 2 - k
            bx, by = ax1 - (0.15 + 0.3 * k) * (ax1 - ax0) + dox, ay - 0.045 * h + doy
            p.setOpacity(bo * (0.25 + 0.75 * on) * (0.5 + 0.5 * max(deco, 0.3)) * (1 - A.outro))
            p.drawPixmap(QRectF(bx - r, by - r, 2 * r, 2 * r), st["glow2"], QRectF(0, 0, 64, 64))
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    if not snap or snap["ad"] or not win.lines:
        vistas.status(win, p, base)
        return
    times, ends = _ends(win, st)
    old, new = arc.pair(times, ends, pos)
    if new < 0 and times and pos >= times[0] - 0.25:  # la primera línea llega 0,25 s antes, como las demás
        old, new = -1, 0
    seek = arc.seek_fade(st, pos)
    last = ends[new] if new == len(times) - 1 and new >= 0 else None
    if new >= 0:
        a_old, a_new = neon.alphas(pos, ends[old] if old >= 0 else times[new] - 1.0, times[new], last)
    else:
        a_old, a_new = 1.0, 0.0
    if seek < 1:
        a_old, a_new = 0.0, a_new * seek
    lines = []
    beat = 0.0 if light else A.beat
    boost = neon.bloom_boost(dt, strength)
    Ln = None
    if new >= 0 and lyrics.words(win.lines[new][1]):
        Ln = _line(win, st, new, w, h, avail, base, dpr)
        win.neon_rects = [r for r in Ln["rects"] if r is not None]  # cajas del letrero (aunque se esté fundiendo)
    if Ln is not None and a_new > 0.001:
        t0 = arc.cross_start(ends[old], times[new]) if old >= 0 else times[new] - 0.25
        n = len(Ln["words"])
        enter = [effects.out_quint((pos - t0 - 0.08 - effects.stagger(i, n, 0.24)) / 0.14) for i in range(n)]
        lv = _levels(Ln, pos, dt, strength, 1.0)
        lines.append((Ln, lv, a_new, enter))
    # el letrero nunca queda vacío entre líneas: el cristal apagado de la anterior (o de la última con letra, si
    # entre medias hay un hueco) sigue al 25 % hasta que se enciende la nueva; no a través de un instrumental largo
    src = old if old >= 0 and lyrics.words(win.lines[old][1]) else (old - 1 if old >= 1 and lyrics.words(win.lines[old - 1][1]) else -1)
    ghost = 0.0
    if src >= 0 and seek >= 1 and new > src and times[new] - ends[src] < neon.GAP_LONG:
        on = lines[0][2] * sum(lines[0][3]) / len(lines[0][3]) if lines else 0.0  # cuánto se ve ya la nueva
        ghost = neon.GHOST / neon.GLASS * max(0.0, 1 - 4 * on)  # se va en cuanto la nueva asoma (no se leen dos)
    if src >= 0:
        vis = (neon.glass_out(a_old) if a_old < 1 else 1.0) if src == old else 0.0
        if (a_old > 0.001 and vis > 0.004) or ghost > 0.004:
            L = _line(win, st, src, w, h, avail, base, dpr)
            lv = _levels(L, pos, dt, strength, 1.0)
            lines.insert(0, (L, lv, vis, [1.0] * len(lv)))  # la vieja, debajo
    level = max((max(lv, default=0) * vis for _, lv, vis, _ in lines), default=0.0)
    for L, lv, vis, enter in lines:  # hornea antes del reflejo (la que suena, sí o sí)
        for x in L["words"]:
            word_pms(win, st, x, L["px"], L["tint"], force=L is Ln)
    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, w, h, avail, light, base, st["second"])
    p.save()
    if s:  # el letrero se encoge hacia la derecha para dejar sitio a la carátula
        k = 1 - 0.32 * s.level
        p.translate(avail * (1 - k), neon.HORIZON * h * (1 - k))
        p.scale(k, k)
    _reflection(win, st, p, lines, w, h, pos, now, light)
    sw = neon.sweep(dt)
    if sw and st.get("glow") is not None:  # el suelo devuelve un destello que viaja de izquierda a derecha
        x, a = sw
        hy = neon.HORIZON * h
        p.setOpacity(0.55 * a * strength)
        p.drawPixmap(QRectF(x * w - 0.2 * w, hy - 0.01 * h, 0.4 * w, 0.06 * h), st["glow"], QRectF(0, 0, 64, 64))
        p.setOpacity(1.0)
    for L, lv, vis, enter in lines:
        _draw_line(win, st, p, L, lv, vis, enter, beat, boost, light, L is Ln, pos, 0.0 if L is Ln else ghost)
    p.restore()
    _motes(st, p, w, h, pos, A, level, light, cam)
    if new + 1 < len(times) and pos > times[new + 1] - 1.0 and lyrics.words(win.lines[new + 1][1]):
        _prebake(win, st, _line(win, st, new + 1, w, h, avail, base, dpr))
    p.setOpacity(1.0)

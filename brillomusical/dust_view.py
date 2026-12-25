"""Polvo: pintura (Qt). Nebulosa horneada, nube de puntos por palabra, palabra nítida y polvo que se lleva el viento.

La forma de cada palabra se muestrea una vez por (texto, tamaño) leyendo los bytes de una QImage reducida;
por fotograma solo se calculan posiciones (dust.line_points) y se pintan en pocas tandas de drawPoints.
Cada grano son 4 pasadas de puntos de 1 px desplazadas (2×2 px) y los brillantes llevan medio halo: un
punto de 2 px con suavizado costaría ~10 veces más. Las palabras ya formadas reutilizan sus QPointF.
"""
import math
import random
import zlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPen, QPixmap, QRadialGradient

from . import color, dust, effects, kinetic, lyrics, vistas

BG = dust.BG
CACHE = 150
LAYS = 8  # líneas colocadas en caché: cada una lleva sus imágenes (en 4K, ~6 MB por línea)
GRAIN = ((0, 0), (1, 0), (0, 1), (1, 1))  # 4 puntos de 1 px = un grano de 2 px, 8 veces más barato que un punto de 2 px
HALO = ((-1, 0), (2, 1), (1, -1), (0, 2))  # medio halo alrededor del grano: se ve redondo y cuesta la mitad


def _cap(d, n=CACHE):
    while len(d) > n:
        del d[next(iter(d))]


def _nebula(win, st, w, h, rgb, light):
    """Fondo negro con una nebulosa muy tenue del color de la portada, pintada a 1/4 y ampliada una vez."""
    dpr = win.devicePixelRatioF()
    m = 0 if light else 12  # margen para la deriva
    key = (w, h, rgb, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        small = QImage(max(2, (w + 2 * m) // 4), max(2, (h + 2 * m) // 4), QImage.Format_RGB32)
        small.fill(QColor(*BG))
        q = QPainter(small)
        sw, sh = small.width(), small.height()
        cx = (w - win.reserved) / 2 / (w + 2 * m) * sw + m / 4
        v = dust.vivid(rgb)
        deep = color.mix(v, (40, 20, 90), 0.5)  # la parte alejada, hacia el violeta: profundidad sin otro acento
        for x, y, r, c, a in ((cx, sh * 0.47, 0.55, v, 34), (cx - 0.28 * sw, sh * 0.3, 0.45, deep, 26),
                              (cx + 0.3 * sw, sh * 0.68, 0.5, deep, 22), (cx, sh * 0.47, 0.2, v, 18)):
            g = QRadialGradient(QPointF(x, y), r * sw)
            g.setColorAt(0, QColor(*c, a))
            g.setColorAt(0.5, QColor(*c, a // 3))
            g.setColorAt(1, QColor(*c, 0))
            q.fillRect(small.rect(), g)
        q.end()
        big = QPixmap.fromImage(small.scaled(round((w + 2 * m) * dpr), round((h + 2 * m) * dpr),
                                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
        big.setDevicePixelRatio(dpr)
        st["bg_key"], st["bg"] = key, big
    return st["bg"], m


def _mask(win, st, text, px):
    """Puntos (x, y) de la forma de la palabra, relativos a la esquina de su _text_pixmap. Una vez por (texto, px)."""
    cache = st.setdefault("mask", {})
    key = (text, round(px))
    pts = cache.get(key)
    if pts is None:
        sc = 0.5 if px >= 36 else 1.0  # se muestrea reducido: menos bytes y un punto cada ~2 px de pantalla
        font = win._font(px * sc, True, "")
        fm = QFontMetricsF(font)
        pad = 4 * sc
        img = QImage(max(1, round(fm.horizontalAdvance(text) + 2 * pad)), max(1, round(fm.height() + 2 * pad)),
                     QImage.Format_Alpha8)
        img.fill(0)
        q = QPainter(img)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        q.setPen(QColor(0, 0, 0))
        q.drawText(QPointF(pad, pad + fm.ascent()), text)
        q.end()
        b, bpl = bytes(img.constBits()), img.bytesPerLine()
        rnd = random.Random(zlib.crc32(text.encode()))
        pts = []
        for y in range(img.height()):
            row = y * bpl
            for x in range(img.width()):
                if b[row + x] > 140:
                    pts.append(((x + 0.5 + rnd.uniform(-0.4, 0.4)) / sc, (y + 0.5 + rnd.uniform(-0.4, 0.4)) / sc))
        rnd.shuffle(pts)  # al recortar por el tope se queda un reparto uniforme, no unas filas
        cache[key] = pts
        _cap(cache)
    return pts


def _layout(win, st, idx, w, h, light):
    """Colocación de la línea idx y sus partículas fijas (una vez por línea, tamaño y calidad)."""
    cache = st.setdefault("lay", {})
    key = (idx, w, h, win.reserved, light)
    lay = cache.get(key)
    if lay is not None:
        return lay
    words = lyrics.words(win.lines[idx][1])
    line = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in line["words"]] if line and len(line["words"]) == len(words) else [False] * len(words)
    voice = dust.vivid(win._voice(line["agent"]) if line else tuple(win.rgb))
    ink = color.mix(voice, (255, 255, 255), 0.8)  # la palabra nítida: casi blanca con un tinte de su voz
    avail = w - win.reserved
    px = dust.SIZE * h
    while True:  # como mucho 2 filas; si no caben, más pequeña hasta el mínimo
        pms = [win._text_pixmap(x, px, True, ink, False) for x in words]
        dpr = pms[0].devicePixelRatio() if pms else 1.0
        widths = [pm.width() / dpr - 8 for pm in pms]
        space = 0.28 * px
        rows = kinetic.wrap(widths, space, 0.84 * avail)
        if (len(rows) <= dust.ROWS and max(widths, default=0) <= 0.84 * avail) or px * 0.9 < dust.MIN_SIZE * h:
            break
        px *= 0.9
    lh = 1.25 * px
    top = dust.CENTER * h - lh * len(rows) / 2
    rects = [None] * len(words)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            ph = pms[i].height() / dpr
            rects[i] = QRectF(x - 4, top + r * lh + (lh - ph) / 2, widths[i] + 8, ph)
            x += widths[i] + space
    left = min((r.left() for r in rects), default=0.0)
    span = max(1.0, max((r.right() for r in rects), default=1.0) - left)
    masks = [_mask(win, st, x, px) for x in words]
    counts = dust.budget([len(m) for m in masks], dust.CAP_LIGHT if light else dust.CAP)
    rnd = random.Random(zlib.crc32(f"{win.lines[idx][1]}|{idx}".encode()))
    R, groups = dust.CLOUD * px, []
    for i, (m, n) in enumerate(zip(masks, counts)):
        rc, parts = rects[i], []
        for mx, my in m[:n]:
            hx, hy = rc.x() + mx, rc.y() + my
            g = rnd.gauss
            ox, oy = max(-2.5, min(2.5, g(0, 1))) * R, max(-2.5, min(2.5, g(0, 1))) * R * 0.7
            ang = 0.49 + rnd.uniform(-0.3, 0.3)  # viento hacia arriba a la derecha (~28°)
            mag = dust.WIND * h * (0.6 + 0.8 * rnd.random())
            parts.append((hx, hy, ox, oy, rnd.uniform(0, 6.283), rnd.random(),
                          dust.STAGGER * (mx / rc.width()),  # escalonado de izquierda a derecha dentro de la palabra
                          dust.WAVE * (hx - left) / span + 0.12 * rnd.random(),  # se deshace de izquierda a derecha
                          mag * math.cos(ang), -mag * math.sin(ang), dust.SCATTER * (0.8 + 0.4 * rnd.random())))
        groups.append(parts)
    lay = {"words": words, "bgs": bgs, "voice": voice, "ink": ink, "px": px, "pms": pms, "rects": rects,
           "groups": groups, "fixed": [[QPointF(g[0], g[1]) for g in parts] for parts in groups], "center": ((left + span / 2), dust.CENTER * h), "height": lh * len(rows)}
    cache[key] = lay
    _cap(cache, LAYS)
    return lay


def _line(win, st, lay, idx, pos, now, h, light, out, sharp_draws, room=0.0):
    """Calcula los puntos de la línea idx (en out[voz][nivel]) y apunta sus palabras nítidas.

    room: lo que sube al acabarse para dejar sitio a la siguiente (px).
    """
    if not lay["words"]:
        return
    start = win.lines[idx][0]
    end = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    kt = dust.time_scale(end - start)
    te = pos - end
    if te > dust.WAVE + 0.12 + dust.SCATTER * 1.2:  # ya es todo polvo ido
        return
    times = lyrics.word_times(win.lines, idx)
    beat = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.2)
    fd = dust.drop(now - win.drop_t) if te < 0 else 0.0
    dy = dust.lift(te, room)
    words = []
    for i, rc in enumerate(lay["rects"]):
        we = times[i + 1] if i + 1 < len(times) else end
        tw, dur = pos - times[i], max(0.0, we - times[i])
        q, push, sharp = dust.word_state(tw, dur, te, fd, beat, kt, lay["bgs"][i])
        words.append((tw, q, push, rc.center().x(), rc.center().y()))
        if sharp > 0.01:
            sharp_draws.append((lay, i, sharp, push, 0 <= tw < dur, dy))
    px = lay["px"]
    bucket = out.setdefault(lay["voice"], [[] for _ in range(dust.LEVELS)])
    dust.line_points(lay["groups"], words, (pos - start, te, fd, *lay["center"], pos, 0.05 * px,
                                            0.05 * h, kt, dy), bucket, QPointF, lay["fixed"])


def paint(win, p, now, w, h):
    st = vistas.state(win, "dust")
    rgb = tuple(win.rgb)
    light = win.quality.light
    bg, m = _nebula(win, st, w, h, rgb, light)
    dx, dy = win.par  # la nebulosa deriva despacio (en Ligera, quieta); opaca: se copia sin mezclar
    p.drawPixmap(QPointF(dx - m, dy - m), bg)
    if vistas.status(win, p, dust.vivid(rgb)):
        return
    pos = win.position()
    idx = win.line_index(pos)
    p.setRenderHint(QPainter.Antialiasing, False)  # puntos de 1 px: sin suavizado es el camino rápido
    if not light:
        p.setPen(QPen(QColor(*dust.vivid(rgb), 70), 1))
        p.drawPoints([QPointF(x, y) for x, y in dust.motes(dust.MOTES, w, h, pos)])
    out, sharp_draws = {}, []
    cur = _layout(win, st, idx, w, h, light) if idx >= 0 else None
    if idx >= 1:  # la anterior sube y se deshace en polvo mientras entra la nueva
        prev = _layout(win, st, idx - 1, w, h, light)
        room = (prev["height"] + cur["height"]) / 2 + 0.15 * cur["px"] if cur["words"] else 0.0
        _line(win, st, prev, idx - 1, pos, now, h, light, out, sharp_draws, room)
    if cur:
        _line(win, st, cur, idx, pos, now, h, light, out, sharp_draws)
    for voice, levels in out.items():
        for (c, a), pts in zip(dust.palette(voice), levels):
            if not pts:
                continue
            if a >= 0.8:  # brillantes: halo suave de un píxel alrededor del grano
                p.setPen(QPen(QColor(*c, round(90 * a)), 1))
                for dx, dy in HALO:
                    p.translate(dx, dy)
                    p.drawPoints(pts)
                    p.translate(-dx, -dy)
            p.setPen(QPen(QColor(*c, round(255 * a)), 1))
            for dx, dy in GRAIN:  # grano de 2×2 px
                p.translate(dx, dy)
                p.drawPoints(pts)
                p.translate(-dx, -dy)
    p.setRenderHint(QPainter.Antialiasing, True)
    bloomed = False
    for lay, i, sharp, push, live, dy in sharp_draws:
        pm, rc = lay["pms"][i], lay["rects"][i].translated(0, dy)
        if push != 1.0:
            dw, dh = rc.width() * (push - 1) / 2, rc.height() * (push - 1) / 2
            rc = rc.adjusted(-dw, -dh, dw, dh)
        if live and win.bloom_k and not bloomed:  # luz de la portada en la palabra que suena (Alta)
            win.finish.draw_bloom(p, pm, rc, lay["voice"], 1.1 * sharp * win.bloom_k)
            bloomed = True
        p.setOpacity(sharp)
        p.drawPixmap(rc, pm, QRectF(pm.rect()))
    p.setOpacity(1.0)

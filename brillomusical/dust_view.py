"""Polvo de estrellas: pintura (Qt). Escena por capas con paralaje y letra de polvo que llega con el viento.

Capas (arc.camera): nebulosa de 2 colores con estrellas (×0,28, horneada) · resplandor y puntos de la banda
de galaxia (×0,55) · granos con el viento (×1) · letra (quieta) · motas desenfocadas (×1,3, solo Alta).
La forma de cada palabra se muestrea una vez por (texto, tamaño) leyendo los bytes de una QImage reducida;
por fotograma solo se calculan posiciones (dust.line_points) y se pintan en pocas tandas de drawPoints.
Cada grano son 4 pasadas de puntos de 1 px desplazadas (2×2 px): un punto de 2 px con suavizado costaría
~10 veces más. Las palabras ya formadas reutilizan sus QPointF. El cambio de línea usa el cruce común de arc.
"""
import math
import random
import zlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPen, QPixmap, QRadialGradient

from . import arc, color, dust, lyrics, vistas
from .effects import smooth

BG = dust.BG
CACHE = 150
LAYS = 8  # líneas colocadas en caché: cada una lleva sus imágenes (en 4K, ~6 MB por línea)
GRAIN = ((0, 0), (1, 0), (0, 1), (1, 1))  # 4 puntos de 1 px = un grano de 2 px
HALO = ((-1, 0), (2, 1), (1, -1), (0, 2))  # medio halo alrededor del grano: se ve redondo y cuesta la mitad


def _cap(d, n=CACHE):
    while len(d) > n:
        del d[next(iter(d))]


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _tones(win, st):
    """(acento, segunda voz, oscuro de mezcla), una vez por carátula."""
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    key = (tuple(win.rgb), pal)
    if st.get("tones_key") != key:
        accent = dust.vivid(tuple(win.rgb))
        second = dust.vivid(color.duet(list(pal), BG))
        if second == accent:
            second = color.mix(accent, dust.WARM, 0.5)
        st["tones_key"], st["tones"] = key, (accent, second, dust.dark_of(accent))
    return st["tones"]


def _radial(size, stops):
    """Sprite radial cuadrado (ARGB) con paradas [(t, QColor)]."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    g = QRadialGradient(QPointF(size / 2, size / 2), size / 2)
    for t, c in stops:
        g.setColorAt(t, c)
    q.fillRect(pm.rect(), g)
    q.end()
    return pm


def _far(win, w, h, tones, light):
    """Nebulosa de 2 colores (acento al 18 %, segunda voz al 10 %) con estrellas fijas; en Ligera lleva ya
    el resplandor de la banda dentro (una sola imagen, sin paralaje)."""
    dpr = win.devicePixelRatioF()
    accent, second, dark = tones
    m = 0 if light else math.ceil(0.024 * max(w, h))
    W, H = w + 2 * m, h + 2 * m
    small = QImage(max(2, W // 4), max(2, H // 4), QImage.Format_RGB32)
    small.fill(_c(BG))
    q = QPainter(small)
    sw, sh = small.width(), small.height()
    cx = ((w - win.reserved) / 2 + m) / W * sw
    neb1, neb2 = color.mix(dark, accent, 0.18 * 2.2), color.mix(dark, second, 0.10 * 2.2)
    for x, y, r, c, a in ((cx - 0.18 * sw, sh * 0.36, 0.55, neb1, 120), (cx + 0.26 * sw, sh * 0.66, 0.5, neb2, 110),
                          (cx + 0.05 * sw, sh * 0.48, 0.3, neb1, 70), (cx - 0.36 * sw, sh * 0.8, 0.35, neb2, 70)):
        g = QRadialGradient(QPointF(x, y), r * sw)
        g.setColorAt(0, _c(c, a))
        g.setColorAt(0.45, _c(c, a * 0.4))
        g.setColorAt(1, _c(c, 0))
        q.fillRect(small.rect(), g)
    if light:
        _band_glow(q, sw, sh, cx, tones, 0.8)
    q.end()
    big = QPixmap.fromImage(small.scaled(round(W * dpr), round(H * dpr), Qt.IgnoreAspectRatio,
                                         Qt.SmoothTransformation))
    big.setDevicePixelRatio(dpr)
    q = QPainter(big)  # estrellas nítidas, después de ampliar
    rnd = random.Random(7)
    for i in range(220 if not light else 140):
        x, y, b = rnd.random() * W, rnd.random() * H, rnd.random()
        q.setPen(QPen(_c(color.mix(dust.WARM, accent, 0.3 * rnd.random()), 60 + 150 * b ** 3), 1 + (b > 0.93)))
        q.drawPoint(QPointF(x, y))
    q.end()
    return big, m


def _band_glow(q, sw, sh, cx, tones, a):
    """Resplandor alargado de la banda de galaxia (en diagonal) dentro de un pintor ya abierto."""
    accent, second, dark = tones
    q.save()
    q.translate(cx, sh * 0.5)
    q.rotate(math.degrees(-0.38))
    q.scale(1.0, 0.16)
    for r, c, al in ((0.75 * sw, color.mix(dark, accent, 0.5), 150 * a), (0.4 * sw, color.mix(accent, dust.WARM, 0.45), 120 * a)):
        g = QRadialGradient(QPointF(0, 0), r)
        g.setColorAt(0, _c(c, al))
        g.setColorAt(0.5, _c(c, al * 0.35))
        g.setColorAt(1, _c(c, 0))
        q.fillRect(QRectF(-r, -r, 2 * r, 2 * r), g)
    q.restore()


def _glow_layer(win, w, h, tones):
    """Resplandor de la banda aparte (Alta), para que respire con el estribillo y se mueva con su paralaje."""
    dpr = win.devicePixelRatioF()
    m = math.ceil(0.05 * max(w, h))
    W, H = w + 2 * m, h + 2 * m
    small = QImage(max(2, W // 4), max(2, H // 4), QImage.Format_ARGB32_Premultiplied)
    small.fill(Qt.transparent)
    q = QPainter(small)
    _band_glow(q, small.width(), small.height(), ((w - win.reserved) / 2 + m) / W * small.width(), tones, 1.0)
    q.end()
    big = QPixmap.fromImage(small.scaled(round(W * dpr), round(H * dpr), Qt.IgnoreAspectRatio,
                                         Qt.SmoothTransformation))
    big.setDevicePixelRatio(dpr)
    return big


def _scene_cache(win, st, w, h, tones, light):
    """Horneados de la escena: nebulosa en el primer fotograma y lo demás repartido en los siguientes."""
    key = (w, h, tones, win.reserved, light, win.devicePixelRatioF())
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _far(win, w, h, tones, light)
        st["glow"] = st["veil"] = st["sprite"] = None
        return
    if st["veil"] is None:
        st["veil"] = _radial(256, ((0, QColor(0, 0, 0, 190)), (0.55, QColor(0, 0, 0, 110)), (1, QColor(0, 0, 0, 0))))
        st["sprite"] = _radial(64, ((0, _c(dust.WARM, 255)), (0.25, _c(color.mix(tones[0], dust.WARM, 0.5), 150)),
                                    (1, _c(tones[0], 0))))
        hot = color.mix(tones[0], dust.WARM, 0.55)  # onda del drop: un anillo de luz (transparente por dentro)
        st["wave"] = _radial(384, ((0, _c(hot, 0)), (0.72, _c(hot, 0)), (0.88, _c(tones[0], 55)), (0.95, _c(hot, 220)),
                                   (1, _c(hot, 0))))
    elif not light and st["glow"] is None:
        st["glow"] = _glow_layer(win, w, h, tones)


def _dots(p, pts, rgb, a, big):
    """Puntos de la escena: 1 px o grano de 2×2 px."""
    if not pts or a <= 0.01:
        return
    p.setPen(QPen(_c(rgb, 255 * min(1.0, a)), 1))
    if not big:
        p.drawPoints(pts)
        return
    for dx, dy in GRAIN:
        p.translate(dx, dy)
        p.drawPoints(pts)
        p.translate(-dx, -dy)


def _scatter(p, items, rgb_dim, rgb_hot, a, pull, cx, cy):
    """Pinta [(x, y, brillante)] en dos tandas; pull acerca (−) o aleja (+) del centro (cx, cy) por el drop."""
    dim, hot = [], []
    k = 1 + pull
    for x, y, b in items:
        if pull:
            x, y = cx + (x - cx) * k, cy + (y - cy) * k
        (hot if b else dim).append(QPointF(x, y))
    _dots(p, dim, rgb_dim, 0.8 * a, False)
    _dots(p, hot, rgb_hot, a, True)


def _mask(win, st, text, px):
    """Puntos (x, y) de la forma de la palabra, relativos a la esquina de su _text_pixmap. Una vez por (texto, px)."""
    cache = st.setdefault("mask", {})
    key = (text, round(px))
    pts = cache.get(key)
    if pts is None:
        sc = 0.5 if px >= 36 else 1.0  # se muestrea reducido: menos bytes y un punto cada ~2 px de pantalla
        full = QFontMetricsF(win._font(px, True, ""))
        font = win._font(px * sc, True, "")
        fm = QFontMetricsF(font)
        pad, top = 4, 4 + win._head(full)  # el mismo origen que _text_pixmap (con el hueco de las tildes)
        img = QImage(max(1, round((full.horizontalAdvance(text) + 2 * pad) * sc)),
                     max(1, round((full.height() + 2 * top) * sc)), QImage.Format_Alpha8)
        img.fill(0)
        q = QPainter(img)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        q.setPen(QColor(0, 0, 0))
        q.drawText(QPointF(pad * sc, top * sc + fm.ascent()), text)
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
        c = st["ends"] = (win.lines, times, ends)
    return c[1], c[2]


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
    ink = color.mix(voice, (255, 255, 255), 0.82)  # la palabra nítida: casi blanca con un tinte de su voz
    avail = w - win.reserved
    px = dust.SIZE * h
    while True:  # como mucho 2 filas; si no caben, más pequeña hasta el mínimo
        pms = [win._text_pixmap(x, px, True, ink, False) for x in words]
        dpr = pms[0].devicePixelRatio() if pms else 1.0
        widths = [pm.width() / dpr - 8 for pm in pms]
        space = 0.28 * px
        rows = dust.split(widths, space, 0.84 * avail)
        fits = all(sum(widths[i] for i in r) + space * (len(r) - 1) <= 0.84 * avail for r in rows)
        if fits or px * 0.92 < dust.MIN_SIZE * h:
            break
        px *= 0.92
    lh = 1.1 * px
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
    wx, wy = dust.WIND
    for i, (m, n) in enumerate(zip(masks, counts)):
        rc, parts = rects[i], []
        for mx, my in m[:n]:
            g = rnd.gauss
            ox, oy = max(-2.5, min(2.5, g(0, 1))) * R, max(-2.5, min(2.5, g(0, 1))) * R * 0.7
            mag = 0.16 * h * (0.6 + 0.8 * rnd.random())
            parts.append((rc.x() + mx, rc.y() + my, ox, oy, rnd.uniform(0, 6.283), rnd.random(),
                          dust.STAGGER * (mx / rc.width()) + 0.03 * rnd.random(),  # izquierda a derecha, con azar
                          0.15 + 0.85 * rnd.random() ** 2,  # la mayoría cerca: la pendiente se lee
                          mag * wx, mag * wy, dust.ASH_LIFE * (0.7 + 0.3 * rnd.random())))
        groups.append(parts)
    top_y = min((r.top() for r in rects), default=0.0)
    bottom = max((r.bottom() for r in rects), default=0.0)
    lay = {"words": words, "bgs": bgs, "voice": voice, "ink": ink, "px": px, "pms": pms, "rects": rects,
           "groups": groups, "fixed": [[QPointF(g[0], g[1]) for g in parts] for parts in groups],
           "center": (left + span / 2, (top_y + bottom) / 2 if rects else dust.CENTER * h), "span": span,
           "height": bottom - top_y}
    cache[key] = lay
    _cap(cache, LAYS)
    return lay


def _prebake(win, st, idx, w, h, light):
    """Prepara la línea idx de una pieza por fotograma (imagen o máscara de una palabra) y, al final, la coloca:
    así el cambio de línea no hornea nada y ningún fotograma se lleva toda la línea de golpe."""
    if (idx, w, h, win.reserved, light) in st.get("lay", {}):
        return
    line = win.model[idx] if 0 <= idx < len(win.model) else None
    ink = color.mix(dust.vivid(win._voice(line["agent"]) if line else tuple(win.rgb)), (255, 255, 255), 0.82)
    px = dust.SIZE * h
    masks = st.setdefault("mask", {})
    for x in lyrics.words(win.lines[idx][1]):
        if (x, round(px), True, ink, False, "") not in win.labels:
            win._text_pixmap(x, px, True, ink, False)
            return
        if (x, round(px)) not in masks:
            _mask(win, st, x, px)
            return
    _layout(win, st, idx, w, h, light)


def _line(win, lay, idx, times, ends, pos, beat, alpha, te, age, out, ash, sharp_draws):
    """Calcula los granos de la línea idx (en out[(voz, alfa)][nivel]) y apunta sus palabras nítidas."""
    if not lay["words"]:
        return
    start, end = times[idx], ends[idx]
    kt = dust.time_scale(end - start)
    wt = lyrics.word_times(win.lines, idx)
    words = []
    shift = dust.exit_shift(te)
    sdx, sdy = dust.WIND[0] * shift, dust.WIND[1] * shift
    for i, rc in enumerate(lay["rects"]):
        we = wt[i + 1] if i + 1 < len(wt) else end
        tw, dur = pos - wt[i], max(0.0, we - wt[i])
        q, push, sharp, spread = dust.word_state(tw, dur, beat, kt, lay["bgs"][i])
        words.append((tw, q, push, spread, rc.center().x(), rc.center().y()))
        if sharp * alpha > 0.01:
            sharp_draws.append((lay, i, sharp * alpha, push, 0 <= tw < dur, sdx, sdy))
    a = round(alpha * 20) / 20
    if a <= 0 and ash is None:
        return
    bucket = out.setdefault((lay["voice"], a), [[] for _ in range(dust.LEVELS)])
    dust.line_points(lay["groups"], words, (age, te, pos, 0.05 * lay["px"], 0.05 * win.height(), kt), bucket,
                     QPointF, lay["fixed"], ash)


def _advance(st, pos, A, gap):
    """Fases acumuladas (viento, giro de la galaxia, caída del final): solo avanzan con la canción."""
    last, st["last_pos"] = st.get("last_pos"), pos
    ph = st.setdefault("ph", [0.0, 0.0, 0.0])
    d = pos - last if last is not None else 0.0
    if 0 < d < 0.1:
        calm = (0.6 if gap else 1.0) * (1 - 0.7 * A.outro)
        ph[0] += d * (0.6 + 0.9 * A.energy + 0.5 * A.chorus) * calm
        ph[1] += d * (0.05 + 0.06 * A.chorus) * calm
        ph[2] += d * A.outro
    return ph


def _solo(win, st, p, s, w, h, avail, light, accent):
    """Sin letra: la carátula hecha de granos, rodeada de un anillo de polvo cuyo radio sigue la música."""
    side = min(0.30 * h, 0.28 * avail)
    pm = s.cover(side)
    got = st.get("solo_grains")
    if got is None or got[0] != pm.cacheKey():
        dpr = pm.devicePixelRatio()
        c = QPixmap(pm.size())
        c.setDevicePixelRatio(dpr)
        c.fill(Qt.transparent)
        img = pm.toImage()
        rnd = random.Random(7)
        q = QPainter(c)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        half, step = side / 2, side / 62
        for gy in range(63):
            for gx in range(63):
                x, y = gx * step + rnd.uniform(-1, 1), gy * step + rnd.uniform(-1, 1)
                d = math.hypot(x - half, y - half) / half
                if d > 1 or (d > 0.86 and rnd.random() < (d - 0.86) * 5):  # borde que se deshace
                    continue
                ix = min(img.width() - 1, max(0, int(x * dpr)))
                iy = min(img.height() - 1, max(0, int(y * dpr)))
                q.setBrush(img.pixelColor(ix, iy))
                q.drawEllipse(QPointF(x, y), 0.78 * step, 0.78 * step)
        q.end()
        got = st["solo_grains"] = (pm.cacheKey(), c)
    cx, cy, k = avail / 2, 0.25 * h, 1 + 0.02 * s.beat
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    vistas.blit(p, got[1], cx, cy, k, s.level)
    n = 60 if light else 120  # anillo: cada rayo de granos sale tanto como su nivel
    lv = s.levels(n // 2)
    lv = lv + lv[::-1]  # simétrico: graves arriba, sin salto en la costura
    near, far = [], []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = 0.58 * side, (0.60 + 0.24 * lv[i]) * side
        for j in range(int((r1 - r0) / 5) + 1):
            near.append(QPointF(cx + ca * (r0 + 5 * j), cy + sa * (r0 + 5 * j)))
        far.append(QPointF(cx + ca * (r1 + 4), cy + sa * (r1 + 4)))
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setOpacity(s.level)
    p.setPen(QPen(_c(color.mix(accent, dust.WARM, 0.35), 200), 2.6, Qt.SolidLine, Qt.RoundCap))
    p.drawPoints(near)
    p.setPen(QPen(_c(dust.WARM), 3.8, Qt.SolidLine, Qt.RoundCap))
    p.drawPoints(far)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "dust")
    light = win.quality.light
    tones = _tones(win, st)
    accent, second, _ = tones
    _scene_cache(win, st, w, h, tones, light)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    gap = win.in_gap()
    ph = _advance(st, pos, A, gap)
    avail = w - win.reserved
    p.setOpacity(1.0)
    bg, m = st["bg"]
    if light:
        p.drawPixmap(0, 0, bg)
        cam = (0.0, 0.0, 1.0)
    else:
        cam = arc.camera(pos, A.lift, A.beat, A.drop)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        vistas.blit(p, bg, w / 2 + 0.28 * cam[0] * w, h / 2 + 0.28 * cam[1] * w, min(1.04, cam[2]), 1.0)
    dx, dy = cam[0] * w, cam[1] * w
    # drop: implosión y anillo (fuerza a la mitad si llega < 4 s tras otro: arc.read)
    dt = now - win.drop_t
    strength = st.get("arc_drop", (0, 1.0))[1]
    pull = dust.drop_pull(dt) * strength
    gather = 1 - 0.15 * smooth(dt / 0.12) if 0 <= dt < 0.12 else 1.0  # recogida: la escena baja un 15 %
    lcx, lcy = avail / 2, dust.CENTER * h
    p.setRenderHint(QPainter.Antialiasing, False)  # puntos de 1 px: sin suavizado es el camino rápido
    # medio: resplandor y puntos de la banda de galaxia (×0,55)
    dim = 1 - 0.3 * A.outro
    width = 1 + 0.6 * A.chorus
    bx, by = avail / 2 + 0.55 * dx, 0.5 * h + 0.55 * dy
    if not light and st["glow"] is not None:
        vistas.blit(p, st["glow"], w / 2 + 0.55 * dx, h / 2 + 0.55 * dy, 1.0 + 0.3 * A.chorus,
                    (0.62 + 0.38 * A.chorus) * dim * gather)
        p.setOpacity(1.0)
    n = dust.BAND_LIGHT if light else dust.BAND
    hot = color.mix(accent, dust.WARM, 0.6)
    ga = (0.55 + 0.4 * A.lift) * dim * gather
    _scatter(p, dust.band_points(n, ph[1], bx, by, w, h, width), color.mix(accent, dust.WARM, 0.2), hot, ga,
             pull, lcx, lcy)
    if A.chorus > 0.02:  # estribillo: entra una segunda banda con la segunda voz
        n2 = dust.BAND2 // (3 if light else 1)
        _scatter(p, dust.band_points(n2, -ph[1] * 0.8, bx, by, w, h, 0.8, 0.42, 11), second,
                 color.mix(second, dust.WARM, 0.5), ga * A.chorus, pull, lcx, lcy)
    # cerca: granos con el viento (canal del golpe: densidad y brillo +25 %)
    pool = dust.GRAINS_LIGHT if light else dust.GRAINS
    beat = A.beat
    count = min(pool, round(pool * (0.55 + 0.35 * A.chorus + 0.1 * A.energy) * (1 + 0.25 * beat)))
    gi = [(x + dx, y + dy, b) for x, y, b in dust.grains(count, ph[0], ph[2] * 3, w, h)]
    _scatter(p, gi, color.mix(accent, dust.WARM, 0.3), dust.WARM, (0.6 + 0.2 * A.lift) * (1 + 0.25 * beat) * gather,
             pull, lcx, lcy)
    # el anillo del drop
    rs = dust.ring_state(dt, avail)
    if rs is not None and st["veil"] is not None:
        r, flat = rs[0] * 1.04, rs[1]
        p.setOpacity(min(1.0, 0.75 * rs[2] * strength))
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # degradado suave: el filtro no se nota y cuesta
        p.drawPixmap(QRectF(lcx - r, lcy - r * flat, 2 * r, 2 * r * flat), st["wave"], QRectF(st["wave"].rect()))
        p.setOpacity(1.0)
        ring = dust.ring_points(dust.RING_LIGHT if light else dust.RING, dt, lcx, lcy, avail)
        _scatter(p, ring, color.mix(accent, dust.WARM, 0.4), dust.WARM, rs[2] * strength, 0.0, lcx, lcy)
    f = dust.drop_flash(dt) * strength
    if f and st["sprite"] is not None:
        vistas.blit(p, st["sprite"], lcx, lcy, 0.35 * avail / 64 * 2, f)
        p.setOpacity(1.0)
    if A.outro > 0.01:  # final: la escena se apaga (la letra no)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(77 * A.outro)))
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if vistas.status(win, p, accent):
        p.setRenderHint(QPainter.Antialiasing, True)
        return
    times, ends = _ends(win, st)
    old, new = arc.pair(times, ends, pos)
    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, w, h, avail, light, accent)
    if new >= 0:
        p.save()
        if s:  # la letra baja para dejar el círculo arriba
            p.translate(0, 0.20 * h * s.level)
        _letters(win, st, p, now, pos, w, h, light, A, times, ends, old, new)
        p.restore()
        if new + 1 < len(times) and pos > times[new + 1] - 1.0:  # prehornear la siguiente
            _prebake(win, st, new + 1, w, h, light)
    # delante: motas grandes desenfocadas (×1,3)
    if not light and st["sprite"] is not None:
        for x, y, s in dust.motes(dust.MOTES, ph[0], w, h):
            vistas.blit(p, st["sprite"], x + 1.3 * dx, y + 1.3 * dy, 0.25 + 0.6 * s,
                        (0.08 + 0.14 * s) * (0.7 + 0.3 * A.lift))
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.Antialiasing, True)


def _letters(win, st, p, now, pos, w, h, light, A, times, ends, old, new):
    """Velo, granos de la línea vieja (viento) y de la nueva, ceniza y palabras nítidas."""
    seek = arc.seek_fade(st, pos)
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new == len(times) - 1 and pos > ends[new]:  # última línea: se queda y se funde
        a_new *= 1 - smooth((pos - ends[new] - 1.0) / 1.8)
    if seek < 1:
        a_old, a_new = 0.0, a_new * seek
    cur = _layout(win, st, new, w, h, light)
    if st["veil"] is not None and cur["words"]:
        vw = min(w - win.reserved, cur["span"] + 2.2 * cur["px"])
        vh = cur["height"] + 1.8 * cur["px"]
        p.setOpacity((0.45 + 0.15 * A.lift) * max(a_new, a_old))
        cx, cy = cur["center"]
        p.drawPixmap(QRectF(cx - vw / 2, cy - vh / 2, vw, vh), st["veil"], QRectF(st["veil"].rect()))
        p.setOpacity(1.0)
    if cur["words"]:  # motas que orbitan la línea activa (detrás de la letra)
        cx, cy = cur["center"]
        accent = st["tones"][0]
        mo = dust.orbit(dust.ORBIT_LIGHT if light else dust.ORBIT, st["ph"][0] * 0.8, cx, cy,
                        0.5 * cur["span"] + 0.6 * cur["px"], 0.5 * cur["height"] + 0.55 * cur["px"])
        p.setRenderHint(QPainter.Antialiasing, False)
        a = (0.75 + 0.25 * A.beat) * a_new
        _scatter(p, mo, color.mix(accent, dust.WARM, 0.35), dust.WARM, a, 0.0, cx, cy)
        if st["sprite"] is not None:  # las de delante con un brillo: se ven como motas, no como píxeles
            for i, (x, y, front) in enumerate(mo):
                if front and i % 2 == 0:
                    vistas.blit(p, st["sprite"], x, y, 0.16 + 0.1 * (i % 3), 0.55 * a)
            p.setOpacity(1.0)
    beat = 0.0 if light else A.beat
    out, ash, sharp_draws = {}, [], []
    if old >= 0:
        te = pos - arc.cross_start(ends[old], times[new])
        if te < dust.ASH_LIFE and seek >= 1:
            prev = _layout(win, st, old, w, h, light)
            _line(win, prev, old, times, ends, pos, beat, a_old, te, 99.0, out, ash, sharp_draws)
    t_in = arc.cross_start(ends[new - 1], times[new]) if new > 0 else times[new] - 0.3
    _line(win, cur, new, times, ends, pos, beat, a_new, -1.0, pos - t_in, out, None, sharp_draws)
    for (voice, a), levels in out.items():
        for (c, la), pts in zip(dust.palette(voice), levels):
            if not pts:
                continue
            al = la * a
            if la >= 0.8 and not light:  # brillantes: halo suave de un píxel alrededor del grano
                p.setPen(QPen(_c(c, 90 * al), 1))
                for ox, oy in HALO:
                    p.translate(ox, oy)
                    p.drawPoints(pts)
                    p.translate(-ox, -oy)
            _dots(p, pts, c, al, True)
    if ash:
        _dots(p, ash, color.mix(cur["voice"] if cur["words"] else dust.WARM, dust.WARM, 0.3), 0.28, True)
    p.setRenderHint(QPainter.Antialiasing, True)
    bloomed = False
    for lay, i, sharp, push, live, sx, sy in sharp_draws:
        pm, rc = lay["pms"][i], lay["rects"][i].translated(sx, sy)
        if push != 1.0:
            dw, dh = rc.width() * (push - 1) / 2, rc.height() * (push - 1) / 2
            rc = rc.adjusted(-dw, -dh, dw, dh)
        if live and win.bloom_k and not bloomed:  # luz de la portada en la palabra que suena (Alta)
            win.finish.draw_bloom(p, pm, rc, lay["voice"], 1.1 * sharp * win.bloom_k)
            bloomed = True
        p.setOpacity(sharp)
        p.drawPixmap(rc, pm, QRectF(pm.rect()))
    p.setOpacity(1.0)

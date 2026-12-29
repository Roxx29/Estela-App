"""Cartel: pintura del cartel suizo (la lógica va en poster.py). Plano: sin brillos, sin sombras, sin bloom.

Capas (docs/animacion.md §3), la profundidad sale de capas de tono y del paralaje:
lejos ×0,28 (papel con degradado y trama de puntos, horneado) → medio ×0,55 (cifra gigante de la línea y dos
formas tonales que se recolocan en cada línea) → cerca ×1 (forma del estribillo, retícula, bloques del drop) y
círculo de acento ×0,5 → letra (quieta) → marcas de registro ×1,3.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontInfo, QFontMetricsF, QPainter, QPixmap, QRadialGradient, QRegion

from brillomusical import arc, color, effects, kinetic, poster, vistas

KEY = "poster"
CACHE = 150  # entradas de texto horneado (se quita la más antigua al pasarse)
BAKES = 3  # horneados de texto por fotograma como mucho (el resto, en los siguientes)
M = 0.03  # margen de la capa lejana por lado (·lado), para la cámara
COLS_MAX = 12  # columnas de letras de la entrada escalonada


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _font(st, kind, px):
    """kind: "black" (palabra y número), "bold" y "regular" (línea y pie). Con respaldo si falta la fuente."""
    key = ("font", kind, round(px))
    f = st.get(key)
    if f is None:
        if kind == "black":
            for fam in ("Segoe UI Black", "Arial Black", "Bahnschrift"):
                f = QFont(fam)
                f.setWeight(QFont.Black)
                if QFontInfo(f).family() == fam:
                    break
            f.setLetterSpacing(QFont.PercentageSpacing, poster.TRACKING)
        else:
            f = QFont("Segoe UI")
            f.setWeight(QFont.Bold if kind == "bold" else QFont.Normal)
        f.setPixelSize(max(8, round(px)))
        st[key] = f
    return f


def _evict(cache, top=CACHE):
    while len(cache) > top:  # la más antigua; nunca clear() entero (tirones al cambiar de línea)
        cache.pop(next(iter(cache)))


def _bake(win, st, text, kind, px, rgb, block=None, where="pms", top_n=CACHE):
    """Texto en una imagen ajustada a la tinta: (pixmap, x del origen, y de la línea base) en px lógicos.

    Margen vertical para las tildes de mayúscula (§9). block: color de un bloque detrás (dúo: texto invertido)."""
    cache = st.setdefault(where, {})
    key = (text, kind, round(px), rgb, block)
    hit = cache.get(key)
    if hit:
        return hit
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, kind, px)
    fm = QFontMetricsF(font)
    tight = fm.tightBoundingRect(text)
    if block:
        px_pad = py_pad = round(0.07 * px)
        top = min(tight.top(), -fm.capHeight())  # el bloque cubre al menos la altura de mayúscula
    else:
        px_pad, py_pad, top = 2, max(6, math.ceil(0.22 * px)), tight.top()
    x0 = px_pad - min(0.0, tight.left())
    width = max(tight.right(), fm.horizontalAdvance(text)) - min(0.0, tight.left()) + 2 * px_pad
    y0 = py_pad - top
    height = max(tight.bottom(), 0.0) - top + 2 * py_pad
    dpr = win.devicePixelRatioF()
    pm = QPixmap(max(1, round(width * dpr)), max(1, round(height * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(_c(block) if block else Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setFont(font)
    q.setPen(_c(rgb))
    q.drawText(QPointF(x0, y0), text)
    q.end()
    cache[key] = hit = (pm, x0, y0)
    _evict(cache, top_n)
    return hit


def _size(st, text, px, maxw):
    """Tamaño de la palabra grande: WORD·alto si cabe; si no, lo que quepa en el ancho de la rejilla."""
    cache = st.setdefault("sizes", {})
    key = (text, round(px), round(maxw))
    v = cache.get(key)
    if v is None:
        w = QFontMetricsF(_font(st, "black", px)).horizontalAdvance(text)
        v = cache[key] = px if w <= maxw else max(px * maxw / w, px * 0.25)
        _evict(cache)
    return v


def _columns(st, text, px, x0, width):
    """Cortes de la palabra grande en columnas de letras (px lógicos dentro del pixmap), como mucho COLS_MAX."""
    cache = st.setdefault("cuts", {})
    key = (text, round(px))
    out = cache.get(key)
    if out is None:
        fm = QFontMetricsF(_font(st, "black", px))
        n = len(text)
        idx = sorted({round(k * n / min(n, COLS_MAX)) for k in range(1, min(n, COLS_MAX))})
        xs = [0.0] + [x0 + fm.horizontalAdvance(text[:k]) for k in idx] + [width]
        out = cache[key] = [(a, b) for a, b in zip(xs, xs[1:]) if b > a]
        _evict(cache)
    return out


def _draw(p, hit, x, base, alpha=1.0, dy=0.0):
    """Vuelca un texto horneado con su origen en (x, base + dy)."""
    pm, x0, y0 = hit
    dpr = pm.devicePixelRatio()
    if alpha <= 0.004:
        return
    p.setOpacity(min(1.0, alpha))
    p.drawPixmap(QRectF(x - x0, base - y0 + dy, pm.width() / dpr, pm.height() / dpr), pm, QRectF(pm.rect()))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    return pm


def _far(w, h, avail, bg, ink, dpr, light):
    """Lejos: papel del color de la portada con un degradado radial suave y una trama de puntos en la esquina."""
    mx, my = (0, 0) if light else (M * w, M * h)
    pm = _pixmap(w + 2 * mx, h + 2 * my, dpr)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing, not light)
    q.translate(mx, my)
    g = QRadialGradient(0.42 * avail, 0.45 * h, 0.85 * math.hypot(avail, h))
    g.setColorAt(0, _c(color.mix(bg, (255, 255, 255), 0.07)))
    g.setColorAt(0.55, _c(bg))
    g.setColorAt(1, _c(color.mix(bg, (0, 0, 0), 0.10)))
    q.fillRect(QRectF(-mx, -my, w + 2 * mx, h + 2 * my), g)
    q.setPen(Qt.NoPen)
    q.setBrush(_c(color.mix(bg, ink, 0.10)))
    step = 0.022 * h
    for i in range(16):  # trama de semitono que se disuelve hacia el centro (abajo a la derecha)
        for j in range(16):
            d = math.hypot(i, j) / 16
            if d < 1:
                r = 0.38 * step * (1 - d)
                q.drawEllipse(QPointF(avail + mx - (i + 0.5) * step, h + my - (j + 0.5) * step), r, r)
    q.end()
    return pm


def _giant(win, st, text, h, rgb):
    """Cifra gigante de la línea (capa media), horneada aparte: caché de 3 (son imágenes grandes)."""
    return _bake(win, st, text, "black", poster.GIANT * h, rgb, where="giant", top_n=3)


def _model(win, st):
    """Palabras por línea, voces, palabras grandes, líneas con letra y sus tiempos: una vez por canción."""
    m = st.get("model")
    if m is None:
        words = [[(x[0], x[2], bool(x[3])) for x in line["words"]] for line in win.model]
        nl = [i for i, ws in enumerate(words) if ws]
        times = [win.model[i]["t"] if "t" in win.model[i] else words[i][0][0] for i in nl]
        ends = []
        for k, i in enumerate(nl):
            e = win.model[i].get("end") or 0.0
            nxt = times[k + 1] if k + 1 < len(nl) else times[k] + 6.0
            ends.append(e if e > times[k] else nxt)
        m = st["model"] = (words, [line["agent"] or "v1" for line in win.model], poster.flatten(words), nl, times, ends)
    return m


def _line_place(win, st, words, li, lpx, x0, right, top):
    """[(i, x, base, ancho)] de la línea pequeña li y número de filas (una vez por línea y tamaño)."""
    cache = st.setdefault("lines", {})
    key = (li, round(lpx), round(x0), round(right), round(top))
    out = cache.get(key)
    if out is None:
        line = words[li]
        ink = st["ink"]
        pms = [_bake(win, st, x[1], "bold", lpx, ink) for x in line]
        widths = [hp[0].width() / hp[0].devicePixelRatio() - 4 for hp in pms]
        place, rows = [], kinetic.wrap(widths, 0.32 * lpx, right - x0)
        for row, ids in enumerate(rows):
            x = x0
            for i in ids:
                place.append((i, x, top + 0.72 * lpx + row * 1.3 * lpx, widths[i]))
                x += widths[i] + 0.32 * lpx
        out = cache[key] = (place, len(rows))
        _evict(cache, 12)
    return out


def _small_line(win, st, p, words, li, place, pos, lpx, bg, ink, dy_of, alpha_of):
    """Línea pequeña arriba a la derecha; la palabra que suena, invertida (bloque de tinta)."""
    line = words[li]
    sung = [x[0] <= pos for x in line]
    now_i = max((i for i, s in enumerate(sung) if s), default=-1)
    for i, x, y, ww in place:
        a, dy = alpha_of(i), dy_of(i)
        if a <= 0.004:
            continue
        text, chorus = line[i][1], line[i][2]
        if i == now_i:
            p.setOpacity(min(1.0, a))
            p.fillRect(QRectF(x - 0.18 * lpx, y - 0.95 * lpx + dy, ww + 0.36 * lpx, 1.3 * lpx), _c(ink))
            _draw(p, _bake(win, st, text, "bold", lpx, bg), x, y, a, dy)
        else:
            k = (0.8 if chorus else 1.0) if sung[i] else poster.PENDING
            _draw(p, _bake(win, st, text, "bold", lpx, ink), x, y, a * k, dy)


def _big_text(text):
    return text.strip("()").lower()


def _shapes(p, A, h, avail, k_line, lage, dark, lite, fade):
    """Capa media: rectángulo y cuarto de círculo tonales que se recolocan en cada línea (in_out, 0,4 s)."""
    cur = poster.blocks(k_line)
    if k_line > 0 and lage < poster.BLOCKS_MOVE:
        cur = poster.blend_blocks(poster.blocks(k_line - 1), cur, effects.in_out(lage / poster.BLOCKS_MOVE))
    (rx, ry, rw, rh), (cx, cy, rr, ang) = cur
    if fade <= 0.01:
        return
    p.setOpacity(fade)
    p.setPen(Qt.NoPen)
    p.setBrush(_c(lite))
    r = rr * h * (1 + 0.25 * A.chorus)  # estribillo: formas más grandes
    p.drawPie(QRectF(cx * avail - r, cy * h - r, 2 * r, 2 * r), round(ang * 16), 90 * 16)
    p.setBrush(_c(dark))
    p.drawRect(QRectF(rx * avail, ry * h, rw * avail * (1 + 0.3 * A.chorus), rh * h))
    p.setBrush(Qt.NoBrush)


def _bars(p, dt, strength, w, h, avail, cols, holes):
    """Momento firma: bloques planos a 30° que entran escalonados, componen un cartel y salen por el otro lado.

    La letra queda en su hueco: los bloques se recortan alrededor de cada texto (recorte rectangular)."""
    n = 4 if strength > 0.75 else 2  # un drop repetido (mitad de fuerza) trae la mitad de bloques
    diag = math.hypot(avail, h)
    ux, uy = poster.bar_dir()
    region = QRegion(0, 0, round(w) + 1, round(h) + 1)
    for r in holes:
        region -= QRegion(r.toAlignedRect())
    p.save()
    p.setClipRegion(region)
    p.setPen(Qt.NoPen)
    p.setOpacity(1.0)
    for i, (key, bx, by, ln, th) in enumerate(poster.BARS[:n]):
        f = poster.bar(dt, i, n)
        if f is None:
            continue
        L = ln * diag
        travel = 0.5 * diag + 0.5 * L + 0.2 * diag
        p.save()
        p.translate(bx * avail + ux * f * travel, by * h + uy * f * travel)
        p.rotate(-poster.ANGLE)
        p.fillRect(QRectF(-L / 2, -th * h / 2, L, th * h), _c(cols[key]))
        p.restore()
    p.restore()


def _marks(p, w, h, avail, ink, off):
    """Primer plano: marcas de registro en las esquinas (como en la prueba de imprenta), al 30 %."""
    p.setOpacity(0.3)
    p.setBrush(Qt.NoBrush)
    p.setPen(_c(ink))
    s, r = 0.014 * h, 0.006 * h
    for fx, fy in ((0.03, 0.05), (0.97, 0.05), (0.03, 0.95), (0.97, 0.95), (0.5, 0.95)):
        x, y = fx * avail + off[0], fy * h + off[1]
        p.drawLine(QPointF(x - s, y), QPointF(x + s, y))
        p.drawLine(QPointF(x, y - s), QPointF(x, y + s))
        p.drawEllipse(QPointF(x, y), r, r)


def _palette(st, rgb):
    pal = st.get(("pal", rgb))
    if pal is None:
        bg, ink, acc, sec = poster.palette(rgb)
        dark, lite = poster.tones(bg, ink)
        pal = st[("pal", rgb)] = {"bg": bg, "ink": ink, "acc": acc, "sec": sec, "dark": dark, "lite": lite,
                                  "tone": color.mix(bg, ink, 0.3), "giant": color.mix(bg, ink, 0.07)}
    return pal


def _solo(win, p, s, h, avail, right, light, pal):
    """Sin letra: la carátula es un bloque de la retícula y 12 bloques planos marcan la música en el pie."""
    side = min(0.42 * h, right - 0.62 * avail)
    pm = s.cover(side)
    cy, k = 0.43 * h, 1 + 0.02 * s.beat
    r = QRectF(right - side, cy - side / 2, side, side)
    p.save()
    p.setOpacity(s.level)
    b = 0.012 * h
    p.fillRect(r.adjusted(-b, -b, b, b), _c(pal["ink"]))
    c = r.center()
    p.drawPixmap(QRectF(c.x() - k * side / 2, c.y() - k * side / 2, k * side, k * side), pm, QRectF(pm.rect()))
    n = 6 if light else 12
    cols_, cw, gut, left, right_ = poster.grid(win.width(), h, win.reserved)
    step = (right_ - left + gut) / n
    for i, lv in enumerate(s.levels(n)):
        hh = (0.012 + 0.11 * lv) * h
        p.fillRect(QRectF(left + i * step, 0.975 * h - hh, step - gut, hh), _c(pal["sec"] if i % 4 == 0 else pal["ink"]))
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, KEY)
    st["baked"] = 0
    light = win.quality.light
    pal = _palette(st, tuple(win.rgb))
    bg, ink, acc = pal["bg"], pal["ink"], pal["acc"]
    st["ink"] = ink
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    dt = now - win.drop_t
    strength = st.get("arc_drop", (0, 1.0))[1]
    if light:
        dx = dy = 0.0
        zoom = 1.0
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        dx, dy = dx * w, dy * w
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)

    # lejos (×0,28): papel horneado
    fk = (w, h, bg, ink, win.reserved, dpr, light)
    if st.get("far_key") != fk:
        st["far_key"], st["far"] = fk, _far(w, h, avail, bg, ink, dpr, light)
    if light:
        p.drawPixmap(0, 0, st["far"])
    else:
        vistas.blit(p, st["far"], w / 2 + 0.28 * dx, h / 2 + 0.28 * dy, min(1.04, zoom), 1.0)

    s = vistas.solo(win, now)
    quiet = not win.snap or win.snap["ad"] or not win.lines or (win.in_gap() and not s)
    words, voices, flat, nl, times, ends = _model(win, st) if win.lines else ([], [], [], [], [], [])
    if not nl:
        quiet = True
    cols_, cw, gut, left, right = poster.grid(w, h, win.reserved)
    top = poster.MARGIN * h

    # qué línea entra y cuál sale (cruce común de arc.py)
    jo, jn, ao, an, tn0 = -1, 0, 0.0, 1.0, None
    if nl:
        jo, jn = arc.pair(times, ends, pos)
        if jn < 0:
            jo, jn = -1, 0
        elif jo >= 0:
            ao, an = arc.crossfade(pos, ends[jo], times[jn])
            tn0 = arc.cross_start(ends[jo], times[jn]) + arc.SHOW * arc.OUT
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la nueva con un fundido corto
        ao, an, tn0 = 0.0, an * sf, None
    last = poster.last_fade(pos, ends[-1]) if nl and jn == len(nl) - 1 else 1.0
    an *= last
    ko = 0.6 * (1 - math.sqrt(max(0.0, ao)))  # cuánto sube la vieja (se ve hasta que la nueva aparece)
    lage = pos - times[jn] if nl else 99.0
    fade = 1 - A.outro

    # medio (×0,55): cifra gigante de la línea y formas tonales
    p.save()
    p.translate(0.55 * dx, 0.55 * dy)
    if nl and fade > 0.01:
        gb = 0.97 * h
        for j, a, off in ((jo, ao * fade, -ko * 0.18 * h),
                          (jn, an * fade, (1 - effects.out_quint((pos - tn0) / 0.4)) * 0.18 * h if tn0 else 0.0)):
            if j >= 0 and a > 0.004:
                g = _giant(win, st, f"{j + 1:02d}", h, pal["giant"])
                gw = g[0].width() / g[0].devicePixelRatio()
                _draw(p, g, right - gw + g[1] + 0.02 * avail, gb, a, off)
    _shapes(p, A, h, avail, jn, lage, pal["dark"], pal["lite"], fade)
    p.restore()

    # cerca (×1): forma del estribillo (segunda voz de color) y retícula de 12 columnas
    ch = A.chorus * fade
    if ch > 0.01:
        p.save()
        p.translate(dx, dy)
        p.setOpacity(1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(pal["sec"]))
        R = 0.42 * h
        p.drawEllipse(QPointF(right - 0.10 * avail, h + 0.08 * h + (1 - effects.out_cubic(ch)) * 0.55 * h), R, R)
        p.setBrush(Qt.NoBrush)
        p.setOpacity(0.07 * ch)
        for x in cols_:
            p.fillRect(QRectF(x - 0.5, 0.03 * h, 1.0, 0.94 * h), _c(ink))
        p.restore()

    if quiet:  # instrumental, anuncio o sin letra: la escena sigue, la letra se apaga
        p.setOpacity(1.0)
        vistas.status(win, p, ink)
        return

    # --- letra (quieta respecto a la cámara): la palabra grande primero, para colocar el círculo ---
    base, maxw, wpx = poster.BASE * h, right - left, poster.WORD * h
    cur, prev = poster.cursor(flat, pos)
    pending = cur is None
    if pending:  # antes de la primera palabra: la primera espera, a media tinta y quieta
        li0 = nl[0]
        cur, age = (li0, next((i for i, x in enumerate(words[li0]) if not x[2]), 0)), 99.0
    else:
        age = pos - words[cur[0]][cur[1]][0]
    if sf < 1:
        prev = None

    def big(li, i):
        t = _big_text(words[li][i][1])
        inv = voices[li] == "v2"  # dúo: la 2.ª voz va invertida (bloque de tinta, texto del color del fondo)
        px = _size(st, t, wpx, maxw)
        hit = _bake(win, st, t, "black", px, bg if inv else ink, ink if inv else None)
        pm, x0, y0 = hit
        d = pm.devicePixelRatio()
        return t, px, hit, (left, base - y0, left + pm.width() / d, base - y0 + pm.height() / d)

    t_cur, px_cur, hit, box = big(*cur)
    pbig = big(*prev) if prev else None

    # círculo de acento (×0,5): se recoloca en cada palabra, siempre a ≥CLEAR de ella; golpe +6 %
    sd = poster.seed(cur[0], cur[1], words[cur[0]][cur[1]][1])
    c1 = poster.place(poster.circle(sd), box, left, right, h)
    if pbig and not pending:
        psd = poster.seed(prev[0], prev[1], words[prev[0]][prev[1]][1])
        c0 = poster.place(poster.circle(psd), pbig[3], left, right, h)
        k = effects.out_quint(age / (poster.MOVE * (1.2 - 0.5 * A.energy)))  # con más energía, maqueta más rápido
        c1 = tuple(a + (b - a) * k for a, b in zip(c0, c1))
    cx, cy, r = c1
    r *= (1 + 0.06 * A.beat) * poster.circle_drop(dt, strength) * (1 - 0.7 * A.outro)

    # cajas de la letra: huecos para los bloques del drop
    lpx = poster.LINE * h
    lx0 = cols_[6]
    place_n, rows_n = _line_place(win, st, words, nl[jn], lpx, lx0, right, top)
    place_o, rows_o = _line_place(win, st, words, nl[jo], lpx, lx0, right, top) if jo >= 0 and ao > 0.004 else ([], 0)
    ly0, ly1 = top - 0.45 * lpx, top + 0.72 * lpx + (max(rows_n, rows_o) - 1) * 1.3 * lpx + 0.45 * lpx
    nfm = QFontMetricsF(_font(st, "black", poster.NUM * h))
    nb = top + nfm.capHeight()
    num_box = QRectF(left - 4, top - 0.3 * nfm.capHeight(), 0.3 * avail, 1.6 * nfm.capHeight())
    snap = win.snap or {}
    ry = poster.RULE * h
    fpx = poster.FOOT * h
    fy = ry + 0.012 * h + fpx
    if poster.bars_on(dt):
        pad = 0.025 * h
        holes = [QRectF(box[0] - pad, box[1] + 0.1 * (box[3] - box[1]) - pad, box[2] - box[0] + 2 * pad,
                        0.8 * (box[3] - box[1]) + 2 * pad),
                 QRectF(lx0 - 0.4 * lpx, ly0, right - lx0 + 0.8 * lpx, ly1 - ly0), num_box,
                 QRectF(left - pad, ry - pad, right - left + 2 * pad, fy - ry + 2 * pad)]
        p.save()
        p.translate(dx, dy)
        _bars(p, dt, strength, w, h, avail, pal, [hr.translated(-dx, -dy) for hr in holes])
        p.restore()

    p.setOpacity(1.0)
    p.setPen(Qt.NoPen)
    p.setBrush(_c(acc))
    p.drawEllipse(QPointF(cx + 0.5 * dx, cy + 0.5 * dy), r, r)
    p.setBrush(Qt.NoBrush)

    dark = 0.25 * A.outro + 0.15 * strength * poster.gather(dt)  # final: se apaga; recogida del drop: −15 %
    if dark > 0.01:
        p.setOpacity(dark)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0))

    # número de línea (01, 02…) y total: el viejo sale hacia arriba y el nuevo sube desde abajo, en su máscara
    p.save()
    p.setClipRect(num_box)
    D = num_box.height()
    kn = 1.0 if tn0 is None else effects.out_quint((pos - tn0) / poster.LINE_ENTER)
    if jo >= 0 and ao > 0.004:
        _draw(p, _bake(win, st, f"{jo + 1:02d}", "black", poster.NUM * h, ink), left, nb, ao, -ko * D)
    num = _bake(win, st, f"{jn + 1:02d}", "black", poster.NUM * h, ink)
    _draw(p, num, left, nb, an, (1 - kn) * D)
    p.restore()
    nw = num[0].width() / num[0].devicePixelRatio()
    _draw(p, _bake(win, st, f"/ {len(nl):02d}", "bold", lpx, ink), left + nw + 0.4 * gut, nb, last)

    # la línea completa, pequeña, arriba a la derecha (columnas 7-12): sale entera, la nueva entra escalonada
    p.save()
    p.setClipRect(QRectF(lx0 - 0.5 * lpx, ly0, right - lx0 + lpx, ly1 - ly0))
    D = ly1 - ly0
    if place_o:
        _small_line(win, st, p, words, nl[jo], place_o, pos, lpx, bg, ink, lambda i: -ko * D, lambda i: ao)
    dl = poster.word_delays(len(words[nl[jn]]))
    ks = [1.0 if tn0 is None else effects.out_quint((pos - tn0 - d) / poster.LINE_ENTER) for d in dl]
    _small_line(win, st, p, words, nl[jn], place_n, pos, lpx, bg, ink, lambda i: (1 - ks[i]) * D,
                lambda i: an * min(1.0, 0.3 + ks[i]))
    p.restore()

    # la palabra grande: sube letra a letra dentro de su máscara; la anterior baja un poco y sale hacia arriba
    fa = last * sf
    nudge = poster.NUDGE * wpx
    fms = [QFontMetricsF(_font(st, "black", px_cur))] + ([QFontMetricsF(_font(st, "black", pbig[1]))] if pbig else [])
    y_top = base - max(fm.ascent() for fm in fms)  # máscara a la altura de la letra (con tildes), no del pixmap
    y_bot = base + max(fm.descent() for fm in fms)
    D = y_bot - y_top
    k_solo = 1.0
    if s:  # la palabra grande cede el ancho de la carátula
        _solo(win, p, s, h, avail, right, light, pal)
        k_solo = 1 - 0.42 * s.level
    p.save()
    p.translate(left * (1 - k_solo), base * (1 - k_solo))
    p.scale(k_solo, k_solo)
    p.setClipRect(QRectF(left - 0.05 * h, y_top, w, D))
    if pbig and not pending and age < poster.EXIT:
        k = poster.leave(age)
        _draw(p, pbig[2], left + pbig[2][1], base, fa, nudge * (1 - k) - k * D)
    pm, x0, y0 = hit
    d = pm.devicePixelRatio()
    pw = pm.width() / d
    t_next = poster.next_start(flat, pos)
    ay = nudge * poster.antic(pos, t_next)
    x = left + x0
    if pending:
        _draw(p, hit, x, base, poster.PENDING * fa)
    else:
        cuts = _columns(st, t_cur, px_cur, x0, pw)
        delays = poster.letter_delays(len(cuts), (t_next - pos + age) if t_next else 1.0)
        if age >= poster.ENTER + delays[-1]:
            _draw(p, hit, x, base, fa, ay)
        else:
            p.setOpacity(fa)
            for (a, b), dl_ in zip(cuts, delays):
                k = poster.enter(age, dl_)
                if k <= 0:
                    continue
                p.drawPixmap(QRectF(left + a, box[1] + (1 - k) * D + ay, b - a, pm.height() / d), pm,
                             QRectF(a * d, 0, (b - a) * d, pm.height()))
    p.restore()

    # pie del cartel: filete, subrayado de la palabra que suena, título y artista en la rejilla
    p.setOpacity(1.0)
    rt = max(2.0, 0.003 * h)
    p.fillRect(QRectF(left, ry, right - left, rt), _c(ink))
    if not pending:
        bw = (box[2] - box[0]) * k_solo * poster.progress(flat, pos)
        p.fillRect(QRectF(left, ry + rt - 0.012 * h, bw, 0.012 * h), _c(ink))
    if snap.get("title"):
        _draw(p, _bake(win, st, snap["title"], "bold", fpx, ink), left, fy)
    if snap.get("artist"):
        _draw(p, _bake(win, st, snap["artist"], "regular", fpx, ink), cols_[6], fy)

    # primer plano (×1,3): marcas de registro
    _marks(p, w, h, avail, ink, (1.3 * dx, 1.3 * dy))

    # precalentado: siguiente palabra grande, siguiente línea y su número, con lo que sobre del presupuesto
    n = None if t_next is None else next((f for f in flat if f[0] == t_next), None)
    if n and st["baked"] < BAKES:
        big(n[1], n[2])
    if jn + 1 < len(nl) and pos > times[jn + 1] - 1.0:
        li = nl[jn + 1]
        for x_ in words[li]:
            if st["baked"] >= BAKES:
                break
            _bake(win, st, x_[1], "bold", lpx, ink)
        if st["baked"] < BAKES:
            _line_place(win, st, words, li, lpx, lx0, right, top)
        if st["baked"] < BAKES:
            _bake(win, st, f"{jn + 2:02d}", "black", poster.NUM * h, ink)
        if st["baked"] < BAKES:
            _giant(win, st, f"{jn + 2:02d}", h, pal["giant"])
    p.setOpacity(1.0)

"""Cartel: pintura del cartel suizo (la lógica va en poster.py). Plano: sin brillos, sin sombras, sin bloom."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontInfo, QFontMetricsF, QPainter, QPixmap

from brillomusical import color, effects, kinetic, poster, vistas

KEY = "poster"
CACHE = 150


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


def _bake(win, st, text, kind, px, rgb, block=None):
    """Texto en una imagen ajustada a la tinta: (pixmap, x del origen, y de la línea base) en px lógicos.

    block: color de un bloque detrás (dúo: texto invertido). La caché lleva tope (CACHE entradas)."""
    cache = st.setdefault("pms", {})
    key = (text, kind, round(px), rgb, block)
    hit = cache.get(key)
    if hit:
        return hit
    font = _font(st, kind, px)
    fm = QFontMetricsF(font)
    tight = fm.tightBoundingRect(text)
    pad = round(0.07 * px) if block else 2
    x0 = pad - min(0.0, tight.left())
    width = max(tight.right(), fm.horizontalAdvance(text)) - min(0.0, tight.left()) + 2 * pad
    top = min(tight.top(), -fm.capHeight()) if block else tight.top()  # el bloque cubre al menos la altura de mayúscula
    y0 = pad - top
    height = max(tight.bottom(), 0.0) - top + 2 * pad
    dpr = win.devicePixelRatioF()
    pm = QPixmap(max(1, round(width * dpr)), max(1, round(height * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(*block) if block else Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setFont(font)
    q.setPen(QColor(*rgb))
    q.drawText(QPointF(x0, y0), text)
    q.end()
    if len(cache) > CACHE:
        cache.clear()
    cache[key] = hit = (pm, x0, y0)
    return hit


def _size(st, text, px, maxw):
    """Tamaño de la palabra grande: WORD·alto si cabe; si no, lo que quepa en el ancho de la rejilla."""
    cache = st.setdefault("sizes", {})
    key = (text, round(px), round(maxw))
    v = cache.get(key)
    if v is None:
        if len(cache) > CACHE:
            cache.clear()
        w = QFontMetricsF(_font(st, "black", px)).horizontalAdvance(text)
        v = cache[key] = px if w <= maxw else max(px * maxw / w, px * 0.25)
    return v


def _draw(p, hit, x, base, frac=1.0, side=None, keep_end=False, alpha=1.0):
    """Vuelca un texto horneado con su origen en (x, base). frac/side: parte visible de la máscara.

    side "up": la máscara corre en vertical; "right": en horizontal. keep_end: se ve el final (abajo o
    derecha) y no el principio: así la anterior sale por el lado contrario al que entra la nueva."""
    pm, x0, y0 = hit
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr, pm.height() / dpr
    dst = QRectF(x - x0, base - y0, w, h)
    src = QRectF(0, 0, pm.width(), pm.height())
    if side and frac < 1:
        if frac <= 0:
            return dst
        if side == "up":
            cut = h * (1 - frac)
            if keep_end:  # lo que se ve es la parte de arriba (la de abajo ya la ocupa la nueva)
                dst.setHeight(h - cut)
                src.setHeight(pm.height() * (1 - cut / h))
            else:
                dst.setTop(dst.top() + cut)
                src.setTop(pm.height() * cut / h)
        else:
            cut = w * (1 - frac)
            if keep_end:
                dst.setLeft(dst.left() + cut)
                src.setLeft(pm.width() * cut / w)
            else:
                dst.setWidth(w - cut)
                src.setWidth(pm.width() * (1 - cut / w))
    p.setOpacity(max(0.0, min(1.0, alpha)))
    p.drawPixmap(dst, pm, src)
    return dst


def _model(win, st):
    """[[(inicio, texto, coro)], …] por línea, y voces: se calcula una vez por canción."""
    m = st.get("model")
    if m is None:
        words = [[(x[0], x[2], bool(x[3])) for x in line["words"]] for line in win.model]
        m = st["model"] = (words, [line["agent"] or "v1" for line in win.model],
                           sum(1 for ws in words if ws), poster.flatten(words))
    return m


def _big_text(text):
    return text.strip("()").lower()


def paint(win, p, now, w, h):
    st = vistas.state(win, KEY)
    light = win.quality.light
    rgb = tuple(win.rgb)
    dk = round(poster.drop_k(now - win.drop_t) * 6) / 6  # drop: 7 pasos (el texto invertido se hornea por color)
    pk = ("pal", rgb, dk)
    pal = st.get(pk)
    if pal is None:
        base_pal = poster.palette(rgb)
        d = poster.drop_palette(base_pal)
        pal = st[pk] = tuple(color.mix(a, b, dk) for a, b in zip(base_pal, d))
    bg, ink, acc = pal
    p.fillRect(QRectF(0, 0, w, h), QColor(*bg))
    if vistas.status(win, p, ink):
        return
    words, voices, total, flat = _model(win, st)
    pos = win.position()
    idx = win.line_index(pos)
    show = max(idx, 0)
    while show > 0 and not words[show]:  # fin de estrofa (línea vacía): sigue la anterior en el cartel
        show -= 1
    if not words[show]:
        show = next((i for i, ws in enumerate(words) if ws), 0)
    cols, cw, gut, left, right = poster.grid(w, h, win.reserved)

    cur, prev = poster.cursor(flat, pos)
    if cur is None:  # antes de la primera palabra: la primera espera, a media tinta y sin animar
        first = next((i for i, x in enumerate(words[show]) if not x[2]), 0)
        cur, age, pending = (show, first), 99.0, True
    else:
        age, pending = pos - words[cur[0]][cur[1]][0], False
    sd = poster.seed(cur[0], cur[1], words[cur[0]][cur[1]][1])
    psd = poster.seed(prev[0], prev[1], words[prev[0]][prev[1]][1]) if prev else sd

    # número de línea (01, 02…) y total, arriba a la izquierda; entra con máscara al cambiar de línea
    lt = win.lines[show][0]
    lage = pos - lt if idx >= 0 else 99.0  # antes de la primera línea: quieta, sin entrada
    lk = 1.0 if light else poster.out_expo(lage / poster.LINE_IN)
    la = 0.4 + 0.6 * poster._clamp(lage / 0.12) if light else 1.0  # Ligera: fundido corto, nunca en blanco
    top = poster.MARGIN * h
    num = _bake(win, st, f"{show + 1:02d}", "black", poster.NUM * h, ink)
    nw = num[0].width() / num[0].devicePixelRatio()
    _draw(p, num, left, top + num[2], lk, None if light else "up", keep_end=True, alpha=la)
    _draw(p, _bake(win, st, f"/ {total:02d}", "bold", poster.LINE * h, ink), left + nw + 0.4 * gut, top + num[2], alpha=la)

    # la línea completa, pequeña, arriba a la derecha (columnas 7-12), con la palabra que suena invertida
    lpx = poster.LINE * h
    line = words[show]
    lines_c = st.setdefault("lines", {})
    lkey = (show, w, h, win.reserved)
    place = lines_c.get(lkey)
    if place is None:
        if len(lines_c) > CACHE:
            lines_c.clear()
        x0, maxw = cols[6], right - cols[6]
        pms = [_bake(win, st, x[1], "bold", lpx, ink) for x in line]
        widths = [hp[0].width() / hp[0].devicePixelRatio() - 4 for hp in pms]
        place = []
        for row, ids in enumerate(kinetic.wrap(widths, 0.32 * lpx, maxw)):
            x = x0
            for i in ids:
                place.append((i, x, top + 0.72 * lpx + row * 1.3 * lpx, widths[i]))
                x += widths[i] + 0.32 * lpx
        lines_c[lkey] = place
    sung = [x[0] <= pos for x in line]
    now_i = max((i for i, s in enumerate(sung) if s), default=-1)
    p.save()
    p.setClipRect(QRectF(cols[6] - 0.5 * lpx, 0, (right - cols[6] + lpx) * lk, h))  # barrido de la línea nueva
    for i, x, y, ww in place:
        text, chorus = line[i][1], line[i][2]
        if i == now_i:  # la que suena: bloque de tinta con el texto del color del fondo
            p.setOpacity(la)
            p.fillRect(QRectF(x - 0.18 * lpx, y - 0.95 * lpx, ww + 0.36 * lpx, 1.3 * lpx), QColor(*ink))
            _draw(p, _bake(win, st, text, "bold", lpx, bg), x, y, alpha=la)
        else:
            a = (0.8 if chorus else 1.0) if sung[i] else poster.PENDING
            _draw(p, _bake(win, st, text, "bold", lpx, ink), x, y, alpha=a * la)
    p.restore()

    # la palabra grande: entra con máscara (desde abajo o desde la izquierda) y la anterior sale cortada
    base, maxw, wpx = poster.BASE * h, right - left, poster.WORD * h

    def big(li, i):
        t = _big_text(words[li][i][1])
        inv = voices[li] == "v2"  # dúo: la 2.ª voz va invertida (bloque de tinta, texto del color del fondo)
        hit = _bake(win, st, t, "black", _size(st, t, wpx, maxw), bg if inv else ink, ink if inv else None)
        pm, x0, y0 = hit
        dpr = pm.devicePixelRatio()
        x = left + x0  # el borde de la tinta (o del bloque) sobre la rejilla
        return hit, x, (left, base - y0, left + pm.width() / dpr, base - y0 + pm.height() / dpr)

    hit, x, box = big(*cur)
    phit = big(*prev) if prev else None

    # círculo de acento: se recoloca en 0,2 s (out_expo; en Ligera salta), siempre a ≥CLEAR de la palabra
    k = 1.0 if light or not prev else poster.out_expo(age / poster.MOVE)
    c1 = poster.place(poster.circle(sd), box, left, right, h)
    c0 = poster.place(poster.circle(psd), phit[2], left, right, h) if phit else c1
    cx, cy, r = (a + (b - a) * k for a, b in zip(c0, c1))
    beat = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.2)
    r *= 1 + 0.08 * beat  # golpe: el círculo crece (único canal)
    p.setOpacity(1.0)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*acc))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setBrush(Qt.NoBrush)

    side, fnew, fold = poster.wipe(age, sd, light)
    if phit and fold > 0 and not pending:
        if side:
            _draw(p, phit[0], phit[1], base, fold, side, keep_end=side != "up")
        else:
            _draw(p, phit[0], phit[1], base, alpha=fold)
    if pending:
        _draw(p, hit, x, base, alpha=poster.PENDING)
    elif side:
        _draw(p, hit, x, base, fnew, side, keep_end=side == "up")
    else:
        _draw(p, hit, x, base, alpha=fnew)

    # pie del cartel: filete, título y artista en la rejilla
    snap = win.snap or {}
    ry = poster.RULE * h
    p.setOpacity(1.0)
    rt = max(2.0, 0.003 * h)
    p.fillRect(QRectF(left, ry, right - left, rt), QColor(*ink))
    if not pending:  # subrayado de la palabra que suena: crece sobre el filete mientras dura (hasta el ancho de la palabra)
        bw = (box[2] - box[0]) * poster.progress(flat, pos)
        p.fillRect(QRectF(left, ry + rt - 0.012 * h, bw, 0.012 * h), QColor(*ink))
    fpx = poster.FOOT * h
    fy = ry + 0.012 * h + fpx
    if snap.get("title"):
        _draw(p, _bake(win, st, snap["title"], "bold", fpx, ink), left, fy)
    if snap.get("artist"):
        _draw(p, _bake(win, st, snap["artist"], "regular", fpx, ink), cols[6], fy)
    p.setOpacity(1.0)

"""Lava (pintura): lámpara de lava por capas con paralaje, gota central con la palabra y línea de contexto.

Capas: vidrio lejano (horneado, ×0,28) → gotas de atrás desenfocadas (sprites, ×0,55) → gotas vectoriales que
se funden (×1) → grieta del drop → gotas grandes de primer plano (×1,3) → gota central y letra (quietas).
Toda la lava de delante usa el mismo degradado de pantalla: al solaparse, las formas se funden sin costuras.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)

from . import arc, color, effects, lava, lyrics, vinyl, vistas

HERO_PX, LINE_PX = 0.17, 0.074  # cuerpo de la palabra central y de la línea (·alto)
BAKES = 3  # palabras horneadas como mucho por fotograma (salvo las que hacen falta ya)
PMS_MAX, LINES_MAX = 110, 6


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = st[key] = QFont("Segoe UI Black")
        f.setStyleHint(QFont.SansSerif)
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Black)
    return f


def pad_of(px):
    """Margen del pixmap de palabra: deja sitio a las tildes de las mayúsculas (§9)."""
    return max(6, math.ceil(0.22 * px))


def word_pm(st, text, px, rgb, halo, dpr, force=False):
    """(imagen, margen) de la palabra; halo: borde oscuro horneado para leerse encima de la lava.
    None si este fotograma ya horneó BAKES (salvo force)."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, halo, dpr)
    out = cache.get(key)
    if out is not None or (not force and st.get("baked", 0) >= BAKES):
        return out
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = pad_of(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    path.setFillRule(Qt.WindingFill)
    if halo:
        for width, a in ((0.32, 45), (0.20, 90), (0.11, 235)):
            q.strokePath(path, QPen(QColor(12, 5, 14, a), width * px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.fillPath(path, QColor(*rgb))
    q.end()
    while len(cache) >= PMS_MAX:  # la más antigua; nunca clear() entero (tirón al cambiar de línea)
        cache.pop(next(iter(cache)))
    out = cache[key] = (pm, pad)
    return out


# --- escena horneada ---

def _margin(w, h):
    return math.ceil(0.024 * max(w, h))


def _far(w, h, avail, rgb, low, dpr):
    """Vidrio oscuro de la lámpara con margen para la cámara: degradado, columna de luz, bombilla, reflejos y viñeta."""
    m = _margin(w, h)
    top, bottom = lava.background(rgb)
    pm, q = _pixmap(w + 2 * m, h + 2 * m, dpr)
    q.translate(m, m)
    full = QRectF(-m, -m, w + 2 * m, h + 2 * m)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*top))
    g.setColorAt(1, QColor(*bottom))
    q.fillRect(full, g)
    q.save()  # columna de luz vertical de la lámpara
    q.translate(avail / 2, 0.55 * h)
    q.scale(0.32, 1.0)
    r = QRadialGradient(QPointF(0, 0), 0.75 * h)
    r.setColorAt(0, QColor(*low, 46))
    r.setColorAt(1, QColor(*low, 0))
    q.fillRect(QRectF(-2 * w, -h, 4 * w, 2 * h), r)
    q.restore()
    r = QRadialGradient(QPointF(avail / 2, h * 1.05), 0.7 * h)  # la bombilla, abajo
    r.setColorAt(0, QColor(*low, 110))
    r.setColorAt(1, QColor(*low, 0))
    q.fillRect(full, r)
    for x, wd, a in ((0.10, 0.035, 16), (0.135, 0.008, 22), (0.86, 0.05, 10)):  # reflejos del vidrio
        g = QLinearGradient(x * avail, 0, (x + wd) * avail, 0)
        g.setColorAt(0, QColor(255, 255, 255, 0))
        g.setColorAt(0.5, QColor(255, 255, 255, a))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        q.fillRect(QRectF(x * avail, -m, wd * avail, h + 2 * m), g)
    v = QRadialGradient(QPointF(avail / 2, 0.5 * h), 0.85 * max(w, h))
    v.setColorAt(0.45, QColor(0, 0, 0, 0))
    v.setColorAt(1, QColor(0, 0, 0, 170))
    q.fillRect(full, v)
    q.end()
    return pm, m


def _sprites():
    """Brillo especular (volumen) y gota desenfocada (blanca: se tiñe; también es el resplandor)."""
    gloss, q = _pixmap(128, 128, 1.0)
    g = QRadialGradient(64, 64, 64)
    g.setColorAt(0, QColor(255, 255, 255, 120))
    g.setColorAt(0.5, QColor(255, 255, 255, 40))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    q.fillRect(gloss.rect(), g)
    q.end()
    soft, q = _pixmap(256, 256, 1.0)  # grande: se pinta sin suavizado (es borroso de por sí)
    g = QRadialGradient(128, 128, 128)
    g.setColorAt(0, QColor(255, 255, 255, 255))
    g.setColorAt(0.55, QColor(255, 255, 255, 200))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    q.fillRect(soft.rect(), g)
    q.end()
    return gloss, soft


def _tint(st, pm, rgb):
    key = ("tint", rgb)
    out = st.get(key)
    if out is None:
        out = st[key] = QPixmap(pm)
        q = QPainter(out)
        q.setCompositionMode(QPainter.CompositionMode_SourceIn)
        q.fillRect(out.rect(), QColor(*rgb))
        q.end()
    return out


def _veil(avail, h, dpr):
    """Velo de lectura detrás de la línea."""
    w, vh = 0.96 * avail, 0.40 * h  # cubre 2 filas: se pinta sin escalar
    pm, q = _pixmap(w, vh, dpr)
    q.translate(w / 2, vh / 2)
    q.scale(1.0, vh / w)
    g = QRadialGradient(QPointF(0, 0), w / 2)
    g.setColorAt(0, QColor(*lava.NIGHT, 235))
    g.setColorAt(0.6, QColor(*lava.NIGHT, 150))
    g.setColorAt(1, QColor(*lava.NIGHT, 0))
    q.fillRect(QRectF(-w, -w, 2 * w, 2 * w), g)
    q.end()
    return pm


def _taper(pts, cw, ch, w0, w1):
    """Polígono de una fisura que se afina de w0 a w1 a lo largo de la polilínea `pts` (coordenadas unidad)."""
    xy = [(cw / 2 * (1 + 0.93 * x), ch / 2 * (1 + 0.8 * y)) for x, y in pts]  # 0,93: el halo cabe en la imagen
    top, bottom = [], []
    n = len(xy)
    for k, (x, y) in enumerate(xy):
        a, b = xy[max(0, k - 1)], xy[min(n - 1, k + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dx, dy) or 1.0
        wd = (w0 + (w1 - w0) * k / max(1, n - 1)) * (0.75 + 0.5 * effects.noise(k * 2.3 + x * 0.01)) / 2
        top.append(QPointF(x - dy / d * wd, y + dx / d * wd))
        bottom.append(QPointF(x + dy / d * wd, y - dx / d * wd))
    path = QPainterPath(top[0])
    for pt in top[1:] + bottom[::-1]:
        path.lineTo(pt)
    path.closeSubpath()
    return path


def _crack(avail, h, kind, low, high, dpr):
    """Grieta horneada (fisura que se afina hacia los lados + 6 vetas) en uno de tres calores:
    hot (núcleo blanco y halo del acento), warm (núcleo del acento), cold (brasa roja oscura)."""
    cw, ch = 0.86 * avail, 0.15 * h
    pm, q = _pixmap(cw, ch, dpr)
    main, veins = lava.crack_shape()
    if kind != "cold":  # charco de luz alrededor de la grieta
        q.save()
        q.translate(cw / 2, ch / 2)
        q.scale(1.0, 0.95 * ch / cw)  # el charco cabe entero en la imagen: sin bordes rectos
        g = QRadialGradient(QPointF(0, 0), cw / 2)
        g.setColorAt(0, QColor(*high, 150 if kind == "hot" else 80))
        g.setColorAt(1, QColor(*high, 0))
        q.fillRect(QRectF(-cw, -cw, 2 * cw, 2 * cw), g)
        q.restore()
    half = len(main) // 2  # dos mitades desde el centro: gruesa en medio, fina en las puntas
    paths = [_taper(main[half::-1], cw, ch, 0.034 * h, 0.003 * h), _taper(main[half:], cw, ch, 0.034 * h, 0.003 * h)]
    paths += [_taper(v, cw, ch, 0.013 * h, 0.001 * h) for v in veins]
    core = {"hot": lava.WHITE, "warm": color.mix(high, lava.WHITE, 0.25), "cold": color.mix(lava.EMBER, high, 0.15)}[kind]
    halo = {"hot": high, "warm": low, "cold": lava.EMBER}[kind]
    layers = ((0.05, 45), (0.028, 90), (0.013, 170)) if kind != "cold" else ((0.012, 90),)
    for pa in paths:
        for wd, a in layers:
            q.strokePath(pa, QPen(QColor(*halo, a), wd * h, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for pa in paths:
        q.fillPath(pa, QColor(*core))
    x, y = main[half]  # une las dos mitades sin muesca
    q.setBrush(QColor(*core))
    q.drawEllipse(QPointF(cw / 2 * (1 + 0.93 * x), ch / 2 * (1 + 0.8 * y)), 0.014 * h, 0.012 * h)
    q.end()
    return pm


def _scene(win, st, w, h, low, high, dpr):
    """Capas horneadas: lo principal en el primer fotograma; las tres grietas, una por fotograma después."""
    key = (w, h, tuple(win.rgb), win.reserved, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        avail = w - win.reserved
        far, m = _far(w, h, avail, tuple(win.rgb), high, dpr)  # el tono alto: el bajo sobre negro sale marrón
        st["scene"] = {"far": far, "m": m, "veil": _veil(avail, h, dpr), "crack": {}}
        for k in [k for k in st if isinstance(k, tuple) and k[0] == "tint"]:
            del st[k]
        return st["scene"]
    S = st["scene"]
    for kind in ("hot", "warm", "cold"):
        if kind not in S["crack"]:
            S["crack"][kind] = _crack(w - win.reserved, h, kind, low, high, dpr)
            break
    return S


# --- gotas ---

def _bridge(p, a, b):
    pts = lava.bridge(*a, *b)
    if pts is None:
        return
    p1a, c1, c2, p2a, p2b, c3, c4, p1b = (QPointF(*v) for v in pts)
    path = QPainterPath(p1a)
    path.cubicTo(c1, c2, p2a)
    path.lineTo(p2b)
    path.cubicTo(c3, c4, p1b)
    path.closeSubpath()
    path.setFillRule(Qt.WindingFill)  # con las gotas solapadas el cuello se cruza: sin agujeros
    p.drawPath(path)


def _hero_path(cx, cy, rx, ry, pos, bumps=None):
    """Gota central: contorno de 10 puntos que respira con la canción, suavizado (Catmull-Rom → bezier)."""
    n = 10
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + 0.035 * math.sin(pos * 2.1 + 2 * a) + 0.025 * math.sin(-pos * 3.3 + 3 * a + 1)
        if bumps:  # sin letra: la gota se deforma con el visualizador
            k += bumps[i]
        pts.append(QPointF(cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    path = QPainterPath(pts[0])
    for i in range(n):
        a, b, c, d = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        path.cubicTo(b + (c - a) / 6, c - (d - b) / 6, c)
    return path


def _grad(h, low, high):
    g = QLinearGradient(0, h, 0, 0)
    g.setColorAt(0.08, QColor(*low))
    g.setColorAt(0.85, QColor(*high))
    return QBrush(g)


def _pools(p, w, h, pos, outro):
    for up, base, away in ((1, 0.0, 1), (0, h, -1)):  # charcos arriba y abajo, de donde nacen (el final llena el de abajo)
        grow = 1 + (2.2 * outro if not up else -0.6 * outro)
        path = QPainterPath(QPointF(0, base - away * 2))
        for k in range(33):
            u = k / 32
            d = (0.006 + 0.028 * effects.noise(u * 9 + 7 * up + 0.12 * pos)) * grow
            path.lineTo(w * u, base + away * h * d)
        path.lineTo(w, base - away * 2)
        p.drawPath(path)


# --- letra ---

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
            if not lyrics.words(win.lines[i][1]):  # hueco instrumental: no retiene la línea siguiente
                ends.append(t)
                continue
            ends.append(mo["end"] if mo and mo.get("end", 0) > t else nxt)
        out = st["ends"] = (key, times, ends)
    return out[1], out[2]


def _line(win, st, idx, w, h, c_high, dpr):
    """Composición de la línea idx, una vez: filas sin palabra huérfana, sitios, tiempos, tamaño de la burbuja."""
    lines = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, c_high, dpr)
    out = lines.get(key)
    if out is not None:
        return out
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = {"v2": color.mix(lava.WHITE, c_high, 0.45), "v1000": color.mix(lava.WHITE, c_high, 0.25)}.get(agent, lava.WHITE)
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    avail = w - win.reserved
    px = LINE_PX * h
    while True:  # 1 o 2 filas partidas cerca del 55 %; si no cabe, letra un 8 % más pequeña
        fm = QFontMetricsF(_font(st, px))
        widths = [fm.horizontalAdvance(x) * (0.75 if b else 1.0) for x, b in zip(words, bgs)]
        space = 0.30 * px
        rows = vinyl.split_rows(widths, space, 0.86 * avail)
        if rows is not None or px <= 9:
            break
        px *= 0.92
    if rows is None:  # ponytail: ni a 9 px cabe (palabra absurda): se encoge al pintar
        rows = [list(range(len(words)))]
    lh = 1.12 * px
    top = lava.LINE_Y * h - lh * len(rows) / 2
    boxes = [None] * len(words)  # (x del texto, y de arriba de la fila, ancho del texto, escala)
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        for i in row:
            boxes[i] = (x, top + r * lh, widths[i], 0.75 if bgs[i] else 1.0)
            x += widths[i] + space
    hero, hr = [], lava.HERO_R * h
    for text, b in zip(words, bgs):  # tamaño de la palabra y de la burbuja que la envuelve
        hp = HERO_PX * h
        tw = QFontMetricsF(_font(st, hp)).horizontalAdvance(text)
        hp = max(8.0, hp * min(1.0, 0.66 * avail / max(1.0, tw)))
        tw = tw * hp / (HERO_PX * h) * (0.72 if b else 1.0)
        rx = max(hr * 1.12, tw / 2 / 0.82 + 0.02 * h)
        hero.append((hp, rx, min(max(hr, 0.42 * rx), 0.24 * h), 0.72 if b else 1.0))
    times, start = lyrics.word_times(win.lines, idx), win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    durs = [(times[i + 1] if i + 1 < len(times) else end) - t for i, t in enumerate(times)]
    while len(lines) >= LINES_MAX:
        lines.pop(next(iter(lines)))
    out = lines[key] = {"words": words, "px": px, "lh": lh, "rows": rows, "boxes": boxes, "hero": hero,
                        "tint": tint, "times": times, "durs": durs, "start": start}
    return out


def _current(win, st, new, pos, w, h, c_high, dpr):
    """[(línea, i), (línea, i)]: la palabra de la burbuja (incluida la que va a sonar en ANT s) y la anterior."""
    found = []
    for li in range(min(new + 1, len(win.lines) - 1), max(-1, new - 3), -1):
        L = _line(win, st, li, w, h, c_high, dpr)
        for i in range(min(len(L["words"]), len(L["times"])) - 1, -1, -1):
            if L["times"][i] <= pos + lava.ANT:
                found.append((L, i))
                if len(found) == 2:
                    return found
    return found + [(None, None)] * (2 - len(found))


def _draw_line(st, p, L, pos, accent, dpr, light, alpha, age=0.0, old_age=None):
    """Línea de contexto. Nueva: sube en ola y marca la que suena solo con su color. Vieja: gotea y se apaga."""
    px, n = L["px"], len(L["words"])
    for i in range(min(n, len(L["times"]))):
        if L["boxes"][i] is None:
            continue
        x, y, tw_px, s = L["boxes"][i]
        tw = pos - L["times"][i]
        base = word_pm(st, L["words"][i], px, L["tint"], True, dpr, force=old_age is not None)
        if base is None:  # presupuesto agotado (salto): aparece en el siguiente fotograma, dentro del fundido
            continue
        pm, pad = base
        pw, ph = pm.width() / dpr * s, pm.height() / dpr * s
        rx, ry = x - pad * s, y + (L["lh"] - ph) / 2
        if old_age is not None:  # sale entera a la vez: la opacidad la da el cruce
            a = alpha * (0.9 if tw >= 0 else 0.5)
            if a < 0.02:  # ya no se ve: no gastar columnas
                continue
            if light:
                p.setOpacity(a)
                p.drawPixmap(QRectF(rx, ry + 1.2 * px * (old_age / lava.LIGHT_MELT) ** 2, pw, ph), pm, QRectF(pm.rect()))
                continue
            sw = max(4.0, 0.13 * px)  # derretido: columnas que caen y se estiran cada una a su ritmo
            fx = pm.width() / pw
            p.setOpacity(a)
            for j in range(math.ceil(pw / sw)):
                m = lava.melt(old_age, i * 40 + j)
                if m is None:
                    return
                dy, sy = m
                cw = min(sw, pw - j * sw)
                p.drawPixmap(QRectF(rx + j * sw, ry + dy * px, cw + 0.5, ph * sy), pm,
                             QRectF(j * sw * fx, 0, cw * fx, pm.height()))
            continue
        dy, ea = lava.enter(age, i, n)
        # la última no le pasa la marca a nadie de esta línea: la mantiene hasta su final
        sa, mark, sc = lava.slot(tw, L["durs"][i] + (lava.ANT if i == n - 1 else 0.0))
        a = alpha * ea * sa * (0.85 if s < 1 else 1.0)
        if a <= 0.004:
            continue
        cx, cy = rx + pw / 2, ry + ph / 2 + dy * px
        r = QRectF(cx - pw * sc / 2, cy - ph * sc / 2, pw * sc, ph * sc)
        if mark < 1:
            p.setOpacity(a * (1 - mark))
            p.drawPixmap(r, pm, QRectF(pm.rect()))
        if mark > 0:
            hot = (word_pm(st, L["words"][i], px, accent, True, dpr) or base)[0]
            p.setOpacity(min(0.9, alpha * ea * mark))
            p.drawPixmap(r, hot, QRectF(hot.rect()))
            bw, bh = tw_px * sc, max(2.0, 0.075 * px)  # lava fundida bajo la palabra: «se la llevó la burbuja»
            by = cy + 0.40 * px * s
            p.setOpacity(alpha * ea * mark * 0.35)
            p.setBrush(QColor(*accent))
            p.drawRoundedRect(QRectF(cx - bw / 2 - bh, by - bh, bw + 2 * bh, 3 * bh), 1.5 * bh, 1.5 * bh)
            p.setOpacity(alpha * ea * mark)
            p.drawRoundedRect(QRectF(cx - bw / 2, by, bw, bh), bh / 2, bh / 2)


def _prebake(st, L, accent, ink, dpr):
    """Con lo que sobre del presupuesto: palabras de la línea, las de la burbuja y las marcadas."""
    for i, text in enumerate(L["words"]):
        for args in ((L["px"], L["tint"], True), (L["hero"][i][0], ink, False), (L["px"], accent, True)):
            if st.get("baked", 0) >= BAKES:
                return
            word_pm(st, text, *args, dpr)


# --- pintura ---

def _solo(p, s, cx, cy, r, hot, light):
    """Sin letra: carátula redonda dentro de la gota central, con el borde fundido, y burbujas al golpe."""
    pm = s.cover(round(2 * r))
    r *= 1 + 0.025 * s.beat
    edge = _hero_path(cx, cy, r, r, s.pos * 1.4)  # contorno que ondula: borde fundido
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setOpacity(s.level)
    p.setClipPath(edge)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(cx - 1.08 * r, cy - 1.08 * r, 2.16 * r, 2.16 * r), pm, QRectF(pm.rect()))
    p.setClipping(False)
    p.setBrush(Qt.NoBrush)
    for width, alpha in ((0.13, 90), (0.055, 255)):
        p.setPen(QPen(QColor(*hot, alpha), width * r))
        p.drawPath(edge)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(*hot))
    for i in range(3 if light else 6):  # el golpe suelta burbujas alrededor
        a = 2 * math.pi * (i + effects.jit(i)) / (3 if light else 6)
        d = r * (1.55 + 0.45 * (1 - s.beat))
        rr = r * (0.05 + 0.07 * effects.jit(i, 2)) * s.beat
        if rr > 0.5:
            p.drawEllipse(QPointF(cx + d * math.cos(a), cy + d * math.sin(a)), rr, rr)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "lava")
    st["baked"] = 0
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    rgb = tuple(win.rgb)
    low, high, ink = lava.tones(rgb)
    s_low, s_high = lava.second(rgb)
    S = _scene(win, st, w, h, low, high, dpr)
    if "sprites" not in st:
        st["sprites"] = _sprites()
    gloss, soft = st["sprites"]
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    song = bool(win.snap and not win.snap["ad"] and win.lines)
    quiet = lava.calm(pos, win.gaps) if song else 1.0  # sin letra: una gota tranquila detrás del mensaje
    drop_dt = now - win.drop_t
    last = st.get("last_pos")
    st["last_pos"] = pos
    st["phase"] = lava.advance(st.get("phase", pos), pos - last if last is not None else 0.0,
                               lava.speed(A.lift, A.chorus, A.outro, quiet, drop_dt))
    phase = st["phase"]
    avail = w - win.reserved
    side = max(w, h)
    dx, dy, zoom = (0.0, 0.0, 1.0) if light else arc.camera(pos, A.lift, A.beat, A.drop)

    # --- lejos: vidrio (×0,28) ---
    far, m = S["far"], S["m"]
    p.setCompositionMode(QPainter.CompositionMode_Source)  # opaco: sin mezclar, la mitad de coste
    # solo desplazado (sin zoom): escalar la pantalla entera costaba ~2 ms
    p.drawPixmap(QPointF(round(0.28 * dx * side) - m, round(0.28 * dy * side) - m), far)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setPen(Qt.NoPen)

    # --- medio: gotas de atrás desenfocadas (×0,55) ---
    cold = round(A.outro, 1)  # tintes por pasos de 0,1: caché pequeña
    p.setRenderHint(QPainter.SmoothPixmapTransform, False)
    back = _tint(st, soft, lava.cool(high, cold))
    # estrofa en penumbra, final apagado, recogida del drop; el instrumental queda al 70 %. Se oscurecen los
    # colores de las gotas (sin una pasada a pantalla completa); la gota central queda encendida.
    dim = min(0.65, 0.26 * (1 - A.lift) + 0.3 * A.outro + lava.gather(drop_dt) + 0.12 * quiet * (1 - A.outro))
    p.setOpacity((0.30 + 0.2 * A.lift) * (1 - 0.5 * A.outro) * (1 - dim))
    mx, my = 0.55 * dx * side, 0.55 * dy * side
    for x, y, r in lava.ambient(phase * 0.7, 3 if light else lava.BACK_BLOBS, avail, h, 1, 0.5 * A.outro):
        p.drawPixmap(QRectF(x + mx - 1.3 * r, y + my - 1.4 * r, 2.6 * r, 2.8 * r), back, QRectF(back.rect()))
    p.setOpacity(1.0)

    # --- cerca: gotas que se funden (×1) ---
    c_low, c_high = lava.cool(low, A.outro), lava.cool(high, A.outro)
    hero_brush = _grad(h, c_low, c_high)
    brush = _grad(h, color.mix(c_low, lava.NIGHT, dim), color.mix(c_high, lava.NIGHT, dim))
    nx, ny = dx * side, dy * side
    blobs = [(x + nx, y + ny, r) for x, y, r in
             lava.ambient(phase, lava.LIGHT_BLOBS if light else lava.BLOBS, avail, h, 0, 0.6 * A.outro)]
    p.setBrush(brush)
    for x, y, r in blobs:
        p.drawEllipse(QPointF(x, y), r, r)
    _pools(p, w, h, pos, A.outro)
    if not light:
        for i, a in enumerate(blobs):
            for b in blobs[i + 1:]:
                _bridge(p, a, b)
    if A.chorus > 0.01:  # estribillo: más gotas, de un segundo color
        p.setOpacity(A.chorus)
        p.setBrush(_grad(h, color.mix(lava.cool(s_low, A.outro), lava.NIGHT, dim),
                         color.mix(lava.cool(s_high, A.outro), lava.NIGHT, dim)))
        extra = [(x + nx, y + ny, r) for x, y, r in
                 lava.ambient(phase * 1.15, lava.LIGHT_CHORUS if light else lava.CHORUS_BLOBS, avail, h, 2)]
        for x, y, r in extra:
            p.drawEllipse(QPointF(x, y), r, r)
        if not light:
            for i, a in enumerate(extra):
                for b in extra[i + 1:]:
                    _bridge(p, a, b)
        p.setOpacity(1.0)
        p.setBrush(brush)


    # --- momento firma: grieta incandescente bajo la línea ---
    ck = lava.crack(drop_dt)
    if ck is not None:
        reveal, heat, ca = ck
        ca *= st.get("arc_drop", (0, 1.0))[1] ** 0.5
        crk = S["crack"]
        for kind in ("hot", "warm", "cold"):  # si el drop llega antes de hornearlas
            if kind not in crk:
                crk[kind] = _crack(avail, h, kind, low, high, dpr)
        cw, ch = crk["hot"].width() / dpr, crk["hot"].height() / dpr
        gx, gy = avail / 2 + nx, lava.CRACK_Y * h + ny
        pool = _tint(st, soft, high)
        if reveal > 0:  # la grieta ilumina la parte de abajo de la lámpara
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.setOpacity(0.5 * ca * reveal * (0.3 + 0.7 * heat))
            p.drawPixmap(QRectF(gx - 0.6 * cw, gy - 0.35 * h, 1.2 * cw, 0.7 * h), pool, QRectF(pool.rect()))
            p.save()
            p.setClipRect(QRectF(gx - reveal * cw / 2, gy - ch / 2, reveal * cw, ch))
            under, over, k = ("warm", "hot", 2 * heat - 1) if heat > 0.5 else ("cold", "warm", 2 * heat)
            p.setOpacity(ca)
            p.drawPixmap(QPointF(gx - cw / 2, gy - ch / 2), crk[under])
            if k > 0:
                p.setOpacity(ca * k)
                p.drawPixmap(QPointF(gx - cw / 2, gy - ch / 2), crk[over])
            p.restore()
        vs = lava.vents(drop_dt)  # gotas nuevas que suben desde la grieta, con su resplandor
        for ux, rise, size, va in vs:
            p.setOpacity(0.6 * ca * va)
            r = 0.05 * h * size
            p.drawPixmap(QRectF(gx + 0.93 * ux * cw / 2 - 2.4 * r, gy - rise * 0.42 * h - 2.4 * r, 4.8 * r, 4.8 * r),
                         pool, QRectF(pool.rect()))
        p.setBrush(_grad(h, color.mix(c_high, lava.WHITE, 0.15 * heat), c_high))  # recién nacidas: más calientes
        for ux, rise, size, va in vs:
            p.setOpacity(ca * va)
            r = 0.05 * h * size
            p.drawEllipse(QPointF(gx + 0.93 * ux * cw / 2, gy - rise * 0.42 * h), r, r * (1.0 + 0.25 * (1 - rise)))
        p.setOpacity(1.0)
        p.setBrush(brush)

    # --- primer plano: gotas grandes desenfocadas en los lados (×1,3) ---
    if not light:
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        fr = _tint(st, soft, lava.cool(high, cold))
        p.setOpacity(0.22 + 0.1 * A.chorus)
        for x, y, r in lava.front(phase * 1.3, avail, h):
            p.drawPixmap(QRectF(x + 1.3 * nx - r, y + 1.3 * ny - r, 2 * r, 2 * r), fr, QRectF(fr.rect()))
        p.setOpacity(1.0)

    # --- letra: cruce común de arc ---
    times, ends = _ends(win, st) if song else ([], [])
    old, new = arc.pair(times, ends, pos) if times else (-1, -1)
    a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
    if new >= 0 and new == len(times) - 1 and pos > ends[new]:  # la última se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    fade = arc.seek_fade(st, pos) if song else 1.0
    if fade < 1:  # salto: sin línea vieja y la actual con un fundido de 0,12 s
        a_old, a_new = 0.0, a_new * fade
    cur, prev = _current(win, st, new, pos, w, h, high, dpr) if new >= 0 else [(None, None)] * 2

    # --- gota central (quieta respecto a la cámara) ---
    cx, cy = avail / 2, lava.HERO_Y * h + 0.008 * h * math.sin(pos * 1.3)
    hr0 = lava.HERO_R * h
    tw = pos - cur[0]["times"][cur[1]] if cur[0] else 10.0
    morph, a_word, wsc = lava.bubble(tw)
    rx, ry = cur[0]["hero"][cur[1]][1:3] if cur[0] else (0.7 * hr0, 0.7 * hr0)
    prx, pry = prev[0]["hero"][prev[1]][1:3] if prev[0] else (0.7 * hr0, 0.7 * hr0)
    bx, by = prx + (rx - prx) * morph, pry + (ry - pry) * morph
    bx += (0.6 * hr0 - bx) * quiet
    by += (0.6 * hr0 - by) * quiet
    sx, sy = lava.beat_scale(A.beat)
    hx, hy = bx * sx, by * sy
    s = vistas.solo(win, now)
    bumps = None
    if s:  # la gota crece hasta abrazar la carátula
        side = min(0.34 * h, 0.30 * avail)
        hx += (0.64 * side - hx) * s.level
        hy += (0.64 * side - hy) * s.level
        bumps = [0.30 * v * s.level for v in s.levels(10)]
    hr = min(hx, hy)
    if not light:  # resplandor de la gota: sprite borroso teñido (el bloom común costaba ~1,4 ms)
        glow = _tint(st, soft, lava.cool(high, cold))
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.setOpacity(0.22 + 0.25 * A.lift)
        p.drawPixmap(QRectF(cx - 1.3 * hx, cy - 1.35 * hy, 2.6 * hx, 2.7 * hy), glow, QRectF(glow.rect()))
        p.setOpacity(1.0)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setBrush(hero_brush)

    def satellite(angle, dist, r):
        """Gota que entra en la central; dist: desde su borde, en la dirección `angle`."""
        ex, ey = math.cos(angle), math.sin(angle)
        edge = 1 / math.hypot(ex / hx, ey / hy)
        x, y = cx + ex * (edge + dist), cy + ey * (edge + dist)
        p.drawEllipse(QPointF(x, y), r, r)
        if not light and dist < 1.2 * r:  # más lejos, el cuello salía roto en hilos
            anchor = max(r, hr * 0.45)
            _bridge(p, (cx + ex * max(0.0, edge - anchor * 0.85), cy + ey * max(0.0, edge - anchor * 0.85), anchor),
                    (x, y, r))

    if cur[0] and quiet < 1:
        length = lava.birth_time(cur[0]["durs"][cur[1]])
        if -lava.ANT <= tw < length and (cur[1] == 0 or cur[0]["durs"][cur[1]] >= 0.35):
            k = lava.seeds(tw, length)
            n = lava.LIGHT_SEEDS if light else lava.SEEDS
            for i in range(n):
                a = 2 * math.pi * (i + 0.5 * effects.noise(i * 4 + cur[1])) / n
                r = h * lava.SEED_R * (0.7 + 0.6 * effects.noise(i * 9 + cur[1] * 3)) * min(1.0, (tw + lava.ANT) / 0.08)
                satellite(a + 0.6 * (1 - k), h * 0.17 * (1 - k) - 2 * r * k, r * (1 - 0.3 * k))
    if not light:
        for b in blobs:  # las gotas que pasan se pegan a la central con un cuello
            _bridge(p, (cx, cy, 0.93 * hr), b)
    p.drawPath(_hero_path(cx, cy, hx, hy, pos, bumps))
    p.setOpacity(0.55)
    p.setRenderHint(QPainter.SmoothPixmapTransform, False)  # brillo difuso: no hace falta suavizar
    p.drawPixmap(QRectF(cx - 0.8 * hx, cy - 0.98 * hy, 1.0 * hx, 0.55 * hy), gloss, QRectF(gloss.rect()))
    if not light:
        for x, y, r in blobs:
            p.drawPixmap(QRectF(x - 0.75 * r, y - 0.85 * r, r, 0.8 * r), gloss, QRectF(gloss.rect()))
    p.setOpacity(1.0)

    accent = color.legible(high, (30, 14, 34), 7.0)
    if vistas.status(win, p, color.legible(low, (12, 5, 14)) if ink != lava.WHITE else lava.WHITE):
        return
    if new < 0:
        return win._message(p, "♪", rgb=ink)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    # --- palabra en la burbuja: la que entra (blanca desde la anticipación) y la anterior, que se va ---
    def hero_word(item, a, scale, fit, glow=False):
        L, i = item
        if L is None or a <= 0.004:
            return
        hp, _, _, s = L["hero"][i]
        pm = word_pm(st, L["words"][i], hp, ink, False, dpr, force=True)[0]
        k = fit * scale * s
        ww, wh = pm.width() / dpr * k, pm.height() / dpr * k
        r = QRectF(cx - ww * sx / 2, cy - wh * sy / 2, ww * sx, wh * sy)
        if glow and not light:  # resplandor común de la que suena (solo Alta), suave: no tapa la burbuja
            win.finish.draw_bloom(p, pm, r, c_high, 0.35 * a)
        p.setOpacity(a)
        p.drawPixmap(r, pm, QRectF(pm.rect()))

    vis = 1 - quiet
    if s:
        vis *= 1 - s.level  # la gota lleva la carátula: el título va en la línea de abajo
        _solo(p, s, cx, cy, side / 2, color.mix(high, lava.WHITE, 0.2), light)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
    hero_word(prev, (1 - a_word) * vis, 1 - 0.06 * a_word, min(1.0, bx / prx))
    hero_word(cur, a_word * vis, wsc, min(1.0, bx / rx), glow=True)

    # --- línea de contexto debajo; la anterior gotea ---
    Ln = _line(win, st, new, w, h, high, dpr)
    Lo = _line(win, st, old, w, h, high, dpr) if old >= 0 and a_old > 0.004 else None
    veil = S["veil"]
    p.setOpacity(0.30 + 0.25 * A.lift)
    p.drawPixmap(QPointF(round((avail - veil.width() / dpr) / 2), round(lava.LINE_Y * h - veil.height() / dpr / 2)), veil)
    t0 = arc.cross_start(ends[new - 1], times[new]) if new > 0 else times[new] - 0.3
    if Lo:
        _draw_line(st, p, Lo, pos, accent, dpr, light, a_old, old_age=pos - t0)
    if Ln["words"]:
        _draw_line(st, p, Ln, pos, accent, dpr, light, a_new, age=pos - t0 - 0.06)
    _prebake(st, Ln, accent, ink, dpr)
    if new + 1 < len(times) and pos > times[new + 1] - 1.0:
        _prebake(st, _line(win, st, new + 1, w, h, high, dpr), accent, ink, dpr)
    p.setOpacity(1.0)

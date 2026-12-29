"""Aurora (pintura): noche polar por capas con paralaje y letra serif ligera que se enciende con halo.

Capas (de lejos a cerca, paralaje de arc.camera): cielo con estrellas y Vía Láctea ×0,25 → cortinas de aurora
×0,5-0,6 (suman luz; la del estribillo, complementaria) → banda del drop → cordillera y lago ×0,5 (reflejo de la
aurora al 30 %) → orilla con abetos ×1 → copos ×1,3 → velo y letra (quieta respecto a la cámara).
Por fotograma solo se vuelcan imágenes horneadas: ni texto maquetado ni blur.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)

from . import arc, aurora, color, effects, lyrics, vistas

WHITE = (255, 255, 255)
FONTS = ("Sitka Banner", "Sitka Display", "Georgia")  # serif ligera; Georgia está en todos los Windows
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma
HALO = 6  # px del halo del acento de la que suena


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    q.setPen(Qt.NoPen)
    return pm, q


def _margin(w, h):
    return math.ceil(0.024 * max(w, h))


# --- capas horneadas ---

def _sky(w, h, m, c1, c2, light, dpr):
    """Cielo (con margen m para la cámara): degradado nocturno, Vía Láctea diagonal y estrellas fijas."""
    W, H = w + 2 * m, h + 2 * m
    pm, q = _pixmap(W, H, dpr)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, _c(aurora.SKY))
    g.setColorAt(0.5, _c(color.mix(aurora.SKY, c2, 0.05)))
    g.setColorAt(aurora.HORIZON, _c(color.mix(aurora.SKY, c1, 0.09)))
    g.setColorAt(1, _c(aurora.SKY))
    q.fillRect(QRectF(0, 0, W, H), g)
    rnd = random.Random(23)
    q.save()  # Vía Láctea: bruma y polvo de estrellas a lo largo de una diagonal
    q.translate(0.62 * W, 0.05 * H)
    q.rotate(28)
    band = QLinearGradient(-0.09 * H, 0, 0.09 * H, 0)
    band.setColorAt(0, _c((200, 210, 255), 0))
    band.setColorAt(0.5, _c((200, 210, 255), 16))
    band.setColorAt(1, _c((200, 210, 255), 0))
    q.fillRect(QRectF(-0.09 * H, -0.2 * H, 0.18 * H, 1.3 * H), band)
    for _ in range(90 if light else 320):
        x, y = rnd.gauss(0, 0.035 * H), rnd.uniform(-0.2, 1.1) * H
        q.setBrush(_c((225, 230, 255), rnd.randint(30, 110)))
        q.drawEllipse(QPointF(x, y), 0.5, 0.5)
    q.restore()
    for _ in range(70 if light else 170):  # estrellas: más tenues hacia el horizonte
        y = rnd.random() ** 1.5 * aurora.HORIZON * H
        a = rnd.randint(70, 220) * (1 - 0.75 * y / (aurora.HORIZON * H))
        r = 0.55 if rnd.random() < 0.85 else 0.95
        q.setBrush(_c((235, 240, 255), a))
        q.drawEllipse(QPointF(rnd.uniform(0, W), y), r, r)
    q.end()
    return pm


def _curtain(w, h, i, c1, c2, c3, light=False):
    """Cortina i: rayos verticales finos que nacen de un dobladillo brillante y se pierden hacia arriba.

    La delantera a resolución completa en horizontal; las otras a 1/2 (más blandas). En vertical, 1/2 (degradado).
    """
    res = 1.0 if i == 1 and not light else 0.5  # la delantera, a resolución completa en Alta: rayos nítidos
    cw, ch = max(4, round(1.3 * w * res)), max(4, round(0.62 * h / 2))
    img = QImage(cw, ch, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    base = (color.mix(c1, c2, 0.35), c1, c3)[i]
    top = (c2, c2, color.mix(c3, c2, 0.4))[i]
    glow = ch * (0.045 if i == 1 else 0.08)  # resplandor bajo el dobladillo (las de atrás, más difuso)
    hot = 0.55 if i == 1 else 0.12  # solo la delantera tiene el borde casi blanco
    for x in range(cw):
        u = x / cw
        r = aurora.rays(u, i)
        if r < 0.03:
            continue
        e = aurora.edge(u, i) * ch
        length = ch * aurora.length(u, i) * (0.8 + 0.2 * r)
        g = QLinearGradient(0, e + glow, 0, e - length)
        span = length + glow
        g.setColorAt(0, _c(base, 0))
        g.setColorAt(0.8 * glow / span, _c(color.mix(base, WHITE, hot), (255 if i == 1 else 150) * r))  # dobladillo
        g.setColorAt((glow + 0.06 * length) / span, _c(base, 210 * r))
        g.setColorAt((glow + 0.30 * length) / span, _c(color.mix(base, top, 0.5), 110 * r))
        g.setColorAt((glow + 0.65 * length) / span, _c(top, 40 * r))
        g.setColorAt(1, _c(top, 0))
        q.fillRect(QRectF(x, e - length, 1, span), g)
    q.end()
    haze = img.scaled(max(1, cw // 12), max(1, ch // 3), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    q = QPainter(img)  # bruma de luz alrededor de la cinta (horneada)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    q.setOpacity(0.28)
    q.drawImage(QRectF(0, 0, cw, ch), haze.scaled(cw, ch, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    q.end()
    return QPixmap.fromImage(img)


def _band(c1, c2):
    """Banda vertical del drop: gaussiana en horizontal, blanca-acento abajo y c2 arriba."""
    img = QImage(32, 64, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    g = QLinearGradient(0, 64, 0, 0)
    g.setColorAt(0, _c(c1, 0))
    g.setColorAt(0.25, _c(color.mix(c1, WHITE, 0.6), 255))  # lo más brillante, a la altura de los dobladillos
    g.setColorAt(0.6, _c(c2, 150))
    g.setColorAt(1, _c(c2, 0))
    q.fillRect(img.rect(), g)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    m = QLinearGradient(0, 0, 32, 0)
    for k in range(9):
        x = k / 8
        m.setColorAt(x, QColor(0, 0, 0, round(255 * math.exp(-((x - 0.5) / 0.30) ** 2))))
    q.fillRect(img.rect(), m)
    q.end()
    return QPixmap.fromImage(img)


TOP = 0.60  # las capas de tierra empiezan aquí (·alto): pixmaps solo de la franja de abajo


def _mount(w, h, m, c1, c2, dpr):
    """Cordillera lejana con canto iluminado, niebla al pie y lago oscuro con reflejos horizontales."""
    W, y0 = w + 2 * m, TOP * h
    pm, q = _pixmap(W, h + m - y0, dpr)
    q.translate(0, -y0)
    water = color.mix(aurora.SKY, c1, 0.06)
    q.fillRect(QRectF(0, aurora.HORIZON * h, W, h + m - aurora.HORIZON * h), _c(water))
    rock = color.mix(aurora.SKY, color.mix((38, 48, 74), c2, 0.12), 0.45)
    path = QPainterPath(QPointF(0, aurora.HORIZON * h + 1))
    n = 160
    for k in range(n + 1):
        path.lineTo(W * k / n, h * aurora.ridge(k / n, True))
    path.lineTo(W, aurora.HORIZON * h + 1)
    fill = QLinearGradient(0, (aurora.HORIZON - 0.14) * h, 0, aurora.HORIZON * h)
    fill.setColorAt(0, _c(color.mix(rock, c1, 0.10)))
    fill.setColorAt(1, _c(color.mix(aurora.SKY, rock, 0.5)))
    q.setBrush(fill)
    q.drawPath(path)
    q.setBrush(Qt.NoBrush)  # canto de las cumbres: un hilo de luz de la aurora (no una franja dura)
    q.setPen(QPen(_c(color.mix(c1, WHITE, 0.3), 60), 1.2))
    q.drawPath(path)
    q.setPen(Qt.NoPen)
    mist = QLinearGradient(0, aurora.HORIZON * h - 0.05 * h, 0, aurora.HORIZON * h)
    mist.setColorAt(0, _c(color.mix(aurora.SKY, c1, 0.18), 0))
    mist.setColorAt(1, _c(color.mix(aurora.SKY, c1, 0.18), 120))
    q.fillRect(QRectF(0, aurora.HORIZON * h - 0.05 * h, W, 0.05 * h), mist)
    rnd = random.Random(7)
    for _ in range(40):  # ondas del lago
        y = aurora.HORIZON * h + rnd.random() ** 1.4 * (aurora.SHORE - aurora.HORIZON) * h
        x, ln = rnd.uniform(0, W), rnd.uniform(0.02, 0.08) * W
        q.fillRect(QRectF(x, y, ln, 1), _c(color.mix(c1, WHITE, 0.4), rnd.randint(14, 34)))
    q.end()
    return pm, y0


def _forest(w, h, m, dpr):
    """Orilla cercana con abetos negros (a contraluz)."""
    W, y0 = w + 2 * m, (aurora.SHORE - 0.10) * h
    pm, q = _pixmap(W, h + m - y0, dpr)
    q.translate(0, -y0)
    path = QPainterPath(QPointF(0, h + m))
    n = 1400
    for k in range(n + 1):
        path.lineTo(W * k / n, h * aurora.ridge(k / n, False))
    path.lineTo(W, h + m)
    q.setBrush(_c((1, 2, 5)))
    q.drawPath(path)
    q.end()
    return pm, y0


def _veil(rx, ry, dpr):
    """Sombra suave detrás de la letra: las cortinas no le quitan contraste."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    q.translate(rx, ry)
    q.scale(1, ry / rx)
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, QColor(2, 4, 9, 200))
    g.setColorAt(0.55, QColor(2, 4, 9, 120))
    g.setColorAt(1, QColor(2, 4, 9, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


def _dot():
    """Copo 32×32: núcleo claro y borde difuso."""
    pm, q = _pixmap(32, 32, 1)
    g = QRadialGradient(16, 16, 16)
    g.setColorAt(0, _c((235, 245, 255), 255))
    g.setColorAt(0.35, _c((220, 235, 255), 110))
    g.setColorAt(1, _c((220, 235, 255), 0))
    q.fillRect(QRectF(0, 0, 32, 32), g)
    q.end()
    return pm


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        for name in FONTS:
            f = QFont(name)
            if QFontInfo(f).family().startswith(name.split()[0]):
                break
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Normal)
        f.setLetterSpacing(QFont.PercentageSpacing, 102)
        st[key] = f
    return f


def _pad(px):
    return max(6, math.ceil(0.22 * px)) + HALO  # tildes de mayúscula (ÁÉÍÓÚÑ) y halo caben


def word_pm(st, text, px, kind, rgb, dpr, force=False):
    """Palabra horneada. kind: plain (relleno rgb con sombra fina) | live (blanca con halo rgb de 6 px).

    Las dos del mismo tamaño y en el mismo sitio: la live se funde encima de la plain. None si el fotograma ya
    horneó BAKES (salvo force): se pinta en el siguiente.
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, rgb, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    q.setBrush(Qt.NoBrush)
    if kind == "live":
        for wd, a in ((2 * HALO, 18), (1.3 * HALO, 34), (0.7 * HALO, 70), (0.3 * HALO, 130)):
            q.strokePath(path, QPen(_c(rgb, a), wd, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    else:
        q.strokePath(path, QPen(QColor(0, 0, 0, 120), max(1.5, 0.035 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.fillPath(path, _c(WHITE if kind == "live" else rgb))
    q.end()
    if len(cache) > 110:
        cache.pop(next(iter(cache)))  # la más antigua; nunca clear() entero
    cache[key] = pm
    return pm


def _ends(win, st):
    """(inicios, finales) de todas las líneas, una vez por letra."""
    key = ("ends", id(win.lines), len(win.lines))
    out = st.get("ends")
    if out is None or out[0] != key:
        times = [ln[0] for ln in win.lines]
        ends = []
        for i, t in enumerate(times):
            nxt = times[i + 1] if i + 1 < len(times) else t + 6
            mo = win.model[i] if i < len(win.model) else None
            ends.append(mo["end"] if mo and mo.get("end", 0) > t else nxt)
        out = st["ends"] = (key, times, ends)
    return out[1], out[2]


def _line(win, st, idx, w, h, tones, dpr):
    """Composición de la línea idx, una vez: tamaño, centros (centrados), tiempos y colores."""
    key = ("line", idx, w, h, win.reserved, tones, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line" and abs(k[1] - idx) > 1]
    for k in old[:-4] if len(old) > 4 else ():
        del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = color.mix(WHITE, tones[1], 0.25) if agent == "v2" else WHITE
    glow = tones[1] if agent == "v2" else tones[0]
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times, ends_all = _ends(win, st)
    start, end = times[idx], ends_all[idx]
    wt = list(lyrics.word_times(win.lines, idx)) if words else []
    wt += [end] * (len(words) - len(wt))
    avail = w - win.reserved
    maxw = 0.84 * avail
    px = aurora.SIZE * h
    while True:  # como mucho 2 filas; si no caben, letra un 8 % más pequeña (sin bajar del 6 % del alto)
        fm = QFontMetricsF(_font(st, px))
        scale = [0.75 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.28 * px
        rows = aurora.split(widths, space, maxw)
        if all(sum(widths[i] for i in r) + space * (len(r) - 1) <= maxw for r in rows) or px <= 0.06 * h:
            break
        px = max(0.06 * h, px * 0.92)
    lh = 1.12 * px
    centers = [None] * len(words)
    cy = aurora.CENTER * h
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            centers[i] = (x + widths[i] / 2, mid)
            x += widths[i] + space
    wends = [min(wt[i + 1] if i + 1 < len(wt) else end, wt[i] + 2.0) for i in range(len(wt))]
    out = st[key] = {"words": words, "px": px, "scale": scale, "centers": centers, "times": wt, "ends": wends,
                     "tint": tint, "glow": glow, "bgs": bgs, "fast": end - start < 1.0, "rows": len(rows), "lh": lh}
    return out


def _draw(p, pm, cx, cy, s, a):
    if pm is not None and a > 0.004:
        vistas.blit(p, pm, cx, cy, s, a)  # escala uniforme alrededor del centro: nunca estira


def _draw_line(st, p, L, pos, dpr, w, alpha, age=None, old=False, band=(None, 0.0), bloom=None):
    """Pinta una línea: la nueva (entrada escalonada) o la vieja (sube y se disuelve, toda a la vez)."""
    if alpha <= 0.004:
        return
    px, n = L["px"], len(L["words"])
    ldy, ls = aurora.leave(alpha) if old else (0.0, 1.0)
    cur = []
    for i, c in enumerate(L["centers"]):
        if c is None:
            continue
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        dy, s, a, glow = aurora.word(tw, dur)
        if old:
            dy, glow = ldy, 0.0
            s *= ls
        else:
            edy, ea = aurora.enter(age, i, n, L["fast"])
            dy, a = dy + edy, a * ea
        a *= alpha * (0.8 if L["bgs"][i] else 1.0)
        s *= L["scale"][i]
        x, y = c[0], c[1] + dy * px
        plain = word_pm(st, L["words"][i], px, "plain", L["tint"], dpr)
        if glow > 0.01 and not L["bgs"][i]:
            cur.append((i, x, y, s, a, glow))
            continue
        _draw(p, plain, x, y, s, a)
        extra = aurora.lit(band[0], band[1], x / w)
        if extra > 0.01:
            _draw(p, word_pm(st, L["words"][i], px, "live", L["glow"], dpr), x, y, s, extra * alpha)
    for i, x, y, s, a, glow in cur:  # la que suena, encima
        _draw(p, word_pm(st, L["words"][i], px, "plain", L["tint"], dpr), x, y, s, a * (1 - glow))
        live = word_pm(st, L["words"][i], px, "live", L["glow"], dpr, force=True)
        if bloom and live is not None:  # resplandor común (solo Alta), suave: el halo horneado ya hace el resto
            k = s / live.devicePixelRatio()
            dw, dh = live.width() * k, live.height() * k
            bloom[0].draw_bloom(p, live, QRectF(x - dw / 2, y - dh / 2, dw, dh), L["glow"], 0.5 * a * glow * bloom[1])
        _draw(p, live, x, y, s, min(1.0, a * glow + aurora.lit(band[0], band[1], x / w)))


def _prebake(st, L, dpr):
    """Hornea con lo que sobre del presupuesto la línea siguiente (plain y la live de la primera palabra)."""
    for text in L["words"]:
        if st.get("baked", 0) >= BAKES:
            return
        word_pm(st, text, L["px"], "plain", L["tint"], dpr)
    for text in L["words"]:
        if st.get("baked", 0) >= BAKES:
            return
        word_pm(st, text, L["px"], "live", L["glow"], dpr)


# --- escena ---

def _bake(win, st, w, h, tones, light, dpr):
    """Capas: lo principal en el primer fotograma; cortina trasera, del estribillo y sprites en los siguientes."""
    c1, c2, c3 = tones
    key = (w, h, tones, win.reserved, light, dpr)
    m = 0 if light else _margin(w, h)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["m"] = m
        st["sky"] = _sky(w, h, m, c1, c2, light, dpr)
        st["curtains"] = [None, _curtain(w, h, 1, c1, c2, c3, light), None]
        st["mount"] = _mount(w, h, m, c1, c2, dpr)
        st["forest"] = _forest(w, h, m, dpr)
        st["band"] = st["dot"] = None
        st["veil"] = _veil(0.46 * (w - win.reserved), 0.13 * h, dpr)
        return
    if st["band"] is None:
        st["band"], st["dot"] = _band(c1, c2), _dot()
    elif not light and st["curtains"][0] is None:
        st["curtains"][0] = _curtain(w, h, 0, c1, c2, c3)
    elif not light and st["curtains"][2] is None:
        st["curtains"][2] = _curtain(w, h, 2, c1, c2, c3)


def _scene(win, st, p, now, pos, w, h, A, light, cam):
    """Cielo, cortinas, banda del drop, cordillera con lago y reflejo, y orilla."""
    m = st["m"]
    cx, cy, zoom = cam
    if light:
        p.drawPixmap(0, 0, st["sky"])
    else:
        vistas.blit(p, st["sky"], w / 2 + 0.25 * cx * w, h / 2 + 0.25 * cy * w, min(1.04, zoom), 1.0)
    dpos = pos - st.get("ppos", pos)
    st["ppos"] = pos
    st["ph"] = aurora.advance(st.get("ph", 0.0), dpos, aurora.speed(A.energy, A.chorus, A.outro))
    strength = st.get("arc_drop", (0, 1.0))[1]
    gain, band, ba = aurora.drop(now - win.drop_t, strength) if win.drop_t else (1.0, None, 0.0)
    life = (0.55 + 0.45 * A.lift) * gain * (1 - 0.55 * A.outro)
    retract = 1 - 0.55 * A.outro  # final: las cortinas se recogen hacia su borde (se apagan de arriba abajo)
    p.setCompositionMode(QPainter.CompositionMode_Plus)
    front = None
    for i, par in ((0, 0.5), (2, 0.55), (1, 0.6)):  # de atrás hacia delante
        pm = st["curtains"][i]
        if pm is None:
            continue
        dx, sy, a = aurora.curtain(i, st["ph"])
        a *= life
        if i == 2:
            a *= A.chorus
        if i == 1:
            a *= 1 + aurora.BEAT_GLOW * A.beat
        if a <= 0.01:
            continue
        hem = h * aurora.HEMS[i]
        ht = 0.62 * h * sy * retract
        r = QRectF(w * (dx - 0.15) + par * cx * w, hem - 0.80 * ht + par * cy * w, 1.3 * w, ht)  # dobladillo al 80 %
        p.setOpacity(min(1.0, a))
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        if i == 1:
            front = (pm, r, a)
    if band is not None and ba > 0.01:
        bh = 0.56 * h  # acaba por encima de la letra
        p.setOpacity(ba)
        p.drawPixmap(QRectF(w * (band - 0.09), 0.0, 0.18 * w, bh), st["band"], QRectF(st["band"].rect()))
        p.setOpacity(min(1.0, 1.6 * ba))  # núcleo estrecho: un filo de luz dentro de la banda
        p.drawPixmap(QRectF(w * (band - 0.018), 0.0, 0.036 * w, bh), st["band"], QRectF(st["band"].rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    mpm, my0 = st["mount"]
    ox, oy = (0.0, 0.0) if light else (0.5 * cx * w, 0.5 * cy * w)
    p.drawPixmap(QPointF(-m + ox, my0 + oy), mpm)
    lake = QRectF(0, aurora.HORIZON * h + oy, w, (aurora.SHORE - aurora.HORIZON) * h + 0.02 * h)
    if front:  # reflejo de la aurora en el lago, al 30 %, volteado y aplastado bajo la orilla lejana
        pm, r, a = front
        p.save()
        p.setClipRect(lake)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.translate(0, lake.top())
        p.scale(1, -0.45)
        p.setOpacity(0.35 * min(1.0, a))
        p.drawPixmap(QRectF(r.x(), -0.8 * r.height(), r.width(), r.height()), pm, QRectF(pm.rect()))
        if band is not None and ba > 0.01:
            p.setOpacity(0.3 * ba)
            p.drawPixmap(QRectF(w * (band - 0.09), -0.56 * h, 0.18 * w, 0.56 * h), st["band"],
                         QRectF(st["band"].rect()))
        p.restore()
    fpm, fy0 = st["forest"]
    fx, fy = (0.0, 0.0) if light else (cx * w, cy * w)
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(-m + fx, fy0 + fy), fpm)
    return band, ba


def _flakes(win, st, p, now, pos, w, h, A, light, cam):
    """Copos de primer plano (×1,3): brillan un poco con el golpe y el drop los empuja."""
    dot = st.get("dot")
    if dot is None:
        return
    n = round(aurora.FLAKES * (0.3 if light else 1.0) * (1 - 0.7 * A.outro))
    gust = 0.05 * effects.bump(effects.clamp((now - win.drop_t) / 1.4)) if win.drop_t else 0.0
    for k in range(n):
        x, y, r, a = aurora.flake(k, pos, n)
        x = (x + gust * (0.5 + r)) % 1.0
        s = (3 + 5 * r) * (1.0 if light else 1.3)
        px, py = x * w + 1.3 * cam[0] * w, y * h + 1.3 * cam[1] * w
        p.setOpacity(min(0.35, a * (1 + 0.3 * A.beat)))
        p.drawPixmap(QRectF(px - s, py - s, 2 * s, 2 * s), dot, QRectF(0, 0, 32, 32))


def _solo(win, st, p, s, w, h, avail, light, tones):
    """Sin letra: la carátula es la luna (halo y reflejo) y unas cortinas suben desde el lago con la música."""
    side = min(0.26 * h, 0.28 * avail)
    pm = s.cover(side)
    got = st.get("solo_moon")
    if got is None or got[0] != (pm.cacheKey(), tones[0]):
        dpr = pm.devicePixelRatio()

        def canvas(a, b):
            c = QPixmap(round(a * dpr), round(b * dpr))
            c.setDevicePixelRatio(dpr)
            c.fill(Qt.transparent)
            return c

        moon = canvas(side, side)
        q = QPainter(moon)
        q.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addEllipse(QRectF(0, 0, side, side))
        q.setClipPath(path)
        q.drawPixmap(QRectF(0, 0, side, side), pm, QRectF(pm.rect()))
        q.end()
        halo = canvas(2 * side, 2 * side)
        q = QPainter(halo)
        g = QRadialGradient(QPointF(side, side), side)
        g.setColorAt(0.45, _c(tones[0], 150))
        g.setColorAt(1, _c(tones[0], 0))
        q.fillRect(QRectF(0, 0, 2 * side, 2 * side), g)
        q.end()
        curtain = canvas(40, 200)
        q = QPainter(curtain)
        g = QLinearGradient(QPointF(0, 0), QPointF(0, 200))
        g.setColorAt(0, _c(tones[0], 0))
        g.setColorAt(0.75, _c(tones[0], 150))
        g.setColorAt(1, _c(tones[0], 40))
        for k in range(1, 21, 2):  # bordes suaves: franjas cada vez más estrechas
            q.setOpacity(0.2)
            q.fillRect(QRectF(k, 0, 40 - 2 * k, 200), g)
        q.end()
        got = st["solo_moon"] = ((pm.cacheKey(), tones[0]), moon, halo, curtain)
    _, moon, halo, curtain = got
    cx, cy, k = avail / 2, 0.25 * h, 1 + 0.02 * s.beat
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    n = 14 if light else 28
    step, foot = avail / n, 0.885 * h
    if not light:
        p.setCompositionMode(QPainter.CompositionMode_Plus)
    p.setOpacity(s.level * 0.7)
    for i, lv in enumerate(s.levels(n)):
        hh = (0.03 + 0.19 * lv) * h
        p.drawPixmap(QRectF(i * step - 0.2 * step, foot - hh, 1.4 * step, hh), curtain, QRectF(curtain.rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    vistas.blit(p, halo, cx, cy, k, s.level * (0.6 + 0.4 * s.beat))
    vistas.blit(p, moon, cx, cy, k, s.level)
    if not light:  # reflejo en el lago, aplastado
        p.setOpacity(0.3 * s.level)
        p.drawPixmap(QRectF(cx - side / 2, 0.815 * h, side, 0.28 * side), moon, QRectF(moon.rect()))
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, "aurora")
    st["baked"] = 0
    light = win.quality.light
    tones = aurora.tones(tuple(win.rgb))
    dpr = win.devicePixelRatioF()
    _bake(win, st, w, h, tones, light, dpr)
    p.setOpacity(1.0)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    if light:
        cam = (0.0, 0.0, 1.0)
    else:
        cam = arc.camera(pos, A.lift, A.beat, A.drop)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setRenderHint(QPainter.Antialiasing, not light)
    band = _scene(win, st, p, now, pos, w, h, A, light, cam)
    _flakes(win, st, p, now, pos, w, h, A, light, cam)
    if A.outro > 0.01:  # final: la noche se apaga hasta un 30 %
        p.setOpacity(0.3 * A.outro)
        p.fillRect(QRectF(0, 0, w, h), _c(aurora.SKY))
    p.setOpacity(1.0)
    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, w, h, w - win.reserved, light, tones)
    legible = color.legible(tones[0], aurora.SKY)
    if vistas.status(win, p, legible):
        return
    times, ends = _ends(win, st)
    old, new, a_old, a_new, t_in = aurora.lines_at(times, ends, pos)
    if new < 0:
        return win._message(p, "♪", rgb=legible)
    fade = arc.seek_fade(st, pos)
    if fade < 1:  # salto: sin línea vieja y la actual con un fundido de 0,12 s
        a_old, a_new = 0.0, a_new * fade
    Ln = _line(win, st, new, w, h, tones, dpr)
    Lo = _line(win, st, old, w, h, tones, dpr) if old >= 0 and a_old > 0.004 else None
    rows = max(Ln["rows"], Lo["rows"] if Lo else 1)
    avail = w - win.reserved
    vistas.blit(p, st["veil"], avail / 2, aurora.CENTER * h, max(1.0, rows * Ln["lh"] / (0.20 * h)),
                0.30 + 0.25 * A.lift)
    if Lo:
        _draw_line(st, p, Lo, pos, dpr, w, a_old, old=True, band=band)
    if Ln["words"]:
        _draw_line(st, p, Ln, pos, dpr, w, a_new, age=pos - t_in, band=band,
                   bloom=None if light else (win.finish, win.bloom_k or 1.0))
    if new + 1 < len(times) and pos > times[new + 1] - 1.0:
        _prebake(st, _line(win, st, new + 1, w, h, tones, dpr), dpr)
    p.setOpacity(1.0)

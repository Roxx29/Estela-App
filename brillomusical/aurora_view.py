"""Aurora (pintura): cielo polar, cortinas de aurora horneadas a 1/4 que ondulan, silueta de montañas y letra serif.

Orden: cielo con estrellas (horneado) → cortinas (suma de luz) → ola del drop → montañas (horneadas) → letra.
Por fotograma solo se vuelcan imágenes: nada de trazados de texto ni de píxeles.
"""
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPixmap)

from . import aurora, color, effects, kinetic, lyrics, vistas

WHITE = (255, 255, 255)
FONTS = ("Sitka Banner", "Sitka Display", "Georgia")  # serif fina; Georgia está en todos los Windows
BLUR_COPIES = ((0.10, 0.30), (0.24, 0.18), (-0.08, 0.22))  # (desplazamiento en em ·desenfoque, opacidad): luz que se condensa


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


def _word_pm(st, text, px, rgb, dpr):
    """Palabra sin sombra (el cielo es oscuro), en caché con tope."""
    cache = st.setdefault("pms", {})
    key = (text, round(px), rgb, dpr)
    pm = cache.get(key)
    if pm is None:
        font = _font(st, px)
        fm = QFontMetricsF(font)
        pad = 4
        pm = QPixmap(round((fm.horizontalAdvance(text) + 2 * pad) * dpr), round((fm.height() + 2 * pad) * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        q.setPen(QColor(*rgb))
        q.drawText(QPointF(pad, pad + fm.ascent()), text)
        q.end()
        if len(cache) > 60:  # en 4K ~1,2 MB por palabra
            cache.clear()
        cache[key] = pm
    return pm


# --- fondos horneados ---

def _sky(w, h, c1, c2, light, dpr):
    """Cielo: degradado nocturno con un leve resplandor junto al horizonte y estrellas fijas y finas."""
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    q = QPainter(pm)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(*aurora.SKY))
    g.setColorAt(0.55, QColor(*color.mix(aurora.SKY, c2, 0.04)))
    g.setColorAt(aurora.GROUND - 0.1, QColor(*color.mix(aurora.SKY, c1, 0.07)))
    g.setColorAt(1, QColor(*aurora.SKY))
    q.fillRect(QRectF(0, 0, w, h), g)
    q.setRenderHint(QPainter.Antialiasing)
    rnd = random.Random(23)
    q.setPen(Qt.NoPen)
    for _ in range(60 if light else 140):  # sin titileo: estrellas quietas, más tenues hacia el horizonte
        y = rnd.random() ** 1.6 * aurora.GROUND * h
        a = rnd.randint(60, 210) * (1 - 0.7 * y / (aurora.GROUND * h))
        q.setBrush(QColor(235, 240, 255, round(a)))
        r = 0.9 if rnd.random() < 0.88 else 1.4
        q.drawEllipse(QPointF(rnd.uniform(0, w), y), r * 0.5, r * 0.5)
    q.end()
    return pm


def _curtain(w, h, i, c1, c2):
    """Cortina i: rayos verticales que nacen de un borde plegado (c1) y se pierden en c2.

    A 1/2 de resolución en horizontal (los rayos necesitan definición) y 1/4 en vertical (ahí todo es degradado).
    """
    cw, ch = max(4, round(1.3 * w / 2)), max(4, round(0.75 * h / 4))
    img = QImage(cw, ch, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    base = (c1, color.mix(c1, c2, 0.45), c2)[i % 3]  # la de delante con el tono de la portada; al fondo, el segundo
    top = (c2, c2, color.mix(c2, c1, 0.3))[i % 3]
    glow = ch * 0.05  # bajo el borde, un resplandor corto (no un corte en seco que parezca una montaña)
    for x in range(cw):
        u = x / cw
        r = aurora.rays(u, i)
        if r < 0.02:
            continue
        e = aurora.edge(u, i) * ch
        length = ch * (0.52 + 0.18 * effects.noise(u * 2.5 + 7 * i)) * (0.85 + 0.15 * r)  # rayos largos y parejos
        g = QLinearGradient(0, e + glow, 0, e - length)
        span = length + glow
        g.setColorAt(0, QColor(*base, 0))
        g.setColorAt(glow / span, QColor(*color.mix(base, WHITE, 0.35), round(255 * r)))
        g.setColorAt((glow + 0.15 * length) / span, QColor(*base, round(190 * r)))
        g.setColorAt((glow + 0.45 * length) / span, QColor(*color.mix(base, top, 0.6), round(95 * r)))
        g.setColorAt((glow + 0.75 * length) / span, QColor(*top, round(40 * r)))
        g.setColorAt(1, QColor(*top, 0))
        q.fillRect(QRectF(x, e - length, 1, span), g)
        hem = QLinearGradient(0, e + 1, 0, e - 3)  # dobladillo: la cinta brilla más justo en su borde inferior
        hem.setColorAt(0, QColor(*color.mix(base, WHITE, 0.5), 0))
        hem.setColorAt(0.5, QColor(*color.mix(base, WHITE, 0.5), round(150 * r)))
        hem.setColorAt(1, QColor(*base, 0))
        q.fillRect(QRectF(x, e - 3, 1, 4), hem)
    q.end()
    soft = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)  # media horizontal: rayos suaves, no de 1 px
    soft.fill(Qt.transparent)
    q = QPainter(soft)
    q.setCompositionMode(QPainter.CompositionMode_Plus)
    q.setOpacity(1 / 3)
    for dx in (-1, 0, 1):
        q.drawImage(dx, 0, img)
    haze = img.scaled(max(1, cw // 8), max(1, ch // 8), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    q.setOpacity(0.3)  # bruma de luz alrededor de la cinta, horneada
    q.drawImage(QRectF(0, 0, cw, ch), haze.scaled(cw, ch, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    q.end()
    return QPixmap.fromImage(soft)


def _band(c1, c2):
    """Columna de luz de la ola del drop: gaussiana en horizontal, c1 abajo y c2 arriba."""
    img = QImage(32, 64, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    g = QLinearGradient(0, 64, 0, 0)
    g.setColorAt(0, QColor(*c1, 0))
    g.setColorAt(0.15, QColor(*c1, 255))
    g.setColorAt(0.6, QColor(*c2, 110))
    g.setColorAt(1, QColor(*c2, 0))
    q.fillRect(img.rect(), g)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    m = QLinearGradient(0, 0, 32, 0)
    for k in range(9):
        x = k / 8
        m.setColorAt(x, QColor(0, 0, 0, round(255 * pow(2.718, -((x - 0.5) / 0.2) ** 2))))
    q.fillRect(img.rect(), m)
    q.end()
    return QPixmap.fromImage(img)


def _ground(w, h, c2, dpr):
    """Silueta: cordillera lejana azulada y bosque de abetos negro delante."""
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    for far, rgb in ((True, color.mix(aurora.SKY, color.mix((40, 52, 80), c2, 0.15), 0.14)), (False, (2, 3, 6))):
        path = QPainterPath(QPointF(0, h))
        n = 120 if far else 1800
        for k in range(n + 1):
            path.lineTo(w * k / n, h * aurora.ridge(k / n, far))
        path.lineTo(w, h)
        q.setBrush(QColor(*rgb))
        q.drawPath(path)
    q.end()
    return pm


def _background(win, st, p, now, w, h, c1, c2, light, beat):
    dpr = win.devicePixelRatioF()
    key = (w, h, c1, win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["sky"] = _sky(w, h, c1, c2, light, dpr)
        st["ground"] = _ground(w, h, c2, dpr)
        st["curtains"] = [_curtain(w, h, i, c1, c2) for i in range(1 if light else aurora.CURTAINS)]
        st["band"] = _band(c1, c2)
    p.drawPixmap(0, 0, st["sky"])
    p.setCompositionMode(QPainter.CompositionMode_Plus)  # la aurora suma luz al cielo
    dt = now - win.drop_t
    n = len(st["curtains"])
    for i in reversed(range(n)):  # del fondo hacia delante
        pm = st["curtains"][i]
        if light:  # una capa fija que solo se desliza despacio
            dx, sy, a = aurora.curtain(0, now)[0], 1.0, 0.8 * aurora.PEAK
        else:
            dx, sy, a = aurora.curtain(i, now)
            sy *= aurora.fan(dt, i)
            if i == 0:  # golpe: la cortina más cercana se ilumina; el cielo apenas escala
                a *= 1 + aurora.BEAT_GLOW * beat
                sy *= 1 + aurora.BEAT_SCALE * beat
        bottom = h * (0.62, 0.48, 0.56)[i % 3]  # bordes a alturas distintas, todos por encima de la letra
        ht = 0.75 * h * sy
        p.setOpacity(min(1.0, a))
        p.drawPixmap(QRectF(w * (dx - 0.15), bottom - ht, 1.3 * w, ht), pm, QRectF(pm.rect()))
    wv = aurora.wave(dt)
    if wv and wv[1] > 0.01:  # ola del drop: una columna de luz recorre el cielo
        p.setOpacity(0.28 * wv[1])
        p.drawPixmap(QRectF(w * (wv[0] - 0.17), 0.0, 0.34 * w, 0.56 * h), st["band"], QRectF(st["band"].rect()))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setOpacity(1.0)
    p.drawPixmap(0, 0, st["ground"])


# --- letra ---

def _line(win, st, idx, w, h, c1, c2, dpr):
    """Composición de la línea idx, una vez: tamaño, imágenes, anchos, filas, tiempos y colores."""
    key = ("line", idx, w, h, win.reserved, c1, dpr)
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) > 6:  # tope: cada línea guarda sus imágenes (en 4K ~5 MB); se quedan fondos y fuentes
        for k in old:
            del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = model["agent"] if model else None
    tint = {"v2": color.mix(WHITE, c2, 0.3), "v1000": color.mix(WHITE, color.mix(c1, c2, 0.5), 0.2)}.get(agent, WHITE)  # tinte suave: se lee sobre un cielo del mismo tono
    glow = c2 if agent == "v2" else c1
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    avail = w - win.reserved
    px = aurora.SIZE * h
    while True:  # como mucho 2 filas; si no caben, letra más pequeña (sin bajar del 6 % del alto)
        pms = [_word_pm(st, x, px, tint, dpr) for x in words]
        scale = [0.75 if b else 1.0 for b in bgs]  # coros: más pequeños
        widths = [(pm.width() / dpr - 8) * s for pm, s in zip(pms, scale)]
        space = 0.28 * px
        rows = kinetic.wrap(widths, space, 0.84 * avail)
        if (len(rows) <= 2 and max(widths, default=0) <= 0.84 * avail) or px <= 0.06 * h:
            break
        px = max(0.06 * h, px * 0.88)
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"px": px, "pms": pms, "widths": widths, "scale": scale, "rows": rows, "space": space,
                     "times": times, "ends": ends, "start": start, "fast": nxt - start < 1.0, "bgs": bgs,
                     "glow": glow, "avail": avail}
    return out


def _draw_line(win, p, L, pos, h, light, old_age=None):
    """Pinta una línea: la que suena (entrada escalonada, palabra que emerge) o la vieja (sube y se disuelve)."""
    px, rows, dpr = L["px"], L["rows"], L["pms"][0].devicePixelRatio() if L["pms"] else 1.0
    lh = 1.22 * px
    top = min(aurora.CENTER * h - lh * len(rows) / 2, 0.86 * h - lh * len(rows))
    if old_age is not None:
        lv = aurora.leave(old_age, L["fast"])
        if lv is None:
            return
        out_dy, out_a, out_blur = lv
    cur = None
    for r, row in enumerate(rows):
        x = (L["avail"] - sum(L["widths"][i] for i in row) - L["space"] * (len(row) - 1)) / 2
        for i in row:
            pm, s, ww = L["pms"][i], L["scale"][i], L["widths"][i]
            tw = pos - L["times"][i] if i < len(L["times"]) else -1
            dur = L["ends"][i] - L["times"][i] if i < len(L["times"]) else 0
            wdy, blur, a = aurora.word(tw, dur)
            if old_age is None:
                edy, ea = aurora.enter(pos - L["start"], i, L["fast"])
                dy, a = edy + wdy, a * ea
            else:
                dy, a, blur = out_dy, a * out_a, out_blur
            if L["bgs"][i]:
                a *= 0.8
            ph = pm.height() / dpr * s
            rect = QRectF(x - 4 * s, top + r * lh + (lh - ph) / 2 + dy * px, ww + 8 * s, ph)
            x += ww + L["space"]
            if a <= 0.01:
                continue
            if light:
                blur = 0.0
            if old_age is None and aurora.is_current(tw, dur) and not L["bgs"][i]:
                cur = (pm, rect, blur, a)
                continue  # la que suena va al final, encima
            _word(p, pm, rect, px, blur, a)
    if cur:
        pm, rect, blur, a = cur
        if not light:  # resplandor del color de la aurora: más fuerte cuanto más nítida
            win.finish.draw_bloom(p, pm, rect, L["glow"], 1.2 * (1 - 0.6 * blur), 1.15)
        _word(p, pm, rect, px, blur, a)


def _word(p, pm, rect, px, blur, a):
    src = QRectF(pm.rect())
    if blur > 0.02:  # copias desplazadas en vertical a baja opacidad: la luz se condensa en letra
        for off, k in BLUR_COPIES:
            p.setOpacity(a * k * blur)
            p.drawPixmap(rect.translated(0, off * blur * px), pm, src)
    p.setOpacity(a * (1 - 0.45 * blur))
    p.drawPixmap(rect, pm, src)


def paint(win, p, now, w, h):
    st = vistas.state(win, "aurora")
    light = win.quality.light
    c1, c2 = aurora.tones(tuple(win.rgb))
    beat = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.2)
    _background(win, st, p, now, w, h, c1, c2, light, beat)
    if vistas.status(win, p, color.legible(c1, aurora.SKY)):
        return
    pos = win.position()
    idx = win.line_index(pos)
    if idx < 0:
        return win._message(p, "♪", rgb=color.legible(c1, aurora.SKY))
    dpr = win.devicePixelRatioF()
    if idx > 0:  # la línea anterior se disuelve hacia arriba mientras entra la nueva
        _draw_line(win, p, _line(win, st, idx - 1, w, h, c1, c2, dpr), pos, h, light, pos - win.lines[idx][0])
    if lyrics.words(win.lines[idx][1]):
        _draw_line(win, p, _line(win, st, idx, w, h, c1, c2, dpr), pos, h, light)
    p.setOpacity(1.0)

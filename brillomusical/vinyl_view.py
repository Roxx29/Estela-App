"""Vinilo: pintura. Disco a 33⅓ rpm a la derecha, palabra que suena recta a la izquierda; al cantarse cae al surco.

Truco de coste: los surcos son concéntricos, así que el disco entero (surcos + reflejo cónico) es estático y va
horneado en el fondo; solo giran la etiqueta (un pixmap pequeño) y las letras del surco. El reflejo fijo de
encima (Alta) se hornea aparte y se pinta sobre lo que gira: eso es lo que da el realismo.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QConicalGradient, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QRadialGradient, QTransform)

from . import color, kinetic, lyrics, vinyl, vistas

KEY = "vinyl"
CREAM = (240, 232, 218)
WARM = (16, 12, 10)
BIG, SMALL, ARC = 0.11, 0.042, 0.026  # tamaños de letra (·alto): palabra que suena, línea, letras del surco
CAP_HIGH, CAP_LIGHT = 60, 30  # letras visibles en el surco
ARC_ALPHA = 0.4  # las del surco son decoración (giran y a ratos van del revés): el foco es la palabra recta


def _geo(win, w, h):
    """Centro y radio del disco, pivote del brazo y columna de texto (respetando la franja reservada)."""
    avail = w - win.reserved
    R = 0.33 * h
    cx, cy = 0.69 * avail, 0.46 * h
    px, py = min(cx + 1.06 * R, avail - 0.035 * w), cy - 0.78 * R
    x0 = 0.08 * w
    return {"cx": cx, "cy": cy, "R": R, "piv": (px, py), "x0": x0, "maxw": max(0.12 * w, cx - R - 0.04 * w - x0)}


def _font(st, px, italic=False, caps=False):
    key = ("f", round(px), italic, caps)
    f = st.get(key)
    if f is None:
        for fam in ("Georgia", "Sitka Text", "Cambria", None):
            f = QFont(fam) if fam else QFont()
            if fam is None or QFontInfo(f).family().startswith(fam.split()[0]):
                break
        f.setPixelSize(max(8, round(px)))
        f.setItalic(italic)
        if caps:  # letras sueltas en arco: sin hinting (avances enteros = huecos desiguales); el espaciado se suma a mano
            f.setHintingPreference(QFont.PreferNoHinting)
        st[key] = f
    return f


def _cache(st, name):
    d = st.setdefault(name, {})
    if len(d) > 150:
        d.clear()
    return d


def _text(st, win, text, px, rgb, italic):
    """Palabra horneada en Georgia (cursiva la que suena) con sombra suave abajo."""
    pms = _cache(st, "pms")
    key = (text, round(px), rgb, italic)
    pm = pms.get(key)
    if pm is None:
        font = _font(st, px, italic)
        fm = QFontMetricsF(font)
        pad, dpr = 6, win.devicePixelRatioF()
        pm = QPixmap(max(1, round((fm.horizontalAdvance(text) + 2 * pad + 0.2 * px) * dpr)),
                     max(1, round((fm.height() + 2 * pad) * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        base = QPointF(pad, pad + fm.ascent())
        q.setPen(QColor(0, 0, 0, 120))
        q.drawText(base + QPointF(0, max(1.0, px / 28)), text)
        q.setPen(QColor(*rgb))
        q.drawText(base, text)
        q.end()
        pms[key] = pm
    return pm


def _glyph(st, win, ch, px, rgb):
    """Letra del surco (mayúscula grabada) y su avance; en caché."""
    gl = _cache(st, "gl")
    key = (ch, round(px), rgb)
    g = gl.get(key)
    if g is None:
        font = _font(st, px, caps=True)
        fm = QFontMetricsF(font)
        adv = fm.horizontalAdvance(ch) + 0.14 * font.pixelSize()
        pad, dpr = 3, win.devicePixelRatioF()
        pm = QPixmap(max(1, round((fm.horizontalAdvance(ch) + 2 * pad) * dpr)), max(1, round((fm.height() + 2 * pad) * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        if ch.strip():
            q = QPainter(pm)
            q.setRenderHint(QPainter.TextAntialiasing)
            q.setFont(font)
            q.setPen(QColor(0, 0, 0, 150))  # surco: sombra hacia dentro, como letra grabada
            q.drawText(QPointF(pad, pad + fm.ascent() + 1), ch)
            q.setPen(QColor(*rgb))
            q.drawText(QPointF(pad, pad + fm.ascent()), ch)
            q.end()
        g = gl[key] = (pm, adv)
    return g


def _bg_color(rgb):
    return color.mix(rgb, WARM, 0.88)


def _wedge(cx, cy, peak, mid, rgb, spread=1.0):
    """Reflejo cónico de dos lados (pajarita) en el eje fijo de la luz."""
    g = QConicalGradient(QPointF(cx, cy), -vinyl.LIGHT_DEG)  # Qt mide en sentido antihorario
    c = color.mix((255, 244, 228), rgb, 0.15)
    a, b = 0.03 * spread, 0.09 * spread
    for base in (0.0, 0.5, 1.0):
        for off, al in ((-b, 0), (-a, mid), (0, peak), (a, mid), (b, 0)):
            t = base + off
            if 0 <= t <= 1:
                g.setColorAt(t, QColor(*c, al))
    return g


def _background(st, win, w, h, G, rgb):
    """Fondo cálido, sombra del disco, vinilo, reflejo cónico y surcos: todo fijo, horneado una vez."""
    dpr = win.devicePixelRatioF()
    key = (w, h, rgb, win.reserved, win.quality.light, dpr)
    if st.get("bg_key") == key:
        return st["bg"]
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    bg = _bg_color(rgb)
    q.fillRect(QRectF(0, 0, w, h), QColor(*bg))
    cx, cy, R = G["cx"], G["cy"], G["R"]
    glow = QRadialGradient(QPointF(cx, cy), 1.7 * R)  # luz cálida de la portada tras el plato
    gc = color.mix(rgb, (255, 200, 150), 0.3)
    for t, al in ((0, 70), (0.45, 30), (0.75, 9), (1, 0)):  # caída suave, sin borde visible
        glow.setColorAt(t, QColor(*gc, al))
    q.fillRect(QRectF(0, 0, w, h), glow)
    side = QLinearGradient(0, 0, 0.5 * w, 0)  # la columna de texto, un poco más oscura: el foco es la palabra
    side.setColorAt(0, QColor(0, 0, 0, 70))
    side.setColorAt(1, QColor(0, 0, 0, 0))
    q.fillRect(QRectF(0, 0, 0.5 * w, h), side)
    sh = QRadialGradient(QPointF(cx + 0.03 * R, cy + 0.06 * R), 1.14 * R)  # sombra del disco
    sh.setColorAt(0.80, QColor(0, 0, 0, 170))
    sh.setColorAt(1, QColor(0, 0, 0, 0))
    q.setPen(Qt.NoPen)
    q.setBrush(sh)
    q.drawEllipse(QPointF(cx + 0.03 * R, cy + 0.06 * R), 1.14 * R, 1.14 * R)
    base = QRadialGradient(QPointF(cx, cy), R)  # vinilo: negro con un punto de color de la portada
    base.setColorAt(0, QColor(*color.mix(rgb, (14, 14, 16), 0.93)))
    base.setColorAt(1, QColor(9, 9, 10))
    q.setBrush(base)
    q.drawEllipse(QPointF(cx, cy), R, R)
    ring = QPainterPath()  # zona grabada (sin etiqueta)
    ring.addEllipse(QPointF(cx, cy), 0.99 * R, 0.99 * R)
    ring.addEllipse(QPointF(cx, cy), (vinyl.LABEL + 0.03) * R, (vinyl.LABEL + 0.03) * R)
    q.setBrush(_wedge(cx, cy, 90, 34, rgb))
    q.drawPath(ring)
    q.setBrush(_wedge(cx, cy, 26, 10, rgb, 2.6))  # halo ancho del reflejo
    q.drawPath(ring)
    q.setBrush(Qt.NoBrush)
    rnd = random.Random(7)
    gaps = (0.52, 0.68, 0.81)  # separaciones entre pistas: bandas lisas y brillantes
    r = (vinyl.LABEL + 0.035) * R
    while r < 0.985 * R:
        f = r / R
        if any(abs(f - g) < 0.008 for g in gaps):
            r += 1.6
            continue
        if rnd.random() < 0.55:
            q.setPen(QPen(QColor(0, 0, 0, rnd.randint(40, 90)), 0.8))
        else:
            q.setPen(QPen(QColor(255, 255, 255, rnd.randint(5, 15)), 0.7))
        q.drawEllipse(QPointF(cx, cy), r, r)
        r += rnd.uniform(1.2, 2.1)
    for g in gaps:
        q.setPen(QPen(QColor(255, 255, 255, 16), 2.2))
        q.drawEllipse(QPointF(cx, cy), g * R, g * R)
        q.setPen(QPen(QColor(0, 0, 0, 120), 0.8))
        q.drawEllipse(QPointF(cx, cy), g * R + 1.6, g * R + 1.6)
    q.setPen(QPen(QColor(255, 255, 255, 34), 1.4))  # canto del disco
    q.drawEllipse(QPointF(cx, cy), R - 0.7, R - 0.7)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(0, 0, 0, 140))  # hueco de la etiqueta
    q.drawEllipse(QPointF(cx, cy), (vinyl.LABEL + 0.012) * R, (vinyl.LABEL + 0.012) * R)
    q.end()
    st["bg_key"], st["bg"] = key, pm
    return pm


def _sheen(st, win, G, rgb):
    """Reflejo fijo de encima (Alta): brillo cónico suave sobre etiqueta y letras, que no gira."""
    R, dpr = G["R"], win.devicePixelRatioF()
    key = (round(R), rgb, dpr)
    if st.get("sh_key") != key:
        s = 2 * R
        pm = QPixmap(round(s * dpr), round(s * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        q.setBrush(_wedge(R, R, 34, 12, rgb, 1.6))
        q.drawEllipse(QPointF(R, R), R - 1, R - 1)
        q.end()
        st["sh_key"], st["sh"] = key, pm
    return st["sh"]


def _label(st, win, G, rgb):
    """Etiqueta: la carátula recortada en círculo (o el color de la portada), título en arco y agujero central."""
    img = win.cover.img
    Rl, dpr = vinyl.LABEL * G["R"], win.devicePixelRatioF()
    title = (win.snap or {}).get("title", "") or ""
    key = (img.cacheKey() if isinstance(img, QImage) else None, rgb, round(Rl), dpr, title)
    if st.get("lb_key") == key:
        return st["lb"]
    s = 2 * Rl
    pm = QPixmap(round(s * dpr), round(s * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addEllipse(QPointF(Rl, Rl), Rl, Rl)
    q.setClipPath(clip)
    if isinstance(img, QImage) and not img.isNull():
        q.drawImage(QRectF(0, 0, s, s), img)
        band = QColor(0, 0, 0, 110)
    else:
        g = QRadialGradient(QPointF(0.8 * Rl, 0.7 * Rl), 1.3 * Rl)
        g.setColorAt(0, QColor(*color.mix(rgb, (255, 255, 255), 0.18)))
        g.setColorAt(1, QColor(*color.mix(rgb, (0, 0, 0), 0.35)))
        q.fillRect(QRectF(0, 0, s, s), g)
        band = QColor(0, 0, 0, 40)
    q.setClipping(False)
    edge = QRadialGradient(QPointF(Rl, Rl), Rl)  # borde algo más oscuro: la etiqueta está pegada, no flota
    edge.setColorAt(0.8, QColor(0, 0, 0, 0))
    edge.setColorAt(1, QColor(0, 0, 0, 90))
    q.setPen(Qt.NoPen)
    q.setBrush(edge)
    q.drawEllipse(QPointF(Rl, Rl), Rl, Rl)
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(band, 0.18 * Rl))  # banda bajo el título (legible sobre cualquier carátula)
    q.drawEllipse(QPointF(Rl, Rl), 0.80 * Rl, 0.80 * Rl)
    q.setPen(QPen(QColor(255, 255, 255, 40), 0.8))
    q.drawEllipse(QPointF(Rl, Rl), 0.90 * Rl, 0.90 * Rl)
    if title:
        text = title.upper()[:28]
        font = _font(st, 0.12 * Rl, caps=True)
        fm = QFontMetricsF(font)
        q.setFont(font)
        tc = color.legible(CREAM, (40, 40, 40), 4.5)
        track = 0.14 * font.pixelSize()
        advs = [fm.horizontalAdvance(c) + track for c in text]
        rr = 0.80 * Rl - 0.5 * (fm.ascent() - fm.descent())
        total = sum(advs) / rr
        a = -math.pi / 2 - total / 2  # centrado arriba, leyendo en sentido horario
        for c, adv in zip(text, advs):
            ang = a + adv / 2 / rr
            q.setTransform(QTransform(-math.sin(ang), math.cos(ang), -math.cos(ang), -math.sin(ang),
                                      Rl + rr * math.cos(ang), Rl + rr * math.sin(ang)))
            q.setPen(QColor(*tc))
            q.drawText(QPointF(-(adv - track) / 2, 0), c)
            a += adv / rr
        q.resetTransform()
        f2 = _font(st, 0.10 * Rl, italic=True)
        q.setFont(f2)
        q.setPen(QColor(*tc, 200))
        q.drawText(QRectF(0, 1.18 * Rl, s, 0.3 * Rl), Qt.AlignHCenter | Qt.AlignTop, "33⅓")
    hole = QRadialGradient(QPointF(Rl, Rl), 0.11 * Rl)  # eje metálico y agujero
    hole.setColorAt(0, QColor(30, 30, 32))
    hole.setColorAt(0.5, QColor(50, 50, 54))
    hole.setColorAt(0.75, QColor(200, 200, 205))
    hole.setColorAt(1, QColor(90, 90, 95))
    q.setPen(Qt.NoPen)
    q.setBrush(hole)
    q.drawEllipse(QPointF(Rl, Rl), 0.11 * Rl, 0.11 * Rl)
    q.end()
    st["lb_key"], st["lb"] = key, pm
    return pm


def _arm(st, win, G, rgb):
    """Brazo estilizado en coordenadas locales: pivote en (0, 0) y aguja en (L, 0). Con su sombra."""
    px, py = G["piv"]
    D = math.hypot(G["cx"] - px, G["cy"] - py)
    L, R, dpr = 0.82 * D, G["R"], win.devicePixelRatioF()
    key = (round(L), round(R), rgb, dpr)
    if st.get("arm_key") != key:
        left, hh = 0.24 * R, 0.30 * R
        wpx = L + left + 0.08 * R
        out = []
        for shadow in (False, True):
            pm = QPixmap(round(wpx * dpr), round(hh * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.Antialiasing)
            q.translate(left, hh / 2)
            metal = QLinearGradient(0, -0.02 * R, 0, 0.02 * R)
            metal.setColorAt(0, QColor(235, 235, 238))
            metal.setColorAt(0.5, QColor(150, 150, 156))
            metal.setColorAt(1, QColor(70, 70, 76))
            q.setPen(Qt.NoPen)
            q.setBrush(QColor(28, 28, 30))  # contrapeso
            q.drawRoundedRect(QRectF(-0.22 * R, -0.045 * R, 0.12 * R, 0.09 * R), 0.02 * R, 0.02 * R)
            q.setBrush(metal)
            q.drawRoundedRect(QRectF(-0.11 * R, -0.011 * R, 0.86 * L + 0.11 * R, 0.022 * R), 0.01 * R, 0.01 * R)
            q.save()
            q.translate(0.86 * L, 0)
            q.rotate(-18)  # cápsula en ángulo, como un brazo en S simplificado
            q.setBrush(QColor(24, 24, 26))
            hl = (L - 0.86 * L) / math.cos(math.radians(18))
            q.drawRoundedRect(QRectF(-0.01 * R, -0.032 * R, hl + 0.05 * R, 0.064 * R), 0.012 * R, 0.012 * R)
            q.setBrush(QColor(*color.legible(rgb, (24, 24, 26), 3.0)))  # filo del color de la portada
            q.drawRect(QRectF(0.02 * R, -0.032 * R, hl, 0.008 * R))
            q.restore()
            pv = QRadialGradient(QPointF(-0.02 * R, -0.02 * R), 0.10 * R)  # pivote
            pv.setColorAt(0, QColor(210, 210, 215))
            pv.setColorAt(1, QColor(45, 45, 50))
            q.setBrush(pv)
            q.drawEllipse(QPointF(0, 0), 0.075 * R, 0.075 * R)
            q.setBrush(QColor(20, 20, 22))
            q.drawEllipse(QPointF(0, 0), 0.025 * R, 0.025 * R)
            if shadow:
                q.resetTransform()
                q.setCompositionMode(QPainter.CompositionMode_SourceIn)
                q.fillRect(QRectF(0, 0, wpx, hh), QColor(0, 0, 0, 255))
            q.end()
            out.append(pm)
        st["arm_key"], st["arm"] = key, (out[0], out[1], left, hh, L, D)
    return st["arm"]


def _draw_arm(p, st, win, G, rgb, pos, dur):
    pm, shadow, left, hh, L, D = _arm(st, win, G, rgb)
    px, py = G["piv"]
    R = G["R"]
    tc = math.degrees(math.atan2(G["cy"] - py, G["cx"] - px))
    rest = vinyl.arm_reach(D, L, 1.16 * R)
    play = vinyl.arm_reach(D, L, vinyl.needle(pos, dur) * R)
    k = vinyl.arm_in(pos, dur)
    ang = tc - (rest + (play - rest) * k)
    lift = 1 - k
    dpr = pm.devicePixelRatio()
    src = QRectF(pm.rect())
    dst = QRectF(-left, -hh / 2, pm.width() / dpr, pm.height() / dpr)
    so = 0.02 * R + 0.05 * R * lift  # en el aire la sombra se separa
    p.setTransform(QTransform().translate(px + so, py + 1.4 * so).rotate(ang).scale(1 + 0.03 * lift, 1 + 0.03 * lift))
    p.setOpacity(0.45 - 0.15 * lift)
    p.drawPixmap(dst, shadow, src)
    p.setTransform(QTransform().translate(px, py).rotate(ang).scale(1 + 0.03 * lift, 1 + 0.03 * lift))
    p.setOpacity(1.0)
    p.drawPixmap(dst, pm, src)
    p.resetTransform()


def _line(st, win, j, h, R):
    """Datos fijos de la línea j: palabras, tiempos, caídas, voz y ángulo de cada letra en el disco."""
    lines = _cache(st, "lines")
    d = lines.get(j)
    if d is not None:
        return d
    start, text = win.lines[j]
    words = lyrics.words(text)
    end = win.lines[j + 1][0] if j + 1 < len(win.lines) else start + 6
    times = lyrics.word_times(win.lines, j) if words else []
    if len(times) != len(words):
        times = [start] * len(words)
    falls = vinyl.fall_times(times, end)
    m = win.model[j] if j < len(win.model) else None
    voice = win._voice(m["agent"]) if m else tuple(win.rgb)
    bgs = [x[3] for x in m["words"]] if m and len(m["words"]) == len(words) else [False] * len(words)
    arc_rgb = color.mix((226, 220, 210), voice, 0.28)
    px = ARC * h
    advs = [[_glyph(st, win, c, px, arc_rgb)[1] for c in wd.upper()] for wd in words]
    halves = [sum(a) / 2 for a in advs]
    radii = [vinyl.spiral(f) * R for f in falls]
    centers = vinyl.word_centers(falls, halves, radii, 0.5 * px)
    glyphs, owner, angles, rrs = [], [], [], []
    for i, wd in enumerate(words):  # cada palabra en su vuelta de la espiral, centrada donde aterrizó
        start_deg = centers[i] + math.degrees(halves[i] / radii[i])
        for c, a in zip(wd.upper(), vinyl.arc_layout(advs[i], radii[i], start_deg)):
            glyphs.append(c)
            owner.append(i)
            angles.append(a)
            rrs.append(radii[i])
    d = {"words": words, "times": times, "falls": falls, "voice": voice, "bgs": bgs, "arc_rgb": arc_rgb,
         "glyphs": glyphs, "owner": owner, "angles": angles, "rrs": rrs, "short": end - start < 1.0,
         "mid": dict(enumerate(centers)), "radii": radii}
    lines[j] = d
    return d


def paint(win, p, now, w, h):
    st = vistas.state(win, KEY)
    rgb = tuple(win.rgb)
    light = win.quality.light
    G = _geo(win, w, h)
    cx, cy, R = G["cx"], G["cy"], G["R"]
    p.drawPixmap(0, 0, _background(st, win, w, h, G, rgb))
    snap = win.snap
    pos = win.position() if snap else 0.0
    dur = snap["duration"] if snap else 0
    rot = vinyl.rotation(pos, [now - b for b in win.beats], now - win.drop_t, light)
    lb = _label(st, win, G, rgb)
    p.setTransform(QTransform().translate(cx, cy).rotate(rot))
    vistas.blit(p, lb, 0, 0)
    p.resetTransform()
    p.setOpacity(1.0)
    bg = _bg_color(rgb)
    if vistas.status(win, p, CREAM):
        _draw_arm(p, st, win, G, rgb, pos, dur)
        return
    idx = win.line_index(pos)
    yb = 0.46 * h
    cap_pm = _text(st, win, f"{snap['title']}  ·  {snap['artist']}".upper(), 0.019 * h, CREAM, False)
    p.setOpacity(0.45)  # pie de etiqueta del disco, arriba a la izquierda
    p.drawPixmap(QPointF(G["x0"] - 6, 0.08 * h), cap_pm)
    x0, maxw = G["x0"], G["maxw"]
    cap = CAP_LIGHT if light else CAP_HIGH
    # --- letras en el surco: de la más nueva a la más vieja, con tope ---
    rank, draws, flying = 0, [], []
    for j in range(idx, max(-1, idx - 8), -1):
        d = _line(st, win, j, h, R)
        if not d["words"]:
            continue
        for k in range(len(d["glyphs"]) - 1, -1, -1):
            if rank >= cap:
                break
            i = d["owner"][k]
            dt = pos - d["falls"][i]
            if dt < 0:
                continue
            pr = vinyl.fall(dt, d["short"])
            if d["glyphs"][k] == " ":
                continue
            arrive = vinyl.in_out_cubic((pr - 0.55) / 0.45)
            a = ARC_ALPHA * vinyl.letter_alpha(rank, cap) * arrive
            rank += 1
            if a > 0.01:
                draws.append((d["angles"][k] + rot, d["rrs"][k], d["glyphs"][k], d["arc_rgb"], a))
        for i in range(len(d["words"]) if j == idx else 0):  # solo vuelan las de la línea que suena
            dt = pos - d["falls"][i]
            if 0 <= dt and vinyl.fall(dt, d["short"]) < 1:
                flying.append((d, i, vinyl.fall(dt, d["short"])))
    px_arc = ARC * h
    for phi, rr, ch, crgb, a in draws:
        pm, _ = _glyph(st, win, ch, px_arc, crgb)
        if not light:
            a = min(1.0, a * (0.75 + 0.6 * vinyl.glint(phi)))  # brilla al pasar por el reflejo
        r = math.radians(phi)
        s, c = math.sin(r), math.cos(r)
        p.setTransform(QTransform(s, -c, c, s, cx + rr * c, cy + rr * s))
        dpr = pm.devicePixelRatio()
        pw, pph = pm.width() / dpr, pm.height() / dpr
        p.setOpacity(a)
        p.drawPixmap(QRectF(-pw / 2, -pph / 2, pw, pph), pm, QRectF(pm.rect()))
    p.resetTransform()
    if not light:
        p.setOpacity(1.0)
        vistas.blit(p, _sheen(st, win, G, rgb), cx, cy)
    _draw_arm(p, st, win, G, rgb, pos, dur)
    # --- columna de texto: línea completa arriba, palabra que suena recta y grande, siguiente abajo ---
    big = BIG * h
    cur = None
    if idx >= 0:
        d = _line(st, win, idx, h, R)
        for i, t in enumerate(d["times"]):
            if t <= pos < d["falls"][i]:
                cur = i
        voice = color.legible(color.mix(d["voice"], CREAM, 0.3), bg, 4.5)
        if d["words"]:
            sp = SMALL * h
            pms = []
            for i, wd in enumerate(d["words"]):
                rgb_w = voice if i == cur else CREAM
                pms.append(_text(st, win, wd, sp, rgb_w, False))
            dpr = pms[0].devicePixelRatio()
            widths = [pm.width() / dpr - 12 for pm in pms]
            rows = kinetic.wrap(widths, 0.28 * sp, maxw)[-2:] if len(widths) else []
            lh = 1.35 * sp
            top = yb - 0.95 * big - lh * len(rows)
            enter = vinyl.out_cubic((pos - win.lines[idx][0]) / 0.3)
            for r_, row in enumerate(rows):
                x = x0
                for i in row:
                    sung = d["falls"][i] <= pos
                    al = 1.0 if i == cur else 0.42 if sung else 0.80
                    p.setOpacity(al * enter)
                    p.drawPixmap(QPointF(x - 6, top + r_ * lh + 8 * (1 - enter)), pms[i])
                    x += widths[i] + 0.28 * sp
        if cur is not None:
            wd = d["words"][cur]
            bigpx = big * (0.7 if d["bgs"][cur] else 1.0)
            pm = _text(st, win, wd, bigpx, voice, True)
            dpr = pm.devicePixelRatio()
            pw, pph = pm.width() / dpr, pm.height() / dpr
            sc = min(1.0, (maxw + 12) / pw)
            tw = pos - d["times"][cur]
            e = vinyl.out_cubic(tw / (0.12 if d["short"] else 0.18))
            rect = QRectF(x0 - 6, yb - pph * sc / 2 + 0.012 * h * (1 - e), pw * sc, pph * sc)
            if win.bloom_k:
                win.finish.draw_bloom(p, pm, rect, d["voice"], e * win.bloom_k)
            p.setOpacity(e)
            p.drawPixmap(rect, pm, QRectF(pm.rect()))
            span = max(0.05, d["falls"][cur] - d["times"][cur])  # la aguja de la palabra: una raya que avanza
            prog = max(0.0, min(1.0, tw / span))
            uw = (pw * sc - 12) * prog
            y = rect.bottom() - 0.1 * big
            p.setOpacity(0.25 * e)
            p.fillRect(QRectF(x0, y, pw * sc - 12, 1.5), QColor(*CREAM))
            p.setOpacity(0.9 * e)
            p.fillRect(QRectF(x0, y, uw, 1.5), QColor(*voice))
    nxt = idx + 1
    while nxt < len(win.lines) and not lyrics.words(win.lines[nxt][1]):
        nxt += 1
    if nxt < len(win.lines) and win.lines[nxt][0] - pos < 8:
        text = " ".join(lyrics.words(win.lines[nxt][1]))
        pm = _text(st, win, text, SMALL * h, CREAM, True)
        dpr = pm.devicePixelRatio()
        pw, pph = pm.width() / dpr, pm.height() / dpr
        sc = min(1.0, (maxw + 12) / pw)
        p.setOpacity(0.38 if idx >= 0 else 0.7)
        p.drawPixmap(QRectF(x0 - 6, yb + 0.85 * big, pw * sc, pph * sc), pm, QRectF(pm.rect()))
    # --- palabras en vuelo: de la columna al surco de las 9 en punto, tumbándose al arco ---
    for d, i, t in flying:
        wd = d["words"][i]
        bigpx = big * (0.7 if d["bgs"][i] else 1.0)
        voice = color.legible(color.mix(d["voice"], CREAM, 0.3), bg, 4.5)
        pm = _text(st, win, wd, bigpx, voice, True)
        dpr = pm.devicePixelRatio()
        pw, pph = pm.width() / dpr, pm.height() / dpr
        sc0 = min(1.0, (maxw + 12) / pw)
        phi = d["mid"].get(i, 180.0) + rot
        rr = d["radii"][i]
        ex, ey = cx + rr * math.cos(math.radians(phi)), cy + rr * math.sin(math.radians(phi))
        sx, sy = x0 - 6 + pw * sc0 / 2, yb
        ax = vinyl.out_cubic(t)  # sale rápido: deja libre la casilla de la palabra nueva
        x = sx + (ex - sx) * ax
        y = sy + (ey - sy) * t * t + 0.025 * h * math.sin(math.pi * t)  # se hunde un poco al caer al surco
        target = (phi - 90.0 + 180.0) % 360.0 - 180.0
        ang = target * vinyl.in_out_cubic(t) ** 2
        s = sc0 + (0.42 * sc0 - sc0) * vinyl.in_out_cubic(t)
        p.setTransform(QTransform().translate(x, y).rotate(ang).scale(s, s))
        p.setOpacity(1.0 - vinyl.in_out_cubic((t - 0.3) / 0.7))
        p.drawPixmap(QRectF(-pw / 2, -pph / 2, pw, pph), pm, QRectF(pm.rect()))
    p.resetTransform()
    p.setOpacity(1.0)

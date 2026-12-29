"""Túnel (pintura): nebulosa lejana (horneada), radios que giran, anillos de hormigón o de neón que vienen hacia la
cámara, luces de pared y motas; la palabra que suena sale del punto de fuga y se queda grande, blanca con halo.

Orden: fondo → túnel (dos pasadas: fuera de la caja de la letra al 100 %, dentro al 35 %) → fogonazo →
palabras que aún viajan por detrás → velo → línea vieja → línea nueva.
Drop: «salto al hiperespacio» (tunnel.hyper / warp / squeeze / flare).
"""
import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient

from . import arc, color, kinetic, lyrics, tunnel, vinyl, vistas
from .effects import env, smooth

WHITE = (255, 255, 255)
LIVE = 1.10  # la que suena, más grande que las demás
BAKES = 3  # pixmaps de palabra horneados como mucho por fotograma (sin tirones al abrir ni al cambiar de línea)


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


M = 0.04  # margen del fondo por lado (·lado), para la cámara


def _far(w, h, avail, accent, second, night, dpr, light):
    """Fondo lejano: degradado hacia el punto de fuga, nebulosa a dos tonos, estrellas y radios fijos (Ligera)."""
    mx, my = (0, 0) if light else (M * w, M * h)
    pm, q = _pixmap(w + 2 * mx, h + 2 * my, dpr)
    q.translate(mx, my)
    vx, vy = avail / 2, tunnel.VP_Y * h
    far = math.hypot(max(vx, w - vx), max(vy, h - vy)) * (1 + 2 * M)
    g = QRadialGradient(vx, vy, far)
    g.setColorAt(0, _c(color.mix(night, accent, 0.22)))
    g.setColorAt(0.25, _c(color.mix(night, accent, 0.09)))
    g.setColorAt(1, _c(color.mix(night, (0, 0, 0), 0.6)))
    q.fillRect(QRectF(-mx, -my, w + 2 * mx, h + 2 * my), g)
    for k in range(9 if not light else 5):  # nubes de nebulosa, más densas cerca del punto de fuga
        a = k * 2.39996
        d = (0.06 + 0.05 * (k % 4)) * h
        cx, cy = vx + d * 2.2 * math.cos(a), vy + d * math.sin(a)
        r = (0.10 + 0.04 * (k % 3)) * h
        n = QRadialGradient(cx, cy, r)
        n.setColorAt(0, _c(accent if k % 2 else second, 34))
        n.setColorAt(1, _c(accent, 0))
        q.setBrush(n)
        q.drawEllipse(QPointF(cx, cy), r, r)
    for i in range(90):  # estrellas lejanas
        x, y = ((i * 0.618034) % 1.0) * w, ((i * 0.381966 + 0.2) % 1.0) * h
        q.setBrush(_c(WHITE, 30 + 50 * ((i * 0.7548) % 1.0)))
        q.drawEllipse(QPointF(x, y), 0.9, 0.9)
    if light:  # Ligera: los radios no giran, van en el fondo
        for k in range(32):
            a = k * math.tau / 32
            q.setPen(QPen(_c(accent, 16 if k % 2 else 28), 1.0))
            q.drawLine(QPointF(vx + 0.03 * h * math.cos(a), vy + 0.03 * h * math.sin(a)),
                       QPointF(vx + far * math.cos(a), vy + far * math.sin(a)))
        q.setPen(Qt.NoPen)
    core = QRadialGradient(vx, vy, 0.09 * h)
    core.setColorAt(0, _c(color.mix(accent, WHITE, 0.25), 60))
    core.setColorAt(1, _c(accent, 0))
    q.setBrush(core)
    q.drawEllipse(QPointF(vx, vy), 0.09 * h, 0.09 * h)
    q.end()
    return pm


def _glow(rgb, a=255):
    """Punto de luz 64×64 (luces de pared, motas, estallido del drop y luz del final)."""
    pm, q = _pixmap(64, 64, 1)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(color.mix(rgb, WHITE, 0.7), a))
    g.setColorAt(0.25, _c(rgb, a * 0.5))
    g.setColorAt(1, _c(rgb, 0))
    q.fillRect(QRectF(0, 0, 64, 64), g)
    q.end()
    return pm


RING, RING_R = 256, 228  # medio lado del pixmap del anillo y radio del anillo dentro de él


def _ring(accent, light, concrete=False):
    """Anillo horneado: neón (resplandor + núcleo claro) u hormigón (aro gris con canto iluminado)."""
    pm, q = _pixmap(2 * RING, 2 * RING, 1)
    q.setBrush(Qt.NoBrush)
    o = QPointF(RING, RING)
    if concrete:
        q.setPen(QPen(_c((70, 72, 80), 150), 16))
        q.drawEllipse(o, RING_R, RING_R)
        q.setPen(QPen(_c(color.mix(accent, (200, 200, 206), 0.75), 200), 3))
        q.drawEllipse(o, RING_R - 7, RING_R - 7)  # canto interior: le da la luz del túnel
        q.setPen(QPen(_c((20, 20, 26), 160), 2))
        q.drawEllipse(o, RING_R + 8, RING_R + 8)
    else:
        if not light:
            for wd, a in ((30, 20), (16, 46)):
                q.setPen(QPen(_c(accent, a), wd))
                q.drawEllipse(o, RING_R, RING_R)
        q.setPen(QPen(_c(color.mix(accent, WHITE, 0.35), 215), 5))
        q.drawEllipse(o, RING_R, RING_R)
        q.setPen(QPen(_c(color.mix(accent, WHITE, 0.8), 160), 1.6))
        q.drawEllipse(o, RING_R, RING_R)
    q.end()
    return pm


def _veil(rx, ry, dpr):
    """Sombra suave detrás de la letra."""
    pm, q = _pixmap(2 * rx, 2 * ry, dpr)
    q.translate(rx, ry)
    q.scale(1, ry / rx)
    g = QRadialGradient(0, 0, rx)
    g.setColorAt(0, QColor(0, 0, 0, 160))
    g.setColorAt(0.6, QColor(0, 0, 0, 100))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.setBrush(g)
    q.drawEllipse(QPointF(0, 0), rx, rx)
    q.end()
    return pm


# --- letra ---

def _font(st, px):
    key = ("font", round(px))
    f = st.get(key)
    if f is None:
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setWeight(QFont.Bold)
        st[key] = f
    return f


def _pad(px):
    return max(6, math.ceil(0.24 * px) + 3)  # halo y tildes de mayúscula (ÚÑÉÍ) caben de sobra


def word_pm(st, text, px, kind, tint, dpr, force=False):
    """Palabra horneada. kind: live (blanca con halo de color, a LIVE×) | plain (blanca con contorno oscuro).

    Devuelve None si este fotograma ya horneó BAKES pixmaps (salvo force): se pinta en el siguiente.
    """
    cache = st.setdefault("pms", {})
    key = (text, round(px), kind, tint if kind == "live" else None, dpr)
    pm = cache.get(key)
    if pm is not None or (not force and st.get("baked", 0) >= BAKES):
        return pm
    st["baked"] = st.get("baked", 0) + 1
    if kind == "live":
        px *= LIVE
    font = _font(st, px)
    fm = QFontMetricsF(font)
    pad = _pad(px)
    pm, q = _pixmap(fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad, dpr)
    path = QPainterPath()
    path.addText(QPointF(pad, pad + fm.ascent()), font, text)
    q.setBrush(Qt.NoBrush)
    if kind == "live":
        for wd, a in ((0.36, 22), (0.24, 34), (0.14, 60), (0.07, 120)):  # halo del color de la carátula
            q.strokePath(path, QPen(_c(tint, a), wd * px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.strokePath(path, QPen(QColor(0, 0, 0, 170), max(2.0, 0.05 * px), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.fillPath(path, _c(WHITE))
    q.end()
    if len(cache) > 120:  # la más antigua fuera (nunca clear entero: tirones al cambiar de línea)
        cache.pop(next(iter(cache)))
    cache[key] = pm
    return pm


def _filtered(win, st):
    """Líneas con palabras: (índices, inicios, finales), una vez por letra."""
    key = (id(win.lines), len(win.lines), id(win.model))
    if st.get("lf_key") != key:
        idx = [i for i, ln in enumerate(win.lines) if lyrics.words(ln[1])]
        ends = []
        for i in idx:
            nxt = win.lines[i + 1][0] if i + 1 < len(win.lines) else win.lines[i][0] + 6
            mdl = win.model[i] if 0 <= i < len(win.model) else None
            e = mdl.get("end", 0) if mdl else 0
            ends.append(e if win.lines[i][0] < e <= nxt else nxt)
        st["lf_key"], st["lf"] = key, (idx, [win.lines[i][0] for i in idx], ends)
    return st["lf"]


def _line(win, st, idx, end, w, h, tones, dpr):
    """Composición de la línea idx, una vez: textos, centros, caja de la letra y tiempos."""
    cache = st.setdefault("lines", {})
    key = (idx, w, h, win.reserved, tones, dpr)
    out = cache.get(key)
    if out is not None:
        return out
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    times += [end] * (len(words) - len(times))
    avail = w - win.reserved
    maxw = 0.88 * avail
    px = tunnel.SIZE * h
    while True:  # como mucho 2 filas (más con la letra ya al mínimo)
        fm = QFontMetricsF(_font(st, px))
        scale = [0.74 if b else 1.0 for b in bgs]
        widths = [fm.horizontalAdvance(x) * s for x, s in zip(words, scale)]
        space = 0.46 * px  # hueco para que la que suena (LIVE×) no pise a sus vecinas
        if vinyl.split_rows(widths, space, maxw) is not None or px <= tunnel.SIZE_MIN * h:
            break
        px = max(tunnel.SIZE_MIN * h, px * 0.92)
    fit = [min(1.0, 0.9 * avail / x) if x else 1.0 for x in widths]  # una palabra enorme se encoge
    scale = [s * f for s, f in zip(scale, fit)]
    widths = [x * f for x, f in zip(widths, fit)]
    rows = vinyl.split_rows(widths, space, maxw) or kinetic.wrap(widths, space, maxw)  # sin huérfana
    lh = 1.16 * px
    centers = [None] * len(words)
    cy = tunnel.TEXT_Y * h
    x0 = avail
    for r, row in enumerate(rows):
        x = (avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2
        x0 = min(x0, x)
        mid = cy + (r - (len(rows) - 1) / 2) * lh
        for i in row:
            centers[i] = (x + widths[i] / 2, mid)
            x += widths[i] + space
    half = len(rows) * lh / 2 + 0.1 * px
    box = (x0 - 0.1 * px, cy - half, avail - x0 + 0.1 * px, cy + half)  # caja de la letra (anillos atenuados)
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    agent = model["agent"] if model else None
    if len(cache) > 6:  # la más antigua fuera
        cache.pop(next(iter(cache)))
    out = cache[key] = {"words": words, "px": px, "scale": scale, "centers": centers, "times": times, "ends": ends,
                        "start": win.lines[idx][0], "tint": tones[1] if agent == "v2" else tones[0],
                        "rows": len(rows), "lh": lh, "box": box}
    return out


def _draw(p, pm, x, y, s, a):
    if pm is not None and a > 0.004:
        vistas.blit(p, pm, x, y, s, a)


def _words(win, st, now, pos, L, a_line, g, vx, vy, dpr, back, front, live_ok):
    """Reparte las palabras de una línea en `back` (aún viajan por detrás del velo) y `front`.

    Una sola copia por palabra: la pendiente se apaga al salir la que vuela; la cantada se funde de encendida a
    apagada al mismo tamaño. g: escala de la línea respecto al punto de fuga (la vieja pasa junto a la cámara).
    """
    pulse = 1 + 0.03 * env(now - win.beat_t, 0.03, 0.2)
    for i, c in enumerate(L["centers"]):
        if c is None:
            continue
        text, sc = L["words"][i], L["scale"][i] * g
        X, Y = vx + (c[0] - vx) * g, vy + (c[1] - vy) * g
        tw, dur = pos - L["times"][i], L["ends"][i] - L["times"][i]
        pa, ps = tunnel.pending(tw)
        if pa * a_line > 0.004:
            front.append((word_pm(st, text, L["px"], "plain", None, dpr), X, Y, sc * ps, pa * a_line, False))
        f = tunnel.fly(tw)
        if f is None:
            continue
        k, s, a = f
        x, y = vx + (X - vx) * k, vy + (Y - vy) * k
        if tw <= dur:  # la que suena: vuela desde el punto de fuga
            pm = word_pm(st, text, L["px"], "live", L["tint"], dpr, force=True)
            if k >= 0.999:
                s *= pulse
            (back if s < tunnel.BEHIND else front).append((pm, x, y, sc * s, a * a_line, live_ok))
            continue
        on = smooth(tunnel.lit(tw, dur))  # cantada: de encendida a blanca al 55 %, mismo tamaño
        size = 1 + (LIVE - 1) * on
        if on < 1:
            front.append((word_pm(st, text, L["px"], "plain", None, dpr), x, y, sc * size,
                          tunnel.SUNG * (1 - on) * a * a_line, False))
        if on > 0:
            front.append((word_pm(st, text, L["px"], "live", L["tint"], dpr), x, y, sc * size / LIVE,
                          on * a * a_line, False))


def _blit_words(win, p, ops, tint):
    for pm, x, y, s, a, bloom in ops:
        if pm is None or a <= 0.004:
            continue
        if bloom and win.bloom_k:  # resplandor común de la palabra que suena
            dw, dh = pm.width() / pm.devicePixelRatio() * s, pm.height() / pm.devicePixelRatio() * s
            win.finish.draw_bloom(p, pm, QRectF(x - dw / 2, y - dh / 2, dw, dh), tint, 0.8 * win.bloom_k * a)
        vistas.blit(p, pm, x, y, s, a)


def _prebake(st, L, dpr):
    """Hornea con lo que sobre del presupuesto los pixmaps de la línea siguiente."""
    for text in L["words"]:
        if st.get("baked", 0) >= BAKES:
            return
        word_pm(st, text, L["px"], "plain", None, dpr)
    if L["words"]:
        word_pm(st, L["words"][0], L["px"], "live", L["tint"], dpr)


HOLE = 0.58  # medio lado del cuadrado vacío dentro del anillo (·radio del pixmap): ahí no hay nada que pintar


def _ring_at(p, ring, ox, oy, r, w, h):
    """Anillo de medio lado r centrado en (ox, oy). Los grandes se pintan en 4 franjas alrededor del hueco:
    el interior transparente cubría casi toda la pantalla y era lo más caro del fotograma."""
    S = ring.width()
    if r < 0.3 * h:
        p.drawPixmap(QRectF(ox - r, oy - r, 2 * r, 2 * r), ring, QRectF(0, 0, S, S))
        return
    x0, y0 = round(ox - r), round(oy - r)
    k = S / (2 * r)  # px del pixmap por px de pantalla
    a, b = round(ox - HOLE * r), round(ox + HOLE * r)
    c, d = round(oy - HOLE * r), round(oy + HOLE * r)
    x1, y1 = round(ox + r), round(oy + r)
    for X0, Y0, X1, Y1 in ((x0, y0, x1, c), (x0, d, x1, y1), (x0, c, a, d), (b, c, x1, d)):
        if X1 <= max(X0, 0) or Y1 <= max(Y0, 0) or X0 >= w or Y0 >= h:
            continue  # franja fuera de la pantalla
        p.drawPixmap(QRectF(X0, Y0, X1 - X0, Y1 - Y0), ring,
                     QRectF((X0 - x0) * k, (Y0 - y0) * k, (X1 - X0) * k, (Y1 - Y0) * k))


def _advance(win, st, now, pos, A, age, light):
    """Avanza las fases (una vez por fotograma) y devuelve lo que necesita el túnel."""
    dpos = pos - st.get("ppos", pos)
    st["ppos"] = pos
    drop = now - win.drop_t
    v = tunnel.speed(win.backdrop.energy, now - win.beat_t, drop) * tunnel.pace(A.lift, A.outro)
    st["phase"] = tunnel.advance(st.get("phase", 0.0), dpos, v * tunnel.burst(age))
    st["spin"] = tunnel.advance(st.get("spin", 0.0), dpos, tunnel.spin_rate(A.lift, A.chorus))
    return {"drop": drop, "spin": 0.0 if light else st["spin"] + tunnel.turn(drop),
            "kick": A.beat * (0.25 + 0.75 * A.lift), "neon": 1.0 if light else max(A.chorus, 0.8 * A.drop),
            "squeeze": tunnel.squeeze(drop), "flare": tunnel.flare(drop),
            "streaks": tunnel.hyper(drop, 16 if light else tunnel.STREAKS)}


def _tunnel(st, p, F, A, vx, vy, w, h, accent, light, cam):
    """Radios, anillos, luces de pared, motas, estallido y estelas del salto (capas cerca y delante)."""
    cx, cy = cam
    near = 1.1 * math.hypot(max(vx, w - vx), max(vy, h - vy)) * F["squeeze"]
    kick, neon, spin = F["kick"], F["neon"], F["spin"]
    dim = 1 - 0.6 * A.outro  # final: el túnel se apaga
    if not light:  # radios de las paredes: giran con el estribillo
        far = math.hypot(w, h)
        p.setPen(QPen(_c(color.mix(accent, WHITE, 0.2), (16 + 22 * neon + 20 * kick) * dim), 1.0))
        for j in range(32):
            ang = math.radians(spin) + j * math.tau / 32
            ca, sa = math.cos(ang), math.sin(ang)
            p.drawLine(QLineF(vx + cx + 0.03 * h * ca, vy + cy + 0.03 * h * sa, vx + far * ca, vy + far * sa))
        p.setPen(Qt.NoPen)
    k = RING / RING_R  # del radio del anillo al medio lado del pixmap
    n = tunnel.RINGS_LIGHT if light else tunnel.RINGS
    ch = A.chorus
    ring2 = st.get("ring2")
    for z, a, odd in tunnel.rings(st["phase"], n):
        r = tunnel.radius(z, near) * k
        ox, oy = vx + cx * (1 - z), vy + cy * (1 - z)
        a *= (0.8 + 0.2 * A.lift + 0.3 * kick) * dim
        two = ch * odd if ring2 is not None else 0.0  # estribillo: anillos alternos del segundo color
        for ring, f in ((st["ring"], neon * (1 - two)), (ring2, neon * two), (st.get("concrete"), 1 - neon)):
            if ring is not None and f > 0.01:
                p.setOpacity(min(1.0, a * f))
                _ring_at(p, ring, ox, oy, r, w, h)
    lamp = st.get("lamp")
    if lamp is not None:
        src = QRectF(0, 0, 64, 64)
        if not light:  # luces de servicio de las paredes, entre anillo y anillo
            for z, a, ang in tunnel.lights(st["phase"], n, spin):
                rr = tunnel.radius(z, near) * 0.96
                s = max(2.0, 0.07 * rr)
                t = math.radians(ang)
                p.setOpacity(min(1.0, a * (0.5 + 0.4 * A.lift + 0.4 * kick) * dim))
                p.drawPixmap(QRectF(vx + cx * (1 - z) + rr * math.cos(t) - s,
                                    vy + cy * (1 - z) + rr * math.sin(t) - s, 2 * s, 2 * s), lamp, src)
        for ang, fr, z, a in tunnel.motes(st["phase"], 8 if light else 26):  # motas: capa de delante (×1,3)
            rr = tunnel.radius(z, near) * fr
            s = 1.5 + 7 * z * z
            x = vx - 0.3 * cx * z + rr * math.cos(ang)
            y = vy - 0.3 * cy * z + rr * math.sin(ang)
            p.setOpacity(min(0.35, a * (0.25 + 0.3 * A.lift)) * dim)  # ≤ 0,35
            p.drawPixmap(QRectF(x - s, y - s, 2 * s, 2 * s), lamp, src)
        if F["flare"] > 0.01:  # estallido de luz en el punto de fuga
            s = (0.06 + 0.32 * F["flare"]) * h
            p.setOpacity(0.85 * F["flare"] * dim)
            p.drawPixmap(QRectF(vx + cx - s, vy + cy - s, 2 * s, 2 * s), st["dawn"], src)
        if A.outro > 0.01:  # final: el punto de fuga se abre en luz blanca suave
            s = (0.12 + 0.25 * A.outro) * h
            p.setOpacity(0.5 * A.outro)
            p.drawPixmap(QRectF(vx + cx - s, vy + cy - s, 2 * s, 2 * s), st["dawn"], src)
    p.setOpacity(1.0)
    if F["streaks"]:  # salto al hiperespacio: estelas radiales hacia el borde
        hot = color.mix(accent, WHITE, 0.7)
        for ang, r0, r1, a in F["streaks"]:
            ca, sa = math.cos(ang), math.sin(ang)
            ln = QLineF(vx + cx + ca * r0 * w, vy + cy + sa * r0 * w, vx + cx + ca * r1 * w, vy + cy + sa * r1 * w)
            if not light:
                p.setPen(QPen(_c(accent, 90 * a), 3 + 7 * r1, Qt.SolidLine, Qt.FlatCap))
                p.drawLine(ln)
            p.setPen(QPen(_c(hot, 235 * a), 1 + 2.4 * r1, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(ln)
        p.setPen(Qt.NoPen)


def _shield_pm(st, L, night):
    """Pantalla con borde suave del tamaño de la caja de la letra (+ BAND px), horneada una vez por tamaño."""
    x0, y0, x1, y1 = L["box"]
    bw, bh, f = x1 - x0, y1 - y0, 2.4 * tunnel.BAND  # el borde se difumina de +72 px a +12 px
    key = ("shield", round(bw), round(bh), night)
    pm = st.get(key)
    if pm is None:
        pm, q = _pixmap(bw + 2 * f, bh + 2 * f, 1)
        steps = 14
        q.setBrush(_c(night, 255 * (1 - tunnel.BAND_A ** (1 / steps))))
        for k in range(steps):  # rectángulos anidados de poca opacidad: borde suave sin blur, centro al 65 %
            d = (f - 0.4 * tunnel.BAND) * k / (steps - 1)
            q.drawRoundedRect(QRectF(d, d, bw + 2 * (f - d), bh + 2 * (f - d)), f - d + 8, f - d + 8)
        q.end()
        old = [k for k in st if isinstance(k, tuple) and k[0] == "shield"]
        if len(old) > 6:
            del st[old[0]]
        st[key] = pm
    return pm


def _shield(st, p, L, night, vx, vy, g, a):
    """Deja el túnel al 35 % detrás de la letra (los anillos ya no le quitan contraste)."""
    x0, y0, x1, y1 = L["box"]
    vistas.blit(p, _shield_pm(st, L, night), vx + ((x0 + x1) / 2 - vx) * g, vy + ((y0 + y1) / 2 - vy) * g, g, a)


def _bake_next(st, light, accent, second):
    """Capas secundarias, una por fotograma tras cambiar de tamaño o de color (sin tirón al abrir)."""
    todo = st.get("todo")
    if not todo:
        return
    what = todo.pop(0)
    if what == "concrete":
        st["concrete"] = _ring(accent, False, concrete=True)
    elif what == "lamp":
        st["lamp"], st["dawn"] = _glow(color.mix(accent, WHITE, 0.3)), _glow((255, 250, 240), 220)
    elif what == "ring2":
        st["ring2"] = _ring(second, light)


def _portal(p, s, accent, second, w, h, avail, light):
    """Modo sin letra: la carátula en un círculo con aro de neón en la boca del túnel; anillos según la música."""
    side = round(min(0.22 * h, 0.3 * avail))
    pm = s.cover(side)
    r = side / 2 * (1 + 0.025 * s.beat)
    c = QPointF(avail / 2, 0.24 * h)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(s.level)
    p.setBrush(Qt.NoBrush)
    n = 2 if light else 4
    for i, v in enumerate(s.levels(n)):  # anillos hacia fuera: cada uno, su banda
        rr = r * (1.25 + (1.0 / n) * i + 0.1 * v)
        p.setPen(QPen(_c(second if i % 2 else accent, 40 + 170 * v), (0.0015 + 0.006 * v) * h))
        p.drawEllipse(c, rr, rr)
    glass = QPainterPath()
    glass.addEllipse(c, r, r)
    p.save()
    p.setClipPath(glass)
    p.drawPixmap(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), pm, QRectF(pm.rect()))
    p.restore()
    for width, a in ((0.028, 45), (0.014, 110), (0.005, 255)):
        p.setPen(QPen(_c(accent, a), width * h))
        p.drawEllipse(c, r, r)
    p.setPen(QPen(_c(WHITE, 200), max(1.0, 0.0018 * h)))
    p.drawEllipse(c, r, r)
    p.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "tunnel")
    st["baked"] = 0
    light = win.quality.light
    pal = tuple(tuple(c) for c in (win.snap or {}).get("palette") or (win.rgb,))
    accent = tunnel.tone(tuple(win.rgb))
    if st.get("pal") != (pal, accent):
        st["pal"] = (pal, accent)
        st["second"] = tunnel.tone(color.duet(list(pal), tunnel.base(accent)))
    tones = (accent, st["second"])
    night = tunnel.base(accent)
    dpr = win.devicePixelRatioF()
    avail = w - win.reserved
    vx, vy = avail / 2, tunnel.VP_Y * h
    key = (w, h, accent, tones[1], win.reserved, light, dpr)
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["ring"] = _ring(accent, light)
        st["veil"] = _veil(0.5 * avail, 0.26 * h, dpr)
        st["bg"] = _far(w, h, avail, accent, tones[1], night, dpr, light)
        st["concrete"] = st["lamp"] = st["ring2"] = None
        st["todo"] = (["lamp", "ring2"] if light else ["concrete", "lamp", "ring2"])
    else:
        _bake_next(st, light, accent, tones[1])
    p.setOpacity(1.0)
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    if light:
        p.drawPixmap(0, 0, st["bg"])
        cam = (0.0, 0.0)
    else:
        dx, dy, zoom = arc.camera(pos, A.lift, A.beat, A.drop)
        vistas.blit(p, st["bg"], w / 2 + 0.25 * dx * w, h / 2 + 0.25 * dy * w, min(1.04, zoom), 1.0)
        cam = (0.6 * dx * w, 0.6 * dy * w)
    idx, times, ends = _filtered(win, st) if win.lines else ([], [], [])
    old, new, a_old, a_new = tunnel.lines_at(times, ends, pos)
    sf = arc.seek_fade(st, pos)
    if sf < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new = 0.0, a_new * sf
    Lo = _line(win, st, idx[old], ends[old], w, h, tones, dpr) if old >= 0 and a_old > 0.01 else None
    Ln = _line(win, st, idx[new], ends[new], w, h, tones, dpr) if new >= 0 and a_new > 0.001 else None
    g_old = tunnel.grow(a_old)
    F = _advance(win, st, now, pos, A, pos - times[new] if new >= 0 else 99.0, light)
    p.setRenderHint(QPainter.Antialiasing, False)  # rayas finas y rápidas: sin antialias se ven igual y cuestan menos
    _tunnel(st, p, F, A, vx, vy, w, h, accent, light, cam)
    s = vistas.solo(win, now)
    down = s.level * (0.64 - tunnel.TEXT_Y) * h if s else 0.0  # sin letra el título baja bajo el círculo
    if s:
        p.save()
        p.translate(0, down)
    for L, a, g in ((Lo, a_old, g_old), (Ln, a_new, 1.0)):  # los anillos, a 0,35 detrás de la letra
        if L is not None:
            _shield(st, p, L, night, vx, vy, g, a)
    if s:
        p.restore()
    f = tunnel.flash(F["drop"]) * (0.5 if light else 1.0)
    if f:
        p.setOpacity(f)
        p.fillRect(QRectF(0, 0, w, h), _c(WHITE))
    p.setOpacity(1.0)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    if vistas.status(win, p, color.legible(accent, night)):
        return
    if new < 0:
        return win._message(p, "♪", rgb=color.legible(accent, night))
    if s:
        _portal(p, s, accent, tones[1], w, h, avail, light)
        p.save()
        p.translate(0, down)
    back, front_old, front = [], [], []
    if Lo is not None:
        _words(win, st, now, pos, Lo, a_old, g_old, vx, vy, dpr, front_old, front_old, False)
    if Ln is not None:
        _words(win, st, now, pos, Ln, a_new, 1.0, vx, vy, dpr, back, front, True)
    tint = (Ln or Lo or {"tint": accent})["tint"]
    _blit_words(win, p, back, tint)  # las que aún viajan, por detrás del velo
    rows_h = (Ln or Lo)["rows"] * (Ln or Lo)["lh"] if (Ln or Lo) else 0.34 * h
    vistas.blit(p, st["veil"], avail / 2, tunnel.TEXT_Y * h, max(1.0, rows_h / (0.34 * h)),
                0.85 + 0.15 * A.lift)
    _blit_words(win, p, front_old, tint)
    _blit_words(win, p, front, tint)
    if new + 1 < len(idx) and pos > times[new + 1] - 1.0:
        Lx = _line(win, st, idx[new + 1], ends[new + 1], w, h, tones, dpr)
        _prebake(st, Lx, dpr)
        if st["baked"] < BAKES:
            _shield_pm(st, Lx, night)
    if s:
        p.restore()
    p.setOpacity(1.0)

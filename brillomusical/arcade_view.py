"""Arcade (pintura): todo se compone en una pantalla pequeña y se amplía sin suavizado.

Orden: cielo, luna, montañas y ciudad (horneado, paralaje 0,25-0,5) → nubes y estrellas → ecualizador → suelo
(paralaje 1) → drop «COMBO ×8» (detrás de la letra) → línea que se deshace → línea que cae en bloques →
personaje y moneda → marcador. La escena tiembla en el drop; la letra no.
"""
import math
import random

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QImage, QPainter

from . import arc, arcade, color, effects, kinetic, lyrics, vinyl, vistas

FMT = QImage.Format_ARGB32_Premultiplied
EXT = 6  # px de más bajo montañas, ciudad y suelo: la cámara puede bajarlos sin dejar huecos
OUTLINE_PTS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1), (0, 2), (1, 2))
GOLD = (255, 226, 110)
# personajito propio ("Chispa"): antena, visera y patas; k borde, b cuerpo, w ojo, p pupila, y chispa
HERO = ((
    ".......yy.......",
    "......yyyy......",
    ".......yy.......",
    ".......kk.......",
    "....kkkkkkkk....",
    "..kkbbbbbbbbkk..",
    ".kbllbbbbbbbbbk.",
    ".kblwwwbbwwwbbk.",
    "kbbwwppbbwwppbbk",
    "kbbwwppbbwwppbbk",
    "kbbbwwbbbbwwbbbk",
    "kbbbbbbbbbbbbbbk",
    "kbbbbkwwwwkbbbbk",
    ".kbbbbkkkkbbbbk.",
    "..kkbbbbbbbbkk..",
    "....kkkkkkkk....",
    "...kyyk..kyyk...",
    "..kyyyk..kyyyk..",
    "..kkkkk..kkkkk.."), (
    ".......yy.......",
    "......yyyy......",
    ".......yy.......",
    ".......kk.......",
    "....kkkkkkkk....",
    "k.kkbbbbbbbbkk.k",
    "bkbllbbbbbbbbbkb",
    ".bblwwppbbwwppb.",
    "kbbwwwppbbwwppbk",
    "kbbwwwwbbwwwwbbk",
    "kbbbbbbbbbbbbbbk",
    "kbbbbkkkkkkbbbbk",
    "kbbbbkwwwwkbbbbk",
    ".kbbbbkkkkbbbbk.",
    "..kkbbbbbbbbkk..",
    "....kkkkkkkk....",
    "....kyykkyyk....",
    "....kkkk.kkkk...",
    "................",))


def _image(w, h, fill=Qt.transparent):
    img = QImage(max(1, w), max(1, h), FMT)
    img.fill(QColor(fill) if not isinstance(fill, tuple) else QColor(*fill))
    return img


def _font(px, family="Verdana"):
    f = QFont(family)
    f.setPixelSize(max(5, round(px)))
    f.setBold(True)
    f.setStyleStrategy(QFont.NoAntialias)
    f.setHintingPreference(QFont.PreferFullHinting)
    return f


def _pad(px):
    """Margen vertical del pixmap de una palabra: las tildes de las mayúsculas no se cortan."""
    return max(6, math.ceil(0.22 * max(5, round(px))))


def _off(px, family="Verdana"):
    """Distancia del borde de arriba del pixmap a la línea base."""
    return _pad(px) + QFontMetrics(_font(px, family)).ascent()


def _text(st, text, px, rgb, edge, family="Verdana"):
    """Palabra en píxeles (sin antialias) con borde oscuro y sombra; en caché con tope."""
    cache = st.setdefault("texts", {})
    key = (text, round(px), rgb, edge, family)
    img = cache.get(key)
    if img is None:
        font = _font(px, family)
        fm = QFontMetrics(font)
        pad = _pad(px)
        img = _image(fm.horizontalAdvance(text) + 3, fm.height() + 2 * pad)
        q = QPainter(img)
        q.setFont(font)
        base = QPoint(1, pad + fm.ascent())
        q.setPen(QColor(*edge))
        for dx, dy in OUTLINE_PTS:
            q.drawText(base + QPoint(dx, dy), text)
        q.setPen(QColor(*rgb))
        q.drawText(base, text)
        q.end()
        if len(cache) > 120:  # la más antigua fuera (nunca clear entero: tirones al cambiar de línea)
            cache.pop(next(iter(cache)))
        cache[key] = img
    return img


def _sprite(rows, colors):
    img = _image(len(rows[0]), len(rows))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                img.setPixelColor(x, y, QColor(*colors[ch]))
    return img


def _sprites(pal):
    edge = pal["outline"]
    colors = {"k": edge, "b": pal["hero"], "w": (255, 255, 255), "p": edge, "y": (255, 232, 110),
              "l": color.mix(pal["hero"], (255, 255, 255), 0.55)}
    heroes = [_sprite(rows, colors) for rows in HERO]
    gold = {"k": (90, 50, 0), "g": (255, 206, 40), "l": (255, 246, 170)}
    coins = [_sprite(rows, gold) for rows in (
        ("..kkkk..", ".kggggk.", "kgllgggk", "kglkkggk", "kglkkggk", "kgggkggk", ".kggggk.", "..kkkk.."),
        ("...kk...", "..kggk..", "..klgk..", "..klgk..", "..klgk..", "..kggk..", "..kggk..", "...kk..."),
        ("...kk...", "...kk...", "...gk...", "...gk...", "...gk...", "...gk...", "...kk...", "...kk..."),
        ("...kk...", "..kggk..", "..kglk..", "..kglk..", "..kglk..", "..kggk..", "..kggk..", "...kk..."))]
    return heroes, coins


def _scene(bw, bh, avail, pal, light):
    """Capas de la pantalla pequeña: cielo con luna (fijo), montañas y ciudad (se desplazan, de ancho `period`
    y repetibles), suelo de ladrillos con la fila de arriba en el acento (se desplaza, repetible)."""
    rnd = random.Random(8)
    fy = round(arcade.FLOOR * bh)
    period = math.ceil(bw / 48) * 48  # múltiplo del ladrillo (16) y de las ventanas: se repite sin costura
    sky = pal["sky"]
    sky_img = _image(bw, bh, sky[-1])
    q = QPainter(sky_img)
    band = fy / len(sky)
    for i, rgb in enumerate(sky):
        y0, y1 = round(i * band), round((i + 1) * band)
        q.fillRect(0, y0, bw, y1 - y0, QColor(*rgb))
        if i:  # tramado en la unión de dos franjas
            for x in range(0, bw, 2):
                q.fillRect(x, y0 - 1, 1, 1, QColor(*rgb))
                q.fillRect(x + 1, y0 - 3, 1, 1, QColor(*rgb))
    for _ in range(40 if light else 110):
        x, y = rnd.randrange(bw), rnd.randrange(max(1, round(fy * 0.6)))
        q.fillRect(x, y, 1, 1, QColor(230, 235, 255, rnd.randint(60, 190)))
    mx, my, mr = round(0.31 * avail), round(0.12 * bh), round(0.048 * bh)  # luna de píxeles con halo tramado
    for k, a in ((3, 26), (2, 44)):
        rr = mr + k * 2
        for dy in range(-rr, rr + 1):
            half = int(math.sqrt(rr * rr - dy * dy) + 0.5)
            for x in range(mx - half + (dy % 2), mx + half, 2):
                q.fillRect(x, my + dy, 1, 1, QColor(*pal["moon"], a))
    for dy in range(-mr, mr + 1):
        half = int(math.sqrt(mr * mr - dy * dy) + 0.5)
        q.fillRect(mx - half, my + dy, 2 * half, 1, QColor(*pal["moon"]))
    for dx, dy, r in ((0.2, -0.3, 0.25), (-0.4, 0.2, 0.2), (0.3, 0.4, 0.15)):
        side = max(2, round(2 * r * mr))
        q.fillRect(round(mx + dx * mr - side / 2), round(my + dy * mr - side / 2), side, side,
                   QColor(*color.mix(pal["moon"], sky[2], 0.3)))
    q.end()
    hills = _image(period, fy + EXT)
    q = QPainter(hills)
    step = 3
    for x in range(0, period, step):  # montañas escalonadas (4 picos por vuelta: se repiten sin costura)
        tri = abs((x / period * 4 + 0.35) % 1 - 0.5) * 2
        bump = 0.5 + 0.5 * math.sin(2 * math.pi * x / period * 11)
        top = fy - round(bh * (0.10 + 0.17 * (1 - tri) + 0.05 * bump) / step) * step
        q.fillRect(x, top, step, fy + EXT - top, QColor(*pal["far"]))
        if tri < 0.34:
            q.fillRect(x, top, step, step + round(6 * (0.34 - tri) / 0.34 * 2), QColor(*pal["snow"]))
        elif (x // step) % 3 == 0:  # ladera en sombra (tramado)
            q.fillRect(x, top + step, 1, fy - top - step, QColor(*color.mix(pal["far"], pal["city"], 0.45)))
    q.end()
    city = _image(period, fy + EXT)
    q = QPainter(city)
    x = 0
    while x < period:  # ciudad de torres propias
        ww = min(rnd.randint(12, 26), period - x)
        hh = round(bh * rnd.uniform(0.05, 0.17))
        top = fy - hh
        q.fillRect(x, top, ww - 1, hh + EXT, QColor(*pal["city"]))
        q.fillRect(x, top, 1, hh, QColor(*color.mix(pal["city"], pal["far"], 0.6)))  # filo de luz de luna
        if rnd.random() < 0.4:  # remate: antena o caseta
            q.fillRect(x + ww // 2, top - 6, 1, 6, QColor(*pal["city"]))
            q.fillRect(x + ww // 2, top - 7, 1, 1, QColor(255, 80, 90))
        elif ww > 8:
            q.fillRect(x + 3, top - 3, ww - 8, 3, QColor(*pal["city"]))
        for wx in range(x + 2, x + ww - 4, 4):
            for wy in range(top + 3, fy - 3, 5):
                if rnd.random() < 0.28:
                    lit = color.mix(pal["window"], pal["city"], rnd.choice((0.15, 0.45, 0.65)))
                    q.fillRect(wx, wy, 2, 2, QColor(*lit))
        x += ww
    q.end()

    floor = _image(period, bh - fy + EXT, pal["mortar"])
    q = QPainter(floor)
    bkw, bkh = 16, 8
    for r in range((bh - fy + EXT) // bkh + 1):
        for x in range(-(r % 2) * bkw // 2, period, bkw):
            y = r * bkh + 2
            dim = min(0.75, 0.13 * r)  # los ladrillos se apagan hacia abajo (ahí van los controles)
            base = pal["brick_top"] if r == 0 else color.mix(pal["brick"], pal["mortar"], dim)
            hi = color.mix(base, (255, 255, 255), 0.35) if r == 0 else color.mix(pal["brick_hi"], pal["mortar"], dim)
            q.fillRect(x, y, bkw - 1, bkh - 1, QColor(*base))
            q.fillRect(x, y, bkw - 1, 1, QColor(*hi))
            q.fillRect(x, y, 1, bkh - 1, QColor(*hi))
            if rnd.random() < 0.2:
                q.fillRect(x + rnd.randint(3, 11), y + 3, 2, 2, QColor(*pal["mortar"]))
    q.fillRect(0, 0, period, 1, QColor(*color.mix(pal["brick_top"], (255, 255, 255), 0.6)))
    q.end()
    if light:  # Ligera: cielo, montañas y ciudad quietos en una sola imagen
        q = QPainter(sky_img)
        q.drawImage(0, 0, hills)
        q.drawImage(0, 0, city)
        q.end()
    return sky_img, hills, city, floor


def _wrap(q, img, off, y=0):
    """Capa repetible desplazada `off` px hacia la izquierda."""
    x = -(int(off) % img.width())
    q.drawImage(x, y, img)
    q.drawImage(x + img.width(), y, img)


def _overlays(st, bw, bh, pal):
    """Atardecer, aurora, bloque «?» del estribillo y cartel «COMBO ×8» (hornear antes del drop)."""
    fy = round(arcade.FLOOR * bh)
    out = {}
    img = _image(bw, fy)  # atardecer: franjas cálidas abajo
    q = QPainter(img)
    for k, (rgb, a) in enumerate((((255, 120, 60), 34), ((255, 150, 80), 58), ((255, 190, 110), 86))):
        y0 = round(fy * (0.55 + 0.15 * k))
        q.fillRect(0, y0, bw, fy - y0, QColor(*rgb, a))
    q.end()
    out["dusk"] = img
    img = _image(bw, fy)  # aurora: cortinas de píxeles verdes y violetas
    q = QPainter(img)
    for x in range(0, bw, 2):
        u = x / bw
        top = round(fy * (0.12 + 0.08 * math.sin(u * 9.0)))
        length = round(fy * (0.18 + 0.1 * math.sin(u * 5.0 + 1.0) ** 2))
        rgb = (110, 255, 180) if math.sin(u * 3.0) > -0.3 else (200, 130, 255)
        for k, a in enumerate((110, 65, 30)):  # columnas de 1 px: cortina que brilla, no mancha
            q.fillRect(x, top + k * length // 3, 1, length // 3, QColor(*rgb, a))
    q.end()
    out["aurora"] = img
    out["block"] = _sprite(("kkkkkkkkkk", "kyyyyyyyyk", "kyykkkkyyk", "kyyyyykyyk", "kyyykkkyyk", "kyyykyyyyk",
                            "kyyyyyyyyk", "kyyykyyyyk", "kyyyyyyyyk", "kkkkkkkkkk"),
                           {"k": (90, 50, 0), "y": (255, 206, 40)})
    px, edge = max(9, 0.07 * bh), pal["outline"]
    a_img, b_img = _text(st, "COMBO", px, GOLD, edge), _text(st, "×8", px * 1.35, pal["hi"], edge)
    oa, ob = _off(px), _off(px * 1.35)
    top = max(oa, ob)
    img = _image(a_img.width() + 3 + b_img.width(), top + max(a_img.height() - oa, b_img.height() - ob))
    q = QPainter(img)
    q.drawImage(0, top - oa, a_img)
    q.drawImage(a_img.width() + 3, top - ob, b_img)
    q.end()
    out["combo"] = img
    return out


def _clouds(q, bw, bh, pal, pos, chorus, cx):
    """Nubes de píxeles en paralaje: una en la estrofa; en el estribillo entran las demás."""
    rgb = color.mix(pal["sky"][4], (255, 255, 255), 0.16)
    for k, (y, speed, size) in enumerate(((0.16, 5.0, 1.0), (0.27, 3.0, 0.7), (0.57, 7.0, 0.8), (0.40, 4.0, 1.2))):
        a = 1.0 if k == 0 else effects.clamp(chorus * 3 - (k - 1))
        if a <= 0.02:
            continue
        c = QColor(*rgb, round(255 * a))
        cw = round(44 * size)
        x = int((k * 0.37 * bw + pos * speed + (0.3 + 0.1 * k) * cx) % (bw + cw)) - cw
        cy, u = round(y * bh), round(5 * size)
        q.fillRect(x, cy, cw, u, c)
        q.fillRect(x + u, cy - u, cw // 2, u, c)
        q.fillRect(x + cw // 2, cy - u // 2 - 1, cw // 3, u // 2 + 1, c)
        q.fillRect(x + u * 2, cy + u, cw - u * 3, 2, c)


def _equalizer(q, avail, bh, fy, pal, pos, beat, chorus, light):
    """Columnas de bloques sobre el suelo: su altura es el canal fuerte del golpe; el doble en el estribillo."""
    cw, gap = (11, 3) if light else (8, 2)
    bk = 4
    n = max(1, avail // (cw + gap))
    x0 = (avail - n * (cw + gap) + gap) // 2
    colors = [QColor(*c) for c in pal["eq"]]
    amp = arcade.eq_amp(chorus) * bh / bk
    for i in range(n):
        v = effects.noise(i * 0.63 + pos * 2.4)
        side = 0.55 + 0.45 * abs(i / max(1, n - 1) - 0.5) * 2  # más altas a los lados: no tapan el centro
        level = 1 + round((0.45 + 0.55 * beat) * v * side * amp)
        x = x0 + i * (cw + gap)
        for k in range(level):
            q.fillRect(x, fy - (k + 1) * bk, cw, bk - 1, colors[min(2, k // 3)])
        q.fillRect(x, fy - (level + 2) * bk + 2, cw, 1, colors[3])  # tope flotante


def _world(win, st, q, now, pos, bw, bh, avail, pal, layers, extra, a, light, beat):
    """Fondo: cielo, hora del día por estrofa, nivel bonus del estribillo, paisaje en paralaje y suelo."""
    sky, hills, city, floor = layers
    fy = round(arcade.FLOOR * bh)
    q.drawImage(0, 0, sky)
    if light:
        _equalizer(q, avail, bh, fy, pal, pos, beat, a.chorus, light)
        q.drawImage(0, fy, floor)
    else:
        ph = arcade.phase(a.stanza)
        for name, k in (("dusk", 1), ("aurora", 2)):  # la hora cambia con la estrofa (fundido de 2 s)
            v = arc.ramp(st, name, 1.0 if ph == k else 0.0, now)
            if v > 0.01:
                q.setOpacity(v * (1 - a.outro))
                q.drawImage(0, 0, extra[name])
        q.setOpacity(1.0)
        dx, dy, _ = arc.camera(pos, a.lift, 0.0, a.drop)  # el golpe va al ecualizador, no a la cámara
        m = max(bw, bh)
        cx, cy = dx * m, dy * m
        _clouds(q, bw, bh, pal, pos, a.chorus, cx)
        for k in range(14):  # estrellas que parpadean
            if int(pos * 2 + k * 0.7) % 3 == 0:
                x, y = (k * 97 + 31) % bw, (k * 53 + 11) % max(1, bh // 2)
                q.fillRect(x - 1, y, 3, 1, QColor(255, 255, 255, 190))
                q.fillRect(x, y - 1, 1, 3, QColor(255, 255, 255, 190))
        if a.chorus > 0.3:  # nivel bonus: bloques «?»
            blk = extra["block"]
            q.setOpacity(min(1.0, (a.chorus - 0.3) / 0.4))
            for k, (u, v) in enumerate(((0.12, 0.30), (0.48, 0.17), (0.86, 0.27))):
                q.drawImage(round(u * avail + 0.4 * cx) - 5, round(v * bh) + round(2 * math.sin(pos * 3 + k)), blk)
            q.setOpacity(1.0)
        off = arcade.advance(st, pos, arcade.speed(a.lift, a.outro))  # el paisaje avanza
        _wrap(q, hills, 0.25 * off + 0.3 * cx, round(0.3 * cy))
        _wrap(q, city, 0.5 * off + 0.5 * cx, round(0.5 * cy))
        fyc = fy + round(cy)
        _equalizer(q, avail, bh, fyc, pal, pos, beat, a.chorus, light)
        _wrap(q, floor, off + cx, fyc)
    if a.outro > 0.01:  # GAME OVER suave: la escena se desatura y se oscurece (la letra va encima)
        q.fillRect(0, 0, bw, bh, QColor(28, 26, 34, round(130 * a.outro)))


def _drop_fx(q, st, age, strength, bw, bh, avail, pal, coins, extra, bottom, light):
    """«COMBO ×8» detrás de la letra: recogida, fogonazo, estallido de bloques, lluvia de monedas y cartel."""
    if not 0 <= age < arcade.DROP:
        return
    fy = round(arcade.FLOOR * bh)
    if age < arcade.HITSTOP:  # recogida: la escena se congela y baja un 15 % de luz
        q.fillRect(0, 0, bw, bh, QColor(0, 0, 0, 38))
    elif age < arcade.HITSTOP + arcade.FLASH:  # impacto: fogonazo ≤ 0,18 de ≤ 2 fotogramas
        q.fillRect(0, 0, bw, bh, QColor(255, 255, 255, 40))
    hx, hy = st.get("dp_hero") or (avail // 2, round(0.3 * bh))
    hy -= 10  # del centro del personaje
    cols = [QColor(*pal["eq"][1]), QColor(*pal["eq"][2]), QColor(*pal["comp"]), QColor(255, 206, 40)]
    hi, edge = QColor(255, 255, 255), QColor(*pal["outline"])
    for k in range(round((arcade.BURST_LIGHT if light else arcade.BURST) * strength)):
        b = arcade.burst(k, age)
        if b is None or (b[2] > 0.7 and int(b[2] * 20) % 2):  # los últimos fotogramas parpadean
            continue
        x, y = round(hx + b[0]) - 3, round(hy + b[1]) - 3
        q.fillRect(x, y, 6, 6, edge)
        q.fillRect(x, y, 5, 5, cols[k % 4])
        q.fillRect(x, y, 5, 1, hi)
    for k in range(round((arcade.RAIN_LIGHT if light else arcade.RAIN) * strength)):
        r = arcade.rain(k, age, fy)
        if r and r[3] > 0.02:
            q.setOpacity(r[3])
            q.drawImage(round(r[0] * avail) - 4, r[1] - 8, coins[r[2]])
    q.setOpacity(1.0)
    c = arcade.combo(age)
    if c:
        slide, s = c
        img = extra["combo"]
        sw, sh = round(img.width() * s), round(img.height() * s)
        yc = (bottom + fy) // 2 if bottom else round(0.68 * bh)
        xc = avail / 2 + (1 - slide) * (avail / 2 + sw / 2 + 4)
        q.drawImage(QRect(round(xc - sw / 2), yc - sh // 2, sw, sh), img)


# --- letra ---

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


def _line(win, st, idx, end, bw, bh, avail, pal):
    """Composición de la línea idx, una vez: imágenes (pendiente, suena, cantada), sitios y tiempos."""
    cache = st.setdefault("lines", {})
    key = (idx, bw, bh, avail)
    out = cache.get(key)
    if out is not None:
        return out
    if len(cache) > 6:
        cache.pop(next(iter(cache)))
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    v2 = bool(model) and model["agent"] == "v2"
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    times = lyrics.word_times(win.lines, idx)[:len(words)]
    limit = 0.90 * avail
    px = arcade.SIZE * bh
    while True:  # 1 o 2 filas sin palabra huérfana; si no caben, letra un 8 % más pequeña
        sizes = [px * (0.75 if b else 1.0) for b in bgs]
        widths = [QFontMetrics(_font(s)).horizontalAdvance(x) for x, s in zip(words, sizes)]
        space = max(3, round(0.34 * px))
        rows = vinyl.split_rows(widths, space, limit)
        if rows is not None or px <= arcade.SIZE_MIN * bh:
            break
        px = max(arcade.SIZE_MIN * bh, px * 0.92)
    ghost, sung = (pal["v2_ghost"], pal["v2_sung"]) if v2 else (pal["ghost"], pal["sung"])
    edge = pal["outline"]
    imgs, offs = [], []
    for i, word in enumerate(words):
        s = sizes[i]
        if widths[i] > limit:  # palabra enorme: se encoge hasta caber
            s = s * limit / widths[i]
        trio = [_text(st, word, s, rgb, edge) for rgb in (ghost, pal["hi"], sung)]
        off = _off(s)
        if trio[0].width() > limit + 3:
            f = int(limit) / trio[0].width()
            trio = [t.scaledToWidth(int(limit)) for t in trio]
            off = round(off * f)
        widths[i] = trio[0].width() - 3
        imgs.append(trio)
        offs.append(off)
    rows = rows or kinetic.wrap(widths, space, limit)
    fm = QFontMetrics(_font(px))
    lh = round(arcade.LEADING * px)
    total = fm.ascent() + fm.descent() + (len(rows) - 1) * lh
    top = max(round(arcade.TOP_MIN * bh), round(0.46 * bh - total / 2))
    boxes = [None] * len(words)  # (x, y, ancho, alto) en la pantalla pequeña
    for r, row in enumerate(rows):
        x = round((avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2)
        base = top + fm.ascent() + r * lh
        for i in row:
            img = imgs[i][0]
            boxes[i] = (x - 1, base - offs[i], img.width(), img.height())
            x += widths[i] + space
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = cache[key] = {"imgs": imgs, "boxes": boxes, "times": times, "ends": ends, "start": start,
                        "fast": end - start < 1.2, "ground": top, "bottom": top + total}
    return out


def _state(L, i, pos):
    """0 pendiente, 1 suena, 2 cantada."""
    if i >= len(L["times"]) or pos < L["times"][i]:
        return 0
    return 1 if pos < L["ends"][i] else 2


def _falling(q, L, pos, age, alpha, light):
    """Línea que entra: cada palabra cae en columnas de 4 px con escalonado que se acorta (ola)."""
    q.setOpacity(alpha)
    n = len(L["boxes"])
    building = age < arcade.built(L["fast"])
    for i, (x, y, ww, hh) in enumerate(L["boxes"]):
        state = _state(L, i, pos)
        img = L["imgs"][i][state]
        if i < len(L["times"]):
            y += arcade.lift(pos - L["times"][i], L["ends"][i] - L["times"][i])
        if not building:
            q.drawImage(x, y, img)
            continue
        delay = effects.stagger(i, n, arcade.SPREAD)
        cw = ww if light else 4  # Ligera: cae la palabra entera
        for cx in range(0, ww, cw):
            dy = arcade.fall(age, delay + arcade.COL * cx / max(1, ww), L["fast"])
            if dy is not None:
                q.drawImage(QPoint(x + cx, y + dy), img, QRect(cx, 0, cw, hh))
    q.setOpacity(1.0)


def _checker(level):
    """Trama 4x4 de bloques de 2 px: lo que se borra de la línea vieja en cada nivel."""
    img = _image(4, 4)
    q = QPainter(img)
    for bx, by in ((0, 0), (1, 1), (1, 0))[:level]:
        q.fillRect(2 * bx, 2 * by, 2, 2, QColor(0, 0, 0))
    q.end()
    return img


def _dissolved(st, L, level, bw):
    """La línea en estado «cantada», comida en damero; se hornea una vez por nivel (antes de que se vaya)."""
    cached = L.get(("d", level))
    if cached is None:
        boxes = L["boxes"]
        y0 = min(b[1] for b in boxes)
        img = _image(bw, max(b[1] + b[3] for b in boxes) - y0)
        qq = QPainter(img)
        for i, (x, y, _, _) in enumerate(boxes):
            qq.drawImage(x, y - y0, L["imgs"][i][2])
        qq.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        qq.fillRect(img.rect(), QBrush(st.setdefault(("checker", level), _checker(level))))
        qq.end()
        cached = L[("d", level)] = (img, y0)
    return cached


def _spot(L, i):
    """Dónde se planta el personaje: encima de la primera fila, en el centro de la palabra i (nunca sobre letras)."""
    x, _, ww, _ = L["boxes"][i]
    return x + ww // 2, L["ground"] - 2


def _hero(q, L, prev, pos, heroes, coins):
    a, b, u = arcade.hero(L["times"], pos)
    b = min(b, len(L["boxes"]) - 1)
    bx, by = _spot(L, b)
    if a >= 0:
        ax, ay = _spot(L, min(a, len(L["boxes"]) - 1))
    elif prev and prev["boxes"]:
        ax, ay = _spot(prev, len(prev["boxes"]) - 1)
    else:
        ax, ay = bx - 24, by
    jumping = a != b and 0 < u < 1
    img = heroes[1 if jumping else 0]
    x = round(ax + (bx - ax) * u)
    y = round(ay + (by - ay) * u - (arcade.HOP_H * arcade.arc_h(u) if jumping else 0))
    if not jumping and int(pos * 3) % 2:  # respira
        y += 1
    q.drawImage(x - img.width() // 2, y - img.height(), img)
    c = arcade.coin(pos - L["times"][b]) if not jumping and b < len(L["times"]) else None
    if c:  # moneda que sale de la cabeza al aterrizar
        q.drawImage(x - 4, y - img.height() - c[0] - 6, coins[c[1]])
    return x, y


def _hud(win, st, q, now, pos, bh, avail, pal, coins, outro):
    """Marcador arriba a la derecha (arriba a la izquierda van carátula y título); GAME OVER en el final."""
    if st.get("starts_n") != len(win.lines):
        st["starts_n"] = len(win.lines)
        st["starts"] = sorted(t for i in range(len(win.lines)) for t in lyrics.word_times(win.lines, i))
    if 0 <= now - win.drop_t < arcade.BONUS_LIFE and st.get("drop_t") != win.drop_t:
        st["drop_t"], st["drops"] = win.drop_t, st.get("drops", 0) + 1
    points, n = arcade.score(st["starts"], pos, st.get("drops", 0))
    px = max(9, round(0.045 * bh))
    edge = pal["outline"]
    right, top = avail - 8, 6
    label_px = px * 0.8
    label = _text(st, "GAME OVER" if outro > 0.5 else "PUNTOS", label_px, pal["hi"], edge)
    b1 = top + QFontMetrics(_font(label_px)).ascent()
    q.drawImage(right - label.width(), b1 - _off(label_px), label)
    b2 = b1 + round(px * 1.3)
    dpx = px * 1.2
    digits = [_text(st, d, dpx, (255, 255, 255), edge, "Consolas") for d in f"{points:06d}"]
    x = right - sum(d.width() - 2 for d in digits)
    left = x
    od = _off(dpx, "Consolas")
    for d in digits:
        q.drawImage(x, b2 - od, d)
        x += d.width() - 2
    count = _text(st, f"×{n}", px, GOLD, edge)
    cx = left - count.width() - 8
    q.drawImage(cx, b2 - _off(px), count)
    q.drawImage(cx - 10, b2 - 8, coins[0])


def _lyrics(win, st, q, pos, bw, bh, avail, pal, heroes, coins, light):
    """Línea vieja que se deshace y línea nueva que cae (cruce común de arc), personaje y precalentado.

    Devuelve (línea actual o None, pies del personaje o None)."""
    idx, times, ends = _filtered(win, st)
    old, new = arc.pair(times, ends, pos)
    fade = arc.seek_fade(st, pos)
    if new < 0:
        return None, None
    L = _line(win, st, idx[new], ends[new], bw, bh, avail, pal)
    prev = _line(win, st, idx[old], ends[old], bw, bh, avail, pal) if old >= 0 else None
    if prev is not None:
        a_old, a_new = arc.crossfade(pos, ends[old], times[new])
        t_show = arcade.show_at(ends[old], times[new])
    else:
        a_old, a_new, t_show = 0.0, 1.0, times[new]
    if fade < 1:  # salto: sin línea vieja y la actual con un fundido corto
        a_old, a_new, prev = 0.0, a_new * fade, None
    if new == len(times) - 1:  # última línea: se queda y se funde
        a_new *= 1 - effects.smooth((pos - ends[new] - 1.0) / 1.8)
    level = arcade.dissolve(a_old)
    if prev is not None and level:  # se deshace en píxeles y se hunde un poco
        img, y0 = _dissolved(st, prev, level, bw)
        q.setOpacity(a_old)
        q.drawImage(0, y0 + round((1 - a_old) * 6), img)
        q.setOpacity(1.0)
    at = None
    if a_new > 0.01:
        _falling(q, L, pos, pos - t_show, a_new, light)
        at = _hero(q, L, prev, pos, heroes, coins)
    elif prev is not None and a_old > 0.01:
        at = _hero(q, L, prev, pos, heroes, coins)
    if pos > t_show + 0.4:  # precalentado, uno por fotograma: damero de la actual y la línea siguiente
        miss = next((lv for lv in (1, 2, 3) if ("d", lv) not in L), None)
        if miss:
            _dissolved(st, L, miss, bw)
        elif new + 1 < len(times) and pos > times[new + 1] - 1.0:
            _line(win, st, idx[new + 1], ends[new + 1], bw, bh, avail, pal)
    return (L if a_new > 0.01 else None), at


def _solo(q, s, bw, bh, avail, pal, light):
    """Sin letra: carátula pixelada en un marco de «select» con ecualizador de bloques a los lados.

    Se pinta en el búfer de píxeles gordos.
    """
    side = min(round(0.28 * bh), round(0.30 * avail))
    pm = s.cover(96)  # lado fijo: al reducirla y ampliar el búfer queda pixelada
    k = side + 2 * round(0.012 * side * s.beat * 2)
    x, y = avail // 2 - k // 2, round(0.26 * bh) - k // 2
    q.save()
    q.setOpacity(s.level)
    q.fillRect(x - 4, y - 4, k + 8, k + 8, QColor(*pal["outline"]))
    q.drawPixmap(QRectF(x, y, k, k), pm, QRectF(pm.rect()))
    hi = QColor(*pal["hi"])
    arm, t = max(5, side // 5), 2
    off = 7 if int(s.pos * 2) % 2 else 6  # las esquinas del cursor parpadean
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        ex = x - off if sx < 0 else x + k + off
        ey = y - off if sy < 0 else y + k + off
        q.fillRect(QRect(ex, ey, -sx * arm, -sy * t).normalized(), hi)
        q.fillRect(QRect(ex, ey, -sx * t, -sy * arm).normalized(), hi)
    n = 3 if light else 6
    bar = max(3, side // 9)
    step = bar + 2
    lv = s.levels(n)
    rows = side // 5
    sung = QColor(*pal["sung"])
    for i, v in enumerate(lv):  # graves junto a la carátula
        for right in (False, True):
            bx = x + k + 14 + i * step if right else x - 14 - bar - i * step
            top = max(1, round(v * rows))
            for j in range(top):
                q.fillRect(bx, y + k - 5 * j - 4, bar, 4, hi if j == top - 1 else sung)
    q.restore()


def paint(win, p, now, w, h):
    st = vistas.state(win, "arcade")
    light = win.quality.light
    scale = max(2, round(h / (180 if light else 240)))  # tamaño del píxel gordo
    bw, bh = math.ceil(w / scale), math.ceil(h / scale)
    avail = max(40, round((w - win.reserved) / scale))
    key = (bw, bh, avail, tuple(win.rgb), light, win.devicePixelRatioF())
    if st.get("key") != key:  # canción, tamaño o calidad nuevos: todo se rehace
        st.clear()
        st["key"] = key
        st["buf"] = _image(bw, bh)
    look = st.get("look")
    if look is None:
        pal = arcade.palette(tuple(win.rgb))
        look = st["look"] = (pal, _scene(bw, bh, avail, pal, light), _overlays(st, bw, bh, pal), _sprites(pal))
    pal, layers, extra, (heroes, coins) = look
    pos = win.position()
    a = arc.read(win, st, now, pos)
    age = now - win.drop_t
    if st.get("dp_t") != win.drop_t:  # instante del drop: la escena se congela ahí y el estallido sale del personaje
        st["dp_t"], st["dp_pos"], st["dp_hero"] = win.drop_t, pos, st.get("hero_at")
    freeze = 0 <= age < arcade.HITSTOP
    strength = (st.get("arc_drop") or (0, 1.0))[1]
    beat = 0.0 if freeze else effects.env(now - win.beat_t, 0.04, 0.22) * (0.7 + 0.5 * a.lift)
    shake = arcade.shake(age)
    buf = st["buf"]
    q = QPainter(buf)
    if shake:  # temblor de la escena (la letra no): el borde que queda al aire, del color del cielo
        q.fillRect(0, 0, bw, bh, QColor(*pal["sky"][0]))
        q.translate(0, shake)
    _world(win, st, q, now, st["dp_pos"] if freeze else pos, bw, bh, avail, pal, layers, extra, a, light, beat)
    q.resetTransform()

    if 0 <= age < arcade.DROP:  # el drop va detrás de la letra (sitio del cartel: la letra del fotograma anterior)
        _drop_fx(q, st, age, strength, bw, bh, avail, pal, coins, extra, st.get("bottom"), light)
    playing = bool(win.snap) and not win.snap["ad"] and bool(win.lines) and not win.in_gap()
    L = at = None
    s = vistas.solo(win, now)
    dy = 0
    if s:  # carátula arriba; letra y personaje bajan
        _solo(q, s, bw, bh, avail, pal, light)
        dy = round(0.11 * bh * s.level)
    if playing:
        q.translate(0, dy)
        L, at = _lyrics(win, st, q, pos, bw, bh, avail, pal, heroes, coins, light)
        q.translate(0, -dy)
        at = (at[0], at[1] + dy) if at else None
    st["bottom"] = L["bottom"] + dy if L else None
    waiting = at is None
    if waiting:  # sin letra: el personaje espera en el suelo
        img = heroes[int(pos * 2) % 2]
        at = (avail // 2, round(arcade.FLOOR * bh) + 1)
        q.drawImage(at[0] - img.width() // 2, at[1] - img.height(), img)
    st["hero_at"] = at
    if playing:
        _hud(win, st, q, now, pos, bh, avail, pal, coins, a.outro)
    q.end()

    p.setRenderHint(QPainter.SmoothPixmapTransform, False)
    p.drawImage(QRectF(0, 0, bw * scale, bh * scale), buf)
    message = color.legible(pal["hi"], pal["sky"][3])
    if not vistas.status(win, p, message) and waiting:
        win._message(p, "♪", rgb=message)
    p.setOpacity(1.0)

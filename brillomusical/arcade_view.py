"""Arcade (pintura): todo se compone en una pantalla pequeña y se amplía sin suavizado.

Orden: cielo, luna, montañas y ciudad (horneado) → nubes y estrellas → ecualizador → suelo (horneado) →
línea que se deshace → línea que cae en bloques → monedas → personaje → marcador.
"""
import math
import random

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QImage, QPainter

from . import arcade, color, effects, kinetic, lyrics, vistas

FMT = QImage.Format_ARGB32_Premultiplied
OUTLINE_PTS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1), (0, 2), (1, 2))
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


def _text(st, text, px, rgb, edge, family="Verdana"):
    """Palabra en píxeles (sin antialias) con borde oscuro y sombra; en caché con tope."""
    cache = st.setdefault("texts", {})
    key = (text, round(px), rgb, edge, family)
    img = cache.get(key)
    if img is None:
        font = _font(px, family)
        fm = QFontMetrics(font)
        img = _image(fm.horizontalAdvance(text) + 3, fm.height() + 4)
        q = QPainter(img)
        q.setFont(font)
        base = QPoint(1, 1 + fm.ascent())
        q.setPen(QColor(*edge))
        for dx, dy in OUTLINE_PTS:
            q.drawText(base + QPoint(dx, dy), text)
        q.setPen(QColor(*rgb))
        q.drawText(base, text)
        q.end()
        if len(cache) > 120:
            cache.clear()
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
    """(cielo con montañas y ciudad, suelo de ladrillos) horneados en la pantalla pequeña."""
    rnd = random.Random(8)
    fy = round(arcade.FLOOR * bh)
    bg = _image(bw, bh, pal["sky"][0])
    q = QPainter(bg)
    sky = pal["sky"]
    band = fy / len(sky)
    for i, rgb in enumerate(sky):
        y0, y1 = round(i * band), round((i + 1) * band)
        q.fillRect(0, y0, bw, y1 - y0, QColor(*rgb))
        if i:  # tramado en la unión de dos franjas
            for x in range(0, bw, 2):
                q.fillRect(x, y0 - 1, 1, 1, QColor(*rgb))
                q.fillRect(x + 1, y0 - 3, 1, 1, QColor(*rgb))
    for _ in range(40 if light else 90):
        x, y = rnd.randrange(bw), rnd.randrange(max(1, round(fy * 0.6)))
        q.fillRect(x, y, 1, 1, QColor(230, 235, 255, rnd.randint(60, 190)))
    mx, my, mr = round(0.31 * avail), round(0.12 * bh), round(0.048 * bh)  # luna de píxeles
    for dy in range(-mr, mr + 1):
        half = int(math.sqrt(mr * mr - dy * dy) + 0.5)
        q.fillRect(mx - half, my + dy, 2 * half, 1, QColor(*pal["moon"]))
    for dx, dy, r in ((0.2, -0.3, 0.25), (-0.4, 0.2, 0.2), (0.3, 0.4, 0.15)):
        side = max(2, round(2 * r * mr))
        q.fillRect(round(mx + dx * mr - side / 2), round(my + dy * mr - side / 2), side, side,
                   QColor(*color.mix(pal["moon"], sky[2], 0.3)))
    step = 3
    for x in range(0, bw, step):  # montañas escalonadas
        tri = abs((x / bw * 3.3 + 0.35) % 1 - 0.5) * 2
        top = fy - round(bh * (0.10 + 0.17 * (1 - tri) + 0.05 * effects.noise(x * 0.045)) / step) * step
        q.fillRect(x, top, step, fy - top, QColor(*pal["far"]))
        if tri < 0.34:
            q.fillRect(x, top, step, step + round(6 * (0.34 - tri) / 0.34 * 2), QColor(*pal["snow"]))
    x = 0
    while x < bw:  # ciudad de torres propias
        ww = rnd.randint(12, 26)
        hh = round(bh * rnd.uniform(0.05, 0.17))
        top = fy - hh
        q.fillRect(x, top, ww - 1, hh, QColor(*pal["city"]))
        if rnd.random() < 0.4:  # remate: antena o caseta
            q.fillRect(x + ww // 2, top - 6, 1, 6, QColor(*pal["city"]))
            q.fillRect(x + ww // 2, top - 7, 1, 1, QColor(255, 80, 90))
        else:
            q.fillRect(x + 3, top - 3, ww - 8, 3, QColor(*pal["city"]))
        for wx in range(x + 2, x + ww - 4, 4):
            for wy in range(top + 3, fy - 3, 5):
                if rnd.random() < 0.28:
                    lit = color.mix(pal["window"], pal["city"], rnd.choice((0.15, 0.45, 0.65)))
                    q.fillRect(wx, wy, 2, 2, QColor(*lit))
        x += ww
    q.end()

    floor = _image(bw, bh - fy, pal["mortar"])
    q = QPainter(floor)
    bkw, bkh = 16, 8
    for r in range((bh - fy) // bkh + 1):
        for x in range(-(r % 2) * bkw // 2, bw, bkw):
            y = r * bkh + 3
            dim = min(0.75, 0.13 * r)  # los ladrillos se apagan hacia abajo (ahí van los controles)
            q.fillRect(x, y, bkw - 1, bkh - 1, QColor(*color.mix(pal["brick"], pal["mortar"], dim)))
            q.fillRect(x, y, bkw - 1, 1, QColor(*color.mix(pal["brick_hi"], pal["mortar"], dim)))
            q.fillRect(x, y, 1, bkh - 1, QColor(*color.mix(pal["brick_hi"], pal["mortar"], dim)))
            if rnd.random() < 0.2:
                q.fillRect(x + rnd.randint(3, 11), y + 3, 2, 2, QColor(*pal["mortar"]))
    q.fillRect(0, 0, bw, 3, QColor(*pal["grass"]))
    for x in range(0, bw, 6):
        q.fillRect(x, 3, 3, 1 + rnd.randrange(3), QColor(*pal["grass"]))
    q.fillRect(0, 0, bw, 1, QColor(*color.mix(pal["grass"], (255, 255, 255), 0.5)))
    q.end()
    return bg, floor


def _clouds(q, bw, bh, pal, pos):
    rgb = QColor(*color.mix(pal["sky"][4], (255, 255, 255), 0.16))
    for k, (y, speed, size) in enumerate(((0.16, 5.0, 1.0), (0.27, 3.0, 0.7), (0.57, 7.0, 0.8))):
        cw = round(44 * size)
        x = int((k * 0.37 * bw + pos * speed) % (bw + cw)) - cw
        cy, u = round(y * bh), round(5 * size)
        q.fillRect(x, cy, cw, u, rgb)
        q.fillRect(x + u, cy - u, cw // 2, u, rgb)
        q.fillRect(x + cw // 2, cy - u // 2 - 1, cw // 3, u // 2 + 1, rgb)
        q.fillRect(x + u * 2, cy + u, cw - u * 3, 2, rgb)


def _equalizer(q, avail, bh, pal, pos, beat, light):
    """Columnas de bloques sobre el suelo que saltan con el golpe."""
    fy = round(arcade.FLOOR * bh)
    cw, gap = (11, 3) if light else (8, 2)
    bk = 4
    n = max(1, avail // (cw + gap))
    x0 = (avail - n * (cw + gap) + gap) // 2
    colors = [QColor(*c) for c in pal["eq"]]
    for i in range(n):
        v = effects.noise(i * 0.63 + pos * 2.4)
        side = 0.55 + 0.45 * abs(i / max(1, n - 1) - 0.5) * 2  # más altas a los lados: no tapan el centro
        level = 1 + round((0.45 + 0.55 * beat) * v * side * 0.24 * bh / bk)
        x = x0 + i * (cw + gap)
        for k in range(level):
            c = colors[min(3, k // 3)]
            q.fillRect(x, fy - (k + 1) * bk, cw, bk - 1, c)
        q.fillRect(x, fy - (level + 2) * bk + 2, cw, 1, colors[3])  # tope flotante


# --- letra ---

def _line(win, st, idx, bw, bh, avail, pal):
    """Composición de la línea idx, una vez: imágenes (pendiente, suena, cantada), sitios y tiempos."""
    key = ("line", idx, bw, bh, avail, pal["hi"])
    out = st.get(key)
    if out is not None:
        return out
    old = [k for k in st if isinstance(k, tuple) and k[0] == "line"]
    if len(old) > 5:
        for k in old:
            del st[k]
    words = lyrics.words(win.lines[idx][1])
    model = win.model[idx] if 0 <= idx < len(win.model) else None
    v2 = bool(model) and model["agent"] == "v2"
    bgs = [x[3] for x in model["words"]] if model and len(model["words"]) == len(words) else [False] * len(words)
    start = win.lines[idx][0]
    nxt = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
    end = model["end"] if model and model.get("end", 0) > start else nxt
    times = lyrics.word_times(win.lines, idx)
    limit = 0.90 * avail
    px = arcade.SIZE * bh
    while True:  # 2 filas; antes de dejar la letra diminuta, 3; si no caben, letra más pequeña
        fm = QFontMetrics(_font(px))
        sizes = [px * (0.75 if b else 1.0) for b in bgs]
        widths = [QFontMetrics(_font(s)).horizontalAdvance(x) if b else fm.horizontalAdvance(x)
                  for x, s, b in zip(words, sizes, bgs)]
        space = max(3, round(0.34 * px))
        rows = kinetic.wrap(widths, space, limit)
        most = 2 if px > 0.09 * bh else 3
        if (len(rows) <= most and max(widths, default=0) <= limit) or px <= arcade.SIZE_MIN * bh:
            break
        px = max(arcade.SIZE_MIN * bh, px * 0.9)
    ghost, sung = (pal["v2_ghost"], pal["v2_sung"]) if v2 else (pal["ghost"], pal["sung"])
    edge = pal["outline"]
    imgs = []
    for i, word in enumerate(words):
        s = sizes[i]
        if widths[i] > limit:  # palabra enorme: se encoge hasta caber
            s = s * limit / widths[i]
        trio = [_text(st, word, s, rgb, edge) for rgb in (ghost, pal["hi"], sung)]
        if trio[0].width() > limit + 3:
            trio = [t.scaledToWidth(int(limit)) for t in trio]
        widths[i] = trio[0].width() - 3
        imgs.append(trio)
    rows = kinetic.wrap(widths, space, limit)
    rowh = round(px * 1.2) + 4
    lh = rowh + (len(HERO[0]) + 2 if len(rows) < 3 else 9)  # hueco para el personaje (menor con 3 filas)
    top = round(0.46 * bh) - (rowh + (len(rows) - 1) * lh) // 2
    top = max(top, round(0.24 * bh))  # nunca sobre el marcador
    boxes = [None] * len(words)  # (x, y, ancho, alto) en la pantalla pequeña
    for r, row in enumerate(rows):
        x = round((avail - sum(widths[i] for i in row) - space * (len(row) - 1)) / 2)
        for i in row:
            img = imgs[i][0]
            boxes[i] = (x - 1, top + r * lh + rowh - img.height(), img.width(), img.height())
            x += widths[i] + space
    times = times[:len(words)]
    ends = [min(times[i + 1] if i + 1 < len(times) else end, times[i] + 2.0) for i in range(len(times))]
    out = st[key] = {"imgs": imgs, "boxes": boxes, "times": times, "ends": ends, "start": start,
                     "fast": nxt - start < 1.2}
    return out


def _state(L, i, pos):
    """0 pendiente, 1 suena, 2 cantada."""
    if i >= len(L["times"]) or pos < L["times"][i]:
        return 0
    return 1 if pos < L["ends"][i] else 2


def _falling(q, L, pos, avail, light):
    age = pos - L["start"]
    building = age < (arcade.SPREAD + arcade.FALL * 1.4)
    for i, (x, y, ww, hh) in enumerate(L["boxes"]):
        state = _state(L, i, pos)
        img = L["imgs"][i][state]
        if state == 1:
            y -= arcade.JUMP
        if not building:
            q.drawImage(x, y, img)
            continue
        cw = ww if light else 4  # Ligera: cae la palabra entera
        for cx in range(0, ww, cw):
            dy = arcade.fall(age, (x + cx) / max(1, avail), L["fast"])
            if dy is not None:
                q.drawImage(QPoint(x + cx, y + dy), img, QRect(cx, 0, cw, hh))


def _checker(level):
    """Trama 4x4 de bloques de 2 px: lo que se borra de la línea vieja en cada nivel."""
    img = _image(4, 4)
    q = QPainter(img)
    for bx, by in ((0, 0), (1, 1), (1, 0))[:level]:
        q.fillRect(2 * bx, 2 * by, 2, 2, QColor(0, 0, 0))
    q.end()
    return img


def _dissolving(q, st, L, level, age, bw):
    """La línea vieja, comida en damero; se hornea una vez por nivel."""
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
    img, y0 = cached
    q.drawImage(0, y0 + round(age * 40), img)


def _spot(L, i, pos):
    """Dónde se planta el personaje: centro, sobre la palabra i."""
    x, y, ww, _ = L["boxes"][i]
    return x + ww // 2, y + 3 - (arcade.JUMP if _state(L, i, pos) == 1 else 0)


def _hero(q, L, prev, pos, heroes):
    a, b, u = arcade.hero(L["times"], pos)
    b = min(b, len(L["boxes"]) - 1)
    bx, by = _spot(L, b, pos)
    if a >= 0:
        ax, ay = _spot(L, min(a, len(L["boxes"]) - 1), pos)
    elif prev and prev["boxes"]:
        ax, ay = _spot(prev, len(prev["boxes"]) - 1, pos)
    else:
        ax, ay = bx - 24, by
    jumping = a != b and 0 < u < 1
    img = heroes[1 if jumping else 0]
    x = round(ax + (bx - ax) * u)
    y = round(ay + (by - ay) * u - (arcade.HOP_H * arcade.arc(u) if jumping else 0))
    if not jumping and int(pos * 3) % 2:  # respira
        y += 1
    q.drawImage(x - img.width() // 2, y - img.height(), img)
    return x, y


def _coins(q, L, pos, coins):
    for i, (x, y, ww, _) in enumerate(L["boxes"]):
        if i >= len(L["times"]):
            break
        c = arcade.coin(pos - L["times"][i])
        if c:
            q.drawImage(x + ww - 8, y - c[0] - 4, coins[c[1]])


def _hud(win, st, q, now, pos, bw, bh, avail, pal, coins):
    """Marcador arriba a la derecha (arriba a la izquierda van carátula y título)."""
    if st.get("starts_n") != len(win.lines):
        st["starts_n"] = len(win.lines)
        st["starts"] = sorted(t for i in range(len(win.lines)) for t in lyrics.word_times(win.lines, i))
    if 0 <= now - win.drop_t < arcade.BONUS_LIFE and st.get("drop_t") != win.drop_t:
        st["drop_t"], st["drops"] = win.drop_t, st.get("drops", 0) + 1
    points, n = arcade.score(st["starts"], pos, st.get("drops", 0))
    px = max(9, round(0.045 * bh))
    edge = pal["outline"]
    label = _text(st, "PUNTOS", px * 0.8, pal["hi"], edge)
    right, top = avail - 8, 6
    digits = [_text(st, d, px * 1.2, (255, 255, 255), edge, "Consolas") for d in f"{points:06d}"]
    x = right - sum(d.width() - 2 for d in digits)
    q.drawImage(right - label.width(), top, label)
    y = top + label.height() - 3
    for d in digits:
        q.drawImage(x, y, d)
        x += d.width() - 2
    count = _text(st, f"×{n}", px, (255, 226, 110), edge)
    cx = right - sum(d.width() - 2 for d in digits) - count.width() - 8
    q.drawImage(cx, y + 2, count)
    q.drawImage(cx - 10, y + (count.height() - 8) // 2 + 1, coins[0])


def _bonus(q, st, now, drop_t, at, bh, avail, pal):
    """"+1000" pequeño al lado de la mascota (at = centro x, pies y)."""
    age = now - drop_t
    if not 0 <= age < arcade.BONUS_LIFE or (age >= 0.7 and not int(age * 10) % 2):
        return
    img = _text(st, "+1000", max(9, 0.055 * bh), (255, 226, 110), pal["outline"])
    x, y = at
    left = x + 12 if x + 12 + img.width() <= avail else x - 12 - img.width()
    q.drawImage(left, round(y - 18 - 8 * min(1.0, age * 3)), img)


def paint(win, p, now, w, h):
    st = vistas.state(win, "arcade")
    light = win.quality.light
    scale = max(2, round(h / (180 if light else 240)))  # tamaño del píxel gordo
    bw, bh = math.ceil(w / scale), math.ceil(h / scale)
    avail = max(40, round((w - win.reserved) / scale))
    inverted = 0 <= now - win.drop_t < arcade.INVERT
    key = (bw, bh, avail, tuple(win.rgb), light, win.devicePixelRatioF())
    if st.get("key") != key:
        st.clear()
        st["key"] = key
        st["buf"] = _image(bw, bh)
    look = st.get("look")
    if look is None:
        pal = arcade.palette(tuple(win.rgb))
        flip = arcade.palette(tuple(win.rgb), True)  # drop: solo suelo y ecualizador
        look = st["look"] = (pal, flip, _scene(bw, bh, avail, pal, light), _scene(bw, bh, avail, flip, light)[1],
                             _sprites(pal))
    pal, flip, (bg, floor), flip_floor, (heroes, coins) = look
    pos = win.position()
    beat = effects.env(now - win.beat_t, 0.04, 0.22)
    buf = st["buf"]
    q = QPainter(buf)
    q.drawImage(0, 0, bg)
    if not light:
        _clouds(q, bw, bh, pal, pos)
        for k in range(14):  # estrellas que parpadean
            if int(pos * 2 + k * 0.7) % 3 == 0:
                x, y = (k * 97 + 31) % bw, (k * 53 + 11) % max(1, bh // 2)
                q.fillRect(x - 1, y, 3, 1, QColor(255, 255, 255, 190))
                q.fillRect(x, y - 1, 1, 3, QColor(255, 255, 255, 190))
    _equalizer(q, avail, bh, flip if inverted else pal, pos, beat, light)
    q.drawImage(0, round(arcade.FLOOR * bh), flip_floor if inverted else floor)

    playing = bool(win.snap) and not win.snap["ad"] and bool(win.lines) and not win.in_gap()
    idx = win.line_index(pos) if playing else -1
    if playing and idx >= 0:
        L = prev = None
        if idx > 0 and lyrics.words(win.lines[idx - 1][1]):
            prev = _line(win, st, idx - 1, bw, bh, avail, pal)
            age = pos - win.lines[idx][0]
            level = arcade.dissolve(age, prev["fast"])
            if level:
                _dissolving(q, st, prev, level, age, bw)
        if lyrics.words(win.lines[idx][1]):
            L = _line(win, st, idx, bw, bh, avail, pal)
            _falling(q, L, pos, avail, light)
            if not light:
                _coins(q, L, pos, coins)
            _bonus(q, st, now, win.drop_t, _hero(q, L, prev, pos, heroes), bh, avail, pal)
        _hud(win, st, q, now, pos, bw, bh, avail, pal, coins)
    else:  # sin letra: el personaje espera en el suelo
        img = heroes[int(pos * 2) % 2]
        q.drawImage(avail // 2 - img.width() // 2, round(arcade.FLOOR * bh) - img.height() + 1, img)
    q.end()

    p.setRenderHint(QPainter.SmoothPixmapTransform, False)
    p.drawImage(QRectF(0, 0, bw * scale, bh * scale), buf)
    message = color.legible(pal["hi"], pal["sky"][3])
    if not vistas.status(win, p, message) and idx < 0:
        win._message(p, "♪", rgb=message)
    p.setOpacity(1.0)

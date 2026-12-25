"""Terminal: pintura de la consola de fósforo (lógica en terminal.py).

Cada fila de texto se hornea una vez (color del fósforo y blanco caliente) y por fotograma solo se recorta
hasta la última letra tecleada: el coste no depende de cuántas letras haya. El fondo (cristal, viñeta de tubo,
líneas de barrido y cabecera) es un único pixmap.
"""
import zlib

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPixmap,
                           QRadialGradient)

from . import color, effects, lyrics, terminal, vistas

KEY = "terminal"
PAD = 3  # px de margen horneado alrededor del texto
CAP = 150  # tope de entradas por caché


def _font(st, px):
    """Cascadia Mono (Windows 11 / Terminal) → Consolas (todos los Windows) → cualquier monoespaciada."""
    fonts = st.setdefault("font", {})
    if px not in fonts:
        f = QFont("Cascadia Mono")
        if "Cascadia" not in QFontInfo(f).family():
            f = QFont("Consolas")
            if "Consolas" not in QFontInfo(f).family():
                f = QFont("Courier New")
                f.setStyleHint(QFont.Monospace)
        f.setPixelSize(max(8, px))
        fonts[px] = (f, QFontMetricsF(f))
    return fonts[px]


def _put(cache, key, value):
    if len(cache) > CAP:
        cache.clear()
    cache[key] = value
    return value


def _row(win, st, px, text, mask, rgb):
    """Fila horneada: (fósforo, blanco caliente, x de cada carácter). mask: caracteres de coro (más tenues)."""
    cache = st.setdefault("rows", {})
    key = (text, mask, rgb, px)
    if key in cache:
        return cache[key]
    font, fm = _font(st, px)
    xs = [fm.horizontalAdvance(text[:k]) for k in range(len(text) + 1)]
    dpr = win.devicePixelRatioF()
    out = []
    for c in (rgb, terminal.hot(rgb)):
        pm = QPixmap(max(1, round((xs[-1] + 2 * PAD) * dpr)), round((fm.height() + 2 * PAD) * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.TextAntialiasing)
        q.setFont(font)
        i = 0
        while i < len(text):  # tramos seguidos del mismo tipo (coro o no)
            j = i
            while j < len(text) and mask[j] == mask[i]:
                j += 1
            q.setPen(QColor(*c, 150 if mask[i] else 255))
            q.drawText(PAD + xs[i], PAD + fm.ascent(), text[i:j])
            i = j
        q.end()
        out.append(pm)
    return _put(cache, key, (out[0], out[1], xs))


def _line(win, st, idx, cols):
    """Texto, filas, color e instantes de tecleo de la línea `idx` (una vez por línea y ancho)."""
    cache = st.setdefault("lines", {})
    key = (idx, cols)
    if key in cache:
        return cache[key]
    m = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = m["agent"] if m else "v1"
    prompt = terminal.PROMPT_V2 if agent == "v2" else terminal.PROMPT
    words = lyrics.words(win.lines[idx][1]) if idx >= 0 else []
    text = prompt + " ".join(words)
    bgs = [x[3] for x in m["words"]] if m and len(m["words"]) == len(words) else [False] * len(words)
    mask = [False] * len(prompt)
    for i, wd in enumerate(words):
        mask += [bgs[i]] * len(wd) + ([False] if i + 1 < len(words) else [])
    rgb = color.legible(terminal.phosphor(win._voice(agent) if m else tuple(win.rgb)), terminal.BG, 4.5)
    if idx >= 0:
        start = win.lines[idx][0]
        end = win.lines[idx + 1][0] if idx + 1 < len(win.lines) else start + 6
        times = lyrics.word_times(win.lines, idx) if words else []
        ct = terminal.char_times(start, end, times, words, zlib.crc32(f"{(win.snap or {}).get('title')}|{idx}".encode()),
                                 len(prompt))
    else:
        start = end = 0.0
        ct = [-1e9] * len(prompt)
    return _put(cache, key, {"text": text, "mask": tuple(mask), "rgb": rgb, "rows": terminal.wrap(text, cols),
                             "ct": ct, "short": end - start < 1.0, "start": start,
                             "span": (len(prompt), words, times if idx >= 0 else [])})


def _background(win, st, w, h, rgb):
    """Cristal del tubo, viñeta de esquinas redondas, reflejo, líneas de barrido y cabecera. Se pinta una vez."""
    light = win.quality.light
    snap = win.snap or {}
    dpr = win.devicePixelRatioF()
    key = (w, h, rgb, win.reserved, light, dpr, snap.get("title"), snap.get("artist"))
    if st.get("bg_key") == key:
        return st["bg"], st["scan"]
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(4, 5, 4))  # el marco, fuera del cristal
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    inset, rad = 0.012 * h, 0.05 * h
    glass = QRectF(inset, inset, w - 2 * inset, h - 2 * inset)
    path = QPainterPath()
    path.addRoundedRect(glass, rad, rad)
    q.setClipPath(path)
    q.fillRect(glass, QColor(*terminal.BG))
    cx = terminal.X * w + 0.3 * (w - win.reserved)
    g = QRadialGradient(cx, terminal.Y * h, 0.6 * w)  # el fósforo ilumina un poco el cristal tras el texto
    g.setColorAt(0, QColor(*rgb, 14))
    g.setColorAt(1, QColor(*rgb, 0))
    q.fillRect(glass, g)
    v = QRadialGradient(w / 2, h / 2, 0.75 * max(w, h))  # el tubo se oscurece hacia los bordes
    v.setColorAt(0.45, QColor(0, 0, 0, 0))
    v.setColorAt(1, QColor(0, 0, 0, 200))
    q.fillRect(glass, v)
    sheen = QLinearGradient(0, 0, 0.5 * w, 0.4 * h)  # reflejo del cristal arriba a la izquierda
    sheen.setColorAt(0, QColor(255, 255, 255, 9))
    sheen.setColorAt(1, QColor(255, 255, 255, 0))
    q.fillRect(glass, sheen)
    scan = None
    if not light:
        scan = QPixmap(round(w * dpr), round(h * dpr))  # líneas de barrido: también van por encima del texto
        scan.setDevicePixelRatio(dpr)
        scan.fill(Qt.transparent)
        s = QPainter(scan)
        for y in range(0, h, 2):
            s.fillRect(QRectF(0, y + 1, w, 1), QColor(0, 0, 0, 70))
        s.end()
        q.drawPixmap(0, 0, scan)
    font, fm = _font(st, max(10, round(0.024 * h)))
    title, artist = snap.get("title") or "", snap.get("artist") or ""
    head = f"estela@tty1:~$ play \"{title}\"" + (f" --artist \"{artist}\"" if artist else "")
    head = fm.elidedText(head, Qt.ElideRight, w - win.reserved - 2 * terminal.X * w)
    q.setFont(font)
    q.setPen(QColor(*rgb, 95))
    q.drawText(QRectF(terminal.X * w, 0.075 * h, w, fm.height()), Qt.AlignLeft | Qt.AlignVCenter, head)
    q.end()
    st.update(bg_key=key, bg=pm, scan=scan)
    return pm, scan


def _band(win, st, w, h, rgb):
    """Banda de refresco ya del tamaño final (se vuelca sin escalar: estirarla costaba ~1 ms por fotograma)."""
    dpr = win.devicePixelRatioF()
    key = (w, h, rgb, dpr)
    if st.get("band_key") != key:
        bh = round(0.16 * h)
        pm = QPixmap(round(w * dpr), round(bh * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        g = QLinearGradient(0, 0, 0, bh)
        g.setColorAt(0, QColor(*rgb, 0))
        g.setColorAt(0.8, QColor(*rgb, 9))
        g.setColorAt(1, QColor(*rgb, 0))
        q.fillRect(QRectF(0, 0, w, bh), g)
        q.end()
        st.update(band_key=key, band=pm)
    return st["band"]


def paint(win, p, now, w, h):
    st = vistas.state(win, KEY)
    light = win.quality.light
    rgb = color.legible(terminal.phosphor(tuple(win.rgb)), terminal.BG, 4.5)
    bg, scan = _background(win, st, w, h, rgb)
    p.drawPixmap(0, 0, bg)
    if vistas.status(win, p, rgb):
        return
    pos = win.position()
    idx = win.line_index(pos)
    px = max(10, round(terminal.SIZE * h))
    font, fm = _font(st, px)
    adv = fm.horizontalAdvance("M")
    x0 = terminal.X * w
    cols = int((w - win.reserved - x0 - 0.06 * w) / adv)
    lh = 1.42 * px
    gap = 0.3 * lh
    cur = _line(win, st, idx, cols)
    age = pos - cur["start"] if idx >= 0 else 10.0
    shift = (1 - terminal.scroll(age, cur["short"])) * (len(cur["rows"]) * lh + gap)
    top_cur = terminal.Y * h - lh / 2 + shift
    beat = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.2)
    sy, flash = terminal.reset(now - win.drop_t)
    p.save()
    if sy < 1.0:  # reinicio del CRT: la imagen se aplasta contra la raya central
        p.translate(0, h / 2)
        p.scale(1, sy)
        p.translate(0, -h / 2)

    def place(rows, top):
        """[(fila, rectángulo destino del pixmap)] de una línea cuyo primer renglón empieza en `top`."""
        return [(r, x0 + (0 if n == 0 else 2 * adv) - PAD, top + n * lh + (lh - fm.height()) / 2 - PAD)
                for n, r in enumerate(rows)]

    # líneas anteriores: hacia arriba, cada vez más apagadas (la 4.ª termina de irse durante el scroll)
    bottom, ceiling = top_cur - gap, 0.13 * h
    for j in range(1, len(terminal.LEVELS) + 1):
        if idx - j < 0 or bottom < ceiling:
            break
        a = terminal.level(j, age, cur["short"])
        ln = _line(win, st, idx - j, cols)
        top = bottom - len(ln["rows"]) * lh
        bottom = top - gap
        if a <= 0.01:
            continue
        p.setOpacity(a)
        for (s, e), x, y in place(ln["rows"], top):
            if y + fm.height() < ceiling:
                continue
            pm = _row(win, st, px, ln["text"][s:e], ln["mask"][s:e], ln["rgb"])[0]
            p.drawPixmap(x, y, pm)

    # la línea que suena: cada fila recortada hasta la última letra tecleada
    ct, text, crgb = cur["ct"], cur["text"], cur["rgb"]
    typed = sum(1 for t in ct if t <= pos)  # ct es creciente
    last = ct[typed - 1] if typed else pos
    nxt = ct[typed] if typed < len(ct) else None
    cursor = None
    span = terminal.word_span(*cur["span"], pos)
    ws = span[0] if span else len(text)  # desde aquí, la palabra en curso: al 100 %; lo anterior, al 75 %
    lit = sum(1 for s, _ in cur["rows"] if s < typed)  # filas con algo tecleado: el resplandor va en las 2 últimas
    for r, ((s, e), x, y) in enumerate(place(cur["rows"], top_cur)):
        n = max(0, min(e, typed) - s)
        pm, hotpm, xs = _row(win, st, px, text[s:e], cur["mask"][s:e], crgb)
        dpr = pm.devicePixelRatio()
        ph = pm.height() / dpr
        if s <= typed < e or typed >= e == len(text):
            cursor = (x + PAD + xs[n], y)
        if n == 0:
            continue
        cut = PAD + xs[n]
        if win.bloom_k > 0 and r >= lit - 2:  # resplandor del fósforo hasta la última letra
            p.setOpacity(1.0)
            p.setClipRect(QRectF(0, y - ph, x + cut + 0.4 * adv, 3 * ph))
            win.finish.draw_bloom(p, pm, QRectF(x, y, pm.width() / dpr, ph), crgb, 3.0 * win.bloom_k)
            p.setClipping(False)
        mid = PAD + xs[max(0, min(n, ws - s))]
        for a, b, op in ((0.0, mid, terminal.TYPED), (mid, cut, 1.0)):
            if b > a:
                p.setOpacity(op)
                p.drawPixmap(QRectF(x + a, y, b - a, ph), pm, QRectF(a * dpr, 0, (b - a) * dpr, pm.height()))
        if not light:
            if beat > 0.01:  # golpe: el fósforo de la línea sube un poco de brillo (≤8 %)
                p.setOpacity(0.08 * beat)
                p.drawPixmap(QRectF(x, y, cut, ph), hotpm, QRectF(0, 0, cut * dpr, pm.height()))
            k = n
            while k > 0 and pos - ct[s + k - 1] < terminal.HEAT:  # letras recién tecleadas: blanco que se enfría
                k -= 1
                p.setOpacity(terminal.heat(pos - ct[s + k]))
                a, b = PAD + xs[k], PAD + xs[k + 1]
                p.drawPixmap(QRectF(x + a, y, b - a, ph), hotpm, QRectF(a * dpr, 0, (b - a) * dpr, pm.height()))
    if cursor and terminal.cursor_on(pos, last, nxt):  # cursor de bloque ▌
        p.setOpacity(1.0)
        p.fillRect(QRectF(cursor[0] + 0.08 * adv, cursor[1] + PAD + 0.12 * fm.height(), 0.5 * adv,
                          0.82 * fm.height()), QColor(*terminal.hot(crgb)))
    p.restore()
    p.setOpacity(1.0)

    if not light:
        if scan:  # el barrido también cruza el texto: solo en la franja con texto
            band_r = QRectF(0, max(0.0, bottom), w, min(h, top_cur + len(cur["rows"]) * lh + lh) - max(0.0, bottom))
            dpr = scan.devicePixelRatio()
            p.drawPixmap(band_r, scan, QRectF(0, band_r.y() * dpr, band_r.width() * dpr, band_r.height() * dpr))
        by = terminal.band(pos) * h  # banda de refresco que baja despacio
        p.drawPixmap(0, round(by), _band(win, st, w, h, rgb))
    if sy < 1.0:  # fuera de la raya, el tubo se queda negro; la raya brilla un instante
        half = sy * h / 2
        black = QColor(2, 3, 2, round(255 * min(1.0, (1 - sy) * 1.6)))
        p.fillRect(QRectF(0, 0, w, h / 2 - half), black)
        p.fillRect(QRectF(0, h / 2 + half, w, h / 2 - half), black)
        if flash > 0:
            p.setOpacity(0.85 * flash)
            p.fillRect(QRectF(0.04 * w, h / 2 - 1, 0.92 * w, 2), QColor(*terminal.hot(rgb)))
            p.setOpacity(0.25 * flash)
            p.fillRect(QRectF(0.02 * w, h / 2 - 6, 0.96 * w, 12), QColor(*rgb))
            p.setOpacity(1.0)

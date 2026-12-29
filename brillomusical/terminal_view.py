"""Terminal: pintura de la consola de fósforo (lógica en terminal.py).

Capas (docs/animacion.md §3): lejos, el fósforo del tubo con paneles «quemados» (horneado, cámara ×0,3); en medio,
la columna del log que se desplaza (×0,55; dos columnas en el estribillo); cerca, la franja de refresco (×1);
la letra quieta respecto a la cámara (cabecera, historial, línea actual, barra de estado); encima, el cristal
fijo (líneas de barrido, viñeta, marco). Todo lo que se dibuja de la imagen va dentro de la transformación del
tubo (caída de sincronía del drop y apagado final); el cristal no se mueve.

Cada fila de texto se hornea una vez por tinte (sugerencia, fósforo, blanco caliente con halo) y por fotograma
solo se recortan tramos rectangulares: el coste no depende de cuántas letras haya.
"""
import bisect
import math
import random
import zlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontInfo, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)

from . import arc, color, effects, lyrics, terminal, vistas

KEY = "terminal"
CAP = 120  # tope de pixmaps de fila
BAKES = 3  # horneados como mucho por fotograma (salvo los imprescindibles de la línea actual)
M = 0.03  # margen de la capa lejana por lado (·lado) para la cámara
WHITE = (255, 255, 255)


def _c(rgb, a=255):
    return QColor(*rgb, max(0, min(255, round(a))))


def _pixmap(w, h, dpr, fill=Qt.transparent):
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(fill)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.TextAntialiasing)
    return pm, q


def _font(st, px):
    """Cascadia Mono (Windows 11 / Terminal) → Consolas (todos los Windows) → cualquier monoespaciada."""
    fonts = st.setdefault("font", {})
    px = max(8, round(px))
    if px not in fonts:
        f = QFont("Cascadia Mono")
        if "Cascadia" not in QFontInfo(f).family():
            f = QFont("Consolas")
            if "Consolas" not in QFontInfo(f).family():
                f = QFont("Courier New")
                f.setStyleHint(QFont.Monospace)
        f.setPixelSize(px)
        fonts[px] = (f, QFontMetricsF(f))
    return fonts[px]


def pads(px):
    """(horizontal, vertical) de margen horneado: halo y tildes de mayúscula (ÁÉÍÓÚÑ) caben (§9)."""
    return math.ceil(0.16 * px), max(6, math.ceil(0.22 * px))


def _put(cache, key, value):
    while len(cache) >= CAP:
        cache.pop(next(iter(cache)))  # la más antigua, nunca clear() entero
    cache[key] = value
    return value


def _budget(st, force):
    if not force and st.get("baked", 0) >= BAKES:
        return False
    st["baked"] = st.get("baked", 0) + 1
    return True


def row_pm(st, px, text, mask, kind, rgb, dpr, force=False):
    """Fila horneada: (pixmap, x de cada carácter). kind: ghost | phos | lit | hot (con halo de 2 px).

    mask: caracteres de coro (más tenues). None si este fotograma ya horneó BAKES (salvo force).
    """
    cache = st.setdefault("rows", {})
    key = (text, mask, kind, rgb, round(px), dpr)
    got = cache.get(key)
    if got is not None or not _budget(st, force):
        return got
    font, fm = _font(st, px)
    xs = [fm.horizontalAdvance(text[:k]) for k in range(len(text) + 1)]
    ph_, pv = pads(px)
    pm, q = _pixmap(xs[-1] + 2 * ph_, fm.height() + 2 * pv, dpr)
    fill = {"hot": terminal.hot, "ghost": terminal.ghost, "lit": terminal.lit}.get(kind, lambda c: c)(rgb)
    base = pv + fm.ascent()
    i = 0
    while i < len(text):  # tramos seguidos del mismo tipo (coro o no)
        j = i
        while j < len(text) and mask[j] == mask[i]:
            j += 1
        a = 150 if mask[i] else 255
        if kind == "hot":
            path = QPainterPath()
            path.addText(QPointF(ph_ + xs[i], base), font, text[i:j])
            for wd, al in ((0.16 * px, 34), (0.08 * px, 70), (4.0, 120)):  # halo de fósforo
                q.strokePath(path, QPen(_c(rgb, al * a / 255), wd, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            q.fillPath(path, _c(fill, a))
        else:
            q.setFont(font)
            q.setPen(_c(fill, a))
            q.drawText(QPointF(ph_ + xs[i], base), text[i:j])
        i = j
    q.end()
    return _put(cache, key, (pm, xs))


def _atlas(st, px, rgb, dpr, force=False):
    """Caracteres del descifrado en celdas de un ancho de letra (monoespaciada): (pixmap, ancho de celda)."""
    key = ("atlas", round(px), rgb, dpr)
    got = st.get(key)
    if got is not None or not _budget(st, force):
        return got
    font, fm = _font(st, px)
    adv = fm.horizontalAdvance("M")
    ph_, pv = pads(px)
    pm, q = _pixmap(len(terminal.CHARSET) * adv + 2 * ph_, fm.height() + 2 * pv, dpr)
    q.setFont(font)
    q.setPen(_c(rgb))
    for i, ch in enumerate(terminal.CHARSET):
        q.drawText(QPointF(ph_ + i * adv, pv + fm.ascent()), ch)
    q.end()
    st[key] = (pm, adv)
    return st[key]


def _ends(win, st):
    """Fin de cada línea (o el inicio de la siguiente), una vez por letra cargada."""
    got = st.get("ends")
    if got is None or got[0] is not win.lines:
        out = []
        for i, (t, _) in enumerate(win.lines):
            m = win.model[i] if i < len(win.model) else None
            nxt = win.lines[i + 1][0] if i + 1 < len(win.lines) else t + 6
            out.append(m["end"] if m and m.get("end", 0) > t else nxt)
        got = st["ends"] = (win.lines, out)
    return got[1]


def _line(win, st, idx, cols):
    """Texto, filas, colores e instantes de tecleo de la línea `idx` (una vez por línea, ancho y color)."""
    cache = st.setdefault("lines", {})
    key = (idx, cols, tuple(win.rgb))
    got = cache.get(key)
    if got is not None:
        return got
    m = win.model[idx] if 0 <= idx < len(win.model) else None
    agent = m["agent"] if m else "v1"
    prompt = terminal.PROMPT_V2 if agent == "v2" else terminal.PROMPT
    words = lyrics.words(win.lines[idx][1]) if idx >= 0 else []
    text = prompt + " ".join(words)
    bgs = [x[3] for x in m["words"]] if m and len(m["words"]) == len(words) else [False] * len(words)
    mask = [False] * len(prompt)
    for i, wd in enumerate(words):
        mask += [bgs[i]] * len(wd) + ([False] if i + 1 < len(words) else [])
    rgb = terminal.phosphor(win._voice(agent) if m else tuple(win.rgb))
    times = list(lyrics.word_times(win.lines, idx)) if words else []
    if idx >= 0:
        end = _ends(win, st)[idx]
        times += [end] * (len(words) - len(times))
        wends = ([x[1] for x in m["words"]] if m and len(m["words"]) == len(words)
                 else [min(b, a + 1.0) for a, b in zip(times, times[1:] + [end])])
        seed = zlib.crc32(f"{(win.snap or {}).get('title')}|{idx}".encode())
        ct = terminal.char_times(times, wends, words, seed, len(prompt))
    else:
        wends, ct = [], [-1e9] * len(prompt)
    while len(cache) >= 12:
        cache.pop(next(iter(cache)))
    cache[key] = out = {"text": text, "mask": tuple(mask), "rgb": rgb, "rows": terminal.wrap(text, cols),
                        "ct": ct, "spans": terminal.spans(words, len(prompt)), "times": times, "wends": wends,
                        "empty": not words, "n": len(words)}
    return out


# --- escena ---

def _geo(win, w, h):
    """Medidas del fotograma: letra, columnas, zona del log y paneles."""
    avail = w - win.reserved
    px, hpx = terminal.SIZE * h, terminal.HSIZE * h
    lpx = max(9, round(0.017 * h))
    log_r = avail - 0.035 * w
    log_l = log_r - terminal.LOG_W * avail
    x0 = terminal.X * w
    return {"avail": avail, "px": px, "hpx": hpx, "lpx": lpx, "x0": x0, "log_l": log_l, "log_r": log_r,
            "text_r": log_l - 0.03 * w, "top": 0.14 * h, "bottom": 0.87 * h}


def _far(st, w, h, g, ph, light, dpr, title):
    """Fósforo del tubo: base fría, resplandor tras la letra, rejilla de apertura y paneles quemados en el cristal.
    Alta: con margen para la cámara. Ligera: sin margen y con viñeta y marco ya dentro (una sola imagen)."""
    mx, my = (0, 0) if light else (M * w, M * h)
    pm, q = _pixmap(w + 2 * mx, h + 2 * my, dpr, _c(terminal.BG))
    q.translate(mx, my)
    cx, cy = (g["x0"] + g["text_r"]) / 2, terminal.Y * h
    rg = QRadialGradient(cx, cy, 0.62 * w)
    rg.setColorAt(0, _c(color.mix(terminal.BG, ph, 0.09)))
    rg.setColorAt(0.5, _c(color.mix(terminal.BG, ph, 0.03)))
    rg.setColorAt(1, _c(terminal.BG))
    q.fillRect(QRectF(-mx, -my, w + 2 * mx, h + 2 * my), rg)
    lg = QRadialGradient((g["log_l"] + g["log_r"]) / 2, 0.5 * h, 0.4 * h)  # el log también ilumina su panel
    lg.setColorAt(0, _c(ph, 12))
    lg.setColorAt(1, _c(ph, 0))
    q.fillRect(QRectF(-mx, -my, w + 2 * mx, h + 2 * my), lg)
    q.drawTiledPixmap(QRectF(-mx, -my, w + 2 * mx, h + 2 * my), _stripes(3, 1, False, 14))  # rejilla Trinitron
    font, fm = _font(st, g["lpx"])
    q.setFont(font)
    q.setBrush(Qt.NoBrush)
    panes = ((g["x0"] - 0.02 * w, g["top"] - 0.01 * h, g["text_r"] + 0.012 * w, g["bottom"], "tty1"),
             (g["log_l"] - 0.012 * w, g["top"] - 0.01 * h, g["log_r"] + 0.012 * w, g["bottom"], "syslog"))
    for x1, y1, x2, y2, name in panes:  # paneles «quemados» en el fósforo (burn-in de horas encendido)
        q.setPen(QPen(_c(ph, 26), 1.2))
        q.drawRoundedRect(QRectF(x1, y1, x2 - x1, y2 - y1), 6, 6)
        label = f"┤ {name} ├"
        lw = fm.horizontalAdvance(label)
        q.fillRect(QRectF(x1 + 14, y1 - fm.height() / 2, lw, fm.height()), _c(terminal.BG))
        q.setPen(_c(ph, 60))
        q.drawText(QPointF(x1 + 14, y1 + fm.ascent() - fm.height() / 2), label)
    if light:
        _glass(q, w, h, False)
    q.end()
    return pm


def _stripes(period, at, horizontal, a):
    """Tesela de rayas de 1 px cada `period` (rejilla de apertura o líneas de barrido) para drawTiledPixmap."""
    pm = QPixmap(64 if horizontal else period, period if horizontal else 64)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.fillRect(QRectF(0, at, 64, 1) if horizontal else QRectF(at, 0, 1, 64), QColor(0, 0, 0, a))
    q.end()
    return pm


def _glass(q, w, h, scan):
    """Cristal fijo: líneas de barrido (Alta), viñeta del tubo, reflejo de la sala y marco de esquinas redondas."""
    if scan:
        q.drawTiledPixmap(QRectF(0, 0, w, h), _stripes(3, 2, True, 22))
    v = QRadialGradient(w / 2, h / 2, 0.78 * max(w, h))
    v.setColorAt(0.55, QColor(0, 0, 0, 0))
    v.setColorAt(0.88, QColor(0, 0, 0, 90))
    v.setColorAt(1, QColor(0, 0, 0, 170))
    q.fillRect(QRectF(0, 0, w, h), v)
    win_ = QLinearGradient(0.62 * w, 0.06 * h, 0.80 * w, 0.32 * h)  # ventana de la sala reflejada, muy tenue
    win_.setColorAt(0, QColor(255, 255, 255, 5))
    win_.setColorAt(1, QColor(255, 255, 255, 0))
    q.setPen(Qt.NoPen)
    q.setBrush(win_)
    q.drawRoundedRect(QRectF(0.62 * w, 0.06 * h, 0.2 * w, 0.24 * h), 10, 10)
    sheen = QLinearGradient(0, 0, 0.45 * w, 0.4 * h)  # brillo curvo del cristal arriba a la izquierda
    sheen.setColorAt(0, QColor(255, 255, 255, 7))
    sheen.setColorAt(1, QColor(255, 255, 255, 0))
    q.fillRect(QRectF(0, 0, w, h), sheen)
    inset, rad = 0.012 * h, 0.05 * h
    outer, inner = QPainterPath(), QPainterPath()
    outer.addRect(QRectF(-2, -2, w + 4, h + 4))
    inner.addRoundedRect(QRectF(inset, inset, w - 2 * inset, h - 2 * inset), rad, rad)
    q.fillPath(outer.subtracted(inner), QColor(3, 4, 4))
    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(QColor(255, 255, 255, 12), 1.5))
    q.drawPath(inner)


def _overlay(w, h, dpr):
    pm, q = _pixmap(w, h, dpr)
    _glass(q, w, h, True)
    q.end()
    return pm


def _column(st, lines, lpx, ph, dpr):
    """Columna de texto de sistema (alto: todas las líneas); se desplaza recortándola."""
    font, fm = _font(st, lpx)
    lh = 1.38 * lpx
    pm, q = _pixmap(max(fm.horizontalAdvance(s) for s in lines) + 2, len(lines) * lh, dpr)
    q.setFont(font)
    q.setPen(_c(ph))
    for i, s in enumerate(lines):
        q.drawText(QPointF(1, i * lh + fm.ascent()), s)
    q.end()
    return pm, lh


def _fades(w_, hgt, dpr):
    """Fundidos arriba y abajo del log (del color del cristal a transparente)."""
    out = []
    for flip in (False, True):
        pm, q = _pixmap(w_, hgt, dpr)
        g = QLinearGradient(0, hgt if flip else 0, 0, 0 if flip else hgt)
        g.setColorAt(0, _c(terminal.BG))
        g.setColorAt(1, _c(terminal.BG, 0))
        q.fillRect(QRectF(0, 0, w_, hgt), g)
        q.end()
        out.append(pm)
    return out


def _band(w, h, ph, dpr):
    bh = 0.12 * h
    pm, q = _pixmap(w, bh, dpr)
    g = QLinearGradient(0, 0, 0, bh)
    g.setColorAt(0, _c(ph, 0))
    g.setColorAt(0.85, _c(ph, 11))
    g.setColorAt(0.97, _c(color.mix(ph, WHITE, 0.5), 22))
    g.setColorAt(1, _c(ph, 0))
    q.fillRect(QRectF(0, 0, w, bh), g)
    q.end()
    return pm


def _glow(ph):
    """Resplandor del fósforo en el estribillo (64×64, se estira: es muy suave)."""
    pm, q = _pixmap(64, 64, 1)
    g = QRadialGradient(32, 32, 32)
    g.setColorAt(0, _c(ph, 70))
    g.setColorAt(0.5, _c(ph, 24))
    g.setColorAt(1, _c(ph, 0))
    q.fillRect(QRectF(0, 0, 64, 64), g)
    q.end()
    return pm


def _snow(ph):
    """Tesela de nieve (señal perdida) 256×64, teñida apenas del fósforo; se hornea una vez."""
    vals = random.Random(7).randbytes(256 * 64)
    buf = bytearray(4 * len(vals))
    for i, c in enumerate((ph[2], ph[1], ph[0])):  # BGRA: tablas de 256 en vez de un bucle por píxel
        buf[i::4] = vals.translate(bytes(min(255, v // 2 + c // 3) for v in range(256)))
    buf[3::4] = vals.translate(bytes(255 if v > 120 else 0 for v in range(256)))
    img = QImage(bytes(buf), 256, 64, QImage.Format_ARGB32)
    return QPixmap.fromImage(img.copy())


def _label(st, text, lpx, fg, bg, dpr):
    """Etiqueta en vídeo inverso (barra de estado), horneada y guardada por texto."""
    key = ("label", text, lpx, fg, bg, dpr)
    got = st.get(key)
    if got is None:
        font, fm = _font(st, lpx)
        pm, q = _pixmap(fm.horizontalAdvance(text) + 0.8 * lpx, 1.3 * fm.height(), dpr)
        if bg:
            q.fillRect(QRectF(0, 0, pm.width() / dpr, pm.height() / dpr), _c(bg))
        q.setFont(font)
        q.setPen(_c(fg))
        q.drawText(QPointF(0.4 * lpx, 0.15 * fm.height() + fm.ascent()), text)
        q.end()
        got = st[key] = pm
    return got


def _scene(win, st, w, h, g, ph, light, dpr):
    """Hornea lo estático: la capa principal en el primer fotograma y las secundarias en los siguientes."""
    snap = win.snap or {}
    key = (w, h, ph, win.reserved, light, dpr, snap.get("title"))
    if st.get("bg_key") != key:
        st["bg_key"] = key
        st["bg"] = _far(st, w, h, g, ph, light, dpr, snap.get("title"))
        for k in ("overlay", "log", "hex", "band", "fades", "glow", "snow"):
            st[k] = None
        return
    seed = zlib.crc32(str(snap.get("title")).encode())
    if not light and st["overlay"] is None:
        st["overlay"] = _overlay(w, h, dpr)
    elif st["log"] is None:
        st["log"] = _column(st, terminal.log_lines(seed), g["lpx"], ph, dpr)
    elif st["hex"] is None:
        st["hex"] = _column(st, terminal.hex_lines(seed), g["lpx"], ph, dpr)
    elif st["band"] is None:
        st["band"], st["glow"] = _band(w, h, ph, dpr), _glow(ph)
    elif st["fades"] is None:
        st["fades"] = _fades(g["log_r"] - g["log_l"] + 0.02 * w, 0.06 * h, dpr)
    elif not light and st["snow"] is None:
        st["snow"] = _snow(ph)


def _logs(st, p, g, h, A, ph, cam):
    """Columna del log (estrofa) y volcado hexadecimal (entra con el estribillo), con fundidos arriba y abajo."""
    top, bot = g["top"] + 0.02 * h, g["bottom"] - 0.02 * h
    vis = bot - top
    lx = g["log_l"] + cam[0]
    ty = top + cam[1]
    base = 0.12 * (1 - 0.5 * A.outro)
    cols = [(st.get("log"), lx, base, 1.0)]
    hx = st.get("hex")
    if hx is not None and A.chorus > 0.01:
        cols.append((hx, g["log_r"] - hx[0].width() / hx[0].devicePixelRatio() + cam[0], base * A.chorus, 1.7))
    for col, x, a, speed in cols:
        if col is None or a < 0.005:
            continue
        pm, lh = col
        dpr = pm.devicePixelRatio()
        H = pm.height() / dpr
        off = (st.get("logph", 0.0) * speed * lh) % H
        if speed == 1.0:  # en el log principal, si el hex ocupa la derecha, se recorta a lo que cabe
            cw = min(pm.width() / dpr, (g["log_r"] - x + cam[0]) if len(cols) < 2 else
                     max(0.0, cols[1][1] - x - 0.01 * h))
        else:
            cw = pm.width() / dpr
        p.setOpacity(a)
        y, src = ty, off
        while y < ty + vis - 0.5:
            hh = min(H - src, ty + vis - y)
            p.drawPixmap(QRectF(x, y, cw, hh), pm, QRectF(0, src * dpr, cw * dpr, hh * dpr))
            y += hh
            src = 0.0
    fades = st.get("fades")
    if fades:
        p.setOpacity(1.0)
        fh = fades[0].height() / fades[0].devicePixelRatio()
        p.drawPixmap(QPointF(g["log_l"] - 0.01 * h + cam[0], ty), fades[0])
        p.drawPixmap(QPointF(g["log_l"] - 0.01 * h + cam[0], ty + vis - fh), fades[1])


def _bars(win, st, p, w, h, g, A, ph, pos, dt, dpr):
    """Cabecera (orden play) y barra de estado: parte de la canción, vúmetro, progreso y tiempo."""
    snap = win.snap or {}
    lpx = g["lpx"]
    dim = color.mix(terminal.BG, ph, 0.55)
    title, artist = snap.get("title") or "", snap.get("artist") or ""
    head = f'estela@tty1:~$ play "{title}"' + (f' --artist "{artist}"' if artist else "")
    font, fm = _font(st, lpx)
    head = fm.elidedText(head, Qt.ElideRight, g["log_r"] - g["x0"] - 8 * lpx)
    tag = _label(st, " TTY1 ", lpx, terminal.BG, color.mix(terminal.BG, ph, 0.75), dpr)
    y = 0.055 * h
    p.setOpacity(1.0)
    p.drawPixmap(QPointF(g["x0"] - 0.02 * w, y), tag)
    p.drawPixmap(QPointF(g["x0"] - 0.02 * w + tag.width() / dpr + 0.5 * lpx, y), _label(st, head, lpx, dim, None, dpr))
    # barra de estado
    fy = 0.905 * h
    sync = 0 <= dt < 0.9
    part = "!! SIN SINCRONÍA !!" if sync else {"chorus": "-- ESTRIBILLO --", "outro": "-- FINAL --"}.get(
        A.part, "-- ESTROFA --")
    hot = terminal.hot(ph)
    lab = _label(st, part, lpx, terminal.BG if sync else dim, hot if sync else None, dpr)
    x = g["x0"] - 0.02 * w
    p.drawPixmap(QPointF(x, fy), lab)
    x += lab.width() / dpr + 1.2 * lpx
    lit = 0.18 + 0.55 * A.energy + 0.25 * A.chorus + 0.2 * A.beat + (1.0 if sync else 0.0)  # vúmetro
    n, cw, ch = 18, 0.55 * lpx, 0.8 * lpx
    on = round(n * effects.clamp(lit))
    yy = fy + 0.25 * lpx
    for i in range(n):
        p.fillRect(QRectF(x + i * 0.8 * lpx, yy, cw, ch),
                   _c(hot if i >= n - 3 else ph, (210 if i >= n - 3 else 150) if i < on else 28))
    bw = 0.16 * g["avail"]  # progreso
    bx = g["log_r"] - bw
    prog = A.progress
    p.fillRect(QRectF(bx, yy, bw, ch), _c(ph, 26))
    p.fillRect(QRectF(bx, yy, bw * prog, ch), _c(ph, 120))
    dur = snap.get("duration") or 0
    clock = f"{int(pos) // 60:02d}:{int(pos) % 60:02d} / {int(dur) // 60:02d}:{int(dur) % 60:02d}"
    ck = st.get("clock")
    if ck is None or ck[0] != clock:
        if _budget(st, ck is None):
            font, fm = _font(st, lpx)
            pm, q = _pixmap(fm.horizontalAdvance(clock) + 2, fm.height(), dpr)
            q.setFont(font)
            q.setPen(_c(dim))
            q.drawText(QPointF(1, fm.ascent()), clock)
            q.end()
            ck = st["clock"] = (clock, pm)
    if ck:
        pm = ck[1]
        p.drawPixmap(QPointF(bx - pm.width() / dpr - lpx, fy + 0.15 * lpx), pm)


# --- letra ---

def _seg(p, item, pv, a, b, x, y, op, ext=0.0):
    """Tramo de caracteres [a, b) de una fila horneada; ext: halo extra a izquierda/derecha en los extremos."""
    if b <= a or op <= 0.004 or item is None:
        return
    pm, xs = item
    dpr = pm.devicePixelRatio()
    ph_ = (pm.width() / dpr - xs[-1]) / 2
    left = xs[a] - (ph_ if a == 0 else ext)
    right = xs[b] + (ph_ if b == len(xs) - 1 else ext)
    p.setOpacity(min(1.0, op))
    p.drawPixmap(QRectF(x + left, y - pv, right - left, pm.height() / dpr), pm,
                 QRectF((ph_ + left) * dpr, 0, (right - left) * dpr, pm.height()))


def _whole(p, item, pv, x, y, sc, op):
    """Fila entera escalada `sc` desde su esquina (la línea vieja encogiendo hacia el historial)."""
    if item is None or op <= 0.004:
        return
    pm, xs = item
    dpr = pm.devicePixelRatio()
    ph_ = (pm.width() / dpr - xs[-1]) / 2
    p.setOpacity(min(1.0, op))
    p.drawPixmap(QRectF(x - ph_ * sc, y - pv * sc, pm.width() / dpr * sc, pm.height() / dpr * sc), pm,
                 QRectF(pm.rect()))


def _new_line(win, st, p, L, top, g, pos, now, a_line, ghosts, dt, strength, light, dpr):
    """La línea que se teclea: sugerencias, fósforo, palabra caliente, anticipación, golpe y descifrado del drop."""
    px = g["px"]
    font, fm = _font(st, px)
    adv = fm.horizontalAdvance("M")
    lh = 1.12 * px
    _, pv = pads(px)
    text, ct, sp, rgb = L["text"], L["ct"], L["spans"], L["rgb"]
    typed = bisect.bisect_right(ct, pos)
    beat = 0.0 if light else effects.env(now - win.beat_t, 0.04, 0.25)
    ai = bisect.bisect_right(L["times"], pos) - 1  # palabra que suena (o la última que sonó)
    active = cooling = None
    if ai >= 0:
        if pos < L["wends"][ai]:
            active = sp[ai]
        else:
            c = terminal.cool(pos - L["wends"][ai])
            cooling = (sp[ai], c) if c > 0.004 else None
    nj = ai + 1
    ant = terminal.anticip(pos - L["times"][nj]) if nj < L["n"] else 0.0
    dec = terminal.decrypted(dt, len(text)) if not L["empty"] else len(text)
    tr = 0.0 if light else terminal.tear(dt) * strength
    glyphs = (_atlas(st, px, terminal.lit(rgb), dpr, dec < len(text)), _atlas(st, px, terminal.ghost(rgb), dpr, dec < len(text)))
    cursor = None
    ci = min(len(text), bisect.bisect_right(ct, pos + terminal.AHEAD))
    for r, (s, e) in enumerate(L["rows"]):
        x = g["x0"] + (2 * adv if r else 0)  # las filas de continuación, sangradas bajo el texto
        y = top + r * lh
        if tr:
            x += tr * (effects.jit(r + 3, int(dt / 0.033)) - 0.5) * 0.05 * px * 6
        sub = text[s:e], L["mask"][s:e]
        gh = row_pm(st, px, *sub, "ghost", rgb, dpr, True)
        phs = row_pm(st, px, *sub, "lit", rgb, dpr, True)
        ho = row_pm(st, px, *sub, "hot", rgb, dpr, True)
        if s <= ci < e or (ci == e == len(text)):
            cursor = (x + phs[1][ci - s], y)
        if dec < e:
            cut = max(0, dec - s)
            p.save()
            p.setClipRect(QRectF(x - adv, y - pv, adv + phs[1][cut], lh + 2 * pv))

        def local(a, b):
            return max(a, s) - s, min(b, e) - s

        for j, (a, b) in enumerate(sp):  # sugerencias: palabras aún no tecleadas
            la, lb = local(max(a, typed), b)
            _seg(p, gh, pv, la, lb, x, y, a_line * ghosts[j])
        la, lb = local(0, typed)
        _seg(p, phs, pv, la, lb, x, y, a_line)
        if active:
            la, lb = local(active[0], min(active[1], typed))
            _seg(p, ho, pv, la, lb, x, y, a_line, 0.12 * px)
            if win.bloom_k and lb > la and not light:
                p.save()
                p.setClipRect(QRectF(x + ho[1][la] - 0.4 * px, y - lh, ho[1][lb] - ho[1][la] + 0.8 * px, 3 * lh))
                pm = ho[0]
                win.finish.draw_bloom(p, pm, QRectF(x - pads(px)[0], y - pv, pm.width() / dpr, pm.height() / dpr),
                                      rgb, 1.0 * win.bloom_k * a_line)
                p.restore()
        elif cooling:
            (a, b), c = cooling
            la, lb = local(a, min(b, typed))
            _seg(p, ho, pv, la, lb, x, y, a_line * c, 0.12 * px)
        if ant > 0:  # anticipación: la sugerencia de la siguiente palabra se enciende antes de teclearse
            a, b = sp[nj]
            la, lb = local(max(a, typed), b)
            _seg(p, phs, pv, la, lb, x, y, a_line * 0.55 * ant * ghosts[nj])
        if beat > 0.01:  # golpe: la luminancia de toda la línea tecleada sube un 12 %
            la, lb = local(0, typed)
            _seg(p, ho, pv, la, lb, x, y, a_line * terminal.BEAT_LUM * beat)
        if dec < e:
            p.restore()
            for k in range(max(s, dec), e):  # caracteres aleatorios que cambian cada 50 ms
                if text[k] == " ":
                    continue
                atl = glyphs[0] if k < max(typed, 2) or k == dec else glyphs[1]
                if atl is None:
                    continue
                pm, cw = atl
                gi = terminal.CHARSET.index(terminal.glyph(k, dt, r))
                pd = pads(px)[0]
                p.setOpacity(a_line * (1.0 if k == dec else 0.9))
                p.drawPixmap(QRectF(x + phs[1][k - s], y - pv, cw, pm.height() / dpr), pm,
                             QRectF((pd + gi * cw) * dpr, 0, cw * dpr, pm.height()))
    if cursor and dec >= len(text):
        last = ct[typed - 1] if typed else pos
        nxt = ct[typed] if typed < len(ct) else None
        if terminal.cursor_on(pos, last, nxt):
            p.setOpacity(a_line)
            p.fillRect(QRectF(cursor[0] + 0.06 * adv, cursor[1] + 0.14 * fm.height(), 0.56 * adv,
                              0.8 * fm.height()), _c(terminal.hot(rgb)))


def _lyrics(win, st, p, g, h, pos, now, dt, strength, light, dpr):
    px, hpx = g["px"], g["hpx"]
    font, fm = _font(st, px)
    adv = fm.horizontalAdvance("M")
    cols = max(8, int((g["text_r"] - g["x0"]) / adv))
    lh, hlh = 1.12 * px, 1.12 * hpx
    gap_big, gap_h = 0.28 * lh, 0.3 * hlh
    times, ends = win.times, _ends(win, st)
    o, n, a_old, a_new, k = terminal.cross(times, ends, pos)
    f = arc.seek_fade(st, pos)
    if f < 1:
        a_old, k = 0.0, 1.0
    s = effects.in_out(k)
    L = _line(win, st, n, cols)
    a_line = a_new * f
    if 0 <= n == len(times) - 1:
        a_line *= terminal.last_alpha(pos, ends[n])
    if o >= 0 and not L["empty"]:
        ghosts = [terminal.entry(j, L["n"], pos, ends[o], times[n]) / max(a_new, 1e-3) for j in range(L["n"])]
        ghosts = [min(1.0, x) for x in ghosts]
    else:
        ghosts = [1.0] * L["n"]
    T = terminal.Y * h - lh / 2
    O = _line(win, st, o, cols) if o >= 0 else None
    off = (1 - s) * (len(O["rows"]) * lh + gap_big) if O else 0.0
    new_top = T + off
    ceiling = g["top"] + 0.01 * h
    _, pvb = pads(px)
    _, pvh = pads(hpx)
    if O:  # la línea vieja sube una fila y encoge hasta el tamaño del historial
        nr = len(O["rows"])
        hist_h = 0.0 if O["empty"] else nr * hlh
        hgt = nr * lh + (hist_h - nr * lh) * s
        gp = gap_big + ((0.0 if O["empty"] else gap_h) - gap_big) * s
        top = new_top - gp - hgt
        alpha = (a_old if O["empty"] else terminal.old_alpha(a_old)) * f
        sc = 1 + (hpx / px - 1) * s
        for r, (rs, re_) in enumerate(O["rows"]):
            y = top + r * lh * sc
            x = g["x0"] + (2 * adv * sc if r else 0)
            sub = O["text"][rs:re_], O["mask"][rs:re_]
            small = row_pm(st, hpx, *sub, "phos", O["rgb"], dpr) if s > 0.999 else None
            if small is not None:
                _whole(p, small, pvh, x, y, 1.0, alpha)
            else:
                _whole(p, row_pm(st, px, *sub, "lit", O["rgb"], dpr), pvb, x, y, sc, alpha)
        bottom, slot, j = top, 1, o - 1
        while j >= 0 and slot <= len(terminal.HIST) and bottom > ceiling:  # historial: sin líneas vacías
            H_ = _line(win, st, j, cols)
            j -= 1
            if H_["empty"]:
                continue
            a = (terminal.HIST[slot - 1] if O["empty"] else terminal.hist_alpha(slot, s)) * f
            top_j = bottom - gap_h - len(H_["rows"]) * hlh
            hadv = adv * hpx / px
            for r, (rs, re_) in enumerate(H_["rows"]):
                y = top_j + r * hlh
                if y < ceiling:
                    continue
                item = row_pm(st, hpx, H_["text"][rs:re_], H_["mask"][rs:re_], "phos", H_["rgb"], dpr)
                _whole(p, item, pvh, g["x0"] + (2 * hadv if r else 0), y, 1.0, a)
            bottom, slot = top_j, slot + 1
    if a_line > 0.004:
        _new_line(win, st, p, L, new_top, g, pos, now, a_line, ghosts, dt, strength, light, dpr)
    # prehornear: la versión pequeña de la línea actual y, desde 1 s antes, la línea siguiente
    for kind_px, kind in ((hpx, "phos"),):
        for rs, re_ in L["rows"]:
            row_pm(st, kind_px, L["text"][rs:re_], L["mask"][rs:re_], kind, L["rgb"], dpr)
    if n + 1 < len(times) and times[n + 1] - pos < 1.0:
        N = _line(win, st, n + 1, cols)
        for kind in ("ghost", "lit", "hot"):
            for rs, re_ in N["rows"]:
                row_pm(st, px, N["text"][rs:re_], N["mask"][rs:re_], kind, N["rgb"], dpr)
    _atlas(st, px, terminal.lit(L["rgb"]), dpr)
    _atlas(st, px, terminal.ghost(L["rgb"]), dpr)


def _solo(win, st, p, s, h, g, ph, light):
    """Sin letra: carátula tintada de fósforo con scanlines y un nivel e histograma en caracteres."""
    avail = g["avail"]
    side = min(0.32 * h, 0.29 * avail)
    pm = s.cover(side)
    tint = st.get("solo_tint")
    if tint is None or tint[0] != (pm.cacheKey(), ph):
        t = QPixmap(pm)
        q = QPainter(t)
        q.setCompositionMode(QPainter.CompositionMode_Multiply)
        q.fillRect(QRectF(0, 0, side + 1, side + 1), _c(color.mix(ph, (255, 255, 255), 0.25)))
        q.setCompositionMode(QPainter.CompositionMode_SourceOver)
        y = 0.0
        while y < side:
            q.fillRect(QRectF(0, y, side + 1, 1.4), QColor(0, 0, 0, 110))
            y += 4.0
        q.end()
        tint = st["solo_tint"] = ((pm.cacheKey(), ph), t)
    cx, cy, k = 0.78 * avail, 0.30 * h, 1 + 0.02 * s.beat
    r = QRectF(cx - k * side / 2, cy - k * side / 2, k * side, k * side)
    p.save()
    p.setOpacity(s.level)
    p.fillRect(r.adjusted(-8, -8, 8, 8), _c(terminal.BG))
    p.setPen(QPen(_c(ph, 150), 1.5))
    p.setBrush(Qt.NoBrush)
    p.drawRect(r.adjusted(-6, -6, 6, 6))
    p.drawPixmap(r, tint[1], QRectF(tint[1].rect()))
    lpx = g["lpx"]
    font, fm = _font(st, 1.25 * lpx)
    p.setFont(font)
    lh, x = fm.height() * 0.9, g["x0"]
    n = 16 if light else 32
    on = round(n * s.energy * (0.8 + 0.2 * s.beat))
    p.setPen(_c(ph, 220))
    p.drawText(QPointF(x, 0.71 * h), f"nivel [{'#' * on}{'.' * (n - on)}] {round(100 * s.energy):3d}%")
    rows = 5
    hs = [max(1, round(v * rows)) for v in s.levels(n)]
    for j in range(rows):  # de arriba abajo
        text = "".join(("|| " if v >= rows - j else "   ") for v in hs)
        p.setPen(_c(terminal.hot(ph) if j == 0 else ph, 230 if j == 0 else 190))
        p.drawText(QPointF(x, 0.755 * h + j * lh), text)
    p.restore()
    p.setOpacity(1.0)


def paint(win, p, now, w, h):
    st = vistas.state(win, KEY)
    st["baked"] = 0
    light = win.quality.light
    dpr = win.devicePixelRatioF()
    snap = win.snap or {}
    pos = win.position() if win.snap else 0.0
    A = arc.read(win, st, now, pos)
    ph = terminal.phosphor(tuple(win.rgb))
    g = _geo(win, w, h)
    _scene(win, st, w, h, g, ph, light, dpr)
    dt = now - win.drop_t
    if not 0 <= dt < terminal.SYNC:
        dt = -1.0
    strength = st.get("arc_drop", (0, 1.0))[1]
    dpos = pos - st.get("ppos", pos)
    st["ppos"] = pos
    gap = win.in_gap() if win.lines else False
    if 0 < dpos < 0.1:  # fases acumuladas solo mientras suena (en pausa la escena queda quieta)
        st["logph"] = st.get("logph", 0.0) + dpos * terminal.log_rate(A.lift, A.energy, A.chorus, A.outro, gap, dt)
    pw = terminal.power(pos, snap.get("duration")) if win.snap else None
    p.setRenderHint(QPainter.Antialiasing, not light)
    p.setRenderHint(QPainter.SmoothPixmapTransform, not light)
    p.setOpacity(1.0)
    p.save()
    cx, cy = w / 2, h / 2
    if pw:  # apagado del CRT: la imagen se aplasta a una raya y luego a un punto
        p.translate(cx, cy)
        p.scale(pw[0], pw[1])
        p.translate(-cx, -cy)
    yoff = 0.0 if light else terminal.sync_y(dt) * strength * h / 720
    if yoff:
        p.translate(0, yoff)
    if light:
        p.drawPixmap(0, 0, st["bg"])
        cam, near = (0.0, 0.0), (0.0, 0.0)
    else:
        dx, dy, _ = arc.camera(pos, A.lift, A.beat, A.drop)
        bg = st["bg"]
        bx, by = round(-M * w + 0.3 * dx * w), round(-M * h + 0.3 * dy * w)
        p.drawPixmap(bx, by, bg)
        tr = terminal.tear(dt) * strength
        if tr > 0:  # desgarro horizontal: franjas del fondo desplazadas
            bdpr = bg.devicePixelRatio()
            for i in range(6):
                y0 = effects.jit(i, int(dt / 0.033)) * h
                hh = (0.02 + 0.05 * effects.jit(i + 9)) * h
                sx = tr * (effects.jit(i + 4, int(dt / 0.033)) - 0.5) * 0.08 * w
                p.drawPixmap(QRectF(bx + sx, y0, bg.width() / bdpr, hh), bg,
                             QRectF(0, (y0 - by) * bdpr, bg.width(), hh * bdpr))
        cam, near = (0.55 * dx * w, 0.55 * dy * w), (dx * w, dy * w)
    glow = st.get("glow")
    lit = max(A.chorus, 0.8 * A.drop)
    if glow is not None and lit > 0.02:  # estribillo: el fósforo brilla más detrás de la letra
        gw, gh = 0.9 * (g["text_r"] - g["x0"]), 0.6 * h
        p.setOpacity(0.45 * lit)
        p.drawPixmap(QRectF((g["x0"] + g["text_r"]) / 2 - gw / 2 + cam[0], terminal.Y * h - gh / 2 + cam[1], gw, gh),
                     glow, QRectF(0, 0, 64, 64))
    _logs(st, p, g, h, A, ph, cam)
    band = st.get("band")
    if band is not None:
        p.setOpacity(0.7 + 0.6 * A.lift)
        p.drawPixmap(QPointF(0, terminal.band(pos) * h + near[1]), band)
    rl = None if light else terminal.roll(dt)
    if rl is not None:  # barra de borrado vertical que sube (pérdida de sincronía), por detrás de la letra
        p.setOpacity(0.85 * strength)
        p.fillRect(QRectF(0, rl * h, w, 0.08 * h), QColor(0, 0, 0))
        p.setOpacity(0.6 * strength)
        p.fillRect(QRectF(0, rl * h - 2, w, 2), _c(terminal.hot(ph)))
    sn = st.get("snow")
    nz = 0.0 if sn is None or light else terminal.snow(dt) * strength
    if nz > 0.01:  # franjas de nieve: la señal se pierde (cambian cada 33 ms)
        tick = int(dt / 0.033)
        p.setOpacity(nz)
        for i in range(3):
            y0 = (0.15 + 0.7 * effects.jit(i + 1, tick)) * h
            hh = (0.025 + 0.06 * effects.jit(i + 5, tick)) * h
            p.drawTiledPixmap(QRectF(0, y0, w, hh), sn, QPointF(256 * effects.jit(i, tick), 64 * effects.jit(i + 2, tick)))
    dim = 0.15 * terminal.gather(dt) * strength + 0.3 * A.outro
    if dim > 0.01:
        p.setOpacity(dim)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0))
    _bars(win, st, p, w, h, g, A, ph, pos, dt, dpr)
    s = vistas.solo(win, now)
    if s:
        _solo(win, st, p, s, h, g, ph, light)
    if not vistas.status(win, p, ph):
        p.save()
        if s:  # la letra deja libre la carátula y el histograma de abajo
            k = 1 - 0.1 * s.level
            p.translate(g["x0"] * (1 - k), terminal.Y * h * (1 - k) - 0.16 * h * s.level)
            p.scale(k, k)
        _lyrics(win, st, p, g, h, pos, now, dt, strength, light, dpr)
        p.restore()
    fl = terminal.flash(dt) * strength
    if fl:
        p.setOpacity(fl)
        p.fillRect(QRectF(0, 0, w, h), _c(terminal.hot(ph)))
    p.restore()
    p.setOpacity(1.0)
    if pw:  # fuera de la raya, el tubo queda negro; la raya y el punto brillan
        hw, hh = pw[0] * w / 2, pw[1] * h / 2
        black = QColor(2, 3, 3)
        p.fillRect(QRectF(0, 0, w, cy - hh), black)
        p.fillRect(QRectF(0, cy + hh, w, h - cy - hh), black)
        p.fillRect(QRectF(0, cy - hh, cx - hw, 2 * hh), black)
        p.fillRect(QRectF(cx + hw, cy - hh, w - cx - hw, 2 * hh), black)
        if pw[2] > 0 or pw[0] < 1:
            r = 6 * (pw[2] if pw[0] < 0.01 else 1.0)
            p.setOpacity(max(pw[2], 0.0 if pw[0] < 0.01 else 0.8))
            p.fillRect(QRectF(cx - max(hw, r), cy - max(hh, 1.0), 2 * max(hw, r), 2 * max(hh, 1.0)),
                       _c(terminal.hot(ph)))
            p.setOpacity(1.0)
    ov = st.get("overlay")
    if ov is not None and not light:
        p.drawPixmap(0, 0, ov)

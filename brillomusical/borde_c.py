"""Bordes por estilo, grupo C: marquee, arcade, comic, hologram, flap, garden, storm, stitch (ver el contrato en borde_view.py).

Coordenadas: x = s (a lo largo del contorno), y = d (hacia dentro). Lo fijo va horneado en c.cache.
"""
import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform

from . import arcade as arcade_fx, borde, comic as comic_fx, effects, flap as flap_fx, garden as garden_fx
from . import hologram as hologram_fx, marquee as marquee_fx, stitch as stitch_fx, storm as storm_fx


# --- comunes ---

def _blit(p):
    """Pegar sprites ya suavizados: con antialias el motor raster tarda bastante más."""
    p.setRenderHint(QPainter.Antialiasing, False)


def _vector(p, c):
    p.setRenderHint(QPainter.Antialiasing, not c.light)

def _bake(c, key, w, h, draw, smooth=True):
    """Pixmap de w×h px lógicos pintado una vez por draw(q)."""
    pm = c.cache.get(key)
    if pm is None:
        pm = QPixmap(max(1, math.ceil(w * c.dpr)), max(1, math.ceil(h * c.dpr)))
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.scale(pm.width() / w, pm.height() / h)
        q.setRenderHint(QPainter.Antialiasing, smooth and not c.light)
        q.setPen(Qt.NoPen)
        draw(q)
        q.end()
        c.cache[key] = pm
    return pm


def _period(c, nominal):
    """Periodo cercano a `nominal` que cabe un número entero de veces en el contorno (sin costura)."""
    return c.P / max(1, round(c.P / nominal))


def _tile(p, c, pm, L, h, off=0.0, y=0.0, arc=None):
    """Repite la tesela (periodo L) por el tramo visible, desplazada `off`; arc=(centro, medio) la limita."""
    spans = [(c.s0, c.s1)]
    if arc and arc[1] < c.P / 2:
        mid, half = arc
        spans = [(max(c.s0, mid - half + k), min(c.s1, mid + half + k)) for k in (-c.P, 0, c.P)]
    off %= L
    pw, ph = pm.width(), pm.height()
    for lo, hi in spans:
        if hi <= lo:
            continue
        x = math.floor((lo - off) / L) * L + off
        while x < hi:
            x0, x1 = max(lo, x), min(hi, x + L)
            p.drawPixmap(QRectF(x0, y, x1 - x0, h), pm, QRectF((x0 - x) / L * pw, 0, (x1 - x0) / L * pw, ph))
            x += L


def _put(p, pm, x, y, w, h, alpha=1.0):
    """Sprite centrado en (x, y); `alpha` multiplica la opacidad que ya tenga el pintor (la del final)."""
    if alpha <= 0:
        return
    base = p.opacity()
    if alpha < 0.99:
        p.setOpacity(base * alpha)
    p.drawPixmap(QRectF(x - w / 2, y - h / 2, w, h), pm, QRectF(0, 0, pm.width(), pm.height()))
    if alpha < 0.99:
        p.setOpacity(base)


def _life(c):
    """Opacidad de todo el borde: llena desde la estrofa (lift ≥ 0,4); en el final (lift → 0) se apaga."""
    return 0.45 + 0.55 * min(1.0, c.lift / 0.4)


def _start(p, c, k=1.0):
    """Pegar sprites sin antialias y fijar la opacidad base del fotograma; la devuelve para _op."""
    _blit(p)
    base = _life(c) * k
    p.setOpacity(base)
    return base


def _op(p, base, a=1.0):
    """Opacidad relativa a la base del fotograma."""
    p.setOpacity(base * max(0.0, min(1.0, a)))


def _screen_x(c, s):
    """x de pantalla (0..w) del punto s del contorno (sentido horario desde arriba-izquierda)."""
    s %= c.P
    if s < c.w:
        return s
    if s < c.w + c.h:
        return c.w
    if s < 2 * c.w + c.h:
        return 2 * c.w + c.h - s
    return 0.0


def _edge_span(c, a, b):
    """Parte de [a, b] (un lado del contorno) que cae en este tramo, o None."""
    lo, hi = max(a, c.s0), min(b, c.s1)
    return (lo, hi) if hi > lo else None


def _recent(c, events, life, margin):
    """(n, edad, s) de las palabras o versos recientes que se ven en este tramo."""
    for e in events:
        age = c.now - e[0]
        if 0 <= age < life:
            x = c.visible(borde.spot(e[1]) * c.P, margin)
            if x is not None:
                yield e[1], age, x


def _from_top(c, s):
    """Distancia a lo largo del contorno desde arriba-centro (de ahí salen los frentes del momento fuerte)."""
    return abs(borde.dist(s, c.w / 2, c.P))


def _front(c, secs=1.2, age=None):
    """Hasta dónde han llegado los dos frentes del momento fuerte (abajo-centro = P/2)."""
    u = min(1.0, max(0.0, (c.drop_age if age is None else age) / secs))
    return u * (2 - u * 0.5) / 1.5 * c.P / 2


def _drop_a(c):
    """Opacidad de lo que trae el momento fuerte: dura hasta que los frentes se juntan abajo."""
    return max(0.0, min(1.0, c.drop_age / 0.15, (1.8 - c.drop_age) / 0.5))


def _scene_a(c, k=0.5):
    """Lo que trae el momento fuerte también sale a media luz en el estribillo (el borde sigue la canción)."""
    return max(_drop_a(c), k * c.chorus)


def _dens(c, i, base=0.4):
    """Opacidad 0..1 del elemento i según la fuerza de la escena: en calma se ve ~base, a tope todos."""
    v = base + (1.05 - base) * c.lift
    return max(0.0, min(1.0, (v - borde.noise(i, 13)) / 0.1 + 0.5))


def _ease(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


def _pen(col, width, cap=Qt.RoundCap):
    return QPen(col, width, Qt.SolidLine, cap, Qt.RoundJoin)


# --- marquesina: riel oscuro con bombillas en persecución ---

def _bulb(c, i, level):
    """Bombilla r4 con nivel de encendido 0..4."""
    def draw(q):
        k = level / 4
        if k and not c.light:  # halo
            q.setBrush(c.color(i, 0.22 * k, white=0.2))
            q.drawEllipse(QPointF(12, 12), 11, 11)
            q.drawEllipse(QPointF(12, 12), 7.5, 7.5)
        q.setPen(_pen(QColor(0, 0, 0, 200), 1.2))
        q.setBrush(c.color(i, 0.75 + 0.25 * k, white=0.4 * k, black=0.6 * (1 - k)))
        q.drawEllipse(QPointF(12, 12), 4.5, 4.5)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor(255, 255, 255, round(60 + 180 * k)))
        q.drawEllipse(QPointF(10.6, 10.4), 1.4 + 0.5 * k, 1.4 + 0.5 * k)
    return _bake(c, ("bulb", i, level), 24, 24, draw)


def _chase_phase(c):
    """Vueltas de la persecución (3 bombillas por vuelta, 1 por segundo) con el acelerón del drop (marquee.rate)."""
    age = min(c.drop_age, marquee_fx.DROP)
    extra = 0.0
    if age > marquee_fx.GATHER:  # pasos de más respecto al ritmo normal, integrados en 12 tramos
        base, dt = marquee_fx.rate(c.lift, -1.0), (age - marquee_fx.GATHER) / 12
        extra = sum(marquee_fx.rate(c.lift, marquee_fx.GATHER + (j + 0.5) * dt) - base for j in range(12)) * dt
    return c.now + extra / 3


def marquee(p, c):
    """Estribillo: segunda fila que corre al revés en el color del acento. Drop (marquee.py): apagón 0-0,12 s,
    todo encendido a los 0,40 s y persecución acelerada hasta 1,6 s."""
    base = _start(p, c)
    sp = 38 if c.light else 28
    n = 12 * max(1, round(c.P / sp / 12))  # múltiplo de 12: la persecución y la tesela cierran
    step = c.P / n
    L = 12 * step
    dark = [_bulb(c, k, 0) for k in range(3)]
    blackout = 0 <= c.drop_age < marquee_fx.GATHER

    def rail(q):
        q.fillRect(QRectF(0, 1, L, 16), QColor(0, 0, 0, 120))
        q.fillRect(QRectF(0, 1, L, 2), c.color(0, 0.7))
        q.fillRect(QRectF(0, 16, L, 2), c.color(0, 0.6))
        for k in range(13):
            q.drawPixmap(QRectF(k * step - 12, -2.5, 24, 24), dark[k % 12 // 3 % 3], QRectF(dark[0].rect()))
    _op(p, base, 0.55 if blackout else 1.0)
    _tile(p, c, _bake(c, "rail", L, 24, rail), L, 24)
    _op(p, base)
    if blackout:
        return  # recogida: el marco se apaga entero
    words = [(x, effects.env(a, 0.05, 0.55)) for _, a, x in _recent(c, c.ev.words, 0.6, 90)]
    sweep = None
    if c.line:  # verso: barrido de luz
        t, k = c.ev.lines[-1]
        sweep = borde.spot(k) * c.P + 900 * (c.now - t)
    grow = 24 + 9 * c.beat
    allon = marquee_fx.allon(c.drop_age)  # impacto: todas a la vez
    phase = _chase_phase(c)

    def extra(s):
        v = 0.0
        for x, e in words:
            if abs(borde.dist(s, x, c.P)) < 3 * step:
                v = max(v, e)
        if sweep is not None and abs(borde.dist(s, sweep, c.P)) < 130:
            v = max(v, c.line)
        return v

    for i in range(math.floor(c.s0 / step) - 1, math.ceil(c.s1 / step) + 2):
        s = i * step
        lit = max(0.0, math.cos(2 * math.pi * ((i % 3) / 3 - phase))) ** 1.5
        lit = max(lit, extra(s), 0.3 * c.lift, allon)  # con la canción a tope el resto queda en ascua (nivel 1)
        level = round(4 * lit)
        if not level:
            continue  # la apagada ya está en el riel
        size = grow if level > 1 else 24
        _put(p, _bulb(c, i % 12 // 3 % 3, level), s, 9.5, size, size)
    a = _scene_a(c, 0.9)
    if a:  # segunda fila del acento, al revés: llena en el estribillo; en el drop se abre desde arriba-centro
        front = _front(c, 1.2, c.drop_age - marquee_fx.GATHER)

        def row(q):
            for k in range(13):
                q.drawPixmap(QRectF(k * step - 14, -2, 28, 28), _bulb(c, 0, 0), QRectF(dark[0].rect()))
        _op(p, base, a)
        _tile(p, c, _bake(c, "row2", L, 24, row), L, 24, y=17, arc=(c.w / 2, front))
        _op(p, base)
        for i in range(math.floor(c.s0 / step) - 1, math.ceil(c.s1 / step) + 2):
            s = i * step
            if _from_top(c, s) <= front:
                lit = max(0.0, math.cos(2 * math.pi * ((i % 3) / 3 + 2 * phase)), allon)
                if lit > 0.2:
                    _put(p, _bulb(c, 0, round(4 * lit)), s, 29, 28, 28, a)


# --- arcade: píxeles gordos, ladrillos, monedas y marcianos ---

INVADER = (("..x.....x..", "...x...x...", "..xxxxxxx..", ".xx.xxx.xx.", "xxxxxxxxxxx", "x.xxxxxxx.x", "x.x.....x.x",
            "...xx.xx..."),
           ("..x.....x..", "x..x...x..x", "x.xxxxxxx.x", "xxx.xxx.xxx", "xxxxxxxxxxx", ".xxxxxxxxx.", "..x.....x..",
            ".x.......x."))
RUNNER = (("...xxxx...", "..xxxxxx..", "..x.xx.x..", "..xxxxxx..", "xxxxxxxxxx", "...xxxx...", "..xx..xx..",
           ".xx....xx."),
          ("...xxxx...", "..xxxxxx..", "..x.xx.x..", "..xxxxxx..", "..xxxxxx..", "x..xxxx..x", "....xx....",
           "...xxxx..."))


def _pixels(c, key, rows, col, px):
    """Sprite de píxeles con sombra negra."""
    w, h = len(rows[0]) * px + px, len(rows) * px + px

    def draw(q):
        for off, color in ((px, QColor(0, 0, 0, 170)), (0, col)):
            for y, row in enumerate(rows):
                for x, ch in enumerate(row):
                    if ch == "x":
                        q.fillRect(QRectF(x * px + off, y * px + off, px, px), color)
    return _bake(c, key, w, h, draw, smooth=False), w, h


def _coin(c, k):
    """Moneda de 3 anchos (gira)."""
    rows = (("..xxx..", ".xxxxx.", "xxx.xxx", "xxx.xxx", "xxx.xxx", ".xxxxx.", "..xxx.."),
            ("..xxx..", "..xxx..", ".xx.xx.", ".xx.xx.", ".xx.xx.", "..xxx..", "..xxx.."),
            ("...x...", "..xxx..", "..xxx..", "..xxx..", "..xxx..", "..xxx..", "...x..."))[k]
    return _pixels(c, ("coin", k), rows, c.color(2, 0.95, white=0.45), 2)


def arcade(p, c):
    """Estribillo: ecualizador de píxeles continuo y marcianos. Drop (arcade.py): temblor de 6 px tras el congelado
    y lluvia de monedas por los lados durante 1,2 s."""
    _start(p, c)
    p.translate(0, 3 * arcade_fx.shake(c.drop_age))  # 2 px de la escena pequeña ≈ 6 px de pantalla
    L = _period(c, 240)

    def floor(q):
        bw = L / 10
        for row in range(2):
            for k in range(-1, 11):
                x = k * bw + row * bw / 2
                q.fillRect(QRectF(x, row * 6, bw, 6), QColor(0, 0, 0, 180))
                q.fillRect(QRectF(x + 1, row * 6 + 1, bw - 3, 4), c.color(0, 0.75, black=0.15 * row))
                q.fillRect(QRectF(x + 1, row * 6 + 1, bw - 3, 1), c.color(0, 0.8, white=0.45))
    _tile(p, c, _bake(c, "floor", L, 12, floor, smooth=False), L, 12)

    coins = c.cache.get("coins")
    if coins is None:
        coins = c.cache["coins"] = [_coin(c, k) for k in (0, 1, 2, 1)]
    for i, s in c.items(180 if c.light else 110):  # monedas flotando
        pm, w, h = coins[int(c.now * 5 + i) % 4]
        bob = round(math.sin(c.now * 3 + i * 1.7)) * 2
        _put(p, pm, s, 23 + bob, w, h, 0.85 * _dens(c, i, 0.3))  # más monedas cuanto más fuerte va la canción

    if c.beat or c.chorus > 0.05:  # ecualizador: salta con el golpe; en el estribillo no para (8 pasos/s)
        k, tick = c.ev.n_beats, int(c.now * 8)
        blocks = [c.color(1 if j < 2 else 2, 0.8 - 0.14 * j) for j in range(5)]
        for i, s in c.items(60 if c.light else 30):
            n = max(round(c.beat * (1 + 3.5 * borde.noise(i, k))), round(c.chorus * (0.6 + 3 * borde.noise(i, tick))))
            for j in range(min(5, n)):
                p.fillRect(QRectF(s - 6, 13 + j * 6, 12, 5), blocks[j])

    if c.ev.lines:  # el personaje avanza un trecho por verso
        t, k = c.ev.lines[-1]
        age = c.now - t
        pos = (k - 1 + _ease(age / 0.6)) * 190
    else:
        age, pos = 9, 0
    x = c.visible(pos % c.P)
    if x is not None:
        f = int(c.now * 8) % 2 if age < 0.6 else 0
        pm, w, h = _pixels(c, ("run", f), RUNNER[f], c.color(1, 0.95, white=0.25), 3)
        jump = 8 * math.sin(math.pi * age / 0.6) if age < 0.6 else 0
        _put(p, pm, round(x / 3) * 3, 25 + jump, w, h)

    a = 0.55 * c.chorus
    if a > 0.02:  # estribillo: fila de marcianos que va y viene a saltos
        march = 6 * (int(c.now * 2) % 2)
        for i, s in c.items(130 if c.light else 76, 40):
            f = int(c.now * 2 + i) % 2
            pm, w, h = _pixels(c, ("inv", f, i % 3), INVADER[f], c.color(i, 0.95, white=0.2), 3)
            _put(p, pm, s + march, 30, w, h, a)

    t0 = c.drop_age - arcade_fx.IMPACT
    if 0 <= t0 < arcade_fx.DROP - arcade_fx.IMPACT:  # drop: monedas que caen por los lados de la pantalla
        fade = min(1.0, (arcade_fx.DROP - c.drop_age) / 0.3)
        for k in range(8 if c.light else 16):
            t = t0 - 0.35 * borde.noise(k, 21)
            if t < 0:
                continue
            y = 1400 * t * t + 260 * t - 220 * borde.noise(k, 22)  # cae con gravedad desde arriba
            if not 0 <= y < c.h:
                continue
            pm, w, h = coins[int(c.now * 10 + k) % 4]
            for s in (c.w + y, c.P - y):  # lado derecho (s baja) e izquierdo (s sube)
                x = c.visible(s, 20)
                if x is not None:
                    _put(p, pm, x, 8 + 30 * borde.noise(k, 23), w * 1.6, h * 1.6, fade)

    for _, a, x in _recent(c, c.ev.words, 0.65, 60):  # moneda que salta
        u = a / 0.65
        d = 16 + 30 * math.sin(math.pi * min(1.0, u * 1.1))
        alpha = min(1.0, a / 0.05) * min(1.0, (1 - u) * 3)
        pm, w, h = _coin(c, (0, 1, 2, 1)[int(a * 14) % 4])
        _put(p, pm, x, d, w * 1.7, h * 1.7, alpha)
        r = 8 + 26 * _ease(u)
        for dx, dy in ((-1, 0), (1, 0), (-0.7, 0.6), (0.7, 0.6)):
            p.fillRect(QRectF(x + dx * r - 3, 18 + dy * r - 3, 6, 6), c.color(2, alpha, white=0.5))


# --- cómic: trama, líneas de velocidad y bocadillos de estallido ---

def _streak(c, i):
    """Línea de velocidad horizontal: punta a la izquierda, gorda a la derecha."""
    def draw(q):
        q.setPen(_pen(c.color(i, 0.85, black=0.7), 0.8))
        q.setBrush(c.color(i, 0.9, white=0.35))
        q.drawPolygon(QPolygonF([QPointF(127, 1), QPointF(1, 4), QPointF(127, 7)]))
    return _bake(c, ("streak", i % 3), 128, 8, draw)


def _spike(c):
    """Línea radial: ancha en el borde de la pantalla, en punta hacia dentro."""
    def draw(q):
        q.setPen(_pen(c.color(2, 0.85, black=0.7), 0.8))
        q.setBrush(c.color(2, 0.9, white=0.35))
        q.drawPolygon(QPolygonF([QPointF(0.5, 0), QPointF(4, 43), QPointF(7.5, 0)]))
    return _bake(c, "spike", 8, 44, draw)


def _burst(c, i):
    """Estallido de 10 puntas con contorno negro."""
    def draw(q):
        for scale, col, pen in ((1.0, c.color(i, 0.95, white=0.15), 3.0), (0.55, c.color(i + 1, 0.95, white=0.5), 1.2)):
            pts = []
            for k in range(20):
                r = scale * (26 if k % 2 == 0 else 13) * (0.85 + 0.3 * borde.noise(k, i))
                a = math.pi * k / 10
                pts.append(QPointF(32 + r * math.cos(a) * 1.05, 32 + r * math.sin(a) * 0.85))
            q.setPen(QPen(QColor(8, 6, 14), pen, Qt.SolidLine, Qt.RoundCap, Qt.MiterJoin))
            q.setBrush(col)
            q.drawPolygon(QPolygonF(pts))
    return _bake(c, ("burst", i % 3), 64, 64, draw)


def _panel_edge(c):
    """Marco negro de viñeta del drop (comic.py, a 12 fps): cuánto ha entrado, 0..1 (entra 0,12-0,40 s; sale
    tras HOLD)."""
    age = c.drop_age
    if not comic_fx.FREEZE <= age < comic_fx.DROP:
        return 0.0
    if age < comic_fx.HOLD:
        return min(1.0, (comic_fx.poses(age - comic_fx.FREEZE) + 1) / 3)
    return max(0.0, 1 - (comic_fx.poses(age - comic_fx.HOLD) + 1) / 5)


def comic(p, c):
    """Estribillo: trama de puntos al doble de densidad. Drop (comic.py): marco negro de viñeta de 8 px que entra a
    12 fps (0,12-0,40 s) y, en la cola, líneas de velocidad y estrellas desde arriba-centro."""
    base = _start(p, c)
    L = _period(c, 192)

    def tone(q):
        step = L / (12 if c.light else 24)
        for row, (d, r) in enumerate(((5, 3.6), (11.5, 2.8), (18, 1.9), (23.5, 1.1))):
            if c.light:
                r *= 1.3
            for k in range(-1, round(L / step) + 1):
                x = k * step + (step / 2 if row % 2 else 0)
                q.setBrush(c.color(0, 0.8 - 0.08 * row))
                q.drawEllipse(QPointF(x, d), r, r)
        q.fillRect(QRectF(0, 0, L, 3), QColor(8, 6, 14, 230))
        q.fillRect(QRectF(0, 3, L, 1.5), c.color(1, 0.8, white=0.4))
    pm = _bake(c, "tone", L, 28, tone)
    _tile(p, c, pm, L, 28)
    if c.chorus > 0.02:  # estribillo: segunda trama intercalada (más llena)
        _op(p, base, c.chorus)
        _tile(p, c, pm, L, 28, L / (24 if c.light else 48))
        _op(p, base)

    V = _period(c, 420)

    def speed(q):
        streak = _streak(c, 2)
        for k in range(-1, 2 if c.light else 3):
            s = k * V / (1 if c.light else 2)
            for j, (d, ln) in enumerate(((12, 110), (22, 70), (30, 44))):
                q.drawPixmap(QRectF(s + 37 * j - ln, d - (5.5 - j) / 2, ln, 5.5 - j), streak, QRectF(streak.rect()))
    age = c.drop_age
    a = max(0.0, min(1.0, (age - comic_fx.SNAP) / 0.08, (comic_fx.DROP - age) / 0.4))  # cola del drop
    _op(p, base, 1 - a)  # en la cola las sustituyen las del frente
    _tile(p, c, _bake(c, "speed", V, 34, speed), V, 34, c.now * 170)
    _op(p, base)
    if c.beat:  # líneas radiales
        k = c.ev.n_beats
        spike = _spike(c)
        for i, s in c.items(72 if c.light else 40):
            ln = c.beat * (18 + 26 * borde.noise(i, k))
            _put(p, spike, s, ln / 2, 8, ln)

    if a:  # velocidad en todo el borde y estrellas, a saltos de 12 fps como la escena
        t12 = comic_fx.poses(age - comic_fx.SNAP) * comic_fx.POSE
        front = _front(c, 0.6, t12)
        rush = _streak(c, 1)
        for i, s in c.items(150 if c.light else 80, 320):
            if _from_top(c, s) <= front:
                side = 1 if borde.dist(s, c.w / 2, c.P) >= 0 else -1
                d = 10 + 32 * borde.noise(i)
                x = s + side * t12 * 130
                ln = 60 + 70 * borde.noise(i, 1)
                _put(p, rush, x - side * ln / 2, d, ln, 6, a)
                if i % 3 == 0:
                    _put(p, _burst(c, i), x, 14 + 22 * borde.noise(i, 2), 34, 34, a)

    for n, a, x in _recent(c, c.ev.words, 0.7, 60):  # ¡pam!
        size = 62 * (0.4 + 0.6 * min(1.0, a / 0.05) + 0.25 * effects.env(a - 0.05, 0.05, 0.15))
        _put(p, _burst(c, n), x, 26, size, size, min(1.0, (0.7 - a) * 3.5))

    _vector(p, c)
    for n, a, x in _recent(c, c.ev.lines, 0.7, 260):  # viñeta que cruza
        x += 140 * _ease(a / 0.7) - 70
        alpha = effects.env(a, 0.08, 0.6)
        box = QPolygonF([QPointF(x - 120, 6), QPointF(x + 110, 3), QPointF(x + 130, 40), QPointF(x - 104, 36)])
        _op(p, base, alpha)
        p.setPen(Qt.NoPen)
        p.setBrush(c.color(n, 0.35, white=0.6))
        p.drawPolygon(box)
        p.setBrush(Qt.NoBrush)
        for col, width in ((QColor(8, 6, 14), 6.0), (c.color(n, white=0.5), 2.5)):
            p.setPen(QPen(col, width, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            p.drawPolygon(box)
    _op(p, base)
    p.setPen(Qt.NoPen)

    k = _panel_edge(c)
    if k:  # marco de viñeta: entra desde fuera de la pantalla
        y = 8 * k - 8
        p.fillRect(QRectF(c.s0 - 40, y, c.s1 - c.s0 + 80, 8), QColor(8, 6, 14))
        p.fillRect(QRectF(c.s0 - 40, y + 8, c.s1 - c.s0 + 80, 2), QColor(250, 248, 240, 220))


# --- holograma: rejilla en perspectiva, escaneo, anillos y haces ---

def hologram(p, c):
    """Estribillo: líneas de barrido que suben hacia el filo y conos tenues. Drop (hologram.signal): parpadeo, colapso
    a una raya (0,12-0,40 s) y reconstrucción desde el filo (0,40-1,15 s)."""
    sig = hologram_fx.signal(c.drop_age)
    light, ys, rebuilt, shift = sig[:4] if sig else (1.0, 1.0, 1.0, 0.0)
    _start(p, c, light)
    p.save()
    if sig:
        p.translate(shift, 2)
        p.scale(1, ys)  # colapso hacia la línea del filo (d = 2)
        p.translate(0, -2)
        if rebuilt < 1:
            p.setClipRect(QRectF(c.s0 - 200, -10, c.s1 - c.s0 + 400, 12 + 40 * rebuilt), Qt.IntersectClip)
    L = _period(c, 240)

    def grid(q):
        for d, a in ((2, 0.8), (7, 0.65), (14, 0.5), (23, 0.35), (33, 0.2)):
            if c.light and d in (7, 23):
                continue
            q.fillRect(QRectF(0, d, L, 2 if d == 2 else 1.2), c.color(0, 0.95 if d == 2 else a, white=0.25))
        n = 4 if c.light else 8
        for k in range(-2, n + 2):  # fugas: se abren al acercarse al centro de la pantalla
            x = k * L / n
            q.setPen(_pen(c.color(1, 0.8, white=0.2), 1.4))
            q.drawLine(QPointF(x, 1), QPointF(x + 18, 33))
            q.setPen(_pen(c.color(1, 0.55, white=0.2), 1.4))
            q.drawLine(QPointF(x + 18, 1), QPointF(x, 33))
    _tile(p, c, _bake(c, "grid", L, 36, grid), L, 36)

    def scan(q):
        for k in range(12):
            q.fillRect(QRectF(k * 4, 0, 4, 42), c.color(2, 0.03 * k, white=0.2))
        q.fillRect(QRectF(48, 0, 2.5, 42), c.color(2, 0.9, white=0.5))
    pm = _bake(c, "scan", 52, 42, scan)
    gap = _period(c, 640)
    off = (c.now * 60) % gap
    for _, s in borde.items(gap, c.s0 - off, c.s1 - off, c.P, 90):
        _put(p, pm, s + off, 21, 52, 42)
    if c.chorus > 0.02:  # estribillo: tres líneas de barrido que suben hacia el filo
        for k in range(3):
            u = (c.now / 1.2 + k / 3) % 1.0
            p.fillRect(QRectF(c.s0 - 10, 38 - 36 * u, c.s1 - c.s0 + 20, 1.6),
                       c.color(2, 0.75 * c.chorus * min(1.0, (1 - u) * 4), white=0.45))
    if c.line:  # escaneo rápido del verso
        t, k = c.ev.lines[-1]
        x = c.visible((borde.spot(k) * c.P + (c.now - t) * 900) % c.P, 90)
        if x is not None:
            _put(p, pm, x, 24, 110, 48, c.line)

    if c.ev.beats and c.beat:  # anillos elípticos que se abren
        age = c.now - c.ev.beats[-1][0]
        if age < 0.34:
            r = 18 + 70 * _ease(age / 0.34)

            def ring(q):
                q.setBrush(Qt.NoBrush)
                q.setPen(_pen(c.color(1, 0.9, white=0.35), 2.4))
                q.drawEllipse(QPointF(92, 28), 89, 25)
                if not c.light:
                    q.drawEllipse(QPointF(92, 28), 49, 14)
            pm = _bake(c, "ring", 184, 56, ring)
            for i, s in c.items(_period(c, 420 if c.light else 260), 110):
                _put(p, pm, s, 14, r * 184 / 89, r * 56 / 89, c.beat)

    def cone(q):
        for half, a in ((34, 0.16), (20, 0.18), (8, 0.25)):
            q.setBrush(c.color(2, a, white=0.3))
            q.drawPolygon(QPolygonF([QPointF(33, 0), QPointF(35, 0), QPointF(34 + half, 54), QPointF(34 - half, 54)]))
        q.setBrush(c.color(2, 0.6, white=0.4))
        q.drawEllipse(QPointF(34, 2), 9, 3)

    a = max(0.4 * c.chorus, _drop_a(c) if c.drop_age >= 0.4 else 0.0)
    if a > 0.02:  # conos por todo el marco: tenues en el estribillo, plenos al reconstruirse tras el drop
        for i, s in c.items(180 if c.light else 110):
            _put(p, _bake(c, "cone", 68, 54, cone), s, 27, 68, 54, a)

    for n, a, x in _recent(c, c.ev.words, 0.7, 60):  # haz con motas
        alpha = effects.env(a, 0.05, 0.65)
        for _ in range(2):  # más denso que los conos del momento fuerte
            _put(p, _bake(c, "cone", 68, 54, cone), x, 25, 76, 50, alpha)
        for k in range(3 if c.light else 6):
            u = min(1.0, a / 0.7 + borde.noise(n, k) * 0.3)
            mx = x + (borde.noise(n, k + 9) - 0.5) * 70 * (0.4 + u)
            p.fillRect(QRectF(mx - 2, 6 + 40 * u, 4, 2), c.color(k, alpha, white=0.5))
    p.restore()
    ray = hologram_fx.collapsed(c.drop_age)
    if ray:  # la raya de luz en la que queda todo durante el impacto
        p.fillRect(QRectF(c.s0 - 10, 0, c.s1 - c.s0 + 20, 7), c.color(2, 0.3 * ray, white=0.3))
        p.fillRect(QRectF(c.s0 - 10, 1.5, c.s1 - c.s0 + 20, 2.5), c.color(2, ray, white=0.7))


# --- tablero de fichas que voltean ---

TW, TH = 16, 24


def _flap(c, i):
    """Ficha: i = None oscura; 0..2 de color; 3..5 de color y encendida."""
    def draw(q):
        dark = i is None
        k = 0 if dark else i
        top = c.color(k, 0.72, black=0.72) if dark else c.color(k, 0.85, white=0.45 if i > 2 else 0.0)
        low = c.color(k, 0.72, black=0.82) if dark else c.color(k, 0.85, white=0.3 if i > 2 else 0.0,
                                                               black=0 if i > 2 else 0.25)
        q.setPen(_pen(QColor(0, 0, 0, 200), 1.0))
        q.setBrush(top)
        q.drawRoundedRect(QRectF(0.5, 0.5, TW - 1, TH - 1), 2.5, 2.5)
        q.fillRect(QRectF(1, TH / 2, TW - 2, TH / 2 - 1.5), low)
        q.fillRect(QRectF(0, TH / 2 - 0.8, TW, 1.6), QColor(0, 0, 0, 220))
        if not c.light:
            q.fillRect(QRectF(2, 1.5, TW - 4, 1.2), c.color(k, 0.8 if dark else 0.9, white=0.5))
            for x in (0, TW - 2):
                q.fillRect(QRectF(x, TH / 2 - 2.5, 2, 5), c.color(k, 0.8, white=0.25))
    return _bake(c, ("flap", i), TW, TH, draw)


def flap(p, c):
    """Estribillo: volteo lento de fichas sueltas al color encendido. Drop (como la onda Solari de flap.py): recogida
    −15 %, ola de izquierda a derecha de la pantalla (0,12-0,7 s) y rebote a media fuerza hasta 1,45 s."""
    _start(p, c, 1 - flap_fx.onda_dark(c.drop_age))
    n = max(1, round(c.P / (27 if c.light else 19)))
    step = c.P / n
    flips = {}  # ficha -> (avance del volteo 0..1, color nuevo)

    def turn(i, age, hold, col):
        """Voltea a `col` (0.18 s), aguanta y vuelve."""
        if 0 <= age < 0.18:
            flips[i % n] = (age / 0.18, None, col)
        elif 0.18 <= age < 0.18 + hold:
            flips[i % n] = (1.0, None, col)
        elif 0.18 + hold <= age < 0.36 + hold:
            flips[i % n] = ((age - 0.18 - hold) / 0.18, col, None)

    flips_per_beat = 3 + round(9 * c.lift)  # cuanto más fuerte la canción, más fichas voltea cada golpe
    for t, k in c.ev.beats:
        if c.now - t < 0.6:
            for j in range(flips_per_beat):
                turn(int(borde.spot(k * 8 + j) * n), c.now - t - 0.012 * j, 0.1, j % 3)
    for t, k in c.ev.lines:
        if c.now - t < 1.3:
            start = int(borde.spot(k) * n)
            for j in range(22):
                turn(start + j, c.now - t - 0.025 * j, 0.2, k % 3)
    for t, k, _ in c.ev.words:
        if c.now - t < 1.1:
            start = int(borde.spot(k) * n)
            for j in range(6):
                turn(start + j, c.now - t - 0.04 * j, 0.45, 3 + k % 3)
    pms = {col: _flap(c, col) for col in (None, 0, 1, 2, 3, 4, 5)}
    src = QRectF(pms[None].rect())
    for i in range(math.floor(c.s0 / step) - 1, math.ceil(c.s1 / step) + 1):
        k = i % n
        x = i * step
        base = (k // 8) % 3 if k % 8 == 3 else None
        if 0 <= c.drop_age < flap_fx.ONDA_END:
            xr = _screen_x(c, x) / c.w
            go = c.drop_age - 0.12 - 0.58 * xr  # ida: de izquierda a derecha
            back = c.drop_age - 0.72 - 0.35 * (1 - xr)  # rebote: de derecha a izquierda, la mitad de las fichas
            if 0 <= go < 0.66:
                turn(k, go, 0.3, 3 + k % 3)
            elif k % 2 and 0 <= back < 0.36:
                turn(k, back, 0.0, k % 3)
        f = flips.get(k)
        if f is None and c.chorus > 0.02 and borde.noise(k, 5) < 0.35 * c.chorus:  # estribillo: volteo lento
            t, lit = (c.now + 2.4 * borde.noise(k, 6)) % 2.4, 3 + k % 3
            f = ((t / 0.4, None, lit) if t < 0.4 else (1.0, None, lit) if t < 1.2
                 else ((t - 1.2) / 0.4, lit, None) if t < 1.6 else None)
        if f is None:
            p.drawPixmap(QRectF(x - TW / 2, 2, TW, TH), pms[base], src)
        else:
            u, old, new = f
            old, new = base if old is None else old, base if new is None else new
            h = max(2.0, TH * abs(math.cos(math.pi * u)))
            pop = 3 * math.sin(math.pi * u)  # la ficha se despega al girar
            p.drawPixmap(QRectF(x - TW / 2, 2 + (TH - h) / 2 + pop, TW, h), pms[old if u < 0.5 else new], src)


# --- jardín: hierba que se mece, flores que se abren ---

def _flower(c, i):
    def draw(q):
        q.translate(20, 20)
        q.setPen(_pen(c.color(i, 0.9, black=0.65), 1.2))
        q.setBrush(c.color(i, 0.95, white=0.25))
        for _ in range(6):
            q.drawEllipse(QRectF(-5.5, -18, 11, 17))
            q.rotate(60)
        q.setBrush(c.color(i + 1, white=0.5))
        q.drawEllipse(QPointF(0, 0), 5.5, 5.5)
    return _bake(c, ("flor", i % 3), 40, 40, draw)


def garden(p, c):
    """Estribillo: enredadera con flores que crece desde las cuatro esquinas. Drop (garden.py): recogida −15 % y
    floración que recorre el borde desde el centro de abajo (0,12-0,45 s)."""
    base = _start(p, c, 1 - garden_fx.drop_light(c.drop_age)[0])
    L = _period(c, 600)

    def grass(q):
        for layer in (0,) if c.light else (1, 0):
            sp = 12 if c.light else 6
            n = round(L / sp)
            paths = [QPainterPath(), QPainterPath()]
            for k in range(n):
                x = k * L / n + layer * 3
                h = 8 + 14 * borde.noise(k, layer) - layer * 2
                bend = (borde.noise(k, layer + 2) - 0.5) * 16
                for dx in (-L, 0, L):
                    path = paths[k % 2]
                    path.moveTo(x + dx - 2.4, 0)
                    path.quadTo(x + dx - 1, h * 0.6, x + dx + bend, h)
                    path.quadTo(x + dx + 1.5, h * 0.5, x + dx + 2.4, 0)
                    path.closeSubpath()
            for j, path in enumerate(paths):
                q.setPen(_pen(c.color(j, 0.6, black=0.6), 0.8) if not c.light else Qt.NoPen)
                q.setBrush(c.color(layer + j, 0.72 - 0.1 * layer, white=0.12 * j, black=0.25 * layer))
                q.drawPath(path)
            if not layer:  # tallos con capullo
                for k in range(7):
                    x = (k + 0.5) * L / 7
                    stem = QPainterPath(QPointF(x, 0))
                    stem.quadTo(x - 9, 16, x + 3, 27)
                    q.setBrush(Qt.NoBrush)
                    q.setPen(_pen(c.color(k, 0.75, black=0.2), 2.0))
                    q.drawPath(stem)
                    q.setPen(_pen(c.color(k, 0.8, black=0.65), 1.0))
                    q.setBrush(c.color(k + 1, 0.85, white=0.3))
                    q.drawEllipse(QPointF(x + 3, 28), 3.5, 5)
    sway = 1.5 + 6 * c.lift + 3 * c.beat  # la brisa arrecia con la canción
    _tile(p, c, _bake(c, "grass", L, 36, grass), L, 36, math.sin(c.now * 1.3) * sway)

    for t, k in list(c.ev.beats)[-3:]:  # polen que sube con la brisa
        age = c.now - t
        if age < 0.9:
            a = effects.env(age, 0.06, 0.84)
            for i, s in c.items(200 if c.light else 120):
                d = 18 + 28 * _ease(age / 0.9) * (0.4 + 0.6 * borde.noise(i, k))
                _put(p, c.sprite(2, 0.4), s + (borde.noise(i, k + 1) - 0.5) * 40 + 25 * age, d, 10, 10, a)

    V = _period(c, 540)
    wave = 6 * math.pi / V
    reach = c.chorus * 0.09 * c.P  # lo que ha crecido la enredadera a cada lado de cada esquina
    if reach > 4:
        corners = (0.0, c.w, c.w + c.h, 2 * c.w + c.h)

        def vine(q):
            path = QPainterPath(QPointF(-8, 12 + 10 * math.sin(-8 * wave)))
            for x in range(0, int(V) + 16, 8):
                path.lineTo(x, 12 + 10 * math.sin(x * wave))
            q.setBrush(Qt.NoBrush)
            for col, width in ((c.color(0, black=0.65), 5.0), (c.color(0, white=0.15), 2.8)):
                q.setPen(_pen(col, width))
                q.drawPath(path)
        pm = _bake(c, "vine", V, 26, vine)
        for s in corners:
            _tile(p, c, pm, V, 26, y=12, arc=(s, reach))
        for i, s in c.items(140 if c.light else 75):
            behind = reach - min(abs(borde.dist(s, k, c.P)) for k in corners)
            if behind > 0:
                size = 32 * _ease(behind / 250)
                _put(p, _flower(c, i), s, 24 + 10 * math.sin(s * wave), size, size)

    if 0 <= c.drop_age < garden_fx.DROP_LIFE:  # drop: floración desde el centro de abajo, por los dos lados
        bottom = 1.5 * c.w + c.h
        for i, s in c.items(110 if c.light else 60):
            delay = 0.12 + 0.33 * abs(borde.dist(s, bottom, c.P)) / (c.P / 2)
            b = garden_fx.drop_bloom(c.drop_age, delay)
            if b:
                size = 34 * b[0] * (0.8 + 0.4 * borde.noise(i, 31))
                _put(p, _flower(c, i), s, 14 + 16 * borde.noise(i, 32), size, size, b[1])

    _vector(p, c)  # tallos y pétalos se dibujan al vuelo
    for n, a, x in _recent(c, c.ev.words, 2.0, 60):  # flor que brota, se abre y se va
        grow = _ease(a / 0.25)
        fade = min(1.0, (2.0 - a) / 0.6)
        top = 6 + 30 * grow + 5 * borde.noise(n)
        sx = x + 3 * math.sin(c.now * 1.3 + n)
        _op(p, base, 0.9 * fade)
        p.setPen(_pen(c.color(0, black=0.2), 2.4))
        p.drawLine(QPointF(x, 2), QPointF(sx, top))
        p.setPen(Qt.NoPen)
        _op(p, base)
        size = 10 + 24 * _ease((a - 0.1) / 0.35)
        _put(p, _flower(c, n), sx, top, size, size, fade)

    for n, a, x in _recent(c, c.ev.lines, 1.6, 200):  # pétalos que caen
        alpha = min(1.0, a / 0.08) * min(1.0, (1.6 - a) / 0.6)
        for k in range(8 if c.light else 18):
            px = x + (borde.noise(n, k) - 0.5) * 340 + 40 * a + 8 * math.sin(a * 5 + k)
            d = 8 + 40 * min(1.0, a / 1.6 * (0.6 + borde.noise(n, k + 30)))
            p.setBrush(c.color(k, 0.85 * alpha, white=0.45))
            p.drawEllipse(QPointF(px, d), 4.5, 2.2 + 1.5 * math.sin(a * 6 + k))


# --- tormenta: nubes, lluvia fina y rayos quebrados ---

def _bolt(q, c, pts, core):
    """Rayo quebrado con halo y núcleo claro (solo al hornear)."""
    poly = QPolygonF(pts)
    q.setBrush(Qt.NoBrush)
    for col, width in ((c.color(1, 0.3, white=0.2), core * 4.5), (c.color(1, 0.9, black=0.35), core * 2),
                       (c.color(2, white=0.75), core)):
        if not (c.light and width > core * 4):
            q.setPen(_pen(col, width))
            q.drawPolyline(poly)


def _drop_bead(c, along):
    """Gota de agua sobre el cristal, alargada a lo largo del contorno (along) o hacia dentro."""
    def draw(q):
        q.setBrush(c.color(2, 0.55, white=0.55))
        q.drawEllipse(QRectF(3, 1, 6, 12))
        q.setBrush(QColor(255, 255, 255, 220))
        q.drawEllipse(QRectF(4.5, 3, 2, 3))
        q.fillRect(QRectF(5, 0, 2, 2), c.color(2, 0.25, white=0.6))  # estela
    pm = _bake(c, "bead", 12, 14, draw)
    if not along:
        return pm, 12, 14
    t = c.cache.get("bead_s")
    if t is None:
        t = c.cache["bead_s"] = pm.transformed(QTransform().rotate(-90))
    return t, 14, 12


def _slide(c, s, u):
    """(s, d, a lo largo) de una gota que resbala pantalla abajo, u = 0..1 de su recorrido."""
    run = 80 * u * u  # se acelera al resbalar
    s %= c.P
    if s < c.w:  # arriba: hacia dentro
        return s, 6 + 0.35 * run, False
    if s < c.w + c.h:  # derecha: s crece hacia abajo
        return s + run, None, True
    if s < 2 * c.w + c.h:  # abajo: hacia el filo
        return s, 34 - 0.35 * run, False
    return s - run, None, True  # izquierda: s crece hacia arriba


def storm(p, c):
    """Estribillo: gotas que resbalan pantalla abajo. Drop (storm.signature): el borde de arriba se ilumina 2
    fotogramas, tres rayos escalonados y una franja negra abajo mientras dura la silueta (~0,9 s)."""
    base = _start(p, c)
    z = storm_fx.signature(c.drop_age)
    L = _period(c, 640)

    def clouds(q):
        for layer in (0,) if c.light else (1, 0):
            n = 14 if c.light else 22
            for dy, col in ((2.0, c.color(1, 0.7, white=0.25)), (0.0, c.color(1 if c.light else layer, 0.72, black=0.55 + 0.15 * layer))):
                q.setBrush(col)
                path = QPainterPath()
                path.setFillRule(Qt.WindingFill)
                for k in range(n):
                    x = (k + borde.noise(k, layer)) * L / n
                    rx = (26 if c.light else 18) + 16 * borde.noise(k, layer + 3)
                    ry = 7 + 9 * borde.noise(k, layer + 5) + 4 * layer
                    for dx in (-L, 0, L):
                        path.addEllipse(QPointF(x + dx, dy + 1), rx, ry)
                q.drawPath(path)
    RL, fall = _period(c, 200), 22

    def rain(q):
        q.setPen(_pen(c.color(2, 0.75, white=0.35), 1.2))
        for k in range(10 if c.light else 22):
            x, y = borde.noise(k, 7) * RL, borde.noise(k, 8) * fall
            for j in range(-1, 3):
                q.drawLine(QPointF(x, y + j * fall), QPointF(x - 3, y + j * fall + 8))
    pm = _bake(c, "rain", RL, fall * 2, rain)

    def falling(off_s, speed, alpha):
        off = (c.now * speed) % fall
        src = QRectF(0, (fall - off) * c.dpr, pm.width(), 28 * c.dpr)
        k = math.floor((c.s0 - off_s % RL) / RL)
        _op(p, base, alpha)
        while k * RL + off_s % RL < c.s1:
            p.drawPixmap(QRectF(k * RL + off_s % RL, 17, RL, 28), pm, src)
            k += 1
        _op(p, base)

    falling(0, 55, 0.85)  # la base ya se apaga en el final (_life)
    pour = max(c.beat, 0.8 * c.chorus)
    if pour > 0.01:  # arrecia con el golpe; en el estribillo, aguacero
        falling(RL / 2, 55, pour)
    _tile(p, c, _bake(c, "clouds", L, 30, clouds), L, 30, -c.now * 13)

    for n, a, x in _recent(c, c.ev.lines, 0.7, 120):  # resplandor dentro de la nube
        _put(p, c.sprite(1, 0.2), x, 8, 150, 150, 0.55 * effects.env(a, 0.08, 0.6))

    if c.chorus > 0.02:  # estribillo: gotas que resbalan por el cristal
        for i, s in c.items(110 if c.light else 60, 100):
            u = (c.now * (0.35 + 0.3 * borde.noise(i, 41)) + borde.noise(i, 40)) % 1.0
            x, d, along = _slide(c, s, u)
            pm, w, h = _drop_bead(c, along)
            _put(p, pm, x, 10 + 24 * borde.noise(i, 42) if d is None else d, 1.4 * w, 1.4 * h,
                 c.chorus * min(1.0, u * 8, (1 - u) * 4))

    B = _period(c, 640)

    def jagged(k):  # rayo sin fin: tesela periódica
        def draw(q):
            m = round(B / 16)
            _bolt(q, c, [QPointF(j * B / m, 15 + (borde.noise(j % m, 11 + k) - 0.5) * 20) for j in range(-1, m + 2)],
                  2.6 - 0.5 * k)
        return _bake(c, ("jag", k), B, 30, draw)

    def spark(q):
        _bolt(q, c, [QPointF(6 + j * 15, 12 + (borde.noise(j, 4) - 0.5) * 16) for j in range(7)], 1.3)
    pm = _bake(c, "spark", 102, 24, spark)
    gap = _period(c, 900)
    off = (c.now * 90) % gap
    for _, s in borde.items(gap, c.s0 - off, c.s1 - off, c.P, 130):  # chispas lentas bajo las nubes
        _put(p, pm, s + off, 20, 102, 24, 0.25 + 0.6 * c.lift)

    age = c.drop_age - 0.12  # los rayos salen en el impacto, tras la recogida
    if 0 <= age < 1.2:  # tres rayos escalonados (storm.DROP_AT), un solo fundido
        _op(p, base, effects.env(age, 0.05, 1.1))
        for k in range(2 if c.light else 3):
            front = _front(c, 0.7, age - storm_fx.DROP_AT[k])
            _tile(p, c, jagged(k), B, 30, k * 137, y=13 * k - 3, arc=(c.w / 2, front))
        _op(p, base)
    top = _edge_span(c, 0, c.w)
    if z["flash"] and top:  # el borde de arriba se ilumina 2 fotogramas (≤ 0,18)
        p.fillRect(QRectF(top[0], 0, top[1] - top[0], c.T), c.color(2, z["flash"], white=0.85))
    low = _edge_span(c, c.w + c.h, 2 * c.w + c.h)
    if z["sil"] and low:  # silueta: franja negra abajo con la claridad detrás
        p.fillRect(QRectF(low[0], 0, low[1] - low[0], 16), QColor(0, 0, 0, round(235 * z["sil"])))
        p.fillRect(QRectF(low[0], 16, low[1] - low[0], 2), c.color(2, 0.6 * z["back"], white=0.6))

    def short(v):
        def draw(q):
            pts = [QPointF(10 + j * 9 + (borde.noise(v, j) - 0.5) * 16, 6 + j * 6.5) for j in range(7)]
            _bolt(q, c, pts, 2.0)
            _bolt(q, c, [pts[3], pts[3] + QPointF(-8, 9), pts[3] + QPointF(-4, 17)], 1.2)
        return _bake(c, ("short", v), 80, 56, draw)

    for n, a, x in _recent(c, c.ev.words, 0.55, 80):  # rayo corto
        _put(p, short(n % 4), x, 28, 80, 56, 0.9 * effects.env(a, 0.05, 0.5))


# --- bordado: tela, pespunte doble, cruces y flores ---

def _stitches(p, c, lines, i, width=2.6, alpha=0.95, col=None):
    """Puntadas en lote: sombra y hebra (del color i de la carátula o de `col`)."""
    if not lines:
        return
    if not c.light:
        p.setPen(_pen(QColor(0, 0, 0, round(150 * alpha)), width + 0.6))
        p.drawLines([ln.translated(1.2, 1.5) for ln in lines])
    p.setPen(_pen(col or c.color(i, alpha, white=0.2), width))
    p.drawLines(lines)
    p.setPen(Qt.NoPen)


def _bloom(c, i, stage):
    """Flor bordada cosida hasta `stage` de 6 pétalos."""
    def draw(q):
        for k in range(stage):
            a = math.pi * k / 3 + 0.3
            for j in (-0.32, 0.0, 0.32):
                line = QLineF(20 + 4 * math.cos(a), 20 + 4 * math.sin(a),
                              20 + (17 - 14 * j * j) * math.cos(a + j), 20 + (17 - 14 * j * j) * math.sin(a + j))
                q.setPen(_pen(QColor(0, 0, 0, 150), 3.2))
                q.drawLine(line.translated(1, 1.4))
                q.setPen(_pen(c.color(i, white=0.3 if j else 0.1), 2.4))
                q.drawLine(line)
        if stage == 6:
            q.setPen(_pen(c.color(i + 1, white=0.6), 6))
            q.drawPoint(QPointF(20, 20))
    return _bake(c, ("bloom", i % 3, stage), 40, 40, draw)


def _needle(p, tip):
    """Aguja con su ojo, clavada en `tip`."""
    eye = tip + QPointF(16, -13)
    for col, width in ((QColor(20, 20, 26), 4.0), (QColor(225, 228, 235), 2.0)):
        p.setPen(_pen(col, width))
        p.drawLine(tip, eye)
    p.setPen(_pen(QColor(20, 20, 26), 1.2))
    p.drawLine(eye - QPointF(4, -3.2), eye - QPointF(1.5, -1.2))
    p.setPen(Qt.NoPen)


def stitch(p, c):
    """Estribillo: pespunte discontinuo que avanza y flores bordadas. Drop (stitch.drop_sewn): la aguja se clava
    arriba-centro y cose un pespunte dorado por todo el perímetro en sentido horario (0,12 s + 0,6 s); luego brotan
    las flores."""
    base = _start(p, c)
    L = _period(c, 640)
    m = round(L / 16)

    def stitches(i, d):
        return [QLineF(k * L / m + 3, d, k * L / m + 13, d) for k in range(-1, m + 1)]

    def cloth(q):
        q.fillRect(QRectF(0, 0, L, 30), c.color(0, 0.17))
        q.fillRect(QRectF(0, 30, L, 1.2), c.color(0, 0.4, black=0.3))
        _stitches(q, c, stitches(0, 6), 0)
    _tile(p, c, _bake(c, "cloth", L, 32, cloth), L, 32)

    def seam(i):
        return _bake(c, ("seam", i), L, 9, lambda q: _stitches(q, c, stitches(i, 4), i))

    # segunda costura: cambia de color avanzando en cada verso
    k = c.ev.n_lines
    if c.ev.lines:
        start, reach = borde.spot(k) * c.P, _ease((c.now - c.ev.lines[-1][0]) / 0.68) * c.P / 2
    else:
        start, reach = 0.0, c.P / 2
    _tile(p, c, seam(1 + k % 2), L, 9, 8, y=19, arc=(start, reach))
    if reach < c.P / 2:
        _tile(p, c, seam(1 + (k - 1) % 2), L, 9, 8, y=19, arc=(start + c.P / 2, c.P / 2 - reach))
    if c.chorus > 0.02:  # estribillo: pespunte discontinuo que avanza
        _op(p, base, c.chorus)
        _tile(p, c, seam(0), L, 9, c.now * 32, y=26)
        _op(p, base)

    def cross(q):
        _stitches(q, c, [QLineF(3, 3, 13, 13), QLineF(3, 13, 13, 3)], 2, 2.8)
    pm = _bake(c, "cross", 16, 16, cross)
    size = 16 * (0.8 + 0.4 * c.lift + 0.4 * c.beat)  # las cruces engordan con la canción
    sewn_at = stitch_fx.PRICK + stitch_fx.SEW_RUN  # las flores brotan al tensarse el hilo
    bloom = min(1.0, (c.drop_age - sewn_at) / 0.15, (stitch_fx.DROP_LIFE + 0.5 - c.drop_age) / 0.5)
    a = max(0.5 * c.chorus, bloom, 0.0)
    front = c.P / 2 if c.chorus > 0.02 else _front(c, 0.8, c.drop_age - sewn_at)
    for i, s in c.items(110 if c.light else 60):
        _put(p, pm, s, 14.5, size, size, 1 - a if a and _from_top(c, s) <= front else 1.0)  # ahí van las flores

    if a:  # flores que se van cosiendo desde arriba-centro
        for i, s in c.items(200 if c.light else 120):
            behind = front - _from_top(c, s)
            if behind > 0:
                _put(p, _bloom(c, i, min(6, 1 + int(behind / 60))), s, 24, 46, 46, a)

    glow = stitch_fx.drop_glow(c.drop_age)
    sewn = stitch_fx.drop_sewn(c.drop_age)
    if glow and sewn:  # pespunte dorado desde arriba-centro, en sentido horario (s crece)
        gold = QColor(*stitch_fx.GOLD)
        pm = _bake(c, "gold", L, 9, lambda q: _stitches(q, c, stitches(0, 4), 0, 3.0, col=gold))
        _op(p, base, glow)
        _tile(p, c, pm, L, 9, 0, y=12, arc=(c.w / 2 + sewn * c.P / 2, sewn * c.P / 2))
        _op(p, base)
    if stitch_fx.drop_flash(c.drop_age):  # destello donde se clava la aguja (≤ 0,18, 2 fotogramas)
        _put(p, c.sprite(2, 0.7), c.w / 2, 16, 90, 90, stitch_fx.drop_flash(c.drop_age))

    _vector(p, c)
    nd = stitch_fx.drop_needle(c.drop_age)
    if nd:  # la aguja del drop: se clava y recorre el contorno
        x = c.visible(c.w / 2 + nd[0] * c.P, 40)
        if x is not None:
            _op(p, base, nd[2])
            _needle(p, QPointF(x, 22 - 6 * nd[1]))
            _op(p, base)
    for w, a, x in _recent(c, c.ev.words, 1.0, 150):  # tramo que se cose en vivo, con su aguja
        fade = min(1.0, a / 0.05) * min(1.0, (1.0 - a) / 0.35)
        reach = 130 * _ease(a / 0.45)
        pts = [(x + j * 11, 33 if j % 2 else 45) for j in range(int(reach // 11) + 1)]
        last = pts[-1]
        tip = (x + reach, last[1] + (45 - 33 if last[1] == 33 else 33 - 45) * (reach % 11) / 11)
        pts.append(tip)
        _op(p, base, fade)
        _stitches(p, c, [QLineF(*u, *v) for u, v in zip(pts, pts[1:])], w, 2.8)
        if a < 0.6:
            _needle(p, QPointF(*tip))
        _op(p, base)


BORDERS = {"marquee": (marquee, 0.4), "arcade": (arcade, 0.35), "comic": (comic, 0.35), "hologram": (hologram, 0.45),
           "flap": (flap, 0.3), "garden": (garden, 0.35), "storm": (storm, 0.45), "stitch": (stitch, 0.3)}

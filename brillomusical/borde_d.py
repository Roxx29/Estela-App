"""Bordes por estilo, grupo D: eclipse, lantern, laser, ransom, frost, noir, prism, blueprint, tunnel, chrome (ver el contrato en borde_view.py).

Coordenadas: x = s (a lo largo del contorno), y = d (hacia dentro). Lo fijo va horneado en c.cache.
Cada estilo es dueño de su sección (entre sus marcadores); los comunes de arriba son compartidos: no tocarlos.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient

from . import borde, effects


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
    """Sprite centrado en (x, y)."""
    if alpha < 0.99:
        p.setOpacity(max(0.0, alpha))
    p.drawPixmap(QRectF(x - w / 2, y - h / 2, w, h), pm, QRectF(0, 0, pm.width(), pm.height()))
    if alpha < 0.99:
        p.setOpacity(1.0)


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


def _ease(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


def _pen(col, width, cap=Qt.RoundCap):
    return QPen(col, width, Qt.SolidLine, cap, Qt.RoundJoin)


def _corners(c):
    """s de las 4 esquinas: arriba-izquierda, arriba-derecha, abajo-derecha, abajo-izquierda."""
    return (0.0, c.w, c.w + c.h, 2 * c.w + c.h)


def _spun(p, pm, x, y, size, deg, alpha=1.0):
    """Sprite cuadrado centrado en (x, y), girado `deg` grados."""
    p.save()
    p.translate(x, y)
    p.rotate(deg)
    _put(p, pm, 0, 0, size, size, alpha)
    p.restore()


# === eclipse: inicio ===

from . import eclipse as _ecl_mod  # noqa: E402  (tiempos del drop)


def _eclipse_crescent(c, n=96):
    """Arco de luz en forma de creciente (512×T): fino en las puntas, núcleo casi blanco y resplandor hacia dentro."""
    def draw(q):
        layers = ((38, 0.2, 0.0), (21, 0.4, 0.15), (9, 0.75, 0.35), (3.2, 1.0, 0.8))
        for thick, a, white in layers[1:] if c.light else layers:
            pts = [QPointF(512 * k / n, 0.5) for k in range(n + 1)]
            pts += [QPointF(512 * k / n, 0.5 + thick * math.sin(math.pi * k / n) ** 1.4) for k in range(n, -1, -1)]
            q.setBrush(c.color(0, a, white=white))
            q.drawPolygon(QPolygonF(pts))
    return _bake(c, "ecl_arc", 512, c.T, draw)


def _eclipse_ring(c):
    """Corona pequeña: aro suave (64×64)."""
    def draw(q):
        g = QRadialGradient(QPointF(32, 32), 32)
        g.setColorAt(0.0, c.color(0, 0.0))
        g.setColorAt(0.45, c.color(0, 0.0))
        g.setColorAt(0.62, c.color(0, 0.95, white=0.5))
        g.setColorAt(0.75, c.color(0, 0.4))
        g.setColorAt(1.0, c.color(0, 0.0))
        q.setBrush(g)
        q.drawEllipse(QPointF(32, 32), 32, 32)
    return _bake(c, "ecl_ring", 64, 64, draw)


def _eclipse_diamond(c):
    """Destello con rayos cortos (64×64)."""
    def draw(q):
        g = QRadialGradient(QPointF(32, 32), 32)
        g.setColorAt(0, QColor(255, 255, 255))
        g.setColorAt(0.15, QColor(255, 255, 255, 220))
        g.setColorAt(0.4, c.color(0, 0.35, white=0.5))
        g.setColorAt(1, c.color(0, 0.0))
        q.setBrush(g)
        q.drawEllipse(QPointF(32, 32), 32, 32)
        for k in range(8):
            ang, reach = k * math.pi / 4, 31 if k % 2 == 0 else 16
            q.setBrush(QColor(255, 255, 255, 220))
            q.drawPolygon(QPolygonF([QPointF(32 + 1.5 * math.cos(ang + 1.57), 32 + 1.5 * math.sin(ang + 1.57)),
                                     QPointF(32 + reach * math.cos(ang), 32 + reach * math.sin(ang)),
                                     QPointF(32 + 1.5 * math.cos(ang - 1.57), 32 + 1.5 * math.sin(ang - 1.57))]))
    return _bake(c, "ecl_diamond", 64, 64, draw)


def eclipse(p, c):
    """Eclipse: un arco de luz fino recorre el marco como el borde del sol; cada palabra enciende un punto de corona.
    Estribillo: dos coronas y brillo de corona en las esquinas. Drop (eclipse.drop): la corona se recoge y se abre,
    destella el diamante arriba a la derecha y un barrido de luz cruza el lado de abajo en 1,4 s."""
    _blit(p)
    L = _period(c, 300)

    def limb(q):  # borde oscuro del disco: una línea tenue fija
        q.fillRect(QRectF(0, 0, L, 1.2), c.color(0, 0.28, white=0.2))
    _tile(p, c, _bake(c, "ecl_limb", L, 2, limb), L, 2)

    z = _ecl_mod.drop(c.drop_age)
    life = (0.45 + 0.55 * min(1.0, c.lift / 0.6)) * z["dim"]  # el final apaga la luz; la recogida la baja un 15 %
    arc = _eclipse_crescent(c)
    A = min((0.18 + 0.16 * c.lift) * c.P, 1100) * z["scale"]  # el arco crece con la canción y con la corona del drop
    head = (c.now * c.P / 26) % c.P  # una vuelta cada 26 s
    thick = c.T * min(1.5, (1 + 0.7 * c.beat) * z["scale"])
    for k, share in ((0, 1.0), (0.5, 0.45 + 0.4 * c.chorus)):  # el arco y, enfrente, otra corona (llena en el estribillo)
        x = c.visible((head + k * c.P) % c.P, A / 2 + 10)
        if x is not None:
            p.setOpacity(min(1.0, share * (0.8 + 0.2 * c.beat) * life))
            p.drawPixmap(QRectF(x - A / 2, 0, A, thick), arc, QRectF(0, 0, arc.width(), arc.height()))
            p.setOpacity(1.0)

    ring = _eclipse_ring(c)
    if c.chorus > 0.01:  # estribillo: brillo de corona en las cuatro esquinas
        for k in _corners(c):
            x = c.visible(k, 80)
            if x is not None:
                c.dot(p, x, 0, 110, 0, 0.35 * c.chorus * life, white=0.3)
                _put(p, ring, x, 0, 210, 210, 0.7 * c.chorus * life)
    for _, age, x in _recent(c, c.ev.words, 0.8, 50):  # cada palabra: un punto de corona que se abre
        e = effects.env(age, 0.05, 0.75)
        r = 10 + 16 * _ease(age / 0.8)
        _put(p, ring, x, 6 + r * 0.4, 2 * r, 2 * r, e)
        c.dot(p, x, 3, 5 + 4 * e, 0, e, white=0.6)

    if z["flare"] > 0.01:  # anillo de diamante arriba a la derecha
        x = c.visible(c.w - 110, 60)
        if x is not None:
            s = 96 * z["flare_s"]
            _put(p, ring, x, 6, 1.5 * s, 1.5 * s, z["flare"])
            _put(p, _eclipse_diamond(c), x, 6, s, s, z["flare"])
    if 0 < z["sweep"] < 1 and z["rays"] > 0.01:  # barrido del lado de abajo, de izquierda a derecha
        left = 2 * c.w + c.h
        s = left - z["sweep"] * c.w
        if c.visible(s, 300) is not None:
            p.setOpacity(0.55 * z["rays"])
            p.fillRect(QRectF(s, 0, left - s, 2.4), c.color(0, white=0.6))  # lo ya barrido queda encendido
            p.setOpacity(z["rays"])
            p.drawPixmap(QRectF(s - 200, 0, 400, c.T * 1.2), arc, QRectF(0, 0, arc.width(), arc.height()))
            p.setOpacity(1.0)

# === eclipse: fin ===


# === lantern: inicio ===

# --- farolillos: brasas y farolillos diminutos que suben por los laterales ---


from . import lantern as _lan_mod  # noqa: E402  (tiempos del drop y tonos)

_LANTERN_WARM = (255, 168, 72)


def _lantern_tone(c, k=0, f=0.35):
    """Luz de vela teñida con el color k de la carátula."""
    return tuple(round(a + (b - a) * f) for a, b in zip(_LANTERN_WARM, c.cols[k % 3]))


def _lantern_ember(c):
    def draw(q):
        g = QRadialGradient(QPointF(8, 8), 8)
        g.setColorAt(0, QColor(255, 250, 230))
        g.setColorAt(0.3, QColor(*_lantern_tone(c), 230))
        g.setColorAt(1, QColor(*_lantern_tone(c), 0))
        q.setBrush(g)
        q.drawEllipse(QRectF(0, 0, 16, 16))
    return _bake(c, "lantern_ember", 16, 16, draw)


def _lantern_small(c, k):
    """Farolillo diminuto con su luz (20×26), en el tono k."""
    def draw(q):
        tone = _lantern_tone(c, k)
        g = QRadialGradient(QPointF(10, 14), 10)
        g.setColorAt(0, QColor(*tone, 150))
        g.setColorAt(1, QColor(*tone, 0))
        q.setBrush(g)
        q.drawEllipse(QRectF(0, 3, 20, 22))
        q.setBrush(QColor(*(round(v * 0.8) for v in tone)))
        q.drawRoundedRect(QRectF(6, 8, 8, 11), 3, 3.5)
        q.setBrush(QColor(255, 236, 200))
        q.drawEllipse(QRectF(8, 13, 4, 5))
        q.setBrush(QColor(40, 24, 18))
        q.drawRect(QRectF(7, 7, 6, 1.6))
    return _bake(c, ("lantern_small", k), 20, 26, draw)


def _lantern_side(c, v, left):
    """s del lateral (izquierdo o derecho) a una altura v (0 abajo, 1 arriba)."""
    return 2 * c.w + c.h + c.h * v if left else c.w + c.h * (1 - v)


def _lantern_up(c, s, d, rise):
    """(s, d) de algo que sube `rise` px en pantalla desde (s, d) del contorno."""
    s %= c.P
    if s < c.w:  # arriba: sube hacia el borde de la pantalla
        return s, d - rise
    if s < c.w + c.h:  # derecha: s crece hacia abajo
        return s - rise, d
    if s < 2 * c.w + c.h:  # abajo: hacia dentro es hacia arriba
        return s, d + rise
    return s + rise, d  # izquierda: s crece hacia arriba


def _lantern_amber(c, L):
    """Tesela del calor del drop: ámbar desde el borde de fuera (más rojo con carátulas verdes, sin caqui)."""
    rgb = (255, 96, 40) if 70 <= _lan_mod.hue(c.cols[0]) <= 170 else _lan_mod.AMBER

    def draw(q):
        g = QLinearGradient(0, 0, 0, c.T)
        g.setColorAt(0, QColor(*rgb, 160))
        g.setColorAt(0.35, QColor(*rgb, 70))
        g.setColorAt(1, QColor(*rgb, 0))
        q.fillRect(QRectF(0, 0, L, c.T), g)
    return _bake(c, ("lantern_amber", round(L, 2)), L, c.T, draw)


def lantern(p, c):
    """Farolillos: brasas y farolillos suben por los laterales; cada palabra suelta uno. Estribillo: más farolillos
    por los lados. Drop (lantern.drop_fx): se recoge, se suelta una bandada y el marco se calienta a ámbar."""
    _blit(p)
    ember, now = _lantern_ember(c), c.now
    dim, _, river, amber = _lan_mod.drop_fx(c.drop_age)
    if amber > 0.01:  # el calor del drop, debajo de todo
        L = _period(c, 400)
        p.setOpacity(amber)
        _tile(p, c, _lantern_amber(c, L), L, c.T)
        p.setOpacity(1.0)
    boost = (1 + 0.9 * c.beat + 0.8 * river) * (1 - dim)
    n = round((14 if c.light else 26) * (0.5 + 0.6 * c.lift))  # más brasas cuanto más fuerte la canción
    extra = (4 if c.light else 8) * c.chorus  # estribillo: farolillos de más por los lados, que entran por opacidad
    for left in (False, True):  # brasas por los laterales
        for k in range(n):
            j = k + 100 * left
            nz, sp = borde.noise(j), 0.05 + 0.06 * borde.noise(j, 2)
            v = (nz + sp * now) % 1.0
            x = c.visible(_lantern_side(c, v, left), 12)
            if x is None:
                continue
            d = c.T * (0.12 + 0.55 * borde.noise(j, 1)) + 4 * math.sin(now * 1.7 + j)
            a = min(1.0, v / 0.15, (1 - v) / 0.3) * (0.45 + 0.35 * borde.noise(j, 3)) * boost
            r = (1.6 + 2.2 * borde.noise(j, 4)) * (1 + 0.35 * c.beat)
            _put(p, ember, x, d, 4 * r, 4 * r, min(1.0, a))
        base = 3 if c.light else 6
        for k in range(base + math.ceil(extra)):  # y farolillos, más despacio
            j = k + 50 + 100 * left
            v = (borde.noise(j) + (0.025 + 0.01 * (k >= base)) * now) % 1.0
            x = c.visible(_lantern_side(c, v, left), 20)
            if x is None:
                continue
            d = c.T * (0.3 + 0.4 * borde.noise(j, 1)) + 3 * math.sin(now * 0.9 + j)
            a = min(1.0, v / 0.15, (1 - v) / 0.3) * (0.7 + 0.3 * c.beat) * (1 - dim)
            if k >= base:
                a *= max(0.0, min(1.0, extra - (k - base)))
            _put(p, _lantern_small(c, k), x, d, 15, 19.5, a)
    for n_, age, x0 in _recent(c, c.ev.words, 1.6, 80):  # cada palabra suelta uno
        s, d = _lantern_up(c, x0, c.T * 0.75, 70 * age)
        x = c.visible(s, 20)
        if x is not None and -12 < d < c.T + 12:
            a = min(1.0, age / 0.08) * min(1.0, (1.6 - age) / 0.6)
            _put(p, _lantern_small(c, n_), x + 5 * math.sin(age * 4 + n_), d, 18, 23.4, a)
    a = _drop_a(c)
    if a > 0.01 and c.drop_age > _lan_mod.GATHER:  # impacto: se suelta una bandada desde arriba por todo el contorno
        front = _front(c, age=c.drop_age - _lan_mod.GATHER)
        for i, s0 in c.items(55 if c.light else 34, 30):
            off = _from_top(c, s0)
            if off > front:
                continue
            age = c.drop_age - _lan_mod.GATHER - off / (c.P / 2) * 1.2
            s, d = _lantern_up(c, s0, c.T * (0.55 + 0.35 * borde.noise(i, 5)), 45 * age * (0.6 + borde.noise(i, 6)))
            x = c.visible(s, 20)
            if x is not None and -12 < d < c.T + 12:
                _put(p, _lantern_small(c, i), x, d, 14, 18.2, a)

# === lantern: fin ===


# === laser: inicio ===

from . import laser as _laser_mod  # noqa: E402  (tiempos del abanico del drop)

_LASER_SPEED, _LASER_JUMP, _LASER_TRAIL, _LASER_D = 240.0, 380.0, 320.0, 6.0  # px/s, px por golpe, px, carril


def _laser_trail(c):
    """Estela: degradado a lo largo con núcleo fino (se estira al pintarla)."""
    def draw(q):
        for k in range(32):
            a = (k / 31) ** 2
            q.fillRect(QRectF(k * 8, 5, 8, 6), c.color(0, 0.35 * a))
            q.fillRect(QRectF(k * 8, 7, 8, 2), c.color(0, a, white=0.45))
    return _bake(c, "laser_trail", 256, 16, draw)


def _laser_star(c, i):
    """Destello de cuatro puntas del color i."""
    def draw(q):
        q.drawPixmap(QRectF(16, 16, 32, 32), c.sprite(i, 0.3), QRectF(0, 0, 64, 64))
        for w, a in ((5, 0.35), (2, 1.0)):
            q.fillRect(QRectF(0, 32 - w / 2, 64, w), c.color(i, a, white=0.5))
            q.fillRect(QRectF(32 - w / 2, 8, w, 48), c.color(i, a * 0.8, white=0.5))
    return _bake(c, ("laser_star", i), 64, 64, draw)


def laser(p, c):
    """Láser: un punto recorre el marco dejando estela; salta con el golpe; cada palabra, un destello.
    Estribillo: más haces finos corren por el borde. Drop (laser.jarre): un abanico de haces sale de las dos
    esquinas de abajo, se abre y se apaga con el momento firma."""
    _blit(p)
    L = _period(c, 256)

    def rail(q):  # carril tenue por donde corre el punto
        q.fillRect(QRectF(0, _LASER_D - 0.6, L, 1.2), c.color(0, 0.22))
        for x in (0, L / 2):
            q.fillRect(QRectF(x, _LASER_D - 2, 1.2, 4), c.color(1, 0.35))
    _tile(p, c, _bake(c, "laser_rail", L, 12, rail), L, 12)

    if c.chorus > 0.01:  # estribillo: el carril se enciende a media luz
        def hot(q):
            q.fillRect(QRectF(0, _LASER_D - 4, L, 8), c.color(0, 0.3))
            q.fillRect(QRectF(0, _LASER_D - 1, L, 2), c.color(0, 1.0, white=0.6))
        p.setOpacity(0.4 * c.chorus)
        _tile(p, c, _bake(c, "laser_hot", L, 12, hot), L, 12)
        p.setOpacity(1.0)

    jump, u = 0.0, 1.0
    if c.ev.beats:
        t, n = c.ev.beats[-1]
        u = max(0.0, min(1.0, (c.now - t) / 0.14))
        jump = _LASER_JUMP * (n - 1 + _ease(u))
    trail = _laser_trail(c)
    base = 1 if c.light else 2
    heads = base * 2 if c.chorus > 0.01 else base  # estribillo: el doble de haces, los nuevos entran por opacidad
    stretch = _LASER_JUMP * _ease(u) * (1 - u)  # al saltar, la estela se alarga (rastro del salto)
    for k in range(heads):
        s = (c.now * _LASER_SPEED * (1 + 0.3 * (k >= base)) + jump + k * c.P / heads) % c.P
        length = _LASER_TRAIL * (0.6 if c.light else 1.0) * (0.55 + 0.8 * c.lift) + stretch  # estela más larga a tope
        x = c.visible(s, length + 30)
        if x is None:
            continue
        a = c.chorus if k >= base else 1.0
        p.setOpacity(a)
        p.drawPixmap(QRectF(x - length, _LASER_D - 8, length, 16), trail, QRectF(0, 0, trail.width(), trail.height()))
        p.setOpacity(1.0)
        c.dot(p, x, _LASER_D, 7 + 9 * c.beat, k % 3, a, 0.5)

    _, opening, swing, _, fan_a = _laser_mod.jarre(c.drop_age)
    if fan_a > 0.01:  # drop: abanico desde las dos esquinas de abajo, por los dos lados de cada esquina
        # líneas sin antialias: con antialias y el recorte en inglete costaban ~10 ms a 1920×1080
        n = 5 if c.light else 9
        reach = 120 + 900 * opening
        for corner, sides in ((c.w + c.h, (c.h, c.w)), (2 * c.w + c.h, (c.w, c.h))):
            for sgn, side in zip((-1, 1), sides):
                r = min(reach, 0.9 * side)  # sin pasarse a la esquina siguiente
                x0 = c.visible(corner + sgn * r / 2, r / 2)
                if x0 is None:
                    continue
                x0 -= sgn * r / 2
                for j in range(n):
                    spread = (j + 0.5) / n
                    d = c.T * 0.95 * spread * (0.3 + 0.7 * opening) + 6 * swing
                    col = c.color(j % 2, 0.9 * fan_a * (1 - 0.4 * spread), white=0.35)
                    p.setPen(QPen(col, 2 if j % 3 == 0 else 1))
                    p.drawLine(QPointF(x0, 0), QPointF(x0 + sgn * r, d))
        p.setPen(Qt.NoPen)
        for corner in (c.w + c.h, 2 * c.w + c.h):
            x = c.visible(corner, 40)
            if x is not None:
                c.dot(p, x, 0, 30 + 20 * opening, 0, fan_a, 0.6)

    for n, age, x in _recent(c, c.ev.words, 0.45, 40):  # cada palabra dispara un destello
        size = 26 + 30 * (1 - age / 0.45)
        _put(p, _laser_star(c, n % 3), x, _LASER_D + 4, size, size, effects.env(age, 0.03, 0.42))

# === laser: fin ===


# === ransom: inicio ===

from . import ransom as _ransom_mod  # noqa: E402  (tiempos del drop)

_RANSOM_TAPE = (238, 228, 196)


def _ransom_scrap(c, k, w, h, bright=False):
    """Recorte de papel rasgado (color k de la carátula o papel de periódico) con un trozo de cinta."""
    def draw(q):
        jit = [0.0, 1.6, 0.4, 2.2, 0.9, 1.8, 0.3, 1.2]
        pts = [QPointF(2 + jit[0], 3 + jit[1]), QPointF(w / 2, 3 + jit[2]), QPointF(w - 2 - jit[3], 3 + jit[4]),
               QPointF(w - 2 - jit[5], h - 2 - jit[6]), QPointF(w / 2, h - 2 - jit[7]), QPointF(2 + jit[2], h - 2)]
        poly = QPolygonF(pts)
        q.setBrush(QColor(0, 0, 0, 110))
        q.drawPolygon(poly.translated(1.5, 2))
        if k == 3:
            col = QColor(236, 232, 218)
        else:
            col = c.color(k, white=0.25 if bright else 0.0, black=0.0 if bright else 0.15)
        q.setBrush(col)
        q.drawPolygon(poly)
        q.fillRect(QRectF(w * 0.3, 0, w * 0.4, 5), QColor(*_RANSOM_TAPE, 160))
    return _bake(c, ("ransom", k, w, h, bright), w + 4, h + 4, draw)


def _ransom_tape(c, L, T):
    """Tesela fija: tiras de cinta de carrocero ladeadas y algún recorte apagado."""
    def draw(q):
        for j, (x, y, ang, ln) in enumerate(((0.12, 0.30, -6, 0.42), (0.58, 0.45, 5, 0.34))):
            q.save()
            q.translate(x * L + ln * L / 2, y * T)
            q.rotate(ang)
            q.fillRect(QRectF(-ln * L / 2, -4.5, ln * L, 9), QColor(*_RANSOM_TAPE, 150))
            q.fillRect(QRectF(-ln * L / 2, -4.5, ln * L, 1.2), QColor(255, 255, 255, 70))
            q.restore()
    return _bake(c, ("ransom-tape", round(L, 2), T), L, T, draw)


_RANSOM_RED = (215, 38, 61)  # hilo rojo del tablero (ransom.RESERVE)


def _ransom_strip(c):
    """Trozo de cinta de carrocero suelto (64×12) para las esquinas."""
    def draw(q):
        q.fillRect(QRectF(0, 1, 64, 10), QColor(*_RANSOM_TAPE, 215))
        q.fillRect(QRectF(0, 1, 64, 1.4), QColor(255, 255, 255, 90))
        q.fillRect(QRectF(0, 9.6, 64, 1.4), QColor(0, 0, 0, 50))
    return _bake(c, "ransom_strip", 64, 12, draw)


def _ransom_pin(c):
    """Chincheta roja (16×16)."""
    def draw(q):
        q.setBrush(QColor(0, 0, 0, 90))
        q.drawEllipse(QRectF(2, 3, 13, 13))
        q.setBrush(QColor(*_RANSOM_RED))
        q.drawEllipse(QRectF(1, 1, 13, 13))
        q.setBrush(QColor(255, 220, 220, 200))
        q.drawEllipse(QRectF(4, 3.5, 4, 4))
    return _bake(c, "ransom_pin", 16, 16, draw)


def ransom(p, c):
    """Recortes: cinta de carrocero por el marco; cada palabra pega un recorte, el golpe hace temblar.
    Estribillo: la cinta de las esquinas se agita y salen más recortes. Drop (ransom.reorder y ransom.thread):
    los recortes salen volando y vuelven, y el hilo rojo recorre el perímetro de chincheta en chincheta."""
    _blit(p)
    T = min(c.T, 34.0)
    L = _period(c, 150)
    shake = c.beat * 2.2 * math.sin(c.now * 70) if c.beat > 0.02 and not c.light else 0.0
    _tile(p, c, _ransom_tape(c, L, T), L, T, off=shake, y=shake * 0.5)
    sw, sh = 1.25 * T, 0.8 * T
    # recortes fijos cada pocos tramos (tiemblan con el golpe; en el drop salen volando y vuelven)
    for i, s in c.items(L):
        k = i % 4
        _, out, _, scale = _ransom_mod.reorder(c.drop_age, i % 14, 14)
        dy = 0 if c.light else c.beat * 2.5 * math.sin(i * 1.7 + c.now * 60)
        keep = max(0.0, min(1.0, (0.4 + 0.65 * c.lift - borde.noise(i, 13)) / 0.1 + 0.5))  # más recortes a tope
        a = 0.75 * keep * (1 - out)
        if a > 0.01:
            _put(p, _ransom_scrap(c, k, sw * 0.8, sh * 0.8), s + 0.3 * L, 0.5 * T + dy - 18 * out,
                 sw * 0.8 * scale, sh * 0.8 * scale, a)
    # cada palabra pega un recorte nuevo: llega grande y se aplasta, luego se apaga
    for n, age, x in _recent(c, c.ev.words, 3.5, sw):
        u = _ease(age / 0.2)
        size = 1.5 - 0.5 * u
        a = min(1.0, age / 0.05, (3.5 - age) / 1.0)
        _put(p, _ransom_scrap(c, n % 4, sw, sh, True), x, 0.45 * T, sw * size, sh * size, a)
    if c.chorus > 0.01:  # estribillo: recortes vivos de más, a media luz
        for i, s in c.items(L / 2):
            if i % 2:
                _put(p, _ransom_scrap(c, i % 3, sw, sh, True), s, 0.55 * T, sw, sh, 0.5 * c.chorus)
    strip = _ransom_strip(c)
    for j, k in enumerate(_corners(c)):  # una cinta cruza cada esquina en diagonal; se agita en el estribillo
        wig = c.chorus * 10 * math.sin(c.now * 11 + 2.1 * j)
        for sgn in (-1, 1):  # las dos franjas que se juntan en la esquina pintan la misma cinta (la corta el inglete)
            x = c.visible(k + sgn * 15, 0)  # solo la pieza de esta franja
            if x is not None:
                p.save()
                p.translate(x, 15)
                p.rotate(-45 * sgn + wig)
                p.drawPixmap(QRectF(-42, -7, 84, 14), strip, QRectF(strip.rect()))
                p.restore()
    d = c.drop_age
    if 0.45 <= d < _ransom_mod.SIG:  # el hilo rojo recorre el perímetro desde arriba a la izquierda
        _, part = _ransom_mod.thread(d)
        a = min(1.0, (_ransom_mod.SIG - d) / 0.15)
        end = part * c.P
        pin = _ransom_pin(c)
        p.setOpacity(a)
        p.fillRect(QRectF(c.s0, 0.75 * T, max(0.0, min(c.s1, end) - c.s0), 2.2), QColor(*_RANSOM_RED))
        for k in _corners(c):  # chinchetas en las esquinas por las que ya ha pasado
            x = c.visible(k, 12)
            if x is not None and k <= end:
                _put(p, pin, x, 0.75 * T + 1, 12, 12, a)
        x = c.visible(end, 20)
        if x is not None and part < 1:
            _put(p, pin, x, 0.75 * T + 1, 10, 10, a)
        p.setOpacity(1.0)

# === ransom: fin ===


# === frost: inicio ===

import random  # noqa: E402  (solo escarcha)
from . import frost as _frost_mod  # noqa: E402  (tiempos del drop)



def _frost_stem(q, x, y, ang, length, depth, rnd, col, width):
    """Cristal de hielo: tallo con púas alternas a ±60° que a su vez llevan púas."""
    ex, ey = x + math.cos(ang) * length, y + math.sin(ang) * length
    q.setPen(_pen(col, width))
    q.drawLine(QPointF(x, y), QPointF(ex, ey))
    if depth <= 0 or length < 4:
        return
    n = 4 + 2 * depth
    for k in range(1, n):
        t = k / n
        side = 1 if k % 2 else -1
        if rnd.random() < 0.9:
            _frost_stem(q, x + (ex - x) * t, y + (ey - y) * t, ang + side * 1.05, length * 0.38 * (1 - 0.6 * t),
                        depth - 1, rnd, col, max(0.6, width * 0.65))


def _frost_band(c, L, phase, dense):
    """Tesela del marco: escarcha que nace en el borde de fuera, con cristales (más largos en fases altas)."""
    def draw(q):
        g = QLinearGradient(0, 0, 0, 22)
        g.setColorAt(0, c.color(0, 0.55 if dense else 0.35, white=0.8))
        g.setColorAt(1, c.color(0, 0.0, white=0.8))
        q.fillRect(QRectF(0, 0, L, 22), g)
        rnd = random.Random(7 + dense)
        n = max(3, round(L / (26 if dense else 40)))
        grow = 0.55 + 0.15 * phase
        for k in range(n):
            x = (k + 0.5 * rnd.random()) * L / n
            ln = (14 + 22 * rnd.random()) * grow * (1.3 if dense else 1.0)
            ang = math.pi / 2 + (rnd.random() - 0.5) * 1.0
            col = c.color(k, 0.7 if dense else 0.55, white=0.75)
            for dx in (-L, 0, L):  # sin costura
                _frost_stem(q, x + dx, 0, ang, ln, 1 if c.light else 2, random.Random(k * 13 + dense), col,
                            1.6 if dense else 1.3)
    return _bake(c, ("frost_band", L, phase, dense), L, 48, draw)


def _frost_corner(c, phase):
    """Abanico de cristales grandes en cada esquina."""
    def draw(q):
        rnd = random.Random(3)
        grow = 0.6 + 0.14 * phase
        for j in range(7):
            ang = math.pi / 2 + (j - 3) * 0.33 + (rnd.random() - 0.5) * 0.15
            _frost_stem(q, 70, 0, ang, (50 + 18 * rnd.random()) * grow, 1 if c.light else 2, rnd,
                        c.color(j, 0.75, white=0.8), 1.8)
    return _bake(c, ("frost_corner", phase), 140, 80, draw)


def _frost_crystal(c, i):
    """Cristal suelto que hace crecer cada palabra (tres formas)."""
    def draw(q):
        _frost_stem(q, 20, 0, math.pi / 2, 44, 2, random.Random(i + 40), c.color(i, 0.95, white=0.85), 2.0)
    return _bake(c, ("frost_crystal", i % 3), 40, 50, draw)


def _frost_crack(c):
    """Crujido de esquina (140×80, esquina en (70, 0)): grietas quebradas que salen en abanico."""
    def draw(q):
        rnd = random.Random(11)
        for j in range(5):
            ang = math.pi / 2 + (j - 2) * 0.42
            x, y = 70.0, 0.0
            pts = [QPointF(x, y)]
            for _ in range(5):
                ang += (rnd.random() - 0.5) * 0.7
                step = 9 + 8 * rnd.random()
                x, y = x + math.cos(ang) * step, y + math.sin(ang) * step
                pts.append(QPointF(x, y))
            q.setPen(_pen(QColor(255, 255, 255, 235), 1.4))
            q.drawPolyline(QPolygonF(pts))
    return _bake(c, "frost_crack", 140, 80, draw)


def frost(p, c):
    """Escarcha: marco helado con cristales en las esquinas; el golpe la hace brillar; cada palabra, un cristal.
    Estribillo: la escarcha de las esquinas crece. Drop (frost.crystal): el cristal cruje en las esquinas,
    las dendritas crecen por los 4 lados a la vez (0,12-0,40 s) y se retiran antes de 1,6 s."""
    _blit(p)
    L = _period(c, 360)
    phase = min(3, round(max(c.energy, c.lift) * 3))  # canción más fuerte, más escarcha (4 niveles horneados)
    p.setOpacity(0.55 + 0.45 * min(1.0, c.lift / 0.5))  # el final la deja tenue
    _tile(p, c, _frost_band(c, L, phase, False), L, 48)
    p.setOpacity(1.0)
    gather, crack, reach, _, _ = _frost_mod.crystal(c.drop_age)
    corner = _frost_corner(c, max(phase, round(3 * c.chorus)))
    grow = 1 + 0.6 * c.chorus  # estribillo: la escarcha de las esquinas crece
    cw, ch = 140 * grow, 80 * grow
    for s in _corners(c):
        x = c.visible(s, cw / 2 + 10)
        if x is not None:
            p.setOpacity(1 - 0.4 * gather)
            p.drawPixmap(QRectF(x - cw / 2, 0, cw, ch), corner, QRectF(corner.rect()))
            if crack > 0.01:  # drop: crujido en las esquinas
                p.setOpacity(crack)
                p.drawPixmap(QRectF(x - 70, 0, 140, 80), _frost_crack(c), QRectF(0, 0, 140 * c.dpr, 80 * c.dpr))
            p.setOpacity(1.0)
    if reach > 0.01:  # drop: dendritas espesas por los 4 lados a la vez, que crecen hacia dentro y se retiran
        p.setOpacity(min(1.0, 1.5 * reach))
        _tile(p, c, _frost_band(c, L, 3, True), L, 48 * (0.3 + 0.9 * reach))
        p.setOpacity(1.0)
    if c.beat:  # brillo de escarcha: destellos sueltos sobre el hielo
        for i, s in c.items(150 if c.light else 80):
            k = borde.noise(i, round(c.ev.n_beats) % 7)
            if k > 0.35:
                c.dot(p, s + 30 * (k - 0.5), 4 + 22 * borde.noise(i, 3), 4 + 6 * k, 0, c.beat * k, white=0.85)
    for n, age, x in _recent(c, c.ev.words, 2.4, 50):  # cada palabra hace crecer un cristal
        g = _ease(age / 0.45)
        fade = min(1.0, (2.4 - age) / 0.8)
        pm = _frost_crystal(c, n)
        p.setOpacity(fade)
        p.drawPixmap(QRectF(x - 20 * (0.5 + 0.5 * g), 0, 40 * (0.5 + 0.5 * g), 50 * g), pm, QRectF(pm.rect()))
        p.setOpacity(1.0)
        if age < 0.3:
            c.dot(p, x, 50 * g, 9, 0, 1 - age / 0.3, white=0.9)

# === frost: fin ===


# === noir: inicio ===

from . import noir as _noir_mod  # noqa: E402  (película, marcas y barrido del drop)

_NOIR_PITCH, _NOIR_BAND = 19.0, 26.0  # paso de perforación y ancho de la película (px)


def _noir_film(c, L, lit):
    """Tesela de película de 35 mm: 4 perforaciones y la raya de fotograma. lit: perforaciones encendidas."""
    def draw(q):
        q.fillRect(QRectF(0, 0, L, _NOIR_BAND), QColor(8, 8, 9, 225))
        q.fillRect(QRectF(0, 0.5, L, 1.0), QColor(140, 136, 128, 90))
        q.fillRect(QRectF(0, _NOIR_BAND - 1.5, L, 1.0), QColor(140, 136, 128, 90))
        step = L / 4
        hw, hh = step * 0.5, _NOIR_BAND * 0.32
        for k in range(4):
            x = (k + 0.5) * step - hw / 2
            col = QColor(255, 250, 238, 235) if lit else QColor(214, 206, 190, 150)
            q.setBrush(col)
            q.drawRoundedRect(QRectF(x, 4, hw, hh), 1.6, 1.6)
            q.drawRoundedRect(QRectF(x, _NOIR_BAND - 4 - hh, hw, hh), 1.6, 1.6)
        q.fillRect(QRectF(0, 4 + hh + 2, 1.2, _NOIR_BAND - 2 * (hh + 6)), QColor(170, 164, 150, 120))  # raya
    return _bake(c, ("noir_film", round(L, 2), lit), L, _NOIR_BAND, draw)


def _noir_cue(c):
    """Marca de cambio de bobina: círculo claro con filo oscuro."""
    def draw(q):
        q.setBrush(QColor(10, 10, 12, 230))
        q.drawEllipse(QRectF(1, 1, 28, 28))
        q.setBrush(QColor(255, 250, 236))
        q.drawEllipse(QRectF(4, 4, 22, 22))
    return _bake(c, "noir_cue", 30, 30, draw)


def _noir_slats(c, L):
    """Tesela de luz de persiana: rayas claras inclinadas que cruzan la franja (periodo L/4)."""
    def draw(q):
        step = L / 4
        for k in range(-1, 5):
            x = k * step
            q.setBrush(QColor(*_noir_mod.BONE, 120))
            q.drawPolygon(QPolygonF([QPointF(x, 0), QPointF(x + step * 0.42, 0),
                                     QPointF(x + step * 0.42 + c.T * 0.35, c.T), QPointF(x + c.T * 0.35, c.T)]))
    return _bake(c, ("noir_slats", round(L, 2)), L, c.T, draw)


def noir(p, c):
    """Perforaciones de 35 mm que corren a saltos con el golpe, chispazo de proyector y marca de bobina por palabra.
    Estribillo: rayas de luz de persiana. Drop (noir.drop): la persiana recorre el marco de arriba abajo; sin fogonazo."""
    _blit(p)
    L = _period(c, 4 * _NOIR_PITCH)
    last = c.ev.beats[-1] if c.ev.beats else None
    off = _noir_mod.film(c.ev.n_beats, c.now - last[0] if last else None, c.light) * L / 4
    y0 = 3.0
    _, sweep, lit, _ = _noir_mod.drop(c.drop_age)
    Ls = _period(c, 120)
    slats = _noir_slats(c, Ls)
    soff = c.now * _noir_mod.BLIND_SPEED * 3
    if c.chorus > 0.01:  # estribillo: la luz de la persiana entra por todo el marco
        p.setOpacity(0.55 * c.chorus)
        _tile(p, c, slats, Ls, c.T, soff)
        p.setOpacity(1.0)
    if lit > 0.01:  # drop: la persiana barre el marco de arriba abajo (arriba entero, luego los lados, luego abajo)
        yf = min(1.0, sweep / _noir_mod.SWEEP) * c.h
        half = c.w / 2 + yf + (c.w / 2 if yf >= c.h else 0.0)
        p.setOpacity(min(1.0, 2 * lit))
        _tile(p, c, slats, Ls, c.T, soff + sweep * Ls / 4, arc=(c.w / 2, half))
        p.setOpacity(1.0)
    _tile(p, c, _noir_film(c, L, False), L, _NOIR_BAND, off, y0)
    on = 0.25 * c.lift - 0.04  # el proyector da más luz con la canción
    if on > 0.01:
        p.setOpacity(on)
        _tile(p, c, _noir_film(c, L, True), L, _NOIR_BAND, off, y0)
        p.setOpacity(1.0)
    for _, age, x in _recent(c, c.ev.beats, 0.3, 40):  # chispazo del proyector
        k = 1 - age / 0.3
        c.dot(p, x, y0 + _NOIR_BAND / 2, 10 + 18 * k * k, 0, 0.9 * k * max(c.beat, 0.4), white=0.85)
    cue = _noir_cue(c)
    for _, age, x in _recent(c, _noir_mod.cues(c.ev.words), 0.3, 30):  # marca de bobina, < 3 destellos/s
        _put(p, cue, x, y0 + _NOIR_BAND + 17, 26, 26, 1 - age / 0.3)

# === noir: fin ===


# === prism: inicio ===

from . import prism as _prism_mod  # noqa: E402  (lógica sin Qt: el espectro que empieza por la carátula)


def _prism_spectrum(q, c, L, h, alpha_top, alpha_low):
    """Arcoíris a lo largo de L (cierra sin costura), de alpha_top en el borde a alpha_low hacia dentro."""
    spec = _prism_mod.spectrum(c.cols[0])
    g = QLinearGradient(0, 0, L, 0)
    for k, rgb in enumerate(spec + spec[:1]):
        g.setColorAt(k / len(spec), QColor(*rgb))
    q.fillRect(QRectF(0, 0, L, h), g)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    fade = QLinearGradient(0, 0, 0, h)
    fade.setColorAt(0, QColor(0, 0, 0, round(255 * alpha_top)))
    fade.setColorAt(1, QColor(0, 0, 0, round(255 * alpha_low)))
    q.fillRect(QRectF(0, 0, L, h), fade)


def _prism_comet(q, c):
    """Destello de arcoíris con estela: cabeza blanca a la derecha."""
    spec = _prism_mod.spectrum(c.cols[0])
    g = QLinearGradient(0, 0, 150, 0)
    for k, rgb in enumerate(spec):
        g.setColorAt(k / (len(spec) - 1) * 0.92, QColor(*rgb, round(255 * (k + 1) / len(spec))))
    g.setColorAt(1, QColor(255, 255, 255))
    q.setBrush(g)
    q.drawRoundedRect(QRectF(0, 3, 150, 6), 3, 3)
    q.setBrush(QColor(255, 255, 255, 120))
    q.drawEllipse(QPointF(146, 6), 6, 6)


def prism(p, c):
    """Franja espectral fina que gira despacio; el golpe la ensancha; cada palabra lanza un destello que corre.
    Estribillo: el espectro se abre al doble y un tramo brillante lo recorre. Drop (prism.opening/white): se cierra
    a una raya blanca arriba a la izquierda y se abre en arcoíris por todo el marco en 1,2 s."""
    _blit(p)
    L = _period(c, 1100)
    off = c.now * 36  # giro lento (en pausa el instante se congela)
    band = _bake(c, "prism_band", L, 8, lambda q: _prism_spectrum(q, c, L, 8, 1.0, 0.85))
    age = c.drop_age
    o = _prism_mod.opening(age, _prism_mod.base_open(c.chorus))  # 1 estrofa, 2 estribillo; drop: raya → 3×
    thick = (1.4 + 1.6 * c.lift) * o + 4.0 * c.beat  # el espectro se abre con la fuerza de la canción
    if not c.light:
        glow = _bake(c, "prism_glow", L, 32, lambda q: _prism_spectrum(q, c, L, 32, 0.30, 0.0))
        p.setOpacity(min(1.0, 0.3 + 0.35 * c.lift + 0.4 * c.beat))
        _tile(p, c, glow, L, (10 + 9 * c.lift) * o + 14 * c.beat, off)
        p.setOpacity(1.0)
    _tile(p, c, band, L, thick, off)
    if c.chorus > 0.01:  # estribillo: un tramo brillante recorre el borde
        head = (c.now * c.P / 9) % c.P
        p.setOpacity(0.8 * c.chorus)
        _tile(p, c, band, L, thick * 2.2, off, arc=(head, 260))
        p.setOpacity(1.0)
    if 0.12 <= age < _prism_mod.DROP:  # drop: el arcoíris se abre desde arriba a la izquierda
        p.setOpacity(min(1.0, (_prism_mod.DROP - age) / 0.4))
        _tile(p, c, band, L, 3 + 11 * _prism_mod.rainbow(age), off, arc=(0.0, _front(c, 1.2, age - 0.12)))
        p.setOpacity(1.0)
    wht = _prism_mod.white(age)
    if wht > 0.01:  # la raya blanca nace en la esquina de arriba a la izquierda
        reach = 160 + 520 * min(1.0, age / 0.3)
        x = c.visible(0.0, reach)
        if x is not None:
            p.setOpacity(0.85 * wht)
            for sgn in (-1, 1):
                p.fillRect(QRectF(x, 0, sgn * reach, 3), QColor(255, 255, 255))
            p.setOpacity(1.0)
            c.dot(p, x, 2, 26 + 20 * wht, 0, wht, white=0.9)
    comet = _bake(c, "prism_comet", 152, 12, lambda q: _prism_comet(q, c))
    for n, age, x in _recent(c, c.ev.words, 0.75, 260):
        _put(p, comet, x - 75 + age * 520, 6 + thick / 2, 152, 12, effects.env(age, 0.04, 0.7))

# === prism: fin ===


# === blueprint: inicio ===

_BLUEPRINT_BG, _BLUEPRINT_INK = (14, 42, 71), (232, 241, 250)  # azul de plano y tiza (como la ventana Plano)


def _blueprint_ruler(c):
    """Tesela de la regla milimetrada: banda azul, filetes y marcas cada 4 px (más largas cada 5 y cada 10)."""
    L = _period(c, 400)
    m = max(10, round(L / 4))

    def draw(q):
        q.fillRect(QRectF(0, 0, L, 26), QColor(*_BLUEPRINT_BG, 225))
        q.fillRect(QRectF(0, 1, L, 1.2), QColor(*_BLUEPRINT_INK, 150))
        q.fillRect(QRectF(0, 25, L, 1.2), QColor(*_BLUEPRINT_INK, 200))
        for k in range(m):
            if c.light and k % 5:
                continue
            x, n = k * L / m, (11 if k % 10 == 0 else 7 if k % 5 == 0 else 4)
            q.fillRect(QRectF(x, 25 - n, 1.0, n), QColor(*_BLUEPRINT_INK, 200 if n > 4 else 130))
    return L, _bake(c, ("bp_ruler", round(L, 2)), L, 27, draw, smooth=False)


def _blueprint_mark(c):
    """Marca de registro: círculo con cruz (simétrica en el inglete de la esquina)."""
    def draw(q):
        q.setPen(_pen(QColor(*_BLUEPRINT_INK, 230), 1.4))
        q.setBrush(QColor(*_BLUEPRINT_BG, 200))
        q.drawEllipse(QPointF(18, 18), 9, 9)
        q.drawLine(QPointF(2, 18), QPointF(34, 18))
        q.drawLine(QPointF(18, 2), QPointF(18, 34))
    return _bake(c, "bp_mark", 36, 36, draw)


def _blueprint_label(c, n, flip):
    """Cifra de la cota de una palabra (pocas variantes: caché acotada); flip: girada 180° (lado de abajo)."""
    def draw(q):
        q.fillRect(QRectF(0, 0, 30, 14), QColor(*_BLUEPRINT_BG))
        if flip:
            q.translate(30, 14)
            q.rotate(180)
        q.setPen(c.color(0, white=0.45))
        f = q.font()
        f.setFamily("Consolas")
        f.setPixelSize(12)
        f.setBold(True)
        q.setFont(f)
        q.drawText(QRectF(0, 0, 30, 14), Qt.AlignCenter, str(n))
    return _bake(c, ("bp_label", n, flip), 30, 14, draw)


def _blueprint_cross(c):
    """Marca de cuadrícula: cruz fina de tiza (12×12)."""
    def draw(q):
        q.fillRect(QRectF(0, 5.4, 12, 1.2), QColor(*_BLUEPRINT_INK, 220))
        q.fillRect(QRectF(5.4, 0, 1.2, 12), QColor(*_BLUEPRINT_INK, 220))
    return _bake(c, "bp_cross", 12, 12, draw, smooth=False)


def blueprint(p, c):
    """Plano: marco con regla milimetrada y marcas de registro; el golpe marca tics, cada palabra traza una cota.
    Estribillo: se dibujan marcas de cuadrícula una a una. Drop: desde el centro de cada lado crecen cotas
    con flechas durante 1,2 s."""
    _blit(p)
    L, ruler = _blueprint_ruler(c)
    _tile(p, c, ruler, L, 27)
    mark = _blueprint_mark(c)
    for k in _corners(c):  # una copia a cada lado del inglete: se ve entera
        for sgn in (-1, 1):
            x = c.visible(k + sgn * 34, 30)
            if x is not None:
                _put(p, mark, x, 34, 36, 36)
    accent = c.color(0, white=0.35)
    p.setOpacity(0.15 + 0.7 * c.lift)  # filete de color de la regla: se enciende con la fuerza de la canción
    p.fillRect(QRectF(c.s0, 24.5, c.s1 - c.s0, 1.8), accent)
    p.setOpacity(1.0)
    if c.beat:  # el golpe: tics de color en la regla
        n = c.ev.n_beats
        p.setOpacity(c.beat)
        for i, s in c.items(_period(c, 240 if c.light else 160), 4):
            x = s + (n % 4) * 8
            p.fillRect(QRectF(x - 1.5, 4, 3, 21 + 10 * c.beat), accent)
        p.setOpacity(1.0)
    if c.chorus > 0.01:  # estribillo: marcas de cuadrícula que se dibujan una a una (cada una a su ritmo)
        cross = _blueprint_cross(c)
        for i, s in c.items(_period(c, 120 if c.light else 60), 8):
            u = max(0.0, min(1.0, c.chorus * 1.6 - 0.6 * borde.noise(i, 17)))
            if u > 0.01:
                _put(p, cross, s, 40 + 8 * (i % 2), 4 + 8 * u, 4 + 8 * u, u)
    _vector(p, c)
    age = c.drop_age
    if 0 <= age < 1.6:  # drop: cotas con flechas que crecen desde el centro de cada lado
        alpha = min(1.0, age / 0.08) * (1 - _ease(max(0.0, age - 1.2) / 0.4))
        grow = _ease(age / 1.2)
        y = 44
        p.setOpacity(alpha)
        for a, side in ((0, c.w), (c.w, c.h), (c.w + c.h, c.w), (2 * c.w + c.h, c.h)):
            mid, reach = a + side / 2, (side / 2 - 70) * grow
            x = c.visible(mid, reach + 10)
            if x is None:
                continue
            p.setPen(_pen(accent, 1.4, Qt.FlatCap))
            p.drawLine(QPointF(x - reach, y), QPointF(x + reach, y))
            p.drawLine(QPointF(x, y - 7), QPointF(x, y + 7))
            for tip in (x - reach, x + reach):
                p.drawLine(QPointF(tip, y - 8), QPointF(tip, y + 8))
            p.setPen(Qt.NoPen)
            p.setBrush(accent)
            for tip, sg in ((x - reach, 1), (x + reach, -1)):
                p.drawPolygon(QPolygonF([QPointF(tip, y), QPointF(tip + sg * 9, y - 3.5), QPointF(tip + sg * 9, y + 3.5)]))
        p.setOpacity(1.0)
    for n, age, x in _recent(c, c.ev.words, 1.0, 200):  # cada palabra: una cota que se tiende por el marco
        length = 100 + 20 * (n % 5)
        reach = length * _ease(age / 0.35)
        alpha = min(1.0, age / 0.05) * min(1.0, (1.0 - age) / 0.35)
        y = 38
        p.setOpacity(alpha)
        p.setPen(_pen(accent, 1.4, Qt.FlatCap))
        p.drawLine(QPointF(x, 30), QPointF(x, 46))
        p.drawLine(QPointF(x, y), QPointF(x + reach, y))
        if age > 0.3:
            p.drawLine(QPointF(x + length, 30), QPointF(x + length, 46))
        p.setPen(Qt.NoPen)
        p.setBrush(accent)
        p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x + 7, y - 3), QPointF(x + 7, y + 3)]))
        tip = x + reach
        p.drawPolygon(QPolygonF([QPointF(tip, y), QPointF(tip - 7, y - 3), QPointF(tip - 7, y + 3)]))
        if age > 0.3:
            mid = x + length / 2
            _put(p, _blueprint_label(c, length, c.w + c.h < mid % c.P < 2 * c.w + c.h), mid, y, 30, 14, alpha * min(1.0, (age - 0.3) / 0.1))
        p.setOpacity(1.0)

# === blueprint: fin ===


# === tunnel: inicio ===

from . import tunnel as _tunnel_mod  # noqa: E402  (estelas del drop)

def _tunnel_dash(c, flip):
    """Raya con cola: cabeza brillante a la derecha (flip: a la izquierda)."""
    def draw(q):
        for k in range(32):
            a = (k / 31) ** 2
            q.fillRect(QRectF((31 - k if flip else k) * 2, 1, 2, 4), c.color(0, a, white=0.35 + 0.5 * a))
    return _bake(c, ("tn_dash", flip), 64, 6, draw, smooth=False)


def _tunnel_phase(c):
    """Avance de las rayas, integrado una vez por fotograma: con el reloj parado (pausa) no se mueve."""
    st = c.cache.setdefault("tn_clock", [c.now, c.now * 0.45])
    dt = c.now - st[0]
    if dt:
        st[0] = c.now
        if 0 < dt < 0.1:
            st[1] += dt * (0.2 + 0.35 * c.energy + 0.45 * c.lift) * (1 + 0.8 * c.beat + 2.0 * c.drop)
    return st[1]


def _tunnel_hit(c, ang):
    """(s, distancia) del punto del borde al que llega un rayo desde el centro de la pantalla con ángulo `ang`."""
    dx, dy = math.cos(ang), math.sin(ang)
    t = min(c.w / 2 / max(abs(dx), 1e-6), c.h / 2 / max(abs(dy), 1e-6))
    x, y = c.w / 2 + t * dx, c.h / 2 + t * dy
    if y <= 0.5:
        return x, t
    if x >= c.w - 0.5:
        return c.w + y, t
    if y >= c.h - 0.5:
        return c.w + c.h + (c.w - x), t
    return 2 * c.w + c.h + (c.h - y), t


def tunnel(p, c):
    """Rayas de perspectiva que corren desde el centro de cada lado hacia las esquinas.
    Estribillo: anillos que entran desde el borde y rayas más largas. Drop (tunnel.hyper): las estelas radiales
    del salto llegan al borde (0,12-0,40 s) y se apagan antes de 1,6 s."""
    _blit(p)
    p.fillRect(QRectF(c.s0, 0, c.s1 - c.s0, 1.6), c.color(0, 0.85, white=0.3))
    p.fillRect(QRectF(c.s0, c.T * 0.62, c.s1 - c.s0, 1.0), c.color(0, 0.22))
    if c.chorus > 0.01:  # estribillo: anillos que entran desde el borde hacia dentro y se apagan
        for k in range(3):
            u = (c.now * 0.9 + k / 3) % 1.0
            p.setOpacity(0.8 * c.chorus * (1 - u) * min(1.0, u / 0.1))
            p.fillRect(QRectF(c.s0, u * c.T, c.s1 - c.s0, 3.0 - 1.5 * u), c.color(k % 2, white=0.4))
        p.setOpacity(1.0)
    phase = _tunnel_phase(c)
    w, h, P = c.w, c.h, c.P
    a_ch = 0.4 * c.chorus  # estribillo: rayas más largas y brillantes
    stretch = (0.8 + 0.4 * c.lift + 0.7 * c.beat) * (1 + 1.2 * a_ch)
    dashes = c.cache.get("tn_dashes")
    if dashes is None or dashes[0] != (c.now, stretch):  # las rayas son iguales en los 4 lados: una vez por fotograma
        lanes = ((5, 1.0), (15, 0.75), (27, 0.5)) if not c.light else ((7, 1.0), (22, 0.6))
        n = 3 if c.light else 4  # ponytail: cada raya es un blit escalado; más rayas = más ms
        out = []
        for j, (d, bright) in enumerate(lanes):
            for k in range(n):
                u = (k / n + phase * (1 + 0.35 * j) + borde.noise(j, 3)) % 1.0
                ln = (10 + 90 * u * u) * stretch
                out.append((u ** 1.7, ln, d - (1 + 1.5 * u), 2 + 3 * u,
                            min(1.0, u * 4) * bright * (0.35 + 0.45 * u + 0.2 * a_ch)))
        dashes = ((c.now, stretch), out)
        c.cache["tn_dashes"] = dashes
    pms = (_tunnel_dash(c, False), _tunnel_dash(c, True))
    src = QRectF(pms[0].rect())
    for a, b in ((0, w), (w, w + h), (w + h, 2 * w + h), (2 * w + h, P)):
        mid, half = (a + b) / 2, (b - a) / 2
        if c.visible(mid, half + 40) is None:
            continue
        for f, ln, y, th, al in dashes[1]:
            for side in (1, -1):
                x = c.visible(mid + side * half * f, ln)
                if x is not None:
                    p.setOpacity(al)
                    p.drawPixmap(QRectF(x - (side + 1) * ln / 2, y, ln, th), pms[side < 0], src)
    p.setOpacity(1.0)
    hits = c.cache.get("tn_hits")
    if hits is None or hits[0] != (c.now, c.drop_age):  # una vez por fotograma (se pinta en varios tramos)
        hits = ((c.now, c.drop_age), [(*_tunnel_hit(c, ang), tail, head, al)
                        for ang, tail, head, al in _tunnel_mod.hyper(c.drop_age, 20 if c.light else 40)])
        c.cache["tn_hits"] = hits
    if hits[1]:  # drop: las estelas del salto al hiperespacio llegan al borde
        for s, R, tail, head, al in hits[1]:
            x = c.visible(s, 12)
            if x is None:
                continue
            d0, d1 = max(0.0, R * (1 - 2 * head)), min(c.T, R * (1 - 2 * tail))  # 0,5 = llega al borde
            if d1 > d0:
                p.setOpacity(min(1.0, al * 1.3))
                p.fillRect(QRectF(x - 4, d0, 8, d1 - d0), c.color(0, 0.35, white=0.3))
                p.fillRect(QRectF(x - 1.5, d0, 3, d1 - d0), c.color(0, white=0.6))
                p.setOpacity(1.0)
                c.dot(p, x, d0, 12, 0, al, white=0.7)
    corners = (0, w, w + h, 2 * w + h, P)
    for _, age, x in _recent(c, c.ev.words, 0.6, 600):  # cada palabra lanza una raya brillante a su esquina
        xm = x % P
        to = min((k - xm for k in corners), key=abs)
        head = x + to * _ease(age / 0.6)
        side = 1 if to >= 0 else -1
        ln = 140 * (1 - 0.5 * age / 0.6)
        al = effects.env(age, 0.04, 0.5)
        _put(p, pms[side < 0], head - side * ln / 2, 10, ln, 7, al)
        c.dot(p, head, 10, 9, 0, al, white=0.6)

# === tunnel: fin ===


# === chrome: inicio ===

from PySide6.QtGui import QLinearGradient as _ChromeGradient  # noqa: E402

from . import chrome as _chrome_mod  # noqa: E402  (estrella del drop)

_CHROME_H = 14  # alto del bisel


def _chrome_glint(c, wide):
    """Reflejo que corre por el bisel: franja blanca con el centro teñido."""
    def draw(q):
        g = _ChromeGradient(0, 0, wide, 0)
        g.setColorAt(0, QColor(255, 255, 255, 0))
        g.setColorAt(0.45, QColor(255, 255, 255, 230))
        g.setColorAt(0.55, c.color(0, 0.9, white=0.55))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        q.fillRect(QRectF(0, 1, wide, _CHROME_H - 3), g)
    return _bake(c, ("chrome_glint", wide), wide, _CHROME_H, draw)


def _chrome_star(c):
    """Destello de 4 puntas, 32×32."""
    def draw(q):
        q.setBrush(c.color(0, 0.35, white=0.6))
        q.drawEllipse(QPointF(16, 16), 6, 6)
        q.setBrush(QColor(255, 255, 255, 240))
        for pts in (((16, 0), (17.6, 16), (16, 32), (14.4, 16)), ((0, 16), (16, 17.6), (32, 16), (16, 14.4))):
            q.drawPolygon(QPolygonF([QPointF(*xy) for xy in pts]))
    return _bake(c, "chrome_star", 32, 32, draw)


def chrome(p, c):
    """Cromo: bisel metálico fino; reflejos que corren (aceleran con el golpe) y tramos que brillan con cada palabra.
    Estribillo: un brillo especular ancho recorre todo el marco y el bisel pasa a cromo vivo. Drop (chrome.star):
    nace una estrella de 4 puntas en cada esquina, en secuencia cada 60 ms."""
    _blit(p)
    L = _period(c, 400)

    def bevel(q):
        for d, hh, col in ((0, 1, QColor(0, 0, 0, 200)), (1, 2, QColor(236, 238, 244, 235)),
                           (3, 3, QColor(176, 182, 194, 230)), (6, 2, QColor(120, 126, 138, 230)),
                           (8, 1.2, c.color(0, 0.85, white=0.15)), (9.2, 1.8, QColor(70, 72, 80, 230)),
                           (11, 1, QColor(10, 10, 12, 220)), (12, 1, QColor(140, 142, 150, 110))):
            q.fillRect(QRectF(0, d, L, hh), col)
    _tile(p, c, _bake(c, "chrome_bevel", L, _CHROME_H, bevel), L, _CHROME_H)
    if c.chorus > 0.01:  # estribillo: el bisel entero a cromo brillante, a media luz
        def hot(q):
            q.fillRect(QRectF(0, 1, L, 3), QColor(255, 255, 255, 255))
            q.fillRect(QRectF(0, 4, L, 5), QColor(255, 255, 255, 120))
            q.fillRect(QRectF(0, 8, L, 2), c.color(0, 1.0, white=0.5))
        p.setOpacity(0.3 * c.chorus)
        _tile(p, c, _bake(c, "chrome_hot", L, _CHROME_H, hot), L, _CHROME_H)
        p.setOpacity(1.0)
    gap = _period(c, 900 if c.light else 520)
    off = c.now * 90  # cada golpe empuja una vuelta entera (gap) con salida rápida: el reflejo acelera
    for t, _ in c.ev.beats:
        off += gap * _ease((c.now - t) / 0.8) if c.now >= t else 0.0
    glint, star = _chrome_glint(c, 150), _chrome_star(c)
    off %= gap
    for _, s in borde.items(gap, c.s0 - off, c.s1 - off, c.P, 90):
        _put(p, glint, s + off, _CHROME_H / 2, 150, _CHROME_H, 0.4 + 0.6 * c.lift)  # reflejos más vivos a tope
        if c.beat:  # golpe: destello en cada reflejo
            r = 14 + 14 * c.beat
            _put(p, star, s + off, 2.5, 2 * r, 2 * r, c.beat)
    if c.chorus > 0.01:  # estribillo: brillo especular ancho que da la vuelta al marco
        wide = _chrome_glint(c, 260)
        for k in (0, 0.5):
            x = c.visible((c.now * c.P / 6 + k * c.P) % c.P, 360)
            if x is not None:
                _put(p, wide, x, _CHROME_H / 2, 700, _CHROME_H, c.chorus)
    for n, age, x in _recent(c, c.ev.words, 0.6, 140):  # cada palabra hace brillar un tramo
        a = effects.env(age, 0.05, 0.55)
        _put(p, _chrome_glint(c, 260), x, _CHROME_H / 2, 260, _CHROME_H, a)
        if not c.light:
            _put(p, star, x + 40 * (borde.noise(n) - 0.5), 2.5, 22, 22, a)
    for j, k in enumerate(_corners(c)):  # drop: estrella de 4 puntas en cada esquina, una tras otra cada 60 ms
        st = _chrome_mod.star(c.drop_age + 0.45 - 0.12 - 0.06 * j)  # la estrella del estilo, adelantada al impacto
        if st is None:
            continue
        a, sc, deg = st
        for sgn in (-1, 1):  # en la diagonal de la esquina: cada franja pinta su mitad (la corta el inglete)
            x = c.visible(k + sgn * 20, 0)
            if x is not None:
                c.dot(p, x, 20, 44 * sc, 0, 0.6 * a, white=0.5)
                _spun(p, star, x, 20, 120 * sc, deg, a)

# === chrome: fin ===


BORDERS = {"eclipse": (eclipse, 0.3), "lantern": (lantern, 0.3), "laser": (laser, 0.3), "ransom": (ransom, 0.25), "frost": (frost, 0.35), "noir": (noir, 0.22), "prism": (prism, 0.3), "blueprint": (blueprint, 0.25), "tunnel": (tunnel, 0.3), "chrome": (chrome, 0.25)}  # (pintura, halo): cada dueño ajusta su halo

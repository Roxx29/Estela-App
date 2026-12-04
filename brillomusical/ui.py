"""Kit de vidrio de Estela: lo común de la hoja (Buscar / Menú) y el dock de reproducción.

Todo se pinta con QPainter dentro de LyricsWindow (sin widgets). Aquí solo hay funciones y constantes puras:
colores derivados del acento, curvas, fuentes, superficie de vidrio con sombra en caché y piezas (interruptor,
deslizador, botón, icono). Cada vista guarda sus animaciones en un `Anims` y las mueve con `approach`.

Reglas de diseño (acordadas por el equipo):
- un solo radio por nivel: R_CHIP 8, R_CARD 14, R_DOCK 22, R_SHEET 28; espaciado en múltiplos de 4;
- el acento (color de la carátula) solo en: play, progreso, interruptores activos, subrayado de pestaña, foco;
- los iconos van sin caja; solo el play y los chips activos tienen relleno;
- hover 140 ms, pulsado 90 ms, paneles 280 ms; modo Ligera: sin blur, sin sombra, fundidos cortos.
"""
import colorsys
import math
from collections import OrderedDict

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

R_CHIP, R_CARD, R_DOCK, R_SHEET = 8.0, 14.0, 22.0, 28.0
HOVER_IN, HOVER_OUT, PRESS_T, PANEL_T = 0.14, 0.18, 0.09, 0.28

# iconos de Segoe MDL2 Assets (Windows 10/11)
G = {"play": "", "pause": "", "next": "", "prev": "", "back": "", "fwd": "",
     "search": "", "menu": "", "heart": "", "heart_on": "", "shuffle": "",
     "repeat": "", "repeat_one": "", "volume": "", "volume_low": "", "mute": "",
     "close": "", "check": "", "chevron": "", "play_small": ""}


# --- curvas y tiempo ---
def ease(t):
    """Salida cúbica 0..1."""
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def out_back(t, c=1.0):
    """Salida con rebote leve (c=1,0 suave; 1,4 el de la rueda)."""
    t = max(0.0, min(1.0, t))
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def approach(v, target, dt, secs):
    """Mueve v hacia target a velocidad constante (recorre 0..1 en `secs`). Interrumpible: solo cambia el objetivo."""
    step = min(dt, 0.033) / secs if secs > 0 else 1.0  # un tirón de la máquina no se salta media animación
    return min(target, v + step) if v < target else max(target, v - step)


def smooth(v, goal, dt, secs):
    """Exponencial: llega al 99 % en `secs`, arranca rápido y no se invierte al cambiar de objetivo (hover, chips)."""
    v += (goal - v) * (1 - math.exp(-min(dt, 0.033) * 4.6 / max(secs, 1e-3)))
    return goal if abs(goal - v) < 1e-3 else v


def spring(x, v, goal, dt, k=420.0, d=30.0):
    """Muelle amortiguado -> (x, v). k=420,d=30: rebote 3 %, ~260 ms (interruptor, pestañas); k=520,d=24: rebote 14 % (corazón)."""
    dt = min(dt, 0.033)
    v += (k * (goal - x) - d * v) * dt
    return x + v * dt, v


def dur(secs, look):
    """Modo Ligera: todo en 100 ms como mucho."""
    return min(secs, 0.10) if look.light else secs


def lerp(a, b, t):
    return a + (b - a) * t


class Anims:
    """Escalares por clave (hover, pulsado, interruptor…). Una sola llamada a `to`/`spring` por clave y fotograma.

    Una clave nueva parte de su objetivo (sin animación): para una entrada, llama antes a `snap(clave, 0)`.
    """

    def __init__(self):
        self.v, self.goal, self.vel = {}, {}, {}

    def to(self, key, goal, dt, secs, curve="ease"):
        """Avanza un paso hacia `goal`. curve "ease": tiempo lineal + salida cúbica (entradas y salidas de paneles,
        duración exacta); "exp": exponencial (hover, chips, dock al salir: no arranca parado al invertir)."""
        self.goal[key] = goal
        if curve == "exp":
            cur = self.v[key] = smooth(self.v.get(key, goal), goal, dt, secs)
            return cur
        cur = self.v[key] = approach(self.v.get(key, goal), goal, dt, secs)
        return ease(cur)

    def spring(self, key, goal, dt, k=420.0, d=30.0):
        """Muelle (interruptor, subrayado, corazón): puede pasarse un poco de 1; recorta al pintar."""
        self.goal[key] = goal
        x, v = spring(self.v.get(key, goal), self.vel.get(key, 0.0), goal, dt, k, d)
        self.v[key], self.vel[key] = x, v
        return x

    def snap(self, key, value):
        self.v[key] = self.goal[key] = value
        self.vel[key] = 0.0

    def clear(self, prefix=""):
        for d in (self.v, self.goal, self.vel):
            for k in [k for k in d if str(k).startswith(prefix)]:
                del d[k]

    def busy(self):
        return any(abs(self.v[k] - g) > 1e-3 or abs(self.vel.get(k, 0.0)) > 0.02 for k, g in self.goal.items())


# --- color ---
def accent(rgb, light=False):
    """Acento de la interfaz a partir del color de la carátula: vivo y claro (texto blanco legible encima)."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    s = max(0.55, min(0.85, s))
    v = max(0.62, min(0.92, v))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return QColor(round(r * 255), round(g * 255), round(b * 255))


def alpha(c, a):
    """Copia de un QColor con alfa 0..1."""
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


WHITE = QColor(255, 255, 255)
TEXT, TEXT_2, TEXT_3 = alpha(WHITE, 0.92), alpha(WHITE, 0.62), alpha(WHITE, 0.50)


class Look:
    """Contexto de dibujo de un fotograma: lo que las vistas necesitan saber de la ventana."""

    def __init__(self, rgb=(120, 120, 255), light=False, paper=False, family="Segoe UI"):
        self.rgb, self.light, self.paper, self.family = tuple(rgb), light, paper, family
        self.accent = accent(rgb)
        lin = [(c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
               for c in (self.accent.red(), self.accent.green(), self.accent.blue())]
        lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]  # luminancia relativa: texto oscuro si el acento es claro
        self.accent_text = QColor(16, 16, 20) if lum > 0.30 else QColor(255, 255, 255)


# --- fuentes ---
_fonts = {}


def font(px, weight=QFont.Normal, family=None, tracking=0.0, tabular=False):
    """Segoe UI Variable: «Text» para tamaños pequeños, «Display» desde 20 px. weight: 400, 500, 600… o QFont.Weight."""
    weight = int(getattr(weight, "value", weight))
    family = family or ("Segoe UI Variable Display" if px >= 20 else "Segoe UI Variable Text")
    key = (round(px), weight, family, tracking, tabular)
    if key not in _fonts:
        f = QFont(family)
        f.setPixelSize(max(6, round(px)))
        f.setWeight(QFont.Weight(weight))
        if tracking:
            f.setLetterSpacing(QFont.AbsoluteSpacing, tracking)
        if tabular:
            try:
                f.setFeature(QFont.Tag("tnum"), 1)  # Qt >= 6.7; si no existe, cifras normales
            except (AttributeError, TypeError, ValueError):
                pass
        _fonts[key] = f
    return _fonts[key]


def icon_font(px):
    key = ("icon", round(px))
    if key not in _fonts:
        f = QFont("Segoe MDL2 Assets")
        f.setPixelSize(max(6, round(px)))
        _fonts[key] = f
    return _fonts[key]


def text(p, rect, s, px, color=TEXT, weight=QFont.Normal, align=Qt.AlignLeft | Qt.AlignVCenter, elide=True,
         family=None, tracking=0.0, tabular=False):
    """Texto de una línea con puntos suspensivos si no cabe."""
    f = font(px, weight, family, tracking, tabular)
    if elide:
        s = QFontMetricsF(f).elidedText(s, Qt.ElideRight, rect.width())
    p.setFont(f)
    p.setPen(color)
    p.drawText(rect, int(align), s)


def text_width(s, px, weight=QFont.Normal, family=None):
    return QFontMetricsF(font(px, weight, family)).horizontalAdvance(s)


def glyph(p, rect, name, px, color=TEXT):
    p.setFont(icon_font(px))
    p.setPen(color)
    p.drawText(rect, int(Qt.AlignCenter), G.get(name, name))


# --- superficies ---
_shadows = OrderedDict()


def shadow_pixmap(w, h, radius, blur, opacity):
    """Sombra suave en caché (un QPixmap por tamaño): borde de `blur` px alrededor del rectángulo w×h."""
    key = (round(w), round(h), radius, blur, opacity)
    pm = _shadows.get(key)
    if pm is None:
        pad = int(blur * 2)
        small = 4  # se pinta pequeña y se estira suave: es lo más barato que parece un desenfoque
        img = QImage(max(1, round(w + 2 * pad) // small), max(1, round(h + 2 * pad) // small), QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor(0, 0, 0, round(255 * opacity)))
        q.drawRoundedRect(QRectF((pad - blur / 2) / small, (pad - blur / 2) / small, (w + blur) / small, (h + blur) / small),
                          (radius + blur / 2) / small, (radius + blur / 2) / small)
        q.end()
        big = img.scaled(round(w + 2 * pad), round(h + 2 * pad), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        pm = QPixmap.fromImage(big)
        pm.pad = pad
        _shadows[key] = pm
        if len(_shadows) > 10:
            _shadows.popitem(last=False)
    return pm


def glass(p, rect, radius, look, *, blur=None, tint=0.62, shadow=(28, 0.28, 10)):
    """Superficie de vidrio: sombra, (instantánea difuminada), velo oscuro, brillo superior y borde de luz.

    blur: QPixmap del tamaño de la ventana ya difuminado (se recorta al rectángulo) o None.
    shadow: (difusión px, opacidad, desplazamiento y px) o None. En Ligera no hay sombra ni blur.
    """
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    if shadow and not look.light:
        sh = shadow_pixmap(rect.width(), rect.height(), radius, shadow[0], shadow[1])
        p.drawPixmap(QPointF(rect.x() - sh.pad, rect.y() - sh.pad + shadow[2]), sh)
    p.save()
    p.setClipPath(path)
    if look.paper:
        p.fillPath(path, QColor(20, 20, 20, 238))
    elif look.light or blur is None:
        p.fillPath(path, QColor(14, 14, 18, 252 if look.light else round(255 * max(tint, 0.8))))
    else:
        p.drawPixmap(rect, blur, rect)
        p.fillPath(path, QColor(10, 10, 14, round(255 * tint)))
        top = QLinearGradient(rect.topLeft(), rect.bottomLeft())  # luz suave arriba
        top.setColorAt(0, alpha(WHITE, 0.07))
        top.setColorAt(0.35, alpha(WHITE, 0.0))
        p.fillPath(path, top)
    p.restore()
    edge = QLinearGradient(rect.topLeft(), rect.bottomLeft())  # borde de luz: más claro arriba
    edge.setColorAt(0, alpha(WHITE, 0.28))
    edge.setColorAt(1, alpha(WHITE, 0.07))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(edge, 1))
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


def blur_of(image, size):
    """Instantánea difuminada: 1/16 y de vuelta al tamaño `size` (una vez al abrir; se suelta al cerrar)."""
    small = image.scaled(max(1, image.width() // 16), max(1, image.height() // 16), Qt.IgnoreAspectRatio,
                         Qt.SmoothTransformation)
    return QPixmap.fromImage(small.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))


# --- piezas ---
def press_scale(t):
    """Escala de un botón pulsado: 0 (suelto) … 1 (pulsado) → 1,00 … 0,96."""
    return 1 - 0.04 * t


def hover_bg(p, rect, radius, hover, press=0.0):
    """Fondo de un botón sin caja: aparece solo con el ratón (blanco 8 %) y se aprieta al pulsar (14 %)."""
    a = 0.08 * hover + 0.06 * press
    if a > 0.004:
        p.setPen(Qt.NoPen)
        p.setBrush(alpha(WHITE, a))
        p.drawRoundedRect(rect, radius, radius)


def switch(p, rect, on, hover, look):
    """Interruptor 40×22 (`on` 0..1 ya animado, con rebote leve si viene de out_back)."""
    r = rect.height() / 2
    mix = max(0.0, min(1.0, on))
    track = QColor(round(lerp(255, look.accent.red(), mix)), round(lerp(255, look.accent.green(), mix)),
                   round(lerp(255, look.accent.blue(), mix)), round(lerp(46 + 15 * hover, 255, mix)))
    p.setPen(QPen(alpha(WHITE, 0.12 * (1 - mix)), 1))
    p.setBrush(track)
    p.drawRoundedRect(rect, r, r)
    k = rect.height() - 4
    x = rect.x() + 2 + (rect.width() - 4 - k) * max(0.0, min(1.0, on))  # con muelle `on` puede pasarse
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 64))  # sombra del pomo
    p.drawEllipse(QRectF(x - 0.5, rect.y() + 3, k + 1, k + 1))
    p.setBrush(QColor(255, 255, 255, round(235 + 20 * mix)))
    p.drawEllipse(QRectF(x, rect.y() + 2, k, k))


def slider(p, rect, value, hover, look, thumb=12.0):
    """Pista de 4 px de borde a borde; el pomo solo se ve con ratón o arrastre (hover 0..1)."""
    cy, x0, x1 = rect.center().y(), rect.left(), rect.right()
    h = 3.0 + 2.0 * hover
    p.setPen(Qt.NoPen)
    p.setBrush(alpha(WHITE, 0.22))
    p.drawRoundedRect(QRectF(x0, cy - h / 2, x1 - x0, h), h / 2, h / 2)
    xv = x0 + (x1 - x0) * max(0.0, min(1.0, value))
    p.setBrush(look.accent)
    p.drawRoundedRect(QRectF(x0, cy - h / 2, xv - x0, h), h / 2, h / 2)
    if hover > 0.01:
        r = thumb / 2 * (0.4 + 0.6 * hover)
        p.setBrush(QColor(0, 0, 0, 77))
        p.drawEllipse(QPointF(xv, cy + 1), r + 0.5, r + 0.5)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QPointF(xv, cy), r, r)


def focus_ring(p, rect, radius, look):
    """Anillo de foco de teclado: 2 px, acento 55 %, a 2 px del elemento."""
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(alpha(look.accent, 0.55), 2))
    r = rect.adjusted(-2, -2, 2, 2)
    p.drawRoundedRect(r, radius + 2, radius + 2)


def fmt_time(s):
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}"


def play_icon(p, c, playing, size, color):
    """Play (triángulo relleno de vértices suaves) o pausa (dos barras) centrado en c: el glifo de la fuente sale hueco."""
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    if playing:  # sonando: botón de pausa
        w, h, gap = size * 0.26, size * 0.82, size * 0.22
        for x in (c.x() - gap / 2 - w, c.x() + gap / 2):
            p.drawRoundedRect(QRectF(x, c.y() - h / 2, w, h), 1.5, 1.5)
        return
    path = QPainterPath()
    h, w = size * 0.9, size * 0.78
    x0 = c.x() - w * 0.38
    path.moveTo(x0, c.y() - h / 2)
    path.lineTo(x0 + w, c.y())
    path.lineTo(x0, c.y() + h / 2)
    path.closeSubpath()
    p.setPen(QPen(color, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))  # el trazo redondea los vértices
    p.drawPath(path)

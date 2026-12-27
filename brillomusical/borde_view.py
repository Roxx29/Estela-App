"""Borde «Según el estilo»: pinta el borde propio de cada estilo de letra.

Cada borde es una función paint(p, c) que dibuja en coordenadas de la cinta: x = s (a lo largo del
perímetro) e y = d (hacia dentro, 0..c.T). Se la llama una vez por tramo visible [c.s0, c.s1]; el giro,
el recorte de la franja, el halo de fondo y la opacidad los pone este módulo.
Los módulos borde_a/b/c/d registran BORDERS = {estilo: (paint, halo)}.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPixmap, QPolygonF, QRadialGradient,
                           QTransform)

from . import arc, borde, effects

BORDERS = {}


class Ctx:
    """Todo lo que un borde necesita en un fotograma."""

    def __init__(self, now, w, h, t, cols, energy, light, ev, cache, dpr, section=("normal", False), st=None):
        self.now, self.w, self.h, self.T, self.P = now, w, h, t, 2 * (w + h)
        self.energy, self.light, self.ev, self.cache, self.dpr = energy, light, ev, cache, dpr
        self.cols = [tuple(round(v * 255) for v in c) for c in cols]  # 3 colores de la carátula (RGB 0..255)
        self.beat = ev.flash(now)  # golpe 0..1, limitado a < 3 por segundo
        self.drop_age = now - ev.drops[-1] if ev.drops else 1e9
        self.drop = effects.env(self.drop_age, 0.15, 1.5)  # oleada del momento fuerte
        self.word = effects.env(now - ev.words[-1][0], 0.05, 0.3) if ev.words else 0.0  # solo para efectos locales
        self.line = effects.env(now - ev.lines[-1][0], 0.08, 0.6) if ev.lines else 0.0
        # parte de la canción, sin saltos: chorus 0..1 y lift 0..1 (calma ~0,15 · estrofa ~0,4 · estribillo ~0,75 · drop ~1)
        st = {} if st is None else st
        self.chorus = arc.ramp(st, "chorus", 1.0 if section[1] else 0.0, now, arc.CHORUS_IN)
        self.lift = arc.lift_of(arc.mood_level(st, section[0], now), self.chorus, self.drop, energy)
        self.s0 = self.s1 = 0.0

    def color(self, i=0, alpha=1.0, white=0.0, black=0.0):
        """Color i de la carátula, aclarado hacia blanco u oscurecido."""
        rgb = (v + (255 - v) * white for v in self.cols[i % 3])
        return QColor(*(round(v * (1 - black)) for v in rgb), max(0, min(255, round(alpha * 255))))

    def items(self, spacing, margin=None):
        """(i, s) de elementos cada ~spacing px visibles en este tramo."""
        return borde.items(spacing, self.s0, self.s1, self.P, self.T if margin is None else margin)

    def visible(self, s, margin=None):
        """La s equivalente dentro de este tramo (el contorno es circular), o None si no se ve."""
        m = self.T if margin is None else margin
        mid = (self.s0 + self.s1) / 2
        x = mid + borde.dist(s, mid, self.P)
        return x if self.s0 - m <= x <= self.s1 + m else None

    def sprite(self, i=0, white=0.0, core=0.25):
        """Punto de luz 64×64 del color i, en caché."""
        col = self.color(i, white=round(white, 1))
        key = ("dot", col.rgb() // 0x040404, core)
        pm = self.cache.get(key)
        if pm is None:
            pm = QPixmap(64, 64)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            g = QRadialGradient(QPointF(32, 32), 32)
            g.setColorAt(0, QColor(255, 255, 255))
            g.setColorAt(core, col)
            col.setAlpha(0)
            g.setColorAt(1, col)
            q.fillRect(pm.rect(), g)
            q.end()
            self.cache[key] = pm
        return pm

    def dot(self, p, s, d, r, i=0, alpha=1.0, white=0.0):
        """Punto de luz de radio r en (s, d)."""
        p.setOpacity(max(0.0, min(1.0, alpha)))
        p.drawPixmap(QRectF(s - r, d - r, 2 * r, 2 * r), self.sprite(i, white), QRectF(0, 0, 64, 64))
        p.setOpacity(1.0)


def paint(p, style, strip, c):
    """Pinta en la franja `strip` (p ya en coordenadas de pantalla) el borde del estilo."""
    fn = BORDERS.get(style, BORDERS["constellation"])[0]
    w, h = c.w, c.h
    for edge, c.s0, c.s1, poly in borde.passes(strip, w, h, c.T):
        p.save()
        clip = QPolygonF([QPointF(x, y) for x, y in poly])
        path = QPainterPath()
        path.addPolygon(clip)
        p.setClipPath(path)
        o = borde.to_screen(edge, 0, 0, w, h)
        a, b = borde.to_screen(edge, 1, 0, w, h), borde.to_screen(edge, 0, 1, w, h)
        p.setTransform(QTransform(a[0] - o[0], a[1] - o[1], b[0] - o[0], b[1] - o[1], o[0], o[1]), True)
        p.setPen(Qt.NoPen)
        p.setRenderHint(QPainter.Antialiasing, not c.light)
        fn(p, c)
        p.restore()


def halo(style):
    """Opacidad del halo suave de fondo que comparte el borde de siempre."""
    return BORDERS.get(style, BORDERS["constellation"])[1]


from . import borde_a, borde_b, borde_c, borde_d  # noqa: E402  (imports explícitos para PyInstaller)

for _m in (borde_a, borde_b, borde_c, borde_d):
    BORDERS.update(_m.BORDERS)

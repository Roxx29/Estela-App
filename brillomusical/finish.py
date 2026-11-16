"""Capa de acabado común a todos los estilos de letra: grano, viñeta y resplandor de la palabra que suena.

Todo se hornea una vez (mosaico de grano, viñeta del tamaño de la ventana, resplandor por palabra) y por
fotograma solo se vuelca. En calidad Ligera no se pinta nada.
"""
import math
import random
from collections import OrderedDict

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRadialGradient

GRAIN_ALPHA, GRAIN_FPS, GRAIN_MAX_PX = 10, 12, 4_000_000  # por encima de ~4 MP el grano cuesta demasiado
VIGNETTE, VIGNETTE_PAPER, VIGNETTE_FROM, VIGNETTE_BEAT = 0.45, 0.25, 0.55, 0.06
BLOOM_MARGIN, BLOOM_BLUR, BLOOM_CACHE = 0.35, 3, 120  # margen (·alto del texto), px del margen ya reducido, entradas
DRIFT = 6  # px de deriva del fondo (más de 8 marea)


def drift(now):
    """Desplazamiento lento del fondo para dar profundidad (Lissajous, no sigue al ratón)."""
    return (DRIFT * math.sin(2 * math.pi * 0.05 * now), DRIFT * math.sin(2 * math.pi * 0.037 * now + 1.3))


class Finish:
    def __init__(self):
        self.grain = self.vignette = self.vig_key = None
        self.blooms = OrderedDict()  # caché LRU aparte de la de etiquetas (no la llena al doble de ritmo)

    def draw(self, p, w, h, now, beat, light, paper=False, grain=True):
        """Grano y viñeta sobre el estilo ya pintado. paper: fondo claro (Cinta), todo a media fuerza."""
        if light:
            return
        dpr = p.device().devicePixelRatioF()
        if grain and w * h * dpr * dpr <= GRAIN_MAX_PX:
            if self.grain is None:
                rnd = random.Random(7)
                g = QImage(128, 128, QImage.Format_ARGB32)
                for y in range(128):
                    for x in range(128):
                        v = rnd.randint(0, 255)
                        g.setPixelColor(x, y, QColor(v, v, v, GRAIN_ALPHA))
                self.grain = QPixmap.fromImage(g)
            if self.grain.devicePixelRatio() != dpr:  # a los píxeles reales: con escala 125-150 % no se reescala
                self.grain.setDevicePixelRatio(dpr)
            f = int(now * GRAIN_FPS)
            p.setOpacity(0.5 if paper else 1.0)
            p.drawTiledPixmap(QRectF(0, 0, w, h), self.grain, QPointF((f * 37) % 128, (f * 71) % 128))
        if self.vig_key != (w, h, paper, dpr):
            self.vig_key = (w, h, paper, dpr)
            self.vignette = QPixmap(round(w * dpr), round(h * dpr))  # a los píxeles reales, como el grano
            self.vignette.setDevicePixelRatio(dpr)
            self.vignette.fill(Qt.transparent)
            q = QPainter(self.vignette)
            grad = QRadialGradient(QPointF(w / 2, h / 2), math.hypot(w, h) / 2)
            grad.setColorAt(VIGNETTE_FROM, QColor(0, 0, 0, 0))
            top = (VIGNETTE_PAPER if paper else VIGNETTE) * (1 + VIGNETTE_BEAT)  # horneada con el golpe a tope
            grad.setColorAt(1, QColor(0, 0, 0, round(255 * top)))
            q.fillRect(QRectF(0, 0, w, h), grad)
            q.end()
        p.setOpacity((1 + VIGNETTE_BEAT * beat) / (1 + VIGNETTE_BEAT))
        p.drawPixmap(0, 0, self.vignette)
        p.setOpacity(1.0)

    def bloom(self, pm, rgb):
        """Resplandor de un texto ya dibujado: su silueta del color `rgb`, difuminada al reducirla. En caché."""
        key = (pm.cacheKey(), rgb)
        out = self.blooms.get(key)
        if out is None:
            m = max(1, round(BLOOM_MARGIN * pm.height()))
            big = QImage(pm.width() + 2 * m, pm.height() + 2 * m, QImage.Format_ARGB32_Premultiplied)
            big.fill(Qt.transparent)
            q = QPainter(big)
            q.drawPixmap(QRectF(m, m, pm.width(), pm.height()), pm, QRectF(pm.rect()))
            q.setCompositionMode(QPainter.CompositionMode_SourceIn)
            q.fillRect(big.rect(), QColor(*rgb))
            q.end()
            s = min(0.5, BLOOM_BLUR / m)  # el margen queda en ~3 px: ahí difuminar es casi gratis
            small = big.scaled(max(2, round(big.width() * s)), max(2, round(big.height() * s)),
                               Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            for _ in range(2):  # dos medias de 3×3 ≈ gaussiana; se hace una vez por palabra, no por fotograma
                soft = QImage(small.size(), QImage.Format_ARGB32_Premultiplied)
                soft.fill(Qt.transparent)
                q = QPainter(soft)
                q.setCompositionMode(QPainter.CompositionMode_Plus)
                q.setOpacity(1 / 9)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        q.drawImage(dx, dy, small)
                q.end()
                small = soft
            out = self.blooms[key] = QPixmap.fromImage(small)
            if len(self.blooms) > BLOOM_CACHE:
                self.blooms.popitem(last=False)
        else:
            self.blooms.move_to_end(key)
        return out

    def draw_bloom(self, p, pm, target, rgb, strength, spread=1.0):
        """Pinta el resplandor de `pm` alrededor de `target` (el rectángulo del texto) sumando luz."""
        if strength <= 0:
            return
        strength = min(strength, 3.0)
        b = self.bloom(pm, rgb)
        m = BLOOM_MARGIN * target.height()
        r = target.adjusted(-m, -m, m, m)
        if spread != 1.0:
            dx, dy = r.width() * (spread - 1) / 2, r.height() * (spread - 1) / 2
            r.adjust(-dx, -dy, dx, dy)
        old = p.opacity()
        p.setRenderHint(QPainter.SmoothPixmapTransform)  # sin suavizado saldría a bloques
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        while strength > 0:  # más de 1: otra pasada (un tubo de neón satura)
            p.setOpacity(min(1.0, strength))
            p.drawPixmap(r, b, QRectF(b.rect()))
            strength -= 1
        p.setOpacity(old)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)

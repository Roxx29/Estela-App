"""Estilos de letra con módulo propio: clave de kinetic.STYLES → módulo con paint(win, p, now, w, h).

Cada módulo pinta todo (fondo incluido) y guarda sus cachés en state(win, clave), que la ventana vacía al
cambiar de canción, de tamaño o de estilo. La lógica pura (sin Qt) va aparte, con su test.
"""
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap

from . import effects, sinletra

VIEWS = {}


def state(win, key):
    """Diccionario de cachés del estilo `key` en esta ventana."""
    return win.views.setdefault(key, {})


def status(win, p, rgb=(255, 255, 255)):
    """Mensajes comunes (sin música, anuncio, sin letra, instrumental). True si ya se pintó y el estilo no sigue."""
    snap = win.snap
    if not snap:
        win._message(p, "Pon música en tu reproductor ♪", rgb=rgb)
    elif snap["ad"]:
        win._message(p, "Anuncio · la música vuelve enseguida", rgb=rgb)
    elif not win.lines:
        win._message(p, win.status or "♪", rgb=rgb)
    elif win.in_gap():
        win._message(p, "♪", rgb=rgb)
    else:
        return False
    return True


class Solo:
    """Señales del modo sin letra para un fotograma (título y artista ya van como líneas de letra).

    level 0..1 (opacidad del modo), pos (posición de la canción), beat/drop/energy 0..1.
    """

    def __init__(self, win, level, pos, now):
        self.win, self.level, self.pos = win, level, pos
        self.beat = effects.env(now - win.beat_t, 0.04, 0.25)
        self.drop = effects.env(now - win.drop_t, 0.08, 1.8)
        self.energy = max(0.0, min(1.0, win.backdrop.energy or 0.0))

    def levels(self, n):
        """n alturas 0..1 del visualizador (graves primero)."""
        return sinletra.levels(n, self.pos, self.energy, self.beat, self.drop)

    def cover(self, side):
        """Carátula cuadrada de `side` px lógicos (en caché); sin portada, un degradado del color con ♪."""
        win = self.win
        img, dpr = win.cover.img, win.devicePixelRatioF()
        n = max(8, round(side * dpr))
        key = (img.cacheKey() if img is not None else tuple(win.rgb), n, dpr)
        pm = win.solo_covers.get(key)
        if pm is None:
            if len(win.solo_covers) > 7:
                win.solo_covers.clear()
            if img is not None:
                pm = QPixmap.fromImage(img.scaled(n, n, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            else:
                pm = QPixmap(n, n)
                q = QPainter(pm)
                g = QLinearGradient(QPointF(0, 0), QPointF(n, n))
                g.setColorAt(0, QColor(*win.rgb))
                g.setColorAt(1, QColor(*win.rgb).darker(300))
                q.fillRect(pm.rect(), g)
                font = QFont(win.family)
                font.setPixelSize(max(8, n // 2))
                q.setFont(font)
                q.setPen(QColor(255, 255, 255, 190))
                q.drawText(pm.rect(), Qt.AlignCenter, "♪")
                q.end()
            pm.setDevicePixelRatio(dpr)
            win.solo_covers[key] = pm
        return pm


def solo(win, now=None):
    """Solo del fotograma, o None si el modo sin letra no está puesto (hay letra, mensaje o anuncio)."""
    snap = win.snap
    if not snap or snap["ad"] or not win.solo_spans:
        return None
    pos = win.position()
    level = sinletra.level(win.solo_spans, pos)
    return Solo(win, level, pos, time.monotonic() if now is None else now) if level > 0.001 else None


def blit(p, pm, cx, cy, scale=1.0, alpha=1.0):
    """Pinta un QPixmap centrado en (cx, cy) con escala y opacidad; devuelve el rectángulo destino."""
    dpr = pm.devicePixelRatio()
    w, h = pm.width() / dpr * scale, pm.height() / dpr * scale
    r = QRectF(cx - w / 2, cy - h / 2, w, h)
    p.setOpacity(max(0.0, min(1.0, alpha)))
    p.drawPixmap(r, pm, QRectF(pm.rect()))
    return r



# al final: cada vista importa este módulo (state, status, blit); imports explícitos para que PyInstaller los vea
from . import (arcade_view, aurora_view, chalk_view, comic_view, cubes_view, dust_view, fireworks_view,  # noqa: E402
               flap_view, garden_view, glass_view, hologram_view, ink_view, lava_view, marquee_view, origami_view,
               poster_view, stitch_view, storm_view, terminal_view, tide_view, vinyl_view)
from . import (blueprint_view, chrome_view, eclipse_view, frost_view, lantern_view, laser_view, noir_view,  # noqa: E402
               prism_view, ransom_view, tunnel_view)

VIEWS.update(terminal=terminal_view, ink=ink_view, vinyl=vinyl_view, aurora=aurora_view, poster=poster_view,
             dust=dust_view, tide=tide_view, glass=glass_view, chalk=chalk_view, origami=origami_view,
             lava=lava_view, cubes=cubes_view, fireworks=fireworks_view, marquee=marquee_view, arcade=arcade_view,
             comic=comic_view, hologram=hologram_view, flap=flap_view, garden=garden_view, storm=storm_view,
             stitch=stitch_view, eclipse=eclipse_view, lantern=lantern_view, laser=laser_view, ransom=ransom_view,
             frost=frost_view, noir=noir_view, prism=prism_view, blueprint=blueprint_view, tunnel=tunnel_view,
             chrome=chrome_view)

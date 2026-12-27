import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from brillomusical import borde, borde_view, glow, kinetic, quality  # noqa: E402
from tests.test_constellation import FACTOR_CI, Frames  # noqa: E402

app = QApplication.instance() or QApplication([])
RGB, PALETTE = (230, 80, 90), [(230, 80, 90), (90, 150, 240), (250, 200, 80)]


def make(style, w=1920, h=1080, setting="high"):
    """Borde de verdad sin mostrar sus ventanas, en una pantalla de w×h."""
    g = glow.Glow(Frames(), quality.Governor(setting))
    g.enabled = False
    g.watch.stop()
    g.screen = QRect(0, 0, w, h)
    t = glow.THICK
    for s, r in zip(g.strips, (QRect(0, 0, w, t), QRect(0, h - t, w, t), QRect(0, t, t, h - 2 * t),
                               QRect(w - t, t, t, h - 2 * t))):
        s.setGeometry(r)
        s.build_mask(g.screen, 1.0)
    g.set_palette(PALETTE)
    g.set_target(RGB, 1.0)
    g.cur = g.target
    g.mode = g.prev_mode = "style"
    g.style = g.prev_style = style
    g.energy = 0.6
    return g


def render(g, target):
    """Pinta las 4 franjas, cada una en su capa (como sus ventanas), y las suma sobre target."""
    q = QPainter(target)
    for s in g.strips:
        layer = blank(s.width(), s.height())
        s.render(layer, QPoint(), QRegion(), QWidget.DrawChildren)
        q.drawImage(s.x(), s.y(), layer)
    q.end()


def blank(w, h):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    return img


class Geometry(unittest.TestCase):
    def test_los_tramos_cubren_todo_el_contorno_sin_repetir(self):
        w, h, t = 1920, 1080, 60
        spans = sorted((s0, s1) for strip in range(4) for _, s0, s1, _ in borde.passes(strip, w, h, t))
        self.assertEqual(spans[0][0], 0)
        self.assertEqual(spans[-1][1], 2 * (w + h))
        for (_, a1), (b0, _) in zip(spans, spans[1:]):
            self.assertEqual(a1, b0)

    def test_to_screen_es_continuo_en_las_esquinas(self):
        w, h = 1920, 1080
        for s, a, b, xy in ((w, 0, 3, (w, 0)), (w + h, 3, 1, (w, h)), (2 * w + h, 1, 2, (0, h))):
            self.assertEqual(borde.to_screen(a, s, 0, w, h), xy)
            self.assertEqual(borde.to_screen(b, s, 0, w, h), xy)

    def test_items_cierran_sin_costura(self):
        ids = [i for i, _ in borde.items(100, 0, 999, 1000)]
        self.assertEqual(ids, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual([i for i, _ in borde.items(100, 950, 1050, 1000)], [0])
        self.assertEqual(borde.dist(5, 995, 1000), 10)

    def test_los_golpes_no_pasan_de_3_subidas_por_segundo(self):
        ev = borde.Events()
        for i in range(160):
            ev.beat(i / 16)
        self.assertGreaterEqual(ev.flashes[-1] - ev.flashes[-2], borde.MIN_FLASH_GAP)
        self.assertEqual(ev.n_beats, 160)

    def test_hay_un_borde_por_estilo(self):
        self.assertEqual(set(borde_view.BORDERS), set(kinetic.STYLES))
        self.assertEqual(len({fn for fn, _ in borde_view.BORDERS.values()}), len(kinetic.STYLES))


class Pausa(unittest.TestCase):
    def test_en_pausa_no_se_mueve_y_un_momento_fuerte_sin_golpes_no_falla(self):
        clock = [3000.0]
        real = time.monotonic
        time.monotonic = lambda: clock[0]
        self.addCleanup(setattr, time, "monotonic", real)
        for style in kinetic.STYLES:
            g = make(style, 640, 360)
            g.drop()
            render(g, blank(640, 360))
            g.set_target(RGB, 0.35)
            shots = []
            for wait in (5.0, 2.0):
                clock[0] += wait
                img = blank(640, 360)
                render(g, img)
                shots.append(img)
            self.assertEqual(shots[0], shots[1], style)


class Painting(unittest.TestCase):
    W, H = 1920, 1080

    def setUp(self):
        self.clock = [1000.0]
        real = time.monotonic
        time.monotonic = lambda: self.clock[0]
        self.addCleanup(setattr, time, "monotonic", real)

    def test_presupuesto_por_fotograma(self):
        """Las 4 franjas a 1920×1080 en menos de 6 ms (la mejor de tres tandas; lo normal son 2-4)."""
        img = blank(self.W, self.H)
        for setting in ("high", "light"):
            for style in kinetic.STYLES:
                g = make(style, self.W, self.H, setting)
                g.set_section("intense", True)  # el caso más cargado: estribillo a tope
                runs = []
                for _ in range(3):
                    spent = 0.0
                    for n in range(30):
                        self.clock[0] += 1 / 30
                        if n % 12 == 0:
                            g.beat()
                        if n % 8 == 0:
                            g.word(0.3)
                        if n == 10:
                            g.drop()
                        g.paint_ms = 0.0
                        render(g, img)
                        spent += g.paint_ms
                    runs.append(spent / 30)
                print(f"\nborde {style} {setting}: {min(runs):.2f} ms")
                with self.subTest(style=style, setting=setting):
                    self.assertLess(min(runs), 6 * FACTOR_CI)

    def test_sin_destellos_de_mas_de_3_por_segundo(self):
        """Con golpes a 8/s y palabras a 5/s, el brillo medio del borde no sube de golpe más de 3 veces por segundo."""
        w, h = 640, 360
        for style in kinetic.STYLES:
            g = make(style, w, h)
            lum = []
            for n in range(90):
                self.clock[0] += 1 / 30
                if n % 4 == 0:
                    g.beat()
                if n % 6 == 0:
                    g.word(0.2)
                if n == 45:
                    g.drop()
                img = blank(w, h)
                render(g, img)
                small = img.copy().scaled(64, 36).convertToFormat(QImage.Format_Grayscale8)
                lum.append(sum(bytes(small.constBits())) / (64 * 36 * 255))
            area = 1 - (w - 120) * (h - 120) / (w * h)  # parte de la pantalla que ocupa el borde
            rises, low, high = [], lum[0] / area, False
            for n, v in enumerate(lum):
                v /= area
                if not high:
                    low = min(low, v)
                if not high and v - low >= 0.10:
                    rises.append(n)
                    high, peak = True, v
                elif high:
                    peak = max(peak, v)
                    if peak - v >= 0.10:
                        high, low = False, v
            self.assertTrue(all(sum(a <= b < a + 30 for b in rises) <= 3 for a in rises), (style, rises))

    def test_reacciona_a_la_musica_y_a_la_letra(self):
        w, h = 640, 360
        for style in kinetic.STYLES:
            shots = []
            for event in (None, "beat", "word"):
                self.clock[0] = 2000.0
                g = make(style, w, h)
                self.clock[0] += 1.0
                if event == "beat":
                    g.beat()
                elif event == "word":
                    g.word(0.4)
                self.clock[0] += 0.1
                img = blank(w, h)
                render(g, img)
                shots.append(img)
            self.assertNotEqual(shots[0], shots[1], (style, "golpe"))
            self.assertNotEqual(shots[0], shots[2], (style, "palabra"))

    def test_sigue_la_fuerza_de_la_cancion(self):
        """Los bordes de los 20 estilos nuevos cambian con la fuerza de la escena (Ctx.lift) y en el estribillo."""
        w, h, now = 640, 360, 3000.37  # fuera de fase entera (la persecución de bombillas va por segundos)
        cols = [tuple(v / 255 for v in rgb) for rgb in PALETTE]
        rich = ("cubes fireworks marquee arcade comic hologram flap garden storm stitch "
                "eclipse lantern laser ransom frost noir prism blueprint tunnel chrome").split()
        for style in rich:
            shots = []
            for lift, chorus in ((0.15, 0.0), (0.85, 0.0), (0.85, 1.0)):
                ev = borde.Events()
                ev.beat(now - 0.1)
                c = borde_view.Ctx(now, w, h, glow.THICK, cols, 0.3, False, ev, {}, 1.0)
                c.lift, c.chorus = lift, chorus
                img = blank(w, h)
                q = QPainter(img)
                for strip in range(4):
                    borde_view.paint(q, style, strip, c)
                q.end()
                shots.append(img)
            self.assertNotEqual(shots[0], shots[1], (style, "fuerza"))
            self.assertNotEqual(shots[1], shots[2], (style, "estribillo"))


if __name__ == "__main__":
    unittest.main()

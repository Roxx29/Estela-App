"""Cómic: tonos, poses a 12 fps, anticipación, cruce, momento firma, tildes y pintura en casos límite."""
import colorsys
import os
import time
import unittest

from brillomusical import color, comic


def _hls(c):
    return colorsys.rgb_to_hls(*(v / 255 for v in c))


COVERS = ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (128, 128, 128), (0, 0, 0),
          (255, 255, 255), (250, 220, 40), (20, 30, 90), (150, 170, 40))


class TestComic(unittest.TestCase):
    def test_tonos(self):
        for rgb in COVERS:
            T = comic.tones(rgb)
            for c in (T.bubble, T.bubble2):
                h, l, s = _hls(c)
                self.assertLess(l, 0.35, rgb)
                self.assertFalse(40 <= h * 360 < 100, (rgb, c))  # sin oliva ni ocre
                pend = color.mix(c, (255, 255, 255), 0.70)
                self.assertGreaterEqual(color.contrast(pend, c), 3.0, rgb)  # pendientes legibles
                self.assertGreaterEqual(color.contrast(T.pop, c), 4.5, rgb)  # la que suena
            for c in (T.page1, T.page2):
                self.assertLessEqual(_hls(c)[2], 0.45, rgb)
            h, l, s = _hls(T.accent)
            self.assertTrue(0.52 <= l <= 0.65 and s >= 0.6, rgb)
        self.assertEqual(comic.tones((128, 128, 128)).accent, comic.tones((0, 0, 0)).accent)  # tono de reserva

    def test_palabra_a_12_fps(self):
        self.assertEqual(comic.word(-1, 0.4), (0.0, 0.0, 0.0, 1.0))
        self.assertNotEqual(comic.word(-0.06, 0.4), comic.word(-1, 0.4))  # anticipación
        self.assertLess(comic.word(-0.06, 0.4)[3], 1.0)
        scales = [comic.word(k * comic.POSE + 0.01, 0.6)[3] for k in range(4)]
        self.assertAlmostEqual(scales[0], 1.08)
        self.assertTrue(scales[0] > scales[1] > scales[2] == scales[3])  # salta y vuelve en 3 poses
        self.assertEqual(comic.word(0.01, 0.6)[1:], comic.word(0.07, 0.6)[1:])  # pose fija 2 fotogramas
        self.assertEqual(comic.word(5, 0.4), (1.0, 0.0, 0.0, 1.0))

    def test_entrada_y_estampado(self):
        self.assertEqual(comic.stamp(10), (1.0, 0.0))
        self.assertGreater(comic.stamp(0.01)[0], 1.1)
        self.assertLess(len(comic.STAMP) * comic.POSE, 0.30)  # bocadillo asentado en < 0,30 s
        delays = [next(t / 1000 for t in range(0, 400) if comic.enter(i, 6, t / 1000)[0] > 0) for i in range(6)]
        gaps = [b - a for a, b in zip(delays, delays[1:])]
        self.assertTrue(all(g > 0 for g in gaps) and gaps[0] > gaps[-1])  # ola que se acorta
        self.assertLessEqual(delays[-1], 0.30)
        self.assertTrue(all(1.0 <= abs(comic.tilt(i)) <= 3.0 for i in range(50)))

    def test_cruce(self):
        times = [0.0, 2.0, 2.6, 4.0, 30.0]
        ends = [1.8, 2.5, 3.9, 6.0, 32.0]
        last = None
        for k in range(0, 3400):
            pos = k / 100
            old, new, a_old, a_new, _ = comic.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            if 0 <= pos <= 6.0:
                self.assertGreater(max(a_old, a_new), 0.0, pos)  # sin fotogramas vacíos
            last = (old, new)
        self.assertEqual(last[1], 4)
        self.assertLess(comic.lines_at(times, ends, 36.0)[3], 0.05)  # la última se funde

    def test_momento_firma(self):
        self.assertEqual(comic.gray(0.05), 1.0)
        self.assertEqual(comic.gray(comic.SNAP), 0.0)
        self.assertIsNone(comic.slide(0.05))
        offs = [comic.slide(comic.FREEZE + k * comic.POSE + 0.01)[0] for k in range(4)]
        self.assertTrue(offs[0] > offs[1] > offs[2] == offs[3] == 0)
        self.assertIsNone(comic.slide(comic.DROP))
        self.assertTrue(1.2 <= comic.DROP <= 1.8)
        self.assertLessEqual(max(comic.flash(t / 1000) for t in range(2000)), 0.18)
        self.assertLess(sum(1 for t in range(2000) if comic.flash(t / 1000)) / 1000, 0.04)  # ≤ 2 fotogramas
        self.assertIsNone(comic.wave(0.2))
        self.assertGreater(comic.wave(0.9)[0], 1.0)
        self.assertGreater(comic.kinetic_lines(0.2), 0.9)
        self.assertEqual(len(comic.drop_panels(1280, 720)), 4)

    def test_onomatopeya_en_margen(self):
        w, h = 1080, 720
        for box in ((140, 230, 940, 420), (40, 200, 1040, 430), (300, 260, 780, 400), (20, 120, 1060, 600)):
            x, y, r = comic.ono_spot(box, 0.13 * h, w, h)
            sx0, sy0, sx1, sy1 = x - r, y - 0.82 * r, x + r, y + 0.82 * r
            self.assertTrue(sx0 >= 0 and sy0 >= 0 and sx1 <= w, box)
            if box[1] - 16 >= 2 * 0.82 * 0.05 * h:  # cabe encima o al lado
                self.assertTrue(sx1 <= box[0] or sx0 >= box[2] or sy1 <= box[1] or sy0 >= box[3], box)

    def test_escena(self):
        self.assertEqual(comic.beacon(3.0, 0.5), comic.beacon(3.0, 0.5))
        self.assertTrue(all(abs(comic.beacon(t / 7, 1.0)) <= 38 for t in range(200)))


class TestComicPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, tildes, tiempos y cachés."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def test_tildes(self):
        from brillomusical import comic_view
        for px in (20, 60, 106):
            img = comic_view._letters("ÁÉÍÓÚÑ", px, (255, 255, 255), 1.0).toImage()
            self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())), px)
            self.assertTrue(all(img.pixelColor(x, img.height() - 1).alpha() == 0 for x in range(img.width())))

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win._apply_style("comic")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            for _ in range(30):  # capas secundarias horneadas
                win.render(pm)
            win.set_drop()
            for _ in range(8):
                win.render(pm)
            self.assertIn("comic", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas (otros agentes pueden cargar la máquina)
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            # barrido reproduciendo cada 16 ms cruzando cambios de línea
            worst = [0.0, 0.0]
            for rep in range(2):
                for k in range(140):
                    win.set_snapshot(dict(snap(2.6 + k * 0.016), playing=True))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst[rep] = max(worst[rep], (time.perf_counter() - t0) * 1000)
            self.assertLess(worst[1], 14 * FACTOR_CI, setting)
            self.assertLess(worst[0], 25 * FACTOR_CI, setting)
            win.close()

    def test_casos_limite(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("comic")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["comic"]
        self.assertLessEqual(len(st["lines"]), 5)
        self.assertLessEqual(len(st["pms"]), 111)
        win.close()

    def test_pausa(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import MODEL, snap
        win = self._win("high", (640, 360))
        win.set_lyrics("", MODEL)
        win._apply_style("comic")
        pm = QPixmap(640, 360)
        for _ in range(30):
            win.set_snapshot(dict(snap(1.3), playing=False))
            win.render(pm)
        a = pm.toImage()
        win.render(pm)
        self.assertEqual(a, pm.toImage())
        win.close()


if __name__ == "__main__":
    unittest.main()

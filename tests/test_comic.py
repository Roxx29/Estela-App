"""Cómic: tonos, estampado, salida, palabra, golpe/drop y pintura en casos límite."""
import colorsys
import os
import time
import unittest

from brillomusical import comic


class TestComic(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (250, 220, 40), (20, 30, 90)):
            c1, c2, pop = comic.tones(rgb)
            for c in (c1, c2):
                self.assertLess(colorsys.rgb_to_hls(*(v / 255 for v in c))[1], 0.45, rgb)
            self.assertIn(pop, (comic.YELLOW, comic.CYAN))
        self.assertEqual(comic.tones((250, 220, 40))[2], comic.CYAN)

    def test_vinetas(self):
        self.assertAlmostEqual(comic.stamp(0)[0], 1.3)
        self.assertAlmostEqual(comic.stamp(comic.STAMP)[0], 1.0)
        self.assertTrue(all(1.0 <= abs(comic.tilt(i)) <= 3.0 for i in range(50)))
        self.assertEqual(comic.leave(0), (0.0, 1.0))
        self.assertIsNone(comic.leave(comic.LEAVE))
        self.assertIsNone(comic.leave(-0.1))

    def test_palabra(self):
        self.assertEqual(comic.word(-1, 0.4), (0.0, 0.0, 0.0, 1.0))
        fill, live, jump, scale = comic.word(0.14, 0.4)
        self.assertTrue(0 < fill < 1 and live == 1 and jump > 0.1 and scale > 1)
        self.assertEqual(comic.word(5, 0.4), (1.0, 0.0, 0.0, 1.0))

    def test_golpe_y_drop(self):
        self.assertEqual(comic.burst(-1), 0.0)
        self.assertEqual(comic.burst(comic.BURST), 0.0)
        self.assertGreaterEqual(comic.FLASH_GAP, 1 / 3)
        self.assertIsNone(comic.drop(comic.DROP))
        self.assertAlmostEqual(comic.drop(0.3)[0], 1.0, delta=0.1)


class TestComicPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("comic")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("comic", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            t0 = time.perf_counter()
            for _ in range(30):
                win.beat()
                win.render(pm)
            self.assertLess((time.perf_counter() - t0) / 30 * 1000, 16 * FACTOR_CI)  # ventana entera, con margen
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("comic")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["comic"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 61)
        win.close()


if __name__ == "__main__":
    unittest.main()

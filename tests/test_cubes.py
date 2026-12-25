"""Cubos: tonos, rodar, salida en cascada, ola y derrumbe, y pintura en casos límite."""
import colorsys
import os
import time
import unittest

from brillomusical import cubes


class TestCubes(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90)):
            for c in cubes.tones(rgb):
                self.assertGreater(colorsys.rgb_to_hsv(*(v / 255 for v in c))[1], 0.4, rgb)

    def test_rueda(self):
        self.assertEqual(cubes.roll(-1), 0)
        self.assertGreater(max(cubes.roll(t / 100) for t in range(32)), 90)  # se pasa y vuelve
        self.assertAlmostEqual(cubes.roll(cubes.ROLL), 90)
        self.assertEqual(cubes.cooled(0.1, 0.4), 0)
        self.assertEqual(cubes.cooled(2, 0.4), 1)

    def test_cascada(self):
        self.assertEqual(cubes.leave(0), 0)
        self.assertGreater(cubes.leave(0.15), cubes.leave(0.08))
        self.assertIsNone(cubes.leave(cubes.LEAVE))
        self.assertIsNone(cubes.leave(-0.1))
        self.assertEqual(cubes.enter(0, 0), 0)
        self.assertEqual(cubes.enter(1, 9), 1)

    def test_ola_y_derrumbe(self):
        self.assertEqual(cubes.wave(0.5, -1), 0)
        self.assertEqual(cubes.wave(0.5, 9), 0)
        self.assertGreater(cubes.wave(0.45, 0.2), 0)
        for delay in (0.0, 1.0):
            self.assertIsNone(cubes.collapse(-0.1, delay))
            self.assertIsNone(cubes.collapse(cubes.DROP, delay))
            self.assertEqual(cubes.collapse(0, delay), 0)
            self.assertGreater(cubes.collapse(0.29, delay), 0.5)  # hundido
            self.assertLess(abs(cubes.collapse(cubes.DROP - 0.001, delay)), 0.1)  # rearmado


class TestCubesPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, cubes_view
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("cubes")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("cubes", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            t0 = time.perf_counter()
            for _ in range(30):
                win.beat()
                win.render(pm)
            self.assertLess((time.perf_counter() - t0) / 30 * 1000, 14 * FACTOR_CI)  # ventana entera, con margen
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("cubes")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["cubes"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 61)
        win.close()


if __name__ == "__main__":
    unittest.main()

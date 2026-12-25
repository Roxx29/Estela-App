"""Lava: tonos legibles, gotas, puentes, nacimiento, golpe, drop, derretido, pintura en casos límite y presupuesto."""
import math
import os
import time
import unittest

from brillomusical import color, lava


class TestLava(unittest.TestCase):
    def test_tinta_legible_sobre_los_dos_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (250, 240, 170), (255, 200, 220),
                    (230, 60, 60), (60, 200, 120), (255, 255, 0)):
            low, high, ink = lava.tones(rgb)
            for c in (low, high):
                self.assertGreaterEqual(color.contrast(c, ink), 3.5, rgb)
            self.assertLess(max(color.contrast(c, (0, 0, 0)) for c in lava.background(rgb)), 1.6, rgb)

    def test_gotas_deterministas_y_suben(self):
        self.assertEqual(lava.ambient(12.3, 11, 1280, 720), lava.ambient(12.3, 11, 1280, 720))
        a, b = lava.ambient(10.0, 11, 1280, 720), lava.ambient(10.2, 11, 1280, 720)
        self.assertGreater(sum(y1 > y2 for (_, y1, _), (_, y2, _) in zip(a, b)), 8)
        for pos in (0, 7, 100, 5000):
            for x, _, r in lava.ambient(pos, 11, 1000, 720):
                self.assertTrue(-r < x < 1000 + r)

    def test_puente(self):
        self.assertIsNotNone(lava.bridge(0, 0, 50, 90, 0, 40))  # solapadas
        self.assertIsNotNone(lava.bridge(0, 0, 50, 120, 0, 40))  # cerca: cuello
        self.assertIsNone(lava.bridge(0, 0, 50, 200, 0, 40))  # lejos
        self.assertIsNone(lava.bridge(0, 0, 50, 5, 0, 10))  # una dentro de otra
        self.assertIsNone(lava.bridge(0, 0, 0, 5, 0, 10))
        widths = [abs(p[0][1] - p[-1][1]) for p in (lava.bridge(0, 0, 50, d, 0, 50) for d in (105, 130, 154))]
        self.assertEqual(widths, sorted(widths, reverse=True))  # el cuello se afina al separarse

    def test_nacimiento_golpe_drop_y_derretido(self):
        self.assertEqual(lava.birth(0)[0], 0.0)
        self.assertEqual(lava.birth(lava.BIRTH), (1.0, lava.birth(9)[1], 1.0))
        self.assertAlmostEqual(lava.birth(9)[1], 1.0)
        self.assertEqual(lava.squash(-1), (1.0, 1.0))
        self.assertEqual(lava.squash(2), (1.0, 1.0))
        sx, sy = lava.squash(0.05)
        self.assertAlmostEqual(sx, 1.08)
        self.assertAlmostEqual(sy, 0.94)
        self.assertLess(min(lava.squash(t / 100)[0] for t in range(60)), 1.0)  # rebote
        self.assertEqual(lava.droplets(-1, 9), [])
        self.assertEqual(lava.droplets(lava.DROP, 9), [])
        self.assertLess(max(d[1] for d in lava.droplets(0.001, 9)), 0.1)  # salen de la gota
        self.assertGreater(max(d[1] for d in lava.droplets(0.5, 9)), 0.6)
        self.assertEqual(lava.melt(0, 3), (0.0, 1.0, 1.0))
        self.assertIsNone(lava.melt(lava.MELT, 3))
        self.assertGreater(lava.melt(0.3, 3)[0], 0)
        self.assertEqual(lava.birth_time(2.0), lava.BIRTH)
        self.assertAlmostEqual(lava.birth_time(0.25), 0.2)
        self.assertEqual(lava.birth(0.2, 0.2)[0], 1.0)
        gaps = [(10.0, 20.0)]
        self.assertEqual([lava.calm(t, gaps) for t in (9.9, 10.0, 15.0, 20.0, 30.0)], [0, 0, 1, 1, 0])
        self.assertAlmostEqual(lava.calm(20.2, gaps), 0.5)


class TestLavaPaint(unittest.TestCase):
    """Se pinta sin fallos en los casos límite: sin letra, franja reservada, voz v2, Ligera, drop, palabra enorme."""

    def test_pinta_cachés_y_presupuesto(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(640, 360)
            win.style = "lava"
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 9.0, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.set_lyrics("", [{"t": 0.0, "end": 4.0, "agent": None, "words": [(0.0, 2.0, "a" * 80, False)]}])
            win.set_snapshot(snap(1.0))
            win.render(pm)
            self.assertIn("lava", win.views)
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(1280, 720)
        pm = QPixmap(1280, 720)
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False)
                                       for j in range(4)]} for i in range(40)])
        win.style = "lava"
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["lava"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 6)
        self.assertLessEqual(len(st["pms"]), 61)
        win.beat()
        n, t0 = 60, time.perf_counter()
        for i in range(n):
            win.set_snapshot(snap(20.0 + i / 60))
            win.render(pm)
        ms = (time.perf_counter() - t0) / n * 1000
        print(f"lava: {ms:.2f} ms/fotograma")
        self.assertLess(ms, 8 * FACTOR_CI)  # objetivo < 6 ms; margen para equipos lentos
        win.close()


if __name__ == "__main__":
    unittest.main()

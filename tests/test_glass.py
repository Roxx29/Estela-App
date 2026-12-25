"""Vitral: vidrios saturados, panel que se enciende, entrada y salida, onda del rosetón, sol del drop y pintura."""
import colorsys
import os
import time
import unittest

from brillomusical import glass


class TestGlass(unittest.TestCase):
    def test_vidrios_saturados_con_cualquier_portada(self):
        for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250), (20, 30, 90), (250, 215, 225)):
            pal = glass.palette(rgb)
            hls = [colorsys.rgb_to_hls(*(c / 255 for c in x)) for x in pal]
            self.assertTrue(all(s > 0.85 and 0.4 < l < 0.55 for _, l, s in hls), rgb)
            self.assertAlmostEqual((hls[3][0] - hls[0][0]) % 1.0, 0.5, delta=0.01)  # complementario

    def test_palabra_se_enciende(self):
        self.assertEqual(glass.lit(-0.1, 0.4), 0.0)
        self.assertEqual(glass.lit(glass.IGNITE, 0.4), 1.0)
        self.assertAlmostEqual(glass.lit(3, 0.4), glass.SUNG)
        self.assertEqual(glass.beam(-0.1, 0.4), 0.0)
        self.assertEqual(glass.beam(0.3, 0.4), 1.0)
        self.assertEqual(glass.beam(2, 0.4), 0.0)

    def test_linea_onda_y_sol(self):
        self.assertEqual(glass.enter(0, 0)[1], 0.0)
        self.assertEqual(glass.enter(3, 30), (0.0, 1.0))
        self.assertLess(glass.enter(0.2, 3)[1], glass.enter(0.2, 0)[1])
        self.assertEqual(glass.leave(0), (0.0, 1.0))
        self.assertIsNone(glass.leave(glass.LINE_OUT))
        self.assertIsNone(glass.leave(0.1, fast=True))
        self.assertGreater(glass.ring(0.05, 0), glass.ring(0.05, 2))  # la onda sale del centro
        self.assertGreater(glass.ring(0.25, 2), 0)
        self.assertIsNone(glass.sweep(-1))
        self.assertIsNone(glass.sweep(glass.SWEEP))
        xs = [glass.sweep(t / 10)[0] for t in range(19)]
        self.assertEqual(xs, sorted(xs))
        self.assertTrue(xs[0] < 0 and xs[-1] > 1)

    def test_piezas_comparten_bordes(self):
        quads = glass.grid(0, 0, 100, 50, 4, 3, 0.3, 1)
        self.assertEqual(len(quads), 12)
        self.assertEqual(quads[0][1], quads[1][0])
        self.assertEqual(quads[0][3], quads[4][0])


class TestGlassPaint(unittest.TestCase):
    """Casos límite (sin letra, franja, palabra larguísima, v2, Ligera, drop), cachés acotadas y presupuesto."""

    def test_pinta(self):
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
            win._apply_style("glass")
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL + [{"t": 40, "end": 44, "agent": "v2",
                                        "words": [(40, 41, "a" * 90, False), (41, 42, "(eh)", True)]}])
            win.reserve_right(200)
            win.set_drop()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 40.5, 60.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("glass", win.views)
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False)
                                       for j in range(4)]} for i in range(40)])
        win._apply_style("glass")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["glass"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 6)
        self.assertLessEqual(len(st["pms"]), 41)
        win.resize(1280, 720)
        big = QPixmap(1280, 720)
        win.set_snapshot(snap(3.0))
        win.render(big)  # hornea
        runs = []
        for _ in range(3):
            win.set_drop()
            win.beat()
            t0 = time.perf_counter()
            for n in range(30):
                win.set_snapshot(snap(3.0 + n / 60))
                win.render(big)
            runs.append((time.perf_counter() - t0) / 30 * 1000)
        print(f"\nvitral: {min(runs):.2f} ms/fotograma (1280×720)")
        self.assertLess(min(runs), 8 * FACTOR_CI)
        win.close()


if __name__ == "__main__":
    unittest.main()

"""Jardín: tonos, tallo y flor, palabra que brota, pétalos, flores del drop y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import garden


class TestGarden(unittest.TestCase):
    def test_tonos_de_reserva(self):
        r, g, b = garden.tones((128, 128, 128))[0]
        self.assertTrue(r > g and r > b)  # gris: rosa
        self.assertGreater(garden.tones((30, 60, 200))[0][2], 150)

    def test_tallo_y_flor(self):
        self.assertEqual(garden.stem(-1), 0.0)
        self.assertEqual(garden.stem(garden.GROW), 1.0)
        self.assertEqual(garden.bloom(0.05, 0.4), (0.0, 0.0))
        self.assertGreater(garden.bloom(0.6, 1.0)[1], garden.bloom(3.0, 1.0)[1])  # la que suena abre más
        self.assertAlmostEqual(garden.bloom(3.0, 1.0)[1], 1.0)

    def test_palabra(self):
        self.assertEqual(garden.word(-1, 0.4)[1], garden.PENDING)
        self.assertEqual(garden.word(0.35, 0.8)[1], 1.0)
        self.assertAlmostEqual(garden.word(5, 0.4)[1], garden.SUNG)

    def test_petalos_balanceo_y_drop(self):
        self.assertIsNone(garden.petal(-0.1, 0, 1))
        self.assertIsNone(garden.petal(garden.LEAVE, 0, 1))
        self.assertGreater(garden.petal(0.55, 0, 1)[0], garden.petal(0.05, 0, 1)[0])  # el viento los lleva
        self.assertLess(abs(garden.sway(0, 1.4, 0) - garden.sway(0, 9, 0)), 0.02)  # amortiguado
        flowers = garden.margin_flowers(32)
        self.assertEqual(len(flowers), 32)
        self.assertTrue(all(x <= 0.11 or x >= 0.89 or y >= 0.78 for x, y, *_ in flowers))
        self.assertTrue(all(y >= 0.60 for _, y, *_ in flowers))  # nada de palos altísimos
        self.assertIsNone(garden.drop_bloom(-1, 0))
        self.assertIsNone(garden.drop_bloom(garden.DROP_LIFE, 0))


class TestGardenPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, garden_view
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("garden")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("garden", win.views)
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
        win._apply_style("garden")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["garden"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 81)
        win.close()


if __name__ == "__main__":
    unittest.main()

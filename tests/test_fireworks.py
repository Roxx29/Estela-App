"""Fuegos: tonos, chispas, cohete, palabra, brasas y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import fireworks as fw


class TestFireworks(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90)):
            self.assertEqual(len(fw.tones(rgb)), 4)
            self.assertTrue(all(max(c) > 180 for c in fw.tones(rgb)), rgb)

    def test_chispas(self):
        self.assertEqual(fw.spray(3, 40), fw.spray(3, 40))  # determinista
        self.assertEqual(len(fw.spray(3, 40)), 40)
        self.assertEqual(fw.spark(1, 0, 0), (0.0, 0.0))
        x, y = fw.spark(1, 0, 1.2)
        self.assertTrue(0.9 < x < 1.0 and y > 0.3)  # se abre y cae
        self.assertEqual((fw.fade(-0.1), fw.fade(fw.LIFE), fw.fade(0.1)), (0.0, 0.0, 1.0))

    def test_cohete_estalla_al_empezar(self):
        self.assertIsNone(fw.rocket(-fw.RISE - 0.01))
        self.assertIsNone(fw.rocket(0))
        self.assertLess(fw.rocket(-0.5), fw.rocket(-0.1))
        self.assertGreater(fw.rocket(-0.001), 0.99)

    def test_palabra_y_brasas(self):
        self.assertEqual(fw.word(-1, 0.4), (fw.GHOST, 0.0, 1.0))
        self.assertEqual(fw.word(0, 0.4)[:2], (1.0, 1.0))
        a, heat, scale = fw.word(5, 0.4)
        self.assertAlmostEqual(a, fw.SUNG)
        self.assertEqual((heat, scale), (0.0, 1.0))
        self.assertEqual(fw.fall(0), (0.0, 1.0))
        self.assertLessEqual(fw.fall(0.05)[1], 0.2)  # casi no se ve: no pisa la línea nueva
        self.assertIsNone(fw.fall(-0.1))
        self.assertIsNone(fw.fall(fw.FALL))


class TestFireworksPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, fireworks_view
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("fireworks")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("fireworks", win.views)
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
        win._apply_style("fireworks")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["fireworks"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 90)
        self.assertLessEqual(len(st["dots"]), 48)
        win.close()


if __name__ == "__main__":
    unittest.main()

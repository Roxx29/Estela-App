"""Marea: tonos, palabra que emerge, línea que se hunde, anillos, onda y pintura en casos límite."""
import colorsys
import os
import time
import unittest

from brillomusical import tide


class TestTide(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (250, 240, 170)):
            for c in tide.tones(rgb):
                self.assertTrue(0.55 <= colorsys.rgb_to_hls(*(v / 255 for v in c))[1] <= 0.66, rgb)
        r, _, b = tide.tones((128, 128, 128))[0]
        self.assertGreater(b, r)  # gris: luz de luna azulada, no roja

    def test_palabra_emerge_con_rebote(self):
        self.assertEqual(tide.word(-1, 0.4), (tide.DEPTH, 0.0, tide.GHOST))
        self.assertAlmostEqual(tide.word(0, 0.4)[0], tide.DEPTH)
        self.assertLess(min(tide.word(t / 100, 0.4)[0] for t in range(38)), -0.05)  # se pasa y vuelve
        self.assertAlmostEqual(tide.word(tide.EMERGE, 0.4)[0], 0.0)
        self.assertEqual(tide.word(5, 0.4), (0.0, tide.SUNG, 0.0))

    def test_hundirse(self):
        self.assertEqual(tide.sink(0, 0), (0.0, 1.0))
        self.assertGreater(tide.sink(0.2, 0)[0], tide.sink(0.2, 3)[0])  # escalonada
        self.assertIsNone(tide.sink(tide.SINK, 0))
        self.assertIsNone(tide.sink(tide.SINK + tide.STAGGER_MAX, 99))
        self.assertIsNone(tide.sink(-0.1, 0))
        self.assertIsNone(tide.sink(0.25, 0, fast=True))

    def test_anillos_y_onda(self):
        self.assertEqual(tide.rings(0.1), [])
        self.assertEqual(len(tide.rings(0.6)), 2)
        self.assertEqual(tide.rings(3), [])
        for drop in (False, True):
            self.assertIsNone(tide.wave(-0.1, drop))
            self.assertIsNone(tide.wave(9, drop))
        self.assertLess(tide.wave(0.2)[0], tide.wave(0.5)[0])
        self.assertLess(abs(tide.bump(1.0, 0.0)), 0.01)


class TestTidePaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, tide_view
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("tide")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("tide", win.views)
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
        win._apply_style("tide")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["tide"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 61)
        win.close()


if __name__ == "__main__":
    unittest.main()

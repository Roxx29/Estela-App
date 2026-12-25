"""Holograma: tonos, franjas, colapso, golpe, anillos, polvo y pintura en casos límite."""
import colorsys
import os
import time
import unittest

from brillomusical import hologram as holo


class TestHologram(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90)):
            for c in holo.tones(rgb):
                self.assertTrue(0.5 <= colorsys.rgb_to_hls(*(v / 255 for v in c))[1] <= 0.66, rgb)
        r, _, b = holo.tones((0, 0, 0))[0]
        self.assertGreater(b, r)  # negra: cian de reserva
        r, _, b = holo.tones((230, 60, 60), (60, 110, 240))[1]
        self.assertGreater(b, r)  # el segundo color de la carátula manda en letra y anillos

    def test_franjas_de_abajo_arriba(self):
        self.assertEqual(holo.bands(-0.1), [])
        self.assertLess(len(holo.bands(0.05)), holo.BANDS)
        self.assertEqual(holo.bands(0.05)[0][0], 0)
        self.assertEqual(holo.bands(holo.BUILD), [(k, 1.0, 0.0) for k in range(holo.BANDS)])

    def test_colapso_golpe_y_anillos(self):
        self.assertEqual(holo.collapse(0)[:3], (1, 1, 1))
        self.assertLess(holo.collapse(0.12)[0], 0.1)
        self.assertIsNone(holo.collapse(holo.COLLAPSE))
        self.assertIsNone(holo.collapse(-1))
        self.assertEqual(holo.split(0.04), holo.SPLIT_PX)
        self.assertEqual(holo.split(holo.SPLIT), 0)
        self.assertEqual(holo.rings(-1), [])
        self.assertEqual(len(holo.rings(0.5)), 3)
        self.assertEqual(holo.rings(3), [])
        self.assertEqual(holo.lit(0.2, 0.4), 1.0)
        self.assertAlmostEqual(holo.lit(5, 0.4), holo.SUNG)

    def test_polvo_determinista_y_dentro(self):
        for i in range(len(holo.MOTES)):
            self.assertEqual(holo.mote(i, 12.5), holo.mote(i, 12.5))
            self.assertTrue(all(0 <= v <= 1 for v in holo.mote(i, 1234.5)))


class TestHologramPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, hologram_view
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("hologram")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("hologram", win.views)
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
        win._apply_style("hologram")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["hologram"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 121)
        win.close()


if __name__ == "__main__":
    unittest.main()

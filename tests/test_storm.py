"""Tormenta: tonos, tope de destellos, rayo determinista, palabra que se enfría, línea lavada y pintura."""
import colorsys
import os
import time
import unittest

from brillomusical import storm


class TestStorm(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (250, 240, 170)):
            for c in storm.tones(rgb):
                self.assertTrue(0.68 <= colorsys.rgb_to_hls(*(v / 255 for v in c))[1] <= 0.72, rgb)

    def test_maximo_tres_destellos_por_segundo(self):
        words = [(i, i * 0.07) for i in range(200)]
        times = [words[k][1] for k in sorted(storm.strikes(words))]
        self.assertTrue(times)
        for i in range(len(times) - 3):
            self.assertGreater(times[i + 3] - times[i], 1.0)
        self.assertLessEqual(len(storm.DROP_AT), 3)
        self.assertLess(storm.DROP_AT[-1], 0.3)

    def test_rayo_determinista_y_llega(self):
        a = storm.bolt(3, 100, 0, 200, 400)
        self.assertEqual(a, storm.bolt(3, 100, 0, 200, 400))
        self.assertEqual((a[0][0][0], a[0][0][-1]), ((100, 0), (200, 400)))
        self.assertGreater(len(a), 3)
        self.assertEqual((storm.arc(1)[0], storm.arc(1)[-1]), (0.0, 0.0))
        self.assertIsNone(storm.bolt_state(-0.1))
        self.assertIsNone(storm.bolt_state(storm.BOLT_LIFE))

    def test_palabra_se_enfria_y_linea_se_lava(self):
        self.assertEqual(storm.word(-1, 0.4), (storm.GHOST, 0.0))
        self.assertEqual(storm.word(0, 0.4), (1.0, 1.0))
        self.assertEqual(storm.word(5, 0.4), (storm.SUNG, 0.0))
        self.assertEqual(storm.wash(0), (0.0, 1.0, 1.0))
        self.assertIsNone(storm.wash(storm.WASH))
        self.assertIsNone(storm.wash(-0.1))
        self.assertLessEqual(storm.SUNG * storm.wash(0.05)[2], 0.2)
        self.assertLessEqual(storm.glow(0.09) * storm.BEAT_ALPHA, 0.15)

    def test_nubes_repiten(self):
        d = storm.clouds(1, 64, 16, 4)
        self.assertTrue(all(0 <= v <= 1 for row in d for v in row))
        self.assertLess(max(abs(row[0] - row[-1]) for row in d), 0.25)


class TestStormPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, storm_view
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("storm")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("storm", win.views)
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
        win._apply_style("storm")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["storm"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 73)
        self.assertLessEqual(len(st["bolts"]), 16)
        win.close()


if __name__ == "__main__":
    unittest.main()

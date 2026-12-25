"""Bordado: tonos, puntadas, aguja, línea que se va, motivos, drop y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import stitch


class TestStitch(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (250, 240, 170), (230, 60, 60)):
            T = stitch.tones(rgb)
            self.assertLess(max(T["cloth"]), 90, rgb)  # tela oscura, nunca papel
            self.assertGreater(sum(T["hot"]), sum(T["cloth"]) * 2, rgb)
        r, _, b = stitch.tones((128, 128, 128))["cloth"]
        self.assertGreater(b, r)  # gris: vaquero índigo

    def test_puntadas(self):
        self.assertEqual(stitch.sewn(-0.1, 0.4, 10), 0.0)
        self.assertEqual(stitch.sewn(0, 0.4, 10), 0.1)
        self.assertEqual(stitch.sewn(0.4, 0.4, 10), 1.0)
        self.assertEqual(len({stitch.sewn(t / 1000, 0.4, 10) for t in range(400)}), 10)  # a saltos
        self.assertEqual(stitch.heat(0.2, 0.4), 1.0)
        self.assertEqual(stitch.heat(2, 0.4), 0.0)

    def test_aguja(self):
        times, ends = [1.0, 2.0], [1.5, 2.5]
        self.assertIsNone(stitch.needle(0, [], []))
        self.assertEqual(stitch.needle(0.0, times, ends), (0, 0.0, 1.0))
        self.assertEqual(stitch.needle(1.6, times, ends), (0, 0.0, 1.0))
        self.assertTrue(0 < stitch.needle(1.9, times, ends)[1] < 1)  # volando a la siguiente
        self.assertEqual(stitch.needle(2.1, times, ends)[0], 1)
        self.assertIsNone(stitch.needle(9, times, ends))
        # palabras seguidas: vuela antes de que acabe la anterior, sin teletransporte
        self.assertTrue(0 < stitch.needle(1.92, times, [2.0, 2.5])[1] < 1)
        self.assertGreater(stitch.needle(1.999, times, [2.0, 2.5])[1], 0.9)

    def test_tela_motivos_y_drop(self):
        self.assertEqual(stitch.slide(0), (0.0, 1.0))
        self.assertIsNone(stitch.slide(stitch.SLIDE))
        self.assertIsNone(stitch.slide(-0.1))
        self.assertEqual(stitch.enter(1), (0.0, 1.0))
        self.assertLess(stitch.growth(0, 0), stitch.growth(30, 0))
        self.assertEqual(stitch.growth(30, 3), stitch.STAGES)
        self.assertEqual(stitch.pulse(-1), 0.0)
        self.assertIsNone(stitch.drop(-0.1))
        self.assertIsNone(stitch.drop(stitch.DROP_LIFE))
        self.assertEqual(stitch.drop(1.0), (1.0, 1.0))


class TestStitchPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality, stitch_view  # noqa: F401
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("stitch")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("stitch", win.views)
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
        win._apply_style("stitch")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["stitch"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 6)
        self.assertLessEqual(len(st["words"]), 40)
        self.assertLessEqual(len(st["sprigs"]), 4 * (stitch.STAGES + 1))
        win.close()


if __name__ == "__main__":
    unittest.main()

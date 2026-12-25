"""Arcade: paleta, bloques que caen, damero, salto del personaje, moneda, marcador y pintura en casos límite."""
import colorsys
import os
import time
import unittest

from brillomusical import arcade, color


class TestArcade(unittest.TestCase):
    def test_paleta(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (230, 80, 90), (250, 240, 170), (20, 30, 90)):
            for inverted in (False, True):
                pal = arcade.palette(rgb, inverted)
                for sky in pal["sky"]:
                    for k in ("hi", "sung", "v2_sung"):
                        self.assertGreater(color.contrast(pal[k], sky), 2.0, (rgb, k))
        h = lambda c: colorsys.rgb_to_hls(*(v / 255 for v in c))[0]
        a, b = arcade.palette((230, 80, 90)), arcade.palette((230, 80, 90), True)
        self.assertAlmostEqual(abs(h(a["brick"]) - h(b["brick"])), 0.5, delta=0.02)

    def test_bloques_y_damero(self):
        self.assertIsNone(arcade.fall(-0.1, 0))
        self.assertIsNone(arcade.fall(0.05, 1.0))
        self.assertEqual(arcade.fall(0, 0), -arcade.FALL_H)
        self.assertEqual(arcade.fall(1, 1.0), 0)
        self.assertEqual([arcade.dissolve(t) for t in (0.0, 0.15, 0.3, 0.33, -0.1)], [1, 2, 3, None, None])

    def test_personaje(self):
        times = [1.0, 2.0, 2.1]
        self.assertEqual(arcade.hero(times, 1.0), (-1, 0, 0.0))
        self.assertEqual(arcade.hero(times, 1.5), (0, 0, 1.0))
        a, b, u = arcade.hero(times, 1.9)
        self.assertEqual((a, b), (0, 1))
        self.assertAlmostEqual(u, 0.5)
        self.assertEqual(arcade.hero(times, 2.05)[:2], (1, 2))  # salto corto si las palabras van seguidas
        self.assertEqual(arcade.hero(times, 9), (2, 2, 1.0))
        self.assertEqual((arcade.arc(0), arcade.arc(0.5), arcade.arc(1)), (0, 1, 0))

    def test_moneda_y_marcador(self):
        self.assertIsNone(arcade.coin(-0.1))
        self.assertIsNone(arcade.coin(arcade.COIN_LIFE))
        self.assertGreater(arcade.coin(0.35)[0], arcade.coin(0.0)[0])
        self.assertEqual(arcade.score([1, 2, 3], 2.5, 1), (1200, 2))


class TestArcadePaint(unittest.TestCase):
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
            win._apply_style("arcade")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("arcade", win.views)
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
        win._apply_style("arcade")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["arcade"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 6)
        self.assertLessEqual(len(st["texts"]), 121)
        win.close()


if __name__ == "__main__":
    unittest.main()

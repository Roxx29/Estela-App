"""Marquesina: tonos, encendido, recorrido del marco, ola, muestreo y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import marquee


class TestMarquee(unittest.TestCase):
    def test_tonos(self):
        r, g, b = marquee.tones((128, 128, 128))[0]
        self.assertGreater(r, max(g, b) * 2)  # gris: rojo de teatro

    def test_encendido(self):
        self.assertEqual(marquee.ignite(-1, 0.4), (0.0, 0.0, False))
        self.assertAlmostEqual(marquee.ignite(marquee.IGNITE / 2, 0.4)[0], 0.5)
        self.assertEqual(marquee.ignite(0.3, 0.4), (1.0, 1.0, False))
        self.assertEqual(marquee.ignite(5, 0.4), (1.0, 0.0, True))
        self.assertFalse(marquee.ignite(0.1, 0.05)[2])  # palabra cortísima: termina de encenderse

    def test_marco(self):
        self.assertEqual(marquee.chase(0, 0.0, -1), 1.0)
        self.assertEqual(marquee.chase(1, marquee.STEP * 1.5, -1), 1.0)  # la luz avanza
        self.assertEqual([marquee.chase(i, 0, 0.01) for i in range(2)], [1.0, 0.0])
        self.assertEqual([marquee.chase(i, 0, 0.2) for i in range(2)], [0.0, 1.0])
        changes = sum(marquee.chase(0, 0, k / 300) != marquee.chase(0, 0, (k + 1) / 300) for k in range(299))
        self.assertLessEqual(changes, 6)  # máximo 3 destellos por segundo

    def test_ola_salida_y_marco(self):
        self.assertEqual(marquee.wave(0.5, -1), 0.0)
        self.assertEqual(marquee.wave(0.5, marquee.WAVE), 0.0)
        self.assertGreater(marquee.wave(0.0, 0.0), 0.9)
        self.assertEqual(marquee.leave(0.0), (0.0, 1.0))
        self.assertIsNone(marquee.leave(marquee.EXIT))
        pts = marquee.frame_points(0, 0, 100, 50, 10)
        self.assertEqual(len(pts) % 2, 0)
        self.assertTrue(all(0 <= d <= 1 for _, _, d in pts))

    def test_muestreo(self):
        mask = bytes(255 if x < 10 else 0 for _ in range(20) for x in range(20))
        pts = marquee.sample(mask, 20, 20, 20, 4, 16)
        self.assertEqual(len(pts), 2 * 5)
        self.assertTrue(all(x < 10 for x, _ in pts))


class TestMarqueePaint(unittest.TestCase):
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
            win._apply_style("marquee")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("marquee", win.views)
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
        win._apply_style("marquee")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["marquee"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 4)
        self.assertLessEqual(len(st["pms"]), 37)
        win.close()


if __name__ == "__main__":
    unittest.main()

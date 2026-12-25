"""Tinta: curvas de escritura, niveles de opacidad, gota, sello, pincelada y colores legibles sobre el papel."""
import unittest

from brillomusical import color, ink


class TestInk(unittest.TestCase):
    def test_escritura(self):
        self.assertEqual(ink.write(-0.1, 0.4), 0.0)
        self.assertEqual(ink.write(0.0, 0.4), 0.0)
        self.assertAlmostEqual(ink.write(0.36, 0.4), 1.0)  # acaba al 90 % de la palabra
        self.assertEqual(ink.write(5, 0.0), 1.0)  # duración 0: sin fallo
        vals = [ink.write(i / 50, 0.6) for i in range(40)]
        self.assertEqual(vals, sorted(vals))  # nunca retrocede
        self.assertEqual(ink.write(0.2, 0.6), ink.write(0.2, 0.6))  # determinista

    def test_tres_niveles(self):
        pend, cur, dry = ink.word_alpha(-1, 0.4), ink.word_alpha(0.1, 0.4), ink.word_alpha(3, 0.4)
        self.assertEqual((pend, cur), (ink.GHOST, 1.0))
        self.assertAlmostEqual(dry, ink.DRY)
        self.assertGreaterEqual(pend, 0.25)
        self.assertGreaterEqual(dry - pend, 0.25)
        self.assertGreaterEqual(cur - dry, 0.2)

    def test_gota_sello_y_pincelada(self):
        self.assertEqual(ink.splash(-1), (0.0, 0.0))
        r, a = ink.splash(0.3)
        self.assertGreater(r, 0.99)
        self.assertAlmostEqual(ink.splash(10)[1], 0.24)  # queda como mancha tenue
        (u, dy, r0), sats = ink.splash_shape(ink.seed("x", 3, 1))
        self.assertTrue(0 <= u <= 1 and 3 <= len(sats) <= 5 and r0 > 0)
        self.assertEqual(ink.splash_shape(42), ink.splash_shape(42))
        self.assertAlmostEqual(ink.stamp(0)[0], 1.15)
        self.assertAlmostEqual(ink.stamp(0.3)[0], 1.0)
        self.assertLessEqual(max(ink.stamp(i / 100)[0] for i in range(40)), 1.16)
        self.assertEqual(ink.brush(-1), (0.0, 0.0))
        self.assertLessEqual(ink.brush(1.0)[1], 0.15)
        self.assertEqual(ink.brush(5.0)[1], 0.0)
        self.assertAlmostEqual(ink.prev_move(1), 1.0)
        self.assertGreater(ink.prev_move(0.07), 0.5)  # deja sitio enseguida a la nueva
        self.assertLess(ink.prev_fade(0.07), 0.05)
        self.assertEqual(ink.older_fade(1), 0.0)

    def test_colores(self):
        for rgb in ((230, 60, 60), (20, 30, 70), (250, 240, 170), (128, 128, 128), (0, 0, 0), (255, 255, 255)):
            acc = ink.accent(rgb)
            self.assertGreaterEqual(color.contrast(acc, ink.PAPER), 4.5, rgb)
            # la tinta seca de la voz 2 (70 %) sigue en 3:1 (letra grande)
            dry = color.mix(ink.PAPER, acc, ink.DRY)
            self.assertGreaterEqual(color.contrast(dry, ink.PAPER), 3.0, rgb)
        self.assertEqual(ink.accent((128, 128, 128)), color.legible(ink.VERMILION, ink.PAPER, 5.5))
        self.assertEqual(ink.voice_ink("v1", (230, 60, 60)), ink.INK)
        self.assertEqual(ink.seal_char("  dúo"), "D")
        self.assertEqual(ink.seal_char("¡!"), "♪")
        self.assertEqual(ink.seal_char(None), "♪")

    def test_entrada_escalonada(self):
        self.assertEqual(ink.enter(0, 0), 0.0)
        self.assertAlmostEqual(ink.enter(0.3, 0), 1.0)
        self.assertLess(ink.enter(0.3, 5), 1.0)
        self.assertAlmostEqual(ink.enter(0.8, 50), 1.0)  # escalonado con tope 0,4 s


class TestInkPaint(unittest.TestCase):
    def test_cache_acotada_en_cancion_larga(self):
        """Una canción larga no acumula palabras horneadas (dos imágenes cada una; en 4K ~3,5 MB)."""
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication

        from brillomusical import constellation, ink_view, quality
        from tests.test_constellation import Frames, Settings, snap
        QApplication.instance() or QApplication([])
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                            for i in range(40)])
        win._apply_style("ink")
        pm = QPixmap(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        self.assertLessEqual(len(win.views["ink"]["words"]), ink_view.WORDS)
        win.close()


if __name__ == "__main__":
    unittest.main()

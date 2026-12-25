"""Aurora: tonos, palabra que emerge, entrada y salida de líneas, cortinas, ola del drop y siluetas."""
import colorsys
import os
import unittest

from brillomusical import aurora


class TestAurora(unittest.TestCase):
    def test_tonos_vivos_y_girados_40(self):
        for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250), (20, 30, 90), (250, 240, 170)):
            c1, c2 = aurora.tones(rgb)
            h1, l1, s1 = colorsys.rgb_to_hls(*(c / 255 for c in c1))
            h2 = colorsys.rgb_to_hls(*(c / 255 for c in c2))[0]
            self.assertGreaterEqual(s1, 0.84, rgb)
            self.assertTrue(0.5 <= l1 <= 0.63, rgb)
            self.assertAlmostEqual((h2 - h1) % 1.0, 40 / 360, delta=0.02)

    def test_palabra_emerge(self):
        self.assertEqual(aurora.word(-1, 0.4), (0.0, 0.0, aurora.PENDING))
        dy, blur, a = aurora.word(0.0, 0.4)
        self.assertAlmostEqual(dy, aurora.RISE)  # empieza 0,15 em abajo y desenfocada
        self.assertAlmostEqual(blur, 1.0)
        dy, blur, a = aurora.word(aurora.EMERGE, 0.4)
        self.assertEqual((dy, blur, a), (0.0, 0.0, aurora.CURRENT))  # nítida en 0,2 s
        self.assertAlmostEqual(aurora.word(5, 0.4)[2], aurora.SUNG)
        self.assertGreater(aurora.word(0.1, 0.4)[0], 0)
        for tw in (0.0, 0.05, 0.3, 1.0):  # tres niveles: ninguno por debajo del 25 %
            self.assertGreaterEqual(aurora.word(tw, 0.0)[2], 0.25)
        self.assertTrue(aurora.is_current(0.1, 0.4))
        self.assertFalse(aurora.is_current(0.5, 0.4))

    def test_entrada_y_salida_de_linea(self):
        self.assertEqual(aurora.enter(0, 0)[1], 0.0)
        self.assertEqual(aurora.enter(2, 9), (0.0, 1.0))
        self.assertLess(aurora.enter(0.2, 3)[1], aurora.enter(0.2, 0)[1])  # escalonada
        self.assertEqual(aurora.enter(0.6 * (aurora.LINE_IN + aurora.ENTER_DELAY) + 0.01, 0, fast=True), (0.0, 1.0))  # rap: ×0,6
        self.assertGreater(aurora.enter(20 * aurora.STAGGER_MAX, 50)[1], 0.99)  # tope del escalonado
        self.assertEqual(aurora.leave(0), (0.0, 1.0, 0.0))
        dy, a, blur = aurora.leave(0.2)
        self.assertLess(dy, 0)  # sube
        self.assertLess(a, 0.5)
        self.assertIsNone(aurora.leave(aurora.LINE_OUT))
        self.assertIsNone(aurora.leave(-0.1))
        self.assertIsNone(aurora.leave(0.16, fast=True))

    def test_cortinas_y_ola(self):
        for i in range(aurora.CURTAINS):
            for t in range(0, 300, 7):
                dx, sy, a = aurora.curtain(i, t)
                self.assertLess(abs(dx), 0.05)
                self.assertTrue(0.9 < sy < 1.1)
                self.assertTrue(0 < a <= aurora.PEAK)
        self.assertLessEqual(aurora.curtain(1, 3)[2], aurora.MAX_ALPHA * 1.4)  # las de atrás, tenues
        self.assertIsNone(aurora.wave(-0.1))
        self.assertIsNone(aurora.wave(5))
        xs = [aurora.wave(t / 10)[0] for t in range(0, 9)]
        self.assertEqual(xs, sorted(xs))  # de izquierda a derecha
        self.assertLess(xs[0], 0)
        self.assertGreater(xs[-1], 1)
        strength = [aurora.wave(t / 100)[1] for t in range(0, 120)]
        self.assertLessEqual(max(strength), 1.0)
        # sin destello: la fuerza cambia poco de un fotograma a otro (60 fps)
        self.assertLess(max(abs(b - a) for a, b in zip(strength, strength[1:])) * 100 / 60, 0.2)
        self.assertEqual(aurora.fan(-1, 0), 1.0)
        self.assertGreater(aurora.fan(0.4, 0), 1.05)

    def test_formas(self):
        for i in range(3):
            for k in range(101):
                x = k / 100
                self.assertTrue(0.5 < aurora.edge(x, i) < 0.95)
                self.assertTrue(0.0 <= aurora.rays(x, i) <= 1.0)
        for k in range(101):
            self.assertLess(aurora.ridge(k / 100, True), aurora.ridge(k / 100, False) + 0.05)
            self.assertGreater(aurora.ridge(k / 100, True), aurora.CENTER + 0.08)  # las montañas no pisan la letra


@unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM") or True, "")
class TestAuroraPaint(unittest.TestCase):
    """Se pinta sin fallos en los casos límite: sin letra, franja reservada, voz v2, Ligera y drop."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(640, 360)
            win._apply_style("aurora")
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("aurora", win.views)
            win.close()
        # canción larga: no se acumulan las líneas compuestas ni las palabras (en 4K ~5 MB por línea)
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                 for i in range(40)])
        win._apply_style("aurora")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["aurora"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 61)
        win.close()


if __name__ == "__main__":
    unittest.main()

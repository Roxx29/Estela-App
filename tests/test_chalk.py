"""Pizarra: colores, escritura, tiza, polvo, borrador, garabatos y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import chalk, color


class TestChalk(unittest.TestCase):
    def test_colores_legibles(self):
        for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250), (20, 30, 90), (250, 240, 170), (230, 60, 60)):
            board, acc, acc2 = chalk.tones(rgb)
            self.assertLess(max(board), 80, rgb)  # siempre oscura
            for c in (acc, acc2, chalk.CHALK):
                self.assertGreaterEqual(color.contrast(c, board), 4.5, rgb)

    def test_escritura_y_tiza(self):
        self.assertEqual(chalk.written(-1, 0.4), 0.0)
        self.assertEqual(chalk.written(5, 0.4), 1.0)
        self.assertEqual(chalk.written(1, 0.0), 1.0)
        times, durs = [1.0, 1.5, 5.0], [0.4, 0.4, 0.4]
        i, frac, hop, a = chalk.chalk_at(1.2, times, durs, 1.0)
        self.assertEqual((i, hop, a), (0, 1.0, 1.0))
        self.assertTrue(0 < frac < 1)
        self.assertEqual(chalk.chalk_at(1.45, times, durs, 1.0)[0], 1)  # viaja a la siguiente
        self.assertIsNone(chalk.chalk_at(3.0, times, durs, 1.0))  # pausa larga: se esconde
        self.assertEqual(chalk.chalk_at(4.9, times, durs, 1.0)[0], 2)  # y vuelve
        self.assertIsNone(chalk.chalk_at(9.0, times, durs, 1.0))
        self.assertIsNone(chalk.chalk_at(1.0, [], [], 0.0))

    def test_polvo_con_tope_y_derivado_de_la_posicion(self):
        times, durs = [0.1 * i for i in range(30)], [1.5] * 30
        motes = chalk.dust(2.5, times, durs)
        self.assertEqual(len(motes), chalk.MAX_DUST)
        self.assertEqual(motes, chalk.dust(2.5, times, durs))
        self.assertTrue(all(0 <= m[2] <= chalk.DUST_LIFE + 1e-9 for m in motes))
        self.assertEqual(chalk.dust(-1, times, durs), [])

    def test_borrador(self):
        self.assertEqual(chalk.erase(0), 0.0)
        self.assertIsNone(chalk.erase(chalk.ERASE))
        self.assertIsNone(chalk.erase(-0.1))
        self.assertIsNone(chalk.erase(0.3, fast=True))
        self.assertGreater(chalk.residue(0.1), chalk.residue(1.0))
        self.assertEqual(chalk.residue(chalk.RESIDUE), 0.0)

    def test_garabatos_con_tope_y_saltos(self):
        d = chalk.Doodles()
        d.hit(1.0)
        d.hit(1.1)  # demasiado seguido
        self.assertEqual(len(d.items), 1)
        for k in range(30):
            d.hit(2 + 0.5 * k)
            self.assertLessEqual(len(d.items), chalk.MAX_DOODLES)
        self.assertEqual(len({s for _, _, s in d.items}), len(d.items))  # sin amontonarse
        d.hit(20, light=True, burst=3)
        self.assertLessEqual(len(d.items), chalk.MAX_DOODLES_LIGHT)
        self.assertEqual(d.alive(0.0), [])  # salto atrás
        for kind in chalk.KINDS:
            for stroke in chalk.shape(kind):
                self.assertGreaterEqual(len(stroke), 2)
                self.assertTrue(all(abs(x) <= 1.2 and abs(y) <= 1.2 for x, y in stroke), kind)


class TestChalkPaint(unittest.TestCase):
    """Casos límite, cachés acotadas y presupuesto por fotograma."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from brillomusical import kinetic
        cls.app = QApplication.instance() or QApplication([])

    def make(self, setting="high", w=640, h=360):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(w, h)
        win._apply_style("chalk")
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import MODEL, snap
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = self.make(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 0.2, 30.0):
                win.set_snapshot(snap(pos))
                win.beat()
                win.set_drop()
                win.render(pm)
            self.assertIn("chalk", win.views)
            win.set_lyrics("", [{"t": 0.0, "end": 3.0, "agent": None, "words":
                          [(0.0, 1.0, "a" * 80, False)] + [(1.0, 2.0, "palabra", False)] * 40}])
            win.set_snapshot(snap(1.5))
            win.render(pm)
            win.close()

    def test_caches_acotadas(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self.make()
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                      "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                     for i in range(40)])
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.beat()
            win.render(pm)
        st = win.views["chalk"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["pms"]), 61)
        self.assertLessEqual(len(st["doodles"].items), chalk.MAX_DOODLES)
        win.close()

    def test_presupuesto(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        win = self.make(w=1280, h=720)
        win.set_lyrics("", MODEL)
        runs = []
        for _ in range(3):
            n, t0 = 40, time.perf_counter()
            for i in range(n):
                win.set_snapshot(snap(0.5 + 3.5 * i / n))
                win.beat()
                win.render(pm)
            runs.append((time.perf_counter() - t0) / n * 1000)
        print(f"\nchalk: {min(runs):.2f} ms/fotograma (offscreen, 1280×720)")
        self.assertLess(min(runs), 6 * FACTOR_CI)
        win.close()


if __name__ == "__main__":
    unittest.main()

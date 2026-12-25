"""Origami: colores, despliegue, giro, salida en grullas y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import color, origami


class TestOrigami(unittest.TestCase):
    def test_tinta_legible_con_cualquier_portada(self):
        for rgb in ((230, 60, 60), (20, 30, 90), (250, 215, 225), (128, 128, 128), (5, 5, 5), (255, 255, 0)):
            pal = origami.palette(rgb)
            for k, face in pal.items():
                if k != "bg":
                    self.assertGreaterEqual(color.contrast(origami.ink(face), face), 4.5, (rgb, k))
            self.assertLess(max(pal["bg"]), 80, rgb)  # fondo oscuro
            self.assertGreaterEqual(color.contrast(pal["v1"], pal["bg"]), 3.0, rgb)  # tarjeta (no texto) sobre el fondo

    def test_despliegue_en_franjas(self):
        self.assertEqual(origami.unfold(0, 0), -90.0)
        self.assertEqual(origami.unfold(origami.UNFOLD, 0), 0.0)
        self.assertLess(origami.unfold(0.1, 1), origami.unfold(0.1, 0))  # desfase entre franjas
        self.assertLess(origami.delay(0, 0, 5), origami.delay(2, 1, 5))  # diagonal
        self.assertEqual(origami.delay(5, 0, 0.0), origami.ENTER_DELAY)  # nunca después de que suene
        self.assertEqual(origami.flip(-1), (1.0, False))
        self.assertFalse(origami.flip(0.01)[1])
        self.assertEqual(origami.flip(1), (1.0, True))
        self.assertEqual(origami.lift(-1, 0.4), 0.0)
        self.assertEqual(origami.lift(5, 0.4), 0.0)

    def test_salida_en_grullas(self):
        self.assertEqual(origami.leave(0), (0.0, 0.0))
        self.assertIsNone(origami.leave(origami.LEAVE))
        self.assertIsNone(origami.leave(-0.1))
        self.assertIsNone(origami.leave(0.4, fast=True))
        self.assertLess(origami.arc(0.5, 0, -1)[0], 0)
        self.assertLess(origami.arc(0.5, 0, 1)[1], 0)  # sube
        self.assertEqual(len(origami.crane(0.5)), 7)
        for i in range(origami.FLOCK):
            x, y, s, side = origami.flock(i, 1234.5)
            self.assertTrue(-0.1 < x < 1.1 and 0 < y < 0.45)  # no pisa la letra
        self.assertIsNone(origami.burst(-1, 0))
        self.assertIsNone(origami.burst(10, 0))


class TestOrigamiPaint(unittest.TestCase):
    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, origami_view, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(640, 360)
            win._apply_style("origami")
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.09, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("origami", win.views)
            win.close()
        # canción larga con una línea enorme: cachés acotadas
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        model = [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                 for i in range(40)]
        model[0]["words"] = [(0.0, 0.3, "supercalifragilisticoespialidoso" * 2, False)] + [
            (0.02 * j, 0.02 * j + 0.3, "palabra", False) for j in range(1, 40)]
        win.set_lyrics("", model)
        win._apply_style("origami")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["origami"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 7)
        self.assertLessEqual(len(st["cards"]), origami_view.MAX_CARDS)
        win.close()
        # presupuesto a 1280x720 (cambio de línea incluido)
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(1280, 720)
        win.set_lyrics("", MODEL)
        win._apply_style("origami")
        big = QPixmap(1280, 720)
        times = []
        for k in range(120):
            win.set_snapshot(snap(0.8 + k / 60))
            t0 = time.perf_counter()
            origami_view_paint(win, origami_view, big)
            times.append((time.perf_counter() - t0) * 1000)
        ms = sorted(times)[len(times) // 2]
        print(f"origami: {ms:.2f} ms (máx {max(times):.1f})")
        self.assertLess(ms, 6 * FACTOR_CI)
        win.close()


def origami_view_paint(win, view, pm):
    from PySide6.QtGui import QPainter
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    view.paint(win, p, time.monotonic(), pm.width(), pm.height())
    p.end()


if __name__ == "__main__":
    unittest.main()

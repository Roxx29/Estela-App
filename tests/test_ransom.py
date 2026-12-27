"""Recortes: colocación, coreografía (entrada, anticipación, despegue, arrancado), drop, color y pintura."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, color, ransom


class TestRansom(unittest.TestCase):
    def test_colocacion(self):
        for widths, avail, h in (([200, 120, 300], 1280, 720), ([180] * 30, 640, 360), ([5000], 1280, 720),
                                 ([], 1280, 720), ([300, 250, 280, 260, 120], 1280, 720)):
            spots, scale = ransom.layout(widths, 60, avail, h)
            self.assertEqual(len(spots), len(widths))
            self.assertLessEqual(len({r for r, _, _ in spots}), ransom.TEXT_ROWS)
            for (r, x, y), wd in zip(spots, widths):
                self.assertGreaterEqual(x - wd * scale / 2, 0)
                self.assertLessEqual(x + wd * scale / 2, avail)
                self.assertTrue(0.2 * h < y < 0.7 * h)
        self.assertEqual(ransom.layout([200], 60, 1280, 720)[1], 1.0)
        spots, _ = ransom.layout([300, 250, 280, 260, 120], 100, 1280, 720)  # sin palabra huérfana
        rows = [r for r, _, _ in spots]
        self.assertGreaterEqual(rows.count(max(rows)), 2)

    def test_aspecto(self):
        fonts = [ransom.look(k)[0] for k in range(40)]
        self.assertTrue(all(a != b for a, b in zip(fonts, fonts[1:])))
        self.assertEqual(len(set(fonts)), len(ransom.FONTS))
        self.assertTrue(all(abs(ransom.look(k)[1]) <= ransom.TILT for k in range(40)))
        acc = (200, 30, 60)
        self.assertEqual([ransom.paper(k, acc) == acc for k in range(8)].count(True), 2)  # uno cada 4

    def test_acento(self):
        self.assertEqual(ransom.accent((128, 128, 128)), ransom.RESERVE)
        self.assertEqual(ransom.accent((0, 0, 0)), ransom.RESERVE)
        for rgb in ((70, 160, 60), (150, 170, 40), (236, 228, 214), (255, 0, 170), (38, 30, 52), (230, 200, 40)):
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in ransom.accent(rgb)))
            self.assertTrue(0.51 <= l <= 0.63, rgb)
            self.assertGreaterEqual(s, 0.6)
            self.assertFalse(40 <= h * 360 < 100 and l < 0.5, rgb)  # sin oliva
        h = colorsys.rgb_to_hls(*(c / 255 for c in ransom.accent((70, 160, 60))))[0] * 360
        self.assertTrue(135 <= h <= 155)  # verde → esmeralda

    def test_coreografia(self):
        # anticipación: aprieta antes de despegarse
        self.assertLess(ransom.peel(-0.06, 0.5), 0)
        self.assertEqual(ransom.peel(-0.5, 0.5), 0)
        # se despega con pasada (out_back c=1,4: ~7 %) y asienta antes de 0,45 s
        peak = max(ransom.peel(t / 100, 2.0) for t in range(0, 45))
        self.assertTrue(1.04 < peak < 1.09)
        self.assertAlmostEqual(ransom.peel(0.3, 2.0), 1.0)
        self.assertEqual(ransom.peel(5.0, 1.0), 0.0)  # cantada: vuelta a pegar
        self.assertEqual(ransom.word_alpha(-1, 1), 0.9)
        self.assertAlmostEqual(ransom.word_alpha(5, 1), 0.6)
        # entrada en ola: gaps decrecientes y línea entera ≤ 0,30 s
        n = 6
        starts = [next(t / 1000 for t in range(400) if ransom.enter(t / 1000, i, n) > 0) for i in range(n)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g >= 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])
        self.assertTrue(all(ransom.enter(0.301, i, n) == 1 for i in range(n)))
        self.assertEqual(ransom.leave(1.0), 0.0)
        self.assertAlmostEqual(ransom.leave(0.0), 1.0)

    def test_cruce(self):
        """Barrido cada 10 ms: nunca dos líneas > 0,4 ni un fotograma sin letra."""
        from brillomusical import cubes
        times, ends = [0.0, 2.0, 2.6, 20.0], [1.9, 2.55, 5.0, 22.0]
        for k in range(0, 2400):
            pos = k / 100
            old, new, a_old, a_new, _ = cubes.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            if pos < 6.5 or 20 <= pos < 22:
                self.assertGreater(max(a_old if old >= 0 else 0, a_new), 0.0, pos)

    def test_drop(self):
        n = ransom.CLIPS
        self.assertEqual(ransom.reorder(-1, 0, n), ("new", 0.0, 0.0, 1.0))
        self.assertEqual(ransom.reorder(ransom.SIG, 3, n), ("new", 0.0, 0.0, 1.0))
        self.assertEqual(ransom.reorder(0.05, 0, n)[0], "old")  # tiemblan en su sitio
        self.assertLessEqual(abs(ransom.reorder(0.05, 0, n)[2]), 2.0)
        self.assertGreater(ransom.reorder(0.28, 0, n)[1], 0.9)  # han salido volando
        self.assertEqual(ransom.reorder(0.32, n - 1, n)[:2], ("new", 1.0))  # el último aún fuera
        for k in range(n):  # todos de vuelta y pegados antes del final
            self.assertEqual(ransom.reorder(1.2, k, n)[1], 0.0)
            self.assertAlmostEqual(ransom.reorder(1.2, k, n)[3], 1.0)
        self.assertEqual(ransom.thread(0.3), (0.0, 0.0))
        self.assertEqual(ransom.thread(1.59)[0], 1.0)
        self.assertGreater(ransom.thread(1.59)[1], 0.99)
        self.assertLessEqual(max(ransom.flash(t / 1000) for t in range(2000)), 0.18)
        self.assertEqual(sum(1 for t in range(0, 2000, 16) if ransom.flash(t / 1000) > 0), 2)  # ≤ 2 fotogramas
        self.assertLessEqual(max(ransom.dim(t / 1000) for t in range(300)), 0.15)

    def test_tablero(self):
        for seed in range(4):
            spots = ransom.clip_spots(seed, ransom.CLIPS, 1.78)
            for x, y in spots:  # nunca en la franja de la letra
                self.assertFalse(0.13 < x < 0.87 and 0.2 < y < 0.74, (x, y))
        self.assertNotEqual(ransom.clip_spots(0, 14, 1.78), ransom.clip_spots(1, 14, 1.78))  # se reordena
        self.assertEqual(ransom.chorus_clip(0, 2), 0.0)
        self.assertEqual(ransom.chorus_clip(1, 2), 1.0)
        self.assertEqual(ransom.chorus_clip(0, 0), 1.0)
        self.assertEqual(ransom.fall(0, 3), 0.0)
        self.assertEqual(ransom.fall(1, 3), 1.0)


class TestRansomPaint(unittest.TestCase):
    """Alta y Ligera, sin letra, franja reservada, drop, golpe, pausa, voz v2, coros, palabra enorme y cachés."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_tildes(self):
        from brillomusical import ransom_view
        from tests.test_tildes import ink_rows
        for f in range(len(ransom.FONTS)):
            pm = ransom_view.word_pixmap("ÁÉÍÓÚÑ", f, 100, (230, 60, 60), f, 1.0, False)
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0)
            self.assertLess(last, h - 1)

    def test_contraste(self):
        from brillomusical import ransom_view
        for rgb in ((230, 60, 60), (128, 128, 128), (120, 120, 40), (20, 20, 20), (250, 250, 250)):
            acc = ransom.accent(rgb)
            for k in range(4):
                sung = ransom.desat(ransom.paper(k, acc), 0.6)
                for paper in (acc, sung, color.mix(sung, ransom_view.PALE, 0.78)):
                    pa, ink = ransom_view._ink(paper)
                    self.assertGreaterEqual(color.contrast(pa, ink), 4.5)
                    sung = color.mix(ransom_view.CORK, pa, 0.6)  # cantada al 60 % sobre el corcho
                    self.assertGreaterEqual(color.contrast(sung, color.mix(ransom_view.CORK, ink, 0.6)), 3.0)
        # la que suena es la única en papel saturado: las demás, desaturadas al 60 %
        acc = ransom.accent((70, 160, 60))
        sat = lambda rgb: colorsys.rgb_to_hls(*(c / 255 for c in rgb))[2]
        self.assertAlmostEqual(sat(ransom.desat(acc, 0.6)), 0.4 * sat(acc), places=1)
        self.assertGreater(ransom.GROW, 1.1)
        pa, ink = ransom_view._ink(color.mix(ransom.BLACK, ransom_view.PALE, 0.78))
        self.assertEqual(ink, ransom_view.INK_DARK)  # pendiente: papel claro y letra oscura

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win._apply_style("ransom")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("ransom", win.views)
            win.set_snapshot(dict(snap(1.05), playing=False))
            for _ in range(3):
                win.render(pm)
            best = 1e9
            for _ in range(5):  # mínimo de 5 tandas: la contención con otros procesos solo suma
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            win.close()

    def test_barrido_y_drop(self):
        """Tandas (mín. de 5) y barrido cada 16 ms cruzando un cambio de línea y un drop: frío < 25, caliente < 14 ms."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        starts = [ln["t"] for ln in MODEL if ln["words"]]
        t_change = starts[1] if len(starts) > 1 else 2.0
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                win.set_lyrics("", MODEL)
                win._apply_style("ransom")
                for k in range(12):  # capas secundarias horneadas
                    win.set_snapshot(snap(0.2 + 0.016 * k))
                    win.render(pm)
                for rep in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.5 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                for acc in (cold, warm):
                    mx = 0.0
                    for k in range(100):
                        if k == 40:
                            win.set_drop()
                        win.set_snapshot(dict(snap(t_change - 0.8 + 0.016 * k), playing=True))
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nransom {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)

    def test_pausa_identica(self):
        """Pausa: el estilo pinta lo mismo con `now` distinto (sin golpes ni drop)."""
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import ransom_view
        from tests.test_constellation import MODEL, snap
        win = self._win("high")
        win.set_lyrics("", MODEL)
        win._apply_style("ransom")
        win.set_snapshot(dict(snap(1.3), playing=False))
        imgs = []
        for k in range(8):
            pm = QPixmap(1280, 720)
            pm.fill(0)
            q = QPainter(pm)
            ransom_view.paint(win, q, 1000.0 + 0.37 * k, 1280, 720)
            q.end()
            imgs.append(pm.toImage())
        self.assertEqual(imgs[-1], imgs[-2])
        win.close()

    def test_caches(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("ransom")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["ransom"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["boards"]), 2)
        self.assertLessEqual(len(st["words"]), 90)
        win.close()


if __name__ == "__main__":
    unittest.main()

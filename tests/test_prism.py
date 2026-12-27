"""Prisma: espectro, acento, abanico del drop, palabra (anticipación, RGB breve), cruce, tildes, Ligera y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import color, prism


class TestPrism(unittest.TestCase):
    def test_espectro_y_acento(self):
        spec = prism.spectrum((40, 90, 230))
        self.assertEqual(len(spec), prism.BANDS)
        h0 = colorsys.rgb_to_hls(*(c / 255 for c in spec[0]))[0]
        self.assertAlmostEqual(h0, colorsys.rgb_to_hls(40 / 255, 90 / 255, 230 / 255)[0], delta=0.02)
        self.assertEqual(len(set(spec)), prism.BANDS)
        self.assertEqual(prism.spectrum((128, 128, 128)), prism.spectrum((0, 0, 0)))
        self.assertEqual(prism.accent((128, 128, 128)), prism.RESERVE)
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40)):
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in prism.accent(rgb)))
            self.assertTrue(0.52 <= l <= 0.66 and s >= 0.59, rgb)
            self.assertFalse(40 / 360 < h < 100 / 360 and l < 0.55, rgb)  # nada de oliva

    def test_cantadas_legibles(self):
        for rgb in ((40, 90, 230), (128, 128, 128), (70, 160, 60)):
            spec = prism.spectrum(rgb)
            from brillomusical import prism_view
            for i in range(prism.BANDS):
                c = color.mix((18, 18, 22), prism_view.sung_tint(spec, i, prism.BANDS), prism.SUNG)
                self.assertGreaterEqual(color.contrast(c, (18, 18, 22)), 3.0, (rgb, i))
        pend = color.mix((18, 18, 22), (255, 255, 255), prism.PENDING)
        self.assertGreaterEqual(color.contrast(pend, (18, 18, 22)), 3.0)

    def test_palabra(self):
        self.assertEqual(prism.word(-1, 0.5), (prism.PENDING, 0.0, 1.0))
        wa, _, s = prism.word(-0.06, 0.5)  # anticipación: distinta del reposo, encoge y se enciende
        self.assertGreater(wa, prism.PENDING)
        self.assertLess(s, 1.0)
        self.assertAlmostEqual(prism.word(0.25, 0.5)[2], prism.ACTIVE, delta=0.002)  # en su sitio ≤ 0,25 s
        self.assertEqual(prism.word(5, 0.5)[:2], (0.0, prism.SUNG))
        self.assertAlmostEqual(prism.word(5, 0.5)[2], 1.0)
        self.assertEqual(prism.split(-0.01), 0.0)
        self.assertEqual(prism.split(0.0), 1.0)
        self.assertEqual(prism.split(prism.SPLIT_T), 0.0)  # sin aberración permanente
        self.assertEqual(prism.split(1.0), 0.0)
        delays = []
        for i in range(6):  # ola: huecos que se acortan y línea entera ≤ 0,40 s
            t = next(k / 1000 for k in range(1000) if prism.enter(k / 1000, i, 6)[0] > 0)
            delays.append(t)
        gaps = [b - a for a, b in zip(delays, delays[1:])]
        self.assertGreaterEqual(gaps[0], gaps[-1])
        self.assertGreaterEqual(prism.enter(0.40, 5, 6)[0], 0.99)

    def test_abanico_del_drop(self):
        self.assertEqual(prism.opening(-1, 1.0), 1.0)
        self.assertAlmostEqual(prism.opening(0.12, 1.0), prism.RAYA, places=3)  # recogida a una raya
        self.assertAlmostEqual(prism.opening(0.40, 1.0), prism.PEAK, places=3)  # se abre a 3×
        self.assertLess(min(prism.opening(0.4 + k / 100, 2.0) for k in range(120)), 2.0)  # rebota por debajo
        self.assertAlmostEqual(prism.opening(prism.DROP - 0.001, 2.0), 2.0, delta=0.02)  # cola continua
        self.assertAlmostEqual(prism.opening(0.40, 1.0, 0.5), 2.0, places=3)  # drop repetido a media fuerza
        self.assertEqual(prism.white(-0.1), 0.0)
        self.assertGreater(prism.white(0.2), 0.9)
        self.assertGreater(prism.rainbow(0.5), 0.8)
        self.assertEqual(prism.rainbow(prism.DROP), 0.0)
        self.assertAlmostEqual(prism.base_open(0), 1.0)
        self.assertAlmostEqual(prism.base_open(1), prism.CHORUS_OPEN)
        self.assertGreater(max(prism.base_open(k / 50) for k in range(51)), prism.CHORUS_OPEN)  # rebote

    def test_geometria(self):
        for avail, w, h in ((1280, 1280, 720), (440, 640, 360), (3440, 3440, 1440)):
            tri, source, hit, (a, b) = prism.geometry(avail, h)
            for x, y in tri + (hit, a, b):
                self.assertTrue(0 < x < avail and 0 < y < prism.TEXT_Y * h, (avail, h))
            self.assertLess(source[0], 0)
            for s in (prism.RAYA, 1.0, prism.CHORUS_OPEN):  # estrofa y estribillo: por encima de la letra
                for band in prism.fan(avail, w, h, s=s):
                    self.assertTrue(all(y < 0.5 * h for _, y in band), (s, band))
        w, h = 1280, 720
        self.assertIsNotNone(prism.band_at(w * 0.9, 0.18 * h, w, w, h))
        self.assertIsNone(prism.band_at(w * 0.9, prism.TEXT_Y * h, w, w, h, 2.0))
        self.assertIsNone(prism.band_at(10, 10, w, w, h))
        self.assertEqual(prism.motes(3.0, 10), prism.motes(3.0, 10))
        self.assertTrue(all(0 <= x < 1 and 0 <= y < 1 for x, y, _ in prism.motes(123.4, prism.MOTES)))


class TestPrismPaint(unittest.TestCase):
    """Pinta en casos límite, cruce sin dos líneas, tildes, cachés y tiempos (Alta y Ligera)."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, lines=None):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(1280, 720)
        win.set_lyrics("", lines or MODEL)
        win._apply_style("prism")
        return win

    def test_pinta_y_tiempos(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.1, 1.2, 3.25, 3.3, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("prism", win.views)
            win.set_snapshot(dict(snap(1.05), playing=False))
            win.render(pm)
            best = 1e9
            for _ in range(5):  # mínimo de 5 tandas (otros agentes comparten la máquina)
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.set_drop()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            worst = [0.0, 0.0]
            for run in range(2):  # barrido cruzando un cambio de línea, cada 16 ms
                for k in range(120):
                    win.set_snapshot(dict(snap(0.2 + k * 0.016), playing=True))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst[run] = max(worst[run], (time.perf_counter() - t0) * 1000)
            self.assertLess(worst[1], 14 * FACTOR_CI, setting)
            self.assertLess(worst[0], 25 * FACTOR_CI, setting)
            print(f"prism {setting}: {best:.2f} ms (mín. 5 tandas), barrido {worst[1]:.2f} ms")
            win.close()

    def test_cruce_sin_dos_lineas(self):
        """Barriendo pos cada 10 ms: nunca dos líneas con alfa > 0,4 ni un fotograma sin letra."""
        from brillomusical import cubes, prism_view, vistas
        from tests.test_constellation import snap
        from PySide6.QtGui import QPixmap
        win = self._win("high")
        pm = QPixmap(1280, 720)
        win.set_snapshot(snap(0.0))
        win.render(pm)
        idx, times, ends = prism_view._filtered(win, vistas.state(win, "prism"))
        for k in range(1, round(times[-1] * 100)):
            pos = k / 100
            old, new, a_old, a_new, _ = cubes.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            if pos > times[0]:
                self.assertGreater(max(a_old, a_new), 0.01, pos)
        win.close()

    def test_casos_limite_y_cachés(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        lines = [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                             f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)]
        for setting in ("high", "light"):
            win = self._win(setting, lines)
            win.resize(640, 360)
            for k in range(160):
                win.set_snapshot(snap(k * 0.5 + 0.05))
                win.render(pm)
            st = win.views["prism"]
            self.assertLessEqual(len(st["lines"]), prism_view_max()[0])
            self.assertLessEqual(len(st["pms"]), prism_view_max()[1])
            win.close()
        win = self._win("high", [])
        win.set_snapshot(snap(1.0))
        win.render(pm)  # sin letra
        win.close()

    def test_tildes(self):
        from brillomusical import prism_view
        from tests.test_tildes import ink_rows
        for kind in ("w", "s", "r"):
            first, last, h = ink_rows(prism_view.word_pm({}, "ÚÑÉÍ", 100, kind, 1.0))
            self.assertGreater(first, 0, kind)
            self.assertLess(last, h - 1, kind)


def prism_view_max():
    from brillomusical import prism_view
    return prism_view.LINES_MAX, prism_view.PMS_MAX


if __name__ == "__main__":
    unittest.main()

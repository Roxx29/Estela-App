"""Cromo: tono, metal y anticipación, entrada escalonada, escena, momento firma, pintura, cruce, Ligera y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import chrome, color


def _hls(rgb):
    return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


class TestChrome(unittest.TestCase):
    def test_tono(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (230, 60, 60), (236, 228, 214), (70, 160, 60)):
            h, l, s = _hls(chrome.tint(rgb))
            self.assertAlmostEqual(l, 0.6, delta=0.01)
            self.assertGreaterEqual(s, 0.59)
        r, _, b = chrome.tint((0, 0, 0))
        self.assertGreater(b, r)  # sin color: cromo azul
        self.assertGreater(_hls(chrome.tint((70, 160, 60)))[0] * 360, 125)  # verde → esmeralda, no oliva

    def test_legible(self):
        self.assertGreaterEqual(color.contrast(chrome.BRUSHED[1], chrome.VEIL), 3.0)  # pendientes legibles
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (0, 0, 0)):
            self.assertGreaterEqual(color.contrast(color.mix(chrome.tint(rgb), (255, 255, 255), 0.6), chrome.VEIL),
                                    4.5)

    def test_palabra(self):
        self.assertEqual(chrome.lit(-0.1, 0.4), 0.0)
        self.assertGreater(chrome.lit(-0.03, 0.4), 0.0)  # anticipación
        self.assertEqual(chrome.lit(0.05, 0.4), 1.0)  # activa en ≤ 0,10 s
        self.assertEqual(chrome.lit(0.4 + chrome.SETTLE, 0.4), 0.0)
        self.assertNotEqual(chrome.scale(-0.06, 0.4), chrome.scale(-1, 0.4))  # encoge antes de sonar
        self.assertLess(chrome.scale(-0.01, 0.4), 0.97)
        peak = max(chrome.scale(t / 100, 0.4) for t in range(0, 40))
        self.assertTrue(1.02 <= peak < 1.04)
        self.assertAlmostEqual(chrome.scale(0.3, 0.4), 1.02, places=3)  # asentada antes de 0,45 s
        self.assertEqual(chrome.scale(1.0, 0.4), 1.0)
        self.assertEqual(chrome.flash(-0.01), 0.0)
        self.assertEqual(chrome.flash(0.3), 0.0)
        self.assertLessEqual(max(chrome.flash(t / 1000) for t in range(300)), 0.18)
        self.assertGreater(chrome.flash(0.05), 0.1)
        self.assertIsNone(chrome.sheen(-0.1))
        self.assertLess(chrome.sheen(0.0), 0)
        self.assertGreater(chrome.sheen(chrome.SHEEN * 0.99), 1)
        self.assertIsNone(chrome.sheen(chrome.SHEEN + 0.01))

    def test_entrada(self):
        n = 6
        starts = [next(t / 1000 for t in range(1000) if chrome.enter(i, n, t / 1000)[0] > 0) for i in range(n)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # ola: huecos que se acortan
        self.assertLessEqual(starts[-1] + chrome.ENTER, 0.31)  # línea entera ≤ 0,30 s
        a, s, dy = chrome.enter(0, n, 0.0)
        self.assertEqual(a, 0.0)
        self.assertGreaterEqual(s, 0.92)  # nada nace de cero
        self.assertLess(dy, 0)
        self.assertEqual(chrome.enter(n - 1, n, 1.0), (1.0, 1.0, 0.0))
        self.assertEqual(chrome.rise(1.0), 0.0)
        self.assertGreater(chrome.rise(0.2), chrome.rise(0.8))

    def test_escena(self):
        rows = chrome.grid_rows(0.3)
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(0 <= y <= 1 and 0 <= a <= 1 for y, a in rows))
        self.assertGreater(chrome.grid_speed(0.5, 1, 0), chrome.grid_speed(0.5, 0, 0))
        self.assertLess(chrome.grid_speed(0.5, 0, 1), chrome.grid_speed(0.5, 0, 0))
        verse = [a for _, a, _ in chrome.spots(5.0, 0.0, 0.0)]
        self.assertEqual(sum(a > 0.5 for a in verse), 3)
        self.assertEqual(sum(a > 0.5 for _, a, _ in chrome.spots(5.0, 1.0, 0.0)), 5)  # estribillo: 2 más
        mid = [sum(a > 0.5 for _, a, _ in chrome.spots(5.0, 1.0, o / 10)) for o in range(11)]
        self.assertEqual(mid[0], 5)
        self.assertEqual(mid[-1], 0)
        self.assertTrue(all(a >= b for a, b in zip(mid, mid[1:])))  # se apagan de uno en uno
        m = chrome.motes(3.0, 22)
        self.assertEqual(len(m), 22)
        self.assertTrue(all(0 <= x <= 1 and 0 <= y <= 1 for x, y, _, _ in m))

    def test_momento_firma(self):
        self.assertEqual(chrome.spot_power(0, -1), 1.0)
        self.assertLess(chrome.spot_power(0, 0.12), 0.15)  # recogida: focos apagados
        on = [next(t / 1000 for t in range(120, 1000) if chrome.spot_power(k, t / 1000) > 0.5) for k in range(5)]
        self.assertTrue(all(abs((b - a) - 0.06) < 0.003 for a, b in zip(on, on[1:])))  # secuencia cada 60 ms
        self.assertGreater(chrome.spot_power(0, 0.2), 1.3)  # fogonazo de lámpara
        self.assertEqual(chrome.spot_power(2, chrome.SIG), 1.0)
        self.assertIsNone(chrome.band(0.1))
        self.assertLess(chrome.band(0.12), 0)
        self.assertGreater(chrome.band(0.519), 1)
        self.assertIsNone(chrome.band(0.53))
        self.assertIsNone(chrome.star(0.4))
        a, k, ang = chrome.star(0.6)
        self.assertGreater(a, 0.5)
        self.assertTrue(0 < ang < 45)
        self.assertIsNone(chrome.star(1.26))  # se apaga en 0,8 s
        self.assertGreater(chrome.mirror(0.55), 0.5)
        self.assertEqual(chrome.mirror(1.4), 0.0)
        self.assertLessEqual(max(chrome.gather(t / 100) for t in range(60)), 0.15)
        self.assertEqual(chrome.gather(0.6), 0.0)


class TestChromePaint(unittest.TestCase):
    """Tildes, casos límite, cachés acotadas, pausa quieta, cruce sin dos líneas y tiempos."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self, setting="high", size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("chrome")
        win.set_snapshot(snap(0.5))
        return win

    def test_tildes(self):
        from tests.test_tildes import ink_rows
        from brillomusical import chrome_view
        st = {}
        for kind in ("flat", "matte", "metal", "brushed"):
            pm = chrome_view.word_pm(st, "ÁÉÍÓÚÑ", 100, kind, (200, 60, 60), 1.0)
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0, kind)  # fila 0 transparente: la tilde no se corta
            self.assertLess(last, h - 1, kind)

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.render(pm)
            win.set_lyrics("", [])
            win.render(pm)
            from tests.test_constellation import MODEL
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 199.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("chrome", win.views)
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("chrome")
        for k in range(160):
            win.set_drop() if k % 20 == 0 else None
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["chrome"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 160)
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "scratch" for k in st), 6)
        win.close()

    def test_pausa_quieta(self):
        """Mismo pos y otro reloj (sin golpes): el estilo pinta lo mismo (se pinta solo el estilo: lo común
        de la ventana tiene su propio reloj)."""
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import chrome_view
        from tests.test_constellation import snap
        win = self._win("high")
        s = dict(snap(1.3), playing=False)
        for _ in range(20):  # capas y palabras horneadas
            win.set_snapshot(s)
            win.render(QPixmap(1280, 720))
        imgs = []
        for now in (time.monotonic(), time.monotonic() + 0.7):
            pm = QPixmap(1280, 720)
            pm.fill(0)
            p = QPainter(pm)
            chrome_view.paint(win, p, now, 1280, 720)
            p.end()
            imgs.append(pm.toImage())
        self.assertEqual(imgs[0], imgs[1])
        win.close()

    def test_cruce(self):
        """Barriendo pos cada 10 ms: nunca dos líneas con alfa > 0,4 ni un fotograma sin letra."""
        from brillomusical import arc
        times, ends = [0.0, 1.0, 3.2, 14.0], [1.0, 3.0, 4.6, 16.0]
        for k in range(0, 1600):
            pos = k / 100
            old, new = arc.pair(times, ends, pos)
            if new < 0:
                continue
            ao, an = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            if pos < 4.6:
                self.assertGreater(max(ao, an), 0.01, pos)

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno) y barrido cruzando un cambio de línea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                for k in range(12):
                    win.set_snapshot(snap(0.5 + 0.016 * k))
                    win.render(pm)
                win.set_drop()
                for rep in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.9 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                for rnd, acc in ((0, cold), (1, warm)):
                    mx = 0.0
                    for k in range(200):  # 0,6 → 3,8 s: cruza los cambios de 1,0 y 3,2 s
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nchrome {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

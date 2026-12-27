"""Lava: color, gotas, puentes, burbuja, línea, cruce, drop (grieta), tildes, pausa, cachés y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, color, lava


class TestLava(unittest.TestCase):
    def test_color(self):
        covers = ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (250, 240, 170), (255, 200, 220),
                  (230, 60, 60), (60, 200, 120), (255, 255, 0), (70, 160, 60), (150, 170, 40), (255, 0, 170))
        for rgb in covers:
            low, high, ink = lava.tones(rgb)
            for c in (low, high):
                self.assertGreaterEqual(color.contrast(c, ink), 3.5, rgb)
            for c in lava.background(rgb):
                self.assertLess(color.contrast(c, (0, 0, 0)), 1.3, rgb)  # vidrio casi negro, sin marrón
            for c in (high,) + lava.second(rgb):  # ni oliva ni caqui en la lava
                h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
                self.assertFalse(40 <= h * 360 < 100 and l < 0.5, (rgb, c))
        self.assertEqual(lava._hls((128, 128, 128))[0], lava._hls(lava.RESERVE)[0])  # gris → naranja propio
        self.assertTrue(lava.is_green((70, 160, 60)))
        self.assertEqual(lava.background((70, 160, 60))[0], color.mix(lava.COLD, lava._rgb(*lava._hls((70, 160, 60))), 0.05))

    def test_gotas(self):
        self.assertEqual(lava.ambient(12.3, 11, 1280, 720), lava.ambient(12.3, 11, 1280, 720))
        a, b = lava.ambient(10.0, 11, 1280, 720), lava.ambient(10.2, 11, 1280, 720)
        self.assertGreater(sum(y1 > y2 for (_, y1, _), (_, y2, _) in zip(a, b)), 8)  # suben
        for pos in (0, 7, 100, 5000):
            for x, _, r in lava.ambient(pos, 11, 1000, 720):
                self.assertTrue(-r < x < 1000 + r)
            for x, _, _ in lava.front(pos, 1000, 720):
                self.assertTrue(x < 150 or x > 850)  # primer plano solo en los lados
        settled = lava.ambient(3.0, 11, 1280, 720, 0, 1.0)
        self.assertTrue(all(y > 0.9 * 720 for _, y, _ in settled))  # el final las posa abajo
        self.assertEqual(lava.advance(1.0, 0.0, 2), 1.0)  # pausa
        self.assertEqual(lava.advance(1.0, 0.5, 2), 1.0)  # salto
        self.assertEqual(lava.advance(1.0, -0.02, 2), 1.0)
        self.assertGreater(lava.speed(0.5, 1, 0), lava.speed(0.5, 0, 0))  # estribillo más rápido
        self.assertLess(lava.speed(0.5, 0, 1), lava.speed(0.5, 0, 0))  # final más lento
        self.assertLess(lava.speed(0.5, 0, 0, drop_dt=0.12), 0.2 * lava.speed(0.5, 0, 0))  # se espesan

    def test_puente(self):
        self.assertIsNotNone(lava.bridge(0, 0, 50, 90, 0, 40))
        self.assertIsNotNone(lava.bridge(0, 0, 50, 120, 0, 40))
        self.assertIsNone(lava.bridge(0, 0, 50, 200, 0, 40))
        self.assertIsNone(lava.bridge(0, 0, 50, 5, 0, 10))
        self.assertIsNone(lava.bridge(0, 0, 0, 5, 0, 10))
        widths = [abs(p[0][1] - p[-1][1]) for p in (lava.bridge(0, 0, 50, d, 0, 50) for d in (105, 130, 154))]
        self.assertEqual(widths, sorted(widths, reverse=True))

    def test_burbuja_y_golpe(self):
        self.assertEqual(lava.bubble(-0.2), (0.0, 0.0, 0.96))
        m, a, s = lava.bubble(-0.06)  # anticipación: la palabra nueva ya entra, en blanco
        self.assertGreater(a, 0.5)
        self.assertLess(s, 1.0)
        self.assertGreater(max(lava.bubble(t / 100)[0] for t in range(60)), 1.05)  # respira (muelle z=0,5)
        self.assertAlmostEqual(lava.bubble(3.0)[0], 1.0, 2)
        self.assertAlmostEqual(lava.bubble(3.0)[2], 1.0)
        self.assertEqual(lava.beat_scale(0), (1.0, 1.0))
        self.assertAlmostEqual(lava.beat_scale(1)[0], 1.06)
        self.assertEqual(lava.birth_time(2.0), lava.BIRTH)
        self.assertAlmostEqual(lava.birth_time(0.25), 0.2)
        self.assertEqual(lava.seeds(lava.BIRTH), 1.0)
        gaps = [(10.0, 20.0)]
        self.assertEqual([lava.calm(t, gaps) for t in (9.9, 10.0, 15.0, 20.0, 30.0)], [0, 0, 1, 1, 0])

    def test_linea(self):
        delays = []
        for i in range(6):
            t = 0.0
            while lava.enter(t, i, 6)[1] <= 0:
                t += 0.001
            delays.append(t)
        gaps = [b - a for a, b in zip(delays, delays[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # ola, no metrónomo
        self.assertTrue(0.05 <= sum(gaps) / len(gaps) <= 0.09)
        self.assertLessEqual(delays[-1] + 0.2, 0.6)
        self.assertEqual(lava.enter(5, 2, 6), (0.0, 1.0))
        rest, ant, on, sung = lava.slot(-1, 0.4), lava.slot(-0.06, 0.4), lava.slot(0.1, 0.4), lava.slot(2, 0.4)
        self.assertNotEqual(ant, rest)  # anticipación distinta del reposo
        self.assertLess(ant[2], 1.0)
        self.assertEqual(on[1], 1.0)  # la que suena: marcada con su color, no repetida en grande
        self.assertLess(on[0], rest[0])
        self.assertAlmostEqual(sung[0], 0.9)
        self.assertEqual(sung[1:], (0.0, 1.0))
        self.assertIsNone(lava.melt(lava.MELT, 3))
        self.assertGreater(lava.melt(0.15, 3)[0], 0)

    def test_cruce(self):
        """La vieja < 0,2 a los 0,12 s de empezar a gotear; nunca dos legibles ni un hueco (cruce común de arc)."""
        times, ends = [0.0, 2.0, 3.0, 3.4, 20.0], [1.5, 2.95, 3.35, 5.0, 22.0]
        pos = 0.0
        while pos < 22:
            old, new = arc.pair(times, ends, pos)
            if old >= 0:
                ao, an = arc.crossfade(pos, ends[old], times[new])
                self.assertFalse(ao > 0.4 and an > 0.4, pos)
                self.assertGreater(max(ao, an), 0.0, pos)
                if pos - arc.cross_start(ends[old], times[new]) >= 0.12:
                    self.assertLess(ao, 0.2, pos)
            pos += 0.01

    def test_grieta(self):
        self.assertIsNone(lava.crack(-0.1))
        self.assertIsNone(lava.crack(lava.DROP))
        self.assertTrue(1.2 <= lava.DROP <= 1.8)
        self.assertEqual(lava.crack(0.1)[0], 0.0)  # recogida: aún cerrada
        self.assertGreater(lava.gather(0.12), 0.14)
        self.assertEqual(lava.gather(0.5), 0.0)
        self.assertGreater(lava.crack(0.30)[0], 0.9)  # a los 0,3 s ya está abierta
        self.assertEqual(lava.crack(0.3)[1], 1.0)  # blanca
        self.assertLess(lava.crack(1.5)[1], 0.1)  # enfriada
        self.assertLess(lava.crack(1.59)[2], 0.05)
        main, veins = lava.crack_shape()
        self.assertEqual(len(veins), 6)
        self.assertEqual([x for x, _ in main], sorted(x for x, _ in main))
        self.assertTrue(all(-1 <= y <= 1 for v in veins for _, y in v))
        self.assertEqual(lava.vents(0.2), [])
        self.assertEqual(len(lava.vents(1.0)), lava.VENTS)
        rises = [lava.vents(0.5 + k / 10)[0][1] for k in range(8)]
        self.assertEqual(rises, sorted(rises))


class TestLavaPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        return win

    def test_tildes(self):
        from brillomusical import lava_view
        from tests.test_tildes import ink_rows
        for halo in (True, False):
            first, last, h = ink_rows(lava_view.word_pm({}, "ÁÉÍÓÚÑ", 100, (255, 255, 255), halo, 1.0)[0])
            self.assertGreater(first, 0, halo)
            self.assertLess(last, h - 1, halo)

    def test_pinta_pausa_y_tiempos(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win._apply_style("lava")
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 1.1):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("lava", win.views)
            win.beat_t = win.drop_t = -100.0  # pausa: sin golpes ni drop, mismo pos → mismo dibujo
            finish, win.finish.draw = win.finish.draw, lambda *a, **k: None  # el grano común va a 12 fps por reloj
            win.set_snapshot(snap(1.3))
            for _ in range(12):
                win.render(pm)
            a = pm.toImage()
            win.render(pm)
            self.assertEqual(a, pm.toImage(), setting)
            win.finish.draw = finish
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas de 10 (golpe en cada fotograma, con drop)
                win.set_drop()
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            print(f"lava {setting}: {best:.2f} ms/fotograma")
            self.assertLess(best, (14 if setting == "high" else 8) * FACTOR_CI, setting)  # tope §6; objetivo 8 / 4 ms
            for rnd in range(2):  # barrido real cruzando un cambio de línea: 1.ª pasada < 25 ms, 2.ª < 14 ms
                pos = 2.7
                worst = 0.0
                while pos < 3.7:
                    win.set_snapshot(dict(snap(pos), playing=True, stamp=time.time()))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst = max(worst, (time.perf_counter() - t0) * 1000)
                    pos += 0.016
                print(f"lava {setting} barrido {rnd}: {worst:.2f} ms")
                self.assertLess(worst, (25 if rnd == 0 else 14) * FACTOR_CI, (setting, rnd))
            win.close()

    def test_cancion_larga(self):
        """Cachés con tope; palabras enormes, línea en 4K y voz v2 no rompen nada."""
        from PySide6.QtGui import QPixmap
        from brillomusical import lava_view
        from tests.test_constellation import snap
        win = self._win("high", (640, 360))
        pm = QPixmap(640, 360)
        win._apply_style("lava")
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 3 == 0 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False)
                                       for j in range(4)]} for i in range(40)]
                      + [{"t": 80.0, "end": 84.0, "agent": None, "words": [(80.0, 82.0, "a" * 80, False)]}])
        for k in range(170):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["lava"]
        self.assertLessEqual(len(st["lines"]), lava_view.LINES_MAX)
        self.assertLessEqual(len(st["pms"]), lava_view.PMS_MAX)
        win.close()


if __name__ == "__main__":
    unittest.main()

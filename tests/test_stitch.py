"""Bordado: tonos sin oliva ni marrón, puntadas, anticipación, entrada, descosido, aguja, drop firma, flores,
escena, cruce, tildes, pausa, cachés y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import color, cubes, stitch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
COVERS = ((128, 128, 128), (0, 0, 0), (255, 255, 255), (38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60),
          (220, 200, 40), (20, 30, 90))


def _hls(rgb):
    return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


class TestStitch(unittest.TestCase):
    def test_tonos(self):
        for rgb in COVERS:
            T = stitch.tones(rgb)
            h, l, s = _hls(T["hot"])
            self.assertGreaterEqual(l, 0.52, rgb)
            self.assertGreaterEqual(s, 0.6, rgb)
            self.assertFalse(40 <= h * 360 < 100 and l < 0.5, rgb)  # sin oliva
            self.assertLess(max(T["cloth"]), 80, rgb)  # tela oscura, nunca papel
            self.assertLess(_hls(T["cloth"])[2], 0.45, rgb)  # sin teñir toda la escena
            self.assertLessEqual(_hls(T["flower"])[2], 0.71, rgb)
            self.assertGreaterEqual(color.contrast(color.legible(T["hot"], T["cloth"], 5.0), T["cloth"]), 4.5, rgb)
            chalk = color.mix(T["cloth"], stitch.CREAM, stitch.CHALK * 210 / 255)  # hilo marfil al 75 %
            self.assertGreaterEqual(color.contrast(chalk, T["cloth"]), 4.5, rgb)
        self.assertAlmostEqual(_hls(stitch.tones((128, 128, 128))["hot"])[0] * 360, 175, delta=4)  # reserva #2EC4B6
        r, g, b = stitch.tones((236, 228, 214))["cloth"]
        self.assertGreater(b, r)  # carátula clara: vaquero, no marrón

    def test_puntadas(self):
        self.assertEqual(stitch.sew_span(5, 0.4), 0.15)  # 30 ms por letra
        self.assertEqual(stitch.sew_span(20, 2.0), stitch.SEW_MAX)
        self.assertEqual(stitch.sew_span(10, 0.2), 0.1)  # ≤ media palabra
        self.assertEqual(stitch.sewn(-0.1, 0.15, 10), 0.0)
        self.assertEqual(stitch.sewn(0, 0.15, 10), 0.1)
        self.assertEqual(stitch.sewn(0.15, 0.15, 10), 1.0)
        self.assertEqual(len({stitch.sewn(t / 1000, 0.15, 10) for t in range(150)}), 10)  # a saltos
        self.assertEqual(stitch.heat(0.2, 0.4), 1.0)
        self.assertEqual(stitch.heat(2, 0.4), 0.0)

    def test_anticipacion_y_pose(self):
        self.assertEqual(stitch.anticip(-0.2, 0.4), 0.0)
        self.assertGreater(stitch.anticip(-0.06, 0.4), 0.0)
        self.assertNotEqual(stitch.pose(-0.06, 0.4), stitch.pose(-0.5, 0.4))  # distinto del reposo
        self.assertEqual(stitch.pose(-0.5, 0.4), (1.0, stitch.CHALK))
        self.assertLess(stitch.pose(-0.01, 0.4)[0], 1.0)  # encoge antes de crecer
        self.assertAlmostEqual(stitch.pose(0.25, 0.4)[0], 1.02, places=2)  # activa a 1,02 en ≤ 0,25 s
        self.assertAlmostEqual(stitch.pose(2.0, 0.4)[0], 1.0)

    def test_entrada_y_descosido(self):
        n = 6
        starts = [next(k / 1000 for k in range(400) if stitch.enter(k / 1000, i, n)[1] > 0) for i in range(n)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan
        self.assertTrue(all(stitch.enter(0.30, i, n)[1] > 0.99 for i in range(n)))  # línea entera ≤ 0,30 s
        self.assertLessEqual(stitch.enter(0, 0, n)[0], 0.35)
        self.assertEqual(stitch.unpick(1.0), 1.0)
        self.assertEqual(stitch.unpick(0.0), 0.0)

    def test_aguja_y_golpe(self):
        times, ends = [1.0, 2.0], [1.5, 2.5]
        self.assertIsNone(stitch.needle(0, [], []))
        self.assertEqual(stitch.needle(0.0, times, ends), (0, 0.0, 1.0))
        self.assertTrue(0 < stitch.needle(1.9, times, ends)[1] < 1)  # volando a la siguiente
        self.assertEqual(stitch.needle(2.1, times, ends)[0], 1)
        self.assertIsNone(stitch.needle(9, times, ends))
        self.assertEqual(stitch.dip(-0.1), 0.0)
        self.assertAlmostEqual(stitch.dip(0.04), 1.0)
        self.assertEqual(stitch.dip(0.3), 0.0)

    def test_drop_firma(self):
        """Aguja que se clava (0-0,12), pespunte que recorre el óvalo en 0,6 s y tirón con muelle; 1,2-1,8 s."""
        self.assertTrue(1.2 <= stitch.DROP_LIFE <= 1.8)
        self.assertIsNone(stitch.drop_needle(-0.1))
        self.assertEqual(stitch.drop_needle(0.0)[0], 0.0)
        self.assertEqual(stitch.drop_sewn(0.1), 0.0)
        self.assertAlmostEqual(stitch.drop_sewn(stitch.PRICK + stitch.SEW_RUN), 1.0)
        self.assertGreater(stitch.drop_sewn(0.30), 0.15)  # a los 0,30 s ya se ve el pespunte
        self.assertAlmostEqual(stitch.hoop_scale(0.3), 0.98)
        self.assertGreater(max(stitch.hoop_scale(0.72 + k / 100) for k in range(60)), 1.0)  # muelle: se pasa
        self.assertEqual(stitch.hoop_scale(5), 1.0)
        flashes = [k for k in range(100) if stitch.drop_flash(k / 60)]
        self.assertLessEqual(len(flashes), 2)
        self.assertLessEqual(max(stitch.drop_flash(k / 600) for k in range(1000)), 0.18)
        self.assertEqual(stitch.drop_glow(9), 0.0)

    def test_flores(self):
        self.assertEqual(stitch.flower(0, 0.0, 99), 0.0)  # estrofa: ninguna
        self.assertGreater(stitch.flower(0, 1.0, 99), 0.95)  # estribillo
        self.assertEqual(stitch.flower(9, 0.0, 0.5), 0.0)  # drop: aún cosiendo
        self.assertGreater(stitch.flower(9, 0.0, 1.5), 0.5)  # tras el tirón, escalonadas
        self.assertLess(stitch.flower(0, 1.0, 99, outro=1.0), 0.5)  # final: se vacía
        self.assertLessEqual(stitch.FLOWERS, 10)
        self.assertEqual(stitch.ring_alpha(0, 99), 0.0)
        self.assertLess(stitch.ring_alpha(1, 0.11), stitch.ring_alpha(1, 99))

    def test_cruce(self):
        """Barriendo pos cada 10 ms (cruce común): nunca dos líneas > 0,4 ni un fotograma sin letra."""
        times, ends = [0.0, 2.0, 3.0, 20.0], [1.9, 2.95, 4.0, 22.0]
        for k in range(0, 2300):
            pos = k / 100
            _, _, ao, an, _ = cubes.lines_at(times, ends, pos)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            if 0 <= pos < 22.5 and not 5.9 < pos < 19.9:
                self.assertGreater(max(ao, an), 0.05, pos)


class TestStitchPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, tildes, pausa, cachés y tiempos."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality, stitch_view  # noqa: F401
        from tests.test_constellation import MODEL, Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("stitch")
        win.set_snapshot(snap(0.5))
        return win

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
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("stitch", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("stitch")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["stitch"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["words"]), 40)
        self.assertLessEqual(len(st["brushes"]), 13)
        self.assertLessEqual(len(st["sprigs"]), 4 * (stitch.STAGES + 1))
        win.close()

    def test_tildes(self):
        from brillomusical import stitch_view
        from tests.test_tildes import ink_rows
        st = {}
        for px in (40, 108):
            word = stitch_view._word(st, "ÁÉÍÓÚÑ", px, 1.0)
            for kind, rgb in (("chalk", None), ("hot", (230, 80, 90))):
                first, last, h = ink_rows(stitch_view._pm(st, word, kind, rgb, 1.0))
                self.assertGreater(first, 0, (px, kind))
                self.assertLess(last, h - 1, (px, kind))

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        a, b = QPixmap(1280, 720), QPixmap(1280, 720)
        s = dict(snap(1.3), playing=False)
        for _ in range(12):
            win.set_snapshot(s)
            win.render(a)
        win.set_snapshot(s)
        win.render(a)
        win.set_snapshot(s)
        win.render(b)
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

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
                    for k in range(200):
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nstitch {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


class TestBordadoEscena(unittest.TestCase):
    def test_escena_sigue_la_cancion(self):
        verse, chorus, outro = stitch.scene(0.4, 0, 0, 0, 0), stitch.scene(0.8, 1, 0, 0, 0), stitch.scene(0.3, 0, 0, 0, 1)
        self.assertGreater(chorus["lamp"], verse["lamp"])
        self.assertGreater(outro["warm"], verse["warm"])  # final: luz cálida
        self.assertGreater(outro["shade"], verse["shade"])
        self.assertAlmostEqual(stitch.scene(0.4, 0, 0, 0, 0, gap=True)["lamp"], 0.7 * verse["lamp"])  # instrumental

    def test_lamp_hilos_y_pelusas(self):
        x, y = stitch.lamp(17.0)
        self.assertTrue(0.1 < x < 0.9 and 0.2 < y < 0.7)
        self.assertLess(abs(stitch.sway(3.0, 1, 2.0)), 0.03)
        for k in range(9):
            x, y, _ = stitch.lint(k, 33.3)
            self.assertTrue(0 <= x < 1 and 0 <= y < 1)
        self.assertEqual(stitch.lint(3, 5.0), stitch.lint(3, 5.0))  # determinista


if __name__ == "__main__":
    unittest.main()

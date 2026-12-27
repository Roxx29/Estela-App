"""Cubos: tonos y suelo sin oliva, rodar y anticipación, entrada y cruce, ola, line clear, pintura y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import color, cubes

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _hls(rgb):
    return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


class TestCubes(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (236, 228, 214), (70, 160, 60)):
            for c in cubes.tones(rgb):
                h, l, s = _hls(c)
                self.assertGreaterEqual(l, 0.52, rgb)
                self.assertGreaterEqual(s, 0.59, rgb)
        self.assertAlmostEqual(_hls(cubes.tones((128, 128, 128))[0])[0] * 360, 175, delta=3)  # reserva #4FD1C5

    def test_suelo_sin_oliva(self):
        for rgb in ((236, 228, 214), (220, 200, 40), (150, 170, 40)):  # clara, amarilla, verde-amarilla
            base, gt = cubes.ground(cubes.tones(rgb)[0])
            deg = _hls(gt)[0] * 360
            self.assertTrue(deg < 40 or deg >= 100, (rgb, deg))  # gira a naranja o a esmeralda
        self.assertEqual(cubes.ground(cubes.tones((230, 80, 90))[0])[0], cubes.NIGHT)

    def test_contraste_de_caras(self):
        from brillomusical.cubes_view import _face_colors
        for rgb in ((230, 80, 90), (236, 228, 214), (255, 0, 170), (70, 160, 60), (38, 30, 52)):
            for tint in cubes.tones(rgb):
                top, bottom, ink, _ = _face_colors(tint, "cur")
                self.assertGreaterEqual(color.contrast(ink, bottom), 4.5, rgb)
                for state in ("off", "sung"):
                    top, bottom, ink, _ = _face_colors(tint, state)
                    self.assertGreaterEqual(color.contrast(ink, top), 3.0, (rgb, state))
                self.assertNotEqual(_face_colors(tint, "off"), _face_colors(tint, "sung"))  # pendiente ≠ cantada

    def test_rueda_y_anticipacion(self):
        self.assertEqual(cubes.roll(-1), 0)
        self.assertGreater(max(cubes.roll(t / 100) for t in range(32)), 90)  # se pasa y vuelve
        self.assertAlmostEqual(cubes.roll(cubes.ROLL), 90)
        self.assertEqual(cubes.anticip(-0.2), 0)
        self.assertGreater(cubes.anticip(-0.06), 0)  # distinto del reposo antes de sonar
        self.assertEqual(cubes.anticip(0.05), 0)
        self.assertEqual(cubes.cooled(0.1, 0.4), 0)
        self.assertEqual(cubes.cooled(2, 0.4), 1)

    def test_entrada(self):
        self.assertEqual(cubes.enter(0, 0, 6), 0)
        self.assertEqual(cubes.enter(1, 5, 6), 1)
        self.assertLessEqual(cubes.SPAN + cubes.ENTER, 0.30)  # la línea entera en ≤ 0,30 s
        gaps = []
        for i in range(1, 6):  # escalonado con huecos que se acortan
            t = [next(k / 1000 for k in range(400) if cubes.enter(k / 1000, j, 6) > 0) for j in (i - 1, i)]
            gaps.append(t[1] - t[0])
        self.assertGreater(gaps[0], gaps[-1])
        self.assertAlmostEqual(cubes.land(0), -cubes.DROP_IN)  # cae desde 0,35 em
        self.assertGreater(max(cubes.land(t / 100) for t in range(100)), 0)  # rebota al tocar
        self.assertEqual(cubes.land(1), 0)

    def test_cruce(self):
        """Barriendo pos cada 10 ms: nunca dos líneas > 0,4 ni un fotograma sin letra; la vieja se va del todo."""
        times, ends = [0.0, 2.0, 3.0, 20.0], [1.9, 2.95, 4.0, 22.0]
        for k in range(0, 2300):
            pos = k / 100
            old, new, ao, an, _ = cubes.lines_at(times, ends, pos)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            if 0 <= pos < 22.5 and not 5.9 < pos < 19.9:  # fuera del instrumental largo siempre hay letra
                self.assertGreater(max(ao, an), 0.05, pos)
        self.assertEqual(cubes.leave(1.0), 0)
        self.assertEqual(cubes.leave(0.0), 1)
        self.assertGreater(cubes.leave(0.25), cubes.leave(0.81))
        _, _, _, an, _ = cubes.lines_at(times, ends, 26.0)
        self.assertLess(an, 0.01)  # la última línea se funde

    def test_ola(self):
        self.assertEqual(cubes.wave(0.5, -1), 0)
        self.assertEqual(cubes.wave(0.5, 9), 0)
        self.assertGreater(cubes.wave(0.45, 0.2), 0)
        self.assertIsNone(cubes.ring(0.1, 0.0))  # sin estribillo no hay ola continua
        self.assertAlmostEqual(cubes.ring(cubes.RING + 0.1, 1.0), 0.1)
        self.assertIsNotNone(cubes.ring(0.1, 0.0, gap=True))  # el instrumental sigue vivo

    def test_line_clear(self):
        self.assertIsNone(cubes.clear(-0.01, 0.5))
        self.assertIsNone(cubes.clear(cubes.CLEAR, 0.5))
        self.assertAlmostEqual(cubes.clear(0.119, 0.0)[2], 0.4, places=2)  # se ilumina al 0,4
        self.assertEqual(cubes.clear(0.3, 0.0)[1], 0.0)  # el centro ya se borró...
        self.assertEqual(cubes.clear(0.2, 1.0)[1], 1.0)  # ...el borde aún no (del centro hacia fuera)
        self.assertGreater(cubes.clear(0.18, 0.0)[0], 0)  # cae
        self.assertLess(cubes.clear(0.42, 0.5)[1], 0.01)  # franja vacía
        dy, al, _ = cubes.clear(cubes.CLEAR - 0.01, 1.0)
        self.assertGreater(al, 0.99)
        self.assertLess(abs(dy), 0.05)  # la nueva ya está en su sitio
        self.assertTrue(any(cubes.clear(0.45 + k / 100, 0.0)[0] < 0 for k in range(60)))  # muelle con pasada
        self.assertIsNotNone(cubes.sweep(0.3))
        self.assertIsNone(cubes.sweep(0.05))
        frames = [cubes.flash(k / 60) for k in range(120)]
        self.assertLessEqual(max(frames), 0.18)
        self.assertLessEqual(sum(f > 0 for f in frames), 2)
        self.assertGreater(cubes.gather(0.1), 0.5)
        self.assertEqual(cubes.gather(0.5), 0)
        self.assertIsNotNone(cubes.shard(0, 0.3))

    def test_restos(self):
        calm = sum(cubes.debris(k, 3.0, 0.15, 0.0) is not None for k in range(30))
        chorus = sum(cubes.debris(k, 3.0, 0.8, 0.0) is not None for k in range(30))
        drop = sum(cubes.debris(k, 3.0, 1.0, 1.0) is not None for k in range(30))
        self.assertTrue(calm < chorus < drop)
        self.assertEqual(cubes.debris(1, 7.5, 0.5, 0), cubes.debris(1, 7.5, 0.5, 0))  # solo de la posición


class TestCubesPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, tildes, pausa, cachés y tiempos."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("cubes")
        win.set_snapshot(snap(0.5))
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("cubes", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("cubes")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["cubes"]
        self.assertLessEqual(len(st["lines"]), 7)
        self.assertLessEqual(len(st["pms"]), 91)
        win.close()

    def test_tildes(self):
        from PySide6.QtGui import QFontMetricsF
        from brillomusical import cubes_view
        st = {}
        for px in (40, 78):
            pm = cubes_view._face(st, "ÁÉÍÓÚÑ", px, (230, 80, 90), "cur", 1.0)
            self.assertGreaterEqual(pm.height(), QFontMetricsF(cubes_view._font(st, px)).height())

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        a, b = QPixmap(1280, 720), QPixmap(1280, 720)
        s = dict(snap(1.3), playing=False)
        for _ in range(12):  # capas secundarias horneadas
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
            print(f"\ncubes {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

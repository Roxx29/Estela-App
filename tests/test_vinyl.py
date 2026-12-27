"""Vinilo: giro a 33⅓ rpm, scratch del drop, caídas al surco, arco de letras, brazo, coreografía, color y pintura."""
import math
import os
import time
import unittest

from brillomusical import arc, color, vinyl


class TestVinyl(unittest.TestCase):
    def test_giro_33_rpm_y_pausa(self):
        self.assertEqual(vinyl.spin(0), 0.0)
        self.assertAlmostEqual(vinyl.spin(11) - vinyl.spin(10), 200.0, places=3)  # 33⅓ rpm, ya lanzado
        self.assertLess(vinyl.spin(0.1), 200 * 0.1)  # arranque suave
        self.assertEqual(vinyl.rotation(5.0, 200), vinyl.rotation(5.0, 200))  # misma posición, mismo dibujo (pausa)

    def test_final_frena_a_un_tercio(self):
        self.assertEqual(vinyl.lag(100, 200), 0.0)
        self.assertEqual(vinyl.lag(100, 0), 0.0)
        t = 0.9 * 200 + vinyl.SLOW_RAMP + 2
        v = (vinyl.base(t + 0.01, 200) - vinyl.base(t, 200)) / 0.01
        self.assertAlmostEqual(v, 200 * (1 - vinyl.SLOW), places=2)  # ×0,3
        prev = None
        for k in range(200):  # sin saltos al empezar a frenar
            b = vinyl.base(178 + k * 0.05, 200)
            if prev is not None:
                self.assertLess(abs(b - prev - 10), 10.01)
            prev = b
        self.assertAlmostEqual((vinyl.landing(190, 200) + vinyl.base(190, 200)) % 360, 180.0)

    def test_scratch_recupera_la_fase(self):
        self.assertEqual(vinyl.scratch(-1), 0.0)
        self.assertAlmostEqual(vinyl.scratch(vinyl.SCRATCH_BACK), -vinyl.SCRATCH_DEG)  # 90° atrás en 0,12 s
        self.assertAlmostEqual(vinyl.scratch(vinyl.SCRATCH_T - 1e-9), 0.0, places=4)  # sin salto al acabar
        self.assertEqual(vinyl.scratch(vinyl.SCRATCH_T), 0.0)
        speeds = []
        for i in range(1, 132):  # tras el tirón el disco parte de parado y nunca va hacia atrás
            dt = vinyl.SCRATCH_BACK + i / 100
            speeds.append(200 + (vinyl.scratch(dt + 0.001) - vinyl.scratch(dt)) / 0.001)
        self.assertGreater(min(speeds), -1.0)
        self.assertGreater(max(speeds), 300)  # el tirón se nota
        self.assertLess(vinyl.scratch(0.06), -30)

    def test_drop_firma(self):
        self.assertEqual(vinyl.collect(-0.1), 0.0)
        self.assertGreater(vinyl.collect(0.1), 0.8)  # recogida antes del impacto
        self.assertEqual(vinyl.collect(0.3), 0.0)
        flashes = [vinyl.flash(i / 60) for i in range(120)]
        self.assertLessEqual(max(flashes), 0.18)
        self.assertLessEqual(sum(1 for f in flashes if f), 2)  # ≤ 2 fotogramas
        self.assertAlmostEqual(vinyl.arm_kick(vinyl.SCRATCH_BACK), 4.0)
        self.assertLess(min(vinyl.arm_kick(0.12 + i / 100) for i in range(60)), 0.0)  # cae con rebote (muelle)
        self.assertEqual(vinyl.arm_kick(2.0), 0.0)
        self.assertAlmostEqual(vinyl.tape(vinyl.SCRATCH_BACK), 1.06)
        self.assertEqual(vinyl.tape(0.3), 1.0)
        r = vinyl.rings(0.13)
        self.assertTrue(r and r[0][0] > 0.95)  # el anillo empieza fuera…
        self.assertTrue(all(0.35 <= s <= 1 for s, _ in vinyl.rings(0.6)))  # …y va hacia la etiqueta
        self.assertEqual(vinyl.rings(2.0), [])
        self.assertIsNone(vinyl.burst(0, 0.05))
        self.assertEqual(sum(vinyl.burst(k, 0.5) is not None for k in range(24)), 24)  # ráfaga visible a 0,5 s
        self.assertEqual(vinyl.sheen_turn(1.0), 3.0)

    def test_caidas_y_surcos(self):
        self.assertEqual(vinyl.fall_times([0.0, 0.4, 0.8], 5.0), [0.4, 0.8, 0.8 + vinyl.HOLD])
        self.assertEqual(vinyl.fall_times([0.0, 0.4], 0.2), [0.4, 0.4])  # nunca antes de empezar
        self.assertEqual(vinyl.fall_times([], 3.0), [])
        self.assertEqual(vinyl.fall(0.0), 0.0)
        self.assertEqual(vinyl.fall(10.0), 1.0)
        self.assertGreater(vinyl.fall(0.15, short=True), vinyl.fall(0.15))
        radii = [vinyl.spiral(t / 10) for t in range(300)]
        self.assertTrue(all(vinyl.INNER <= r <= vinyl.OUTER for r in radii))  # sin pisar la etiqueta
        self.assertGreater(vinyl.INNER, vinyl.LABEL + 0.05)
        self.assertGreater(vinyl.spiral(1.0), vinyl.spiral(2.0))  # la espiral va hacia dentro
        self.assertAlmostEqual(vinyl.spiral(0.0), vinyl.OUTER)
        self.assertAlmostEqual((vinyl.landing(3.0) + vinyl.spin(3.0)) % 360, 180.0)  # cae a las 9
        c = vinyl.word_centers([1.0, 1.01], [30, 30], [200, 200], 10)  # casi a la vez: la segunda, detrás
        self.assertAlmostEqual(c[0] - c[1], math.degrees(70 / 200))
        c = vinyl.word_centers([1.0, 1.5], [30, 30], [200, 200], 10)
        self.assertAlmostEqual(c[1], vinyl.landing(1.5))

    def test_arco(self):
        self.assertEqual(vinyl.arc_layout([], 100, 0), [])
        a = vinyl.arc_layout([10] * 5, 100, 180)
        self.assertTrue(all(x > y for x, y in zip(a, a[1:])))  # antihorario
        self.assertAlmostEqual(a[0] - a[1], math.degrees(0.1))
        b = vinyl.arc_layout([10] * 200, 50, 0)  # no cabe: se aprieta
        self.assertLessEqual(b[0] - b[-1], vinyl.MAX_ARC)

    def test_opacidad_y_destello(self):
        self.assertEqual(vinyl.letter_alpha(0, 60), 1.0)
        self.assertEqual(vinyl.letter_alpha(60, 60), 0.0)
        self.assertGreaterEqual(vinyl.letter_alpha(40, 60), 0.35)
        self.assertAlmostEqual(vinyl.glint(vinyl.LIGHT_DEG), 1.0)
        self.assertAlmostEqual(vinyl.glint(vinyl.LIGHT_DEG + 180), 1.0)
        self.assertLess(vinyl.glint(vinyl.LIGHT_DEG + 90), 0.01)

    def test_brazo(self):
        d, length = 400.0, 320.0
        for r in (100.0, 250.0):
            a = math.radians(vinyl.arm_reach(d, length, r))
            self.assertAlmostEqual(math.sqrt(d * d + length * length - 2 * d * length * math.cos(a)), r, places=6)
        self.assertGreater(vinyl.needle(0, 200), vinyl.needle(150, 200))  # la aguja avanza hacia dentro
        self.assertEqual(vinyl.arm_in(0, 200), 0.0)
        self.assertAlmostEqual(vinyl.arm_in(10, 200), 1.0)
        self.assertLess(vinyl.arm_in(199.9, 200), 0.05)  # se levanta al final
        self.assertEqual(vinyl.needle(5, 0), 0.93)

    def test_palabra_grande_entrada_y_anticipacion(self):
        rest = vinyl.big_word(1.0, -1.0)
        self.assertEqual(rest, (0.0, 1.0, 1.0))
        self.assertNotEqual(vinyl.big_word(1.0, -0.06), rest)  # se recoge antes de volar
        dx, s, a = vinyl.big_word(1.0, -0.06)
        self.assertLess(dx, 0)  # hacia atrás (vuela a la derecha)
        self.assertLess(s, 1)
        self.assertEqual(vinyl.big_word(-0.1, -1)[2], 0.0)
        self.assertAlmostEqual(vinyl.big_word(0.0, -1)[0], 0.3)  # entra desde +0,3 em
        self.assertLess(abs(vinyl.big_word(0.25, -1)[0]), 0.01)  # en su sitio en ≤ 0,25 s
        self.assertGreater(vinyl.big_word(0.1, -1)[2], 0.99)  # color en ~0,10 s

    def test_linea_pequena(self):
        self.assertEqual(vinyl.row_alpha(-1, -2), 0.5)
        self.assertGreater(vinyl.row_alpha(-0.06, -1), 0.5)  # anticipación: sube antes de sonar
        self.assertEqual(vinyl.row_alpha(0.1, -0.1), 1.0)
        self.assertAlmostEqual(vinyl.row_alpha(1, 0.5), 0.38)
        self.assertEqual(vinyl.split_rows([50, 60], 10, 500), [[0, 1]])
        rows = vinyl.split_rows([60, 70, 50, 40, 30], 10, 160)  # «final» nunca sola abajo
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[1]), 2)
        self.assertIsNone(vinyl.split_rows([200, 200, 200], 10, 150))  # no cabe: la vista baja la letra
        self.assertEqual(vinyl.split_rows([], 10, 100), [[]])

    def test_cruce_de_lineas(self):
        """Barrido cada 10 ms con los cruces de arc: nunca dos líneas legibles ni un hueco con letra pendiente."""
        times = [0.0, 2.0, 3.8, 6.0, 8.0, 12.0]
        ends = [1.55, 3.55, 5.0, 7.95, 9.55, 13.6]
        for n in range(1, 1300):
            pos = n / 100
            o, k = arc.pair(times, ends, pos)
            if o < 0 or k < 0:
                continue
            ao, an = arc.crossfade(pos, ends[o], times[k])
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            self.assertGreater(max(ao, an), 0.0, pos)

    def test_color(self):
        self.assertEqual(vinyl.tone((128, 128, 128)), vinyl.tone(vinyl.RESERVE))  # gris → ámbar propio
        import colorsys
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40), (10, 10, 10)):
            h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in vinyl.tone(rgb)))
            self.assertTrue(0.54 <= l <= 0.65 and 0.6 <= s <= 0.86, rgb)
            self.assertFalse(1 / 6 < h < 0.3, rgb)  # nada de amarillo-verde (oliva al oscurecer)
            self.assertGreaterEqual(color.contrast(color.legible(vinyl.tone(rgb), (12, 9, 8), 4.5), (12, 9, 8)), 4.5)
        h = colorsys.rgb_to_hls(*(v / 255 for v in vinyl.tone((150, 170, 40))))[0] * 360
        self.assertTrue(120 <= h <= 160)  # verde-amarillo → esmeralda

    def test_polvo_determinista(self):
        self.assertEqual(vinyl.dust(3, 10.0, 10), vinyl.dust(3, 10.0, 10))
        self.assertEqual(vinyl.dust(12, 10.0, 10)[2], 0.0)  # fuera del recuento: invisible
        for k in range(26):
            x, y, a = vinyl.dust(k, 7.3, 26)
            self.assertTrue(0 <= x < 1 and 0 <= y < 1 and 0 <= a <= 1)


def _app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class TestVinylPaint(unittest.TestCase):
    def _win(self, setting, model=None):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(1280, 720)
        win.set_lyrics("", model or MODEL)
        win._apply_style("vinyl")
        return win

    def test_tildes_sin_cortar(self):
        _app()
        from brillomusical import vinyl_view
        win = self._win("high")
        st = {}
        for px in (20, 79):
            img = vinyl_view._text(st, win, "ÁÉÍÓÚÑ", px, (255, 255, 255), True, force=True).toImage()
            self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))
        win.close()

    def test_pintura_pausa_tiempos_y_cachés(self):
        _app()
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import vinyl_view
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 199.5):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("vinyl", win.views)
            win.set_snapshot(dict(snap(2.5), playing=False))
            shots = []
            for wait in (0.0, 0.7):  # en pausa la vista no cambia (golpe y drop ya pasaron)
                pm.fill(0)
                q = QPainter(pm)
                vinyl_view.paint(win, q, time.monotonic() + 5 + wait, 1280, 720)
                q.end()
                shots.append(pm.toImage())
            self.assertEqual(shots[0], shots[1])
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas: la contención con otros procesos solo suma
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            print(f"\nvinyl {setting}: {best:.2f} ms")
            self.assertLess(best, 14 * FACTOR_CI)
            worst = []
            for rnd in range(2):  # barrido real cruzando cambios de línea (incluido el prehorneado)
                mx = 0.0
                for k in range(150):
                    win.set_snapshot(dict(snap(1.2 + k * 0.016), playing=True))
                    t0 = time.perf_counter()
                    win.render(pm)
                    mx = max(mx, (time.perf_counter() - t0) * 1000)
                worst.append(mx)
            print(f"vinyl {setting} barrido: 1.ª {worst[0]:.1f} ms, 2.ª {worst[1]:.1f} ms")
            self.assertLess(worst[0], 25 * FACTOR_CI)
            self.assertLess(worst[1], 14 * FACTOR_CI)
            win.close()
        win = self._win("high", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35,
                                             "supercalifragilistico" * 2 if j == 3 and i % 3 else f"p{i}x{j}", j == 2)
                                            for j in range(4)]} for i in range(40)])
        pm = QPixmap(640, 360)
        win.resize(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["vinyl"]
        self.assertLessEqual(len(st["lines"]), 13)
        self.assertLessEqual(len(st["pms"]), 121)
        self.assertLessEqual(len(st["gl"]), 161)
        win.close()


if __name__ == "__main__":
    unittest.main()

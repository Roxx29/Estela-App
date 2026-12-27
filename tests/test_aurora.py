"""Aurora: color, palabra (anticipación, activación, sin estirar), entrada, cruce de líneas, drop, escena y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import aurora, color


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


class TestAurora(unittest.TestCase):
    def test_color(self):
        covers = {"gris": (128, 128, 128), "negra": (10, 10, 10), "blanca": (250, 250, 250), "oscura": (38, 30, 52),
                  "clara": (236, 228, 214), "saturada": (255, 0, 170), "verde": (70, 160, 60),
                  "amarilla": (250, 240, 120), "azul": (20, 30, 90)}
        for name, rgb in covers.items():
            c1, c2, c3 = aurora.tones(rgb)
            h, l, s = _hls(c1)
            self.assertTrue(0.52 <= l <= 0.66 and 0.6 <= s <= 0.86, name)
            self.assertGreaterEqual(color.contrast(color.legible(c1, aurora.SKY), aurora.SKY), 4.5, name)
            if 40 / 360 <= h <= 160 / 360:  # verdes y amarillos: nunca oliva (verde lima o esmeralda)
                self.assertGreaterEqual(h, 90 / 360, name)
            self.assertAlmostEqual((_hls(c2)[0] - h) % 1.0, 40 / 360, delta=0.02)
            self.assertAlmostEqual((_hls(c3)[0] - h) % 1.0, 150 / 360, delta=0.02)
        for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250)):  # sin color: verde aurora
            self.assertAlmostEqual(_hls(aurora.tones(rgb)[0])[0], _hls(aurora.FALLBACK)[0], delta=0.01)

    def test_palabra(self):
        rest = aurora.word(-1, 0.4)
        self.assertEqual(rest, (0.0, 1.0, aurora.PENDING, 0.0))
        ant = aurora.word(-0.06, 0.4)
        self.assertNotEqual(ant, rest)  # anticipación: encoge (0,96 como mucho) y la luz sube
        self.assertLess(ant[1], 1.0)
        self.assertGreaterEqual(ant[1], 0.96)
        self.assertGreater(ant[2], aurora.PENDING)
        dy, s, a, g = aurora.word(0.25, 1.0)  # activa en ≤ 0,25 s
        self.assertAlmostEqual(a, 1.0, delta=0.01)
        self.assertAlmostEqual(s, aurora.LIVE_SCALE, delta=0.005)
        self.assertAlmostEqual(g, 1.0)
        self.assertLess(dy, 0)  # sube al encenderse
        for tw in [k / 100 for k in range(-20, 120)]:  # sin sobrepaso ni escalas raras
            self.assertTrue(0.95 <= aurora.word(tw, 0.5)[1] <= aurora.LIVE_SCALE + 1e-9)
        dy, s, a, g = aurora.word(5, 0.4)
        self.assertEqual((round(dy, 6), s, g), (0.0, 1.0, 0.0))
        self.assertAlmostEqual(a, aurora.SUNG)
        self.assertGreaterEqual(color.contrast(color.mix(aurora.SKY, (255, 255, 255), aurora.PENDING), aurora.SKY), 3)
        self.assertTrue(aurora.is_current(0.1, 0.4))
        self.assertFalse(aurora.is_current(0.5, 0.4))

    def test_entrada_escalonada(self):
        self.assertEqual(aurora.enter(0, 0, 5)[1], 0.0)
        self.assertEqual(aurora.enter(2, 4, 5), (0.0, 1.0))
        for n in (2, 4, 6, 9):  # la línea entera en ≤ 0,30 s de escalonado + la entrada de la última palabra
            self.assertGreater(aurora.enter(aurora.SPAN + aurora.LINE_IN, n - 1, n)[1], 0.999)
        delays = []
        for i in range(6):  # retraso de cada palabra: el primer instante con opacidad > 0
            t = 0.0
            while aurora.enter(t, i, 6)[1] <= 0:
                t += 0.001
            delays.append(t)
        gaps = [b - a for a, b in zip(delays, delays[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan: ola, no metrónomo
        self.assertTrue(0.05 <= sum(gaps) / len(gaps) <= 0.09)
        self.assertLess(aurora.enter(0.1, 0, 3, fast=True)[0], aurora.enter(0.1, 0, 3)[0])  # rap: más rápida
        self.assertEqual(aurora.leave(1.0), (0.0, 1.0))
        self.assertLess(aurora.leave(0.2)[0], 0)  # la vieja sube

    def test_cruce(self):
        times = [0.0, 2.0, 3.0, 3.4, 20.0]  # normal, rápida, rap y tras un instrumental largo
        ends = [1.5, 2.95, 3.35, 5.0, 22.0]
        pos = -0.5
        while pos < 26:
            old, new, a_old, a_new, _ = aurora.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)  # nunca dos líneas legibles
            if 0 <= pos < 5.2 and new >= 0:  # ni un fotograma sin letra mientras se canta
                self.assertGreater(max(a_old, a_new), 0.05, pos)
            pos += 0.01
        self.assertEqual(aurora.lines_at(times, ends, 1.8)[:2], (0, 1))  # la nueva llega antes de su inicio
        self.assertLess(aurora.lines_at(times, ends, 26)[3], 0.01)  # la última se funde
        self.assertEqual(aurora.lines_at(times, ends, -1)[1], -1)

    def test_drop(self):
        self.assertEqual(aurora.drop(-0.1), (1.0, None, 0.0))
        self.assertEqual(aurora.drop(aurora.DROP_LEN)[1], None)
        self.assertTrue(1.2 <= aurora.DROP_LEN <= 1.8)
        self.assertAlmostEqual(aurora.drop(0.12)[0], 0.6)  # recogida
        self.assertIsNotNone(aurora.drop(0.30)[1])  # a los 0,3 s la banda ya está en pantalla
        self.assertGreater(aurora.drop(0.30)[1], 0.05)
        xs = [aurora.drop(0.12 + k / 50)[1] for k in range(0, 50)]
        self.assertEqual(xs, sorted(xs))  # de izquierda a derecha
        self.assertGreater(xs[-1], 1.0)
        self.assertAlmostEqual(aurora.drop(0.7)[0], 1.2)  # las cortinas al 120 %
        self.assertLess(abs(aurora.drop(1.79)[0] - 1.0), 0.01)
        self.assertLessEqual(max(aurora.drop(k / 100)[2] for k in range(180)), 0.5)
        self.assertLess(aurora.drop(0.7, 0.5)[0], aurora.drop(0.7)[0])  # segundo drop, a media fuerza
        self.assertAlmostEqual(aurora.lit(0.5, 0.5, 0.5), 0.3)
        self.assertEqual(aurora.lit(0.5, 0.5, 0.9), 0.0)
        self.assertEqual(aurora.lit(None, 0, 0.5), 0.0)

    def test_escena(self):
        self.assertEqual(aurora.advance(1.0, 0.0, 2), 1.0)  # pausa
        self.assertEqual(aurora.advance(1.0, 0.5, 2), 1.0)  # salto
        self.assertEqual(aurora.advance(1.0, -0.02, 2), 1.0)
        self.assertGreater(aurora.speed(0.5, 1, 0), aurora.speed(0.5, 0, 0))
        self.assertLess(aurora.speed(0.5, 0, 1), aurora.speed(0.5, 0, 0))
        for i in range(3):
            for k in range(101):
                x = k / 100
                self.assertTrue(0.5 < aurora.edge(x, i) < 0.95)
                self.assertTrue(0.0 <= aurora.rays(x, i) <= 1.0)
            for t in range(0, 300, 7):
                dx, sy, a = aurora.curtain(i, t)
                self.assertLess(abs(dx), 0.05)
                self.assertTrue(0 < a <= aurora.PEAK)
        for k in range(101):
            self.assertGreater(aurora.ridge(k / 100, True), aurora.CENTER + 0.08)  # la cordillera no pisa la letra
            self.assertGreater(aurora.ridge(k / 100, False), aurora.HORIZON)
        for k in range(aurora.FLAKES):
            x, y, r, a = aurora.flake(k, 12.3, aurora.FLAKES)
            self.assertLessEqual(a, 0.35)
        self.assertEqual(aurora.split([100, 100], 10, 500), [[0, 1]])
        rows = aurora.split([200, 80, 150, 60, 90], 20, 400)
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[1]), 2)  # sin palabra huérfana


class TestAuroraPaint(unittest.TestCase):
    """Tildes, pausa, casos límite, cachés con tope y tiempos por fotograma (Alta y Ligera)."""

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
        from brillomusical import aurora_view
        from tests.test_tildes import ink_rows
        for kind in ("live", "plain"):
            first, last, h = ink_rows(aurora_view.word_pm({}, "ÁÉÍÓÚÑ", 100, kind, (61, 255, 176), 1.0))
            self.assertGreater(first, 0, kind)
            self.assertLess(last, h - 1, kind)

    def test_pinta_pausa_y_tiempos(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win._apply_style("aurora")
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 1.1):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("aurora", win.views)
            win.beat_t = win.drop_t = -100.0  # pausa: sin golpes ni drop, mismo pos → mismo dibujo
            win.set_snapshot(snap(1.3))
            for _ in range(12):
                win.render(pm)
            a = pm.toImage()
            win.render(pm)
            self.assertEqual(a, pm.toImage(), setting)
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas de 10 (con golpe en cada fotograma)
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            for rnd in range(2):  # barrido real cruzando un cambio de línea: 1.ª pasada < 25 ms, 2.ª < 14 ms
                worst, pos = 0.0, 2.7
                while pos < 3.7:
                    win.set_snapshot(dict(snap(pos), playing=True, stamp=time.time()))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst = max(worst, (time.perf_counter() - t0) * 1000)
                    pos += 0.016
                self.assertLess(worst, (25 if rnd == 0 else 14) * FACTOR_CI, (setting, rnd))
            win.close()

    def test_cancion_larga(self):
        """No se acumulan líneas compuestas ni palabras; palabras enormes, coros y voz v2 no rompen nada."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35,
                                        long if j == 3 else f"p{i}x{j}", j == 2) for j in range(4)]}
                            for i in range(40)])
        win._apply_style("aurora")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["aurora"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 8)
        self.assertLessEqual(len(st["pms"]), 111)
        win.close()


if __name__ == "__main__":
    unittest.main()

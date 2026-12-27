"""Marea: color, palabra (anticipación, activación), entrada, cruce de líneas, Ola Hokusai, escena, tildes y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import color, tide


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


class TestTide(unittest.TestCase):
    def test_color(self):
        covers = {"gris": (128, 128, 128), "negra": (10, 10, 10), "blanca": (250, 250, 250), "oscura": (38, 30, 52),
                  "clara": (236, 228, 214), "saturada": (255, 0, 170), "verde": (70, 160, 60),
                  "amarilla": (250, 240, 120), "azul": (20, 30, 90)}
        for name, rgb in covers.items():
            c1, c2 = tide.palette(rgb)
            h, l, s = _hls(c1)
            self.assertTrue(0.52 <= l <= 0.66 and 0.6 <= s <= 0.86, name)
            self.assertGreaterEqual(color.contrast(color.legible(c1, tide.NIGHT), tide.NIGHT), 4.5, name)
            self.assertFalse(50 / 360 < h < 135 / 360, name)  # ni oliva ni verde-amarillo: oro o esmeralda
        self.assertGreaterEqual(_hls(tide.palette((70, 160, 60))[0])[0], 140 / 360 - 0.01)  # verde → esmeralda
        self.assertEqual(tide.dark((70, 160, 60)), tide.COLD)  # el verde se mezcla con el oscuro frío
        self.assertEqual(tide.dark((20, 30, 90)), tide.NIGHT)
        for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250)):  # sin color: luna fría
            self.assertAlmostEqual(_hls(tide.palette(rgb)[0])[0], tide.FALLBACK_HUE, delta=0.01)
        r, _, b = tide.tones((128, 128, 128))[0]  # la versión anterior (garden) sigue igual
        self.assertGreater(b, r)

    def test_palabra(self):
        rest = tide.word(-1, 0.4)
        self.assertEqual(rest, (0.0, 1.0, tide.PENDING, 0.0, tide.REF_PENDING))
        ant = tide.word(-0.06, 0.4)
        self.assertNotEqual(ant, rest)  # anticipación: amago hacia el agua y la luz sube
        self.assertGreater(ant[0], 0)
        self.assertGreater(ant[2], tide.PENDING)
        dy, s, a, g, ref = tide.word(0.25, 1.0)  # activa en ≤ 0,25 s
        self.assertLess(dy, -0.06)  # sube
        self.assertAlmostEqual(s, tide.LIVE_SCALE, delta=0.002)
        self.assertEqual((a, g), (1.0, 1.0))
        for tw in [k / 100 for k in range(-20, 150)]:  # sin sobrepasos ni escalas raras
            self.assertTrue(0.97 <= tide.word(tw, 0.5)[1] <= tide.LIVE_SCALE + 1e-9)
        dy, s, a, g, ref = tide.word(5, 0.4)  # cantada: en reposo y "mojada" (reflejo 35 %)
        self.assertEqual((round(dy, 6), s, g), (0.0, 1.0, 0.0))
        self.assertAlmostEqual(a, tide.SUNG)
        self.assertAlmostEqual(ref, tide.REF_SUNG)
        self.assertGreaterEqual(color.contrast(color.mix(tide.NIGHT, (255, 255, 255), tide.PENDING), tide.NIGHT), 3)

    def test_entrada_y_salida(self):
        self.assertEqual(tide.enter(0, 0, 5)[1], 0.0)
        self.assertEqual(tide.enter(2, 4, 5), (0.0, 1.0))
        self.assertLess(tide.enter(0.05, 0, 5)[0], 0)  # baja desde arriba hasta el agua
        for n in (2, 4, 6, 9):
            self.assertGreater(tide.enter(tide.SPAN + tide.LINE_IN, n - 1, n)[1], 0.999)
        delays = []
        for i in range(6):
            t = 0.0
            while tide.enter(t, i, 6)[1] <= 0:
                t += 0.001
            delays.append(t)
        gaps = [b - a for a, b in zip(delays, delays[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # ola, no metrónomo
        self.assertTrue(0.05 <= sum(gaps) / len(gaps) <= 0.09)
        self.assertEqual(tide.leave(1.0), 0.0)
        self.assertAlmostEqual(tide.leave(0.0), tide.SINK_EM)  # se hunde 0,2 em

    def test_cruce(self):
        times = [0.0, 2.0, 3.0, 3.4, 20.0]  # normal, rápida, rap y tras un instrumental largo
        ends = [1.5, 2.95, 3.35, 5.0, 22.0]
        pos = -0.5
        while pos < 26:
            old, new, a_old, a_new, _ = tide.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)  # nunca dos líneas legibles
            if 0 <= pos < 5.2 and new >= 0:  # ni un fotograma sin letra mientras se canta
                self.assertGreater(max(a_old, a_new), 0.05, pos)
            pos += 0.01
        self.assertEqual(tide.lines_at(times, ends, 1.8)[:2], (0, 1))
        self.assertLess(tide.lines_at(times, ends, 26)[3], 0.01)  # la última se funde
        self.assertEqual(tide.lines_at(times, ends, -1)[1], -1)

    def test_anillos(self):
        self.assertEqual(len(tide.rings(0.0)), 1)  # nace al activarse
        self.assertEqual(len(tide.rings(0.5)), 2)
        self.assertEqual(tide.rings(3), [])
        self.assertIsNone(tide.beat_ring(-0.1))
        self.assertIsNone(tide.beat_ring(tide.BEAT_RING))
        self.assertLess(tide.beat_ring(0.1)[0], tide.beat_ring(0.5)[0])

    def test_ola_hokusai(self):
        self.assertTrue(1.2 <= tide.DROP_LEN <= 1.8)
        self.assertEqual(tide.drop(-0.1), (0.0, None, 0.0, 0.0))
        self.assertEqual(tide.drop(tide.DROP_LEN), (0.0, None, 0.0, 0.0))
        self.assertAlmostEqual(tide.drop(0.12)[0], 1.0)  # recogida: el agua se retira
        self.assertIsNone(tide.drop(0.05)[1])
        r, x, hgt, _ = tide.drop(0.30)  # en la foto de los 0,3 s la cresta ya está en pantalla
        self.assertTrue(0.05 < x < 0.6)
        self.assertGreater(hgt, 0.7)
        xs = [tide.drop(0.12 + k / 100)[1] for k in range(100)]
        self.assertEqual(xs, sorted(xs))  # de izquierda a derecha
        self.assertGreater(tide.drop(1.1)[1], 1.2)  # sale por la derecha
        self.assertGreater(max(abs(tide.drop(0.4 + k / 100)[3]) for k in range(60)), 0.5)  # el reflejo ondula
        self.assertLess(abs(tide.drop(1.59)[3]), 0.01)
        self.assertLess(tide.drop(0.5, 0.5)[2], tide.drop(0.5)[2])  # segundo drop, a media fuerza
        for j in range(tide.SPRAY):
            for k in range(160):
                s = tide.spray(j, k / 100)
                if s:
                    self.assertLessEqual(s[1], 0.045)  # la espuma no sube hasta la letra

    def test_escena(self):
        self.assertEqual(tide.advance(1.0, 0.0, 2), 1.0)  # pausa
        self.assertEqual(tide.advance(1.0, 0.5, 2), 1.0)  # salto
        self.assertGreater(tide.advance(1.0, 0.02, 2), 1.0)
        self.assertGreater(tide.speed(0.5, 1, 0), tide.speed(0.5, 0, 0))
        self.assertLess(tide.speed(0.5, 0, 1), tide.speed(0.5, 0, 0))
        self.assertAlmostEqual(tide.swell(1, 0) / tide.swell(0, 0), 2.0)  # el oleaje se dobla en el estribillo
        self.assertLess(tide.swell(0, 1), 0.2)  # el final deja el agua lisa
        for k in range(6):
            self.assertLessEqual(tide.mote(k, 12.3, 1.0)[3], 0.35)
        self.assertIsNone(tide.meteor(0, 5.0, 0.0))
        self.assertTrue(any(tide.meteor(k, t / 10, 1.0) for k in range(3) for t in range(100)))
        for i in range(tide.SPARKS):
            x, d, a, ln = tide.sparkle(i, 7.7)
            self.assertTrue(0 <= d <= 1 and 0 < a <= 1)
        self.assertEqual(tide.split([100, 100], 10, 500), [[0, 1]])
        rows = tide.split([200, 80, 150, 60, 90], 20, 400)
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[1]), 2)  # sin palabra huérfana


class TestTidePaint(unittest.TestCase):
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
        from brillomusical import tide_view
        from tests.test_tildes import ink_rows
        for kind in ("live", "plain"):
            first, last, h = ink_rows(tide_view.word_pm({}, "ÁÉÍÓÚÑ", 100, kind, (111, 195, 223), 1.0))
            self.assertGreater(first, 0, kind)
            self.assertLess(last, h - 1, kind)

    def test_pinta_pausa_y_tiempos(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import tide_view
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win._apply_style("tide")
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 1.1):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("tide", win.views)
            win.beat_t = win.drop_t = -100.0  # pausa: sin golpes ni drop, mismo pos y otro now → mismo dibujo
            win.set_snapshot(snap(1.3))
            for _ in range(12):
                win.render(pm)
            shots = []
            for now in (5000.0, 5003.7):  # el estilo solo (el grano de la ventana se mueve con el reloj)
                img = QPixmap(1280, 720)
                q = QPainter(img)
                tide_view.paint(win, q, now, 1280, 720)
                q.end()
                shots.append(img.toImage())
            self.assertEqual(shots[0], shots[1], setting)
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas de 10 (con golpe en cada fotograma)
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            win.set_drop()  # barrido real cruzando un cambio de línea, con la ola: 1.ª < 25 ms, 2.ª < 14 ms
            for rnd in range(2):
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
        win._apply_style("tide")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["tide"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 8)
        self.assertLessEqual(len(st["pms"]), 122)
        win.close()


if __name__ == "__main__":
    unittest.main()

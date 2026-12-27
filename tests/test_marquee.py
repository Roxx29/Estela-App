"""Marquesina: tonos, palabra (anticipación, encendido, crecer sin comerse el hueco), cruce, momento firma,
marco, muestreo, tildes y pintura (Alta y Ligera, pausa, tiempos y cachés acotadas)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, marquee


class TestMarquee(unittest.TestCase):
    def test_tonos(self):
        self.assertEqual(marquee.tones((128, 128, 128))[0], marquee.RESERVE)  # gris: bombilla cálida propia
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (200, 190, 40)):
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in marquee.tones(rgb)[0]))
            self.assertTrue(l >= 0.52 and s >= 0.6, rgb)
        h = colorsys.rgb_to_hls(*(c / 255 for c in marquee.tones((200, 190, 40))[0]))[0] * 360
        self.assertLess(h, 45)  # el amarillo gira hacia naranja: sin oliva al oscurecer

    def test_palabra(self):
        self.assertEqual(marquee.ignite(-1, 0.4), (0.0, 0.0, False))
        sw = marquee.sweep_time(4, 0.4)
        self.assertAlmostEqual(sw, 4 * marquee.LETTER)  # letra a letra, 25 ms cada una
        self.assertAlmostEqual(marquee.ignite(sw / 2, 0.4, 4)[0], 0.5)
        self.assertEqual(marquee.ignite(0.3, 0.4), (1.0, 1.0, False))
        self.assertEqual(marquee.ignite(5, 0.4), (1.0, 0.0, True))
        self.assertFalse(marquee.ignite(0.03, 0.05)[2])  # palabra cortísima: termina de encenderse
        self.assertLessEqual(marquee.sweep_time(30, 2.0), 0.18)
        self.assertGreater(marquee.warm(-0.06), 0)  # anticipación: distinto del reposo
        self.assertNotEqual(marquee.pop(-0.06, 0.4), 1.0)
        self.assertEqual(marquee.pop(-1, 0.4), 1.0)
        peak = max(marquee.pop(k / 100, 0.6) for k in range(60))
        self.assertTrue(1.04 <= peak <= 1.06)  # sobrepaso leve
        self.assertAlmostEqual(marquee.pop(0.45, 0.6), marquee.POP, places=3)  # asentado antes de 0,45 s
        self.assertAlmostEqual(marquee.pop(2.0, 0.6), 1.0)

    def test_entrada_escalonada(self):
        starts = [next(k / 1000 for k in range(1000) if marquee.entry(k / 1000, i, 6) > 0.05) for i in range(6)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan: ola, no metrónomo
        self.assertLessEqual(starts[-1], 0.30)

    def test_cruce(self):
        times = [0.0, 2.0, 3.0, 3.4, 20.0]  # normal, rápida, rap y tras un instrumental largo
        ends = [1.5, 2.95, 3.35, 5.0, 22.0]
        pos = -0.5
        while pos < 26:
            old, new, a_old, a_new, _ = marquee.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            if 0 <= pos < 5.2 and new >= 0:
                self.assertGreater(max(a_old, a_new), 0.05, pos)
            pos += 0.01
        self.assertLess(marquee.lines_at(times, ends, 26)[3], 0.01)  # la última se funde
        for t in times[1:]:  # la ola de entrada empieza antes de la primera palabra
            self.assertLessEqual(marquee.lines_at(times, ends, t + 0.01)[4], t - 0.15)

    def test_momento_firma(self):
        self.assertEqual(marquee.chase(0, 0.0, 0.05), 0.0)  # recogida: marco apagado
        self.assertEqual(marquee.allon(0.05), 0.0)
        self.assertAlmostEqual(marquee.allon(marquee.IMPACT), 1.0, places=2)  # impacto: todo encendido
        self.assertTrue(all(marquee.chase(i, 0, marquee.IMPACT) > 0.99 for i in range(20)))
        self.assertEqual(marquee.allon(marquee.DROP), 0.0)
        vals = [marquee.allon(marquee.IMPACT + k / 100) for k in range(120)]
        self.assertTrue(all(b <= a + 1e-9 for a, b in zip(vals, vals[1:])))  # cola sin parpadeos
        self.assertAlmostEqual(marquee.rate(0.5, -1), marquee.rate(0.5, 5))
        self.assertGreater(marquee.rate(0.5, marquee.IMPACT), 39)  # acelera hasta 40 pasos/s
        self.assertGreater(marquee.rate(1.0, -1), marquee.rate(0.0, -1))  # más fuerza, más rápido
        self.assertEqual(marquee.curtain_gap(0, -1), 0)
        self.assertAlmostEqual(marquee.curtain_gap(0, (marquee.IMPACT + marquee.DROP) / 2), 0.03)

    def test_marco(self):
        self.assertEqual(marquee.chase(0, 0.0), 1.0)
        self.assertEqual(marquee.chase(1, 1.5), 1.0)  # la luz avanza un paso
        self.assertNotEqual([marquee.counter(i, 0) for i in range(5)], [marquee.chase(i, 0) for i in range(5)])
        self.assertFalse(any(marquee.burnt(i, 0.0) for i in range(100)))
        self.assertTrue(50 < sum(marquee.burnt(i, 1.0) for i in range(100)) < 90)
        self.assertEqual(marquee.wave(0.5, -1), 0.0)
        self.assertGreater(marquee.wave(0.0, 0.0), 0.9)
        pts = marquee.frame_points(0, 0, 100, 50, 10)
        self.assertEqual(len(pts) % 2, 0)
        self.assertTrue(all(0 <= d <= 1 for _, _, d in pts))

    def test_muestreo(self):
        mask = bytes(255 if x < 10 else 0 for _ in range(20) for x in range(20))
        pts = marquee.sample(mask, 20, 20, 20, 4, 16)
        self.assertEqual(len(pts), 2 * 5)
        self.assertTrue(all(x < 10 for x, _ in pts))


class TestMarqueePaint(unittest.TestCase):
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

    def test_tildes_y_pendiente_legible(self):
        from brillomusical import marquee_view
        from tests.test_tildes import ink_rows
        for pm in marquee_view.word_pm({}, "ÁÉÍÓÚÑ", 100, marquee_view.WARM, (200, 40, 60), False, 1.0):
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0)
            self.assertLess(last, h - 1)
        body = color.mix(marquee_view.NIGHT, marquee_view.WARM, 0.45)  # relleno de la pendiente
        self.assertGreaterEqual(color.contrast(body, marquee_view.NIGHT), 3)

    def test_el_hueco_entre_palabras_no_se_pierde(self):
        from brillomusical import marquee_view
        from tests.test_constellation import MODEL
        win = self._win("high")
        win.set_lyrics("", MODEL)
        win._apply_style("marquee")
        st = {}
        L = marquee_view._line(win, st, 0, 1280, 720, (200, 40, 60), (40, 200, 200), False, 1.0)
        padx = marquee_view._pads(L["px"])[0]
        boxes = [b for b in L["boxes"] if b is not None]
        for a, b in zip(boxes, boxes[1:]):
            if abs(a.center().y() - b.center().y()) > 1:
                continue
            ga = (marquee.POP - 1) / 2 * a.width()  # cuánto crece cada una por su lado
            gb = (marquee.POP - 1) / 2 * b.width()
            gap = (b.left() + padx) - (a.right() - padx)  # entre la tinta de una y de otra
            self.assertGreater(gap - ga - gb, 0.25 * L["px"])  # con las dos crecidas sigue habiendo espacio
        win.close()

    def test_pinta_pausa_y_tiempos(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win._apply_style("marquee")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 1.1):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("marquee", win.views)
            win.beat_t = win.drop_t = -100.0  # pausa: sin golpes ni drop, mismo pos → mismo dibujo
            win.set_snapshot(snap(1.3))
            for _ in range(12):
                win.render(pm)
            img = pm.toImage()
            win.render(pm)
            self.assertEqual(img, pm.toImage(), setting)
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas de 10 (con golpe en cada fotograma)
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            print(f"\nmarquee {setting}: {best:.2f} ms")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            for rnd in range(2):  # barrido real cruzando un cambio de línea: 1.ª pasada < 25 ms, 2.ª < 14 ms
                worst, pos = 0.0, 2.7
                while pos < 3.7:
                    win.set_snapshot(dict(snap(pos), playing=True, stamp=time.time()))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst = max(worst, (time.perf_counter() - t0) * 1000)
                    pos += 0.016
                print(f"marquee {setting} barrido {rnd}: {worst:.2f} ms")
                self.assertLess(worst, (25 if rnd == 0 else 14) * FACTOR_CI, (setting, rnd))
            win.close()

    def test_cancion_larga(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("marquee")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["marquee"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 5)
        self.assertLessEqual(len(st["pms"]), 48)
        win.close()


if __name__ == "__main__":
    unittest.main()

"""Tinta: palabra (anticipación, escritura, prensa), entrada en ola, filas sin huérfanas, cruce, drop, golpe,
colores sobre el papel y pintura (tildes, pausa, caché acotada y tiempos en Alta y Ligera)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, ink


class TestInk(unittest.TestCase):
    def test_anticipacion(self):
        rest = (ink.word_alpha(-1, 0.4), ink.press(-1, 0.4), ink.splash(-1))
        pre = (ink.word_alpha(-0.06, 0.4), ink.press(-0.06, 0.4), ink.splash(-0.06))
        self.assertGreater(pre[0], rest[0])  # la guía se oscurece
        self.assertLess(pre[1], 1.0)  # encoge antes de crecer
        self.assertGreater(pre[2][0], 0.0)  # la gota se forma
        self.assertEqual(rest[2], (0.0, 0.0))
        self.assertEqual(ink.anticip(-0.2), 0.0)
        self.assertEqual(ink.anticip(0.0), 0.0)

    def test_escritura_y_activacion(self):
        self.assertEqual(ink.write(0.0, 5, 0.4), 0.0)
        self.assertLessEqual(ink.write_span(40, 2.0), 0.18)  # 30 ms por letra, tope 0,18 s
        self.assertLessEqual(ink.write_span(10, 0.2), 0.1)  # y como mucho media palabra
        self.assertAlmostEqual(ink.write(0.18, 40, 2.0), 1.0)
        vals = [ink.write(i / 100, 6, 0.4) for i in range(30)]
        self.assertEqual(vals, sorted(vals))
        self.assertEqual(ink.write(5, 3, 0.0), 1.0)  # duración 0: sin fallo
        # prensa: pasada ≤ 4 % sobre 1,02 y asentada antes de 0,45 s
        peak = max(ink.press(i / 200, 2.0) for i in range(100))
        self.assertLessEqual(peak, 1.02 * 1.04 + 1e-9)
        self.assertAlmostEqual(ink.press(0.45, 2.0), 1.02, places=3)
        self.assertAlmostEqual(ink.press(3.0, 1.0), 1.0)

    def test_niveles(self):
        pend, cur, wet, sung = ink.word_alpha(-1, 1), ink.word_alpha(0.01, 1), ink.word_alpha(0.8, 1), ink.word_alpha(3, 1)
        self.assertEqual((pend, cur), (ink.GHOST, 1.0))
        self.assertAlmostEqual(wet, ink.WET)
        self.assertAlmostEqual(sung, ink.SUNG)
        # pendientes ≥ 3:1 sobre el papel; la que suena, ≥ 7:1
        self.assertGreaterEqual(color.contrast(color.mix(ink.PAPER, ink.INK, ink.GHOST), ink.PAPER), 3.0)
        self.assertGreaterEqual(color.contrast(color.mix(ink.PAPER, ink.INK, ink.WET), ink.PAPER), 7.0)

    def test_entrada_en_ola(self):
        n = 6
        starts = []
        for i in range(n):
            t = next(k / 1000 for k in range(1000) if ink.enter(k / 1000, i, n) > 0)
            starts.append(t)
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan
        self.assertTrue(all(0.02 <= g <= 0.09 for g in gaps[:2]), gaps)
        self.assertAlmostEqual(ink.enter(0.32, n - 1, n), 1.0)  # la línea entera en ≤ 0,32 s
        self.assertAlmostEqual(ink.enter(0.2, n - 1, n, short=True), 1.0)

    def test_filas_sin_huerfanas(self):
        self.assertEqual(ink.split([100, 100], 10, 500), [[0, 1]])
        rows = ink.split([200, 150, 120, 90, 160], 20, 500)
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[1]), 2)
        self.assertIsNone(ink.split([900], 10, 500))
        self.assertIsNone(ink.split([400, 400, 400], 10, 500))  # no cabe en 2 filas

    def test_cruce(self):
        times = [0.0, 2.0, 3.8, 6.0, 8.0, 12.0]
        ends = [1.55, 3.55, 4.95, 7.95, 9.75, 13.75]
        last = None
        for k in range(-200, 1700):
            pos = k / 100
            o, ao, n, an, show = ink.cross(times, ends, pos)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)  # nunca dos líneas legibles a la vez
            if 0.0 <= pos <= 13.75:
                self.assertGreater(max(ao, an), 0.05, pos)  # ni un hueco sin letra
            if last is not None and n != last:
                self.assertLessEqual(n - last, 1)
            last = n
        self.assertEqual(ink.cross([], [], 3.0)[2], -1)
        self.assertEqual(ink.cross(times, ends, -5)[2], -1)
        self.assertEqual(ink.cross(times, ends, 18.0)[3], 0.0)  # la última se funde
        self.assertAlmostEqual(ink.exit_drift(1.0), 0.0)

    def test_drop(self):
        self.assertIsNone(ink.blot(0.05))
        self.assertIsNotNone(ink.drop_fall(0.05))
        self.assertIsNone(ink.drop_fall(0.2))
        s, a = ink.blot(0.13)
        self.assertLess(s, 0.7)
        s, a = ink.blot(0.40)
        self.assertGreater(s, 0.99)
        self.assertAlmostEqual(a, 0.55)
        self.assertAlmostEqual(ink.blot(1.6)[1], 0.12)  # cola: de 0,55 a 0,12 en 1,2 s
        self.assertIsNone(ink.blot(ink.BLOT_END))
        self.assertEqual(len(ink.splatter(0.3)), 12)
        self.assertEqual(ink.splatter(0.05), [])
        self.assertGreater(ink.gather(0.06), 0.9)
        self.assertEqual(ink.gather(1.0), 0.0)
        self.assertAlmostEqual(ink.stamp(ink.restamp(ink.IMPACT))[0], 1.15)
        self.assertAlmostEqual(ink.stamp(0.3)[0], 1.0)
        self.assertEqual(ink.restamp(2.0), -1.0)

    def test_golpe(self):
        self.assertEqual(ink.spray(-0.1, 3), [])
        self.assertEqual(ink.spray(0.6, 3), [])
        for salt in range(20):
            self.assertTrue(2 <= len(ink.spray(0.1, salt)) <= 4)
        self.assertEqual(ink.spray(0.1, 7), ink.spray(0.1, 7))

    def test_escena(self):
        a, b = ink.motes(3.0, 5), ink.motes(3.0, 5)
        self.assertEqual(a, b)
        self.assertNotEqual(ink.motes(3.0, 5), ink.motes(4.0, 5))
        verse, chorus, outro = ink.scene_light(0.4, 0), ink.scene_light(0.75, 0), ink.scene_light(0.4, 1)
        self.assertTrue(outro < verse < chorus)

    def test_colores(self):
        covers = ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40), (120, 170, 40), (240, 220, 60),
                  (128, 128, 128), (0, 0, 0), (255, 255, 255))
        for rgb in covers:
            acc = ink.accent(rgb)
            self.assertGreaterEqual(color.contrast(acc, ink.PAPER), 4.5, rgb)
            sung = color.mix(ink.PAPER, acc, ink.SUNG)  # la voz 2 ya seca, ≥ 3:1
            self.assertGreaterEqual(color.contrast(sung, ink.PAPER), 3.0, rgb)
            hls = colorsys.rgb_to_hls(*(c / 255 for c in ink.tone(rgb)))
            self.assertGreaterEqual(hls[1], 0.40, rgb)  # acento de la escena: vivo, nunca apagado
            self.assertGreaterEqual(color.contrast(ink.PAPER, ink.seal_rgb(rgb)), 3.0, rgb)  # letra del sello
        self.assertEqual(ink.tone((128, 128, 128)), ink.VERMILION)
        h = colorsys.rgb_to_hls(*(c / 255 for c in ink.tone((120, 170, 40))))[0] * 360
        self.assertGreater(h, 95)  # verde-amarillo gira hacia esmeralda, no oliva
        h = colorsys.rgb_to_hls(*(c / 255 for c in ink.tone((240, 220, 60))))[0] * 360
        self.assertLess(h, 45)  # amarillo gira hacia ocre
        self.assertEqual(ink.voice_ink("v1", (230, 60, 60)), ink.INK)
        self.assertEqual(ink.seal_char("  dúo"), "D")
        self.assertEqual(ink.seal_char("¡!"), "♪")
        self.assertEqual(ink.seal_char(None), "♪")
        self.assertGreaterEqual(ink.pad(10), 6)


class TestInkPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self, setting, model, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", model)
        win._apply_style("ink")
        return win

    def test_tildes(self):
        from brillomusical import ink_view
        st = {}
        pm = ink_view._word(st, "ÁÉÍÓÚÑ", 0.16 * 720, ink.INK, 1.0, force=True)[0]
        img = pm.toImage()
        self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))

    def test_cache_acotada_en_cancion_larga(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import ink_view
        from tests.test_constellation import snap
        win = self._win("high", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False)
                                            for j in range(4)]} for i in range(40)], (640, 360))
        pm = QPixmap(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        self.assertLessEqual(len(win.views["ink"]["words"]), ink_view.WORDS)
        self.assertLessEqual(len(win.views["ink"]["lines"]), 8)
        win.close()

    def test_pinta_pausa_y_tiempos(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        long = "supercalifragilisticoespialidoso" * 3
        model = MODEL + [{"t": 20.0, "end": 22.0, "agent": "v2", "words": [(20.0, 21.0, long, False),
                                                                             (21.0, 22.0, "ÁNGEL", True)]}]
        pm = QPixmap(1280, 720)
        for setting, goal in (("high", 8), ("light", 4)):
            win = self._win(setting, model)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            for _ in range(12):  # capas de la escena, una por fotograma
                win.render(pm)
            win.set_snapshot(dict(snap(1.3), playing=False))
            time.sleep(1.5)  # la ventana termina sus fundidos de entrada (por reloj)
            draw, win.finish.draw = win.finish.draw, lambda *a, **k: None  # el grano común va por reloj (12 fps)
            win.render(pm)
            a = pm.toImage()
            time.sleep(0.02)
            win.render(pm)
            self.assertEqual(a, pm.toImage())  # en pausa (sin golpes ni drop) la imagen no cambia
            win.finish.draw = draw
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 20.5, 21.5, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.set_snapshot(snap(1.05))  # con dos líneas a la vista, el drop y un golpe en cada fotograma
            win.set_drop()
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas: la contención con otros procesos solo suma
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            print(f"\nink {setting}: {best:.2f} ms (objetivo {goal})")
            self.assertLess(best, 14 * FACTOR_CI)
            win.close()

    def test_barrido_cambio_de_linea(self):
        """Cada 16 ms cruzando cambios de línea (y un drop): sin tirones la 1.ª vez ni la 2.ª."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        for setting in ("high", "light"):
            win = self._win(setting, MODEL)
            pm = QPixmap(1280, 720)
            win.set_snapshot(snap(0.0))
            for _ in range(12):
                win.render(pm)
            worst = []
            for rep in range(2):
                mx = 0.0
                for k in range(int(2.6 / 0.016)):
                    pos = 0.6 + k * 0.016
                    if rep == 0 and k == 40:
                        win.set_drop()
                    win.set_snapshot(dict(snap(pos), playing=True, stamp=time.time()))
                    t0 = time.perf_counter()
                    win.render(pm)
                    mx = max(mx, (time.perf_counter() - t0) * 1000)
                worst.append(mx)
            print(f"\nink barrido {setting}: 1.ª {worst[0]:.1f} ms, 2.ª {worst[1]:.1f} ms")
            self.assertLess(worst[0], 25 * FACTOR_CI)
            self.assertLess(worst[1], 14 * FACTOR_CI)
            win.close()


if __name__ == "__main__":
    unittest.main()

"""Cine negro: tono, cruce e iris, palabra, persianas, grano, drop (barrido), marcas de bobina y pintura."""
import colorsys
import os
import time
import unittest

from brillomusical import noir


class TestNoir(unittest.TestCase):
    def test_tono(self):
        """Acento L 0,52-0,68 y S ≥ 0,6 con carátula oscura, clara, saturada, verde y gris; gris = rojo Sin City."""
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (128, 128, 128), (0, 0, 0),
                    (255, 255, 255), (200, 200, 40)):
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in noir.tint(rgb)))
            self.assertTrue(0.52 <= l <= 0.68 and s >= 0.59, rgb)
            self.assertFalse(50 <= h * 360 < 95, rgb)  # ni oliva ni caqui (amarillo → naranja, lima → esmeralda)
        self.assertEqual(noir.tint((128, 128, 128)), noir.tint((0, 0, 0)))
        r, g, b = noir.tint((128, 128, 128))
        self.assertTrue(r > 2 * g and r > 2 * b)

    def test_cruce_nunca_dos_lineas(self):
        """Barrido de 10 ms: nunca dos líneas > 0,4 ni un fotograma sin letra; el iris no se cierra en el cambio."""
        times, ends = [0.0, 2.0, 3.8, 6.0], [1.9, 3.6, 5.4, 7.8]
        for k in range(int(7.5 / 0.01)):
            pos = k * 0.01
            old, new, a_old, a_new, _ = noir.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            self.assertGreater(max(a_old, a_new), 0.15, pos)
            self.assertGreaterEqual(noir.aperture(a_old, a_new), noir.IRIS_MIN)
        self.assertEqual(noir.aperture(0.0, 1.0), 1.0)
        self.assertEqual(noir.aperture(0.0, 0.0, last=True), 0.0)  # fin: el iris se cierra del todo

    def test_palabra(self):
        """Anticipación distinta del reposo, activación ≤ 0,25 s, entrada en ola ≤ 0,5 s y sin pasarse."""
        self.assertNotEqual(noir.live(-0.06), noir.live(-1.0))
        self.assertLess(noir.live(-0.06)[0], 1.0)  # encoge antes de crecer
        self.assertAlmostEqual(noir.live(0.25)[0], noir.LIVE_SCALE, places=2)
        self.assertEqual(noir.live(0.1)[1], 1.0)  # el rojo, en 0,1 s
        delays = [noir.word_in(0.0, i, 6)[0] for i in range(6)]
        self.assertEqual(delays[0], 0.0)
        self.assertEqual([noir.word_in(0.5, i, 6)[0] for i in range(6)], [1.0] * 6)
        self.assertLess(noir.word_in(0.1, 5, 6)[0], noir.word_in(0.1, 0, 6)[0])  # ola, no a la vez
        self.assertGreater(noir.word_in(0.0, 0, 3)[1], 0)  # sube desde abajo

    def test_pausa_quieta(self):
        self.assertEqual(noir.blinds(3.0, 9.0, False), noir.blinds(3.0, 12.0, False))
        self.assertAlmostEqual(noir.blinds(3.0, 0.0, False) - noir.blinds(3.0, 9.0, False), noir.BEAT_SHIFT)
        self.assertEqual(noir.blinds(3.0, 0.05, True), 0.0)
        self.assertEqual(noir.grain(2.0), noir.grain(2.0))
        self.assertEqual(len({noir.grain(k / 30) for k in range(60)}), noir.GRAIN_N)

    def test_drop_barrido_sin_fogonazo(self):
        """Recogida (−20 %), barrido de 1,5 lamas con luz al 140 % (0,7), solo de la palabra, vuelta sin salto y
        un único destello de ≤ 0,1 s y ≤ 0,18."""
        self.assertEqual(noir.drop(-1), (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(noir.drop(noir.DROP_LEN), (0.0, 0.0, 0.0, 0.0))
        self.assertTrue(1.2 <= noir.DROP_LEN <= 1.8)
        dark, sweep, lit, solo = noir.drop(0.12)
        self.assertAlmostEqual(dark, 0.2)
        self.assertEqual(sweep, 0.0)
        self.assertAlmostEqual(noir.drop(0.4)[1], noir.SWEEP)
        self.assertAlmostEqual(noir.drop(noir.DROP_LEN - 1e-6)[1], noir.SWEEP_END, places=3)
        self.assertEqual(noir.SWEEP_END % 2, 0)  # la tesela tiene 2 lamas: al acabar no salta
        self.assertGreater(noir.drop(0.8)[3], 0.99)  # la cola deja sola la palabra
        self.assertLess(noir.drop(1.59)[3], 0.05)  # y vuelve
        prev = 0.0
        for k in range(161):
            dark, sweep, lit, solo = noir.drop(k / 100)
            self.assertLessEqual(dark, 0.2 + 1e-9)
            self.assertLessEqual(lit, noir.LIT + 1e-9)
            self.assertLess(lit - prev, 0.1)  # sube en rampa (≥ 0,28 s), no de golpe
            prev = lit
        self.assertEqual(noir.drop(0.4, 0.5)[2], 0.5 * noir.drop(0.4)[2])
        self.assertAlmostEqual(max(noir.drop(k / 100)[2] for k in range(161)) / noir.REST, 1.4, places=1)
        lit = [noir.flash(k / 1000) for k in range(2000)]
        self.assertLessEqual(max(lit), 0.18)
        self.assertLessEqual(sum(1 for v in lit if v > 0) / 1000, 0.1)
        self.assertLessEqual(max(noir.bolt(k / 100) for k in range(20)), 0.5)

    def test_estados_y_marcas(self):
        self.assertEqual(noir.state(1.0, 2.0, 3.0)[0], "wait")
        self.assertEqual(noir.state(2.1, 2.0, 3.0)[0], "live")
        self.assertEqual(noir.state(4.0, 2.0, 3.0), ("sung", 1.0, 0.0))
        self.assertEqual(noir.opacity("sung", False), noir.SUNG)
        words = [(i * 0.2, i) for i in range(20)]
        kept = noir.cues(words)
        self.assertTrue(all(b[0] - a[0] >= 0.34 for a, b in zip(kept, kept[1:])))
        self.assertEqual(noir.film(5, None, False), 10.0)
        self.assertEqual(noir.film(5, 0.0, False), 8.0)
        self.assertEqual(noir.film(5, 1.0, False), 10.0)


class TestNoirEscena(unittest.TestCase):
    def test_escena_evoluciona(self):
        self.assertEqual(noir.fan_angle(1.0), noir.fan_angle(1.0 + noir.FAN_PERIOD))  # en pausa quieto, vuelta exacta
        self.assertEqual(noir.neon(3.3, 2, 1.0), 1.0)  # estribillo: neón fijo
        self.assertTrue(any(noir.neon(k / 6, 0, 0.0) < 0.5 for k in range(120)))  # estrofa: parpadea
        verse, chorus, outro = noir.scene_alpha(0.3, 0, 0), noir.scene_alpha(0.8, 1, 0), noir.scene_alpha(0.2, 0, 1)
        self.assertGreater(chorus[0], verse[0])  # persianas más marcadas
        self.assertGreater(chorus[1], verse[1])  # más humo
        self.assertEqual(verse[4], 0.0)
        self.assertGreater(outro[4], 0.5)  # el final quema la película
        self.assertEqual(noir.slat_angle(0), noir.SLAT_DEG)
        self.assertEqual(noir.slat_angle(1), noir.SLAT_CHORUS_DEG)


class TestNoirPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, pausa y cachés acotadas."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def test_tildes(self):
        from brillomusical import noir_view
        from tests.test_tildes import ink_rows
        for px in (40, 100):
            pm = noir_view.word_pixmap("ÁÉÍÓÚÑ", px, (255, 255, 255))[0]
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0)
            self.assertLess(last, h - 1)

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("noir")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 0.95, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("noir", win.views)
            time.sleep(1.9)  # que pasen el golpe y el drop (arc.read lo apaga en 1,88 s)
            win.set_snapshot(dict(snap(1.6), playing=False))
            win.render(pm)
            a = pm.toImage()
            win.render(pm)
            self.assertEqual(a, pm.toImage())  # en pausa no cambia
            best = 1e9
            for _ in range(5):  # mínimo de 5 tandas de 10 fotogramas, golpe en cada uno
                t0 = time.perf_counter()
                for k in range(10):
                    win.beat()
                    win.set_snapshot(snap(1.6 + 0.016 * k))
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            win.set_drop()
            sweep = []
            for rnd in (0, 1):  # barrido cruzando cambios de línea (2.ª pasada: todo horneado)
                mx = 0.0
                for k in range(200):
                    win.set_snapshot(dict(snap(0.4 + 0.016 * k), playing=bool(rnd)))
                    t0 = time.perf_counter()
                    win.render(pm)
                    mx = max(mx, time.perf_counter() - t0)
                sweep.append(mx * 1000)
            print(f"\nnoir {setting}: tanda {best:.2f} ms, barrido {sweep[0]:.1f} / {sweep[1]:.1f} ms")
            self.assertLess(best, 14 * FACTOR_CI)
            self.assertLess(sweep[0], 25 * FACTOR_CI)
            self.assertLess(sweep[1], 14 * FACTOR_CI)
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("noir")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["noir"]
        self.assertLessEqual(len(st["lines"]), 4)
        self.assertLessEqual(len(st["words"]), 90)
        self.assertLessEqual(len(st["grain"]), noir.GRAIN_N)
        win.close()


if __name__ == "__main__":
    unittest.main()

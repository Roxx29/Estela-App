"""Fuegos: tonos, chispas, cohete, palabra (anticipación y bengala), palmera, cruce, tildes, pausa y tiempos."""
import colorsys
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from brillomusical import arc, color, fireworks as fw  # noqa: E402


class TestFireworks(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (70, 160, 60), (236, 228, 214)):
            c = fw.tones(rgb)
            self.assertEqual(len(c), 4)
            self.assertEqual(c[2], fw.GOLD)  # el oro siempre presente
            self.assertTrue(all(max(x) > 180 for x in c), rgb)
            for x in c:  # nada de oliva: ningún tono en verde-amarillo apagado
                h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in x))
                self.assertTrue(l >= 0.52 and s >= 0.6, (rgb, x))
                self.assertGreater(color.contrast(color.mix(x, (255, 255, 255), 0.30), (5, 6, 18)), 4.5)  # tinta
        self.assertEqual(fw.tones((128, 128, 128))[0], fw.tones((0, 0, 0))[0])  # reserva propia: oro
        h = colorsys.rgb_to_hls(*(v / 255 for v in fw.tones((70, 160, 60))[0]))[0] * 360
        self.assertTrue(130 <= h <= 150, h)  # verde → esmeralda

    def test_chispas(self):
        self.assertEqual(fw.spray(3, 40), fw.spray(3, 40))  # determinista
        self.assertEqual(len(fw.spray(3, 40)), 40)
        self.assertEqual(fw.spark(1, 0, 0), (0.0, 0.0))
        x, y = fw.spark(1, 0, 1.2)
        self.assertTrue(0.9 < x < 1.0 and y > 0.3)  # se abre y cae
        self.assertEqual((fw.fade(-0.1), fw.fade(fw.LIFE), fw.fade(0.1)), (0.0, 0.0, 1.0))

    def test_cohete_estalla_al_empezar(self):
        self.assertIsNone(fw.rocket(-fw.RISE - 0.01))
        self.assertIsNone(fw.rocket(0))
        self.assertLess(fw.rocket(-0.5), fw.rocket(-0.1))
        self.assertGreater(fw.rocket(-0.001), 0.99)

    def test_palabra(self):
        self.assertEqual(fw.word(-1, 0.4), (fw.GHOST, 0.0, 1.0))
        a, _, s = fw.word(-0.06, 0.4)  # anticipación: se aviva y encoge antes de encenderse
        self.assertTrue(a > fw.GHOST and s < 1.0)
        self.assertEqual(fw.word(0, 0.4)[:2], (1.0, 1.0))
        peak = max(fw.word(k / 100, 0.4)[2] for k in range(40))
        self.assertTrue(1.021 <= peak <= 1.05, peak)  # pasada leve (no es un estilo juguetón), asentada antes de 0,45 s
        self.assertAlmostEqual(fw.word(0.3, 0.4)[2], 1.02, places=3)
        a, heat, scale = fw.word(5, 0.4)
        self.assertAlmostEqual(a, fw.SUNG)
        self.assertEqual((heat, scale), (0.0, 1.0))
        self.assertEqual(fw.sweep(0), 0.0)  # bengala de izquierda a derecha en 0,15 s
        self.assertLess(fw.sweep(0.07), 1.0)
        self.assertEqual(fw.sweep(fw.SWEEP), 1.0)

    def test_entrada_en_ola(self):
        n = 6
        starts = [next(k / 1000 for k in range(1000) if fw.enter(k / 1000, i, n) > 0) for i in range(n)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan
        self.assertLessEqual(starts[-1], 0.23)
        self.assertEqual(fw.enter(0.5, n - 1, n), 1.0)  # línea entera en pie antes de 0,5 s

    def test_palmera(self):
        self.assertEqual(fw.palm_phase(-0.01), None)
        self.assertEqual(fw.palm_phase(0.05)[0], "rise")
        self.assertEqual(fw.palm_phase(0.2)[0], "burst")
        self.assertIsNone(fw.palm_phase(fw.PALM_RISE + fw.PALM_LIFE))
        self.assertTrue(1.2 <= fw.PALM_RISE + fw.PALM_LIFE <= 1.8)  # momento firma de 1,2-1,8 s
        self.assertEqual(len(fw.palm()), fw.PALM_N)
        self.assertEqual(fw.palm(), fw.palm())
        dx, dy = fw.palm()[fw.PALM_N // 2]  # la rama de arriba sube y luego cae como un sauce
        self.assertLess(fw.branch(dx, dy, 0.3)[1], 0)
        self.assertGreater(fw.branch(dx, dy, 1.4)[1], fw.branch(dx, dy, 0.6)[1])
        self.assertEqual(fw.palm_fade(0.3), 1.0)
        self.assertLess(fw.palm_fade(1.3), 0.2)
        self.assertGreater(fw.arms(0.6), 0.9)  # el público levanta los brazos
        self.assertEqual(fw.arms(-0.1), 0.0)

    def test_fondo_segun_la_cancion(self):
        self.assertTrue(fw.density(0.15) < fw.density(0.8))  # estrofa < estribillo
        self.assertLess(fw.density(0.8, 1.0), 0.1)  # el final se queda sin estallidos

        def count(lift, outro=0.0):
            return sum(len(fw.ambient(t / 4, lift, outro)) for t in range(400))
        self.assertTrue(count(0.15) < count(0.8))
        self.assertEqual(fw.ambient(12.3, 0.5), fw.ambient(12.3, 0.5))  # solo de la posición
        for age, k, weight in fw.ambient(30.0, 0.9):
            self.assertTrue(0 <= age < fw.LIFE and 0 < weight <= 1)


class TestFireworksPaint(unittest.TestCase):
    """Cruce, tildes, pausa, casos límite, tiempos y cachés acotadas."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting="high", size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("fireworks")
        return win

    def test_cruce(self):
        """Barrido cada 10 ms con los fines reales: nunca dos líneas > 0,4 ni un hueco entre dos líneas."""
        from brillomusical import fireworks_view
        from tests.test_constellation import snap
        win = self._win()
        win.set_snapshot(snap(0.0))
        times, ends = fireworks_view._ends(win, win.views.setdefault("fireworks", {}))
        t = 0.0
        while t < 4.6:
            old, new = arc.pair(times, ends, t)
            if old >= 0:
                a_old, a_new = arc.crossfade(t, ends[old], times[new])
                self.assertFalse(a_old > 0.4 and a_new > 0.4, t)
                self.assertGreater(max(a_old, a_new), 0.0, t)
                if t - arc.cross_start(ends[old], times[new]) >= 0.22:
                    self.assertEqual(a_old, 0.0, t)  # la vieja ya no se ve
            t += 0.01
        win.close()

    def test_tildes(self):
        from brillomusical import fireworks_view
        win = self._win()
        st = {}
        pm = fireworks_view._word_pm(st, "ÁÉÍÓÚÑ", 92, (255, 255, 255), 1.0)
        img = pm.toImage()
        self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))
        self.assertTrue(all(img.pixelColor(x, img.height() - 1).alpha() == 0 for x in range(img.width())))
        win.close()

    def test_cache_sin_vaciar(self):
        from brillomusical import fireworks_view
        st = {}
        for k in range(10):
            fireworks_view._capped(st, "c", k, lambda: k, 4)
        self.assertEqual(list(st["c"]), [6, 7, 8, 9])  # se va la más antigua, nunca todas

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import fireworks_view
        from tests.test_constellation import snap
        win = self._win(size=(640, 360))
        a, b = QPixmap(640, 360), QPixmap(640, 360)
        for k in range(12):
            win.set_snapshot(snap(1.2 + 0.016 * k))
            win.render(a)
        now = time.monotonic() + 5  # sin golpes ni drop vivos
        for pm, t in ((a, now), (b, now + 0.7)):
            q = QPainter(pm)
            fireworks_view.paint(win, q, t, 640, 360)
            q.end()
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

    def test_casos_limite(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_lyrics("", [])
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 2.0, 0.3):  # saltos adelante y atrás
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("fireworks", win.views)
            win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe y drop) y barrido cruzando cambios de línea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                win.set_drop()
                for pos in (0.5, 0.9, 1.3):
                    for k in range(12):
                        win.set_snapshot(snap(pos + 0.016 * k))
                        win.render(pm)
                for _ in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.9 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                for rnd, acc in ((0, cold), (1, warm)):
                    mx = 0.0
                    for k in range(180):  # cruza 1,0 s y 3,2 s (cambios de línea)
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nfireworks {setting}: {best:.1f} ms (tanda) · peor {min(warm):.1f} ms caliente, "
                  f"{min(cold):.1f} ms en frío")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)

    def test_cache_acotada_en_cancion_larga(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self._win(size=(640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["fireworks"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 90)
        self.assertLessEqual(len(st["dots"]), 48)
        win.close()


if __name__ == "__main__":
    unittest.main()

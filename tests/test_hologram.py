"""Holograma: tonos sin oliva, coreografía (anticipación, construcción, escalonado, aplastado), cruce, pérdida de
señal, golpe, polvo, escena y pintura (tildes, pausa, cachés y tiempos)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, hologram as holo

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
NIGHT = (3, 5, 11)


def _hls(rgb):
    return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


class TestHologram(unittest.TestCase):
    def test_tonos(self):
        covers = ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (236, 228, 214), (70, 160, 60),
                  (255, 0, 170), (220, 200, 40), (38, 30, 52))
        for rgb in covers:
            c1, hi, c2, cool = holo.tones(rgb, (60, 110, 240))
            self.assertTrue(0.55 <= _hls(c1)[1] <= 0.62 and _hls(c1)[2] >= 0.6, rgb)
            self.assertAlmostEqual(_hls(hi)[1], 0.75, delta=0.02)
            self.assertGreaterEqual(color.contrast(hi, NIGHT), 7, rgb)  # la que suena
            self.assertGreaterEqual(color.contrast(color.mix(NIGHT, cool, holo.GHOST), NIGHT), 3, rgb)  # pendiente
            for c in (c1, hi, c2):
                deg = _hls(c)[0] * 360
                self.assertFalse(42 < deg < 135, (rgb, deg))  # sin oliva ni amarillo verdoso
        self.assertAlmostEqual(_hls(holo.tones((128, 128, 128))[0])[0] * 360, 194, delta=3)  # reserva #4DD8FF
        self.assertAlmostEqual(_hls(holo.tones((236, 228, 214))[0])[0] * 360, 41, delta=4)  # clara: ámbar
        self.assertGreaterEqual(_hls(holo.tones((70, 160, 60))[0])[0] * 360, 140)  # verde: esmeralda
        r, _, b = holo.tones((230, 60, 60), (60, 110, 240))[2]
        self.assertGreater(b, r)  # el segundo color de la carátula va al estribillo

    def test_anticipacion_y_construccion(self):
        self.assertEqual(holo.antic(-0.2), 0)
        self.assertGreater(holo.antic(-0.06), 0)  # distinto del reposo antes de sonar
        self.assertEqual(holo.antic(0.05), 0)
        self.assertLess(holo.scale(-0.06, 1.0), holo.scale(-0.3, 1.0))  # encoge antes de crecer
        self.assertEqual(holo.build(0), 0)
        self.assertEqual(holo.build(holo.BUILD), 1)
        self.assertGreater(holo.build(0.05), 0.5)  # arranca ya (out_quint)
        self.assertAlmostEqual(holo.scale(0.25, 1.0), 1.03, places=2)  # activa en ≤ 0,25 s
        self.assertAlmostEqual(holo.scale(3.0, 1.0), 1.0, places=2)  # cantada: vuelve
        self.assertEqual(holo.cooled(0.5, 1.0), 0)
        self.assertEqual(holo.cooled(1.3, 1.0), 1)

    def test_escalonado(self):
        self.assertLessEqual(holo.SPAN + holo.ENTER, 0.30)  # la línea entera en ≤ 0,30 s
        firsts = [next(k / 1000 for k in range(400) if holo.appear(k / 1000, i, 6) > 0) for i in range(6)]
        gaps = [b - a for a, b in zip(firsts, firsts[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan
        self.assertEqual(holo.appear(1.0, 5, 6), 1)

    def test_aplastado(self):
        self.assertEqual(holo.squash(1.0), 1)
        self.assertAlmostEqual(holo.squash(0.0), holo.SQUASH)
        self.assertGreater(holo.squash(0.6), holo.squash(0.1))

    def test_cruce(self):
        """Barriendo pos cada 10 ms: nunca dos líneas > 0,4 ni un fotograma sin letra; la última se funde."""
        times, ends = [0.0, 2.0, 3.0, 20.0], [1.9, 2.95, 4.0, 22.0]
        for k in range(2300):
            pos = k / 100
            old, new, ao, an, t_in = holo.lines_at(times, ends, pos)
            words = an * max(holo.appear(pos - t_in, i, 4) for i in range(4))
            self.assertFalse(ao > 0.4 and words > 0.4, pos)
            if 0 <= pos < 22.5 and not 5.9 < pos < 19.9:  # fuera del instrumental siempre hay letra
                self.assertGreater(max(ao, words), 0.02, pos)
        self.assertLess(holo.lines_at(times, ends, 26.0)[3], 0.01)

    def test_perdida_de_senal(self):
        self.assertIsNone(holo.signal(-0.01))
        self.assertIsNone(holo.signal(holo.SIGNAL))
        self.assertTrue(1.2 <= holo.SIGNAL <= 1.8)
        self.assertAlmostEqual(holo.signal(0.06)[0], 0.3, places=2)  # recogida: parpadeo a 0,3
        self.assertAlmostEqual(holo.signal(0.30)[1], 0.03, places=2)  # impacto: el cono es una raya
        self.assertGreater(holo.collapsed(0.30), 0.9)
        self.assertEqual(holo.collapsed(0.8), 0)
        frames = [holo.signal(k / 60)[3] for k in range(round(holo.SIGNAL * 60))]
        self.assertEqual(max(frames), 4.0)
        self.assertLessEqual(sum(f > 0 for f in frames), 2)  # desvío de la letra 2 fotogramas
        self.assertLess(holo.signal(0.5)[2], 1)  # cola: se reconstruye de abajo arriba
        self.assertAlmostEqual(holo.signal(1.5)[2], 1, places=3)
        self.assertIsNotNone(holo.signal(1.0)[4])  # ola del suelo

    def test_golpe_y_polvo(self):
        self.assertIsNone(holo.beat_ring(-0.1))
        self.assertIsNone(holo.beat_ring(holo.BEAT_RING))
        self.assertGreater(holo.beat_ring(0.1)[1], 0.5)
        for i in range(len(holo.MOTES)):
            self.assertEqual(holo.mote(i, 12.5), holo.mote(i, 12.5))
            self.assertTrue(all(0 <= v <= 1 for v in holo.mote(i, 1234.5)))
        self.assertEqual(holo.bokeh(3, 7.0), holo.bokeh(3, 7.0))

    def test_escena_que_evoluciona(self):
        self.assertLess(holo.cone_width(0.15, 0), holo.cone_width(0.9, 0))  # el estribillo abre el cono
        self.assertLess(holo.cone_width(0.9, 1), holo.cone_width(0.9, 0))  # el final lo cierra
        bars = holo.crossbars(3.3)
        self.assertEqual(len(bars), 10)
        self.assertEqual(bars, holo.crossbars(3.3))  # por posición: en pausa, quietas
        self.assertEqual(len(holo.floor_rings(2.0)), 4)
        self.assertEqual(holo.flicker(5.0, 0.0), 1.0)
        self.assertLess(holo.flicker(5.0, 1.0), 0.5)  # el final apaga el cono


class TestHologramPaint(unittest.TestCase):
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
        win._apply_style("hologram")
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
            self.assertIn("hologram", win.views)
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("hologram")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["hologram"]
        self.assertLessEqual(len(st["lines"]), 7)
        self.assertLessEqual(len(st["pms"]), 121)
        win.close()

    def test_tildes(self):
        from brillomusical import hologram_view
        st = {}
        for px in (40, 97):
            for kind in ("ghost", "lit", "sung"):
                img = hologram_view._word_pm(st, "ÁÉÍÓÚÑ", px, kind, (255, 140, 140), holo.tones((230, 60, 60)),
                                             1.0).toImage()
                self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())), (px, kind))

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        a, b = QPixmap(1280, 720), QPixmap(1280, 720)
        s = dict(snap(1.3), playing=False)
        for _ in range(12):
            win.set_snapshot(s)
            win.render(a)
        time.sleep(0.02)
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
            print(f"\nhologram {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

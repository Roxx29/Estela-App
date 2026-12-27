"""Escarcha: curvas, color, cristalización del drop, cruce de líneas, tildes, Ligera y tiempos (sin tirones)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, frost


def _hls(rgb):
    return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


class TestFrost(unittest.TestCase):
    def test_curvas(self):
        self.assertEqual(frost.wipe(-1), 0.0)
        self.assertEqual(frost.wipe(frost.WIPE), 1.0)
        self.assertLessEqual(frost.WIPE, 0.25)  # activación ≤ 0,25 s
        self.assertEqual(frost.clarity(-0.1, 1.0), 0.0)
        self.assertEqual(frost.clarity(0.5, 1.0), 1.0)
        self.assertAlmostEqual(frost.clarity(1.0 + frost.REFOG, 1.0), frost.SUNG)

    def test_anticipacion(self):
        self.assertEqual(frost.antic(-0.5), 0.0)
        self.assertGreater(frost.antic(-0.06), 0.0)  # estado en tw = −0,06 distinto del reposo
        self.assertEqual(frost.antic(0.0), 0.0)

    def test_entrada_escalonada(self):
        for n in (1, 3, 8):
            self.assertEqual(frost.word_in(0.30, n - 1, n), 1.0)  # línea entera en ≤ 0,30 s
        gaps = [next(t / 1000 for t in range(400) if frost.word_in(t / 1000, i, 6) > 0) for i in range(6)]
        d = [b - a for a, b in zip(gaps, gaps[1:])]
        self.assertTrue(all(x > 0 for x in d))
        self.assertGreater(d[0], d[-1])  # huecos que se acortan: ola, no metrónomo

    def test_contraste(self):
        for mean in ((0, 0, 0), (40, 20, 90), (250, 250, 250), (200, 30, 30)):
            k = frost.lift(mean, frost.FOG_REF)
            self.assertGreaterEqual(color.contrast(color.mix(mean, (255, 255, 255), k), frost.FOG_REF), 4.5, mean)
        veil = color.mix(frost.FOG, (4, 8, 14), 0.6)  # pendientes: blanco al 55 % sobre el velo ≥ 3:1
        self.assertGreaterEqual(color.contrast(color.mix(veil, (255, 255, 255), frost.PEND), veil), 3)

    def test_color(self):
        covers = {"oscura": (38, 30, 52), "clara": (236, 228, 214), "saturada": (255, 0, 170),
                  "verde": (70, 160, 60), "amarilla": (220, 200, 40), "gris": (128, 128, 128)}
        for name, rgb in covers.items():
            h, l, s = _hls(frost.tone(rgb))
            self.assertTrue(0.52 <= l <= 0.66 and s >= 0.59, name)
            fh, fl, fs = _hls(frost.far_rgb(rgb))
            self.assertLessEqual(fl, 0.26, name)  # el fondo nunca tiñe ni se aclara
            self.assertLessEqual(fs, 0.36, name)
        self.assertEqual(frost.tone((128, 128, 128)), frost.tone((255, 255, 255)))  # tono de reserva
        self.assertFalse(50 <= _hls(frost.tone((150, 170, 40)))[0] * 360 < 100)  # sin oliva

    def test_gotas(self):
        out = frost.drips([10.0], 10.5, 2)
        self.assertEqual(out, frost.drips([10.0], 10.5, 2))
        self.assertEqual(len(out), 2)
        self.assertEqual(frost.drips([10.0], 10.0 + frost.DRIP_LIFE), [])
        later = frost.drips([10.0], 10.9, 2)
        self.assertTrue(all(b[1] >= a[1] for a, b in zip(out, later)))  # resbalan hacia abajo

    def test_cristalizacion(self):
        self.assertEqual(frost.crystal(-0.1), (0.0,) * 5)
        self.assertEqual(frost.crystal(frost.TAIL), (0.0,) * 5)
        g, crack, reach, hole, flash = frost.crystal(0.08)
        self.assertGreater(g, 0.5)  # recogida
        self.assertGreater(crack, 0.5)  # el cristal cruje
        self.assertEqual(reach, 0.0)
        _, _, reach, hole, _ = frost.crystal(frost.IMPACT)
        self.assertGreater(reach, 0.95)  # las dendritas llegan
        self.assertGreater(hole, 0.95)  # el círculo se desempaña
        flashes = [frost.crystal(k / 60)[4] for k in range(100)]
        self.assertLessEqual(max(flashes), 0.18)
        self.assertLessEqual(sum(1 for f in flashes if f), 2)
        self.assertLess(frost.crystal(1.55)[3], 0.05)  # cola: se vuelve a empañar
        self.assertAlmostEqual(frost.crystal(frost.IMPACT, 0.5)[2], 0.5 * frost.crystal(frost.IMPACT)[2])

    def test_escena_evoluciona(self):
        self.assertIsNone(frost.headlights(5.0))
        verse, chorus, outro = frost.scene(0.4, 0, 0), frost.scene(0.75, 1, 0), frost.scene(0.2, 0, 1)
        self.assertAlmostEqual(verse[0], 0.35)  # vaho de la estrofa
        self.assertAlmostEqual(chorus[0], 0.25)  # el estribillo aclara el cristal
        self.assertGreater(chorus[1], verse[1])  # el hielo avanza
        self.assertGreater(chorus[3], 0.5)  # ventisca
        self.assertGreater(outro[0], 0.85)  # el final se cierra
        self.assertLess(outro[4], 0.5)  # y frena


class TestFrostPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, size=(1280, 720), lyrics=None):
        from PySide6.QtGui import QColor, QImage
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", lyrics or MODEL)
        cover = QImage(300, 300, QImage.Format_ARGB32)
        cover.fill(QColor(255, 0, 170))
        win.cover.img = cover
        win._apply_style("frost")
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            st = win.views["frost"]
            for k in ("fog", "ice", "hole", "cracks") if setting == "high" else ("ice", "hole"):
                self.assertIsNotNone(st.get(k), k)
            win.cover.img = None  # sin carátula
            win.set_snapshot(dict(snap(1.05), playing=False))
            win.render(pm)
            win.close()

    def test_cruce(self):
        """Barriendo pos cada 10 ms: nunca dos líneas > 0,4 ni un fotograma sin letra."""
        from brillomusical import arc
        from tests.test_constellation import words
        lines = [{"t": 2.0 * i, "end": 2.0 * i + 1.6, "agent": "v1", "words": words(2.0 * i, "a b c".split())}
                 for i in range(5)]
        times = [ln["t"] for ln in lines]
        ends = [ln["end"] for ln in lines]
        for k in range(10, 800):
            pos = k / 100
            old, new = arc.pair(times, ends, pos)
            a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            self.assertGreater(max(a_old, a_new), 0.0, pos)

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import frost_view
        from tests.test_constellation import snap
        win = self._win("high", (640, 360))
        clock = [5000.0]
        real = time.monotonic
        time.monotonic = lambda: clock[0]
        self.addCleanup(setattr, time, "monotonic", real)
        win.set_snapshot(dict(snap(0.7), playing=False))
        win.beat()
        win.set_drop()
        shots = []
        for wait in (0.0, 5.0, 2.0):
            clock[0] += wait
            pm = QPixmap(640, 360)
            q = QPainter(pm)
            frost_view.paint(win, q, clock[0], 640, 360)
            q.end()
            shots.append(pm.toImage())
        self.assertEqual(shots[1], shots[2])
        win.close()

    def test_cache_acotada(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        long = "supercalifragilisticoespialidoso" * 3
        model = [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                             f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)]
        win = self._win("high", (640, 360), model)
        pm = QPixmap(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["frost"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["regions"]), 81)
        win.close()

    def test_tildes(self):
        from brillomusical import frost_view
        from tests.test_tildes import ink_rows
        for px in (40, 100):
            pm = frost_view.frost_pm({}, "ÁÉÍÓÚÑ", px, 1.0)
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0, px)
            self.assertLess(last, h - 1, px)

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas; barrido sonando desde el primer fotograma (horneado repartido)."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                for rnd, acc in ((0, cold), (1, warm)):  # 1.ª pasada en frío: sonando desde el inicio
                    mx = 0.0
                    for k in range(200):
                        win.set_snapshot(dict(snap(0.6 + 0.016 * k), playing=True))
                        t0 = time.perf_counter()
                        win.render(pm)
                        if k:
                            mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.set_drop()
                for rep in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.9 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nfrost {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

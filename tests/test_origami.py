"""Origami: color, filas sin huérfana, cruce, anticipación, despliegue sin texto aplastado, drop y tiempos."""
import os
import time
import unittest

from brillomusical import arc, color, origami

COVERS = {"oscura": (38, 30, 52), "clara": (236, 228, 214), "saturada": (255, 0, 170), "verde": (70, 160, 60),
          "amarilla": (230, 210, 40), "gris": (128, 128, 128), "negra": (5, 5, 5), "roja": (230, 60, 60)}


class TestOrigami(unittest.TestCase):
    def test_color_con_cualquier_portada(self):
        import colorsys
        for name, rgb in COVERS.items():
            acc, second = origami.tones(rgb)
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in acc))
            self.assertTrue(0.52 <= l <= 0.65 + 1e-6 and s >= 0.59, (name, acc))
            pal = origami.palette(acc, second)
            for k, face in pal.items():
                if k not in ("bg", "back"):
                    self.assertGreaterEqual(color.contrast(origami.ink(face), face), 4.5, (name, k))
            bh, bl, bs = colorsys.rgb_to_hls(*(c / 255 for c in pal["bg"]))
            self.assertLess(bl, 0.16, name)  # fondo oscuro
            self.assertLessEqual(max(pal["bg"]) - min(pal["bg"]), 30, name)  # sin teñir la escena
            if 40 <= colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0] * 360 < 160:  # nada de oliva
                self.assertFalse(40 <= h * 360 < 70 and l < 0.5, name)
            self.assertGreaterEqual(color.contrast(pal["v1"], pal["bg"]), 3.0, name)
        self.assertEqual(origami.tones((128, 128, 128))[0], origami.tones((5, 5, 5))[0])  # tono propio (coral)

    def test_filas_sin_huerfana(self):
        self.assertEqual(origami.split([10, 10, 10], 1, 100), [[0, 1, 2]])
        rows = origami.split([60, 60, 40, 30, 40], 5, 150)  # «Baila conmigo hasta el final»
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[-1]), 2)
        self.assertIsNone(origami.split([200, 10], 5, 100))

    def test_cruce_sin_dos_lineas_ni_huecos(self):
        times, ends = [0.0, 2.0, 3.8, 6.0, 8.0], [1.8, 3.6, 5.3, 7.9, 9.7]
        pos = 0.0
        while pos < 11:
            o, a_old, n, a_new = origami.cross(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            if 0 <= pos < 9.7:
                self.assertGreater(max(a_old, a_new), 0.0, pos)  # nunca un fotograma sin letra
            pos += 0.01
        self.assertLess(origami.cross(times, ends, 30.0)[3], 0.01)  # la última se funde

    def test_anticipacion_y_activacion(self):
        self.assertNotEqual(origami.anticipate(-0.06), (0.0, 1.0))
        self.assertEqual(origami.anticipate(-0.5), (0.0, 1.0))
        self.assertEqual(origami.activate(-0.01, 0.4), (0.0, 0.0, 0.0))
        wipe, up, cool = origami.activate(0.25, 0.4)
        self.assertGreater(wipe, 0.99)  # cara de color en ≤ 0,25 s
        peak = max(origami.activate(t / 100, 1.0)[1] for t in range(0, 45))
        self.assertTrue(1.02 < peak <= 1.05)  # pasada del 4 %, solo en la activa
        self.assertAlmostEqual(origami.activate(0.45, 1.0)[1], 1.0, 2)  # asentada antes de 0,45 s
        self.assertEqual(origami.activate(2.0, 0.4)[2], 1.0)  # ya cantada

    def test_despliegue_sin_texto_aplastado(self):
        self.assertIsNone(origami.hinge(-0.01))
        self.assertAlmostEqual(origami.hinge(0), 0.6)
        self.assertTrue(all(origami.hinge(t / 100) >= 0.6 for t in range(60)))
        self.assertAlmostEqual(origami.hinge(origami.UNFOLD), 1.0)
        delays = [origami.delay(k, 6) for k in range(6)]
        gaps = [b - a for a, b in zip(delays, delays[1:])]
        self.assertTrue(all(g > 0 for g in gaps) and gaps[0] > gaps[-1])  # ola, no metrónomo
        self.assertLessEqual(delays[-1], 0.30)
        self.assertEqual(origami.fold_out(1.0), 1.0)
        self.assertTrue(all(origami.fold_out(a / 100) >= origami.TEXT_AT for a in range(101)))  # nunca etiqueta vacía
        # salida 1/2-2/3 de la entrada: la vieja es invisible como tarde 0,22 s después de empezar
        self.assertLessEqual(arc.OUT, 0.22)

    def test_drop(self):
        self.assertEqual(origami.flip(0.05, 0), 1.0)  # recogida: aún nada
        self.assertLess(origami.flip(origami.GATHER + origami.FLIP_DUR / 2, 0), -0.9)  # dorso en el impacto
        self.assertEqual(origami.flip(origami.GATHER + 0.2, 2000), 1.0)  # la ola aún no llega lejos
        self.assertIsNone(origami.vee(0.05, 0, 11))
        self.assertIsNone(origami.vee(origami.DROP_END, 0, 11))
        a, b = origami.vee(0.3, 0, 11), origami.vee(1.2, 0, 11)
        self.assertGreater(b[0], a[0])
        self.assertLess(b[1], a[1])  # se va arriba a la derecha
        pull, vis = origami.gather(0.1)
        self.assertGreater(pull, 0.1)
        self.assertEqual(origami.gather(5.0), (0.0, 1.0))
        self.assertLessEqual(origami.DROP_END, 1.8)

    def test_bandada(self):
        for layer in (0, 1):
            for i in range(origami.FLOCK):
                x, y, s, side = origami.flock(i, 1234.5, layer)
                self.assertTrue(-0.1 < x < 1.1 and 0 < y < 0.42)  # por encima de la letra
        self.assertEqual(origami.flock_count(0.4, 0.0, 0.0, False)[1], 0)
        self.assertEqual(origami.flock_count(0.8, 1.0, 0.0, False)[1], origami.FLOCK)  # el estribillo dobla
        self.assertLess(sum(origami.flock_count(0.4, 0.0, 1.0, False)), origami.FLOCK)  # el final se vacía
        self.assertEqual(len(origami.crane(0.5)), 7)
        self.assertEqual(origami.frame(origami.F_LO), 0)
        self.assertEqual(origami.frame(origami.F_HI), origami.FRAMES - 1)


class TestOrigamiPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self, setting="high", size=(640, 360), model=None):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", model or MODEL)
        win._apply_style("origami")
        win.set_snapshot(snap(0.5))
        return win

    def test_tildes_dentro_de_la_tarjeta(self):
        from PySide6.QtGui import QFontMetricsF
        from brillomusical import origami_view
        st = {}
        for px in (20, 60, 110):
            fm = QFontMetricsF(origami_view._font(st, px))
            r = fm.tightBoundingRect("ÁÉÍÓÚÑ")
            top = origami_view._pad(px) + fm.ascent() + r.top()
            self.assertGreaterEqual(top, 2, px)  # la tilde no toca el borde de arriba
            self.assertLessEqual(origami_view._pad(px) + fm.ascent() + r.bottom(), origami_view.card_h(st, px))

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.09, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("text_box", win.views["origami"])  # la ola del drop no cruza la letra
            win.close()

    def test_pausa_identica(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import origami_view
        from tests.test_constellation import snap
        win = self._win()
        win.set_snapshot(snap(1.3))
        imgs = []
        for now in (5000.0, 5000.0, 5003.7):
            pm = QPixmap(640, 360)
            p = QPainter(pm)
            origami_view.paint(win, p, now, 640, 360)
            p.end()
            imgs.append(pm.toImage())
        self.assertEqual(imgs[1], imgs[2])  # misma posición, otro reloj (sin golpes): mismo dibujo
        win.close()

    def test_caches_acotadas(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import origami_view
        from tests.test_constellation import snap
        model = [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                 for i in range(40)]
        model[0]["words"] = [(0.0, 0.3, "supercalifragilisticoespialidoso" * 2, False)] + [
            (0.02 * j, 0.02 * j + 0.3, "palabra", False) for j in range(1, 40)]
        win = self._win(model=model)
        pm = QPixmap(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["origami"]
        self.assertLessEqual(len(st["lines"]), 8)
        self.assertLessEqual(len(st["cards"]), origami_view.MAX_CARDS)
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno) y barrido cruzando un cambio de línea."""
        from PySide6.QtGui import QPixmap
        from brillomusical import origami_view
        from tests.test_constellation import FACTOR_CI, snap
        big = QPixmap(1280, 720)
        for setting, goal in (("high", 8.0), ("light", 4.0)):
            win = self._win(setting, (1280, 720))
            win.set_mood("intense")
            for k in range(30):  # calentar: horneados del fondo, grullas y tarjetas
                win.set_snapshot(snap(0.5 + k / 60))
                _paint(win, origami_view, big, 1000 + k / 60)
            best = []
            for b in range(5):
                ts = []
                for k in range(10):
                    win.beat()
                    if k == 0 and b == 2:
                        win.set_drop()
                    win.set_snapshot(snap(1.0 + b * 0.2 + k / 60))
                    t0 = time.perf_counter()
                    _paint(win, origami_view, big, time.monotonic())
                    ts.append((time.perf_counter() - t0) * 1000)
                best.append(sum(ts) / len(ts))
            ms = min(best)
            worst = []
            for rep in range(2):  # barrido a 16 ms cruzando el cambio de línea (1 → 3,2 s)
                mx = 0.0
                for k in range(140):
                    win.set_snapshot(dict(snap(0.9 + k * 0.016)))
                    t0 = time.perf_counter()
                    _paint(win, origami_view, big, time.monotonic())
                    mx = max(mx, (time.perf_counter() - t0) * 1000)
                worst.append(mx)
            print(f"origami {setting}: {ms:.2f} ms (objetivo {goal}); barrido máx {worst[0]:.1f} / {worst[1]:.1f} ms")
            self.assertLess(ms, 14 * FACTOR_CI)
            self.assertLess(worst[1], 14 * FACTOR_CI)
            self.assertLess(worst[0], 25 * FACTOR_CI)
            win.close()


def _paint(win, view, pm, now):
    from PySide6.QtGui import QPainter
    p = QPainter(pm)
    view.paint(win, p, now, pm.width(), pm.height())
    p.end()


if __name__ == "__main__":
    unittest.main()

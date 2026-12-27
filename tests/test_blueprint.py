"""Plano: tiempos del dibujo, contorno, cruce con goma, extrusión del drop, color, tildes, Ligera y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import blueprint as bp, color


class TestBlueprint(unittest.TestCase):
    def test_etapas(self):
        self.assertEqual(bp.stages(-0.1, 0.4), (0.0, 0.0, 0.0))
        self.assertEqual(bp.stages(0.0, 0.4, light=True), (1.0, 1.0, 1.0))
        b, d, f = bp.stages(0.05, 0.4)
        self.assertTrue(b > 0 and d == 0 and f == 0)  # primero el contorno
        b, d, f = bp.stages(0.15, 0.4)
        self.assertTrue(b == 1 and 0 < d and f < 1)
        self.assertEqual(bp.stages(0.3, 0.4), (1.0, 1.0, 1.0))  # activación ≤ 0,30 s
        self.assertEqual(bp.stages(0.12, 0.05)[2], 1.0)  # palabra cortísima: se dibuja entera a tiempo

    def test_anticipacion(self):
        self.assertEqual(bp.antic(-0.2), 0.0)
        self.assertTrue(0 < bp.antic(-0.06) < 1)  # tw = −0,06: distinto del reposo
        self.assertEqual(bp.antic(0.0), 1.0)

    def test_entrada_escalonada(self):
        a0, _ = bp.enter(0, 5, 0.1)
        a4, d4 = bp.enter(4, 5, 0.1)
        self.assertGreater(a0, a4)  # ola: la primera va delante
        self.assertGreater(d4, 0)
        self.assertEqual(bp.enter(4, 5, 0.6), (1.0, 0.0))  # línea entera dentro en ≤ 0,46 s

    def test_contorno(self):
        self.assertEqual(bp.perimeter(0, 0, 10, 5, 0), [(0, 0)])
        self.assertEqual(bp.perimeter(0, 0, 10, 5, 0.5), [(0, 0), (10, 0), (10, 5)])
        self.assertEqual(bp.perimeter(0, 0, 10, 5, 1), [(0, 0), (10, 0), (10, 5), (0, 5), (0, 0)])

    def test_cruce(self):
        """Barrido de 10 ms con la goma: la nueva no pasa de 0,4 mientras quede vieja por encima de 0,2 y nunca
        hay más de 2 pasos (20 ms) sin letra."""
        times, ends = [0.0, 2.0, 3.8, 6.0, 8.0], [1.8, 3.6, 5.4, 7.8, 9.8]
        empty = 0
        for k in range(0, 1000):
            pos = k * 0.01
            o, n = bp.shown(times, ends, pos)
            a_old, a_new = bp.lines_at(times, ends, pos)[2:4]
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            self.assertFalse(o > 0.2 and n > 0.4, pos)
            empty = empty + 1 if max(o, n) < 0.05 else 0
            self.assertLessEqual(empty, 2, pos)
        self.assertLess(bp.wipe(0.9), bp.wipe(0.2))
        self.assertEqual(bp.wipe(0.0), 1.0)

    def test_drop_firma(self):
        self.assertEqual(bp.extrude(0.05), (0.0, 0.0))  # recogida: aún plano
        self.assertGreater(bp.gather(0.06), 0.9)
        self.assertIsNotNone(bp.scan(0.1))
        self.assertIsNone(bp.scan(bp.SCAN))
        e, c = bp.extrude(0.5)
        self.assertGreater(e, 0.95)  # captura del drop (0,5 s): extruida del todo
        self.assertGreater(c, 0.95)
        e, c = bp.extrude(bp.EX_OUT + 0.05)
        self.assertEqual(e, 0.0)
        self.assertGreater(c, 0.3)  # las cotas se quedan un poco más
        self.assertEqual(bp.extrude(bp.EX_OUT + bp.COTA_TAIL), (0.0, 0.0))  # todo en ≤ 1,85 s
        self.assertGreater(bp.construct(0.2), 0.8)
        self.assertEqual(bp.construct(0.8), 0.0)

    def test_color(self):
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40), (128, 128, 128)):
            t = bp.tone(rgb)
            h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in t))
            self.assertTrue(0.54 <= l <= 0.65 and s >= 0.6, rgb)
            self.assertFalse(50 <= h * 360 < 135, rgb)  # nunca oliva ni caqui
            self.assertGreaterEqual(color.contrast(color.legible(t, bp.BG, 4.5), bp.BG), 4.5)
        self.assertEqual(bp.tone((128, 128, 128)), bp.tone(bp.RESERVE))
        ghost = color.mix(bp.BG, bp.INK, bp.GHOST_FILL * (1 - 0.5 * bp.GHOST_HATCH))
        self.assertGreaterEqual(color.contrast(ghost, bp.BG), 3.0)  # pendientes legibles

    def test_cajetin_dentro_de_la_zona_libre(self):
        for w, h, res in ((1280, 720, 0), (1280, 720, 200), (640, 360, 200), (3440, 1440, 0)):
            x, y, bw, bh = bp.block(w - res, h)
            self.assertGreater(x, w * 0.4 - res)
            self.assertLessEqual(x + bw, w - res - bp.margin(h))
            self.assertLessEqual(y + bh, h - bp.margin(h))
            self.assertGreater(y, bp.TEXT_Y * h + 1.5 * bp.LINE_H * bp.SIZE * h)  # no pisa la letra

    def test_escena_rica(self):
        self.assertEqual(bp.reveal(0.0), 0.25)
        self.assertEqual(bp.reveal(2.0), 1.0)
        self.assertEqual(bp.reframe(0.4), 1.0)
        self.assertAlmostEqual(bp.reframe(0.2), 1.02)
        self.assertEqual(bp.lamp(7.0), bp.lamp(7.0))  # solo de la posición: en pausa quieto
        self.assertNotEqual(bp.auto_cota(1.0)[0], bp.auto_cota(5.0)[0])  # una cota nueva cada 4 s
        self.assertLess(bp.auto_cota(3.95)[2], 0.1)


class TestBlueprintPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, pausa y cachés acotadas."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self, setting):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(1280, 720)
        win._apply_style("blueprint")
        win.set_snapshot(snap(0.5))
        win.set_lyrics("", MODEL)
        return win

    def test_tildes(self):
        from tests.test_tildes import ink_rows
        from brillomusical import blueprint_view
        for kind in ("ink", "ghost", "side"):
            first, last, h = ink_rows(blueprint_view._word_pm({}, "ÁÉÍÓÚÑ", 100, kind, 1.0))
            self.assertGreater(first, 0, kind)
            self.assertLess(last, h - 1, kind)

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
            self.assertIn("blueprint", win.views)
            win.close()
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("blueprint")
        for k in range(160):
            if k % 9 == 0:
                win.set_drop()
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["blueprint"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 200)
        win.close()

    def test_pausa(self):
        """Dos fotogramas con el mismo pos y now distinto (sin golpes ni drop) son idénticos."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        a, b = QPixmap(1280, 720), QPixmap(1280, 720)
        s = dict(snap(1.3), playing=False)
        for _ in range(12):
            win.set_snapshot(s)
            win.render(a)
        win.set_snapshot(s)
        win.render(a)
        win.set_snapshot(s)
        win.render(b)
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe y drop) y barrido cruzando un cambio de línea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting, goal in (("high", 8), ("light", 4)):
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
            print(f"\nblueprint {setting}: tanda {best:.1f} ms (objetivo {goal}), barrido frío {min(cold):.1f}, "
                  f"caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

"""Polvo: color, estados de palabra, drop, reparto de partículas y posiciones en forma cerrada; y pintura sin pantalla."""
import os
import time
import unittest

from brillomusical import color, dust

BG = dust.BG


def part(hx=100.0, hy=50.0, r1=0.3, dd=0.0, life=1.2):
    """Partícula con desvío de nube (10, -5), viento (30, -20)."""
    return (hx, hy, 10.0, -5.0, 1.0, r1, 0.0, dd, 30.0, -20.0, life)


def run(parts, tw, age=5.0, te=-1.0, fd=0.0, push=1.0, dy=0.0, q=1.0):
    out = [[] for _ in range(dust.LEVELS)]
    dust.line_points([parts], [(tw, q, push, 100.0, 50.0)], (age, te, fd, 100.0, 50.0, 3.0, 2.0, 5.0, 1.0, dy),
                     out, lambda x, y: (x, y))
    return out


class TestDust(unittest.TestCase):
    def test_color_vivo_y_legible(self):
        for rgb in ((230, 60, 60), (20, 30, 80), (250, 240, 170), (128, 128, 128), (0, 0, 0), (255, 255, 255)):
            v = dust.vivid(rgb)
            self.assertGreaterEqual(color.contrast(v, BG), 4.5, rgb)
        self.assertEqual(dust.vivid((128, 128, 128)), dust.vivid((10, 10, 10)))  # gris: plata, no un rojo inventado
        pal = dust.palette(dust.vivid((230, 60, 60)))
        self.assertEqual(len(pal), dust.LEVELS)
        self.assertTrue(all(a < b for (_, a), (_, b) in zip(pal, pal[1:])))  # más cerca de su sitio, más opaco
        self.assertGreaterEqual(pal[0][1], 0.25)  # ningún nivel por debajo del 25 %
        self.assertGreater(min(pal[-1][0]), 220)  # en su sitio: casi blanco

    def test_drop_y_tiempos(self):
        self.assertEqual(dust.drop(-0.1), 0.0)
        self.assertEqual(dust.drop(dust.DROP), 0.0)
        self.assertAlmostEqual(dust.drop(dust.DROP / 3), 1.0)
        self.assertLess(dust.drop(0.55), 0.1)
        self.assertEqual(dust.time_scale(0.5), 0.6)
        self.assertEqual(dust.time_scale(2.0), 1.0)
        self.assertEqual(dust.lift(-1, 80), 0.0)
        self.assertAlmostEqual(dust.lift(1, 80), -80)

    def test_reparto_con_tope(self):
        self.assertEqual(dust.budget([10, 20], 100), [10, 20])
        b = dust.budget([1000, 500, 3, 0], 300)
        self.assertLessEqual(sum(b), 300)
        self.assertGreater(b[0], b[1])
        self.assertGreaterEqual(b[2], 1)
        self.assertEqual(b[3], 0)

    def test_estado_de_palabra(self):
        q, push, sharp = dust.word_state(-0.5, 0.4, -1, 0, 1.0)
        self.assertEqual((push, sharp), (1.0, 0.0))  # pendiente: sin palabra nítida ni golpe
        q, push, sharp = dust.word_state(0.25, 0.4, -1, 0, 1.0)
        self.assertGreater(sharp, 0.99)  # se lee entera antes de 0,3 s
        self.assertAlmostEqual(push, 1 + dust.BEAT)  # el golpe, solo en la que suena y ≤ 8 %
        q, push, sharp = dust.word_state(3.0, 0.4, -1, 0, 1.0)
        self.assertAlmostEqual(sharp, dust.SUNG_SHARP)
        self.assertAlmostEqual(q, dust.SUNG)
        self.assertEqual(push, 1.0)
        self.assertEqual(dust.word_state(3.0, 0.4, 1.0, 0, 0)[2], 0.0)  # línea acabada: solo polvo
        self.assertGreaterEqual(dust.word_state(0.25, 0.4, -1, 1.0, 0)[2], 0.45)  # drop: la que suena se lee
        self.assertEqual(dust.word_state(3.0, 0.4, -1, 1.0, 0)[2], 0.0)  # las demás estallan del todo
        self.assertLess(dust.word_state(0.25, 0.4, -1, 0, 0, chorus=True)[2], 0.8)  # coros a media luz
        self.assertGreater(dust.word_state(0.2, 0.0, -1, 0, 0)[2], 0.0)  # duración 0: sin fallo
        self.assertLessEqual(dust.word_state(0.15, 0.4, -1, 0, 0, kt=0.6)[2], 1.0)

    def test_posiciones(self):
        p = part()
        pending = run([p], tw=-1)
        self.assertEqual([len(x) for x in pending], [1, 0, 0, 0])  # nube tenue, fuera de su sitio
        self.assertNotEqual(pending[0][0], (100.0, 50.0))
        formed = run([p], tw=1.0)
        self.assertEqual(formed[-1], [(100.0, 50.0)])  # en su sitio y brillante
        self.assertEqual(run([p], tw=1.0), formed)  # determinista: pausar da el mismo fotograma
        half = run([p], tw=dust.CONVERGE / 4)
        x = next(pt for lvl in half for pt in lvl)[0]
        self.assertTrue(min(100.0, pending[0][0][0]) <= x <= max(100.0, pending[0][0][0]))
        self.assertEqual(run([p], tw=1.0, dy=-30)[-1], [(100.0, 20.0)])  # subida de la línea
        gone = run([p], tw=1.0, te=2.0)
        self.assertEqual(sum(map(len, gone)), 0)  # pasada su vida, el polvo se ha ido
        blown = run([p], tw=1.0, te=0.3)
        bx, by = next(pt for lvl in blown for pt in lvl)
        self.assertGreater(bx, 100.0)  # viento hacia la derecha
        self.assertLess(by, 50.0)  # y hacia arriba
        self.assertEqual(sum(map(len, run([part(r1=0.9)], tw=1.0, age=0.0))), 0)  # entrada: grano a grano
        boom = run([part(hx=140.0)], tw=1.0, fd=1.0)
        self.assertGreater(next(pt for lvl in boom for pt in lvl)[0], 140.0)  # el drop empuja hacia fuera
        beat = run([part(hx=140.0)], tw=1.0, push=1.08)
        self.assertAlmostEqual(next(pt for lvl in beat for pt in lvl)[0], 100 + 40 * 1.08)

    def test_atajo_de_palabras_formadas(self):
        parts = [part(hx=100.0 + i, r1=i / 10) for i in range(10)]
        fixed = [[(p[0], p[1]) for p in parts]]
        for tw, te, push in ((1.0, -1.0, 1.0), (0.1, -1.0, 1.0), (1.0, 0.2, 1.0), (1.0, -1.0, 1.05), (-1, -1, 1.0)):
            a, b = [[[] for _ in range(dust.LEVELS)] for _ in range(2)]
            line = (5.0, te, 0.0, 100.0, 50.0, 3.0, 2.0, 5.0, 1.0, 0.0)
            dust.line_points([parts], [(tw, 0.7, push, 100.0, 50.0)], line, a, lambda x, y: (x, y))
            dust.line_points([parts], [(tw, 0.7, push, 100.0, 50.0)], line, b, lambda x, y: (x, y), fixed)
            self.assertEqual(a, b, (tw, te, push))  # el atajo da exactamente lo mismo

    def test_motas(self):
        m = dust.motes(dust.MOTES, 1280, 720, 12.3)
        self.assertEqual(len(m), dust.MOTES)
        self.assertEqual(m, dust.motes(dust.MOTES, 1280, 720, 12.3))
        self.assertLessEqual(dust.CAP + dust.MOTES, 800)
        self.assertLessEqual(dust.CAP_LIGHT, 200)


class TestDustPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_casos_limite(self):
        from PySide6.QtGui import QPixmap

        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win.set_lyrics("", MODEL)
            win._apply_style("dust")
            for reserved in (0, 320):
                win.reserve_right(reserved)
                for pos in (0.1, 0.5, 1.05, 1.3, 2.5, 3.3, 4.7, 5.5, 8.0, 14.2):
                    win.set_snapshot(snap(pos))
                    win.render(pm)
            lay = win.views["dust"]["lay"]
            for (idx, w, h, res, light), v in lay.items():
                self.assertEqual(light, setting == "light")
                n = sum(map(len, v["groups"]))
                self.assertLessEqual(n, dust.CAP_LIGHT if light else dust.CAP)
                for r in v["rects"]:
                    self.assertLessEqual(r.right(), w - res + 1, (idx, res))
                    self.assertGreaterEqual(r.left(), 0)
                    self.assertLess(r.bottom(), 0.88 * h)  # libre la franja del dock
            win.drop_t = time.monotonic()
            win.set_snapshot(snap(1.2))
            win.render(pm)
            win.set_snapshot(dict(snap(1.0), ad=True))
            win.render(pm)
            win.set_lyrics("", [(0.0, "una sola"), (2.0, "letra por líneas sin tiempos por palabra que es "
                                                          "bastante larga y no cabe en dos filas de ninguna manera"),
                                (4.0, "x")])
            for pos in (0.1, 1.0, 2.5, 4.5, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.close()

    def test_cache_acotada_en_cancion_larga(self):
        """Una canción larga no acumula las líneas colocadas (en 4K pesan ~6 MB cada una)."""
        from PySide6.QtGui import QPixmap

        from brillomusical import constellation, dust_view, quality
        from tests.test_constellation import Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                 for i in range(40)])
        win._apply_style("dust")
        pm = QPixmap(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        self.assertLessEqual(len(win.views["dust"]["lay"]), dust_view.LAYS)
        win.close()


if __name__ == "__main__":
    unittest.main()

"""Arcade: paleta, bloques que caen, cruce, anticipación, personaje, drop «COMBO ×8», tildes, pausa y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, arcade, color

COVERS = ((128, 128, 128), (0, 0, 0), (255, 255, 255), (38, 30, 52), (236, 228, 214), (255, 0, 170),
          (70, 160, 60), (150, 170, 40), (230, 80, 90), (20, 30, 90))


class TestArcade(unittest.TestCase):
    def test_paleta(self):
        hls = lambda c: colorsys.rgb_to_hls(*(v / 255 for v in c))
        for rgb in COVERS:
            pal = arcade.palette(rgb)
            self.assertEqual(pal["sky"], arcade.palette((128, 128, 128))["sky"])  # la noche no se tiñe
            for bg in pal["sky"] + [pal["far"], pal["city"]]:
                self.assertGreaterEqual(color.contrast(pal["hi"], bg), 4.5, (rgb, bg))
                for k in ("ghost", "sung", "v2_ghost", "v2_sung"):
                    self.assertGreaterEqual(color.contrast(pal[k], bg), 3.0, (rgb, k))
            h, l, s = hls(pal["acc"])
            self.assertTrue(0.52 <= l <= 0.66 and s >= 0.6, rgb)
            self.assertFalse(50 / 360 < h < 125 / 360, rgb)  # sin oliva: el verde-amarillo gira a esmeralda
            self.assertLessEqual(hls(pal["brick"])[2] * hls(pal["brick"])[1], 0.2, rgb)  # superficie apagada
        gray = arcade.palette((128, 128, 128))["acc"]
        self.assertAlmostEqual(hls(gray)[0], hls(arcade.RESERVE)[0], delta=0.03)  # reserva cian

    def test_bloques_y_damero(self):
        self.assertIsNone(arcade.fall(-0.1))
        self.assertIsNone(arcade.fall(0.05, 0.1))
        self.assertEqual(arcade.fall(0), -arcade.FALL_H)
        self.assertEqual(arcade.fall(arcade.FALL * 1.1), -1)  # rebote de 1 px
        self.assertEqual(arcade.fall(1), 0)
        self.assertLessEqual(arcade.built(), 0.30)  # la línea entera en ≤ 0,30 s
        self.assertEqual([arcade.dissolve(a) for a in (1.0, 0.6, 0.2, 0.0)], [1, 2, 3, None])

    def test_escalonado_no_uniforme(self):
        from brillomusical import effects
        d = [effects.stagger(i, 6, arcade.SPREAD) for i in range(6)]
        gaps = [b - a for a, b in zip(d, d[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # ola: los huecos se acortan

    def test_cruce(self):
        """Barrido de 10 ms: nunca dos líneas con alfa > 0,4 ni un fotograma sin letra; la nueva cae al verse."""
        for old_end, new_start in ((1.9, 2.0), (1.2, 2.0), (2.0, 2.0), (2.05, 2.0)):
            t = new_start - 0.5
            while t < new_start + 0.5:
                a_old, a_new = arc.crossfade(t, old_end, new_start)
                self.assertFalse(a_old > 0.4 and a_new > 0.4, (old_end, t))
                self.assertGreater(max(a_old, a_new), 0, t)  # nunca un fotograma sin letra
                t += 0.01
            ts = arcade.show_at(old_end, new_start)
            self.assertEqual(arc.crossfade(ts - 0.005, old_end, new_start)[1], 0.0)
            self.assertGreater(arc.crossfade(ts + 0.02, old_end, new_start)[1], 0.0)
            self.assertLessEqual(ts, new_start + arc.HURRY)

    def test_anticipacion(self):
        self.assertEqual(arcade.lift(-0.5, 0.3), 0)
        self.assertNotEqual(arcade.lift(-0.06, 0.3), 0)  # se agacha antes de sonar
        self.assertGreater(arcade.lift(-0.03, 0.3), 0)  # hacia abajo, al revés que el salto
        self.assertEqual(arcade.lift(0.02, 0.3), -(arcade.JUMP + 1))  # pasada
        self.assertEqual(arcade.lift(0.2, 0.3), -arcade.JUMP)  # asentado antes de 0,25 s
        self.assertEqual(arcade.lift(0.4, 0.3), 0)

    def test_escena(self):
        self.assertTrue(arcade.speed(0.15) < arcade.speed(0.8))  # el estribillo corre más
        self.assertEqual(arcade.speed(1.0, 1.0), 0)  # el final se para
        self.assertAlmostEqual(arcade.eq_amp(1.0), 2 * arcade.eq_amp(0.0))
        st = {}
        self.assertEqual(arcade.advance(st, 10.0, 10), 0.0)
        self.assertAlmostEqual(arcade.advance(st, 10.05, 10), 0.5)
        self.assertAlmostEqual(arcade.advance(st, 10.05, 10), 0.5)  # en pausa, quieto
        self.assertAlmostEqual(arcade.advance(st, 10.05 + arcade.HITSTOP, 10), 0.5)  # tras el congelado no salta
        self.assertAlmostEqual(arcade.advance(st, 60.0, 10), 0.5)  # un salto no lo dispara
        self.assertAlmostEqual(arcade.advance(st, 5.0, 10), 0.5)  # hacia atrás tampoco
        self.assertEqual([arcade.phase(k) for k in (-1, 0, 1, 2, 3)], [0, 0, 1, 2, 0])

    def test_drop_combo(self):
        self.assertEqual(arcade.shake(0.05), 0)  # durante el congelado, quieta
        self.assertEqual(arcade.shake(arcade.HITSTOP + arcade.SHAKE_T), 0)
        self.assertEqual(max(abs(arcade.shake(arcade.HITSTOP + t / 100)) for t in range(20)), arcade.SHAKE_PX)
        self.assertIsNone(arcade.combo(0.05))
        slide, s = arcade.combo(arcade.HITSTOP)
        self.assertAlmostEqual(slide, 0.0)  # entra de la derecha a 2×
        self.assertAlmostEqual(s, 2.0)
        self.assertGreater(max(arcade.combo(arcade.HITSTOP + t / 100)[0] for t in range(28)), 1.05)  # pasada
        self.assertAlmostEqual(arcade.combo(arcade.IMPACT)[1], 1.0)
        self.assertIsNone(arcade.combo(arcade.DROP))
        self.assertLessEqual(arcade.DROP, 1.8)
        self.assertIsNone(arcade.burst(0, 0.05))
        ups = [arcade.burst(k, arcade.HITSTOP + 0.1)[1] for k in range(arcade.BURST)]
        self.assertTrue(all(dy < 0 for dy in ups))  # el estallido sale hacia arriba
        self.assertGreaterEqual(len({round(dy) for dy in ups}), 10)  # y no en una sola curva
        fy = 200
        for k in range(arcade.RAIN):
            self.assertIsNone(arcade.rain(k, arcade.IMPACT - 0.01, fy))
            ys = [r[1] for r in (arcade.rain(k, t / 100, fy) for t in range(160)) if r]
            self.assertLessEqual(max(ys), fy)  # rebota en el suelo, no lo atraviesa
            self.assertIsNone(arcade.rain(k, arcade.DROP, fy))

    def test_personaje(self):
        times = [1.0, 2.0, 2.1]
        self.assertEqual(arcade.hero(times, 1.0), (-1, 0, 0.0))
        self.assertEqual(arcade.hero(times, 1.5), (0, 0, 1.0))
        a, b, u = arcade.hero(times, 1.9)
        self.assertEqual((a, b), (0, 1))
        self.assertAlmostEqual(u, 0.5)
        self.assertEqual(arcade.hero(times, 2.05)[:2], (1, 2))  # salto corto si las palabras van seguidas
        self.assertEqual(arcade.hero(times, 9), (2, 2, 1.0))
        self.assertEqual((arcade.arc_h(0), arcade.arc_h(0.5), arcade.arc_h(1)), (0, 1, 0))

    def test_moneda_y_marcador(self):
        self.assertIsNone(arcade.coin(-0.1))
        self.assertIsNone(arcade.coin(arcade.COIN_LIFE))
        self.assertGreater(arcade.coin(0.35)[0], arcade.coin(0.0)[0])
        self.assertEqual(arcade.score([1, 2, 3], 2.5, 1), (1200, 2))


class TestArcadePaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, tildes, pausa, tiempos y cachés."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting="high", size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("arcade")
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("arcade", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            win.set_snapshot(dict(snap(1.0), ad=True))
            win.render(pm)
            win.close()
        win = self._win(size=(640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["arcade"]
        self.assertLessEqual(len(st["lines"]), 7)
        self.assertLessEqual(len(st["texts"]), 121)
        win.close()

    def test_sin_huerfana_y_encima_del_personaje(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import arcade_view
        from tests.test_constellation import snap
        win = self._win()
        win.set_lyrics("", [(0.0, "Baila conmigo hasta el final")])
        pm = QPixmap(1280, 720)
        win.set_snapshot(snap(0.5))
        win.render(pm)
        L = next(iter(win.views["arcade"]["lines"].values()))
        rows = sorted({b[1] + b[3] for b in L["boxes"]})
        last = [b for b in L["boxes"] if b[1] + b[3] == rows[-1]]
        self.assertGreaterEqual(len(last), 2)  # «final» no queda sola
        bh = win.views["arcade"]["key"][1]
        self.assertGreaterEqual(L["ground"] - len(arcade_view.HERO[0]) - arcade.HOP_H, 0.1 * bh)  # bajo el marcador
        win.close()

    def test_tildes(self):
        from PySide6.QtGui import QImage
        from brillomusical import arcade_view
        img = arcade_view._text({}, "ÁÉÍÓÚÑ", 28, (255, 255, 255), (0, 0, 0)).convertToFormat(QImage.Format_ARGB32)
        self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))  # fila 0 vacía
        self.assertTrue(any(img.pixelColor(x, y).alpha() for x in range(img.width()) for y in range(8)))

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import arcade_view
        from tests.test_constellation import snap
        win = self._win(size=(640, 360))
        a, b = QPixmap(640, 360), QPixmap(640, 360)
        for k in range(12):  # hornea todo antes de comparar
            win.set_snapshot(snap(1.0 + 0.016 * k))
            win.render(a)
        now = time.monotonic()
        for pm, t in ((a, now), (b, now + 0.7)):  # solo el estilo (el acabado de la ventana lleva grano por reloj)
            q = QPainter(pm)
            arcade_view.paint(win, q, t, 640, 360)
            q.end()
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno) y barrido cruzando cambios de línea (§9)."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        self.times = {}
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                win.set_drop()
                for pos in (0.5, 0.9, 1.3):
                    for k in range(12):
                        win.set_snapshot(snap(pos + 0.016 * k))
                        win.render(pm)
                for rep in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.9 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                for rnd, acc in ((0, cold), (1, warm)):
                    mx = 0.0
                    for k in range(160):
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\narcade {setting}: tanda {best:.2f} ms, barrido frío {min(cold):.2f}, caliente {min(warm):.2f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

"""Láser: colores, haces, abanico del drop, cruce de líneas, palabra, pintura, tiempos y tildes."""
import math
import os
import time
import unittest

from brillomusical import arc, color, cubes, laser


class TestLaser(unittest.TestCase):
    def test_colores(self):
        covers = (((38, 30, 52), [(38, 30, 52)]), ((236, 228, 214), [(250, 250, 245)]),
                  ((255, 0, 170), [(255, 0, 170), (0, 220, 255)]), ((70, 160, 60), [(150, 170, 40)]),
                  ((128, 128, 128), []), ((10, 10, 10), [(250, 250, 250)]))
        for rgb, pal in covers:
            c1, c2, warm, live, duo = laser.tones(rgb, pal)
            back = laser.veil_tone(c1)
            self.assertGreaterEqual(color.contrast(live, back), 4.5)  # la que suena se lee
            self.assertGreaterEqual(color.contrast(duo, back), 4.5)
            sung = color.mix(back, color.mix(live, (255, 255, 255), 0.30), laser.SUNG)
            self.assertGreaterEqual(color.contrast(sung, back), 3.0)  # cantadas ≥ 3:1
            ghost = color.mix(back, color.mix(live, (255, 255, 255), 0.7), 0.4 + 0.6 * 0.6 * 0.5)
            self.assertGreaterEqual(color.contrast(ghost, back), 3.0)  # pendientes ≥ 3:1 (relleno 40 % + contorno)
            self.assertNotEqual(c1, c2)
            s = max(back) - min(back)
            self.assertLess(s, 70)  # el fondo no se tiñe entero
        self.assertEqual(laser.tones((128, 128, 128))[0], laser.RESERVE)  # gris: láser verde #00FF6A
        self.assertEqual(laser.dark_of(laser.tones((70, 160, 60))[0]), laser.COLD)  # verde: sin oliva

    def test_haces(self):
        lit_v = laser.lit_count(6, 0.4, 0.0, 0.0)
        lit_c = laser.lit_count(6, 0.8, 1.0, 0.0)
        self.assertEqual(round(lit_v), 3)  # estrofa: 6 en total
        self.assertEqual(lit_c, 6)  # estribillo: 12
        self.assertAlmostEqual(laser.lit_count(6, 0.8, 1.0, 1.0), 1.0)  # final: uno por proyector
        beams = laser.side_beams(3.0, 1280, 720, 6, 6)
        self.assertEqual(len(beams), 12)
        self.assertEqual(len(laser.side_beams(3.0, 1280, 720, 6, 3)), 6)
        self.assertEqual(beams, laser.side_beams(3.0, 1280, 720, 6, 6))  # en pausa quietos
        k = laser.kick(0.0, 1.0)
        self.assertAlmostEqual(abs(k), math.radians(4))  # golpe: 4°
        self.assertEqual(laser.kick(laser.KICK_T, 1.0), 0.0)
        self.assertEqual({math.copysign(1, laser.kick(0.0, t)) for t in (0.0, 0.14, 0.28, 0.42)}, {-1.0, 1.0})
        g = laser.side_beams(3.0, 1280, 720, 6, 6, gather=1.0)
        self.assertTrue(all(abs(a) < 0.08 for _, _, a, _, _ in g))  # drop: se cierran en vertical

    def test_abanico_jarre(self):
        self.assertEqual(laser.fan(-0.1, 1280, 720, 16, 640, 100), [])
        self.assertEqual(laser.fan(laser.FAN_T, 1280, 720, 16, 640, 100), [])
        closed = laser.fan(0.11, 1280, 720, 16, 640, 100)
        self.assertLess(max(abs(a) for _, _, a, _, _ in closed), 0.25)  # 0-0,12 s: casi uno vertical
        opened = laser.fan(0.40, 1280, 720, 16, 640, 100)
        self.assertEqual(len(opened), 16)
        angs = [a for _, _, a, _, _ in opened]
        self.assertGreater(max(angs) - min(angs), math.radians(100))  # abanico de ~120°
        conv = laser.fan(0.9, 1280, 720, 16, 640, 100)
        for x0, y0, a, _, _ in conv:  # cola: todos apuntan al punto por encima de la letra
            self.assertAlmostEqual(a, math.atan2(640 - x0, y0 - 100), delta=0.02)
        self.assertGreater(laser.glow_at(0.9), 0.9)
        flashes = [laser.flash(t / 60) for t in range(0, 90)]
        self.assertLessEqual(max(flashes), 0.18)  # fogonazo ≤ 0,18
        self.assertLessEqual(sum(1 for f in flashes if f), 2)  # ≤ 2 fotogramas

    def test_palabra(self):
        rest = laser.word(-1.0, 0.4)
        self.assertNotEqual(laser.word(-0.06, 0.4), rest)  # anticipación
        self.assertLess(laser.word(-0.06, 0.4)[0], 1.0)  # encoge antes de crecer
        sc, stroke, fill, cool = laser.word(0.05, 0.4)
        self.assertTrue(0 < stroke < 1 and fill == 0)  # primero el contorno
        self.assertEqual(laser.word(0.25, 0.4)[1:3], (1.0, 1.0))  # activa en ≤ 0,25 s
        self.assertEqual(laser.word(0.0, 0.4, light=True)[1], 1.0)  # Ligera: sin trazado
        self.assertEqual(laser.word(2.0, 0.4)[3], 1.0)  # se enfría a cantada
        gaps = [laser.enter(0.0, -1.0, i, 6) for i in range(6)]
        self.assertTrue(all(a >= b for a, b in zip(gaps, gaps[1:])))  # escalonado
        self.assertEqual(laser.enter(1.0, 0.0, 5, 6), 1.0)  # línea entera en ≤ 0,5 s

    def test_cruce(self):
        """Barrido de 10 ms: nunca dos líneas legibles ni un hueco; la vieja se aplasta."""
        times, ends = [0.0, 2.0, 3.0, 3.6], [1.9, 2.95, 3.6, 5.0]
        for k in range(0, 500):
            pos = k / 100
            old, new, a_old, a_new, _ = cubes.lines_at(times, ends, pos)
            self.assertFalse(a_old > 0.4 and a_new > 0.4)
            if new >= 0:
                self.assertGreater(max(a_old, a_new), 0.0)
            if old >= 0:
                sy, rw, ra = laser.squash(a_old)
                self.assertTrue(0 < sy <= 1 and 0 <= rw <= 1 and 0 <= ra <= 1)
        self.assertEqual(laser.squash(1.0)[0], 1.0)
        self.assertLess(laser.squash(0.01)[0], 0.1)
        self.assertGreater(arc.cross_start(1.9, 2.0), 1.9)

    def test_humo(self):
        self.assertEqual(laser.smoke(10.0, 0, 1280), laser.smoke(10.0, 0, 1280))
        self.assertNotEqual(laser.smoke(10.0, 0, 1280), laser.smoke(10.0, 1, 1280))
        self.assertTrue(all(0 <= laser.smoke(p, k, 1280) < 1280 for p in (0, 3.3, 999) for k in (0, 1)))
        self.assertTrue(all(0 < x < 1 and 0 < y < 0.35 for x, y in laser.heads(7.7)))


class TestLaserPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, pausa, cachés, tiempos y tildes."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("laser")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.05, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("laser", win.views)
            win.beat_t = win.drop_t = -1e9  # sin golpes recientes
            win.set_snapshot(dict(snap(1.05), playing=False))
            win.render(pm)
            a = pm.toImage()
            win.render(pm)
            self.assertEqual(a, pm.toImage())  # en pausa (y sin golpes) la imagen no cambia
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas: la contención con otros procesos solo suma
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            print(f"\nlaser {setting}: {best:.2f} ms")
            self.assertLess(best, 14 * FACTOR_CI)
            win.close()

    def test_barrido_sin_tirones(self):
        """Reproduciendo cada 16 ms y cruzando cambios de línea y un drop: 1.ª pasada < 25 ms, 2.ª < 14 ms."""
        from PySide6.QtGui import QPixmap
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win.set_lyrics("", MODEL)
            win._apply_style("laser")
            worst = []
            for rep in range(2):
                top = 0.0
                for k in range(150):
                    pos = 0.9 + k * 0.016
                    if k == 40:
                        win.set_drop()
                    win.set_snapshot(dict(snap(pos), playing=True))
                    t0 = time.perf_counter()
                    win.render(pm)
                    if k > 1 or rep:  # el primer fotograma hornea la sala (fuera del barrido)
                        top = max(top, (time.perf_counter() - t0) * 1000)
                worst.append(top)
            print(f"\nlaser {setting} barrido: {worst[0]:.1f} / {worst[1]:.1f} ms")
            self.assertLess(worst[0], 25 * FACTOR_CI)
            self.assertLess(worst[1], 14 * FACTOR_CI)
            win.close()

    def test_caches_acotadas(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings, snap
        pm = QPixmap(640, 360)
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("laser")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["laser"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 120)
        self.assertLessEqual(len(st["paths"]), 120)
        self.assertFalse(st["warm"])  # todas las capas horneadas, una por fotograma
        win.close()

    def test_tildes(self):
        from brillomusical import laser_view
        from tests.test_tildes import ink_rows
        st = {}
        for kind in ("ghost", "fill", "sung"):
            for light in (False, True):
                pm = laser_view._word(st, "ÁÉÍÓÚÑ", 100, kind, (255, 255, 255), light, 1.0)
                first, last, h = ink_rows(pm)
                self.assertGreater(first, 0, kind)
                self.assertLess(last, h - 1, kind)


if __name__ == "__main__":
    unittest.main()

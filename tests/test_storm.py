"""Tormenta: tonos, destellos, rayo, palabra (anticipación, entrada, enfriado), cruce, drop, tildes, Ligera y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, color, storm

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class TestStorm(unittest.TestCase):
    def test_tonos(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (20, 30, 90), (250, 240, 170)):
            for c in storm.tones(rgb):
                self.assertTrue(0.68 <= colorsys.rgb_to_hls(*(v / 255 for v in c))[1] <= 0.72, rgb)

    def test_maximo_tres_destellos_por_segundo(self):
        words = [(i, i * 0.07) for i in range(200)]
        times = [words[k][1] for k in sorted(storm.strikes(words))]
        self.assertTrue(times)
        for i in range(len(times) - 3):
            self.assertGreater(times[i + 3] - times[i], 1.0)
        self.assertLessEqual(len(storm.DROP_AT), 3)
        self.assertLess(storm.DROP_AT[-1], 0.3)

    def test_rayo_determinista_y_llega(self):
        a = storm.bolt(3, 100, 0, 200, 400)
        self.assertEqual(a, storm.bolt(3, 100, 0, 200, 400))
        self.assertEqual((a[0][0][0], a[0][0][-1]), ((100, 0), (200, 400)))
        self.assertGreater(len(a), 3)
        self.assertEqual((storm.arc(1)[0], storm.arc(1)[-1]), (0.0, 0.0))
        self.assertIsNone(storm.bolt_state(-0.1))
        self.assertIsNone(storm.bolt_state(storm.BOLT_LIFE))

    def test_palabra_se_enfria_y_linea_se_lava(self):
        self.assertEqual(storm.word(-1, 0.4), (storm.GHOST, 0.0))
        self.assertEqual(storm.word(0, 0.4), (1.0, 1.0))
        self.assertEqual(storm.word(5, 0.4), (storm.SUNG, 0.0))
        dy0, s0 = storm.wash(1.0)
        dy1, s1 = storm.wash(0.0)
        self.assertLess(dy0, dy1)  # la lluvia se la lleva hacia abajo
        self.assertGreater(s1, s0)
        self.assertLessEqual(storm.glow(0.09) * storm.BEAT_ALPHA, 0.15)

    def test_anticipacion_y_activacion(self):
        rest = (storm.word(-1, 0.4), storm.scale(-1, 0.4))
        pre = (storm.word(-0.06, 0.4), storm.scale(-0.06, 0.4))
        self.assertNotEqual(rest, pre)
        self.assertLess(pre[1], 1.0)  # se encoge antes de saltar
        self.assertAlmostEqual(storm.scale(0.25, 0.4), 1.02, places=2)  # activada en ≤ 0,25 s
        self.assertAlmostEqual(storm.scale(5, 0.4), 1.0, places=3)

    def test_entrada_escalonada(self):
        n = 6
        starts = []
        for i in range(n):  # primer instante en que cada palabra empieza a verse
            starts.append(next(k / 1000 for k in range(400) if storm.enter(k / 1000, i, n)[1] > 0.01))
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g >= 0 for g in gaps))
        self.assertNotEqual(round(gaps[0], 3), round(gaps[-1], 3))  # ola, no metrónomo
        self.assertGreater(storm.enter(0.30, n - 1, n)[1], 0.99)  # la línea entera en ≤ 0,30 s
        self.assertAlmostEqual(storm.enter(0, 0, n)[0], 0.2)  # sube 0,2 em

    def test_cruce(self):
        """Barriendo pos cada 10 ms: nunca dos líneas > 0,4 ni un hueco sin letra (alfas que pinta la vista)."""
        times = [0.0, 2.0, 2.4, 3.8, 20.0]
        ends = [1.95, 2.38, 3.7, 5.0, 22.0]
        xends = [min(e, times[k + 1] - storm.LEAVE) if k + 1 < len(times) else e for k, e in enumerate(ends)]
        for k in range(1, 2000):
            pos = k / 100
            old, new = arc.pair(times, xends, pos)
            if old < 0:
                continue
            a_old, a_new = arc.crossfade(pos, xends[old], times[new])
            if times[new] - xends[old] >= 12:
                continue  # instrumental: puede quedar sin letra
            vis_old = storm.SUNG * a_old * a_old
            self.assertFalse(vis_old > 0.4 and a_new > 0.4, pos)
            self.assertTrue(vis_old > 0.01 or a_new > 0.01 or storm.GHOST * a_new > 0.0, pos)
        # la vieja ya no se lee 50 ms después de que empiece la nueva
        a_old, _ = arc.crossfade(2.05, xends[0], times[1])
        self.assertLess(storm.SUNG * a_old * a_old, 0.02)

    def test_momento_firma(self):
        z = storm.signature(0.06)
        self.assertLess(z["rain"], 0.5)  # recogida: la lluvia se para
        self.assertEqual(z["flash"], 0.0)
        frames = [storm.signature(k / 60)["flash"] for k in range(int(storm.SIGN * 60))]
        self.assertLessEqual(max(frames), 0.18)
        self.assertLessEqual(sum(f > 0 for f in frames), 2)  # fogonazo de 2 fotogramas
        hit = storm.signature(0.3)
        self.assertEqual(hit["sil"], 1.0)  # silueta a contraluz
        self.assertLessEqual(max(storm.signature(k / 100)["lit"] for k in range(200)), 0.5)
        self.assertGreater(hit["back"], 0.5)
        self.assertEqual(storm.signature(storm.SIGN)["sil"], 0.0)  # todo vuelve a su sitio
        self.assertLessEqual(storm.FLASH_TOP, 0.18)

    def test_color(self):
        for rgb in ((236, 228, 214), (70, 160, 60), (255, 0, 170), (38, 30, 52), (128, 128, 128)):
            c1 = storm.tones(rgb)[0]
            night, steel, belly, light = storm.sky(c1)
            h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in steel))
            self.assertLess(s, 0.36, rgb)  # el cielo no se tiñe
            self.assertGreaterEqual(color.contrast(c1, storm.sky(c1)[0]), 4.5, rgb)
            self.assertGreaterEqual(color.contrast(storm.PEND, night), 4.5)

    def test_nubes_repiten(self):
        d = storm.clouds(1, 64, 16, 4)
        self.assertTrue(all(0 <= v <= 1 for row in d for v in row))
        self.assertLess(max(abs(row[0] - row[-1]) for row in d), 0.25)


class TestStormPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, cachés, tildes, pausa y tiempos."""

    def _win(self, setting, size=(1280, 720)):
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("storm")
        win.set_snapshot(snap(0.5))
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("storm")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("storm", win.views)
            win.set_snapshot(dict(snap(1.0), playing=False))
            win.render(pm)
            t0 = time.perf_counter()
            for _ in range(30):
                win.beat()
                win.render(pm)
            self.assertLess((time.perf_counter() - t0) / 30 * 1000, 14 * FACTOR_CI)  # ventana entera, con margen
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("storm")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["storm"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 90)
        self.assertLessEqual(len(st["bolts"]), 16)
        win.close()

    def test_tildes(self):
        from PySide6.QtWidgets import QApplication
        from brillomusical import storm_view
        QApplication.instance() or QApplication([])
        st = {}
        for px in (40, 90, 140):
            img = storm_view._word_pm(st, "ÁÉÍÓÚÑ", px, (255, 255, 255), 1.0).toImage()
            self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())), px)

    def test_ligera_sin_suavizado(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import storm_view
        win = self._win("light")
        pm = QPixmap(1280, 720)
        q = QPainter(pm)
        storm_view.paint(win, q, 1000.0, 1280, 720)
        self.assertFalse(q.renderHints() & QPainter.Antialiasing)
        self.assertFalse(q.renderHints() & QPainter.SmoothPixmapTransform)
        q.end()
        win.close()

    def test_pausa_quieta(self):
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
            print(f"\nstorm {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


class TestTormentaEscena(unittest.TestCase):
    def test_escena_sigue_la_cancion(self):
        verse, chorus, outro = storm.scene(0.2, 0, 0, 0, 0), storm.scene(0.8, 1, 0, 0, 0), storm.scene(0.3, 0, 0, 0, 1)
        self.assertLess(verse["rain"], chorus["rain"])
        self.assertEqual(verse["pour"], 0.0)  # llovizna
        self.assertEqual(chorus["pour"], 1.0)  # aguacero
        self.assertTrue(chorus["far_bolts"] and not verse["far_bolts"] and not outro["far_bolts"])
        self.assertEqual(outro["clear"], 1.0)  # se abre un claro
        self.assertGreater(chorus["speed"], verse["speed"])

    def test_relampago_trueno_y_deriva(self):
        self.assertEqual(storm.flash(-0.1), 0.0)
        self.assertLessEqual(max(storm.flash(t / 1000) for t in range(200)), storm.FLASH_TOP + 1e-9)
        self.assertEqual(storm.flash(0.2), 0.0)
        self.assertEqual(storm.shake(storm.SHAKE, 1), 0.0)
        self.assertLessEqual(max(abs(storm.shake(t / 100, 0.01)) for t in range(40)), 0.01)
        self.assertEqual(storm.advance(5.0, 10.0, 10.0, 2.0), 5.0)  # en pausa no avanza
        self.assertEqual(storm.advance(5.0, 10.0, 9.0, 2.0), 5.0)  # salto atrás: no retrocede
        self.assertAlmostEqual(storm.advance(5.0, 10.0, 60.0, 2.0), 5.2)  # salto adelante: acotado
        self.assertTrue(0 <= storm.beam(123.4) < 6.3)


if __name__ == "__main__":
    unittest.main()

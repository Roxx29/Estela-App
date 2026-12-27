"""Túnel: velocidad y salto, anillos, vuelo de la palabra, cruce, color, tildes, pintura, pausa y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import color, tunnel

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _hls(rgb):
    return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


class TestTunnel(unittest.TestCase):
    def test_velocidad(self):
        self.assertAlmostEqual(tunnel.speed(0, 9, 9), tunnel.SPEED_MIN)
        self.assertAlmostEqual(tunnel.speed(1, 9, 9), tunnel.SPEED_MAX)
        self.assertAlmostEqual(tunnel.speed(1, 0, 9), tunnel.SPEED_MAX * (1 + tunnel.KICK))  # golpe: +40 %
        self.assertAlmostEqual(tunnel.speed(1, tunnel.KICK_T, 9), tunnel.SPEED_MAX)
        self.assertEqual(tunnel.advance(1.0, 0.0, 1.2), 1.0)  # pausa
        self.assertEqual(tunnel.advance(1.0, 5.0, 1.2), 1.0)  # salto
        self.assertEqual(tunnel.advance(1.0, -0.1, 1.2), 1.0)  # vuelta atrás
        self.assertAlmostEqual(tunnel.advance(1.0, 0.05, 1.2), 1.06)

    def test_salto_al_hiperespacio(self):
        self.assertLess(tunnel.warp(0.11), 0.5)  # recogida: los anillos se frenan
        self.assertAlmostEqual(tunnel.warp(0.40), 4.0)  # impacto: ×4
        self.assertAlmostEqual(tunnel.warp(tunnel.WARP_T - 1e-6), 1.0, 3)  # cola: vuelve a ×1
        self.assertEqual(tunnel.warp(-1), 1.0)
        self.assertAlmostEqual(tunnel.squeeze(0.12), 0.9)  # se cierran un 10 %
        self.assertEqual(tunnel.squeeze(0.5), 1.0)
        self.assertEqual(tunnel.hyper(0.05), [])
        self.assertEqual(tunnel.hyper(tunnel.WARP_T), [])
        s = tunnel.hyper(0.40)
        self.assertEqual(len(s), tunnel.STREAKS)
        self.assertTrue(all(r0 < r1 for _, r0, r1, _ in s))
        self.assertGreater(max(r1 for _, _, r1, _ in s), 0.45)  # llegan a medio ancho
        self.assertGreater(min(r0 for _, r0, _, _ in tunnel.hyper(1.0)), 0.1)  # se encogen hacia fuera
        lit = [tunnel.flash(k / 60) for k in range(120)]
        self.assertLessEqual(max(lit), 0.18)  # fotosensibilidad
        self.assertLessEqual(sum(1 for f in lit if f), 2)
        self.assertEqual(tunnel.flare(0.0), 0.0)
        self.assertGreater(tunnel.flare(0.2), 0.9)

    def test_anillos(self):
        for phase in (0.0, 0.37, 11.9, 1234.5):
            rs = tunnel.rings(phase, tunnel.RINGS)
            self.assertEqual(len(rs), tunnel.RINGS)
            self.assertEqual(rs, sorted(rs))
            self.assertTrue(all(0 <= z < 1 and 0 <= a <= 1 for z, a, _ in rs))
        self.assertLess(tunnel.radius(0, 100), tunnel.radius(0.5, 100))
        self.assertAlmostEqual(tunnel.radius(1, 100), 100)
        self.assertEqual(len(tunnel.motes(0.3, 26)), 26)

    def test_vuelo_y_anticipacion(self):
        self.assertIsNone(tunnel.fly(-tunnel.LEAD - 0.01))
        k, s, a = tunnel.fly(-tunnel.LEAD)
        self.assertEqual((k, a), (0.0, 0.0))  # sale invisible del punto de fuga
        self.assertAlmostEqual(s, tunnel.START)
        self.assertIsNotNone(tunnel.fly(-0.06))  # anticipación: ya se mueve antes de sonar
        a, s = tunnel.pending(-0.06)
        self.assertGreater(a, tunnel.PEND)  # anticipación: se aviva y encoge antes de sonar
        self.assertLess(s, 1.0)
        self.assertEqual(tunnel.pending(-0.2), (tunnel.PEND, 1.0))
        self.assertEqual(tunnel.pending(-tunnel.LEAD + 0.5 * tunnel.FLY)[0], 0.0)  # una sola copia
        for t in range(-100, 200):  # nunca dos copias legibles a la vez
            self.assertFalse(tunnel.pending(t / 1000)[0] > 0.2 and tunnel.fly(t / 1000)[2] > 0.4, t)
        sizes = [tunnel.fly(t / 1000)[1] for t in range(-100, 400)]
        self.assertLess(max(sizes), 1.05)  # pasada ≤ 4 %
        self.assertGreater(max(sizes), 1.01)
        self.assertAlmostEqual(tunnel.fly(tunnel.FLY - tunnel.LEAD)[1], 1.0)
        self.assertLessEqual(tunnel.FLY - tunnel.LEAD, 0.25)  # activación ≤ 0,25 s
        self.assertEqual(tunnel.lit(0.2, 0.4), 1.0)
        self.assertEqual(tunnel.lit(5, 0.4), 0.0)
        self.assertEqual(tunnel.grow(1.0), 1.0)
        self.assertLessEqual(tunnel.grow(0.0), 1 + tunnel.EXIT_GROW + 1e-9)  # la vieja ya no sale gigante

    def test_cruce(self):
        """Barriendo pos cada 10 ms: nunca dos líneas > 0,4 ni un fotograma sin letra; la última se funde."""
        times, ends = [0.0, 2.0, 3.0, 20.0], [1.9, 2.95, 4.0, 22.0]
        for k in range(2300):
            pos = k / 100
            _, _, ao, an = tunnel.lines_at(times, ends, pos)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            if 0 <= pos < 22.5 and not 5.9 < pos < 19.9:
                self.assertGreater(max(ao, an), 0.05, pos)
        self.assertLess(tunnel.lines_at(times, ends, 26.0)[3], 0.01)

    def test_color(self):
        gray = _hls(tunnel.tone((128, 128, 128)))
        self.assertAlmostEqual(gray[0], _hls(tunnel.RESERVE)[0], 2)  # tono propio, no ámbar
        for cover in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40)):
            acc = tunnel.tone(cover)
            h, l, s = _hls(acc)
            self.assertGreaterEqual(l, 0.52 - 1e-3, cover)
            self.assertGreaterEqual(s, 0.6, cover)
            if 40 <= h * 360 <= 160:
                self.assertGreaterEqual(l, 0.58 - 1e-2, cover)  # verde: sin oliva
                self.assertEqual(tunnel.base(acc), tunnel.COLD)
            self.assertGreater(color.contrast((255, 255, 255), (0, 0, 0)), 4.5)
        self.assertGreater(_hls(tunnel.tone((120, 170, 40)))[0] * 360, 100)  # verde-amarillo → esmeralda


class TestTunnelPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, pausa, cachés y tiempos."""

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
        win._apply_style("tunnel")
        win.set_snapshot(snap(0.5))
        return win

    def test_tildes(self):
        from brillomusical import tunnel_view
        from tests.test_tildes import ink_rows
        for kind in ("live", "plain"):
            first, last, h = ink_rows(tunnel_view.word_pm({}, "ÁÉÍÓÚÑ", 100, kind, (230, 60, 60), 1.0))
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
            self.assertIn("tunnel", win.views)
            win.set_snapshot(dict(snap(1.3), playing=False))
            win.render(pm)
            phase = win.views["tunnel"]["phase"]
            win.render(pm)
            self.assertEqual(win.views["tunnel"]["phase"], phase)  # en pausa los anillos no avanzan
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("tunnel")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["tunnel"]
        self.assertLessEqual(len(st["lines"]), 7)
        self.assertLessEqual(len(st["pms"]), 121)
        win.close()

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        a, b = QPixmap(1280, 720), QPixmap(1280, 720)
        s = dict(snap(1.3), playing=False)
        for _ in range(12):  # capas secundarias horneadas
            win.set_snapshot(s)
            win.render(a)
        win.set_snapshot(s)
        win.render(a)
        win.set_snapshot(s)
        win.render(b)
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno, en pleno drop) y barrido cruzando un cambio de línea."""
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
            print(f"\ntunnel {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

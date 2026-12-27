"""Neón: color del tubo, encendido con anticipación, cruce de líneas, apagón del drop, reflejo y pintura."""
import colorsys
import os
import time
import unittest

from brillomusical import color, neon


def hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def paused_same(win, key, s):
    """Dos fotogramas del estilo con el mismo pos y otro reloj (sin golpes ni drop) son idénticos."""
    from PySide6.QtGui import QImage, QPainter
    from brillomusical import vistas
    win.drop_t = win.beat_t = -1e9
    win.set_snapshot(s)
    imgs = []
    for now in (100.0, 100.5):
        img = QImage(win.width(), win.height(), QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        vistas.state(win, key)["baked"] = 0
        __import__(f"brillomusical.{key}_view", fromlist=["paint"]).paint(win, p, now, win.width(), win.height())
        p.end()
        imgs.append(img)
    return imgs[0] == imgs[1]


class TestNeon(unittest.TestCase):
    def test_tubo_con_cinco_portadas(self):
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (128, 128, 128), (10, 10, 10)):
            h, l, s = hls(neon.tube(rgb))
            self.assertGreaterEqual(l, 0.55, rgb)
            self.assertLessEqual(l, 0.65, rgb)
            self.assertGreaterEqual(s, 0.85, rgb)
        self.assertAlmostEqual(hls(neon.tube((128, 128, 128)))[0], hls(neon.FALLBACK)[0], places=2)  # gris: rosa
        self.assertLess(abs(hls(neon.tube((250, 235, 60)))[0] * 360 - 41), 6)  # amarillo: ámbar de rótulo
        h, l, _ = hls(neon.tube((120, 170, 40)))  # verde-amarillo: esmeralda, nunca oliva
        self.assertGreater(h * 360, 100)
        self.assertAlmostEqual(l, 0.58, places=2)
        self.assertNotEqual(neon.accent((230, 60, 60)), neon.tube((230, 60, 60)))

    def test_cristal_apagado_legible(self):
        from brillomusical import neon_view
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (128, 128, 128)):
            tint = neon.tube(rgb)
            wall = neon_view.wall_rgb(tint)
            glass = color.mix(wall, color.mix(tint, (255, 255, 255), 0.4), neon.GLASS)
            self.assertGreaterEqual(color.contrast(glass, wall), 3.0, rgb)  # pendiente: ≥ 3:1
            self.assertGreaterEqual(color.contrast(color.mix(tint, (255, 255, 255), 0.85), wall), 7.0, rgb)  # núcleo

    def test_encendido_con_anticipacion(self):
        self.assertEqual(neon.brightness(-1, 0.5), neon.OFF)
        self.assertNotEqual(neon.brightness(-0.06, 0.5, False), neon.OFF)  # anticipación suave
        self.assertEqual(neon.brightness(-0.10, 0.5), neon.FLASH)  # dos destellos de 40 ms
        self.assertEqual(neon.brightness(-0.02, 0.5), neon.FLASH)
        self.assertLess(neon.brightness(-0.06, 0.5), 0.3)
        self.assertGreater(neon.brightness(0.1, 0.5), 0.99)  # activa en 0,1 s
        self.assertAlmostEqual(neon.brightness(0.75, 0.5), neon.SUNG)  # cantada: media luz en 0,25 s
        for tw in [i / 100 - 0.2 for i in range(150)]:
            for st in (True, False):
                b = neon.brightness(tw, 0.6, st)
                self.assertTrue(neon.OFF <= b <= 1.0, (tw, st))
        self.assertGreaterEqual(neon.brightness(0.05, 0.0), neon.FLASH)  # palabra de duración 0: sin fallo

    def test_un_tartamudeo_cada_035(self):
        starts = [i * 0.1 for i in range(20)]  # rap rápido
        on = [t for t, s in zip(starts, neon.stutters(starts)) if s]
        self.assertGreater(len(on), 1)
        self.assertTrue(all(b - a >= neon.GAP - 1e-9 for a, b in zip(on, on[1:])))
        self.assertEqual(neon.stutters([]), [])
        self.assertEqual(neon.stutters([1.0, 1.5], last=0.9), [False, True])

    def test_apagon_y_reencendido(self):
        self.assertEqual(neon.blackout(-1), 1.0)
        self.assertLess(neon.blackout(0.06), 1.0)  # recogida
        self.assertAlmostEqual(neon.blackout(0.119), 0.1, places=2)
        flicks = [neon.blackout(0.12 + k / 1000) > 0.5 for k in range(280)]
        self.assertEqual(sum(1 for a, b in zip(flicks, flicks[1:]) if b and not a) + flicks[0], 3)  # tres parpadeos
        self.assertEqual(neon.blackout(0.41), 1.0)
        self.assertAlmostEqual(neon.blackout(0.1, 0.5), 1 - 0.5 * (1 - neon.blackout(0.1)))  # drop repetido: mitad
        self.assertEqual(neon.relight(0.3), 0.0)
        self.assertEqual(neon.relight(0.5), 1.0)  # todas las palabras encendidas a la vez
        self.assertAlmostEqual(neon.relight(1.75), 0.0)
        self.assertAlmostEqual(neon.bloom_boost(0.5), 1.6)
        self.assertEqual(neon.bloom_boost(1.8), 1.0)
        self.assertIsNone(neon.sweep(0.3))
        xs = [neon.sweep(0.45 + k / 100)[0] for k in range(110)]
        self.assertEqual(xs, sorted(xs))  # de izquierda a derecha

    def test_cruce_de_lineas(self):
        self.assertEqual(neon.glass_out(1.0), 1.0)
        self.assertLessEqual(neon.glass_out(0.3), 0.1)  # el tubo se apaga de golpe
        self.assertAlmostEqual(neon.glass_out(0.0), 0.0)
        self.assertEqual(neon.cross_ends([0.0, 2.0, 5.0], [1.98, 3.0, 6.0]), [1.72, 3.0, 6.0])  # seguidas: antes
        for old_end, new_start in ((10.0, 10.0), (9.5, 10.0), (8.0, 10.0), (9.72, 10.0)):
            for k in range(-60, 60):
                pos = new_start + k * 0.01
                o, n = neon.alphas(pos, old_end, new_start)
                vis_o = neon.glass_out(o) if o < 1 else 1.0
                self.assertFalse(vis_o > 0.4 and n > 0.4, (old_end, pos))  # nunca dos legibles
                if pos > new_start + 0.12:
                    self.assertGreater(n, 0.99)
                if old_end <= new_start - 0.28 and pos >= new_start - 0.04:
                    self.assertGreater(n, 0.4, (old_end, pos))  # se ve el último destello de la anticipación
        o, n = neon.alphas(15.0, 10.0, 25.0)  # instrumental largo: la nueva no aparece 10 s antes
        self.assertEqual(n, 0.0)
        self.assertGreater(neon.alphas(24.9, 10.0, 25.0)[1], 0.5)
        self.assertAlmostEqual(neon.alphas(20.0, 10.0, 12.0, last_end=15.0)[1], 0.0)  # última línea: se apaga

    def test_filas(self):
        self.assertEqual(neon.rows([100] * 5, 10, 600), [[0, 1, 2, 3, 4]])
        r = neon.rows([100, 80, 120, 60, 90, 100, 70], 10, 600)
        self.assertEqual(len(r), 2)
        self.assertGreaterEqual(len(r[1]), 2)  # sin palabra huérfana abajo
        self.assertIsNone(neon.rows([700, 100], 10, 600))
        self.assertIsNone(neon.rows([700], 10, 600))

    def test_reflejo_y_zumbido(self):
        self.assertLessEqual(abs(neon.ripple(10, 1.0)), 2)
        self.assertLessEqual(abs(neon.ripple(10, 1.0, 0.0)), 6)
        calm = lambda y: abs(neon.ripple(y, 1.0, 0.2) - neon.ripple(y, 1.0))  # noqa: E731
        self.assertGreater(max(calm(y) for y in range(100, 140)), 1.0)  # la onda viaja hacia delante
        self.assertEqual(neon.buzz(3.0, 0.0), 1.0)
        self.assertEqual(neon.buzz(3.0, 1.0), 0.0)


class TestNeonPaint(unittest.TestCase):
    """Tildes, Alta y Ligera, cruce sin dos líneas, pausa, cachés y tiempos por fotograma."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def win(self, setting="high"):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(1280, 720)
        win.set_lyrics("", MODEL)
        win._apply_style("neon")
        return win

    def test_tildes(self):
        from brillomusical import neon_view
        from tests.test_tildes import ink_rows
        win = self.win()
        for pm in neon_view.word_pms(win, {}, "ÁÉÍÓÚÑ", 100, (255, 61, 154), force=True)[:3]:
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0)
            self.assertLess(last, h - 1)
        win.close()

    def test_pinta_cruza_y_mide(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self.win(setting)
            win.reserve_right(200)
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 8.0, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.set_drop()
            win.beat()
            win.set_snapshot(snap(1.3))
            win.render(pm)
            self.assertTrue(paused_same(win, "neon", snap(1.3)), setting)  # pausa: mismo dibujo
            runs = []
            for _ in range(5):  # el mínimo de 5 tandas: la contención solo suma
                t0 = time.perf_counter()
                for i in range(10):
                    win.beat()
                    win.set_snapshot(snap(0.5 + 0.25 * i))
                    win.render(pm)
                runs.append((time.perf_counter() - t0) / 10 * 1000)
            ms = min(runs)
            print(f"\nneón {setting}: {ms:.2f} ms/fotograma")
            self.assertLess(ms, 14 * FACTOR_CI, setting)
            for rnd in (25, 14):  # barrido cruzando un cambio de línea: 1.ª pasada (horneados) y 2.ª
                worst = 0.0
                for k in range(40):
                    s = dict(snap(2.6 + k * 0.016), playing=True, stamp=time.time())
                    win.set_snapshot(s)
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst = max(worst, (time.perf_counter() - t0) * 1000)
                print(f"neón {setting} barrido: {worst:.2f} ms máx.")
                self.assertLess(worst, rnd * FACTOR_CI, setting)
            st = win.views["neon"]
            self.assertLessEqual(len(st["pms"]), 120)
            win.close()

    def test_nunca_dos_lineas_legibles(self):
        from brillomusical import arc, neon_view
        win = self.win()
        times, ends = neon_view._ends(win, {})
        for k in range(0, 500):
            pos = k * 0.01
            old, new = arc.pair(times, ends, pos)
            if new < 0 or old < 0:
                continue
            o, n = neon.alphas(pos, ends[old], times[new])
            vis_o = neon.glass_out(o) if o < 1 else 1.0
            self.assertFalse(vis_o > 0.4 and n > 0.4, pos)
        win.close()

    def test_letrero_nunca_vacio(self):
        """Entre líneas (con una línea vacía en medio) el cristal apagado sigue al 25 % hasta que entra la nueva."""
        from unittest import mock
        from PySide6.QtGui import QImage, QPainter
        from brillomusical import neon_view
        from tests.test_constellation import snap, words
        win = self.win()
        w0 = words(0.0, "uno dos tres".split())
        win.set_lyrics("", [{"t": 0.0, "end": w0[-1][1], "agent": "v1", "words": w0},
                            {"t": 1.6, "end": 1.6, "agent": None, "words": []},
                            {"t": 2.4, "end": 3.4, "agent": "v1", "words": words(2.4, "cuatro cinco".split())}])
        seen, real = [], neon_view._draw_line

        def spy(win_, st, p, L, lv, vis, enter, *a):
            ghost = a[-1] if len(a) >= 6 else 0.0
            seen.append(max(neon.GLASS * ghost, vis * sum(enter) / len(enter)))
            return real(win_, st, p, L, lv, vis, enter, *a)
        img = QImage(win.width(), win.height(), QImage.Format_ARGB32_Premultiplied)
        with mock.patch.object(neon_view, "_draw_line", spy):
            for k in range(100, 260, 2):
                pos = k / 100
                s = dict(snap(pos), playing=False)
                win.set_snapshot(s)
                seen.clear()
                p = QPainter(img)
                neon_view.paint(win, p, 100.0 + pos, win.width(), win.height())
                p.end()
                self.assertGreaterEqual(min(1.0, sum(seen)), neon.GHOST - 1e-6, pos)  # vieja apagada + nueva encendiéndose
        win.close()


if __name__ == "__main__":
    unittest.main()

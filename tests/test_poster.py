"""Cartel: color sin oliva ni vibración, círculo que no toca la palabra, máscara, anticipación, escalonado, drop
«Saul Bass», tildes, pausa, cachés con tope y tiempos por fotograma (Alta y Ligera, con cambio de línea)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, poster

LINES = [[(0.0, "yo", False), (0.4, "te", False), (1.6, "(oh)", True)],
         [(1.0, "y", False), (1.4, "yo", False)],
         []]
COVERS = ((230, 60, 60), (20, 30, 80), (250, 240, 160), (128, 128, 128), (0, 0, 0), (255, 255, 255),
          (38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40), (120, 0, 40))


def _hls(rgb):
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return h * 360, l, s


class TestPoster(unittest.TestCase):
    def test_paleta(self):
        for rgb in COVERS:
            bg, ink, acc, sec = poster.palette(rgb)
            self.assertIn(ink, ((0, 0, 0), (255, 255, 255)))
            self.assertGreaterEqual(color.contrast(bg, ink), 4.5, rgb)  # la línea pequeña también se lee
            self.assertGreaterEqual(abs(poster.lstar(acc) - poster.lstar(bg)), 30, rgb)  # el círculo no vibra
            self.assertGreaterEqual(color.contrast(sec, ink), 3.0, rgb)  # el pie se lee sobre la forma del estribillo
            for c in (bg, acc, sec):  # sin oliva: verdes y amarillos nunca oscuros
                h, l, s = _hls(c)
                if 40 <= h <= 160 and s > 0.25:
                    self.assertGreaterEqual(l, 0.42, (rgb, c))
        self.assertEqual(poster.base((128, 128, 128)), poster.RESERVE)  # gris: rojo propio del cartel
        self.assertEqual(poster.base((230, 60, 60)), (230, 60, 60))
        dark, lite = poster.tones(*poster.palette((230, 60, 60))[:2])
        self.assertNotEqual(dark, lite)

    def test_circulo_no_toca_la_palabra(self):
        h, left, right = 720, 80, 1200
        box = (80, 300, 500, 560)
        for sd in range(0, 10 ** 6, 9973):
            c = poster.circle(sd)
            self.assertEqual(poster.circle(sd), c)
            cx, cy, r = poster.place(c, box, left, right, h)
            self.assertLessEqual(r, 0.11 * h)
            self.assertTrue(left - 1e-6 <= cx - r and cx + r <= right + 1e-6)
            gap = poster.CLEAR * h - 1e-6
            self.assertTrue(cx + r <= box[0] - gap or cx - r >= box[2] + gap
                            or cy + r <= box[1] - gap or cy - r >= box[3] + gap, sd)
        wide = (80, 300, 1200, 560)  # palabra a todo el ancho: el círculo sube encima
        cx, cy, r = poster.place((6, 0.5, 0.2), wide, left, right, h)
        self.assertLessEqual(cy + r, 300 - poster.CLEAR * h + 1e-6)
        self.assertGreaterEqual(cy - r, poster.TOP * h - 1e-6)

    def test_mascara_y_anticipacion(self):
        self.assertEqual(poster.enter(0), 0)
        self.assertEqual(poster.enter(poster.ENTER), 1)
        self.assertGreater(poster.enter(0.05), 0.6)  # arranca ya (out_quint)
        for i in range(30):  # la que sale va siempre por delante: nunca pisa a la que entra
            self.assertGreaterEqual(poster.leave(i / 100), poster.enter(i / 100))
        self.assertLess(poster.EXIT, poster.ENTER)
        self.assertEqual(poster.antic(1.0, 2.0), 0)  # reposo
        self.assertGreater(poster.antic(2.0 - 0.06, 2.0), 0.2)  # 60 ms antes ya se mueve
        self.assertEqual(poster.antic(2.0, 2.0), 0)
        self.assertEqual(poster.antic(5.0, None), 0)

    def test_escalonado(self):
        d = poster.letter_delays(8, 2.0)
        self.assertEqual(d[0], 0)
        self.assertLessEqual(d[-1], 0.18 + 1e-9)
        gaps = [b - a for a, b in zip(d, d[1:])]
        self.assertTrue(all(g >= 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # ola, no metrónomo
        self.assertLessEqual(poster.letter_delays(8, 0.1)[-1], 0.05 + 1e-9)  # palabra corta: como mucho media
        self.assertEqual(poster.letter_delays(1, 1.0), [0.0])
        w = poster.word_delays(5)
        self.assertLessEqual(w[-1], 0.24 + 1e-9)
        self.assertGreater(w[1] - w[0], w[-1] - w[-2])

    def test_drop_saul_bass(self):
        self.assertIsNone(poster.bar(0.05, 0, 4))  # recogida: aún no hay bloques
        self.assertAlmostEqual(poster.circle_drop(poster.GATHER), 0.85)  # el círculo se encoge
        self.assertGreater(max(poster.circle_drop(t / 100) for t in range(12, 80)), 1.03)  # y vuelve pasándose
        self.assertAlmostEqual(poster.circle_drop(2.5), 1.0)
        self.assertGreater(poster.circle_drop(poster.GATHER, 0.5), 0.9)  # drop repetido: mitad de fuerza
        for i in range(4):
            self.assertAlmostEqual(poster.bar(0.9, i, 4), 0.0, places=3)  # cartel compuesto
            f = poster.bar(poster.GATHER + 0.05 + 0.18, i, 4)
            self.assertTrue(f is None or f < 0)  # entran desde un lado…
            g = poster.bar(poster.HOLD + 0.2, i, 4)
            self.assertTrue(g is None or g > 0)  # …y salen por el otro
        seen = [t / 100 for t in range(0, 250) if any(poster.bar(t / 100, i, 4) is not None for i in range(4))]
        self.assertGreaterEqual(seen[-1], 1.2)
        self.assertLessEqual(seen[-1], 1.8)  # firma de 1,2-1,8 s
        self.assertTrue(all(poster.bars_on(t) for t in seen))
        self.assertGreater(poster.gather(0.1), 0)
        self.assertEqual(poster.gather(0.5), 0)

    def test_formas_por_linea(self):
        a, b = poster.blocks(3), poster.blocks(4)
        self.assertEqual(poster.blocks(3), a)
        self.assertEqual(poster.blend_blocks(a, b, 0), a)
        r, pie = poster.blend_blocks(a, b, 1)
        self.assertEqual(r, b[0])
        self.assertAlmostEqual(pie[3] % 360, b[1][3] % 360)
        self.assertEqual(poster.last_fade(10.0, 10.0), 1)
        self.assertEqual(poster.last_fade(13.0, 10.0), 0)

    def test_palabra_grande(self):
        flat = poster.flatten(LINES)
        self.assertEqual(poster.cursor(flat, -1), (None, None))
        self.assertEqual(poster.cursor(flat, 0.1), ((0, 0), None))
        self.assertEqual(poster.cursor(flat, 1.1), ((1, 0), (0, 1)))  # dúo: lo último que se cantó, no la línea
        self.assertEqual(poster.cursor(flat, 9), ((1, 1), (1, 0)))  # el coro no va en grande
        self.assertEqual(poster.cursor([], 3), (None, None))
        self.assertEqual(poster.next_start(flat, 0.1), 0.4)
        self.assertIsNone(poster.next_start(flat, 9))
        self.assertEqual(poster.progress(flat, -1), 0)
        self.assertAlmostEqual(poster.progress(flat, 0.2), 0.5)
        self.assertEqual(poster.progress(flat, 99), 1)
        cols, cw, gut, left, right = poster.grid(1280, 720, 300)
        self.assertAlmostEqual(left, poster.MARGIN * 980)
        self.assertAlmostEqual(cols[poster.COLS] - gut, right)


class TestPosterPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, model):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(1280, 720)
        win.set_lyrics("", model)
        win._apply_style("poster")
        return win

    def test_tildes(self):
        from brillomusical import poster_view
        from tests.test_tildes import ink_rows

        class Win:
            def devicePixelRatioF(self):
                return 1.0
        for kind in ("black", "bold"):
            pm = poster_view._bake(Win(), {}, "ÁÉÍÓÚÑ", kind, 100, (0, 0, 0))[0]
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0, kind)  # la fila 0 es transparente: la tilde no se corta
            self.assertLess(last, h - 1, kind)

    def test_pinta_pausa_y_tiempos(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import poster_view
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting, MODEL)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (-1.0, 0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 10.0, 14.1, 30.0):  # incluye instrumental y final
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("poster", win.views)
            win.drop_t = win.beat_t = -1e9  # pausa: mismo pos, sin golpes ni drop → mismo fotograma (sin el grano común)
            win.set_snapshot(dict(snap(1.3), playing=False))
            shots = []
            for now in (time.monotonic(), time.monotonic() + 0.7):
                q = QPainter(pm)
                poster_view.paint(win, q, now, 1280, 720)
                q.end()
                shots.append(pm.toImage())
            self.assertEqual(shots[0], shots[1], setting)
            best = 1e9
            for _ in range(5):  # el mínimo de 5 tandas (la contención de otros procesos solo suma)
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            for rep, top in ((0, 25), (1, 14)):  # barrido reproduciendo que cruza un cambio de línea
                worst = 0.0
                for k in range(70):
                    win.set_snapshot(dict(snap(0.6 + k * 0.016), playing=False))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst = max(worst, (time.perf_counter() - t0) * 1000)
                self.assertLess(worst, top * FACTOR_CI, (setting, rep))
            win.close()

    def test_cache_con_tope(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import poster_view
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        model = [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"Á{i}x{j}", j == 2)
                            for j in range(4)]} for i in range(40)]
        win = self._win("high", model)
        win.resize(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["poster"]
        self.assertLessEqual(len(st["pms"]), poster_view.CACHE)
        self.assertLessEqual(len(st["giant"]), 3)
        self.assertLessEqual(len(st["lines"]), 12)
        win.close()


if __name__ == "__main__":
    unittest.main()

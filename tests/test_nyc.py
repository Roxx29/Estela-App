import colorsys
import os
import random
import time
import unittest

from brillomusical import nyc


def words(rnd, n):
    return [(rnd.uniform(1.2, 6.0), rnd.uniform(0.1, 1.5), rnd.randint(1, 10)) for _ in range(n)]


class TestNyc(unittest.TestCase):
    def test_sin_solapes_y_determinista(self):
        rnd = random.Random(1)
        for seed in range(200):
            ws = words(rnd, rnd.randint(1, 14))
            rects = nyc.place(ws, seed)
            self.assertEqual(rects, nyc.place(ws, seed))
            self.assertEqual(len(rects), len(ws))
            for i, a in enumerate(rects):
                for b in rects[:i]:
                    sep = (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])
                    self.assertTrue(sep, (seed, a, b))
            self.assertFalse(rects[-1][4])  # la del zoom nunca va vertical

    def test_primera_con_alto_fijo(self):
        rects = nyc.place([(3.0, 0.5, 6), (2.0, 0.3, 4)], 7, first=1.4)
        self.assertEqual(rects[0][3], 1.4)

    def test_camara_continua_y_enlaza_con_la_siguiente(self):
        ws = words(random.Random(3), 6)
        rects = nyc.place(ws, 5)
        t_next = 14.0
        prev = None
        starts = [10.0, 10.1, 10.2, 10.6, 11.5, 12.0]  # palabras más rápidas que el movimiento de cámara
        for i in range(0, 5000):
            pos = 9.5 + i * 0.001
            cx, cy, sc, _ = nyc.camera(pos, starts, rects, t_next, 1600, 900)
            if prev:
                self.assertLess(abs(sc - prev[2]) / prev[2], 0.02)  # sin saltos de zoom entre muestras de 1 ms
                self.assertLess(abs(cx - prev[0]) + abs(cy - prev[1]), 0.2)  # un salto sería de varias unidades
            prev = (cx, cy, sc)
        end = nyc.camera(t_next - 1e-9, starts, rects, t_next, 1600, 900)
        nxt = nyc.frame(rects[-1:], 1600, 900)
        for a, b in zip(end[:3], nxt):
            self.assertAlmostEqual(a, b, places=3)  # al empezar la línea siguiente, el mismo plano
        self.assertLess(end[3], 0.01)  # las demás ya se han apagado

    def test_zoom_aunque_la_ultima_llegue_tarde(self):
        rects = nyc.place(words(random.Random(4), 4), 2)
        starts, t_next = [10.0, 10.2, 10.4, 10.9], 11.0  # la última, 0,1 s antes de la línea siguiente
        end = nyc.camera(t_next - 1e-9, starts, rects, t_next, 1600, 900)
        for a, b in zip(end[:3], nyc.frame(rects[-1:], 1600, 900)):
            self.assertAlmostEqual(a, b, places=3)

    def test_paso_entre_lineas_continuo(self):
        # al acabar una línea entra ×8 en la placa; la siguiente empieza en ×8 y sale: sin salto en la frontera
        self.assertAlmostEqual(nyc.dive(5.0, 2.0, 5.0), nyc.DIVE_MAX)
        self.assertAlmostEqual(nyc.dive(5.0, 5.0, 9.0), nyc.DIVE_MAX)
        self.assertAlmostEqual(nyc.dive(3.5, 2.0, 5.0), 1.0)
        prev = None
        for i in range(2000):
            pos = 4.0 + i * 0.001
            m = nyc.dive(pos, 2.0 if pos <= 5.0 else 5.0, 5.0 if pos <= 5.0 else 9.0)
            if prev:
                self.assertLess(abs(m - prev) / prev, 0.03)
            prev = m

    def test_coro_entre_parentesis_pequeno(self):
        rects = nyc.place([(3.0, 0.5, 5), (3.0, 0.5, 5), (2.0, 0.5, 4, True)], 1)
        self.assertLess(rects[2][3], rects[1][3])  # «(OH)» al final: ni protagonista ni la mayor

    def test_zoom_final_a_la_ultima_que_no_es_coro(self):
        self.assertEqual(nyc.hero([False, False, True, False, True, True]), 3)
        self.assertEqual(nyc.hero([False, True, True]), 2)  # todas coro: la última
        self.assertEqual(nyc.hero([False]), 0)
        rects = nyc.place([(3.0, 0.5, 5), (3.0, 0.5, 5), (2.0, 0.5, 4, True)], 1)
        starts, t_next = [10.0, 10.3, 10.6], 12.0
        end = nyc.camera(t_next - 1e-9, starts, rects, t_next, 1600, 900, 1)
        for a, b in zip(end[:3], nyc.frame(rects[1:2], 1600, 900)):
            self.assertAlmostEqual(a, b, places=3)

    def test_tamanos_y_metro(self):
        self.assertLess(nyc.size(2, 1.0), nyc.size(6, 0.2))  # "me", "por": pequeñas
        self.assertEqual(nyc.mta((240, 240, 240)), (252, 204, 10))  # gris: amarillo taxi
        self.assertEqual(nyc.mta((10, 60, 200)), (0, 57, 166))
        self.assertEqual(nyc.mta((230, 30, 40)), (238, 53, 46))

    def test_acento_con_cinco_portadas(self):
        hls = lambda c: colorsys.rgb_to_hls(*(v / 255 for v in c))  # noqa: E731
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (128, 128, 128), (5, 5, 5)):
            h, l, s = hls(nyc.tone(rgb))
            self.assertTrue(0.52 <= l <= 0.65 and s >= 0.6, rgb)
        self.assertAlmostEqual(hls(nyc.tone((128, 128, 128)))[0], hls(nyc.FALLBACK)[0], places=2)  # gris: rojo spray
        self.assertLess(hls(nyc.tone((240, 220, 40)))[0] * 360, 45)  # amarillo: gira hacia naranja
        h, l, _ = hls(nyc.tone((120, 170, 40)))  # verde-amarillo: esmeralda, nunca oliva
        self.assertGreater(h * 360, 100)
        self.assertGreaterEqual(l, 0.55)
        self.assertAlmostEqual(hls(nyc.tone((255, 0, 170)))[2], 0.85, places=2)  # saturada: S 0,85

    def test_bloque_entra_y_se_apaga(self):
        self.assertEqual(nyc.block_alpha(11.0, 10.0, 12.0, 14.0), 1.0)
        self.assertLess(nyc.block_alpha(10.05, 10.0, 12.0, 14.0, gap_before=True), 1.0)  # tras un instrumental
        self.assertEqual(nyc.block_alpha(10.3, 10.0, 12.0, 14.0, gap_before=True), 1.0)
        self.assertEqual(nyc.block_alpha(12.5, 10.0, 12.0, None), 1.0)  # última línea: se queda 1 s
        self.assertAlmostEqual(nyc.block_alpha(14.9, 10.0, 12.0, None), 0.0)  # y se funde en 1,8 s
        self.assertAlmostEqual(nyc.block_alpha(14.9, 10.0, 12.0, 30.0), 0.0)  # instrumental de ≥ 12 s

    def test_tag_con_chorretones(self):
        self.assertEqual(nyc.gather(-1), 1.0)
        self.assertAlmostEqual(nyc.gather(0.12), 0.4)  # recogida: ventanas al 40 %
        self.assertEqual(nyc.gather(0.3), 1.0)
        self.assertEqual(nyc.spray(0.1), (0.0, 0.0))
        self.assertGreater(nyc.spray(0.3)[1], 0.9)  # en la foto de los 0,30 s se ve
        self.assertEqual(nyc.spray(1.7), (0.0, 0.0))
        for i in range(5):
            ls = [nyc.drip(k / 50, i) for k in range(100)]
            self.assertEqual(ls, sorted(ls))  # bajan sin volver
            self.assertEqual(nyc.drip(0.12, i), 0.0)
            self.assertAlmostEqual(nyc.drip(1.5, i), 1.0)
        self.assertEqual(nyc.drip_alpha(1.5), 1.0)
        self.assertEqual(nyc.drip_alpha(3.1), 0.0)
        self.assertEqual(nyc.wave(0.39), 0.0)
        self.assertGreater(nyc.wave(0.7), 640)  # la ola llega al borde de 1280 px en 0,26 s
        self.assertEqual(nyc.hold(2.0), 1.0)
        self.assertEqual(nyc.hold(3.7), 0.0)


    def test_fondos(self):
        self.assertEqual([nyc.next_bg(b) for b in nyc.BGS], ["cover", "city", "asphalt"])
        self.assertEqual(nyc.next_bg("raro"), "asphalt")


class TestNycPaint(unittest.TestCase):
    """Tildes, fondos propios (B), Alta y Ligera, pausa, salida de la línea, cachés y tiempos por fotograma."""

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
        win._apply_style("nyc")
        return win

    def test_tildes(self):
        from brillomusical import nyc_view
        from tests.test_tildes import ink_rows
        win = self.win()
        pm = nyc_view.word_pm(win, {}, "ÁÉÍÓÚÑ", 100, force=True)[0]
        first, last, h = ink_rows(pm)
        self.assertGreater(first, 0)
        self.assertLess(last, h - 1)
        win.close()

    def test_fondos_propios(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self.win()
        pm = QPixmap(1280, 720)
        seen = []
        for _ in range(3):  # B: asfalto → portada → ciudad → asfalto, y cada uno se pinta
            win.cycle("bg")
            seen.append(win.nyc_bg)
            for pos in (0.5, 0.6, 0.7, 0.8):
                win.set_snapshot(snap(pos))
                win.render(pm)
        self.assertEqual(seen, ["cover", "city", "asphalt"])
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
            for pos in (1.3, 1.35, 1.4):
                win.set_snapshot(snap(pos))
                win.render(pm)
            from tests.test_neon import paused_same
            self.assertTrue(paused_same(win, "nyc", snap(1.3)), setting)  # pausa: mismo dibujo
            runs = []
            for _ in range(5):  # el mínimo de 5 tandas: la contención solo suma
                t0 = time.perf_counter()
                for i in range(10):
                    win.beat()
                    win.set_snapshot(snap(0.5 + 0.25 * i))
                    win.render(pm)
                runs.append((time.perf_counter() - t0) / 10 * 1000)
            ms = min(runs)
            print(f"\nNueva York {setting}: {ms:.2f} ms/fotograma")
            self.assertLess(ms, 14 * FACTOR_CI, setting)
            for lim in (25, 14):  # barrido cruzando un cambio de línea: 1.ª pasada (horneados) y 2.ª
                worst = 0.0
                for k in range(40):
                    win.set_snapshot(dict(snap(2.6 + k * 0.016), playing=True, stamp=time.time()))
                    t0 = time.perf_counter()
                    win.render(pm)
                    worst = max(worst, (time.perf_counter() - t0) * 1000)
                print(f"Nueva York {setting} barrido: {worst:.2f} ms máx.")
                self.assertLess(worst, lim * FACTOR_CI, setting)
            self.assertLessEqual(len(win.views["nyc"]["pms"]), 90)
            win.close()

    def test_salida_de_la_linea(self):
        """Antes de la línea siguiente el bloque entero (protagonista incluida) ya no se lee."""
        from brillomusical import arc
        ws = words(random.Random(3), 5)
        rects = nyc.place(ws, 5)
        starts = [10.0, 10.3, 10.6, 11.0, 11.4]
        for end, t_next in ((11.9, 12.0), (11.6, 13.0)):
            for k in range(0, 400):
                pos = 10.0 + k * 0.01
                if pos >= t_next:
                    break
                others = nyc.camera(pos, starts, rects, t_next, 1600, 900)[3]
                fade = min(others, arc.crossfade(pos, end, t_next)[0])
                if pos >= t_next - 0.03:
                    self.assertLess(fade, 0.2, (end, pos))  # la vieja ya no se lee


if __name__ == "__main__":
    unittest.main()

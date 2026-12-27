"""Jardín: tonos, tallo y flor, palabra (anticipación, subida, enfriado), entrada escalonada, cruce, momento firma
(floración en ola y río de pétalos), tildes, pausa, cachés y tiempos en Alta y Ligera."""
import colorsys
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from brillomusical import color, cubes, garden  # noqa: E402


def _hls(rgb):
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return h * 360, l, s


class TestGarden(unittest.TestCase):
    def test_tonos(self):
        for cover in ((128, 128, 128), (0, 0, 0), (255, 255, 255)):  # sin color: rosa jardín
            deg, _, _ = _hls(garden.tones(cover)[0])
            self.assertAlmostEqual(deg, _hls(garden.RESERVE)[0], delta=2)
        covers = {"oscura": (38, 30, 52), "clara": (236, 228, 214), "saturada": (255, 0, 170),
                  "verde": (70, 160, 60), "amarilla": (150, 170, 40), "azul": (30, 60, 200)}
        for name, cover in covers.items():
            for c in garden.tones(cover):
                deg, l, s = _hls(c)
                self.assertTrue(0.52 <= l <= 0.70 and s >= 0.6, name)
                self.assertFalse(50 <= deg < 155, name)  # nada de oliva ni de verde sobre la hierba
            hot = color.mix((255, 233, 150), garden.tones(cover)[0], 0.12)
            self.assertGreaterEqual(color.contrast(hot, (6, 6, 20)), 4.5, name)
        self.assertLess(_hls(garden.tones(covers["clara"])[0])[0], 36)  # clara: hacia naranja, no ocre

    def test_tallo_y_flor(self):
        self.assertEqual(garden.stem(-1), 0.0)
        self.assertEqual(garden.stem(garden.GROW), 1.0)
        self.assertEqual(garden.bloom(0.05, 0.4), (0.0, 0.0))
        self.assertGreater(garden.bloom(0.6, 1.0)[1], garden.bloom(3.0, 1.0)[1])  # la que suena abre más
        self.assertAlmostEqual(garden.bloom(3.0, 1.0)[1], 1.0)

    def test_palabra(self):
        rest = garden.word(-1, 0.4)
        self.assertEqual(rest, (0.0, garden.PENDING, 1.0))
        pre = garden.word(-0.06, 0.4)
        self.assertNotEqual(pre, rest)  # anticipación
        self.assertGreater(pre[0], 0)  # se agacha antes de subir
        self.assertLess(pre[2], 1)
        self.assertNotEqual(garden.word(-0.04, 0.1), rest)  # palabra corta: 60 ms
        self.assertEqual(garden.word(-0.08, 0.1), rest)
        dy, a, k = garden.word(0.25, 1.0)
        self.assertAlmostEqual(dy, -garden.RISE, delta=0.01)  # sube 0,2 em en ≤ 0,25 s
        self.assertEqual(a, 1.0)
        self.assertAlmostEqual(k, 1.02, delta=0.005)
        self.assertEqual(garden.word(0.10, 1.0)[1], 1.0)  # color de activa en 0,1 s
        dy, a, k = garden.word(1.3, 1.0)
        self.assertEqual((dy, a, k), (0.0, garden.SUNG, 1.0))  # vuelve a la fila y se enfría

    def test_entrada_escalonada(self):
        n = 6
        starts = []
        for i in range(n):
            t = next(k / 1000 for k in range(1000) if garden.entry(k / 1000, i, n)[0] > 0)
            starts.append(t)
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan: ola, no metrónomo
        self.assertLessEqual(starts[-1], 0.31)
        self.assertEqual(garden.entry(0.6, n - 1, n), (1.0, 0.0))
        self.assertLess(garden.entry(0.05, 0, n)[1], 0.35)  # desplazamiento ≤ 0,35 em
        self.assertAlmostEqual(garden.leave(1.0), 0.0)
        self.assertAlmostEqual(garden.leave(0.0), -0.15)

    def test_cruce(self):
        """Barrido de 10 ms: nunca dos líneas legibles a la vez ni un hueco sin letra."""
        times = [0.0, 2.0, 3.8, 6.0, 8.0]
        ends = [1.9, 3.6, 5.4, 7.9, 9.8]
        prev = None
        empty = 0
        for k in range(0, 950):
            pos = k / 100
            old, new, a_old, a_new, t_in = cubes.lines_at(times, ends, pos)
            vis_new = a_new * max(garden.entry(pos - t_in, 0, 5)[0], 0.0)
            self.assertFalse(a_old > 0.4 and vis_new > 0.4, pos)
            if new != prev and prev is not None:
                empty = 0
            empty = empty + 1 if max(a_old, vis_new) < 0.02 and pos > 0.4 else 0
            self.assertLessEqual(empty, 2, pos)
            prev = new

    def test_petalos_y_balanceo(self):
        self.assertIsNone(garden.petal(-0.1, 0, 1))
        self.assertIsNone(garden.petal(garden.LEAVE, 0, 1))
        self.assertGreater(garden.petal(0.55, 0, 1)[0], garden.petal(0.05, 0, 1)[0])  # el viento los lleva
        self.assertLess(abs(garden.sway(0, 1.4, 0) - garden.sway(0, 9, 0)), 0.02)  # amortiguado
        self.assertIsNone(garden.kiss(-0.01))
        self.assertGreater(garden.kiss(0.4)[0], garden.kiss(0.1)[0])  # el pétalo sube hacia la palabra
        self.assertIsNone(garden.kiss(0.5))

    def test_momento_firma(self):
        self.assertEqual(garden.drop_wave(None, 0), (1.0, 0.0))
        self.assertLess(garden.drop_wave(0.06, 0)[0], 1.0)  # recogida: se cierran
        self.assertAlmostEqual(garden.drop_wave(0.119, 300)[0], 0.0, delta=0.01)
        near, far = garden.drop_wave(0.25, 50)[0], garden.drop_wave(0.25, 500)[0]
        self.assertGreater(near, far)  # ola desde el centro
        self.assertEqual(garden.drop_wave(1.2, 640)[0], 1.0)
        self.assertGreater(garden.drop_wave(0.4, 100)[1], 0.2)  # estirón al florecer
        self.assertEqual(garden.drop_wave(garden.DROP_LIFE, 0), (1.0, 0.0))
        frames = [garden.drop_light(k / 60)[1] for k in range(120)]
        self.assertLessEqual(max(frames), 0.18)
        self.assertLessEqual(sum(f > 0 for f in frames), 2)
        self.assertGreater(garden.drop_light(0.1)[0], 0.1)  # la escena baja de luz antes del impacto
        for age, lo in ((0.6, 20), (1.0, 30)):
            pts = [garden.river(k, age) for k in range(garden.RIVER)]
            pts = [m for m in pts if m]
            self.assertGreater(len(pts), lo)
            self.assertTrue(all(0.58 < y < 0.82 for _, y, _, _ in pts))  # banda bajo la letra
            self.assertGreater(max(y for _, y, _, _ in pts) - min(y for _, y, _, _ in pts), 0.08)  # banda, no fila
        self.assertGreater(garden.river(3, 1.1)[0], garden.river(3, 0.9)[0])  # de izquierda a derecha
        self.assertFalse(any(garden.river(k, 1.7) for k in range(garden.RIVER)))
        flowers = garden.margin_flowers(32)
        self.assertTrue(all(x <= 0.11 or x >= 0.89 or y >= 0.78 for x, y, *_ in flowers))
        self.assertTrue(all(y >= 0.60 for _, y, *_ in flowers))
        self.assertIsNone(garden.drop_bloom(-1, 0))
        self.assertIsNone(garden.drop_bloom(garden.DROP_LIFE, 0))

    def test_escena_que_evoluciona(self):
        self.assertEqual(garden.drift(3, 10.0), garden.drift(3, 10.0))  # solo de la posición
        x0, x1 = garden.drift(3, 10.0)[0], garden.drift(3, 10.1)[0]
        self.assertTrue(0 < (x1 - x0) % 1.2 < 0.05)  # avanza con el viento, sin saltos
        self.assertTrue(all(0.1 < garden.drift(i, 7.0)[1] < 0.8 for i in range(40)))
        self.assertLess(garden.fireflies(0.1, False), garden.fireflies(0.9, False))
        self.assertLess(garden.fireflies(0.9, False, 1.0), garden.fireflies(0.9, False))
        self.assertEqual(garden.fireflies(1.0, True), 6)
        self.assertEqual(garden.petals(0.3, False), 0)  # estrofa tranquila: sin pétalos
        self.assertGreater(garden.petals(0.3, False, gap=True), 0)  # instrumental: el jardín sigue vivo
        self.assertEqual(garden.petals(1.0, True), 0)
        self.assertGreaterEqual(garden.meadow(1, 0), 2 * garden.meadow(0, 0))  # estribillo: flores ×2
        self.assertLess(garden.closing(1.0), 0.2)  # final: vuelven a capullo
        self.assertTrue(all(y > 0.79 for _, y, _, _ in garden.MEADOW))  # las flores del prado, en la hierba


class TestGardenPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, tildes, pausa, cachés y tiempos."""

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
        win._apply_style("garden")
        win.set_snapshot(snap(0.5))
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.render(pm)
            win.set_lyrics("", [])
            win.render(pm)
            from tests.test_constellation import MODEL
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("garden", win.views)
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("garden")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["garden"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["pms"]), 120)
        self.assertLessEqual(len(st["sp"]["scaled"]), 400)
        win.close()

    def test_sin_tallos_en_la_letra(self):
        """Las flores quedan siempre por debajo de la última fila de letra."""
        from brillomusical import garden_view
        from tests.test_constellation import snap
        win = self._win("high")
        win.set_lyrics("", [{"t": 0.0, "end": 3.0, "agent": None,
                             "words": [(0.3 * j, 0.3 * j + 0.3, w, False) for j, w in
                                       enumerate("Baila conmigo hasta el final de la noche entera".split())]}])
        win.set_snapshot(snap(1.0))
        st = {}
        L = garden_view._line(win, st, 0, 3.0, 1280, 720, (230, 90, 140), (240, 140, 90), 1.0)
        bottom = max(cy for _, cy, _ in L["boxes"]) + 0.6 * L["px"]
        rows = sorted({round(cy) for _, cy, _ in L["boxes"]})
        self.assertLessEqual(len(rows), 2)
        if len(rows) == 2:
            self.assertGreaterEqual(sum(round(cy) == rows[-1] for _, cy, _ in L["boxes"]), 2)  # sin huérfana
            self.assertLessEqual(rows[1] - rows[0], 1.16 * L["px"])  # interlineado 1,05-1,15 em
        for fx, fy, radius, *_ in L["flowers"]:
            self.assertGreater(fy - 1.6 * radius, bottom)  # la flor grande (×1,32 + estirón) no toca la letra
        win.close()

    def test_tildes(self):
        from brillomusical import garden_view
        st = {}
        pm = garden_view._word_pm(st, "ÁÉÍÓÚÑ", 72, (255, 255, 255), 1.0)
        img = pm.toImage()
        self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))
        self.assertTrue(all(img.pixelColor(x, img.height() - 1).alpha() == 0 for x in range(img.width())))

    def test_pausa(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        win.finish.draw = lambda *a, **k: None  # el grano común va por reloj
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
            print(f"\ngarden {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

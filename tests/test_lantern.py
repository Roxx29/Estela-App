"""Farolillos: colocación, palabra, cruce, cielo, suelta masiva, color, tildes, horneado repartido y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, color, lantern as lt

COVERS = ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40), (240, 220, 60),
          (128, 128, 128), (230, 60, 60))


def _hue(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0] * 360


def _olive(rgb):
    """Oliva o caqui: matiz 45-100° con poca luz (verde-amarillo apagado)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return 45 <= h * 360 <= 100 and l < 0.45 and s > 0.08


class TestLantern(unittest.TestCase):
    def test_colocacion(self):
        h, avail = 720, 1280
        for unit in ([1.0, 1.2, 2.5, 1.1], [3.0] * 14, [40.0], [0.4], []):
            px, boxes = lt.fit(unit, [False] * len(unit), avail, h)
            self.assertGreaterEqual(px, lt.SIZE_MIN * h - 1e-9)
            self.assertLessEqual(len({round(b[1]) for b in boxes}), 3)
            for cx, cy, bw, bh, s in boxes:
                self.assertGreaterEqual(cx - bw / 2, 0)
                self.assertLessEqual(cx + bw / 2, avail)
                self.assertGreater(cy - bh, 0)
                self.assertLess(cy + bh, 0.92 * h)
            rows = {}
            for cx, cy, bw, _, _ in boxes:  # sin solaparse en la fila
                rows.setdefault(round(cy), []).append((cx - bw / 2, cx + bw / 2))
            for spans in rows.values():
                spans.sort()
                self.assertTrue(all(a[1] <= b[0] + 1e-6 for a, b in zip(spans, spans[1:])))
        short = lt.fit([0.4], [False], avail, h)[1][0]
        self.assertGreaterEqual(short[3] / short[2], lt.ASPECT - 1e-6)  # una palabra corta: más alto que ancho
        boxes = lt.fit([1.0, 1.5, 1.2, 1.3, 1.0, 1.6, 1.1, 1.4, 0.8, 1.2], [False] * 10, 900, h)[1]
        rows = {}
        for b in boxes:
            rows.setdefault(round(b[1]), []).append(b)
        self.assertTrue(all(len(r) >= 2 for r in rows.values()))  # sin palabra huérfana
        coro = lt.fit([1.0, 1.0], [False, True], avail, h)[1]
        self.assertLess(coro[1][2], coro[0][2])
        self.assertEqual(lt.fit([2.0], [False], 640 - 200, 360)[1][0][0], 220)  # centrado en la zona libre

    def test_palabra_anticipacion_y_activacion(self):
        self.assertEqual(lt.word(-1.0, 1.0), (0.0, 0.0, 1.0, 0.0))
        on, cool, s, dy = lt.word(-0.06, 1.0)
        self.assertEqual(on, 0.0)
        self.assertLess(s, 1.0)  # se agacha antes de subir
        self.assertGreater(dy, 0.0)
        self.assertNotEqual(lt.word(-0.03, 0.1), lt.word(-1, 0.1))  # palabra corta: anticipación de 60 ms
        self.assertGreater(lt.word(0.12, 1.0)[0], 0.99)  # prende en 0,12 s
        on, cool, s, dy = lt.word(0.25, 1.0)
        self.assertAlmostEqual(s, 1.04, places=2)  # crece al 4 % en ≤ 0,25 s, sin pasarse
        self.assertLess(dy, 0)
        self.assertLessEqual(max(lt.word(t / 100, 1.0)[2] for t in range(100)), 1.04 + 1e-9)
        self.assertEqual(lt.word(1.0 + lt.COOL, 1.0)[1], 1.0)
        self.assertEqual(lt.word(1.0 + lt.COOL, 1.0)[2], 1.0)  # templada: vuelve a su sitio
        self.assertEqual(lt.glow_scale(-0.1), 0.0)
        self.assertAlmostEqual(lt.glow_scale(0.0), 0.4)  # la llama prende de dentro afuera
        self.assertGreater(max(lt.glow_scale(t / 100) for t in range(30)), 1.1)
        self.assertAlmostEqual(lt.glow_scale(0.5), 1.0)

    def test_entrada_escalonada(self):
        n = 6
        starts = [next(k / 1000 for k in range(1000) if lt.enter(k / 1000, i, n)[0] > 0) for i in range(n)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g >= 0 for g in gaps))
        self.assertGreater(gaps[0], gaps[-1])  # huecos que se acortan (ola, no metrónomo)
        self.assertEqual(lt.enter(0.30, n - 1, n), (1.0, 0.0))  # la línea entera en ≤ 0,30 s
        self.assertGreater(lt.enter(0.01, 0, n)[1], 0.2)  # entra desde abajo
        self.assertEqual(lt.exit_rise(1.0), 0.0)
        self.assertAlmostEqual(lt.exit_rise(0.0), lt.EXIT_RISE)
        self.assertGreater(lt.drift(3.0), lt.drift(1.0))
        self.assertEqual(lt.drift(100), lt.drift(8))

    def test_cruce(self):
        """Barrido en pasos de 10 ms: nunca dos líneas con alfa > 0,4 ni un fotograma sin letra (la vieja sube)."""
        times = [0.0, 2.0, 2.6, 3.0, 20.0]
        ends = [1.9, 2.55, 3.0, 4.0, 22.0]
        for k in range(2400):
            pos = k / 100
            old, new = arc.pair(times, ends, pos)
            if old < 0:
                continue
            oa, na = arc.crossfade(pos, ends[old], times[new])
            na *= lt.enter(pos - arc.cross_start(ends[old], times[new]), 0, 4)[0]
            self.assertFalse(oa > 0.4 and na > 0.4, pos)
            gap = times[new] - ends[old] >= 12
            if not gap:
                self.assertGreater(max(oa, na), 0.0, pos)

    def test_cielo_y_suelta(self):
        for layer, (n, *_) in enumerate(lt.LAYERS):
            for i in range(n):
                self.assertEqual(lt.sky(layer, i, 12.5), lt.sky(layer, i, 12.5))
                x, y, a = lt.sky(layer, i, 7.0)
                self.assertTrue(0 <= x < 1 and 0 <= a <= 1)
        self.assertEqual(lt.advance(3.0, 0.0, 1.0), 3.0)  # pausa
        self.assertEqual(lt.advance(3.0, 2.0, 1.0), 3.0)  # salto
        self.assertIsNone(lt.swarm(0, 0.05))  # recogida: aún no sale ninguno
        early = [lt.swarm(i, 0.30) for i in range(lt.SWARM_N)]
        self.assertGreater(sum(f is not None and f[3] > 0.3 for f in early), 50)  # 0,30 s: ya se ve la suelta
        alive = [lt.swarm(i, 1.2) for i in range(lt.SWARM_N)]
        self.assertGreater(sum(f is not None and f[3] > 0.3 for f in alive), 80)
        for layer in range(3):  # 3 capas: la rápida sube más
            ys = [f[1] for f in alive if f is not None and f[2] == layer]
            self.assertTrue(ys)
        fast = min(f[1] for f in alive if f and f[2] == 0)
        slow = min(f[1] for f in alive if f and f[2] == 2)
        self.assertLess(fast, slow)
        self.assertTrue(all(lt.swarm(i, lt.GATHER + 0.3 + lt.SWARM_LIFE) is None for i in range(lt.SWARM_N)))
        dim, win, river, amber = lt.drop_fx(0.06)
        self.assertGreater(dim, 0.1)  # recogida: −15 % de luz
        self.assertEqual(lt.drop_fx(1.0)[0], 0.0)
        self.assertGreater(lt.drop_fx(0.3)[2], 0.5)  # impacto: el río se enciende
        self.assertGreater(lt.drop_fx(1.2)[3], 0.9)  # cola: cielo ámbar
        self.assertEqual(lt.drop_fx(5.0), (0.0, 1.0, 0.0, 0.0))
        self.assertLess(lt.drop_fx(0.3, 0.5)[2], lt.drop_fx(0.3)[2])  # drop repetido: a la mitad
        self.assertEqual(lt.flicker(-1), 0.0)
        self.assertGreater(lt.flicker(0.02), lt.flicker(0.25))

    def test_escena_sigue_la_cancion(self):
        verse, chorus, outro = lt.scene(0.4, 0, 0, 0), lt.scene(0.75, 1, 0, 0), lt.scene(0.3, 0, 0, 1)
        self.assertAlmostEqual(verse["count"] * sum(n for n, *_ in lt.LAYERS), 33, delta=6)  # estrofa ~30
        self.assertEqual(chorus["count"], 1.0)  # estribillo 60
        self.assertGreater(chorus["warm"], verse["warm"])
        self.assertEqual(outro["windows"], 0.0)  # el pueblo apaga las ventanas
        self.assertLess(outro["shrink"], 1.0)
        self.assertLess(outro["speed"], 0.4 * verse["speed"])
        self.assertGreater(outro["dark"], 0.2)
        self.assertAlmostEqual(lt.scene(0.5, 0, 1, 0)["flame"], 1 + lt.BEAT_FLAME)  # golpe: llamas +15 %

    def test_color_sin_oliva(self):
        for rgb in COVERS:
            acc = lt.tones(rgb)
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in acc))
            self.assertTrue(0.52 <= l <= 0.65 and s >= 0.6, rgb)
            paper = lt.lit_paper(acc)
            self.assertGreaterEqual(color.contrast(paper, (255, 255, 255)), 4.5, rgb)
            wait, ink = lt.papers(acc)
            self.assertGreaterEqual(color.contrast(wait, ink), 3.0, rgb)
            for c in (paper, wait, lt.surface(acc, 0.22), lt.surface(acc, 0.1)):
                self.assertFalse(_olive(c), (rgb, c))
        self.assertEqual(lt.shade(lt.tones((70, 160, 60))), lt.COLD)  # verde: cielo frío
        self.assertTrue(125 <= _hue(lt.tones((150, 170, 40))) <= 150)  # verde-amarillo → esmeralda
        self.assertEqual(lt.tones((128, 128, 128)), lt.tones(lt.RESERVE))


class TestLanternPaint(unittest.TestCase):
    """Pintura en casos límite, Ligera, pausa, salto, cachés, tildes, horneado repartido y tiempos."""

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
        win._apply_style("lantern")
        win.set_snapshot(snap(0.5))
        win.set_lyrics("", MODEL)
        return win

    def test_tildes(self):
        from brillomusical import lantern_view
        for kind in ("wait", "lit", "sung"):
            img = lantern_view.word_pm("ÁÉÍÓÚÑ", 100, kind, (230, 60, 60), 1.0).toImage()
            self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())), kind)
            rows = [y for y in range(img.height()) if any(img.pixelColor(x, y).alpha() > 40 for x in range(0, img.width(), 2))]
            self.assertLess(rows[-1], img.height() - 1)

    def test_pinta_pausa_y_cachés(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.render(pm)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 2.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.set_snapshot(dict(snap(1.05), playing=False))
            win.beat_t = win.drop_t = -1e9  # sin golpe ni drop (dependen del reloj); pasado el drop rehornea el fondo
            for _ in range(20):
                win.render(pm)
            a = pm.toImage()
            win.render(pm)
            self.assertEqual(a, pm.toImage())  # en pausa, quieto
            win.close()
        win = self._win("high")
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        win.set_drop()
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        from brillomusical import lantern_view
        st = win.views["lantern"]
        self.assertLessEqual(len(st["lines"]), lantern_view.LINES_MAX)
        self.assertLessEqual(len(st["pms"]), lantern_view.PMS_MAX)
        self.assertLessEqual(len(st["halos"]), lantern_view.HALOS_MAX)
        win.close()

    def test_horneado_repartido(self):
        """Fondo en varios fotogramas (≤ 3 horneados en cada uno) y nunca rehorneado durante un drop."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        win = self._win("high")
        counts = []
        for k in range(12):
            win.set_snapshot(snap(0.5 + 0.016 * k))
            win.render(pm)
            st = win.views["lantern"]
            counts.append(len(st["layers"]))
            self.assertLessEqual(st["baked"], 3 + 2)  # 3 + los forzados de las que suenan (aquí, dos voces a la vez)
        self.assertEqual(counts[0], 1)  # el cielo, en el primer fotograma
        self.assertTrue(all(b - a <= 1 for a, b in zip(counts, counts[1:])))
        self.assertEqual(counts[-1], 7)
        layers = st["layers"]
        win.set_drop()
        win.render(pm)
        win.set_snapshot(dict(snap(0.7), color=(70, 160, 60), palette=[(70, 160, 60)]))
        win.rgb = (70, 160, 60)
        win.render(pm)
        self.assertIs(st["layers"], layers)  # en pleno drop sigue con las capas que tenía
        win.drop_t = -1e9
        win.render(pm)
        self.assertIsNot(st["layers"], layers)  # pasado el drop, rehornea poco a poco
        self.assertEqual(len(st["layers"]), 1)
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
                    for k in range(200):  # cruza los cambios de línea de 1,0 y 3,2 s
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nlantern {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

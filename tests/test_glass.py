"""Vitral: color sin oliva, panel (anticipación, encendido, sobrepaso, enfriado), entrada en ola, drop del rosetón,
tildes, cruce entre líneas, pausa, cachés acotadas y tiempos por fotograma (Alta y Ligera)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, glass


class TestGlass(unittest.TestCase):
    def test_acento_sin_oliva(self):
        covers = {"oscura": (38, 30, 52), "clara": (236, 228, 214), "saturada": (255, 0, 170),
                  "verde": (70, 160, 60), "amarilla": (220, 200, 40), "gris": (128, 128, 128)}
        for name, rgb in covers.items():
            acc = glass.accent(rgb)
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in acc))
            self.assertGreaterEqual(l, 0.52, name)
            self.assertGreaterEqual(s, 0.6, name)
            self.assertFalse(50 / 360 <= h <= 95 / 360, name)  # nada de oliva ni caqui
            self.assertGreaterEqual(color.contrast(color.legible(acc, glass.INK, 8), glass.INK), 4.5, name)
        self.assertEqual(glass.accent((128, 128, 128)), glass.RESERVE)
        self.assertEqual(glass.accent((250, 250, 250)), glass.RESERVE)
        self.assertNotEqual(glass.second(glass.RESERVE), glass.RESERVE)

    def test_solo_un_quinto_de_vidrios_con_acento(self):
        import random
        rnd = random.Random(1)
        picks = [glass.glass_color(rnd, (1, 2, 3)) for _ in range(2000)]
        self.assertAlmostEqual(picks.count((1, 2, 3)) / 2000, glass.ACCENT_SHARE, delta=0.04)

    def test_panel_anticipa_enciende_y_enfria(self):
        dur = 0.4
        self.assertEqual(glass.glow(-0.5, dur), 0.0)
        self.assertEqual(glass.glow(-0.06, dur), 0.0)
        self.assertGreater(glass.halo(-0.06, dur), 0.0)  # anticipación: ya se ilumina desde atrás
        self.assertLess(glass.scale(-0.06, dur), 1.0)  # y encoge antes de crecer
        self.assertAlmostEqual(glass.glow(glass.IGNITE, dur), 1.0)
        peak = max(glass.scale(t / 100, dur) for t in range(0, 40))
        self.assertTrue(1.035 <= peak <= 1.08, peak)  # sobrepaso
        self.assertAlmostEqual(glass.scale(glass.SETTLE, dur), 1.03, places=3)  # asentado antes de 0,45 s
        self.assertEqual(glass.glow(dur + glass.COOL, dur), 0.0)
        self.assertAlmostEqual(glass.scale(dur + glass.COOL, dur), 1.0)
        self.assertGreater(glass.halo(-0.05, 0.1), 0.0)  # palabra corta: anticipación de 60 ms
        self.assertEqual(glass.halo(-0.07, 0.1), 0.0)
        self.assertGreater(glass.glow(0.02, dur), 0.6)  # letra clara → oscura en un fotograma

    def test_entrada_en_ola_en_030_s(self):
        n = 6
        firsts = []
        for i in range(n):
            t = next(k / 1000 for k in range(1000) if glass.enter(k / 1000, 0, i, n)[1] > 0.01)
            firsts.append(t)
            self.assertGreater(glass.enter(0.30, 0, i, n)[1], 0.98)
        gaps = [b - a for a, b in zip(firsts, firsts[1:])]
        self.assertEqual(firsts, sorted(firsts))
        self.assertGreater(gaps[0], gaps[-1])  # huecos decrecientes: ola, no metrónomo
        self.assertEqual(glass.enter(0, 0, 0, 1)[1], 0.0)

    def test_drop_del_rosetón(self):
        self.assertEqual(glass.spin(0.05, 30), 0.0)  # recogida: aún quieto
        self.assertGreater(glass.gather(0.1), 0.1)
        self.assertAlmostEqual(glass.spin(0.40, 30), 15.0)  # impacto: medio paso
        self.assertAlmostEqual(glass.spin(glass.DROP - 1e-6, 30), 30.0, places=3)  # cola: acaba igual que empezó
        self.assertEqual(glass.spin(glass.DROP, 30), 0.0)
        self.assertAlmostEqual(glass.sun(0.40), 0.45, places=2)
        self.assertEqual(glass.sun(0.05), 0.0)
        self.assertEqual(glass.sun(glass.DROP), 0.0)
        spots = [glass.spot(0.4, k, 30) for k in range(glass.SPOTS)]
        self.assertTrue(all(s is not None and s[2] > 0.5 for s in spots))
        self.assertEqual([s[0] for s in spots], sorted(s[0] for s in spots))  # abanico ordenado
        self.assertGreater(glass.spot(1.0, 0, 30)[0], spots[0][0])  # se desplazan con el giro
        self.assertIsNone(glass.spot(glass.DROP, 0, 30))
        ch = [glass.chorus_spot(12.0, k) for k in range(glass.SPOTS)]
        self.assertTrue(all(s[2] < 0.4 for s in ch))  # en el estribillo, tenue: el drop sigue mandando
        self.assertEqual(ch, [glass.chorus_spot(12.0, k) for k in range(glass.SPOTS)])

    def test_escena(self):
        self.assertGreater(glass.ring(0.05, 0), glass.ring(0.05, 2))  # la onda sale del centro
        self.assertEqual(glass.dusk(0), (0.0, 0))
        self.assertAlmostEqual(glass.dusk(1)[0], 0.3)
        a, b = glass.motes(3, 10.0, 26), glass.motes(3, 10.0, 26)
        self.assertEqual(a, b)  # por posición: en pausa, quieto
        quads = glass.grid(0, 0, 100, 50, 4, 3, 0.3, 1)
        self.assertEqual(len(quads), 12)
        self.assertEqual(quads[0][1], quads[1][0])


class TestGlassPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, lines, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", lines)
        win._apply_style("glass")
        return win

    def test_tildes_y_contraste(self):
        from brillomusical import glass_view
        from tests.test_tildes import ink_rows
        st = {}
        for k, pm in zip(("off", "on", "sung"), glass_view.word_pms(st, "ÁÉÍÓÚÑ", 100, (46, 123, 255), 1.0)):
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0, k)
            self.assertLess(last, h - 1, k)
        tint = glass.accent((70, 160, 60))
        off = color.mix(glass.STONE, tint, 0.20)
        self.assertGreaterEqual(color.contrast(color.legible(color.mix(tint, (255,) * 3, 0.3), off, 3.4), off), 3)

    def test_pinta_casos_limite(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import MODEL, snap
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = self._win(setting, [], (640, 360))
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL + [{"t": 40, "end": 44, "agent": "v2",
                                        "words": [(40, 41, "a" * 90, False), (41, 42, "(eh)", True)]}])
            win.reserve_right(200)
            win.set_drop()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 40.5, 60.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            img = pm.toImage()
            win.render(pm)
            win.close()
        lines = [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                 for i in range(40)]
        win = self._win("high", lines, (640, 360))
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        st = win.views["glass"]
        self.assertLessEqual(sum(isinstance(k, tuple) and k[0] == "line" for k in st), 5)
        self.assertLessEqual(len(st["pms"]), 90)
        # pausa: mismo pos, otro reloj, sin golpes ni drop → mismo dibujo
        win.drop_t = win.beat_t = -1e9
        win.set_snapshot(snap(3.1))
        time.sleep(1.5)  # la ventana termina sus fundidos de entrada (por reloj)
        win.finish.draw = lambda *a, **k: None  # el grano común va por reloj
        win.render(pm)
        a = pm.toImage()
        time.sleep(0.05)
        win.render(pm)
        self.assertEqual(a, pm.toImage())
        win.close()
        self.assertIsNotNone(img)

    def test_cruce_sin_dos_lineas_ni_huecos(self):
        """Barrido de 10 ms por el cambio de línea: nunca dos líneas con alfa > 0,4 ni un fotograma sin letra."""
        from brillomusical import arc
        from tests.test_constellation import MODEL
        times = [x["t"] for x in MODEL]
        ends = [x["end"] if x["words"] else x["t"] for x in MODEL]
        for k in range(int(0.5 / 0.01), int(3.6 / 0.01)):
            pos = k / 100
            old, new = arc.pair(times, ends, pos)
            a_old, a_new = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
            self.assertFalse(a_old > 0.4 and a_new > 0.4, pos)
            self.assertGreater(max(a_old, a_new), 0.0, pos)
            n = len(MODEL[new]["words"])
            t0 = arc.cross_start(ends[old], times[new]) if old >= 0 else times[new] - 0.25
            if a_new > 0.4:  # cuando la nueva ya se lee, sus paneles están entrando o dentro
                self.assertGreater(glass.enter(pos, t0, 0, n)[1], 0.0, pos)

    def test_tiempos(self):
        """Mínimo de 5 tandas (golpe y drop en cada una) y barrido de 16 ms cruzando cambios de línea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        for setting, goal in (("high", 8), ("light", 4)):
            win = self._win(setting, MODEL)
            big = QPixmap(1280, 720)
            win.set_snapshot(snap(3.0))
            for _ in range(12):
                win.render(big)  # hornea
            runs = []
            for _ in range(5):
                win.set_drop()
                win.beat()
                t0 = time.perf_counter()
                for n in range(10):
                    win.set_snapshot(snap(3.0 + n / 60))
                    win.render(big)
                runs.append((time.perf_counter() - t0) / 10 * 1000)
            worst = []
            for rep in range(2):
                mx = 0.0
                for k in range(int(2.6 / 0.016)):
                    if rep == 0 and k == 40:
                        win.set_drop()
                    win.set_snapshot(dict(snap(0.6 + k * 0.016), playing=True, stamp=time.time()))
                    t0 = time.perf_counter()
                    win.render(big)
                    mx = max(mx, (time.perf_counter() - t0) * 1000)
                worst.append(mx)
            print(f"\nvitral {setting}: {min(runs):.2f} ms/fotograma; barrido 1.ª {worst[0]:.1f} ms, 2.ª {worst[1]:.1f} ms")
            self.assertLess(min(runs), goal * 1.5 * FACTOR_CI)
            self.assertLess(worst[0], 25 * FACTOR_CI)
            self.assertLess(worst[1], 14 * FACTOR_CI)
            win.close()


if __name__ == "__main__":
    unittest.main()

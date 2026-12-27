"""Pizarra: colores, partición, coreografía, cruce, drop, garabatos, tildes y pintura (casos límite y tiempos)."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, chalk, color


class TestChalk(unittest.TestCase):
    def test_colores(self):
        covers = {"oscura": (38, 30, 52), "clara": (236, 228, 214), "saturada": (255, 0, 170), "verde": (70, 160, 60),
                  "amarilla": (220, 210, 40), "gris": (128, 128, 128), "negra": (5, 5, 5), "blanca": (252, 252, 252)}
        for name, rgb in covers.items():
            board, acc, acc2 = chalk.tones(rgb)
            self.assertLess(max(board), 80, name)  # siempre oscura
            for c in (acc, acc2, chalk.CHALK):
                self.assertGreaterEqual(color.contrast(c, board), 4.5, name)
            pend = color.mix(board, chalk.CHALK, chalk.PENDING)  # la guía de lo que viene se lee (≥ 3:1)
            self.assertGreaterEqual(color.contrast(pend, board), 3.0, name)
            h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in acc))
            self.assertGreaterEqual(l, 0.52, name)
            self.assertFalse(0.12 < h < 0.20 and l < 0.5, name)  # sin oliva
        self.assertEqual(chalk.tones((128, 128, 128))[0], chalk.GREEN_BOARD)  # reserva: pizarra verde, tiza amarilla
        g = chalk.tones((70, 160, 60))[0]
        self.assertLess(g[1] - min(g[0], g[2]), 12)  # verde → pizarra negra, no verde sobre verde
        self.assertNotEqual(chalk.tones((38, 30, 52))[0], chalk.tones((236, 228, 214))[0])  # cambia con la carátula

    def test_partir_al_55(self):
        w = [50, 80, 55, 20, 50]  # «Baila conmigo hasta el final»
        rows = chalk.split_rows(w, 10, 200)
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[1]), 2)  # sin palabra huérfana
        self.assertEqual(chalk.split_rows(w, 10, 1000), [[0, 1, 2, 3, 4]])
        self.assertIsNone(chalk.split_rows(w, 10, 60))

    def test_coreografia(self):
        rest, antic = chalk.look(-0.5, 0.4), chalk.look(-0.06, 0.4)
        self.assertNotEqual(rest, antic)  # anticipación
        self.assertLess(antic[0], 1.0)  # encoge antes de crecer
        self.assertGreater(antic[2], rest[2])  # y la guía se aviva
        self.assertAlmostEqual(chalk.look(0.25, 0.4)[0], 1.02, places=2)  # activa en ≤ 0,25 s
        self.assertEqual(chalk.look(0.1, 0.4)[1], chalk.CURRENT)
        self.assertAlmostEqual(chalk.look(2.0, 0.4)[1], chalk.SUNG)  # enfriada
        self.assertAlmostEqual(chalk.look(2.0, 0.4)[0], 1.0)
        self.assertAlmostEqual(chalk.write_time(5.0, 7), 0.03 * 7 + 0.04)  # 30 ms por letra
        self.assertLessEqual(chalk.write_time(0.1, 20), 0.1)
        u = chalk.underline(0.2, 0.4)
        self.assertAlmostEqual(u[0], 1.0)  # subrayado doble en 0,2 s
        self.assertLess(u[1], 1.0)  # la 2.ª pasada va detrás
        self.assertIsNone(chalk.underline(-0.1, 0.4))
        self.assertIsNone(chalk.underline(3.0, 0.4))

    def test_tiza_no_tapa(self):
        for frac in (0.0, 0.3, 0.77, 1.0):
            self.assertGreaterEqual(chalk.tip_y(frac, 7), 0.0)  # la punta nunca baja de la línea base
        times, durs = [1.0, 1.5, 5.0], [0.4, 0.4, 0.4]
        i, frac, hop, a = chalk.chalk_at(1.1, times, durs, 1.0)
        self.assertEqual((i, hop, a), (0, 1.0, 1.0))
        self.assertTrue(0 < frac < 1)
        self.assertEqual(chalk.chalk_at(1.45, times, durs, 1.0)[0], 1)  # viaja a la siguiente
        self.assertIsNone(chalk.chalk_at(3.0, times, durs, 1.0))  # pausa larga: se esconde
        self.assertEqual(chalk.chalk_at(4.9, times, durs, 1.0)[0], 2)  # y vuelve
        self.assertIsNone(chalk.chalk_at(9.0, times, durs, 1.0))
        self.assertIsNone(chalk.chalk_at(1.0, [], [], 0.0))

    def test_cruce(self):
        """Barrido de 10 ms: nunca dos líneas con alfa > 0,4 ni un fotograma sin letra."""
        times = [0.0, 2.0, 3.8, 6.0, 8.0, 12.0]
        ends = [1.6, 3.4, 5.4, 7.6, 9.8, 13.8]
        for k in range(int(13.0 / 0.01)):
            pos = k * 0.01
            oi, ni = arc.pair(times, ends, pos)
            if ni < 0:
                continue
            ao, an = arc.crossfade(pos, ends[oi], times[ni]) if oi >= 0 else (0.0, 1.0)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            self.assertGreater(max(ao, an), 0.05, pos)
        self.assertEqual(chalk.wipe(1.0), 0.0)
        self.assertEqual(chalk.wipe(0.0), 1.0)
        self.assertTrue(0 < len(chalk.cloud(0.1)) <= chalk.CLOUD_N)
        self.assertEqual(chalk.cloud(5.0), [])

    def test_polvo_y_golpe(self):
        times, durs = [0.1 * i for i in range(30)], [1.5] * 30
        motes = chalk.dust(2.5, times, durs)
        self.assertEqual(len(motes), chalk.MAX_DUST)
        self.assertEqual(motes, chalk.dust(2.5, times, durs))
        self.assertLess(len(chalk.dust(2.5, times, durs, step=3)), chalk.MAX_DUST)  # Ligera: ×0,3
        self.assertEqual(chalk.dust(-1, times, durs), [])
        self.assertEqual(len(chalk.puff(0.1)), chalk.PUFF_N)  # golpe: soplo de 6 motas
        self.assertEqual(chalk.puff(1.0), [])
        self.assertLessEqual(len(chalk.front(3.0, 1.0)), chalk.FRONT_N)
        self.assertTrue(all(a <= 0.35 for *_, a in chalk.front(3.0, 1.0)))
        self.assertLess(len(chalk.front(3.0, 0.0, 1.0)), len(chalk.front(3.0, 1.0)))  # final: se vacía

    def test_garabatos(self):
        verse, chorus = chalk.doodles(9.0), chalk.doodles(9.0, 1.0)
        self.assertEqual(verse, chalk.doodles(9.0))  # por posición: pausa y salto dan lo mismo
        self.assertGreater(len(chorus), len(verse))  # estribillo: 2.ª serie con la 2.ª voz
        self.assertTrue(any(v == 2 for *_, v, _ in chorus))
        for pos in [0.37 * k for k in range(200)]:
            items = chalk.doodles(pos, 1.0)
            self.assertLessEqual(len(items), 4)
            self.assertEqual(len({d[2] for d in items}), len(items))  # sin amontonarse
        self.assertEqual(chalk.scrubbed(0.5, 0.0), 1.0)
        self.assertEqual(chalk.scrubbed(0.5, 1.0), 0.0)  # final: el borrador lo limpia todo
        for kind in chalk.KINDS:
            for stroke in chalk.shape(kind):
                self.assertGreaterEqual(len(stroke), 2)
                self.assertTrue(all(abs(x) <= 1.2 and abs(y) <= 1.2 for x, y in stroke), kind)
        self.assertEqual(chalk.partial(chalk.shape("star"), 0.0), [])
        self.assertEqual(chalk.partial(chalk.shape("star"), 1.0), chalk.shape("star"))

    def test_drop(self):
        self.assertTrue(1.2 <= chalk.DROP <= 1.8)
        self.assertIsNone(chalk.drop_phase(-0.01))
        self.assertIsNone(chalk.drop_phase(chalk.DROP))
        a = chalk.drop_phase(0.06)
        self.assertGreater(a["retreat"], 0)  # recogida: la tiza se aparta
        self.assertEqual(a["oval"], 0.0)
        self.assertGreater(a["dim"], 0)
        b = chalk.drop_phase(0.30)  # impacto: óvalo casi dibujado
        self.assertGreater(b["oval"], 0.6)
        c = chalk.drop_phase(0.9)  # cola: óvalo entero, flechas y «!!», el polvo cae
        self.assertEqual((c["oval"], c["marks"]), (1.0, 1.0))
        self.assertTrue(0 < c["fall"] < 1)
        self.assertEqual(len(chalk.sparks(0.1)), 3)
        self.assertLess(chalk.drop_phase(chalk.DROP - 0.01)["alpha"], 0.1)  # se borra al final
        pts = chalk.oval()
        self.assertGreater(abs(pts[0][0] - pts[-1][0]) + abs(pts[0][1] - pts[-1][1]), 0.01)  # no cierra
        self.assertTrue(all(0.85 < (x * x + y * y) ** 0.5 < 1.2 for x, y in pts))


class TestChalkPaint(unittest.TestCase):
    """Casos límite, cachés acotadas, tildes, pausa y presupuesto por fotograma."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def make(self, setting="high", w=640, h=360):
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(w, h)
        win._apply_style("chalk")
        return win

    def test_tildes(self):
        from brillomusical import chalk_view
        st = {}
        pm = chalk_view.word_pm(st, "ÁÉÍÓÚÑ", 100, chalk.CHALK, 1.0, force=True)
        img = pm.toImage()
        self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))
        self.assertTrue(any(img.pixelColor(x, y).alpha() > 0 for y in range(img.height() // 3)
                            for x in range(0, img.width(), 2)))

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import MODEL, snap
        pm = QPixmap(640, 360)
        for setting in ("high", "light"):
            win = self.make(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)  # sin letra todavía
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 0.2, 30.0, 199.0):
                win.set_snapshot(snap(pos))
                win.beat()
                win.set_drop()
                win.render(pm)
            self.assertIn("chalk", win.views)
            win.set_lyrics("", [{"t": 0.0, "end": 3.0, "agent": None, "words":
                                 [(0.0, 1.0, "a" * 80, False)] + [(1.0, 2.0, "palabra", False)] * 40}])
            win.set_snapshot(snap(1.5))
            win.render(pm)
            win.close()

    def test_pausa_quieta(self):
        """Mismo pos y distinto now (golpe y drop ya pasados): la vista da el mismo dibujo."""
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import chalk_view
        from tests.test_constellation import MODEL, snap
        win = self.make()
        win.set_lyrics("", MODEL)
        win.set_snapshot(dict(snap(1.3), playing=False))
        imgs = []
        for wait in (0.0, 0.0, 0.7):
            pm = QPixmap(640, 360)
            pm.fill(0)
            q = QPainter(pm)
            chalk_view.paint(win, q, time.monotonic() + 5 + wait, 640, 360)
            q.end()
            imgs.append(pm.toImage())
        self.assertEqual(imgs[1], imgs[2])
        win.close()

    def test_caches_acotadas(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(640, 360)
        win = self.make()
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                            for i in range(60)])
        for k in range(240):
            win.set_snapshot(snap(k * 0.5))
            win.beat()
            win.render(pm)
        st = win.views["chalk"]
        from brillomusical import chalk_view
        self.assertLessEqual(len(st["lines"]), chalk_view.MAX_LINES)
        self.assertLessEqual(len(st["pms"]), chalk_view.MAX_PMS)
        win.close()

    def test_presupuesto(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, MODEL, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self.make(setting, 1280, 720)
            win.set_lyrics("", MODEL)
            best = 1e9
            win.set_snapshot(snap(1.3))
            win.set_drop()
            win.render(pm)
            for _ in range(5):  # el mínimo de 5 tandas: la contención con otros procesos solo suma
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            print(f"\nchalk {setting}: {best:.2f} ms/fotograma (1280×720)")
            self.assertLess(best, 14 * FACTOR_CI)
            worst = []
            for _ in range(2):  # barrido real cruzando cambios de línea (incluido el prehorneado)
                mx = 0.0
                for k in range(150):
                    win.set_snapshot(dict(snap(0.6 + k * 0.016), playing=True))
                    t0 = time.perf_counter()
                    win.render(pm)
                    mx = max(mx, (time.perf_counter() - t0) * 1000)
                worst.append(mx)
            print(f"chalk {setting} barrido: 1.ª {worst[0]:.1f} ms, 2.ª {worst[1]:.1f} ms")
            self.assertLess(worst[0], 25 * FACTOR_CI)
            self.assertLess(worst[1], 14 * FACTOR_CI)
            win.close()


if __name__ == "__main__":
    unittest.main()

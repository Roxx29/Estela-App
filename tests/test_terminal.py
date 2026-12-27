"""Terminal: color del fósforo, filas, tecleo, anticipación, cruce de líneas, drop (pérdida de sincronía y
descifrado), apagado final, tildes, pausa, cachés y tiempos por fotograma (Alta y Ligera)."""
import colorsys
import os
import time
import unittest

from brillomusical import color, terminal


def hue(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))[0] * 360


class TestTerminal(unittest.TestCase):
    def test_color(self):
        covers = ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (128, 128, 128), (10, 20, 60),
                  (150, 170, 40), (230, 60, 60))
        for rgb in covers:
            ph = terminal.phosphor(rgb)
            _, l, s = colorsys.rgb_to_hls(*(c / 255 for c in ph))
            self.assertGreaterEqual(l, 0.52, rgb)  # acento claro: nunca oliva ni barro
            self.assertGreaterEqual(s, 0.6, rgb)
            self.assertGreaterEqual(color.contrast(ph, terminal.BG), 4.5, rgb)  # la que suena se lee
            self.assertGreaterEqual(color.contrast(terminal.hot(ph), terminal.BG), 7.0, rgb)
            self.assertGreaterEqual(color.contrast(terminal.lit(ph), terminal.BG), 12.0, rgb)  # línea actual, L 0,90
            self.assertGreaterEqual(color.contrast(terminal.ghost(ph), terminal.BG), 3.0, rgb)  # pendientes ≥ 3:1
        self.assertEqual(terminal.phosphor((128, 128, 128)), terminal.P1)  # gris: fósforo P1
        self.assertTrue(25 < hue(terminal.phosphor((236, 228, 214))) < 50)  # clara y cálida: ámbar
        self.assertEqual(terminal.phosphor((200, 196, 190)), terminal.AMBER)  # gris cálido: ámbar
        self.assertTrue(90 < hue(terminal.phosphor((70, 160, 60))) < 150)  # verde: verde puro

    def test_filas(self):
        text = "> Baila conmigo hasta el final"
        rows = terminal.wrap(text, 24)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][0], 0)
        self.assertEqual(rows[-1][1], len(text))
        self.assertIn(" ", text[rows[1][0]:].strip())  # sin palabra huérfana en la 2.ª fila
        self.assertLess(abs(rows[0][1] - 0.55 * len(text)), 6)  # corte cerca del 55 %
        self.assertEqual(terminal.wrap(text, 40), [(0, len(text))])
        many = terminal.wrap("> " + " ".join(["palabra"] * 12), 20)
        self.assertTrue(all(a[1] == b[0] for a, b in zip(many, many[1:])))  # sin huecos ni solapes
        self.assertTrue(all(e - s <= 20 for s, e in many))
        self.assertEqual(terminal.wrap("> " + "x" * 50, 10)[-1][1], 52)  # palabra larguísima: corte duro

    def test_tecleo(self):
        words = ["hola", "mundo"]
        ct = terminal.char_times([10.0, 10.5], [10.4, 11.0], words, 7)
        self.assertEqual(len(ct), len("> hola mundo"))
        self.assertTrue(all(t < 10.0 for t in ct[:2]))  # el prompt ya está escrito
        self.assertEqual(ct[2], 10.0)  # la primera letra cae justo al empezar la palabra
        self.assertEqual(ct[7], 10.5)
        self.assertTrue(all(a <= b for a, b in zip(ct, ct[1:])))  # siempre creciente
        self.assertLessEqual(ct[5] - ct[2], terminal.LETTERS_MAX)  # ≤ 0,18 s por palabra
        gaps = [b - a for a, b in zip(ct[7:11], ct[8:12])]
        self.assertTrue(all(0.017 <= x <= 0.033 for x in gaps), gaps)  # 25 ms ±30 %
        self.assertGreater(max(gaps) - min(gaps), 1e-3)  # irregular, como una persona
        self.assertEqual(ct, terminal.char_times([10.0, 10.5], [10.4, 11.0], words, 7))  # determinista
        short = terminal.char_times([0.0], [0.1], ["larguísima"], 3)
        self.assertLessEqual(short[-1] - short[2], 0.05 + 1e-9)  # palabra corta: como mucho la mitad de lo que dura
        self.assertEqual(len(terminal.char_times([], [], [], 1)), 2)
        self.assertEqual(len(terminal.char_times([0.0], [0.3], ["a", "b"], 1)), 5)  # faltan tiempos: sin fallo

    def test_anticipacion_y_enfriado(self):
        self.assertEqual(terminal.anticip(-0.5), 0.0)  # reposo
        self.assertGreater(terminal.anticip(-0.06), 0.2)  # en tw = −0,06 ya se distingue del reposo
        self.assertEqual(terminal.anticip(0.0), 0.0)
        self.assertGreater(terminal.anticip(-0.02), terminal.anticip(-0.08))
        self.assertGreater(terminal.AHEAD, 0)  # el cursor va por delante de la letra
        self.assertEqual(terminal.cool(0), 1.0)
        self.assertEqual(terminal.cool(terminal.COOL), 0.0)
        self.assertTrue(0.2 <= terminal.COOL <= 0.3)
        self.assertTrue(terminal.cursor_on(5.0, 4.9, 5.1))
        blink = [terminal.cursor_on(5.0 + i / 20, 5.0, None) for i in range(40)]
        self.assertLessEqual(sum(a != b for a, b in zip(blink, blink[1:])), 4)  # 1 Hz

    def test_cruce(self):
        """Barrido cada 10 ms: nunca dos líneas legibles (> 0,4) ni un fotograma sin letra; entrada ≤ 0,30 s."""
        times = [0.0, 2.0, 3.8, 5.4, 6.0, 8.0, 9.8, 12.0, 30.0, 30.6]
        ends = [1.95, 3.75, 5.35, 5.4, 7.95, 9.75, 9.8, 13.75, 30.5, 32.0]
        for i in range(3300):
            pos = i / 100
            o, n, a_old, a_new, k = terminal.cross(times, ends, pos)
            old = terminal.old_alpha(a_old) if o >= 0 else 0.0
            self.assertFalse(a_new > 0.4 and a_old > 0.4, pos)
            self.assertFalse(a_new > 0.4 and old > 0.4, pos)
            self.assertGreater(max(a_new, old), 0.1, pos)  # nunca vacío
            self.assertTrue(0 <= k <= 1)
        t0 = terminal.arc.cross_start(ends[4], times[5])
        n = 6
        self.assertEqual(terminal.entry(n - 1, n, t0 + 0.30, ends[4], times[5]), 1.0)  # línea entera ≤ 0,30 s
        d = [terminal.entry(j, n, t0 + 0.2, ends[4], times[5]) for j in range(n)]
        self.assertTrue(all(a >= b for a, b in zip(d, d[1:])))  # en ola, la primera delante
        self.assertLessEqual(terminal.HIST[0], 0.4)
        self.assertAlmostEqual(terminal.hist_alpha(1, 0), terminal.HIST[0])
        self.assertAlmostEqual(terminal.hist_alpha(1, 1), terminal.HIST[1])
        self.assertEqual(terminal.hist_alpha(len(terminal.HIST), 1), 0.0)
        self.assertEqual(terminal.last_alpha(10.0, 10.0), 1.0)
        self.assertEqual(terminal.last_alpha(12.8, 10.0), 0.0)

    def test_drop(self):
        self.assertEqual(terminal.sync_y(-1), 0.0)
        self.assertAlmostEqual(terminal.sync_y(0.12 - 1e-9), 14, delta=0.1)  # recogida: la imagen cae 14 px
        self.assertAlmostEqual(terminal.sync_y(0.12 + 1e-6), -30, delta=0.1)  # impacto: salta −30
        self.assertLess(abs(terminal.sync_y(1.5)), 1.0)  # cola: vuelve a su sitio
        self.assertEqual(terminal.sync_y(terminal.SYNC), 0.0)
        self.assertTrue(1.2 <= terminal.SYNC <= 1.8)
        self.assertGreater(terminal.gather(0.06), 0)
        self.assertEqual(terminal.decrypted(0.05, 20), 20)  # antes del impacto se lee
        self.assertEqual(terminal.decrypted(0.3, 20), 0)  # caracteres aleatorios
        self.assertEqual(terminal.decrypted(0.4 + 0.031 * 5, 20), 5)  # 30 ms por carácter, de izquierda a derecha
        self.assertEqual(terminal.decrypted(1.35, 60), 60)  # una línea larga termina en ≤ 0,9 s
        self.assertNotEqual(terminal.glyph(3, 0.20), terminal.glyph(3, 0.26))  # cambian cada 50 ms
        self.assertEqual(terminal.glyph(3, 0.20), terminal.glyph(3, 0.21))
        frames = [terminal.flash(i / 60) for i in range(120)]
        self.assertLessEqual(max(frames), 0.18)  # fotosensibilidad
        self.assertLessEqual(sum(f > 0 for f in frames), 2)
        self.assertGreater(terminal.log_rate(0.5, 0.5, 0, 0, False, 0.5), terminal.log_rate(0.5, 0.5, 0, 0, False, -1) + 10)
        self.assertGreater(terminal.log_rate(0.5, 0.5, 1, 0, False, -1), terminal.log_rate(0.5, 0.5, 0, 0, False, -1))
        self.assertLess(terminal.log_rate(0.5, 0.5, 0, 1, False, -1), terminal.log_rate(0.5, 0.5, 0, 0, False, -1))
        self.assertIsNone(terminal.roll(1.0))
        self.assertGreater(terminal.snow(0.2), 0)
        self.assertEqual(terminal.snow(0.5), 0.0)

    def test_apagado(self):
        self.assertIsNone(terminal.power(10, 0))
        self.assertIsNone(terminal.power(50, 60))
        sx, sy, _ = terminal.power(58.5 + 0.44, 60)
        self.assertLess(sy, 0.05)  # primero se aplasta en vertical
        self.assertEqual(sx, 1.0)
        sx, sy, dot = terminal.power(59.4, 60)
        self.assertLess(sx, 0.01)  # luego queda un punto que se apaga
        self.assertTrue(0 < dot < 1)
        self.assertEqual(terminal.power(60.5, 60)[2], 0.0)
        self.assertLess(terminal.band(0), terminal.band(3))
        self.assertEqual(len(terminal.log_lines(5)), 48)
        self.assertEqual(terminal.log_lines(5), terminal.log_lines(5))


class TestTerminalPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win._apply_style("terminal")
        win.set_lyrics("", MODEL)
        return win

    def test_tildes(self):
        from brillomusical import terminal_view
        from tests.test_tildes import ink_rows
        for kind in ("ghost", "phos", "hot"):
            pm, _ = terminal_view.row_pm({}, 100, "ÁÉÍÓÚÑ", (False,) * 6, kind, (51, 255, 153), 1.0, True)
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0, kind)  # la fila 0 es transparente: la tilde no se corta
            self.assertLess(last, h - 1, kind)

    def test_pinta_pausa_y_cachés(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.reserve_right(200)
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 199.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.set_drop()
            for _ in range(8):
                win.drop_t -= 0.05
                win.render(pm)
            self.assertIn("terminal", win.views)
            win.drop_t = win.beat_t = -1e9
            win.finish.draw = lambda *a, **k: None  # el grano común de la ventana va por reloj: fuera del estilo
            win.set_snapshot(snap(1.3))
            for _ in range(12):  # horneados repartidos: que esté todo
                win.render(pm)
            a = pm.toImage()
            time.sleep(0.03)
            win.render(pm)
            self.assertEqual(a, pm.toImage(), setting)  # en pausa, dos fotogramas iguales
            win.close()
        from brillomusical import constellation, quality
        from tests.test_constellation import Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 else f"p{i}x{j}",
                                        j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("terminal")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["terminal"]
        self.assertLessEqual(len(st["rows"]), 120)
        self.assertLessEqual(len(st["lines"]), 12)
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno) y barrido reproduciendo cruzando un cambio
        de línea: 2.ª pasada < 14 ms, 1.ª < 25 ms por fotograma (× FACTOR_CI)."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            for pos in (0.0, 0.5, 1.05, 1.2):
                win.set_snapshot(snap(pos))
                win.render(pm)
            best = 1e9
            for _ in range(5):
                t0 = time.perf_counter()
                for _ in range(10):
                    win.beat()
                    win.render(pm)
                best = min(best, (time.perf_counter() - t0) / 10 * 1000)
            self.assertLess(best, 14 * FACTOR_CI, setting)
            win.close()
            win = self._win(setting)
            win.set_snapshot(dict(snap(0.0), playing=True))
            win.render(pm)  # ventana recién abierta: el grano común de la ventana se hornea aquí
            worst = []
            for _ in range(2):
                mx = 0.0
                for i in range(90):  # 0,3 → 1,74 s: cruza el cambio a «y yo a ti» (1,0 s)
                    win.set_snapshot(dict(snap(0.3 + i * 0.016), playing=True))
                    t0 = time.perf_counter()
                    win.render(pm)
                    mx = max(mx, (time.perf_counter() - t0) * 1000)
                worst.append(mx)
            self.assertLess(worst[0], 25 * FACTOR_CI, setting)
            self.assertLess(worst[1], 14 * FACTOR_CI, setting)
            win.close()


if __name__ == "__main__":
    unittest.main()

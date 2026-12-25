"""Terminal: color del fósforo, filas, tecleo por letra, persistencia, cursor, scroll y reinicio del CRT."""
import colorsys
import unittest

from brillomusical import color, terminal


class TestTerminal(unittest.TestCase):
    def test_fosforo_legible_y_menos_saturado(self):
        for rgb in ((128, 128, 128), (10, 20, 60), (250, 240, 180), (230, 60, 60)):
            ph = terminal.phosphor(rgb)
            _, l, s = colorsys.rgb_to_hls(*(c / 255 for c in ph))
            self.assertAlmostEqual(l, 0.70, delta=0.02)
            self.assertLessEqual(s, 0.57)
            self.assertGreaterEqual(color.contrast(ph, terminal.BG), 4.5, rgb)
        h, _, _ = colorsys.rgb_to_hls(*(c / 255 for c in terminal.phosphor((128, 128, 128))))
        self.assertAlmostEqual(h, terminal.GREEN_HUE, delta=0.02)  # portada gris: verde clásico
        self.assertGreater(sum(terminal.hot((100, 200, 100))), sum((100, 200, 100)))

    def test_filas(self):
        text = "> " + "uno dos tres cuatro cinco seis"
        rows = terminal.wrap(text, 12)
        self.assertEqual(rows[0][0], 0)
        self.assertEqual(rows[-1][1], len(text))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(rows, rows[1:])))  # sin huecos ni solapes
        self.assertTrue(all(e - s <= 12 - (2 if i else 0) for i, (s, e) in enumerate(rows)))
        self.assertEqual(terminal.wrap("> ", 40), [(0, 2)])
        long = terminal.wrap("> " + "x" * 50, 10)  # palabra larguísima: corte duro, sin bucle infinito
        self.assertEqual(long[-1][1], 52)

    def test_tecleo(self):
        words = ["hola", "mundo"]
        ct = terminal.char_times(10.0, 12.0, [10.0, 10.5], words, 7)
        self.assertEqual(len(ct), len("> hola mundo"))
        self.assertTrue(all(t < 10.0 for t in ct[:2]))  # el prompt ya está escrito
        self.assertEqual(ct[2], 10.0)  # la primera letra cae justo al empezar la palabra
        self.assertEqual(ct[7], 10.5)
        self.assertTrue(all(a <= b for a, b in zip(ct, ct[1:])))  # siempre creciente
        self.assertLess(ct[6], 10.5)  # la palabra termina de escribirse antes de la siguiente
        gaps = [b - a for a, b in zip(ct[2:6], ct[3:7])]
        self.assertGreater(max(gaps) - min(gaps), 1e-3)  # irregular, como una persona
        self.assertEqual(ct, terminal.char_times(10.0, 12.0, [10.0, 10.5], words, 7))  # determinista
        self.assertEqual(len(terminal.char_times(0, 1, [], [], 1)), 2)  # línea vacía: solo el prompt
        self.assertEqual(len(terminal.char_times(0, 1, [0.0], ["a", "b"], 1)), 5)  # faltan tiempos: sin fallo

    def test_persistencia_y_cursor(self):
        self.assertEqual(terminal.heat(0), 1.0)
        self.assertEqual(terminal.heat(terminal.HEAT), 0.0)
        self.assertEqual(terminal.heat(-1), 0.0)
        self.assertGreater(terminal.heat(0.1), terminal.heat(0.3))
        self.assertTrue(terminal.cursor_on(5.0, 4.9, 5.1))  # tecleando: fijo
        blink = [terminal.cursor_on(5.0 + i / 20, 5.0, None) for i in range(40)]
        self.assertTrue(blink[0])
        flips = sum(a != b for a, b in zip(blink, blink[1:]))
        self.assertLessEqual(flips, 4)  # 1 Hz: dos cambios por segundo

    def test_scroll_niveles_y_reinicio(self):
        self.assertEqual(terminal.scroll(0), 0.0)
        self.assertEqual(terminal.scroll(1), 1.0)
        self.assertGreater(terminal.scroll(0.1, short=True), terminal.scroll(0.1))
        self.assertEqual(terminal.level(0, 0), 1.0)
        self.assertAlmostEqual(terminal.level(1, 0), 1.0)
        self.assertAlmostEqual(terminal.level(1, 5), terminal.LEVELS[1])
        self.assertAlmostEqual(terminal.level(len(terminal.LEVELS), 5), 0.0)
        self.assertGreaterEqual(min(terminal.LEVELS), 0.25)  # lo que debe leerse, nunca por debajo del 25 %
        self.assertEqual(terminal.reset(-1), (1.0, 0.0))
        self.assertEqual(terminal.reset(0.30), (1.0, 0.0))
        hidden = sum(terminal.reset(i / 1000)[0] < 0.3 for i in range(300))
        self.assertLessEqual(hidden, 120)  # la línea activa no desaparece más de 120 ms
        sy, flash = terminal.reset(0.085)
        self.assertLess(sy, 0.05)
        self.assertEqual(flash, 1.0)
        self.assertTrue(all(0 < terminal.reset(i / 100)[0] <= 1 for i in range(36)))
        self.assertLess(terminal.band(0), terminal.band(3))

    def test_palabra_en_curso(self):
        words, times = ["hola", "mundo"], [1.0, 2.0]
        self.assertIsNone(terminal.word_span(2, words, times, 0.5))
        self.assertEqual(terminal.word_span(2, words, times, 1.5), (2, 6))
        self.assertEqual(terminal.word_span(2, words, times, 9.0), (7, 12))
        self.assertEqual(terminal.word_span(2, [], [], 9.0), None)
        self.assertLess(terminal.TYPED, 1.0)


if __name__ == "__main__":
    unittest.main()

"""Cartel: colores con contraste, bloques deterministas, máscaras sin solaparse, palabra grande y drop."""
import unittest

from brillomusical import color, poster

LINES = [[(0.0, "yo", False), (0.4, "te", False), (1.6, "(oh)", True)],
         [(1.0, "y", False), (1.4, "yo", False)],
         []]


class TestPoster(unittest.TestCase):
    def test_paleta_legible(self):
        for rgb in ((230, 60, 60), (20, 30, 80), (250, 240, 160), (128, 128, 128), (0, 0, 0), (255, 255, 255)):
            bg, ink, acc = poster.palette(rgb)
            self.assertIn(ink, ((0, 0, 0), (255, 255, 255)))
            self.assertGreaterEqual(color.contrast(bg, ink), 4.5, rgb)  # la línea pequeña también se lee
            self.assertGreaterEqual(color.contrast(acc, ink), 3.0, rgb)
            if rgb[0] != rgb[1]:  # con color: el acento no vibra con el fondo (separados en L*)
                self.assertGreaterEqual(abs(poster.lstar(acc) - poster.lstar(bg)), 30, rgb)
            dbg, dink, dacc = poster.drop_palette((bg, ink, acc))
            self.assertEqual(dink, ink)
            self.assertLess(abs(poster.lstar(dbg) - poster.lstar(bg)), 9, rgb)  # drop: cambia el tono, no el brillo
        bg, _, acc = poster.palette((20, 30, 80))
        self.assertGreater(max(acc) - min(acc), 120)  # fondo marino: acento vivo, no un ocre apagado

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
        self.assertEqual(poster.seed(1, 2, "yo"), poster.seed(1, 2, "yo"))

    def test_mascara_sin_solaparse(self):
        for i in range(40):
            side, new, old = poster.wipe(i / 100, 7)
            self.assertIn(side, ("up", "right"))
            self.assertLessEqual(new + old, 1 + 1e-9)  # la que sale no pisa a la que entra
        self.assertEqual(poster.wipe(1.0, 7)[1:], (1.0, 0.0))
        self.assertEqual(poster.wipe(0.0, 7)[1:], (0.0, 1.0))
        self.assertEqual(poster.wipe(0.04, 7, light=True), (None, 0.7, 0.0))  # Ligera: fundido, sin máscara
        self.assertGreater(poster.wipe(0.0, 7, light=True)[1], 0.3)  # nunca un fotograma sin palabra

    def test_palabra_grande(self):
        flat = poster.flatten(LINES)
        self.assertEqual(poster.cursor(flat, -1), (None, None))
        self.assertEqual(poster.cursor(flat, 0.1), ((0, 0), None))
        self.assertEqual(poster.cursor(flat, 1.1), ((1, 0), (0, 1)))  # dúo: lo último que se cantó, no la línea
        self.assertEqual(poster.cursor(flat, 9), ((1, 1), (1, 0)))  # el coro no va en grande
        self.assertEqual(poster.cursor([], 3), (None, None))

    def test_curvas_y_drop(self):
        self.assertEqual(poster.out_expo(0), 0)
        self.assertEqual(poster.out_expo(1), 1)
        self.assertGreater(poster.out_expo(0.2), 0.7)  # sale disparada y frena
        self.assertLess(poster.in_cubic(0.5), 0.2)
        self.assertEqual(poster.drop_k(-1), 0)
        self.assertEqual(poster.drop_k(0.3), 0)
        self.assertAlmostEqual(poster.drop_k(poster.DROP_IN), 1)
        self.assertGreater(poster.drop_k(0.04), 0.8)  # sube rápido y baja suave
        self.assertLess(poster.drop_k(0.2), poster.drop_k(0.12))
        flat = poster.flatten(LINES)
        self.assertEqual(poster.progress(flat, -1), 0)
        self.assertAlmostEqual(poster.progress(flat, 0.2), 0.5)
        self.assertEqual(poster.progress(flat, 99), 1)
        cols, cw, gut, left, right = poster.grid(1280, 720, 300)
        self.assertAlmostEqual(left, poster.MARGIN * 980)
        self.assertAlmostEqual(cols[poster.COLS] - gut, right)


if __name__ == "__main__":
    unittest.main()

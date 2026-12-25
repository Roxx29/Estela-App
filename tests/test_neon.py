"""Neón: color del tubo, encendido con tartamudeo, drop, línea anterior y ondas del reflejo."""
import colorsys
import unittest

from brillomusical import neon


class TestNeon(unittest.TestCase):
    def test_tubo_vivo_con_portada_gris(self):
        for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250), (230, 60, 60)):
            _, l, s = colorsys.rgb_to_hls(*(c / 255 for c in neon.tube(rgb)))
            self.assertGreaterEqual(s, 0.69, rgb)
            self.assertGreaterEqual(l, 0.54, rgb)
        self.assertNotEqual(neon.accent((230, 60, 60)), neon.tube((230, 60, 60)))

    def test_brillo(self):
        self.assertEqual(neon.brightness(-1, 0.5, 7), neon.OFF)
        for seed in range(20):
            for i in range(60):
                b = neon.brightness(i / 100, 0.6, seed)
                self.assertGreaterEqual(b, neon.FLOOR)
                self.assertLessEqual(b, 1.05)
            self.assertEqual(neon.brightness(0.1, 0.6, seed), neon.brightness(0.1, 0.6, seed))  # determinista
        self.assertAlmostEqual(neon.brightness(5.0, 0.6, 7), neon.SUNG)
        self.assertGreater(neon.brightness(0.02, 0.6, 7), 0.9)  # primer destello
        self.assertLess(neon.brightness(0.07, 0.6, 7), 0.6)  # caída
        for dur in (0.0, 0.1):  # palabra muy corta o de duración 0: sin fallo
            self.assertGreaterEqual(neon.brightness(0.05, dur, 7), neon.FLOOR)
        self.assertLess(neon.brightness(0.01, 0.6, 7, stutter=False), 0.6)  # sin tartamudeo: sube suave
        self.assertGreater(neon.brightness(0.3, 0.6, 7, stutter=False), 0.9)

    def test_un_tartamudeo_cada_035(self):
        starts = [i * 0.1 for i in range(20)]  # rap rápido
        on = [t for t, s in zip(starts, neon.stutters(starts)) if s]
        self.assertGreater(len(on), 1)
        self.assertTrue(all(b - a >= neon.GAP - 1e-9 for a, b in zip(on, on[1:])))
        self.assertEqual(neon.stutters([]), [])
        self.assertEqual(neon.stutters([3.0]), [True])
        # entre líneas también: la línea anterior tartamudeó en 0,9 s
        self.assertEqual(neon.stutters([1.0, 1.5], last=0.9), [False, True])

    def test_drop_linea_anterior_y_ondas(self):
        self.assertEqual(neon.drop(-1), 1.0)
        self.assertEqual(neon.drop(0.04), neon.FLOOR)
        self.assertGreater(neon.drop(0.09), 1.2)
        self.assertEqual(neon.drop(2), 1.0)
        self.assertAlmostEqual(neon.prev_line(0), neon.SUNG)
        self.assertAlmostEqual(neon.prev_line(3), neon.OFF)
        self.assertLess(neon.prev_line(0.28), neon.prev_line(0.24))  # parpadeo hacia 0,25 s
        self.assertLessEqual(abs(neon.ripple(10, 1.0)), 3)  # sin golpe
        self.assertLessEqual(abs(neon.ripple(10, 1.0, 0.0)), 7)
        # la onda del golpe viaja hacia delante: a los 0,2 s agita la franja 120, no la del horizonte
        calm = lambda y: abs(neon.ripple(y, 1.0, 0.2) - neon.ripple(y, 1.0))  # noqa: E731
        self.assertGreater(max(calm(y) for y in range(100, 140)), 1.0)
        self.assertLess(max(calm(y) for y in range(0, 20)), 0.05)
        self.assertEqual(neon.warm(0.3), 0.0)
        self.assertGreater(neon.warm(0.05), 0.4)


if __name__ == "__main__":
    unittest.main()

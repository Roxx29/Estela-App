"""Vinilo: giro a 33⅓ rpm, golpes y scratch, caídas al surco, arco de letras, brazo y opacidades."""
import math
import unittest

from brillomusical import vinyl


class TestVinyl(unittest.TestCase):
    def test_giro_33_rpm_y_pausa(self):
        self.assertEqual(vinyl.spin(0), 0.0)
        self.assertAlmostEqual(vinyl.spin(11) - vinyl.spin(10), 200.0, places=3)  # 33⅓ rpm, ya lanzado
        self.assertLess(vinyl.spin(0.1), 200 * 0.1)  # arranque suave
        self.assertEqual(vinyl.rotation(5.0), vinyl.rotation(5.0))  # misma posición, mismo dibujo (pausa)

    def test_golpe_vuelve_y_ligera_sin_golpe(self):
        self.assertEqual(vinyl.kick([]), 0.0)
        peak = vinyl.kick([vinyl.KICK_TAU])
        self.assertAlmostEqual(peak, vinyl.KICK_DEG)
        self.assertLess(vinyl.kick([2.0]), 1e-9)  # pasado el golpe, vuelve a su sitio
        self.assertEqual(vinyl.rotation(3.0, [0.07], light=True), vinyl.spin(3.0))

    def test_scratch(self):
        self.assertEqual(vinyl.scratch(-1), 0.0)
        self.assertAlmostEqual(vinyl.scratch(vinyl.SCRATCH_BACK), -vinyl.SCRATCH_DEG)
        self.assertEqual(vinyl.scratch(vinyl.SCRATCH_T), 0.0)
        for i in range(41):
            self.assertLessEqual(vinyl.scratch(i / 100), 0.0)

    def test_caidas_y_surcos(self):
        self.assertEqual(vinyl.fall_times([0.0, 0.4, 0.8], 5.0), [0.4, 0.8, 0.8 + vinyl.HOLD])
        self.assertEqual(vinyl.fall_times([0.0, 0.4], 0.2), [0.4, 0.4])  # nunca antes de empezar
        self.assertEqual(vinyl.fall_times([], 3.0), [])
        self.assertEqual(vinyl.fall(0.0), 0.0)
        self.assertEqual(vinyl.fall(10.0), 1.0)
        self.assertGreater(vinyl.fall(0.15, short=True), vinyl.fall(0.15))
        radii = [vinyl.spiral(t / 10) for t in range(300)]
        self.assertTrue(all(vinyl.INNER <= r <= vinyl.OUTER for r in radii))  # sin pisar la etiqueta
        self.assertGreater(vinyl.INNER, vinyl.LABEL + 0.05)
        self.assertGreater(vinyl.spiral(1.0), vinyl.spiral(2.0))  # la espiral va hacia dentro
        self.assertAlmostEqual(vinyl.spiral(0.0), vinyl.OUTER)
        self.assertAlmostEqual((vinyl.landing(3.0) + vinyl.spin(3.0)) % 360, 180.0)  # cae a las 9
        c = vinyl.word_centers([1.0, 1.01], [30, 30], [200, 200], 10)  # casi a la vez: la segunda, detrás
        self.assertAlmostEqual(c[0] - c[1], math.degrees(70 / 200))
        c = vinyl.word_centers([1.0, 1.5], [30, 30], [200, 200], 10)
        self.assertAlmostEqual(c[1], vinyl.landing(1.5))

    def test_arco(self):
        self.assertEqual(vinyl.arc_layout([], 100, 0), [])
        a = vinyl.arc_layout([10] * 5, 100, 180)
        self.assertTrue(all(x > y for x, y in zip(a, a[1:])))  # antihorario
        self.assertAlmostEqual(a[0] - a[1], math.degrees(0.1))
        b = vinyl.arc_layout([10] * 200, 50, 0)  # no cabe: se aprieta
        self.assertLessEqual(b[0] - b[-1], vinyl.MAX_ARC)

    def test_opacidad_y_destello(self):
        self.assertEqual(vinyl.letter_alpha(0, 60), 1.0)
        self.assertEqual(vinyl.letter_alpha(60, 60), 0.0)
        self.assertGreaterEqual(vinyl.letter_alpha(40, 60), 0.35)
        self.assertAlmostEqual(vinyl.glint(vinyl.LIGHT_DEG), 1.0)
        self.assertAlmostEqual(vinyl.glint(vinyl.LIGHT_DEG + 180), 1.0)
        self.assertLess(vinyl.glint(vinyl.LIGHT_DEG + 90), 0.01)

    def test_brazo(self):
        d, length = 400.0, 320.0
        for r in (100.0, 250.0):
            a = math.radians(vinyl.arm_reach(d, length, r))
            self.assertAlmostEqual(math.sqrt(d * d + length * length - 2 * d * length * math.cos(a)), r, places=6)
        self.assertGreater(vinyl.needle(0, 200), vinyl.needle(150, 200))  # la aguja avanza hacia dentro
        self.assertEqual(vinyl.arm_in(0, 200), 0.0)
        self.assertAlmostEqual(vinyl.arm_in(10, 200), 1.0)
        self.assertLess(vinyl.arm_in(199.9, 200), 0.05)  # se levanta al final
        self.assertEqual(vinyl.needle(5, 0), 0.93)


if __name__ == "__main__":
    unittest.main()

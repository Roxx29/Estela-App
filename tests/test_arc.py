"""Arco de la canción: ambiente suavizado, estribillo, final, fuerza total, cámara y lectura de la ventana."""
import types
import unittest

from brillomusical import arc


class TestArc(unittest.TestCase):
    def test_ambiente_sin_saltos(self):
        st = {}
        self.assertEqual(arc.mood_level(st, "calm", 0.0), arc.MOOD["calm"])
        self.assertEqual(arc.mood_level(st, "intense", 10.0), arc.MOOD["calm"])  # empieza la rampa
        mid = arc.mood_level(st, "intense", 10.0 + arc.RAMP / 2)
        self.assertTrue(arc.MOOD["calm"] < mid < arc.MOOD["intense"])
        self.assertEqual(arc.mood_level(st, "intense", 10.0 + arc.RAMP), arc.MOOD["intense"])
        st2 = {}  # cambio a mitad de rampa: parte de donde estaba
        arc.mood_level(st2, "calm", 0.0)
        arc.mood_level(st2, "intense", 1.0)
        here = arc.mood_level(st2, "intense", 1.0 + arc.RAMP / 2)
        self.assertAlmostEqual(arc.mood_level(st2, "normal", 1.0 + arc.RAMP / 2), here)

    def test_estribillo_y_final(self):
        self.assertEqual(arc.chorus_level(None, False, True, 5), 0.0)
        self.assertEqual(arc.chorus_level(2, False, True, 0.0), 0.0)
        self.assertEqual(arc.chorus_level(2, False, True, arc.CHORUS_IN), 1.0)
        self.assertEqual(arc.chorus_level(3, True, False, 0.0), 1.0)  # sale despacio
        self.assertEqual(arc.chorus_level(3, True, False, arc.CHORUS_OUT), 0.0)
        self.assertEqual(arc.chorus_level(3, True, True, 0.0), 1.0)  # dos estribillos seguidos: sin bache
        self.assertEqual(arc.outro_level(4, 5, arc.OUTRO_IN, 10, 200), 1.0)
        self.assertEqual(arc.outro_level(0, 1, 9, 10, 200), 0.0)  # una sola estrofa no es «final»
        self.assertEqual(arc.outro_level(1, 5, 0, 195, 200), 1.0)  # último 10 % de la canción
        self.assertEqual(arc.outro_level(1, 5, 0, 50, 0), 0.0)  # sin duración

    def test_fuerza(self):
        calm = arc.lift_of(arc.MOOD["calm"], 0, 0, 0)
        verse = arc.lift_of(arc.MOOD["normal"], 0, 0, 0.5)
        chorus = arc.lift_of(arc.MOOD["normal"], 1, 0, 0.5)
        self.assertTrue(calm < verse < chorus <= 1.0)
        self.assertEqual(arc.lift_of(1, 1, 1, 1), 1.0)
        self.assertGreater(arc.lift_of(arc.MOOD["calm"], 0, 1, 0), 0.4)  # el drop cambia la escena aunque sea calma

    def test_camara(self):
        dx, dy, z = arc.camera(0.0)
        self.assertEqual(arc.camera(12.3, 0.5), arc.camera(12.3, 0.5))  # solo de la posición
        for t in range(0, 400, 7):
            dx, dy, z = arc.camera(t / 3, 1.0, 1.0, 1.0)
            self.assertLess(abs(dx), 0.02)
            self.assertLess(abs(dy), 0.012)
            self.assertTrue(1.0 <= z <= 1.07)
        a, b = arc.camera(10.0, 0.5), arc.camera(10.0 + 1 / 60, 0.5)  # sin tirones entre fotogramas
        self.assertLess(abs(a[0] - b[0]), 0.0005)

    def test_lee_la_ventana(self):
        lines = [(0.0, "a b"), (2.0, "c d"), (4.0, "e f"), (6.0, "a b"), (8.0, "x y")]
        win = types.SimpleNamespace(lines=lines, groups=[[0], [1], [2], [3], [4]], chorus={0, 3}, mood="intense",
                                    drop_t=-1e9, beat_t=-1e9, backdrop=types.SimpleNamespace(energy=0.4),
                                    snap={"duration": 100.0},
                                    line_index=lambda pos: max(-1, sum(1 for t, _ in lines if t <= pos) - 1))
        st = {}
        a = arc.read(win, st, 0.0, 6.0 + arc.CHORUS_IN)
        self.assertEqual((a.part, a.stanza, a.chorus), ("chorus", 3, 1.0))
        self.assertAlmostEqual(a.progress, 0.066, places=2)
        a = arc.read(win, st, 0.0, 8.0 + arc.OUTRO_IN)
        self.assertEqual(a.part, "outro")
        self.assertEqual(a.chorus, 0.0)
        win.drop_t = 0.0
        self.assertGreater(arc.read(win, st, 0.1, 5.0).drop, 0.9)
        win.lines, win.groups = [], []
        a = arc.read(win, {}, 0.0, 1.0)
        self.assertEqual((a.stanza, a.part), (-1, "verse"))



class TestCruce(unittest.TestCase):
    def test_crossfade(self):
        for oe, ns in ((9.0, 10.0), (10.0, 10.0), (9.95, 10.0), (0.0, 20.0)):
            t0 = arc.cross_start(oe, ns)
            for k in range(-30, 40):
                o, n = arc.crossfade(t0 + k * 0.01, oe, ns)
                self.assertFalse(o > 0.4 and n > 0.4)
                self.assertGreater(o + n, 0.15)
            self.assertEqual(arc.crossfade(t0 + 0.22, oe, ns)[0], 0.0)
        self.assertEqual(arc.crossfade(10.13, 10.0, 10.0)[0], 0.0)  # aceleración

    def test_pair_y_salto(self):
        times, ends = [0.0, 2.0, 4.0], [1.5, 3.9, 6.0]
        self.assertEqual(arc.pair(times, ends, 1.0), (-1, 0))
        self.assertEqual(arc.pair(times, ends, 1.8), (0, 1))
        self.assertEqual(arc.pair(times, ends, 5.0), (1, 2))
        st = {}
        self.assertEqual(arc.seek_fade(st, 1.0), 1.0)
        self.assertEqual(arc.seek_fade(st, 9.0), 0.0)
        self.assertEqual(arc.seek_fade(st, 9.2), 1.0)


if __name__ == "__main__":
    unittest.main()

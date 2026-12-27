import math
import unittest

from brillomusical import kinetic


class TestKinetic(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(kinetic.wrap([10, 10, 10], 2, 22), [[0, 1], [2]])
        self.assertEqual(kinetic.wrap([50, 10], 2, 22), [[0], [1]])  # palabra larga sola
        self.assertEqual(kinetic.wrap([], 2, 22), [])

    def test_efectos_terminan_en_su_sitio_y_sin_nan(self):
        for group in kinetic.EFFECTS.values():
            for eff in group:
                for e in (0.0, 1.0):
                    for tw in (-1.0, 0.0, 0.05, 0.3, 5.0):
                        dy, s, a, fill = kinetic.word_state(eff, 3, tw, 0.5, 0.1, e, 1.0, 12.3)
                        self.assertTrue(all(math.isfinite(v) for v in (dy, s, a)), eff)
                        self.assertTrue(0 <= a <= 1)
                dy, s, a, fill = kinetic.word_state(eff, 3, 5.0, 0.5, 6.0, 0.0, 0.0, 0.0)
                if eff != "wave":  # el vaivén oscila; los demás acaban quietos y visibles
                    self.assertAlmostEqual(dy, 0, places=6)
                self.assertAlmostEqual(s, 1)
                self.assertAlmostEqual(a, 1)
                self.assertIn(fill, (None, 1.0))

    def test_pendientes_tenues(self):
        _, _, a, _ = kinetic.word_state("pop", 0, -1.0, 0.5, 2.0)
        self.assertAlmostEqual(a, kinetic.PENDING_ALPHA)

    @unittest.skipIf(kinetic.PUBLISHED == kinetic.STYLES, "rama estela-todos: todos visibles")
    def test_eleccion(self):
        self.assertIn(kinetic.pick(7, "calm"), kinetic.EFFECTS["calm"])
        self.assertIn(kinetic.pick(7, "raro"), kinetic.EFFECTS["normal"])
        self.assertEqual(kinetic.next_style("constellation"), "kinetic")
        self.assertEqual(kinetic.next_style("kinetic"), "ribbon")
        self.assertEqual(kinetic.next_style("ribbon"), "loco")
        self.assertEqual(kinetic.next_style("loco"), "auto")
        self.assertEqual(kinetic.next_style("auto"), "constellation")
        self.assertEqual(kinetic.next_style("nyc"), "auto")  # oculto: vuelve al principio

    @unittest.skipIf(kinetic.PUBLISHED == kinetic.STYLES, "rama estela-todos: todos visibles")
    def test_solo_publicados(self):
        """Menú, tecla L y mando solo ven los publicados; Automático no elige ocultos."""
        self.assertEqual(kinetic.SETTINGS, ("auto", "constellation", "kinetic", "ribbon", "loco"))
        self.assertTrue(set(kinetic.PUBLISHED) <= set(kinetic.STYLES))
        for genre in ("Heavy Metal", "Jazz", "K-Pop", "Hip-Hop/Rap", "Dance", "Folk"):
            self.assertIn(kinetic.style_for(genre), kinetic.PUBLISHED + (None,), genre)
        self.assertEqual(kinetic.style_for("Rock"), "kinetic")
        self.assertEqual(kinetic.style_for("R&B/Soul"), "ribbon")

    def test_estilo_por_genero(self):
        for genre, style in (("Hip-Hop/Rap", "nyc"), ("R&B/Soul", "ribbon"), ("Pop Latino", "kinetic"),
                             ("K-Pop", "poster"), ("Rock", "kinetic"), ("Dance", "neon"), ("Electronic", "neon"),
                             ("House", "cubes"), ("Disco", "lava"), ("Synth-Pop", "neon"), ("Classical", "constellation"),
                             ("Singer/Songwriter", "chalk"), ("ALTERNATIVE", "terminal"), ("Jazz", "vinyl"),
                             ("Soundtrack", "dust"), ("Ambient", "aurora"), ("Indie Pop", "poster"), ("Indie Rock", "ribbon"),
                             ("Heavy Metal", "storm"), ("Folk", "ink"), ("Pop", "kinetic"),
                             ("Christian & Gospel", "glass"), ("Opera", "glass"), ("Children's Music", "chalk"),
                             ("J-Pop", "origami"), ("French Pop", "origami"), ("Anime", "origami"), ("Funk", "lava"),
                             ("Psychedelic Rock", "lava"), ("Reggae", "tide"), ("Reggaeton", "kinetic"),
                             ("Bossa Nova", "tide"), ("Chill Out", "tide"), ("Lo-Fi Chill", "ribbon"),
                             ("Tropical Latin", "tide"), ("World", "constellation"), ("Video Game", "arcade"), ("Trance", "hologram"),
                             ("Chillwave", "hologram"), ("Punk", "comic"), ("Hard Rock", "storm"), ("Musicals", "marquee"),
                             ("Holiday", "fireworks"), ("Salsa y Tropical", "fireworks"), ("New Wave", "flap"),
                             ("Classical Crossover", "garden"), ("Baladas y Boleros", "garden"), ("Country", "stitch"),
                             ("Regional Mexicano", "stitch"), ("Psytrance", "tunnel"), ("Electro House", "laser"),
                             ("Synthwave", "prism"), ("Y2K Pop", "chrome"), ("Darkwave", "eclipse"), ("Mandopop", "lantern"),
                             ("Post-Punk", "ransom"), ("Shoegaze", "frost"), ("Trip-Hop", "noir"), ("Post-Rock", "blueprint")):
            self.assertEqual(kinetic.style_for(genre, kinetic.STYLES), style, genre)
        self.assertIsNone(kinetic.style_for(None))
        self.assertIsNone(kinetic.style_for(""))
        self.assertIsNone(kinetic.style_for("Comedy"))


if __name__ == "__main__":
    unittest.main()

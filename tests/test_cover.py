import unittest

from brillomusical import artwork, cover


class TestCoverLogic(unittest.TestCase):
    def test_ciclo_de_posiciones(self):
        self.assertEqual([cover.next_mode(m) for m in cover.MODES], ["top", "center", "hidden", "card"])
        self.assertEqual(cover.next_mode("raro"), "card")

    def test_tarjeta_dentro_de_la_ventana(self):
        for w, h in ((480, 270), (1280, 720), (2560, 1440)):
            g = cover.card_geometry(w, h)
            self.assertTrue(48 <= g["a"] <= 150)
            self.assertGreaterEqual(g["text_w"], 0)
            self.assertGreaterEqual(g["x"], 16)
            self.assertLessEqual(g["x"] + g["w"], w)
            self.assertLessEqual(g["y"] + g["h"], h - 16 + 1e-9)
            self.assertGreaterEqual(g["y"], 0)

    def test_zona_reservada_contiene_la_tarjeta(self):
        w, h = 1280, 720
        g = cover.card_geometry(w, h)
        x0, y0, x1, y1 = cover.avoid_rect("card", w, h)
        self.assertLessEqual(x0, g["x"] / w)
        self.assertLessEqual(y0, g["y"] / h)
        self.assertGreaterEqual(x1, (g["x"] + g["w"]) / w)
        self.assertGreaterEqual(y1, (g["y"] + g["h"]) / h)
        for mode in ("top", "center", "hidden"):
            self.assertIsNone(cover.avoid_rect(mode, w, h))

    def test_progreso(self):
        self.assertIsNone(cover.progress(10, 0))
        self.assertEqual(cover.progress(-5, 100), 0.0)
        self.assertEqual(cover.progress(500, 100), 1.0)
        self.assertAlmostEqual(cover.progress(25, 100), 0.25)


class TestArtwork(unittest.TestCase):
    results = [
        {"trackName": "Otra canción", "artistName": "Bizarrap", "artworkUrl100": "https://x/a/100x100bb.jpg"},
        {"trackName": "Toy en el Mic", "artistName": "Bizarrap & Milo j", "artworkUrl100": "https://x/b/100x100bb.jpg"},
    ]

    def test_elige_la_que_coincide(self):
        self.assertEqual(artwork.pick(self.results, "Toy en el Mic", "Bizarrap y Milo j"), "https://x/b/1000x1000bb.jpg")

    def test_sin_coincidencia_no_inventa(self):
        self.assertIsNone(artwork.pick(self.results, "Feather", "Sabrina Carpenter"))
        self.assertIsNone(artwork.pick([], "Feather", "Sabrina Carpenter"))

    def test_ignora_parentesis_y_mayusculas(self):
        res = [{"trackName": "Feather (Sped Up)", "artistName": "Sabrina Carpenter",
                "artworkUrl100": "https://u/100x100bb.png"}]
        self.assertEqual(artwork.pick(res, "FEATHER", "sabrina carpenter"), "https://u/1000x1000bb.png")

    def test_itunes_pide_1000(self):
        self.assertTrue(artwork.pick(self.results, "Toy en el Mic", "Bizarrap y Milo j").endswith("1000x1000bb.jpg"))

    def test_deezer_coincide_y_duracion(self):
        data = [{"title": "Otra", "duration": 180, "artist": {"name": "Queen"},
                 "album": {"cover_xl": "https://cdn-images.dzcdn.net/images/cover/a/1000x1000.jpg"}},
                {"title": "Bohemian Rhapsody (Remastered 2011)", "duration": 355, "artist": {"name": "Queen"},
                 "album": {"cover_xl": "https://cdn-images.dzcdn.net/images/cover/b/1000x1000.jpg"}}]
        self.assertEqual(artwork.pick_deezer(data, "Bohemian Rhapsody", "Queen", 354),
                         "https://cdn-images.dzcdn.net/images/cover/b/1000x1000.jpg")
        self.assertIsNone(artwork.pick_deezer(data, "Bohemian Rhapsody", "Queen", 200))  # otra versión
        self.assertEqual(artwork.pick_deezer(data, "Bohemian Rhapsody", "Queen", 0)[-14:], "b/1000x1000.jpg"[-14:])

    def test_deezer_rechaza_otro_host(self):
        data = [{"title": "Feather", "duration": 185, "artist": {"name": "Sabrina Carpenter"},
                 "album": {"cover_xl": "https://malo.example.com/x.jpg"}}]
        self.assertIsNone(artwork.pick_deezer(data, "Feather", "Sabrina Carpenter", 185))

    def test_rechaza_urls_que_no_son_https(self):
        res = [{"trackName": "Feather", "artistName": "Sabrina Carpenter", "artworkUrl100": "file:///C:/x/100x100bb.png"}]
        self.assertIsNone(artwork.pick(res, "Feather", "Sabrina Carpenter"))


if __name__ == "__main__":
    unittest.main()

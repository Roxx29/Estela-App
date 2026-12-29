import os
import unittest

from brillomusical import lyrics


class TestClean(unittest.TestCase):
    def test_quita_parentesis_de_video(self):
        self.assertEqual(lyrics.clean("Song (Official Video)", "Band"), ("Song", "Band"))

    def test_quita_corchetes_y_letra(self):
        self.assertEqual(lyrics.clean("Canción [Letra] (Remastered 2011)", "Grupo"), ("Canción", "Grupo"))

    def test_conserva_parentesis_utiles(self):
        self.assertEqual(lyrics.clean("Song (feat. X)", "Band"), ("Song (feat. X)", "Band"))

    def test_quita_topic_y_vevo(self):
        self.assertEqual(lyrics.clean("Song", "Band - Topic"), ("Song", "Band"))
        self.assertEqual(lyrics.clean("Song", "BandVEVO"), ("Song", "Band"))

    def test_separa_artista_guion_titulo(self):
        self.assertEqual(lyrics.clean("Band - Song (Lyrics)", ""), ("Song", "Band"))
        # vídeos de YouTube cualquiera
        self.assertEqual(lyrics.clean("Bad Bunny - DtMF | DeBÍ TiRAR MáS FOToS (Video Oficial)", "BadBunnyVEVO"),
                         ("DtMF", "Bad Bunny"))
        self.assertEqual(lyrics.clean("Karol G - Si Antes Te Hubiera Conocido Official Video", "Karol G Official"),
                         ("Si Antes Te Hubiera Conocido", "Karol G"))
        self.assertEqual(lyrics.clean("Canción (Videoclip) [Prod. X]", "Grupo"), ("Canción", "Grupo"))
        self.assertEqual(lyrics.clean("Lana Del Rey - Video Games", "LanaDelReyVEVO"), ("Video Games", "Lana Del Rey"))
        self.assertEqual(lyrics.clean("Canción - Video Oficial", "Grupo"), ("Canción", "Grupo"))
        self.assertEqual(lyrics.clean("TRUENO || RAIN III", "Trueno"), ("RAIN III", "TRUENO"))
        self.assertEqual(lyrics.clean("RAIN III | Trueno", "Trueno"), ("RAIN III", "Trueno"))
        self.assertEqual(lyrics.clean("TRUENO - RAIN III (Prod. Tatool)", "Trueno"), ("RAIN III", "TRUENO"))
        self.assertEqual(lyrics.clean("RAIN III", "Trueno"), ("RAIN III", "Trueno"))

    def test_artista_principal(self):
        self.assertEqual(lyrics.main_artist("A, B & C feat. D"), "A")
        self.assertEqual(lyrics.main_artist("A feat. D"), "A")


class TestParseLrc(unittest.TestCase):
    def test_parsea_y_ordena(self):
        text = "[ar:x]\n[00:12.50]Hola mundo\n[00:01.00]Primera\n[01:02.3]Tercera"
        self.assertEqual(lyrics.parse_lrc(text), [(1.0, "Primera"), (12.5, "Hola mundo"), (62.3, "Tercera")])

    def test_varias_marcas_en_una_linea(self):
        self.assertEqual(lyrics.parse_lrc("[00:01.00][00:05.00]Coro"), [(1.0, "Coro"), (5.0, "Coro")])

    def test_vacio(self):
        self.assertEqual(lyrics.parse_lrc(""), [])


class TestTiming(unittest.TestCase):
    lines = [(1.0, "uno dos"), (5.0, ""), (6.0, "tres")]

    def test_line_index(self):
        self.assertEqual(lyrics.line_index(self.lines, 0.5), -1)
        self.assertEqual(lyrics.line_index(self.lines, 1.0), 0)
        self.assertEqual(lyrics.line_index(self.lines, 5.5), 1)
        self.assertEqual(lyrics.line_index(self.lines, 100), 2)

    def test_word_times_reparte_por_longitud(self):
        starts = lyrics.word_times(self.lines, 0)
        self.assertEqual(len(starts), 2)
        self.assertEqual(starts[0], 1.0)
        self.assertTrue(1.0 < starts[1] < 5.0)

    def test_word_times_ultima_linea_maximo_6s(self):
        starts = lyrics.word_times([(10.0, "a bbbbbbbb")], 0)
        self.assertTrue(10.0 < starts[1] < 16.0)


class TestWordTags(unittest.TestCase):
    def test_etiquetas_por_palabra(self):
        lines = [(1.0, "<00:01.00>a <00:01.80>bb <00:02.50>c")]
        self.assertEqual(lyrics.word_times(lines, 0), [1.0, 1.8, 2.5])
        self.assertEqual(lyrics.words(lines[0][1]), ["a", "bb", "c"])

    def test_etiquetas_con_espacios_y_cierre(self):
        lines = [(1.0, "<00:01.00> Hola <00:01.80> mundo <00:02.50>")]
        self.assertEqual(lyrics.words(lines[0][1]), ["Hola", "mundo"])
        self.assertEqual(lyrics.word_times(lines, 0), [1.0, 1.8])

    def test_nota_larga_no_retrasa_palabras(self):
        starts = lyrics.word_times([(0.0, "a b"), (20.0, "c")], 0)
        self.assertLess(starts[1], 1.5)  # duración estimada: 0,5 s por palabra + 0,5


class TestClock(unittest.TestCase):
    def test_salta_al_empezar_y_en_pausa(self):
        c = lyrics.Clock()
        self.assertEqual(c.get(10.0, True, 0.0, "a"), 10.0)
        self.assertEqual(c.get(42.0, False, 0.5, "a"), 42.0)

    def test_nunca_retrocede_con_errores_pequenos(self):
        c = lyrics.Clock()
        prev = c.get(10.0, True, 0.0, "a")
        for i in range(1, 60):
            now = i / 60
            v = c.get(10.0 + now - 0.8, True, now, "a")  # Windows dice 0,8 s menos
            self.assertGreaterEqual(v, prev)
            prev = v

    def test_corrige_error_pequeno_en_3s(self):
        c = lyrics.Clock()
        c.get(10.0, True, 0.0, "a")
        for i in range(1, 181):
            now = i / 60
            v = c.get(10.0 + now + 0.3, True, now, "a")
        self.assertLess(abs(v - (10.0 + 3.0 + 0.3)), 0.03)

    def test_salta_con_error_grande_y_cambio_de_cancion(self):
        c = lyrics.Clock()
        c.get(10.0, True, 0.0, "a")
        self.assertEqual(c.get(30.0, True, 0.1, "a"), 30.0)
        self.assertEqual(c.get(1.0, True, 0.2, "b"), 1.0)


class TestOffsets(unittest.TestCase):
    def test_limite_y_tope(self):
        o = lyrics.Offsets({})
        o.add("k", 75)
        self.assertEqual(o.get("k"), 60.0)
        o.add("k", -0.25)
        self.assertAlmostEqual(o.get("k"), 59.75)
        for i in range(305):
            o.add(f"s{i}", 0.25)
        self.assertLessEqual(len(o.data), lyrics.Offsets.MAX)
        self.assertEqual(o.get("s0"), 0.0)  # la más antigua se olvida

    def test_reiniciar(self):
        o = lyrics.Offsets({"k": 1.0})
        o.reset("k")
        self.assertEqual(o.get("k"), 0.0)


class TestQuery(unittest.TestCase):
    def test_elige_la_duracion_mas_parecida(self):
        import urllib.error
        from unittest import mock

        def fake(endpoint, params):
            if endpoint == "get":
                raise urllib.error.HTTPError("u", 404, "x", None, None)
            return [{"duration": 182.5, "syncedLyrics": "[00:01.00]A"},
                    {"duration": 180.4, "syncedLyrics": "[00:01.00]B"},
                    {"duration": 300, "syncedLyrics": "[00:01.00]C"}]

        with mock.patch.object(lyrics, "_get", fake):
            self.assertEqual(lyrics._query("t", "a", "", 180.0), [(1.0, "B")])

    def test_video_con_canal_que_no_es_el_artista(self):
        import urllib.error
        from unittest import mock
        calls = []

        def fake(endpoint, params):
            calls.append(params)
            if endpoint == "get":
                raise urllib.error.HTTPError("u", 404, "x", None, None)
            if params.get("artist_name") == "Artista":  # solo encuentra con artista y canción separados
                return [{"duration": 200.0, "syncedLyrics": "[00:01.00]V"}]
            return []

        with mock.patch.object(lyrics, "_get", fake):
            # vídeo de 212 s (con intro) en un canal de recopilaciones: tolerancia de vídeo
            self.assertEqual(lyrics._query("Artista - Canción (feat. Y)", "Canal Música", "", 212.0), [(1.0, "V")])
            self.assertEqual(lyrics._query("Canción", "Grupo", "Álbum", 212.0), [])  # con álbum, ±3 s
        self.assertEqual(calls[0].get("album_name"), "")  # /get también sin álbum: LRCLIB la busca fuera

    def test_get_lento_no_es_sin_conexion(self):
        from unittest import mock

        def fake(endpoint, params):
            if endpoint == "get":
                raise TimeoutError("timed out")
            return [{"duration": 200.0, "syncedLyrics": "[00:01.00]S"}]

        with mock.patch.object(lyrics, "_get", fake):
            self.assertEqual(lyrics._query("Canción", "Grupo", "Álbum", 201.0), [(1.0, "S")])

        def none(endpoint, params):
            if endpoint == "get":
                raise TimeoutError("timed out")
            return []

        with mock.patch.object(lyrics, "_get", none):
            self.assertIsNone(lyrics._query("Canción", "Grupo", "Álbum", 201.0))  # sin letra, sin guardarlo

        def down(endpoint, params):
            raise OSError("sin red")

        with mock.patch.object(lyrics, "_get", down):
            with self.assertRaises(OSError):
                lyrics._query("Canción", "Grupo", "Álbum", 201.0)

    def test_letra_sin_tiempos_repartida(self):
        from unittest import mock

        def fake(endpoint, params):
            if endpoint == "get":
                return {"duration": 100.0, "syncedLyrics": None, "plainLyrics": "Uno\n\nDos dos\nTres"}
            return []

        with mock.patch.object(lyrics, "_get", fake):
            lines = lyrics._query("Canción", "Grupo", "Álbum", 100.0)
        self.assertIsInstance(lines, lyrics.Plain)  # no se guarda en caché
        self.assertEqual([t for _, t in lines], ["Uno", "Dos dos", "Tres"])
        times = [t for t, _ in lines]
        self.assertEqual(times, sorted(times))
        self.assertTrue(8 <= times[0] and times[-1] < 95)

    def test_motivo_del_fallo(self):
        import ssl
        import urllib.error
        self.assertIn("certificado", lyrics.reason(urllib.error.URLError(ssl.SSLCertVerificationError(
            "CERTIFICATE_VERIFY_FAILED"))))
        self.assertIn("no responde", lyrics.reason(TimeoutError("timed out")))
        self.assertIn("Sin conexión", lyrics.reason(OSError("getaddrinfo failed")))

    def test_error_del_servidor_no_es_sin_conexion(self):
        import urllib.error
        from unittest import mock

        def fake(endpoint, params):
            if endpoint == "get" or "q" not in params:
                raise urllib.error.HTTPError("u", 400, "x", None, None)
            return [{"duration": 200.0, "syncedLyrics": "[00:01.00]Q"}]

        with mock.patch.object(lyrics, "_get", fake):
            self.assertEqual(lyrics._query("Canción", "Canal", "", 205.0), [(1.0, "Q")])
            self.assertEqual(lyrics._query("Canción", "Grupo", "Álbum", 205.0), [])  # sin letra, no excepción

    def test_lrclib_caido_no_es_sin_letra(self):
        import tempfile
        import urllib.error
        from unittest import mock

        def bad_gateway(endpoint, params):
            raise urllib.error.HTTPError("u", 502, "Bad Gateway", None, None)

        with mock.patch.object(lyrics, "_get", bad_gateway), tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(lyrics, "CACHE", tmp), mock.patch.object(lyrics.providers, "PROVIDERS", []):
            self.assertIsNone(lyrics._query("Canción", "Grupo", "Álbum", 205.0))
            with self.assertRaises(OSError) as ctx:  # la app reintenta en vez de "Sin letra"
                lyrics.fetch("Canción", "Grupo", "Álbum", 205.0)
            self.assertEqual(os.listdir(tmp), [])  # y no se guarda "sin letra"
        self.assertIn("no responde", lyrics.reason(ctx.exception))

    def test_cache_de_antes_de_v2(self):
        import hashlib
        import json
        import tempfile
        from unittest import mock

        def down(endpoint, params):
            raise OSError("sin red")

        old = hashlib.sha1("grupo|canción|205".encode()).hexdigest()
        with mock.patch.object(lyrics, "_get", down), tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(lyrics, "CACHE", tmp), mock.patch.object(lyrics.providers, "PROVIDERS", []):
            with open(os.path.join(tmp, old + ".json"), "w", encoding="utf-8") as f:
                json.dump([[1.0, "Vieja"]], f)
            self.assertEqual(lyrics.fetch("Canción", "Grupo", "Álbum", 205.0), [(1.0, "Vieja")])
            with open(os.path.join(tmp, old + ".json"), "w", encoding="utf-8") as f:
                json.dump([], f)  # su "sin letra" no cuenta: se busca otra vez
            with self.assertRaises(OSError):
                lyrics.fetch("Canción", "Grupo", "Álbum", 205.0)


def _line(t, *words, end=None):
    ws = [(t + i, t + i + 0.5, w, False) for i, w in enumerate(words)]
    return {"t": t, "end": end or (ws[-1][1] if ws else t), "agent": None, "words": ws}


class TestModelo(unittest.TestCase):
    def test_from_lrc_conserva_vacias_y_etiquetas(self):
        lines = lyrics.from_lrc([(1.0, "<00:01.00>a <00:01.50>b"), (3.0, ""), (4.0, "c d")])
        self.assertEqual(lines[0]["words"], [(1.0, 1.5, "a", False), (1.5, 3.0, "b", False)])
        self.assertEqual((lines[1]["t"], lines[1]["words"]), (3.0, []))
        self.assertEqual(lines[2]["end"], 10.0)

    def test_legacy_mantiene_tiempos_por_palabra(self):
        old = lyrics.legacy([_line(1.0, "uno", "dos"), _line(5.0)])
        self.assertEqual(old, [(1.0, "uno dos"), (5.0, "")])
        self.assertEqual(lyrics.word_times(old, 0), [1.0, 2.0])
        self.assertEqual(lyrics.words(old[0][1]), ["uno", "dos"])
        self.assertEqual(lyrics.word_times(old, 1), [])


class TestBusqueda(unittest.TestCase):
    def test_gana_el_mas_detallado_y_avisa_al_llegar(self):
        import threading
        gate = threading.Event()
        seen = []

        def lrclib(*a):
            return [_line(1.0, "lrc")], 1

        def slow_word(*a):
            gate.wait(2)
            return [_line(1.0, "palabra")], 2

        def update(lines, source):
            seen.append(source)
            gate.set()  # el detallado llega después de LRCLIB

        lines, level, source, failed = lyrics.search("t", "a", "", 180, update,
                                                     jobs=[("Better", slow_word), ("LRCLIB", lrclib)])
        self.assertEqual((seen, source, level, failed), (["LRCLIB", "Better"], "Better", 2, set()))

    def test_empate_por_prioridad_y_errores(self):
        def bad(*a):
            raise ValueError("roto")

        def net(*a):
            raise OSError("red")

        jobs = [("A", bad), ("B", net), ("C", lambda *a: ([_line(1, "c")], 1)), ("D", lambda *a: ([_line(1, "d")], 1))]
        _, level, source, failed = lyrics.search("t", "a", "", 180, jobs=jobs)
        self.assertEqual((level, source, failed), (1, "C", {"B"}))

    def test_proveedor_colgado_no_bloquea_ni_impide_cerrar(self):
        import threading
        import time
        from unittest import mock
        release = threading.Event()
        self.addCleanup(release.set)

        def hung(*a):
            release.wait(30)
            return [], 0

        with mock.patch.object(lyrics, "TOTAL_S", 0.3):
            t0 = time.monotonic()
            lines, _, source, failed = lyrics.search(
                "t", "a", "", 180, jobs=[("Colgado", hung), ("LRCLIB", lambda *a: ([_line(1, "x")], 1))])
        self.assertLess(time.monotonic() - t0, 2)
        self.assertEqual((source, failed), ("LRCLIB", {"Colgado"}))
        alive = [t for t in threading.enumerate() if t.name == "letra-Colgado"]
        self.assertTrue(alive and all(t.daemon for t in alive))  # no retiene la salida del proceso


class TestFetchLines(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unittest import mock
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(lyrics, "CACHE", self.tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _search(self, result):
        from unittest import mock
        return mock.patch.object(lyrics, "search", lambda *a, **k: result)

    def test_fallo_de_red_no_se_guarda_como_sin_letra(self):
        with self._search(([], 0, None, {"LRCLIB"})):
            with self.assertRaises(OSError):
                lyrics.fetch_lines("t", "a", "", 180)
        with self._search(([], 0, None, {"YouLy+"})):
            self.assertEqual(lyrics.fetch_lines("t", "a", "", 180), [])
        import os
        self.assertEqual(os.listdir(self.tmp.name), [])

    def test_cache_v2_y_api_anterior(self):
        with self._search(([_line(1.0, "hola", "mundo")], 2, "Better", set())):
            first = lyrics.fetch("t", "a", "", 180)
        with self._search(None):  # ya no busca: sale de la caché
            self.assertEqual(lyrics.fetch("t", "a", "", 180), first)
        self.assertEqual(lyrics.word_times(first, 0), [1.0, 2.0])


class TestProviders(unittest.TestCase):
    def test_limite_de_lectura(self):
        from unittest import mock
        from brillomusical import providers

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b"x" * n

        with mock.patch.object(providers._OPENER, "open", lambda *a, **k: Resp()):
            self.assertIsNone(providers.get("https://x.test"))
        self.assertIsNone(providers.get("http://x.test"))  # solo https

    def test_respuesta_cortada_es_fallo_de_red(self):
        import http.client
        from unittest import mock
        from brillomusical import providers

        def cut(*a, **k):
            raise http.client.IncompleteRead(b"abc", 100)

        with mock.patch.object(providers._OPENER, "open", cut):
            with self.assertRaises(OSError):
                providers.get("https://x.test")

    def test_redireccion_solo_a_https(self):
        import urllib.request
        from brillomusical import providers
        h, req = providers._HttpsOnly(), urllib.request.Request("https://x.test")
        self.assertIsNone(h.redirect_request(req, None, 302, "", {}, "http://x.test/"))
        self.assertIsNotNone(h.redirect_request(req, None, 302, "", {}, "https://y.test/"))

    def test_duracion_mas_menos_3s(self):
        from brillomusical import providers
        lines = [_line(1.0, "a", end=178.0)]
        self.assertTrue(providers.fits(lines, 180, 182.5))
        self.assertFalse(providers.fits(lines, 180, 184))
        self.assertFalse(providers.fits([_line(1.0, "a", end=190.0)], 180))

    def test_youly_silabas_y_coro(self):
        from brillomusical import providers
        line = providers.youly_line({"time": 1000, "duration": 2000, "element": {"singer": "v2"}, "syllabus": [
            {"text": "Ho", "time": 1000, "duration": 300}, {"text": "la ", "time": 1300, "duration": 300},
            {"text": "(sí)", "time": 2000, "duration": 500, "isBackground": True}]})
        self.assertEqual(line["agent"], "v2")
        self.assertEqual(line["words"], [(1.0, 1.6, "Hola", False), (2.0, 2.5, "sí", True)])


class TestAd(unittest.TestCase):
    def test_anuncios(self):
        self.assertTrue(lyrics.is_ad("Song", "", "Album", 200))
        self.assertTrue(lyrics.is_ad("Anuncio", "X", "", 20))
        self.assertTrue(lyrics.is_ad("Promo", "X", "", 15))

    def test_cancion_normal(self):
        self.assertFalse(lyrics.is_ad("Song", "Band", "Album", 200))
        self.assertFalse(lyrics.is_ad("Intro", "Band", "Album", 20))

    def test_titulo_que_empieza_por_ad(self):
        self.assertFalse(lyrics.is_ad("Ad Astra", "Band", "Album", 200))
        self.assertFalse(lyrics.is_ad("Ad Infinitum", "Band", "", 200))


if __name__ == "__main__":
    unittest.main()

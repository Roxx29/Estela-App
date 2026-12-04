import json
import unittest
from http.cookies import SimpleCookie

from brillomusical import history, login, ytm


def raw(title="Feather", pos=10.0, duration=200.0, paused=False, **kw):
    return {"title": title, "artist": "Nujabes", "album": "Modal Soul", "art": "https://x/a.jpg", "pos": pos,
            "duration": duration, "paused": paused, "rate": 1, "ad": False, "queue": [], **kw}


def two_row(browse_id, title, sub="Playlist"):
    return {"musicTwoRowItemRenderer": {
        "navigationEndpoint": {"browseEndpoint": {"browseId": browse_id}},
        "title": {"runs": [{"text": title}]}, "subtitle": {"runs": [{"text": sub}, {"text": " · 12 canciones"}]},
        "thumbnailRenderer": {"musicThumbnailRenderer": {"thumbnail": {"thumbnails": [{"url": "s"}, {"url": "big"}]}}}}}


class TestLogin(unittest.TestCase):
    def test_cookies(self):
        sc = SimpleCookie()
        sc["SAPISID"] = "abc"
        sc["SAPISID"].update({"domain": ".youtube.com", "path": "/", "secure": True, "httponly": True,
                              "expires": "Wed, 21 Oct 2037 07:28:00 GMT"})
        sc["PREF"] = "x"
        sc["PREF"]["domain"] = "music.youtube.com"
        d = login.cookies_to_dicts([sc])
        self.assertEqual(d[0], {"name": "SAPISID", "value": "abc", "domain": ".youtube.com", "path": "/", "secure": True,
                                "httponly": True, "expires": "Wed, 21 Oct 2037 07:28:00 GMT"})
        self.assertEqual((d[1]["path"], d[1]["secure"], d[1]["httponly"]), ("/", False, False))  # path vacío -> "/"
        k = ytm.qt_cookie(d[0])
        self.assertEqual((bytes(k.name()), bytes(k.value()), k.domain(), k.path()), (b"SAPISID", b"abc", ".youtube.com", "/"))
        self.assertTrue(k.isSecure() and k.isHttpOnly())
        self.assertEqual(k.expirationDate().date().year(), 2037)
        k = ytm.qt_cookie(d[1])  # sin caducidad o con basura: cookie de sesión, sin romper
        self.assertFalse(k.expirationDate().isValid())
        self.assertFalse(ytm.qt_cookie({**d[1], "expires": "no es fecha"}).expirationDate().isValid())

    def test_orden_del_hijo(self):
        cmd = login.command("x.json")
        self.assertEqual(cmd[-2:], ["--login", "x.json"])

    def test_quita_marca_de_internet(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as root:
            dll = os.path.join(root, "pythonnet", "runtime", "Python.Runtime.dll")
            os.makedirs(os.path.dirname(dll))
            open(dll, "wb").close()
            try:
                with open(dll + ":Zone.Identifier", "w") as f:
                    f.write("[ZoneTransfer]\nZoneId=3\n")
            except OSError:
                self.skipTest("disco sin flujos alternativos")
            login.unblock(root)
            self.assertFalse(os.path.exists(dll + ":Zone.Identifier"))
            self.assertTrue(os.path.exists(dll))


class TestPlaylists(unittest.TestCase):
    def test_parse(self):
        data = {"contents": {"grid": {"items": [
            {"musicTwoRowItemRenderer": {"title": {"runs": [{"text": "Nueva playlist"}]}}},  # botón sin VL
            {"x": [two_row("VLPLabc", "Gym")]}, two_row("VLPLabc", "Gym"), two_row("UCartist", "Artista"),
            {"musicResponsiveListItemRenderer": {
                "navigationEndpoint": {"browseEndpoint": {"browseId": "VLLM"}},
                "flexColumns": [{"musicResponsiveListItemFlexColumnRenderer": {"text": {"runs": [{"text": "Me gusta"}]}}}]}},
        ]}}}
        pl = ytm.parse_playlists(json.dumps(data))
        self.assertEqual([p["id"] for p in pl], ["PLabc", "LM"])  # sin repetir y sin lo que no es playlist
        self.assertEqual((pl[0]["title"], pl[0]["artist"], pl[0]["thumb"]), ("Gym", "Playlist · 12 canciones", "big"))
        self.assertEqual(ytm.parse_playlists("no es json"), [])
        self.assertEqual(ytm.parse_playlists(None), [])


class TestYtm(unittest.TestCase):
    def test_parse(self):
        snap, prev = ytm.parse(raw(pos=0.5), None, 100.0)
        self.assertEqual((snap["title"], snap["artist"], snap["duration"], snap["playing"]),
                         ("Feather", "Nujabes", 200.0, True))
        self.assertEqual(snap["art_url"], "https://x/a.jpg")
        snap, prev = ytm.parse(raw(pos=30, paused=True), prev, 105.0)
        self.assertFalse(snap["playing"])
        self.assertEqual(ytm.parse(None, prev, 106.0), (None, prev))
        self.assertIsNone(ytm.parse(raw(title=""), prev, 106.0)[0])  # página cargando o sin sesión

    def test_duracion_vieja_al_cambiar(self):
        _, prev = ytm.parse(raw(pos=150), None, 100.0)
        snap, prev = ytm.parse(raw(title="Otra", pos=150), prev, 101.0)  # el <video> aún es el de antes
        self.assertEqual(snap["duration"], 0.0)
        snap, prev = ytm.parse(raw(title="Otra", pos=0.3, duration=180), prev, 101.5)
        self.assertEqual(snap["duration"], 180)

    def test_ctl_opcional(self):
        self.assertIsNone(ytm.parse(raw(), None, 0)[0]["ctl"])  # sin clave
        self.assertIsNone(ytm.parse(raw(ctl="basura"), None, 0)[0]["ctl"])
        c = {"like": "LIKE", "shuffle": True, "repeat": "ONE"}
        self.assertEqual(ytm.parse(raw(ctl=c), None, 0)[0]["ctl"], c)
        self.assertEqual(ytm.parse(raw(ctl={"like": "x", "shuffle": 1, "repeat": None}), None, 0)[0]["ctl"],
                         {"like": None, "shuffle": None, "repeat": None})
        for n in ("like", "shuffle", "repeat"):
            self.assertIn(n, ytm.COMMANDS)
        self.assertIn("ctl:", ytm.READ_JS)

    def test_play_video(self):
        y = ytm.Ytm(".")
        y.play_video("no es id")  # inválido: no crea nada
        self.assertIsNone(y.win)
        self.assertIsNone(y.pending_id)

    def test_anuncio(self):
        self.assertTrue(ytm.parse(raw(ad=True), None, 0)[0]["ad"])

    def test_quien_manda(self):
        on, off, off2 = {"playing": True}, {"playing": False}, {"playing": False}
        self.assertEqual(ytm.choose(on, None), ("ext", on))
        self.assertEqual(ytm.choose(on, off), ("ext", on))  # solo suena el navegador
        self.assertEqual(ytm.choose(off, on), ("ytm", on))
        self.assertEqual(ytm.choose(on, on)[0], "ytm")
        self.assertEqual(ytm.choose(None, off)[0], "ytm")
        self.assertEqual(ytm.choose(off, off2, "ext"), ("ext", off))  # ninguna suena: sigue la que mandaba
        self.assertEqual(ytm.choose(off, off2, "ytm"), ("ytm", off2))

    def test_carrusel(self):
        before = [{"title": t} for t in ("c", "b", "a")]  # la más reciente primero
        queue = [{"title": q, "selected": q == "y"} for q in ("x", "y", "z1", "z2", "z3", "z4")]
        out = history.carousel(before, {"title": "now"}, queue, k=3)
        self.assertEqual([(k, it["title"]) for k, it, _ in out],
                         [("past", "a"), ("past", "b"), ("past", "c"), ("now", "now"),
                          ("next", "z1"), ("next", "z2"), ("next", "z3")])
        self.assertEqual(out[4][2], 2)  # índice real en la cola
        self.assertEqual([k for k, _, _ in history.carousel([], {"title": "n"}, [])], ["now"])
        self.assertEqual(history.carousel([], None, []), [])


if __name__ == "__main__":
    unittest.main()

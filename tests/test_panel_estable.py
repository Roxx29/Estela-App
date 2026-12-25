"""El panel derecho no se vacía, no parpadea, no salta de sitio ni se cierra con el ratón encima."""
import json
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from brillomusical import constellation, panels, quality, ytm
from tests.test_constellation import Frames, Settings

app = QApplication.instance() or QApplication([])
QUEUE = [{"title": "a", "artist": "b", "thumb": "", "selected": True}]


class Fake:
    def runJavaScript(self, *_):
        pass

    def set_logged(self, _):
        pass


def page(**kw):
    d = {"title": "t", "artist": "a", "logged": True, "queue": QUEUE, "pos": 1, "duration": 100}
    d.update(kw)
    return json.dumps(d)


class TestPaginaCargando(unittest.TestCase):
    """Al poner una playlist la página se recarga: eso no es cerrar sesión ni quedarse sin cola."""

    def setUp(self):
        self.y = ytm.Ytm(".")
        self.y.page = self.y.win = Fake()
        self.logged, self.lists, self.queues = [], [], []
        self.y.logged.connect(self.logged.append)
        self.y.playlists.connect(self.lists.append)
        self.y.queue.connect(self.queues.append)
        self.y._on_read(page())

    def test_recarga_no_toca_nada(self):
        for text in ("", None, page(title="", logged=None, queue=[]), page(title="", logged=False, queue=[])):
            self.y._on_read(text)
        self.y._on_read(page())
        self.assertEqual(self.logged, [True])
        self.assertEqual(self.lists, [])
        self.assertEqual(self.queues, [QUEUE])

    def test_cierre_de_sesion_de_verdad(self):
        for _ in range(ytm.OUT_READS):
            self.y._on_read(page(logged=False))
        self.assertEqual(self.logged, [True, False])
        self.assertEqual(self.lists, [None])

    def test_playlists_que_no_llegan_no_cargan_para_siempre(self):
        for _ in range(ytm.PL_TRIES * 2):
            self.y._on_playlists("")
        self.assertEqual(self.lists, [[]])

    def test_la_pagina_distingue_no_se_de_no(self):
        self.assertIn("null", ytm.READ_JS.split("logged:")[1].split("\n")[0])


class TestPanel(unittest.TestCase):
    def now_y(self, tab, past, nexts, h):
        pn = panels.Panels()
        pn.tab, pn.past, home = tab, past, past
        pn.update(1.0, h, past + 1 + nexts, home)
        return pn.layout[home][0]

    def test_la_que_suena_no_salta(self):
        for h in (500, 720, 1080):
            ys = {round(self.now_y(2, past, 3, h), 3) for past in range(4)}
            self.assertEqual(len(ys), 1, (h, ys))
            ys = {round(self.now_y(0, 0, n, h), 3) for n in (0, 1, 6)}
            if h >= 720:
                self.assertEqual(len(ys), 1, (h, ys))

    def test_todas_las_playlists_se_alcanzan(self):
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("light"))
        win.resize(1280, 720)
        win.set_account(logged=True, playlists=[{"id": str(i), "title": f"L{i}", "artist": "", "thumb": ""}
                                                for i in range(20)])
        win.panels.tab, win.panels.right = 1, 1.0
        seen = set()
        for _ in range(30):
            seen |= {it["title"] for it in win._carousel()}
            win.panels.wheel(-120)
        self.assertEqual(len(seen), 20)
        win.panels.wheel(120 * 99)
        self.assertEqual(win._carousel()[0]["title"], "L0")
        win.close()

    def test_la_rueda_no_tapa_las_pestanas(self):
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("light"))
        win.resize(800, 500)
        win.panels.right = 1.0
        x, y = 800 - panels.STRIP_R - panels.TABS_W + 10, panels.TAB_Y + 8
        win._hover(x, y, 10.0)
        self.assertFalse(win.wheel.near)
        self.assertTrue(win.panels.near_r)
        win.close()


if __name__ == "__main__":
    unittest.main()

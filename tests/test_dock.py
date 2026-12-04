import unittest

from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from brillomusical import dock, ui

app = QApplication.instance() or QApplication([])
W, H = 1280, 720


def st(**kw):
    snap = {"title": "Feather", "artist": "Nujabes", "duration": 200.0, "playing": True, "ad": False}
    return {"snap": snap, "pos": 50.0, "cover": None, "ctl": {"like": "INDIFFERENT", "shuffle": False, "repeat": "NONE"},
            "volume": 80, "source": "ytm", "logged": True, **kw}


def open_dock(calls=None):
    calls = calls if calls is not None else []
    d = dock.Dock(**{n: (lambda *a, n=n: calls.append((n, *a))) for n in
                     ("control", "seek", "volume", "like", "shuffle", "repeat", "search", "menu", "notice")})
    d.move(600, H - 3, W, H, 0.0)
    d.move(600, H - 3, W, H, 0.2)  # quieto 150 ms
    assert d.near
    return d, calls


def paint(d, state, light, t0=1.0, frames=40, w=W, h=H):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    look = ui.Look(light=light)
    p = QPainter(img)
    for i in range(frames):
        d.draw(p, w, h, t0 + i / 60, look, state)
    p.end()
    return img


def center(d, name, w=W, h=H):
    r = dock.dock_rect(w, h)
    c = dock.layout(w)[name].center()
    return r.x() + c.x(), r.y() + c.y()


class TestDock(unittest.TestCase):
    def test_geometria(self):
        r = dock.dock_rect(W, H)
        self.assertEqual((r.width(), r.height(), r.bottom()), (640, 72, H - 24))
        self.assertEqual(dock.dock_w(400), 368)  # ventana estrecha
        for w in (320, 480, 640, 1280):
            L = dock.layout(w)
            for n, rc in L.items():
                self.assertGreaterEqual(rc.left(), 0, (w, n))
                self.assertLessEqual(rc.right(), dock.dock_w(w) + 1e-6, (w, n))
            clicks = [n for n in dock.CLICKABLE if n in L and n != "bar"]
            for a in clicks:  # nada de botones encima de otros
                for b in clicks:
                    if a < b:
                        self.assertFalse(L[a].intersects(L[b]), (w, a, b))
        self.assertIn("like", dock.layout(640))
        self.assertNotIn("like", dock.layout(400))
        self.assertIn("vslider", dock.layout(640, 1.0))

    def test_hit(self):
        for n in ("prev", "play", "next", "like", "vol", "search", "menu"):
            c = dock.layout(W)[n].center()
            self.assertEqual(dock.hit_name(c.x(), c.y(), W), n)
        self.assertEqual(dock.hit_name(300, 60, W), "bar")
        self.assertIsNone(dock.hit_name(2, 2, W))

    def test_atenuados(self):
        self.assertEqual(dock.enabled("like", st(source="ext")), (False, dock.NOTICE_EXT))
        self.assertEqual(dock.enabled("shuffle", st(source="ext"))[1], dock.NOTICE_EXT)
        self.assertEqual(dock.enabled("like", st(logged=False)), (False, dock.NOTICE_LOGIN))
        self.assertTrue(dock.enabled("shuffle", st(logged=False))[0])
        ad = st()
        ad["snap"]["ad"] = True
        for n in ("like", "shuffle", "repeat", "next", "bar"):
            self.assertFalse(dock.enabled(n, ad)[0], n)
        self.assertTrue(dock.enabled("prev", ad)[0])
        nodur = st()
        nodur["snap"]["duration"] = 0
        self.assertFalse(dock.enabled("bar", nodur)[0])

    def test_intencion(self):
        d = dock.Dock()
        d.move(600, H - 3, W, H, 0.0)
        d.busy(0.0)
        self.assertFalse(d.near)  # aún no: 150 ms quieto
        d.move(650, H - 3, W, H, 0.1)  # se mueve: reinicia
        d._update(0.2)
        self.assertFalse(d.near)
        d._update(0.3)
        self.assertTrue(d.near)
        d.move(600, 300, W, H, 0.4)
        d._update(0.9)
        self.assertTrue(d.near)  # aún dentro (700 ms)
        d._update(1.2)
        self.assertFalse(d.near)
        d2 = dock.Dock()  # con hoja abierta no abre
        d2.move(600, H - 3, W, H, 0.0, block=True)
        d2._update(1.0)
        self.assertFalse(d2.near)

    def test_pulsar_y_optimista(self):
        d, calls = open_dock()
        paint(d, st(), False, t0=1.0)
        x, y = center(d, "like")
        self.assertTrue(d.press(x, y, W, H, 1.7))
        d.release(x, y, W, H)
        self.assertEqual(calls[-1], ("like",))
        self.assertEqual(d._opt("like", "INDIFFERENT", 1.8), "LIKE")  # optimista
        self.assertEqual(d._opt("like", "INDIFFERENT", 3.0), "INDIFFERENT")  # tras 1 s manda la realidad
        x, y = center(d, "repeat")
        d.press(x, y, W, H, 1.7)
        self.assertEqual(d._opt("repeat", "NONE", 1.8), "ALL")
        self.assertEqual([dock.next_repeat(v) for v in ("NONE", "ALL", "ONE")], ["ALL", "ONE", "NONE"])
        x, y = center(d, "play")
        d.press(x, y, W, H, 2.0)
        self.assertEqual(calls[-1], ("control", "play"))

    def test_aviso_si_atenuado(self):
        d, calls = open_dock()
        paint(d, st(source="ext"), False)
        x, y = center(d, "like")
        self.assertTrue(d.press(x, y, W, H, 1.7))
        self.assertEqual(calls, [("notice", dock.NOTICE_EXT)])

    def test_progreso_arrastrable(self):
        d, calls = open_dock()
        paint(d, st(), False)
        r = dock.dock_rect(W, H)
        b = dock.layout(W)["bar"]
        y = r.y() + b.center().y()
        d.press(r.x() + b.left() + 6 + (b.width() - 12) / 2, y, W, H, 1.7)
        self.assertEqual(d.drag, "bar")
        d.move(r.x() + b.right() + 200, y + 40, W, H, 1.75)  # fuera: el pomo sigue 1:1, clamp
        self.assertEqual(d.drag_val, 1.0)
        d.move(r.x() + b.left() + 6 + (b.width() - 12) / 4, 10, W, H, 1.8)
        self.assertAlmostEqual(d.drag_val, 0.25, 2)
        self.assertEqual(calls, [])  # nada hasta soltar
        d.release(0, 0, W, H)
        self.assertEqual(calls[-1][0], "seek")
        self.assertAlmostEqual(calls[-1][1], 50.0, 0)

    def test_dibujo(self):
        for light in (False, True):
            d, _ = open_dock()
            img = paint(d, st(), light)
            r = dock.dock_rect(W, H)
            self.assertNotEqual(img.pixelColor(int(r.center().x()), int(r.center().y())).alpha(), 0)
            self.assertEqual(img.pixelColor(5, 5).alpha(), 0)  # fuera del dock, transparente
            d.reset()
            self.assertEqual(paint(d, st(), light, frames=3).pixelColor(int(r.center().x()), int(r.center().y())).alpha(), 0)
            self.assertFalse(d.visible or d.busy(5.0))


if __name__ == "__main__":
    unittest.main()

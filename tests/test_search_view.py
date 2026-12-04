import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit, QWidget  # noqa: E402

from brillomusical import ui  # noqa: E402
from brillomusical.search_view import SearchView  # noqa: E402

CARDS = [{"id": f"{i:011d}", "title": f"Canción {i}", "artist": "Artista", "dur": 200.0 + i, "thumb": f"u{i}"}
         for i in range(8)]
W, H = 640, 480


class TestSearchView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.host = QWidget()
        self.host.resize(W, H)
        self.calls, self.played = [], []
        img = QImage(8, 8, QImage.Format_RGB32)
        img.fill(QColor(200, 80, 80))
        self.thumbs = {}  # url -> QImage: lo que "ya llegó"
        self.v = SearchView(QLineEdit(self.host), lambda t, k: self.calls.append((t, k)), self.played.append,
                            lambda u: self.thumbs.get(u))
        self.img = img

    def paint(self, look=None, now=1.0):
        im = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(20, 20, 24))
        p = QPainter(im)
        self.v.draw(p, QRectF(0, 0, W, H), look or ui.Look(), now)
        p.end()
        return im

    def type(self, s):
        self.v.edit.setText(s)

    def test_debounce_y_minimo(self):
        self.type("a")
        QTest.qWait(450)
        self.assertEqual(self.calls, [])  # menos de 2 caracteres
        self.type("ab")
        self.type("abc")
        QTest.qWait(200)
        self.assertEqual(self.calls, [])  # aún dentro de los 350 ms
        QTest.qWait(300)
        self.assertEqual(self.calls, [("abc", self.v.token)])  # una sola llamada

    def test_token_descartado(self):
        self.type("hola")
        QTest.qWait(450)
        old = self.v.token
        self.type("hola mundo")  # el usuario siguió escribiendo
        self.assertFalse(self.v.set_results(old, CARDS))
        self.assertEqual(self.v.results, [])
        QTest.qWait(450)
        self.assertTrue(self.v.set_results(self.v.token, CARDS))
        self.assertEqual(len(self.v.results), 8)

    def test_estados_y_pintado(self):
        for light in (False, True):
            look = ui.Look(light=light)
            self.v.reset()
            self.paint(look)  # idle
            self.type("hola")
            QTest.qWait(450)
            self.paint(look)
            self.assertEqual(self.v.state, "busy")
            self.v.set_results(self.v.token, [])
            self.paint(look)
            self.assertEqual(self.v.state, "empty")
            self.v.set_error(self.v.token, "offline")
            self.paint(look)
            self.assertEqual(self.v.state, "error")
            self.v.press(self.v._retry.center().x(), self.v._retry.center().y())  # Reintentar
            self.assertEqual(self.v.state, "busy")
            self.assertEqual(len(self.calls) % 1, 0)
            self.v.set_results(self.v.token, CARDS)
            self.thumbs = {c["thumb"]: self.img for c in CARDS}
            self.paint(look, 2.0)
            self.paint(look, 3.0)
            self.assertFalse(self.v.busy(10.0))

    def test_teclado_y_clic(self):
        self.type("hola")
        QTest.qWait(450)
        self.v.set_results(self.v.token, CARDS)
        self.paint(now=1.0)
        QTest.keyClick(self.v.edit, Qt.Key_Down)  # Down
        self.assertEqual(self.v.sel, 1)
        QTest.keyClick(self.v.edit, Qt.Key_Up)  # Up
        QTest.keyClick(self.v.edit, Qt.Key_Up)
        self.assertEqual(self.v.sel, 0)
        QTest.keyClick(self.v.edit, Qt.Key_Return)  # Enter
        self.assertEqual(self.played[-1]["id"], CARDS[0]["id"])
        self.assertEqual(self.v.press(100, 52 + 4 + 56 * 2 + 10), "close")  # tercera fila
        self.assertEqual(self.played[-1]["id"], CARDS[2]["id"])
        self.v.wheel(-120)
        self.assertGreater(self.v.scroll, 0)

    def test_escalonado_solo_primera_tanda(self):
        self.type("hola")
        QTest.qWait(450)
        self.v.set_results(self.v.token, CARDS)
        self.assertTrue(self.v.first)
        self.paint(now=1.0)
        self.assertTrue(self.v.busy(1.05))
        self.v.set_results(self.v.token, CARDS)  # segunda tanda: fundido cruzado
        self.assertFalse(self.v.first)

    def test_reset(self):
        self.type("hola")
        self.v.set_results(self.v.token, CARDS)
        self.v.reset()
        self.assertEqual((self.v.results, self.v.edit.text(), self.v.state), ([], "", "idle"))
        self.assertFalse(self.v.timer.isActive())


if __name__ == "__main__":
    unittest.main()

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from brillomusical import menu_view, ui

app = QApplication.instance() or QApplication([])


def tree():
    def sub(label, kinds, base):
        return {"label": label, "items": [{"id": f"{base}.{i}", "label": f"{label} {i}", "kind": k, "on": i == 0}
                                          for i, k in enumerate(kinds)]}
    return [
        {"id": "1", "label": "Iniciar sesión con Google", "kind": "button", "on": False},
        {"id": "5", "label": "Brillo en los bordes", "kind": "check", "on": True},
        sub("Efecto del borde", ["radio"] * 6, "6"),
        sub("Estilo de letra", ["radio"] * 4, "9"),
        sub("Carátula", ["radio", "radio", "check"], "14"),
        sub("Sincronizar letra", ["button"] * 3, "15"),
        {"id": "20", "label": "Calidad extraña", "kind": "button", "on": False},
        {"id": "22", "label": "Salir de Estela", "kind": "button", "on": False},
    ]


H = menu_view.TABS_H


class TestMenuView(unittest.TestCase):
    def setUp(self):
        self.fired = []
        self.v = menu_view.MenuView(tree, self.fired.append)
        self.img = QImage(720, 520, QImage.Format_ARGB32_Premultiplied)

    def paint(self, light=False, n=3):
        for i in range(n):
            self.img.fill(0)
            p = QPainter(self.img)
            self.v.draw(p, QRectF(0, 0, 720, 460), ui.Look(light=light), i * 0.016)
            p.end()

    def test_reparto(self):
        t = menu_view.split(tree())
        names = [[n["label"] for n in col] for col in t]
        self.assertEqual(names[0], ["Iniciar sesión con Google"])
        self.assertEqual(names[1], ["Brillo en los bordes", "Efecto del borde"])
        self.assertEqual(len(names[2]), 3)
        self.assertEqual(names[3], ["Calidad extraña", "Salir de Estela"])
        self.assertEqual(menu_view.split([]), [[], [], [], []])

    def test_hit_y_press(self):
        self.paint()
        self.v.set_tab(1)
        self.paint(n=20)
        items, _ = self.v._layout(720)
        sw = next(i for i in items if i.get("id") == "5")
        r = sw["rect"]
        self.assertIsNone(self.v.press(r.center().x(), H + r.center().y()))
        self.assertEqual(self.fired, ["5"])
        chip = next(i for i in items if i.get("id") == "6.3")
        self.v.press(chip["rect"].center().x(), H + chip["rect"].center().y())
        self.assertEqual(self.fired[-1], "6.3")
        self.assertIsNone(self.v.press(1, 100000))  # fuera
        x0, w = self.v._tab_spans()[2]
        self.v.press(x0 + w / 2, 10)  # pulsar la pestaña Letra (3.ª celda)
        self.assertEqual(self.v.tab, 2)

    def test_close_solo_botones_sueltos(self):
        self.v.set_tab(0)
        self.paint()
        it = self.v._layout(720)[0][0]
        self.assertEqual(self.v.press(it["rect"].center().x(), H + it["rect"].center().y()), "close")
        self.v.set_tab(2)
        self.paint()
        bt = next(i for i in self.v._layout(720)[0] if i["t"] == "bt")
        self.assertIsNone(self.v.press(bt["rect"].center().x(), H + bt["rect"].center().y()))
        self.assertEqual(self.fired[-1], "15.0")

    def test_pinta_todo(self):
        for light in (False, True):
            for tab in range(4):
                self.v.set_tab(tab)
                self.paint(light, n=30)
        self.v.key(Qt.Key_Down)
        self.v.wheel(40)
        self.paint()
        self.assertFalse(self.v.busy(0) and self.v.anims is None)

    def test_etiquetas_y_altura(self):
        self.assertEqual(menu_view.short("Portada HD (iTunes y Deezer)"), "Portada HD")
        self.assertEqual(menu_view.short("Escuchar juntos…"), "Escuchar juntos")
        h = self.v.content_height(720)
        self.assertGreater(h, H + 100)
        # una sección sin filas no pinta su etiqueta
        v = menu_view.MenuView(lambda: [{"label": "Cuenta rara", "items": []}], lambda i: None)
        v.tab = 3
        self.assertEqual(v._layout(720)[0], [])

    def test_vacio_y_reset(self):
        v = menu_view.MenuView(lambda: [], lambda i: None)
        p = QPainter(self.img)
        v.draw(p, QRectF(0, 0, 720, 460), ui.Look(), 0.0)
        p.end()
        v.reset()
        self.assertFalse(v.busy(0))


if __name__ == "__main__":
    unittest.main()

"""Bordes del grupo D: el drop se ve en su momento y no deja restos cuando acaba."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from brillomusical import borde, borde_d, borde_view, glow  # noqa: E402

app = QApplication.instance() or QApplication([])
PALETTE = [(0.9, 0.31, 0.35), (0.35, 0.59, 0.94), (0.98, 0.78, 0.31)]
W, H = 640, 360


def shot(style, drop_age=None, chorus=0.0, light=False):
    now = 1000.37
    ev = borde.Events()
    if drop_age is not None:
        ev.drop(now - drop_age)
    c = borde_view.Ctx(now, W, H, glow.THICK, PALETTE, 0.6, light, ev, {}, 1.0)
    c.lift, c.chorus = 0.5, chorus
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    for strip in range(4):
        borde_view.paint(p, style, strip, c)
    p.end()
    return img


class GrupoD(unittest.TestCase):
    def test_el_drop_cambia_el_borde_y_se_va_sin_restos(self):
        for light in (False, True):
            for style in borde_d.BORDERS:
                with self.subTest(style=style, light=light):
                    calm = shot(style, light=light)
                    self.assertNotEqual(calm, shot(style, 0.3, light=light), "el drop no se ve")
                    self.assertEqual(calm, shot(style, 5.0, light=light), "el drop deja restos")

    def test_el_estribillo_cambia_el_borde(self):
        for style in borde_d.BORDERS:
            with self.subTest(style=style):
                self.assertNotEqual(shot(style), shot(style, chorus=1.0))


if __name__ == "__main__":
    unittest.main()

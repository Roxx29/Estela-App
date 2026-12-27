"""Bordes del grupo A (nyc, neon, terminal, ink, vinyl, aurora): siguen el estribillo, el drop y el final."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPainter  # noqa: E402

from brillomusical import borde, borde_view, glow  # noqa: E402
from tests.test_borde import PALETTE, blank  # noqa: E402

STYLES = "nyc neon terminal ink vinyl aurora".split()


def shot(style, lift, chorus, drop_age=None, w=640, h=360):
    now = 3000.37
    ev = borde.Events()
    if drop_age is not None:
        ev.drop(now - drop_age)
    c = borde_view.Ctx(now, w, h, glow.THICK, [tuple(v / 255 for v in rgb) for rgb in PALETTE], 0.5, False, ev, {},
                       1.0)
    c.lift, c.chorus = lift, chorus
    img = blank(w, h)
    q = QPainter(img)
    for strip in range(4):
        borde_view.paint(q, style, strip, c)
    q.end()
    return img


class BordeA(unittest.TestCase):
    def test_estribillo_drop_y_final_cambian_el_borde(self):
        for style in STYLES:
            verse = shot(style, 0.4, 0.0)
            self.assertNotEqual(verse, shot(style, 0.8, 1.0), (style, "estribillo"))
            self.assertNotEqual(verse, shot(style, 0.1, 0.0), (style, "final"))
            for age in (0.3, 0.9):  # impacto y cola del momento firma
                self.assertNotEqual(verse, shot(style, 0.4, 0.0, age), (style, "drop", age))

    def test_el_drop_termina(self):
        """Pasado el momento firma (3 s) el borde vuelve a ser el de la estrofa."""
        for style in STYLES:
            self.assertEqual(shot(style, 0.4, 0.0), shot(style, 0.4, 0.0, 3.5), style)


if __name__ == "__main__":
    unittest.main()

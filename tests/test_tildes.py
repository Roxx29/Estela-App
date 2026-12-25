import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from brillomusical import constellation, quality  # noqa: E402
from tests.test_constellation import Frames, Settings  # noqa: E402

app = QApplication.instance() or QApplication([])


def ink_rows(pm):
    """(primera, última) fila con tinta, y el alto de la imagen."""
    img = pm.toImage()
    rows = [y for y in range(img.height()) if any(img.pixelColor(x, y).alpha() > 40 for x in range(img.width()))]
    return rows[0], rows[-1], img.height()


class Tildes(unittest.TestCase):
    def test_las_mayusculas_acentuadas_no_se_cortan(self):
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(1280, 720)
        text = "ÚÑÉÍ"
        pms = {"Cinta": win._glyph("É", 100, (255, 255, 255)),
               "Latido": win._text_pixmap(text, 100, True, (255, 255, 255), False, "heavy"),
               "Neón": win._neon_pm(text, 100, (255, 255, 255)),
               "Nueva York": win._nyc_word(text, 100)}
        for name, pm in pms.items():
            first, last, h = ink_rows(pm)
            self.assertGreater(first, 0, name)
            self.assertLess(last, h - 1, name)
        box = win._nyc_box(QRect(0, 0, 400, 100).toRectF())
        self.assertLess(box.top(), 0)


if __name__ == "__main__":
    unittest.main()

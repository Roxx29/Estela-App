"""Bordes del grupo B (borde_b.py): estribillo más lleno, final que se apaga y drop sincronizado con su estilo."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from brillomusical import borde, borde_b, borde_view, glow  # noqa: E402

app = QApplication.instance() or QApplication([])
W, H, NOW = 640, 360, 3000.37
COLS = [(0.9, 0.31, 0.35), (0.35, 0.59, 0.94), (0.98, 0.78, 0.31)]
STYLES = list(borde_b.BORDERS)


def shot(style, lift=0.4, chorus=0.0, drop_age=None, light=False):
    ev = borde.Events()
    if drop_age is not None:
        ev.drop(NOW - drop_age)
    c = borde_view.Ctx(NOW, W, H, glow.THICK, COLS, 0.5, light, ev, {}, 1.0)
    c.lift, c.chorus = lift, chorus
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    q = QPainter(img)
    for strip in range(4):
        borde_view.paint(q, style, strip, c)
    q.end()
    return img


def ink(img):
    """Suma de alfa de la imagen (cuánto borde se pinta)."""
    small = img.scaled(160, 90)
    return sum(small.pixelColor(x, y).alpha() for x in range(160) for y in range(90))


def band(img, y0, y1):
    """Alfa sumado en las filas [y0, y1)."""
    return sum(img.pixelColor(x, y).alpha() for x in range(0, W, 4) for y in range(y0, y1))


class Evolucion(unittest.TestCase):
    def test_el_estribillo_llena_y_el_final_se_apaga(self):
        for style in STYLES:
            for light in (False, True):
                verse, chorus, outro = (ink(shot(style, *a, light=light)) for a in ((0.4, 0.0), (0.8, 1.0), (0.1, 0.0)))
                with self.subTest(style=style, light=light):
                    self.assertGreater(chorus, verse)
                    self.assertLess(outro, verse)

    def test_el_drop_cambia_el_borde_y_se_acaba(self):
        for style in STYLES:
            calm, peak, after = shot(style, 1.0), shot(style, 1.0, drop_age=0.5), shot(style, 1.0, drop_age=2.5)
            with self.subTest(style=style):
                self.assertNotEqual(calm, peak)
                self.assertEqual(calm, after)


class Firmas(unittest.TestCase):
    def test_cartel_barrido_entra_y_sale_a_tiempo(self):
        calm = ink(shot("poster", 1.0))
        self.assertGreater(ink(shot("poster", 1.0, drop_age=0.9)), calm * 1.3)  # a tope entre 0,40 y 1,40
        self.assertLess(abs(ink(shot("poster", 1.0, drop_age=1.72)) - calm), calm * 0.02)  # ya salió

    def test_lava_la_grieta_solo_abajo(self):
        calm, crack = shot("lava", 1.0), shot("lava", 1.0, drop_age=0.4)
        self.assertGreater(band(crack, H - 40, H), band(calm, H - 40, H) * 1.05)
        self.assertEqual(band(crack, 0, 40), band(calm, 0, 40))

    def test_cubos_barrido_blanco_arriba_y_abajo_no_en_los_lados(self):
        calm, hit = shot("cubes", 1.0), shot("cubes", 1.0, drop_age=0.3)
        mid = H // 2
        side = [(x, y) for x in (2, W - 3) for y in range(mid - 40, mid + 40)]
        self.assertEqual([calm.pixelColor(*p) for p in side], [hit.pixelColor(*p) for p in side])
        self.assertGreater(hit.pixelColor(W // 2, 2).lightness(), 200)

    def test_fuegos_la_palmera_cae_por_los_dos_lados(self):
        calm, palm = shot("fireworks", 1.0), shot("fireworks", 1.0, drop_age=0.9)
        for x0 in (0, W - 60):
            col = lambda img: sum(img.pixelColor(x, y).alpha() for x in range(x0, x0 + 60, 2) for y in range(60, 200))  # noqa: E731
            self.assertGreater(col(palm), col(calm) * 1.2)

    def test_marea_la_ola_va_de_izquierda_a_derecha(self):
        calm = shot("tide", 1.0)

        def where(age):
            img = shot("tide", 1.0, drop_age=age)
            diff = [sum(abs(img.pixelColor(x, y).alpha() - calm.pixelColor(x, y).alpha()) for y in range(0, 50, 2))
                    for x in range(0, W, 8)]
            return max(range(len(diff)), key=diff.__getitem__) * 8

        self.assertLess(where(0.3), where(0.5))


if __name__ == "__main__":
    unittest.main()

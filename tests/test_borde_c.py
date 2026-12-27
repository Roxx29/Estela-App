"""Bordes del grupo C (borde_c.py): el drop de cada borde va sincronizado con el momento firma de su estilo."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from brillomusical import borde, borde_view, glow  # noqa: E402

app = QApplication.instance() or QApplication([])
W, H, NOW = 960, 540, 1000.37
COLS = [(0.9, 0.31, 0.35), (0.35, 0.59, 0.94), (0.98, 0.78, 0.31)]
T = glow.THICK


def shot(style, age=None, chorus=0.0, lift=1.0):
    """Borde entero sobre negro, `age` s después de un drop (None: sin drop)."""
    ev = borde.Events()
    if age is not None:
        ev.drop(NOW - age)
    c = borde_view.Ctx(NOW, W, H, T, COLS, 0.6, False, ev, {}, 1.0)
    c.lift, c.chorus = lift, chorus
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(0xFF000000)  # negro opaco: el brillo medio cuenta la opacidad
    p = QPainter(img)
    for strip in range(4):
        borde_view.paint(p, style, strip, c)
    p.end()
    return img


def lum(img, r):
    """Brillo medio 0..1 del rectángulo r."""
    part = img.copy(r).convertToFormat(QImage.Format_Grayscale8)
    return sum(bytes(part.constBits())) / (part.bytesPerLine() * part.height() * 255)


TOP, BOTTOM = QRect(T, 0, W - 2 * T, T), QRect(T, H - T, W - 2 * T, T)
LEFT, RIGHT = QRect(0, T, T, H - 2 * T), QRect(W - T, T, T, H - 2 * T)


class Drop(unittest.TestCase):
    def test_marquee_apagon_y_todo_encendido(self):
        self.assertLess(lum(shot("marquee", 0.06), TOP), lum(shot("marquee"), TOP))
        self.assertGreater(lum(shot("marquee", 0.40), TOP), lum(shot("marquee"), TOP))

    def test_comic_marco_negro_de_vineta(self):
        edge = QRect(T, 0, W - 2 * T, 6)
        self.assertLess(lum(shot("comic", 0.5), edge), 0.6 * lum(shot("comic"), edge))

    def test_hologram_colapsa_y_se_reconstruye(self):
        inner = QRect(T, 14, W - 2 * T, T - 14)
        self.assertLess(lum(shot("hologram", 0.3), inner), 0.3 * lum(shot("hologram"), inner))
        self.assertGreater(lum(shot("hologram", 1.4), inner), 0.8 * lum(shot("hologram"), inner))

    def test_flap_ola_de_izquierda_a_derecha(self):
        calm = shot("flap")
        early = shot("flap", 0.32)  # la ola cruza la pantalla de 0,12 a 0,7 s
        self.assertGreater(lum(early, LEFT), lum(calm, LEFT))  # encendida
        self.assertLessEqual(lum(early, RIGHT), lum(calm, RIGHT))  # aún no ha llegado (solo la recogida)

    def test_garden_florece_desde_abajo(self):
        calm, early = shot("garden"), shot("garden", 0.2)
        corner = QRect(T, 0, 200, T)  # arriba-izquierda: lo último que alcanza la ola
        self.assertGreater(lum(early, BOTTOM), lum(calm, BOTTOM))
        self.assertLessEqual(lum(early, corner), lum(calm, corner))

    def test_storm_fogonazo_arriba_y_franja_negra_abajo(self):
        self.assertGreater(lum(shot("storm", 0.13), TOP), lum(shot("storm", 0.06), TOP))
        self.assertLess(lum(shot("storm", 0.5), BOTTOM), lum(shot("storm"), BOTTOM))

    def test_stitch_pespunte_dorado_en_sentido_horario(self):
        calm, mid = shot("stitch"), shot("stitch", 0.12 + 0.3)  # media vuelta: ha cosido el lado derecho
        self.assertNotEqual(mid.copy(RIGHT), calm.copy(RIGHT))
        self.assertEqual(mid.copy(QRect(0, H // 2, T, H // 2 - T)), calm.copy(QRect(0, H // 2, T, H // 2 - T)))

    def test_arcade_monedas_por_los_lados(self):
        self.assertNotEqual(shot("arcade", 0.9).copy(RIGHT), shot("arcade").copy(RIGHT))


class Final(unittest.TestCase):
    def test_el_final_se_apaga(self):
        for style in "marquee arcade comic hologram flap garden storm stitch".split():
            with self.subTest(style=style):
                self.assertLess(lum(shot(style, lift=0.1), TOP), lum(shot(style, lift=0.6), TOP))


if __name__ == "__main__":
    unittest.main()

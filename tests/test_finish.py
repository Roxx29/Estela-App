"""Capa de acabado sin pantalla (Qt offscreen): grano, viñeta, resplandor y deriva del paralaje."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from brillomusical import finish  # noqa: E402


def canvas(w, h, gray=128):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(gray, gray, gray))
    return img


def drawn(w, h, **kw):
    img, f = canvas(w, h), finish.Finish()
    p = QPainter(img)
    f.draw(p, w, h, 1.0, 0.0, **kw)
    p.end()
    return img, f


class TestFinish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ligera_no_pinta(self):
        img, _ = drawn(320, 180, light=True)
        self.assertEqual(img, canvas(320, 180))
        img, _ = drawn(320, 180, light=False, grain=False)
        self.assertLess(img.pixelColor(2, 2).red(), img.pixelColor(160, 90).red())  # esquina más oscura
        self.assertEqual(img.pixelColor(160, 90).red(), 128)  # el centro, intacto

    def test_papel_vignette_mas_suave(self):
        dark, _ = drawn(320, 180, light=False, grain=False)
        paper, _ = drawn(320, 180, light=False, grain=False, paper=True)
        self.assertGreater(paper.pixelColor(2, 2).red(), dark.pixelColor(2, 2).red())

    def test_vignette_se_rehace_al_cambiar_de_tamano(self):
        f, img = finish.Finish(), canvas(640, 360)
        p = QPainter(img)
        f.draw(p, 320, 180, 1.0, 0.0, False)
        self.assertEqual((f.vignette.width(), f.vignette.height()), (320, 180))
        f.draw(p, 640, 360, 1.0, 0.0, False)
        self.assertEqual((f.vignette.width(), f.vignette.height()), (640, 360))
        p.end()

    def test_escala_de_pantalla_sin_reescalar(self):
        img = canvas(480, 270)  # 320×180 lógicos al 150 %
        img.setDevicePixelRatio(1.5)
        f = finish.Finish()
        p = QPainter(img)
        f.draw(p, 320, 180, 1.0, 0.0, False)
        p.end()
        # horneados a los píxeles reales: Qt los vuelca sin escalar en cada fotograma
        self.assertEqual(f.vignette.devicePixelRatio(), 1.5)
        self.assertEqual((f.vignette.width(), f.vignette.height()), (480, 270))
        self.assertEqual(f.grain.devicePixelRatio(), 1.5)

    def test_grano_apagado_en_4k(self):
        a, _ = drawn(3840, 2160, light=False)
        b, _ = drawn(3840, 2160, light=False, grain=False)
        self.assertEqual(a, b)
        small, _ = drawn(320, 180, light=False)
        plain, _ = drawn(320, 180, light=False, grain=False)
        self.assertNotEqual(small, plain)  # en tamaño normal sí hay grano

    def test_bloom_en_cache_y_mas_grande(self):
        f = finish.Finish()
        pm = QPixmap(200, 60)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.fillRect(40, 20, 120, 20, QColor(255, 255, 255))
        q.end()
        self.assertIs(f.bloom(pm, (255, 0, 0)), f.bloom(pm, (255, 0, 0)))
        img = canvas(400, 200, gray=0)
        p = QPainter(img)
        f.draw_bloom(p, pm, QRectF(100, 70, 200, 60), (255, 0, 0), 1.0)
        self.assertEqual(p.compositionMode(), QPainter.CompositionMode_SourceOver)  # deja el pintor como estaba
        self.assertEqual(p.opacity(), 1.0)
        p.end()
        self.assertGreater(img.pixelColor(200, 100).red(), 60)  # sobre el texto
        self.assertGreater(img.pixelColor(200, 80).red(), 0)  # 10 px por encima de la tinta: es luz, no contorno
        self.assertEqual(img.pixelColor(200, 100).blue(), 0)  # del color pedido
        self.assertEqual(img.pixelColor(5, 5).red(), 0)

    def test_deriva_acotada(self):
        for i in range(100):
            dx, dy = finish.drift(i * 0.73)
            self.assertLessEqual(abs(dx), 6)
            self.assertLessEqual(abs(dy), 6)
        self.assertNotEqual(finish.drift(1.0), finish.drift(5.0))


if __name__ == "__main__":
    unittest.main()

"""Modo sin letra: la pieza común (sinletra.py) y los 36 estilos sin letra y en un instrumental."""
import time
import unittest

from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from brillomusical import constellation, kinetic, layout, quality, sinletra, vistas
from tests.test_constellation import Frames, Settings, snap


def line(t, text):
    words = text.split()
    return {"t": t, "end": t + 2.0, "agent": "v1",
            "words": [(t + 2.0 * i / len(words), t + 2.0 * (i + 1) / len(words), w, False) for i, w in enumerate(words)]}


SONG = [line(0.0, "Yo te quiero"), line(30.0, "Cuando cae la noche")]


class TestSinLetra(unittest.TestCase):
    def test_sin_letra_titulo_y_artista(self):
        model, spans = sinletra.fill([], "Canción (Remastered)", "Grupo", 100)
        texts = {" ".join(w[2] for w in ln["words"]) for ln in model}
        self.assertEqual(texts, {"Canción", "Grupo", ""})
        self.assertEqual(sinletra.level(spans, 50), 1.0)
        self.assertEqual([ln["t"] for ln in model], sorted(ln["t"] for ln in model))

    def test_buscando_o_sin_titulo_no_rellena(self):
        self.assertEqual(sinletra.fill([], "A", "B", 100, allow_empty=False), ([], []))
        self.assertEqual(sinletra.fill([], "", "B", 100), ([], []))

    def test_instrumental_y_final(self):
        model, spans = sinletra.fill(SONG, "A", "B", 100)
        self.assertEqual(spans[0], (4.0, 28.5))
        self.assertEqual(layout.gaps(model), [])
        self.assertEqual(sinletra.level(spans, 3.0), 0.0)
        self.assertTrue(0 < sinletra.level(spans, 4.4) < 1)  # entra suave
        self.assertEqual(sinletra.level(spans, 15.0), 1.0)
        self.assertEqual(sinletra.level(spans, 29.0), 0.0)  # la letra vuelve sola
        self.assertEqual(sinletra.level(spans, 90.0), 1.0)
        self.assertEqual(sinletra.fill(SONG[:1], "A", "B", 5), (SONG[:1], []))

    def test_visualizador(self):
        quiet = sinletra.levels(8, 3.0, 0.0, 0.0)
        loud = sinletra.levels(8, 3.0, 1.0, 1.0)
        self.assertEqual(quiet, sinletra.levels(8, 3.0, 0.0, 0.0))  # en pausa, quieto
        self.assertTrue(all(0 <= a < b <= 1 for a, b in zip(quiet, loud)))


class TestSinLetraEstilos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def paint(self, win, pm, pos):
        win.set_snapshot(dict(snap(pos), playing=False, duration=100))
        q = QPainter(pm)
        try:
            win._paint(q, time.monotonic())  # directo: un error en un estilo hace fallar el test
        finally:
            q.end()

    def test_los_36_estilos_sin_letra_y_en_instrumental(self):
        self.assertEqual(len(kinetic.STYLES), 36)
        pm = QPixmap(960, 540)
        for setting in ("high", "light"):
            for style in kinetic.STYLES:
                with self.subTest(style=style, calidad=setting):
                    win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
                    win.resize(960, 540)
                    win.set_snapshot(dict(snap(1.0), playing=False, duration=100))
                    win._apply_style(style)
                    for status, lines in (("Sin letra", []), ("", SONG)):
                        win.set_lyrics(status, lines)
                        win.set_energy(0.8)
                        win.beat()
                        for pos in (1.0, 4.4, 12.0, 12.5, 29.0, 31.0):
                            self.paint(win, pm, pos)
                        win.set_drop()
                        self.paint(win, pm, 14.0)
                        self.assertIsNotNone(vistas.solo(win))
                    win.close()

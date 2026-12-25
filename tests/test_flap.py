"""Tablero: rejilla que no parte palabras, giros, ola, sacudida y pintura en casos límite."""
import os
import time
import unittest

from brillomusical import flap


def text(cells):
    return [(r, c, ch, i) for (c, r), (ch, i, _) in sorted(cells.items(), key=lambda x: x[1][2])]


class TestFlap(unittest.TestCase):
    def test_rejilla(self):
        for words in (["yo", "te", "quiero"], "cuando la mañana despertó sobre el corazón de la canción".split(),
                      ["a" * 96], ["palabrota"] * 30):
            cols, nrows, cells = flap.layout(words)
            self.assertEqual(len(cells), sum(map(len, words)))
            self.assertLessEqual(len({r for _, r in cells}), flap.TEXT_ROWS)
            for i, word in enumerate(words):
                mine = [x for x in text(cells) if x[3] == i]
                self.assertEqual("".join(x[2] for x in mine), word.upper())
                self.assertEqual(len({x[0] for x in mine}), 1)  # entera en una fila
                self.assertTrue(all(0 <= x[1] < cols and 0 <= x[0] < nrows for x in mine))
        self.assertEqual(flap.layout(["señal"])[:2], flap.GRIDS[0])
        self.assertIn("Ñ", [c for c, _, _ in flap.layout(["señal"])[2].values()])

    def test_cabe_en_pantalla(self):
        for cols, nrows in flap.GRIDS + ((96, 24),):
            for w, h, res in ((1280, 720, 0), (640, 360, 200), (3440, 1440, 0)):
                x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, res)
                self.assertGreater(x0, 0)
                self.assertLess(x0 + cols * (tw + gap), w - res)
                self.assertGreater(y0, 0)
                self.assertLess(y0 + nrows * (th + gap), 0.87 * h)

    def test_giro(self):
        seq = flap.sequence("A", "Ñ", 1)
        self.assertEqual((seq[0], seq[-1], len(seq)), ("A", "Ñ", 4))
        self.assertEqual(flap.sequence("A", "B", 1, light=True), ["A", "B"])
        self.assertEqual(flap.flip(0.0, 0, 3), (0, 0.0))
        self.assertEqual(flap.flip(flap.STEP * 1.5, 0, 3)[0], 1)
        self.assertIsNone(flap.flip(flap.STEP * 3 + 0.01, 0, 3))
        self.assertIsNone(flap.flip(flap.STAGGER_MAX + flap.STEP * 3 + 0.01, 500, 3))

    def test_ola_y_sacudida(self):
        self.assertIsNone(flap.wave(0.0, 0, 0, 16, 5))
        self.assertIsNotNone(flap.wave(0.1, 0, 0, 16, 5))
        self.assertIsNone(flap.wave(0.1, 15, 4, 16, 5))  # aún no le llega
        self.assertIsNone(flap.wave(flap.WAVE + flap.WAVE_FLIP + 0.01, 15, 4, 16, 5))
        taken = {(c, 2) for c in range(16)}
        out = flap.shaken(12.5, 16, 5, taken, 7)
        self.assertEqual(out, flap.shaken(12.5, 16, 5, taken, 7))
        self.assertTrue(out and not taken & set(out))


class TestFlapPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop y cachés acotadas."""

    def test_pinta(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QApplication
        from brillomusical import constellation, quality
        from tests.test_constellation import FACTOR_CI, MODEL, Frames, Settings, snap
        QApplication.instance() or QApplication([])
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
            win.resize(1280, 720)
            win._apply_style("flap")
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("flap", win.views)
            win.set_snapshot(dict(snap(1.05), playing=False))
            win.render(pm)
            t0 = time.perf_counter()
            for _ in range(30):
                win.beat()
                win.render(pm)
            self.assertLess((time.perf_counter() - t0) / 30 * 1000, 14 * FACTOR_CI)  # ventana entera, con margen
            win.close()
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(640, 360)
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        win._apply_style("flap")
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["flap"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["boards"]), 3)
        self.assertLessEqual(len(st["tiles"]), 261)
        win.close()


if __name__ == "__main__":
    unittest.main()

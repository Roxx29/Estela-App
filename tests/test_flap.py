"""Tablero Solari: rejilla, tamaño en la estación, giros, cruce sin hueco, anticipación, Onda Solari, color,
tildes, pintura en casos límite, pausa quieta y tiempos (Alta y Ligera)."""
import colorsys
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from brillomusical import color, flap  # noqa: E402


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

    def test_deja_ver_la_estacion(self):
        for cols, nrows in flap.GRIDS + ((96, 19),):
            for w, h, res in ((1280, 720, 0), (640, 360, 200), (3440, 1440, 0)):
                x0, y0, tw, th, gap = flap.geometry(cols, nrows, w, h, res)
                bw, bh = cols * (tw + gap) - gap, nrows * (th + gap) - gap
                self.assertGreater(x0, 0)
                self.assertLessEqual(bw, flap.BOARD_W * (w - res) + 0.5)  # ≤ 0,62·w × 0,38·h
                self.assertLessEqual(bh, flap.BOARD_H * h + 0.5)
                self.assertGreater(y0, 0.15 * h)  # arriba se ve la bóveda y el reloj
                self.assertLess(y0 + bh, 0.62 * h)  # abajo, el suelo y los viajeros

    def test_escena_que_evoluciona(self):
        self.assertEqual(flap.walker(4, 9.0), flap.walker(4, 9.0))  # por posición: en pausa, quietos
        self.assertTrue(all(-0.15 <= flap.walker(i, 33.3)[0] <= 1.15 for i in range(flap.WALKERS)))
        self.assertEqual((flap.walkers(0, 0, False), flap.walkers(1, 0, False)), (6, 12))
        self.assertEqual(flap.walkers(1, 1.0, False), 0)  # el final vacía el vestíbulo
        self.assertEqual(flap.walkers(1, 0, True), 0)
        self.assertEqual(flap.puff(3, 7.0), flap.puff(3, 7.0))
        s, m, hr = flap.hands(10.0)
        self.assertAlmostEqual(s, 60.0)
        self.assertAlmostEqual(flap.hands(10.0, 1)[1] - m, 6.0)  # el drop hace saltar un minuto
        self.assertTrue(0 <= hr < 360)

    def test_giro(self):
        seq = flap.sequence("A", "Ñ", 3)
        self.assertEqual((seq[0], seq[-1], len(seq)), ("A", "Ñ", 4))
        self.assertEqual(len(flap.sequence("A", "Ñ", 1)), 3)
        self.assertEqual(flap.sequence("A", "B", 1, light=True), ["A", "B"])
        self.assertEqual(flap.flip(0.0, 3), (0, 0.0))
        self.assertEqual(flap.flip(flap.STEP * 1.5, 3)[0], 1)
        self.assertIsNone(flap.flip(flap.STEP * 3 + 0.01, 3))
        d = flap.delays(12)
        gaps = [b - a for a, b in zip(d, d[1:])]
        self.assertTrue(all(g >= 0 for g in gaps) and gaps[0] > gaps[-1])  # ola, no metrónomo
        self.assertLessEqual(d[-1], flap.LETTER_MAX + 1e-9)
        self.assertEqual(flap.delays(1), [0.0])
        self.assertNotEqual(flap.ghost(0, 0), flap.ghost(1, 0))

    def test_anticipacion_y_activacion(self):
        self.assertGreater(flap.cue(-0.06), 0.2)  # en tw = −0,06 ya no está en reposo
        self.assertEqual((flap.cue(-0.2), flap.cue(0.0)), (0.0, 0.0))
        self.assertEqual(flap.onset(0.0, 0, 0.4), 0.0)
        self.assertEqual(flap.onset(0.25, 3, 0.4), 1.0)  # encendida en ≤ 0,25 s
        self.assertLess(flap.onset(0.1, 3, 0.4), flap.onset(0.1, 0, 0.4))  # letra a letra

    def test_cruce_sin_hueco(self):
        """Barrido de 10 ms por cambios de línea: nunca las dos legibles (> 40 %) ni un fotograma sin letra."""
        from brillomusical import flap_view
        old = flap.layout("baila conmigo hasta el final".split())
        for new_words, times, ends in ((["nunca", "más"], [6.0, 8.0], [7.9, 9.8]),
                                       ("no me sueltes nunca más".split(), [6.0, 8.0], [8.0, 9.8]),
                                       (["otra"], [6.0, 10.0], [7.6, 12.0])):
            new = flap.layout(new_words)
            same = old[:2] == new[:2]
            d = flap.delays(len(new[2]))
            for step in range(int(times[0] * 100), int(times[1] * 100) + 120):
                pos = step / 100
                o, n, t0 = flap_view.pair(times, ends, pos)
                if n == 0:  # solo la primera
                    continue
                old_on, new_on, moving = 0, 0, False
                for (c, r), _ in old[2].items():
                    if same and (c, r) in new[2]:
                        continue
                    u = flap.leave(pos, t0, c, old[0])
                    old_on += u < 0.5
                    moving |= 0 < u < 1
                shared = 0
                for (c, r), (ch, i, k) in new[2].items():
                    src = old[2].get((c, r)) if same else None
                    steps = len(flap.sequence(src[0] if src else "A", ch, k + 3 * r)) - 1
                    f = flap.flip(pos - t0 - flap.NEW_AT - d[k], steps)
                    if f is None:
                        new_on += 1
                    elif f != (0, 0.0):
                        moving = True
                    elif src:
                        shared += 1  # aún muestra la letra vieja
                fo = (old_on + shared) / len(old[2])
                fn = new_on / len(new[2])
                self.assertFalse(fo > 0.4 and fn > 0.4, pos)
                self.assertTrue(old_on or shared or new_on or moving, f"tablero vacío en {pos}")

    def test_onda_solari(self):
        bw, bh, k = 770, 270, 5
        self.assertIsNone(flap.onda(0.05, 0, 0, bw, bh, k))  # recogida: aún no se mueve
        self.assertIsNotNone(flap.onda(0.16, 0, 0, bw, bh, k))
        self.assertIsNone(flap.onda(0.16, bw, bh, bw, bh, k))  # a la derecha llega después
        starts = [next(t / 100 for t in range(200) if flap.onda(t / 100, x, 0, bw, bh, k)) for x in (0, 400, 760)]
        self.assertTrue(starts[0] < starts[1] < starts[2])
        hit = [t / 100 for t in range(200) if any(flap.onda(t / 100, x, 0, bw, bh, j) for x in (0, 300, 760)
                                                    for j in range(8))]
        self.assertGreater(max(hit), 0.95)  # rebote
        self.assertLess(max(hit), flap.ONDA_END)
        self.assertTrue(any(flap.onda(t / 100, 100, 0, bw, bh, j)[2] == 0.5 for t in range(200) for j in range(8)
                            if flap.onda(t / 100, 100, 0, bw, bh, j)))
        self.assertAlmostEqual(max(flap.onda_dark(t / 100) for t in range(150)), 0.15, places=2)
        self.assertEqual(flap.onda_dark(1.5), 0.0)

    def test_golpe(self):
        self.assertEqual(flap.flutters(50, 0, 0), 2)  # 4 %
        self.assertLess(flap.flutters(50, 0.1, 0), flap.flutters(50, 0.8, 1))
        taken = {(c, 2) for c in range(16)}
        out = flap.shaken(12.5, 16, 4, taken, 3)
        self.assertEqual(out, flap.shaken(12.5, 16, 4, taken, 3))
        self.assertTrue(out and not taken & set(out))

    def test_color(self):
        from brillomusical import flap_view
        for rgb in ((38, 30, 52), (236, 228, 214), (255, 0, 170), (70, 160, 60), (150, 170, 40), (128, 128, 128)):
            acc = flap_view._tones(rgb)
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in acc))
            self.assertGreaterEqual(l, 0.52, rgb)
            self.assertGreaterEqual(color.contrast(acc, flap_view.FACE), 4.5)  # cantada sobre la ficha
            self.assertGreaterEqual(color.contrast(acc, (12, 12, 16)), 4.5)  # letra oscura sobre la que suena
            if 50 / 360 <= h <= 160 / 360:
                self.assertGreaterEqual(l, 0.55)  # verdes y amarillos sin oliva
        self.assertEqual(flap_view._tones((128, 128, 128)), flap_view._tones(flap_view.FALLBACK))


class TestFlapPaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, tildes, pausa, cachés y tiempos."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])

    def _win(self, setting, size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("flap")
        win.set_snapshot(snap(0.5))
        return win

    def test_pinta(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings, snap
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
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["flap"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["boards"]), 3)
        self.assertLessEqual(len(st["tiles"]), 320)
        win.close()

    def test_tildes(self):
        from brillomusical import flap_view
        for th, small in ((20, False), (52, False), (90, False), (52, True)):
            _, fm, base = flap_view._glyph(th, small)
            box = fm.tightBoundingRect("ÁÉÍÓÚÑ")
            self.assertGreaterEqual(base + box.top(), 1, th)  # la tilde no se corta arriba
            self.assertLessEqual(base + box.bottom(), th)

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win("high")
        a, b = QPixmap(1280, 720), QPixmap(1280, 720)
        s = dict(snap(1.3), playing=False)
        for _ in range(12):
            win.set_snapshot(s)
            win.render(a)
        win.set_snapshot(s)
        win.render(a)
        win.set_snapshot(s)
        win.render(b)
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno, en pleno drop) y barrido por un cambio de línea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                for k in range(12):
                    win.set_snapshot(snap(0.5 + 0.016 * k))
                    win.render(pm)
                win.set_drop()
                for rep in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.9 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                for rnd, acc in ((0, cold), (1, warm)):
                    mx = 0.0
                    for k in range(200):  # cruza el cambio de línea de 2,0 s y el de 3,2 s
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\nflap {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

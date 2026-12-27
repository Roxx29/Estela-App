"""Eclipse: tonos, luna que sigue a la palabra, coreografía, cruce de líneas, drop, escena, tildes, pintura y tiempos."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, color
from brillomusical import eclipse as ecl


class TestEclipse(unittest.TestCase):
    def test_tonos_y_contraste(self):
        for rgb in ((128, 128, 128), (0, 0, 0), (255, 255, 255), (230, 60, 60), (250, 240, 120), (70, 160, 60),
                    (255, 0, 170), (38, 30, 52)):
            c1, c2 = ecl.tones(rgb, (60, 110, 240))
            for c in (c1, c2):
                h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
                self.assertGreaterEqual(l, 0.52, rgb)
                self.assertGreaterEqual(s, 0.6, rgb)
            a = ecl.peak_alpha(c1)
            self.assertTrue(0.2 <= a <= 0.8)
            self.assertGreaterEqual(color.contrast(ecl.WHITE, color.mix(ecl.NIGHT, color.mix(c1, ecl.WHITE, 0.35), a)),
                                    4.5 if a > 0.2 else 1, rgb)
        r, g, b = ecl.tones((128, 128, 128))[0]
        self.assertGreater(r, b)  # gris: corona cálida de reserva
        h = colorsys.rgb_to_hls(*(v / 255 for v in ecl.tones((110, 170, 40))[0]))[0] * 360
        self.assertGreater(h, 110)  # verde-amarillo: esmeralda, nada de oliva

    def test_radio_pequeno(self):
        self.assertEqual(ecl.radius(5000, 100), ecl.DISC_MAX * 100)
        for ww in (20, 60, 120, 300):  # nunca más ancho que la palabra activa + 8 px
            self.assertLessEqual(ecl.radius(ww, 100), ww / 2 + 8)
        self.assertLessEqual(2 * ecl.DISC_MAX, 1.65)  # diámetro ≈ 1,15 × alto de la letra: no tapa a las vecinas

    def test_la_luna_sigue_con_muelle(self):
        times, centers, radii = [1.0, 2.0, 3.0], [(100, 50), (300, 50), (500, 90)], [40, 60, 80]
        self.assertIsNone(ecl.follow(1.0, [], [], [], 0.0))
        x, _, _ = ecl.follow(1.0, times, centers, radii, 1.0, (0, 50, 30))
        self.assertEqual(x, 0)  # empieza donde estaba
        self.assertAlmostEqual(ecl.follow(1.9, times, centers, radii, 1.0)[0], 100, delta=1)
        x, _, r = ecl.follow(2.1, times, centers, radii, 1.0)
        self.assertTrue(100 < x < 300 and 40 < r < 60)
        self.assertAlmostEqual(ecl.follow(2.6, times, centers, radii, 1.0)[0], 300, delta=6)
        prev = None  # sin saltos: barrido de 5 ms
        for k in range(800):
            x = ecl.follow(0.5 + k * 0.005, times, centers, radii, 1.0, (0, 50, 30))[0]
            if prev is not None:
                self.assertLess(abs(x - prev), 25)
            prev = x

    def test_coreografia_de_palabra(self):
        self.assertEqual(ecl.word_alpha(-1, 1), ecl.PENDING)
        self.assertGreater(ecl.word_alpha(-0.06, 1), ecl.PENDING)  # anticipación: sube antes de sonar
        self.assertLess(ecl.word_scale(-0.06), 1.0)  # y encoge un poco
        self.assertEqual(ecl.word_alpha(0.5, 1), 1.0)
        self.assertAlmostEqual(ecl.word_alpha(5, 1), ecl.SUNG)
        peak = max(ecl.word_scale(t / 1000) for t in range(0, 300))
        self.assertTrue(1.04 <= peak <= 1.08)  # asoma con pasada
        self.assertEqual(ecl.word_scale(0.45), 1.0)  # asentada antes de 0,45 s
        starts = []  # ola: huecos que se acortan, línea entera ≤ 0,30 s
        for i in range(6):
            t = next(k / 1000 for k in range(1000) if ecl.word_enter(k / 1000, i, 6)[0] > 0)
            starts.append(t)
        self.assertLessEqual(starts[-1], 0.30)
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertGreater(gaps[0], gaps[-1])
        self.assertEqual(ecl.word_enter(1.0, 0, 6), (1.0, 0.0))
        self.assertGreater(ecl.leave_rise(0.1), ecl.leave_rise(0.9))

    def test_cruce_sin_dos_lineas_ni_hueco(self):
        times, ends = [0.0, 2.0, 2.3, 4.0], [1.9, 2.25, 3.9, 5.0]
        for k in range(600):
            pos = k * 0.01
            old, new = arc.pair(times, ends, pos)
            ao, an = arc.crossfade(pos, ends[old], times[new]) if old >= 0 else (0.0, 1.0)
            self.assertFalse(ao > 0.4 and an > 0.4, pos)
            self.assertGreater(max(ao, an), 0.0, pos)
        self.assertLess(ecl.last_fade(9.0, 5.0), 0.01)
        self.assertEqual(ecl.last_fade(5.5, 5.0), 1.0)

    def test_golpe_y_drop(self):
        self.assertEqual(ecl.pulse(-0.1), (0.0, 0.0))
        self.assertAlmostEqual(ecl.pulse(0.04)[1], ecl.BEAT_GLOW)
        self.assertEqual(ecl.pulse(0.5), (0.0, 0.0))
        self.assertLess(ecl.drop(0.11)["scale"], 0.75)  # recogida: la corona se contrae
        self.assertLess(ecl.drop(0.11)["dim"], 0.9)
        hit = ecl.drop(0.25)
        self.assertGreater(hit["flare"], 0.9)  # punto de diamante
        self.assertGreater(max(ecl.drop(t / 100)["scale"] for t in range(160)), 1.55)  # se abre a 1,6×
        self.assertGreater(ecl.drop(1.0)["turn"], 15)
        self.assertTrue(0 < ecl.drop(0.8)["sweep"] < 1)  # el perfil se enciende de izquierda a derecha
        self.assertEqual(ecl.drop(ecl.DROP_LIFE)["flare"], 0.0)
        self.assertEqual(ecl.drop(ecl.DROP_LIFE)["scale"], 1.0)
        self.assertLess(ecl.drop(0.25, 0.5)["flare"], hit["flare"])  # segundo drop: mitad
        self.assertTrue(1.2 <= ecl.DROP_LIFE <= 1.8)


class TestEclipseEscena(unittest.TestCase):
    def test_escena_sigue_la_cancion(self):
        verse = ecl.scene(0.2, 0, 0, 0, 0)
        chorus = ecl.scene(0.8, 1, 0, 0, 0)
        outro = ecl.scene(0.3, 0, 0, 0, 1)
        self.assertLess(verse["rays"], chorus["rays"])  # serpentinas en el estribillo
        self.assertLess(verse["outer"], chorus["outer"])
        self.assertLess(verse["scale"], chorus["scale"])
        self.assertLess(verse["rim"], chorus["rim"])
        self.assertLess(outro["stars"], verse["stars"])  # amanece: se apagan las estrellas
        self.assertEqual(outro["dawn"], 1.0)
        self.assertTrue(all(0 <= v <= 1.2 for s in (verse, chorus, outro) for v in s.values()))
        self.assertEqual(ecl.moon_away(0, 50), 0)
        self.assertGreater(ecl.moon_away(1, 50), 50)

    def test_perfil_y_polvo(self):
        self.assertTrue(all(0.7 < ecl.ridge_y(k / 50) < 0.9 for k in range(51)))
        self.assertTrue(all(ecl.far_ridge_y(k / 50) < 0.86 for k in range(51)))
        for pos in (0.0, 3.3, 47.1):
            pts = ecl.dust(26, 1280, 720, pos, 1.0)
            self.assertEqual(len(pts), 26)
            self.assertTrue(all(not 0.33 * 720 < y < 0.62 * 720 for _, y, _, _ in pts))
        self.assertLess(len(ecl.dust(26, 1280, 720, 0, 0)), 26)  # calma: menos motas
        self.assertEqual(ecl.dust(26, 1280, 720, 5.0, 0.5), ecl.dust(26, 1280, 720, 5.0, 0.5))


def _app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class TestEclipsePaint(unittest.TestCase):
    """Sin letra, franja reservada, voz v2, coros, palabra enorme, Ligera, drop, pausa, cachés y tiempos."""

    def _win(self, setting, size=(1280, 720)):
        _app()
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("eclipse")
        return win

    def test_tildes(self):
        _app()
        from brillomusical import eclipse_view
        from tests.test_tildes import ink_rows
        first, last, h = ink_rows(eclipse_view._word_pm({}, "ÁÉÍÓÚÑ", 100, 1.0))
        self.assertGreater(first, 0)  # la fila 0 es transparente: la tilde no se corta
        self.assertLess(last, h - 1)
        first, last, h = ink_rows(eclipse_view._halo_pm({}, "ÚÑÉÍ", 100, (230, 80, 90), 1.0))
        self.assertGreater(first, 0)
        self.assertLess(last, h - 1)

    def test_horneado_repartido(self):
        """El primer fotograma hornea una capa; las demás de una en una, y en un drop no se rehornea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        _app()
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            st = win.views["eclipse"]
            self.assertEqual(len(st["lay"]), 1)
            for k in range(20):
                win.set_snapshot(snap(0.5 + 0.016 * k))
                win.render(pm)
            n = len(st["lay"])
            self.assertGreaterEqual(n, 9)  # todo listo en ~12 fotogramas
            win.set_snapshot(dict(snap(0.9), color=(70, 160, 60), palette=[(70, 160, 60), (150, 170, 40)]))
            win.set_drop()
            win.render(pm)
            self.assertEqual(len(st["lay"]), 0)  # carátula nueva en pleno drop: pinta con las viejas
            self.assertGreaterEqual(len(st["lay_old"]), n)
            win.close()

    def test_pinta(self):
        from PySide6.QtGui import QPainter, QPixmap
        from brillomusical import eclipse_view
        from tests.test_constellation import snap
        _app()
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            win.set_snapshot(snap(0.5))
            win.render(pm)
            win.set_lyrics("", [])
            win.render(pm)
            from tests.test_constellation import MODEL
            win.set_lyrics("", MODEL)
            win.reserve_right(200)
            win.set_drop()
            win.beat()
            for pos in (0.0, 0.5, 1.05, 1.2, 3.25, 4.7, 14.1, 30.0, 2.0):  # el último: salto hacia atrás
                win.set_snapshot(snap(pos))
                win.render(pm)
            self.assertIn("eclipse", win.views)
            win.set_snapshot(dict(snap(2.5), playing=False))
            shots = []
            for wait in (0.0, 0.7):  # en pausa la vista no cambia (golpe y drop ya pasaron)
                pm.fill(0)
                q = QPainter(pm)
                eclipse_view.paint(win, q, time.monotonic() + 5 + wait, 1280, 720)
                q.end()
                shots.append(pm.toImage())
            self.assertEqual(shots[0], shots[1])
            win.close()
        win = self._win("high", (640, 360))
        long = "supercalifragilisticoespialidoso" * 3
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": "v2" if i % 2 else None,
                             "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, long if j == 3 and i % 3 else
                                        f"p{i}x{j}", j == 2) for j in range(4)]} for i in range(40)])
        for k in range(160):
            win.set_snapshot(snap(k * 0.5 + 0.05))
            win.render(pm)
        st = win.views["eclipse"]
        self.assertLessEqual(len(st["lines"]), 6)
        self.assertLessEqual(len(st["ink"]), 160)
        self.assertLessEqual(len(st["halo"]), 24)
        for L in st["lines"].values():  # la palabra enorme cabe en la zona libre
            self.assertTrue(all(b is None or (b.left() > -40 and b.right() < 680) for b in L["boxes"]))
        win.close()

    def test_sin_huerfana(self):
        _app()
        from brillomusical import constellation, eclipse_view, quality
        from tests.test_constellation import Frames, Settings, words
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        win.resize(1280, 720)
        text = "Baila conmigo hasta el final de la noche entera"
        win.set_lyrics("", [{"t": 0.0, "end": 4.0, "agent": "v1", "words": words(0.0, text.split())}])
        L = eclipse_view._line(win, {}, 0, 1280, 720, ((230, 60, 60), (60, 110, 240)))
        rows = {}
        for i, b in enumerate(L["boxes"]):
            rows.setdefault(round(b.top()), []).append(i)
        self.assertGreaterEqual(min(len(r) for r in rows.values()), 2)
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno) y barrido cruzando un cambio de línea."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        _app()
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                for k in range(16):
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
                    for k in range(200):  # 0,6 → 3,8 s: cruza dos cambios de línea
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            print(f"\neclipse {setting}: tanda {best:.1f} ms, barrido frío {min(cold):.1f}, caliente {min(warm):.1f}")
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)


if __name__ == "__main__":
    unittest.main()

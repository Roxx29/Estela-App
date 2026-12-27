"""Polvo: color, estados de palabra, cruce, drop, escena, reparto de partículas y pintura sin pantalla."""
import colorsys
import os
import time
import unittest

from brillomusical import arc, color, dust

BG = dust.BG


def part(hx=100.0, hy=50.0, r1=0.3, wv=0.5, life=1.2):
    """Partícula con desvío de nube (10, -5), viento (30, -20) px/s."""
    return (hx, hy, 10.0, -5.0, 1.0, r1, 0.0, wv, 30.0, -20.0, life)


def run(parts, tw, age=5.0, te=-1.0, push=1.0, q=1.0, spread=1.0, ash=None):
    out = [[] for _ in range(dust.LEVELS)]
    dust.line_points([parts], [(tw, q, push, spread, 100.0, 50.0)], (age, te, 3.0, 2.0, 5.0, 1.0),
                     out, lambda x, y: (x, y), None, ash)
    return out


def first(out):
    return next(pt for lvl in out for pt in lvl)


class TestDust(unittest.TestCase):
    def test_color(self):
        covers = {"oscura": (38, 30, 52), "clara": (236, 228, 214), "saturada": (255, 0, 170),
                  "verde": (70, 160, 60), "amarilla": (150, 170, 40), "gris": (128, 128, 128), "negra": (0, 0, 0)}
        for name, rgb in covers.items():
            v = dust.vivid(rgb)
            self.assertGreaterEqual(color.contrast(v, BG), 4.5, name)
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in v))
            self.assertGreaterEqual(l, 0.52, name)
            if name in ("verde", "amarilla"):
                self.assertFalse(60 <= h * 360 < 130, name)  # nunca oliva: esmeralda o naranja
        self.assertEqual(dust.vivid((128, 128, 128)), dust.vivid((10, 10, 10)))  # sin color: dorado propio
        h = colorsys.rgb_to_hls(*(c / 255 for c in dust.vivid((0, 0, 0))))[0] * 360
        self.assertTrue(25 <= h <= 45)  # #E9B872
        self.assertLessEqual(colorsys.rgb_to_hls(*(c / 255 for c in dust.vivid((255, 0, 170))))[2], 0.86)
        self.assertEqual(dust.dark_of(dust.vivid((70, 160, 60))), dust.COOL)
        pal = dust.palette(dust.vivid((230, 60, 60)))
        self.assertEqual(len(pal), dust.LEVELS)
        self.assertTrue(all(a < b for (_, a), (_, b) in zip(pal, pal[1:])))

    def test_partir_linea(self):
        self.assertEqual(dust.split([100, 100], 10, 500), [[0, 1]])
        rows = dust.split([200, 260, 180, 60, 150], 20, 700)  # «Baila conmigo hasta el final»
        self.assertEqual(len(rows), 2)
        self.assertGreaterEqual(len(rows[1]), 2)  # nunca una palabra huérfana abajo
        self.assertEqual(dust.split([300, 300, 300], 10, 500)[1], [1, 2])

    def test_estado_de_palabra(self):
        rest = dust.word_state(-1.0, 0.4, 0)
        anti = dust.word_state(-0.06, 0.4, 0)
        self.assertGreater(anti[0], rest[0])  # anticipación: se enciende
        self.assertLess(anti[3], rest[3])  # y la nube se condensa
        self.assertGreater(anti[2], rest[2])  # la nítida tenue se enciende
        self.assertAlmostEqual(rest[2], dust.PEND_SHARP)  # la pendiente se lee
        q, push, sharp, _ = dust.word_state(0.25, 0.4, 1.0)
        self.assertGreater(sharp, 0.99)  # activación ≤ 0,25 s
        self.assertAlmostEqual(push, 1 + dust.BEAT)
        self.assertLessEqual(dust.BEAT, 0.03)  # el golpe fuerte va en los granos, no en la letra
        q, push, sharp, _ = dust.word_state(3.0, 0.4, 1.0)
        self.assertAlmostEqual(sharp, dust.SUNG_SHARP)
        self.assertAlmostEqual(q, dust.SUNG)
        self.assertLess(dust.word_state(0.25, 0.4, 0, chorus=True)[2], 0.8)
        self.assertGreater(dust.word_state(0.2, 0.0, 0)[2], 0.0)

    def test_posiciones_y_salida(self):
        p = part()
        pending = run([p], tw=-1)
        x, y = first(pending)
        self.assertLess(x, 100.0)  # la pendiente espera a barlovento (izquierda, abajo)
        formed = run([p], tw=1.0)
        self.assertEqual(formed[-1], [(100.0, 50.0)])
        self.assertEqual(run([p], tw=1.0), formed)  # determinista
        mid = first(run([p], tw=dust.CONVERGE / 3))
        self.assertTrue(x <= mid[0] <= 100.0)
        bx, by = first(run([p], tw=1.0, te=0.12))
        self.assertGreater(bx, 100.0)  # el viento se la lleva a la derecha
        self.assertLess(by, 50.0)  # y arriba
        self.assertEqual(sum(map(len, run([p], tw=1.0, te=0.35))), 0)  # el cuerpo ya se ha ido
        ash = []
        run([part(r1=0.05)], tw=1.0, te=0.5, ash=ash)
        self.assertEqual(len(ash), 1)  # la ceniza sigue un poco más
        self.assertEqual(sum(map(len, run([part(r1=0.9)], tw=1.0, age=0.0))), 0)  # entrada grano a grano
        beat = run([part(hx=140.0)], tw=1.0, push=1.03)
        self.assertAlmostEqual(first(beat)[0], 100 + 40 * 1.03)

    def test_atajo_de_palabras_formadas(self):
        parts = [part(hx=100.0 + i, r1=i / 10) for i in range(10)]
        fixed = [[(p[0], p[1]) for p in parts]]
        for tw, te, push in ((1.0, -1.0, 1.0), (0.1, -1.0, 1.0), (1.0, 0.2, 1.0), (1.0, -1.0, 1.05), (-1, -1, 1.0)):
            a, b = [[[] for _ in range(dust.LEVELS)] for _ in range(2)]
            line = (5.0, te, 3.0, 2.0, 5.0, 1.0)
            dust.line_points([parts], [(tw, 0.7, push, 1.0, 100.0, 50.0)], line, a, lambda x, y: (x, y))
            dust.line_points([parts], [(tw, 0.7, push, 1.0, 100.0, 50.0)], line, b, lambda x, y: (x, y), fixed)
            self.assertEqual(a, b, (tw, te, push))

    def test_cruce(self):
        """Barrido cada 10 ms: nunca dos líneas > 0,4 ni un hueco; la salida (viento) ya ha llevado la vieja."""
        for old_end, new_start in ((2.0, 2.0), (1.6, 2.0), (2.0, 2.05)):
            t = 1.0
            while t < 3.0:
                a_old, a_new = arc.crossfade(t, old_end, new_start)
                self.assertFalse(a_old > 0.4 and a_new > 0.4, t)
                self.assertGreater(max(a_old, a_new), 0.0, t)
                te = t - arc.cross_start(old_end, new_start)
                if te >= 0.12:
                    self.assertLess(a_old, 0.2)
                t += 0.01
        self.assertGreater(dust.exit_shift(0.12), 30)
        self.assertEqual(dust.exit_shift(-0.1), 0.0)

    def test_drop(self):
        self.assertEqual(dust.drop_pull(-0.1), 0.0)
        self.assertAlmostEqual(dust.drop_pull(0.12), -0.15)  # recogida
        self.assertGreater(dust.drop_pull(0.4), 0.2)  # onda
        self.assertLess(abs(dust.drop_pull(1.55)), 0.01)  # se posa
        frames = [dust.drop_flash(k / 60) for k in range(120)]
        self.assertLessEqual(max(frames), 0.18)
        self.assertLessEqual(sum(1 for f in frames if f), 2)
        self.assertIsNone(dust.ring_state(0.05, 1280))
        r1, flat1, a1, _ = dust.ring_state(0.2, 1280)
        r2, flat2, a2, _ = dust.ring_state(1.4, 1280)
        self.assertGreater((r1 - dust.ring_state(0.12, 1280)[0]) / 0.08, 500)  # sale rápido
        self.assertLess(flat2, flat1)  # se achata en galaxia
        self.assertLess(a2, a1)
        self.assertIsNone(dust.ring_state(dust.DROP, 1280))
        self.assertLessEqual(len(dust.ring_points(dust.RING, 0.5, 640, 300, 1280)), 1.5 * dust.RING)  # anillo + eco

    def test_escena(self):
        a = dust.band_points(dust.BAND, 1.0, 640, 360, 1280, 720)
        self.assertEqual(a, dust.band_points(dust.BAND, 1.0, 640, 360, 1280, 720))
        self.assertNotEqual(a, dust.band_points(dust.BAND, 1.1, 640, 360, 1280, 720))  # gira con la fase
        wide = dust.band_points(dust.BAND, 1.0, 640, 360, 1280, 720, 1.6)
        spread = lambda pts: sum(abs(y - 360) for _, y, _ in pts)  # noqa: E731
        self.assertGreater(spread(wide), spread(a))  # estribillo: banda más ancha
        g = dust.grains(dust.GRAINS, 2.0, 0.0, 1280, 720)
        self.assertEqual(len(g), dust.GRAINS)
        self.assertNotEqual(g, dust.grains(dust.GRAINS, 2.0, 1.0, 1280, 720))  # el final cae
        self.assertLessEqual(dust.GRAINS + dust.MOTES, 140)
        self.assertLessEqual(dust.GRAINS_LIGHT, 40)
        self.assertLessEqual(dust.CAP_LIGHT, 200)
        self.assertEqual(len(dust.motes(dust.MOTES, 1.0, 1280, 720)), dust.MOTES)
        o = dust.orbit(dust.ORBIT, 2.0, 640, 300, 400, 120)
        self.assertEqual(len(o), dust.ORBIT)
        self.assertEqual(o, dust.orbit(dust.ORBIT, 2.0, 640, 300, 400, 120))  # quieta en pausa
        self.assertNotEqual(o, dust.orbit(dust.ORBIT, 2.1, 640, 300, 400, 120))  # gira con la canción
        self.assertTrue(all(abs(x - 640) <= 400 * 1.3 + 1 for x, _, _ in o))  # alrededor de la línea
        self.assertLessEqual(dust.ORBIT_LIGHT, 0.3 * dust.ORBIT)
        self.assertGreaterEqual(dust.PEND_SHARP, 0.5)  # inactivas legibles (~70 % con su polvo)


class TestDustPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self, setting="high", size=(1280, 720)):
        from brillomusical import constellation, quality
        from tests.test_constellation import MODEL, Frames, Settings
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(*size)
        win.set_lyrics("", MODEL)
        win._apply_style("dust")
        return win

    def test_tildes(self):
        from PySide6.QtGui import QImage
        from brillomusical import dust_view
        win = self._win()
        pm = win._text_pixmap("ÁÉÍÓÚÑ", 90, True, (255, 255, 255), False)
        img = pm.toImage().convertToFormat(QImage.Format_ARGB32)
        self.assertTrue(all(img.pixelColor(x, 0).alpha() == 0 for x in range(img.width())))  # fila 0 vacía
        pts = dust_view._mask(win, {}, "ÁÉÍÓÚÑ", 90)
        dpr = pm.devicePixelRatio()
        self.assertGreater(min(y for _, y in pts), 1.0)  # la tilde no se corta en la máscara
        self.assertLess(max(y for _, y in pts), pm.height() / dpr)
        win.close()

    def test_casos_limite(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            win = self._win(setting)
            for reserved in (0, 320):
                win.reserve_right(reserved)
                for pos in (0.1, 0.5, 1.05, 1.3, 2.5, 3.3, 4.7, 5.5, 8.0, 14.2, 17.5, 30.0):
                    win.set_snapshot(snap(pos))
                    win.render(pm)
            lay = win.views["dust"]["lay"]
            for (idx, w, h, res, light), v in lay.items():
                self.assertEqual(light, setting == "light")
                n = sum(map(len, v["groups"]))
                self.assertLessEqual(n, dust.CAP_LIGHT if light else dust.CAP)
                for r in v["rects"]:
                    self.assertLessEqual(r.right(), w - res + 1, (idx, res))
                    self.assertGreaterEqual(r.left(), 0)
                    self.assertLess(r.bottom(), 0.88 * h)
            win.drop_t = time.monotonic()
            for k in range(8):
                win.set_snapshot(snap(1.2 + 0.05 * k))
                win.render(pm)
            win.set_snapshot(dict(snap(1.0), ad=True))
            win.render(pm)
            win.set_lyrics("", [(0.0, "una sola"), (2.0, "letra por líneas sin tiempos por palabra que es "
                                                          "bastante larga y no cabe en dos filas de ninguna manera"),
                                (4.0, "x")])
            for pos in (0.1, 1.0, 2.5, 4.5, 30.0):
                win.set_snapshot(snap(pos))
                win.render(pm)
            win.close()

    def test_pausa_quieta(self):
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import snap
        win = self._win()
        a, b = QPixmap(640, 360), QPixmap(640, 360)
        win.resize(640, 360)
        for k in range(12):  # hornea todo antes de comparar
            win.set_snapshot(snap(1.0 + 0.016 * k))
            win.render(a)
        from PySide6.QtGui import QPainter
        from brillomusical import dust_view
        now = time.monotonic()
        for pm, t in ((a, now), (b, now + 0.7)):  # solo el estilo (el acabado de la ventana lleva grano por reloj)
            q = QPainter(pm)
            dust_view.paint(win, q, t, 640, 360)
            q.end()
        self.assertEqual(a.toImage(), b.toImage())
        win.close()

    def test_tiempos(self):
        """Mínimo de 5 tandas de 10 fotogramas (golpe en cada uno) y barrido cruzando cambios de línea.

        Con otros agentes a la vez la contención solo suma: el barrido se repite en ventanas nuevas y cuenta el
        menor de los peores fotogramas (1.ª pasada en frío, 2.ª ya caliente)."""
        from PySide6.QtGui import QPixmap
        from tests.test_constellation import FACTOR_CI, snap
        pm = QPixmap(1280, 720)
        for setting in ("high", "light"):
            cold, warm, best = [], [], 1e9
            for _ in range(3):
                win = self._win(setting)
                win.set_drop()
                for pos in (0.5, 0.9, 1.3):
                    for k in range(12):
                        win.set_snapshot(snap(pos + 0.016 * k))
                        win.render(pm)
                for rep in range(5):
                    t0 = time.perf_counter()
                    for k in range(10):
                        win.beat()
                        win.set_snapshot(snap(0.9 + 0.016 * k))
                        win.render(pm)
                    best = min(best, (time.perf_counter() - t0) / 10 * 1000)
                for rnd, acc in ((0, cold), (1, warm)):
                    mx = 0.0
                    for k in range(160):
                        s = snap(0.6 + 0.016 * k)
                        win.set_snapshot(dict(s, playing=True) if rnd else s)
                        t0 = time.perf_counter()
                        win.render(pm)
                        mx = max(mx, time.perf_counter() - t0)
                    acc.append(mx * 1000)
                win.close()
                if min(cold) < 25 * FACTOR_CI and min(warm) < 14 * FACTOR_CI and best < 14 * FACTOR_CI:
                    break
            self.assertLess(best, 14 * FACTOR_CI, setting)
            self.assertLess(min(cold), 25 * FACTOR_CI, setting)
            self.assertLess(min(warm), 14 * FACTOR_CI, setting)

    def test_cache_acotada_en_cancion_larga(self):
        from PySide6.QtGui import QPixmap
        from brillomusical import dust_view
        from tests.test_constellation import snap
        win = self._win(size=(640, 360))
        win.set_lyrics("", [{"t": 2.0 * i, "end": 2.0 * i + 1.8, "agent": None,
                  "words": [(2.0 * i + 0.4 * j, 2.0 * i + 0.4 * j + 0.35, f"p{i}x{j}", False) for j in range(4)]}
                 for i in range(40)])
        pm = QPixmap(640, 360)
        for k in range(160):
            win.set_snapshot(snap(k * 0.5))
            win.render(pm)
        self.assertLessEqual(len(win.views["dust"]["lay"]), dust_view.LAYS)
        win.close()


if __name__ == "__main__":
    unittest.main()

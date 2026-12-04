"""Dibujo de la constelación sin pantalla (Qt offscreen): dúo, coros, karaoke, cuenta atrás y franja reservada."""
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# El runner de GitHub es ~2,5 veces más lento (Nueva York: 9,5 ms frente a ~3,8 ms): en CI los límites de tiempo se triplican
FACTOR_CI = 3 if os.environ.get("CI") else 1

from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from brillomusical import constellation, kinetic, quality  # noqa: E402


class Settings(dict):
    def value(self, key, default=None, type=None):  # noqa: A002 (misma firma que QSettings)
        return self.get(key, default)

    def setValue(self, key, value):  # noqa: N802
        self[key] = value


class Frames(QObject):
    tick = Signal()

    def want(self, name, on):
        pass


def words(t, texts, bg=False, step=0.4):
    return [(t + i * step, t + (i + 1) * step - 0.05, w, bg) for i, w in enumerate(texts)]


MODEL = [
    {"t": 0.0, "end": 2.0, "agent": "v1", "words": words(0.0, "yo te quiero tanto".split())
     + words(1.6, ["(oh)"], bg=True)},
    {"t": 1.0, "end": 3.0, "agent": "v2", "words": words(1.0, "y yo a ti".split())},
    {"t": 3.2, "end": 4.6, "agent": "v1000", "words": words(3.2, "los dos juntos".split())},
    {"t": 4.6, "end": 4.6, "agent": None, "words": []},
    {"t": 14.0, "end": 16.0, "agent": "v1", "words": words(14.0, "otra vez".split())},
]


def snap(pos):
    return {"title": "Canción", "artist": "Dúo", "album": "Disco", "duration": 200, "ad": False,
            "color": (230, 60, 60), "palette": [(230, 60, 60), (60, 110, 240)], "backdrop": None, "cover": None,
            "art_id": None, "playing": False, "pos": pos, "stamp": time.time(), "stamp_ok": True, "rate": 1.0}


class TestConstellationPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor("high"))
        self.win.resize(1280, 720)
        self.win.set_lyrics("", MODEL)
        self.pm = QPixmap(1280, 720)

    def paint(self, pos):
        self.win.set_snapshot(snap(pos))
        self.win.render(self.pm)

    def test_pestanas_del_panel(self):
        """Las tres pestañas se pintan (con y sin cosas) y «Mis playlists» ofrece las de la cuenta."""
        self.win.set_snapshot(snap(1.0))
        pl = [{"id": "PL1", "title": "Gym", "artist": "Playlist", "thumb": ""}]
        for logged, playlists in ((False, None), (True, None), (True, []), (True, pl)):
            self.win.set_account(logged=logged, playlists=playlists)
            for tab in (0, 1, 2):
                self.win.panels.tab, self.win.panels.right, self.win.panels.near_r = tab, 1.0, True
                self.win.render(self.pm)
        self.win.panels.tab = 1
        self.win.render(self.pm)
        self.assertEqual(self.win.carousel[0]["entry"], ("playlist", pl[0], "PL1"))
        self.win.panels.tab = 0
        self.win.render(self.pm)
        self.assertTrue(all(c["kind"] != "playlist" for c in self.win.carousel))

    def test_duo_coros_karaoke_y_cuenta_atras(self):
        self.assertTrue(self.win.duet)
        for pos in (0.1, 0.5, 1.2, 1.7, 2.5, 3.5, 4.4, 8.0, 11.5, 12.5, 13.5, 14.2):
            self.paint(pos)
        v2 = self.win._voice("v2")
        self.assertNotEqual(v2, tuple(self.win.rgb))
        self.assertIs(v2, self.win._voice("v2"))  # una vez por canción
        self.assertEqual(self.win.breaks, [(4.6, 14.0)])

    def test_palabra_actual_no_retrocede_por_un_tiron(self):
        self.paint(1.25)
        cur = self.win.cur_state[1]
        self.paint(1.0)  # 0,25 s atrás (p. ej. el desfase): no retrocede
        self.assertEqual(self.win.cur_state[1], cur)

    def test_letra_mejor_entra_en_la_siguiente_estrofa(self):
        self.paint(0.5)
        better = [dict(line) for line in MODEL]
        self.win.update_lyrics(better)
        self.paint(1.0)  # misma estrofa: sigue la letra anterior
        self.assertIs(self.win.raw, MODEL)
        self.paint(14.2)  # estrofa nueva
        self.assertIs(self.win.raw, better)
        self.assertIsNone(self.win.pending)
        self.win.set_reserved_right(100)
        self.assertEqual(self.win.reserved, 100)

    def test_franja_reservada_sin_recolocar(self):
        self.paint(2.5)
        pts = self.win._stanza(0)[1]
        x0 = self.win._px(pts[1])[0]
        self.win.reserve_right(320)
        self.paint(2.5)
        self.assertIs(self.win._stanza(0)[1], pts)  # misma colocación
        self.assertLessEqual(self.win._px(pts[1])[0], max(x0, 1280 - 320))
        self.assertTrue(all(self.win._px(p)[0] <= 1280 - 320 for p in pts))

    def test_presupuesto_por_fotograma(self):
        for pos in (0.1, 0.5):  # calentar cachés (fondo, halos, etiquetas)
            self.paint(pos)
        n, t0 = 60, time.perf_counter()
        for i in range(n):
            self.paint(0.5 + 3.5 * i / n)
        ms = (time.perf_counter() - t0) / n * 1000
        print(f"\nconstelación: {ms:.2f} ms/fotograma (offscreen, 1280×720)")
        self.assertLess(ms, 4 * FACTOR_CI)  # presupuesto: < 4 ms por fotograma (aquí ~1 ms: margen para CI y equipos lentos)

    def test_loco_sin_capa_doble(self):
        calls = []
        draw = self.win.finish.draw
        self.win.finish.draw = lambda *a, **k: (calls.append(1), draw(*a, **k))
        self.paint(0.5)
        self.assertEqual(len(calls), 1)
        self.win.set_snapshot(snap(0.6))
        self.win.style_setting, self.win.animating = "loco", True
        self.win.loco_next = ("kinetic", "iris", "stanza")  # cambio de estilo en este fotograma: instantánea + nuevo
        self.win.render(self.pm)
        self.assertEqual(self.win.style, "kinetic")
        self.assertIsNotNone(self.win.loco_tr)
        self.assertEqual(len(calls), 2)  # la instantánea del estilo que se va no lleva su propia capa

    def test_todos_los_estilos_en_alta_y_ligera(self):
        for setting in ("high", "light"):
            for style in kinetic.STYLES:
                win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
                win.resize(1280, 720)
                win.set_lyrics("", MODEL)
                win._apply_style(style)
                blooms = []
                draw_bloom = win.finish.draw_bloom
                win.finish.draw_bloom = lambda *a, _d=draw_bloom, **k: (blooms.append(1), _d(*a, **k))
                for pos in (0.1, 0.5, 1.2, 2.5, 3.5, 8.0, 14.2):
                    win.set_snapshot(snap(pos))
                    win.render(self.pm)
                    win.trans_t0 -= 10  # la transición de estrofa ya terminó: las etiquetas están a la vista
                    win.render(self.pm)
                # Cinta va sobre papel claro: sombra, no luz. Neón conserva el halo corto del tubo también en Ligera
                glows = style == "neon" or (setting == "high" and style != "ribbon")
                self.assertEqual(bool(blooms), glows, (setting, style))
                if setting == "high":
                    n, runs = 20, []
                    for _ in range(3):  # la mejor de tres tandas: un pico de la máquina no cuenta
                        t0 = time.perf_counter()
                        for i in range(n):
                            win.set_snapshot(snap(0.5 + 3.5 * i / n))
                            win.render(self.pm)
                        runs.append((time.perf_counter() - t0) / n * 1000)
                    ms = min(runs)
                    print(f"\n{style}: {ms:.2f} ms/fotograma (offscreen, 1280×720)")
                    self.assertLess(ms, 6 * FACTOR_CI, style)  # Nueva York ya rondaba 3,8 ms antes del acabado (que suma ~0,3)

    def test_neon_casos_limite(self):
        win = self.win
        win._apply_style("neon")
        self.paint(0.5)
        self.assertTrue(win.neon_rects)
        win.reserve_right(320)
        for pos in (0.5, 1.2, 3.5, 4.4):
            self.paint(pos)
            self.assertTrue(win.neon_rects, pos)
            self.assertTrue(all(r.right() <= 1280 - 320 and r.left() >= 0 for r in win.neon_rects), pos)
        for pos in (4.7, 8.0, 12.5):  # fin de estrofa (línea vacía) e instrumental: sin letrero
            self.paint(pos)
            self.assertEqual(win.neon_rects, [])
        self.assertEqual([len(s) for s in win.kin["neon_st"]], [5, 4, 3, 0, 2])  # tartamudeos de toda la canción
        on = sorted(t for line, s in zip(win.lines, win.kin["neon_st"]) for t, f in zip(line[1].times, s) if f)
        self.assertTrue(all(b - a >= 0.35 - 1e-9 for a, b in zip(on, on[1:])))  # también de una línea a otra
        win.drop_t = time.monotonic()  # drop: apagón y sobrebrillo
        self.paint(1.2)
        win.set_snapshot(dict(snap(1.0), ad=True))  # anuncio
        win.render(self.pm)
        win.set_lyrics("Sin letra", [])  # sin letra
        self.paint(1.0)
        self.assertEqual(win.neon_rects, [])
        win.set_lyrics("", [(0.0, "una sola"), (2.0, "letra por líneas sin tiempos por palabra que es bastante larga"),
                            (4.0, "x")])
        for pos in (0.1, 1.0, 2.5, 4.5, 30.0):
            self.paint(pos)
        self.assertEqual(len(win.neon_rects), 1)
        win.resize(480, 270)  # ventana mínima
        self.paint(2.5)
        self.assertTrue(all(r.right() <= 480 for r in win.neon_rects))

    def test_transicion_sin_guardar(self):
        settings = self.win.settings
        self.win.set_transition("rain", persist=False)  # invitado de una sala: la del anfitrión, sin guardarla
        self.assertEqual(self.win.trans_setting, "rain")
        self.assertNotIn("lyrics_transition", settings)
        self.win.set_transition("wave")
        self.assertEqual(settings["lyrics_transition"], "wave")


if __name__ == "__main__":
    unittest.main()

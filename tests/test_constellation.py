"""Dibujo de la constelación sin pantalla (Qt offscreen): dúo, coros, karaoke, cuenta atrás y franja reservada."""
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# El runner de GitHub es ~2,5 veces más lento (Nueva York: 9,5 ms frente a ~3,8 ms): en CI los límites de tiempo se triplican
FACTOR_CI = 3 if os.environ.get("CI") else 1

from PySide6.QtCore import QEvent, QObject, QPointF, Qt, Signal  # noqa: E402
from PySide6.QtGui import QKeyEvent, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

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

    def test_cada_estilo_tiene_pintura(self):
        from brillomusical import vistas
        own = {"constellation", "kinetic", "ribbon", "nyc", "neon"}  # pintados en esta ventana
        self.assertEqual(set(kinetic.STYLES) - own, set(vistas.VIEWS))
        self.assertTrue(set(kinetic.STYLE_NAMES) == set(kinetic.STYLES) >= kinetic.FLAT >= kinetic.PAPER)
        self.assertTrue({s for s, _ in kinetic.GENRES} <= set(kinetic.STYLES))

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
                glows = style == "neon" or (setting == "high" and style not in kinetic.FLAT)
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
        self.paint(4.7)  # fin de estrofa (línea vacía): sin letrero
        self.assertEqual(win.neon_rects, [])
        self.paint(30.0)  # instrumental final: título y artista en el letrero
        self.assertTrue(win.neon_rects)
        self.assertEqual([len(s) for s in win.kin["neon_st"]][:5], [5, 4, 3, 0, 2])  # tartamudeos de toda la canción
        on = sorted(t for line, s in zip(win.lines, win.kin["neon_st"]) for t, f in zip(line[1].times, s) if f)
        self.assertTrue(all(b - a >= 0.35 - 1e-9 for a, b in zip(on, on[1:])))  # también de una línea a otra
        win.drop_t = time.monotonic()  # drop: apagón y sobrebrillo
        self.paint(1.2)
        win.set_snapshot(dict(snap(1.0), ad=True))  # anuncio
        win.render(self.pm)
        win.set_lyrics(constellation.SEARCHING, [])  # buscando: el mensaje, sin letrero
        self.paint(1.0)
        self.assertEqual(win.neon_rects, [])
        win.set_snapshot(snap(1.0))
        win.set_lyrics("Sin letra", [])  # sin letra: título y artista
        self.paint(1.0)
        self.assertTrue(win.neon_rects)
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


CARDS = [{"id": f"abcdefghi{i:02d}", "title": f"Canción {i}", "artist": "Artista", "dur": 180 + i, "thumb": ""}
         for i in range(8)]


def key(win, k, mods=Qt.NoModifier):
    win.keyPressEvent(QKeyEvent(QEvent.KeyPress, k, mods))


class TestDockYHoja(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make(self, setting="high"):
        win = constellation.LyricsWindow(Settings(help_shown=True), Frames(), quality.Governor(setting))
        win.resize(1280, 720)
        win.set_lyrics("", MODEL)
        win.set_snapshot(snap(1.0))
        win.show()
        self.pm = QPixmap(1280, 720)
        return win

    def settle(self, win, n=40):
        """Avanza el reloj de las animaciones sin esperar de verdad."""
        for _ in range(n):
            win.render(self.pm)
            win.sheet.last = None if win.sheet.last is None else win.sheet.last - 0.033
            win.dock.last_draw = None if win.dock.last_draw is None else win.dock.last_draw - 0.033

    def test_dock_se_abre_con_intencion_y_se_pinta(self):
        win = self.make()
        self.assertFalse(win.dock.visible)
        win.dock.anims.snap("show", 1.0)
        win.dock.opened, win.dock.last_in = True, time.monotonic()
        win.render(self.pm)
        self.assertTrue(win.dock.visible)
        win.ctl = {"like": "LIKE", "shuffle": True, "repeat": "ALL"}
        win.set_playback("ytm", 40)
        win.render(self.pm)

    def test_hoja_buscar_y_menu_en_alta_y_ligera(self):
        for setting in ("high", "light"):
            win = self.make(setting)
            win.menu_tree = lambda: [{"id": "0", "label": "Brillo en los bordes", "kind": "check", "on": True},
                                     {"label": "Calidad", "items": [{"id": "1.0", "label": "Alta", "kind": "radio", "on": True}]}]
            key(win, Qt.Key_F, Qt.ControlModifier)  # Ctrl+F abre Buscar
            self.assertTrue(win.sheet.open)
            self.assertEqual(win.sheet.tab, 0)
            seen = []
            win.search_query.connect(lambda t, tok: seen.append((t, tok)))
            win.search.set_results(win.search.token, CARDS)
            self.settle(win)
            self.assertTrue(win.sheet.frozen() or setting == "light")
            win.sheet.show(1, win.size(), win.quality.light)  # Menú
            self.settle(win)
            key(win, Qt.Key_Escape)
            self.settle(win)
            self.assertFalse(win.sheet.visible)
            self.assertIsNone(win.sheet.blur)  # soltó la instantánea
            key(win, Qt.Key_Comma)  # "," abre el Menú
            self.assertEqual(win.sheet.tab, 1)

    def test_enter_reproduce_y_cierra(self):
        win = self.make()
        win.open_sheet(0)
        played = []
        win.search_play.connect(played.append)
        win._search_play(CARDS[0])
        self.assertEqual(played, [CARDS[0]])
        self.assertFalse(win.sheet.open)

    def test_hoja_es_modal_con_teclas(self):
        win = self.make()
        win.open_sheet(1)
        sent = []
        win.control.connect(sent.append)
        key(win, Qt.Key_Space)  # con la hoja abierta no es atajo de la letra
        self.assertEqual(sent, [])
        key(win, Qt.Key_Escape)
        key(win, Qt.Key_Space)
        self.assertEqual(sent, ["play"])

    def test_ocultar_cierra_todo(self):
        win = self.make()
        win.open_sheet(0)
        win.dock.opened = True
        win.hide()
        self.assertFalse(win.sheet.visible)
        self.assertFalse(win.dock.near)

    def test_presupuesto_dock_y_hoja(self):
        win = self.make()
        win.dock.anims.snap("show", 1.0)
        win.dock.opened, win.dock.last_in = True, time.monotonic() + 1e6
        for _ in range(3):
            win.render(self.pm)
        n, t0 = 40, time.perf_counter()
        for i in range(n):
            win.set_snapshot(snap(0.5 + 3.5 * i / n))
            win.render(self.pm)
        ms = (time.perf_counter() - t0) / n * 1000
        print(f"dock abierto: {ms:.2f} ms/fotograma")
        self.assertLess(ms, 4 * FACTOR_CI)
        win.dock.reset()
        win.open_sheet(0)
        win.search.set_results(win.search.token, CARDS)
        self.settle(win)
        n, t0 = 40, time.perf_counter()
        for _ in range(n):
            win.render(self.pm)
        ms = (time.perf_counter() - t0) / n * 1000
        print(f"hoja abierta: {ms:.2f} ms/fotograma")
        self.assertLess(ms, 6 * FACTOR_CI)

    def test_arbol_del_menu_para_la_hoja(self):
        from brillomusical.main import Controller  # aquí: importar main arrastra Qt en toda la colección

        class D:  # solo el método, sin construir el Controller
            _menu_tree = Controller._menu_tree

        menu = QMenu()
        show = menu.addAction("Mostrar letra")
        show.setData("hide")
        salir = menu.addAction("Salir")
        salir.setData("local")
        sub = menu.addMenu("Calidad")
        sub.addAction("Alta").setCheckable(True)
        tree = D()._menu_tree(menu)  # móvil: sin lo local
        self.assertEqual([n["label"] for n in tree], ["Mostrar letra", "Calidad"])
        tree = D()._menu_tree(menu, local=True)  # hoja: con lo local, sin "Mostrar letra"
        self.assertEqual([n["label"] for n in tree], ["Salir", "Calidad"])
        self.assertEqual(tree[0]["id"], "1")  # ids por índice incluyendo lo omitido
        self.assertEqual(tree[1]["items"][0]["id"], "2.0")


if __name__ == "__main__":
    unittest.main()

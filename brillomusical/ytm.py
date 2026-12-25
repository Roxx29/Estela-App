"""YouTube Music integrado: YouTube Music dentro de la app, en su propia ventana (QtWebEngine).

Se carga solo al abrirla (quien usa el navegador no paga su memoria). Cada 0,5 s se lee la página
por JavaScript (lo que suena, la posición y la cola) y se emite una "foto" con el mismo formato que
media.MediaWatcher. Cerrar la ventana la oculta: la música sigue sonando.
"""
import glob
import hashlib
import json
import logging
import os
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request

import shiboken6
from email.utils import parsedate_to_datetime
from PySide6.QtCore import QDateTime, QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkCookie
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import color, login, lyrics, ytsearch

URL = "https://music.youtube.com/"
UA = "Estela/1.0"  # solo para descargar portadas y miniaturas
POLL_MS = 500
GONE_AFTER = 5.0
PL_TRIES = 60  # lecturas (30 s) sin respuesta antes de dejar de decir «Cargando…»
OUT_READS = 6  # lecturas seguidas «sin sesión» (3 s) para creérselo: al cambiar de página parpadea
FRESH = 1.0  # tras cambiar de canción, la duración del <video> aún puede ser la anterior
# selectores de YouTube Music (cambian sin aviso: si algo deja de ir, es aquí)
LYRICS_JS = r"""// Letra de la pestaña "Letra" de YouTube Music (con licencia de Google), una vez por canción. Si la pestaña
// no está abierta y se puede (ventana propia o pestaña en segundo plano), la abre, la lee y vuelve a "A continuación".
function estelaLyrics(key, canClick) {
  const old = window.__estelaLyr;
  let s = old;
  if (!old || old.key !== key) {
    // si cambió la canción a mitad de una lectura, se hereda el clic para volver luego a la pestaña del usuario
    const back = old && !old.done && old.clicked ? old.back : -1;
    s = window.__estelaLyr = {key, text: "", wait: 0, seen: 0, clicked: back >= 0, back, done: false,
                              prev: old ? old.text || old.prev : ""};
  }
  if (s.done || !key) return s.text;
  const tabs = [...document.querySelectorAll("ytmusic-player-page tp-yt-paper-tab")];
  const tab = tabs[1];
  const finish = () => { s.done = true; if (s.clicked && tabs[s.back]) tabs[s.back].click(); };
  if (!tab || tab.hasAttribute("disabled") || tab.getAttribute("aria-disabled") === "true") {
    if (++s.wait > 8) finish();  // canción sin letra en YouTube Music
    return "";
  }
  if (tab.getAttribute("aria-selected") !== "true" && !tab.classList.contains("iron-selected")) {
    if (canClick && !s.clicked) {
      s.back = Math.max(0, tabs.findIndex((t) => t.getAttribute("aria-selected") === "true"));
      s.clicked = true;
      tab.click();
    }
    return "";
  }
  if (++s.seen < 3) return "";
  const d = document.querySelector("ytmusic-player-page ytmusic-description-shelf-renderer .description");
  const t = d ? d.textContent.trim().slice(0, 20000) : "";
  if (t && t === s.prev && s.seen <= 10) return "";  // aún es la letra de la canción anterior
  s.text = t === s.prev ? "" : t;
  if (s.text || s.seen > 10) finish();
  return s.text;
}
"""
READ_JS = LYRICS_JS + r"""(() => {
  const m = navigator.mediaSession && navigator.mediaSession.metadata, v = document.querySelector('video');
  const txt = (q, s) => ((q.querySelector(s) || {}).textContent || '').trim();
  const queue = [...document.querySelectorAll('ytmusic-player-queue-item')].map(q => ({
    title: txt(q, '.song-title'), artist: txt(q, '.byline'),
    thumb: (q.querySelector('.thumbnail img') || {}).src || '',
    selected: q.hasAttribute('selected') || ['playing', 'paused'].includes(q.getAttribute('play-button-state'))}));
  return JSON.stringify({title: m ? m.title : '', artist: m ? m.artist : '', album: m ? m.album : '',
    art: m && m.artwork && m.artwork.length ? m.artwork[m.artwork.length - 1].src : '',
    pos: v ? v.currentTime : 0, duration: v && isFinite(v.duration) ? v.duration : 0,
    paused: v ? v.paused : true, rate: v ? v.playbackRate : 1,
    ad: !!document.querySelector('#movie_player.ad-showing'), queue,
    logged: window.ytcfg && ytcfg.get && ytcfg.get('LOGGED_IN') !== undefined ? !!ytcfg.get('LOGGED_IN') : null,  // null: aún cargando
    volume: (p => p && p.getVolume ? p.getVolume() : null)(document.getElementById('movie_player')),
    ctl: (() => {  // estado de me gusta / aleatorio / repetir del player bar (selectores con fallbacks; null = no se encontró)
      const bar = document.querySelector('ytmusic-player-bar');
      if (!bar) return null;
      const lk = bar.querySelector('ytmusic-like-button-renderer'), sh = bar.querySelector('.shuffle');
      // verificado en vivo (2026-12): bar[repeat-mode]=NONE|ALL|ONE, like-status, .shuffle y .repeat existen; el estado de .shuffle no se pudo ver sin cola
      const on = (b) => b.getAttribute('aria-pressed') === 'true' || b.classList.contains('active') || b.hasAttribute('active');
      return {like: lk ? lk.getAttribute('like-status') : null, shuffle: sh ? on(sh) : null,
              repeat: bar.getAttribute('repeat-mode') || (bar.querySelector('.repeat') ? 'NONE' : null)};
    })(),
    lyrics: m ? estelaLyrics(m.title + '|' + m.artist, document.hidden || !document.hasFocus()) : ''});
})()"""
# Playlists de la biblioteca: InnerTube desde la propia página (misma sesión, sin navegar). runJavaScript no espera
# promesas: la primera llamada lanza la petición y las siguientes devuelven el texto cuando ya llegó ("" mientras tanto).
PLAYLISTS_JS = r"""(() => {
  const s = window.__estelaPl = window.__estelaPl || {text: '', t: 0};
  if (s.text) return s.text;
  const c = window.ytcfg && ytcfg.get ? ytcfg : null, sid = (document.cookie.match(/(?:^|; )SAPISID=([^;]+)/) || [])[1];
  if (!c || !c.get('LOGGED_IN') || !sid || Date.now() - s.t < 15000) return '';
  s.t = Date.now();
  (async () => {
    const ts = Math.floor(Date.now() / 1000), o = location.origin;
    const h = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(`${ts} ${sid} ${o}`));
    const hex = [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join('');
    const r = await fetch('/youtubei/v1/browse?prettyPrint=false&key=' + c.get('INNERTUBE_API_KEY'), {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json', 'Authorization': `SAPISIDHASH ${ts}_${hex}`, 'X-Origin': o,
                'X-Goog-AuthUser': '0'},
      body: JSON.stringify({context: c.get('INNERTUBE_CONTEXT'), browseId: 'FEmusic_liked_playlists'})});
    s.text = r.ok ? await r.text() : '';
  })().catch(() => {});
  return '';
})()"""
COMMANDS = {
    "play": "(v => v && (v.paused ? v.play() : v.pause()))(document.querySelector('video'))",
    # órdenes de Escuchar juntos (el invitado sigue al anfitrión)
    "resume": "(v => v && v.paused && v.play())(document.querySelector('video'))",
    "pause": "(v => v && !v.paused && v.pause())(document.querySelector('video'))",
    "rate": "(v => v && (v.playbackRate = {arg}))(document.querySelector('video'))",
    "next": "document.querySelector('ytmusic-player-bar .next-button').click()",
    "prev": "document.querySelector('ytmusic-player-bar .previous-button').click()",
    "seek": "document.querySelector('video').currentTime = {arg}",
    "queue": "(q => q && (q.querySelector('ytmusic-play-button-renderer') || q).click())"
             "(document.querySelectorAll('ytmusic-player-queue-item')[{arg}])",
    # botones del player bar (YouTube Music cambia estos selectores sin aviso; si no hay botón, no hace nada)
    "like": "(b => b && b.click())(document.querySelector('ytmusic-player-bar ytmusic-like-button-renderer #button-shape-like button,"
            " ytmusic-player-bar ytmusic-like-button-renderer .like'))",
    "shuffle": "(b => b && b.click())(document.querySelector('ytmusic-player-bar .shuffle'))",
    "repeat": "(b => b && b.click())(document.querySelector('ytmusic-player-bar .repeat'))",
    # el reproductor de YouTube Music (no el <video>): así su barra de volumen también se mueve
    "volume": "(p => p && p.setVolume && (p.setVolume({arg}), {arg} > 0 && p.unMute && p.unMute()))"
              "(document.getElementById('movie_player'))",
}

log = logging.getLogger(__name__)


def _volume(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100 else None


def _ctl(c):
    """{like, shuffle, repeat} del player bar o None (clave opcional: sin ella o con basura, None)."""
    if not isinstance(c, dict):
        return None
    like, rep = c.get("like"), c.get("repeat")
    return {"like": like if like in ("LIKE", "DISLIKE", "INDIFFERENT") else None,
            "shuffle": c["shuffle"] if isinstance(c.get("shuffle"), bool) else None,
            "repeat": rep if rep in ("NONE", "ALL", "ONE") else None}


def _runs(node):
    return "".join(r.get("text", "") for r in (node or {}).get("runs", []))


def parse_playlists(text):
    """Playlists de la respuesta de InnerTube (biblioteca): [{id, title, artist (detalle), thumb}]. [] si no entiende."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return []
    out, seen = [], set()

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            two, row = n.get("musicTwoRowItemRenderer"), n.get("musicResponsiveListItemRenderer")
            if two or row:
                add(two, row)
            else:
                for x in n.values():
                    walk(x)

    def add(two, row):
        it = two or row
        bid = ((it.get("navigationEndpoint") or {}).get("browseEndpoint") or {}).get("browseId", "")
        if not bid.startswith("VL") or bid in seen:  # el botón «Nueva playlist» no trae VL…
            return
        seen.add(bid)
        if two:
            title, sub = _runs(two.get("title")), _runs(two.get("subtitle"))
            thumbs = (((two.get("thumbnailRenderer") or {}).get("musicThumbnailRenderer") or {})
                      .get("thumbnail") or {}).get("thumbnails") or []
        else:
            cols = [((c.get("musicResponsiveListItemFlexColumnRenderer") or {}).get("text")) for c in
                    row.get("flexColumns", [])] + [None, None]
            title, sub = _runs(cols[0]), _runs(cols[1])
            thumbs = (((row.get("thumbnail") or {}).get("musicThumbnailRenderer") or {})
                      .get("thumbnail") or {}).get("thumbnails") or []
        if title:
            out.append({"id": bid[2:], "title": title, "artist": sub,
                        "thumb": thumbs[-1].get("url", "") if thumbs else ""})

    walk(data)
    return out


def qt_cookie(c):
    """Cookie de login.cookies_to_dicts -> QNetworkCookie (con HttpOnly y caducidad)."""
    k = QNetworkCookie(c["name"].encode(), c["value"].encode())
    k.setDomain(c["domain"])
    k.setPath(c["path"])
    k.setSecure(c["secure"])
    k.setHttpOnly(c["httponly"])
    if c.get("expires"):
        try:
            when = int(parsedate_to_datetime(c["expires"]).timestamp())
            if when > time.time():  # pywebview pone una fecha de 1969/0001 a las cookies de sesión
                k.setExpirationDate(QDateTime.fromSecsSinceEpoch(when))
        except (TypeError, ValueError, OverflowError):
            pass  # sin caducidad: cookie de sesión
    return k


def parse(raw, prev, now):
    """Foto con el formato de media.MediaWatcher a partir de lo leído en la página; None si no suena nada.

    prev: (clave, hora del cambio) de la lectura anterior. Devuelve (foto, prev nuevo).
    """
    if not raw or not raw.get("title"):
        return None, prev
    key = (raw["title"], raw.get("artist", ""), raw.get("album", ""))
    if not prev or prev[0] != key:
        prev = (key, now)
    duration = float(raw.get("duration") or 0)
    pos = float(raw.get("pos") or 0)
    if now - prev[1] < FRESH and pos > 2:
        duration = 0.0  # el <video> aún trae la duración de la anterior: LRCLIB elegiría otra versión
    ad = bool(raw.get("ad")) or lyrics.is_ad(raw["title"], key[1], key[2], duration)
    return {"title": raw["title"], "artist": key[1], "album": key[2], "duration": duration, "ad": ad,
            "playing": not raw.get("paused", True), "pos": pos, "stamp": time.time(), "stamp_ok": True,
            "rate": float(raw.get("rate") or 1.0), "ctl": _ctl(raw.get("ctl")), "color": None, "palette": [], "backdrop": None, "cover": None,
            "art_id": None, "art_url": raw.get("art") or "", "volume": _volume(raw.get("volume"))}, prev


def choose(ext, ytm, active="ext"):
    """Qué fuente manda: la que suena (la integrada si suenan las dos); si ninguna, sigue la que mandaba."""
    if ytm is None or ext is None:
        return ("ext", ext) if ytm is None else ("ytm", ytm)
    if ytm["playing"] or ext["playing"]:
        return ("ytm", ytm) if ytm["playing"] else ("ext", ext)
    return (active, ytm if active == "ytm" else ext)  # entre canciones no salta de una a otra


class Window(QWidget):
    def __init__(self, view, on_login):
        super().__init__()
        self.setWindowTitle("Estela · YouTube Music")
        self.resize(1100, 760)
        self.tip = QLabel()
        self.tip.setWordWrap(True)
        self.tip.setStyleSheet("padding: 6px 10px; background: #1b1b22; color: #ddd;")
        self.button = QPushButton()
        self.button.clicked.connect(on_login)
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 8, 0)
        bar.addWidget(self.tip, 1)
        bar.addWidget(self.button)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addLayout(bar)
        lay.addWidget(view)
        self.quitting = False
        self.set_logged(False)

    def set_logged(self, logged):
        self.tip.setText(("Sesión iniciada: tus listas y tu cola están en el panel derecho de la letra. "
                          if logged else "Inicia sesión con Google para usar tu Premium y tus listas. ")
                         + "Si cierras esta ventana, la música sigue sonando.")
        self.button.setText("Cerrar sesión" if logged else "Iniciar sesión con Google")

    def closeEvent(self, e):
        if not self.quitting:  # cerrar = ocultar: la música sigue
            e.ignore()
            self.hide()


class Ytm(QObject):
    snapshot = Signal(object)
    queue = Signal(object)
    lyrics = Signal(str, str, str)  # (título, artista, letra de la pestaña Letra)
    logged = Signal(bool)  # la página tiene (o ya no) una cuenta de Google
    playlists = Signal(object)  # [{id, title, artist, thumb}] de la biblioteca
    login_failed = Signal()  # no se pudo abrir la ventana de inicio de sesión
    _cookies = Signal(object)  # del hilo del inicio de sesión al hilo de Qt

    def __init__(self, data_dir):
        super().__init__()
        self.dir = os.path.join(data_dir, "web")
        self.win = self.page = None
        self.prev = None
        self.last_seen, self.gone = 0.0, False
        self.arts = {}  # url de portada -> (paleta y aspecto, fondo, carátula, art_id), calculado en un hilo
        self.last_queue = None
        self.last_lyrics = None
        self.is_logged, self.pl_ready, self.logging_in = False, False, False
        self.outs, self.pl_tries, self.pl_seen = 0, 0, False
        self.pending_id, self.loading, self.last_play = None, False, (None, 0.0)
        self._cookies.connect(self._inject)
        for old in glob.glob(os.path.join(self.dir, "tmp*.json")):  # restos de un inicio de sesión interrumpido
            try:
                os.remove(old)
            except OSError:
                pass
        self.timer = QTimer(self, interval=POLL_MS, timeout=self._poll)

    def show(self):
        if self.win is None:
            self._create()
        self.win.showNormal()
        self.win.raise_()
        self.win.activateWindow()

    def _create(self):
        # importado aquí: el modo navegador no carga Chromium
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
        from PySide6.QtWebEngineWidgets import QWebEngineView
        profile = QWebEngineProfile("BrilloMusical", self)  # con nombre: cookies y sesión en disco
        profile.setPersistentStoragePath(os.path.join(self.dir, "storage"))
        profile.setCachePath(os.path.join(self.dir, "cache"))
        profile.setPersistentCookiesPolicy(QWebEngineProfile.ForcePersistentCookies)
        profile.settings().setAttribute(QWebEngineSettings.PlaybackRequiresUserGesture, False)
        view = QWebEngineView()
        self.page = QWebEnginePage(profile, view)
        view.setPage(self.page)
        view.load(QUrl(URL))
        self.loading = True
        self.page.loadFinished.connect(self._loaded)
        self.store = profile.cookieStore()
        self.win = Window(view, self.toggle_login)
        self.timer.start()

    def quit(self):
        if self.win is not None:
            self.timer.stop()
            self.win.quitting = True
            self.win.close()
            shiboken6.delete(self.page)  # la página antes que su perfil (si no, Chromium avisa al salir)
            self.page = None

    def command(self, name, arg=None):
        if self.page is not None and name in COMMANDS:
            self.page.runJavaScript(COMMANDS[name].replace("{arg}", repr(arg)), 0)

    def toggle_login(self):
        self.logout() if self.is_logged else self.login()

    def login(self):
        """Ventana de Google en un proceso aparte; al volver con las cookies, se meten en el perfil de Estela."""
        if self.logging_in:
            return
        if self.win is None:
            self._create()
        self.logging_in = True
        fd, out = tempfile.mkstemp(suffix=".json", dir=self.dir if os.path.isdir(self.dir) else None)
        os.close(fd)

        def work():
            try:
                # proceso nuevo e independiente del .exe (sin el entorno de PyInstaller del padre)
                code = subprocess.run(login.command(out), env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}).returncode
                with open(out, encoding="utf-8") as fh:
                    text = fh.read()
                if code != 0:
                    log.warning("Inicio de sesión: la ventana de Google falló (código %s)\n%s", code, text)
                    text = None
                self._cookies.emit(json.loads(text) if text else ([] if code == 0 else None))
            except Exception as e:
                log.warning("Inicio de sesión: %s", e)
                self._cookies.emit(None)
            finally:
                try:
                    os.remove(out)  # las cookies no se dejan en disco fuera del perfil
                except OSError:
                    pass

        threading.Thread(target=work, daemon=True).start()

    def _inject(self, cookies):
        self.logging_in = False
        if cookies is None:
            self.login_failed.emit()
            return
        log.info("Inicio de sesión: %d cookies (SAPISID: %s)", len(cookies), any(c["name"] == "SAPISID" for c in cookies))
        if not cookies:
            return
        self.store.deleteAllCookies()  # restos de antes no se mezclan con la sesión nueva
        for c in cookies:
            self.store.setCookie(qt_cookie(c), QUrl("https://" + (c["domain"].lstrip(".") or "music.youtube.com")))
        # setCookie es asíncrono: recargar al momento llega sin sesión. ponytail: espera fija, como la prueba que funcionó
        QTimer.singleShot(1500, lambda: (self.page.load(QUrl(URL)), self.show()))

    def logout(self):
        if self.win is not None:
            self.store.deleteAllCookies()
            self.page.load(QUrl(URL))
        self.pl_ready = False
        if self.is_logged:
            self._set_logged(False)  # lo pidió el usuario: sin esperar

    def refresh_playlists(self):
        if self.page is not None and self.is_logged:
            self.pl_ready = False
            self.page.runJavaScript("window.__estelaPl = null", 0)

    def play_playlist(self, pid):
        if self.page is not None and pid:
            self.page.load(QUrl(URL + "watch?" + urllib.parse.urlencode({"list": pid})))

    def _loaded(self, ok):
        """Terminó la carga inicial: si había una canción esperando, se navega a ella."""
        self.loading = False
        self.page.loadFinished.disconnect(self._loaded)
        if self.pending_id:
            vid, self.pending_id = self.pending_id, None
            self.page.load(QUrl(URL + "watch?" + urllib.parse.urlencode({"v": vid})))

    def play_video(self, vid):
        """Reproduce un videoId en la página integrada SIN mostrar su ventana (la crea oculta si no existe)."""
        now = time.time()
        if not ytsearch.valid_id(vid) or (vid == self.last_play[0] and now - self.last_play[1] < 3):  # mismo id dos veces seguidas
            return
        self.last_play = (vid, now)
        if self.win is None:
            self._create()
        if self.loading:
            self.pending_id = vid  # se navega en cuanto acabe la carga inicial
        else:
            self.page.load(QUrl(URL + "watch?" + urllib.parse.urlencode({"v": vid})))

    def search(self, title, artist):
        """Busca una canción dentro de la ventana integrada (sin abrir el navegador)."""
        self.show()
        self.page.load(QUrl(URL + "search?" + urllib.parse.urlencode({"q": f"{title} {artist}".strip()})))

    def _poll(self):
        self.page.runJavaScript(READ_JS, 0, self._on_read)

    def _on_playlists(self, text):
        if not self.is_logged:
            return
        if text:
            self.pl_ready, self.pl_seen = True, True
            self.playlists.emit(parse_playlists(text))
            return
        self.pl_tries += 1
        if self.pl_tries == PL_TRIES and not self.pl_seen:  # se sigue reintentando; si llegan, aparecen
            log.warning("YouTube Music integrado: las playlists no llegan")
            self.playlists.emit([])

    def _on_read(self, text):
        try:
            raw = json.loads(text) if text else None
        except ValueError:
            raw = None
        now = time.time()
        logged = (raw or {}).get("logged")  # None: la página se está cargando y no dice nada
        if logged is not None:
            self.outs = 0 if logged else self.outs + 1
            if logged != self.is_logged and (logged or self.outs >= OUT_READS):
                self._set_logged(logged)
        if logged and not self.pl_ready:
            self.page.runJavaScript(PLAYLISTS_JS, 0, self._on_playlists)
        snap, self.prev = parse(raw, self.prev, now)
        if snap:
            self.last_seen, self.gone = now, False
            self._art(snap)
            self.snapshot.emit(snap)
        elif now - self.last_seen > GONE_AFTER and not self.gone:
            self.gone = True  # una vez: sin sesión, cargando o sin música (manda el navegador, si suena)
            self.snapshot.emit(None)
        text = (raw or {}).get("lyrics")
        if snap and isinstance(text, str) and text and text != self.last_lyrics:
            self.last_lyrics = text
            self.lyrics.emit(snap["title"], snap["artist"], text)
        queue = (raw or {}).get("queue") or []
        # con la página recargando (al poner una playlist) se conserva la cola que había
        if (queue or snap or self.gone) and queue != self.last_queue:
            self.last_queue = queue
            self.queue.emit(queue)

    def _set_logged(self, logged):
        self.is_logged, self.pl_ready = logged, False
        self.pl_tries, self.pl_seen = 0, False
        log.info("YouTube Music integrado: %s", "con sesión" if logged else "sin sesión")
        self.win.set_logged(logged)
        self.logged.emit(logged)
        if not logged:
            self.playlists.emit(None)

    def _art(self, snap):
        """Colores, fondo y carátula de la portada (descargada una vez por URL, fuera del hilo de Qt)."""
        url = snap.pop("art_url")
        done = self.arts.get(url)
        if done is None and url.startswith("https://"):
            self.arts[url] = False  # en camino

            def work():
                try:
                    data = fetch(url)
                    self.arts[url] = (color.from_bytes(data), color.backdrop(data), color.cover(data),
                                      hashlib.sha1(data).hexdigest())
                except Exception as e:  # sin red o imagen rara: sin portada
                    log.info("Portada de YouTube Music no disponible: %s", e)
                    self.arts[url] = ()  # fallo: no se reintenta cada 0,5 s
                if len(self.arts) > 50:
                    self.arts.clear()

            threading.Thread(target=work, daemon=True).start()
        if done:
            (pal, _), backdrop, cover, art_id = done
            snap.update(color=pal[0] if pal else None, palette=pal, backdrop=backdrop, cover=cover, art_id=art_id)


def fetch(url, limit=5_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=6) as r:
        return r.read(limit)


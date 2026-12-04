"""Inicio de sesión de Google para YouTube Music integrado.

Google bloquea el inicio de sesión dentro de QtWebEngine. Aquí la cuenta se inicia en una ventana de WebView2
(el motor de Edge, ya en Windows) en un proceso aparte (`Estela.exe --login archivo`, para no mezclar su bucle
con el de Qt). Al aparecer la cookie SAPISID se guardan las cookies en `archivo`; Estela las pasa a su perfil.
Sin Qt: este módulo lo importa también el proceso hijo.
"""
import json
import os
import sys

START = "https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fmusic.youtube.com%2F"
DONE = "https://music.youtube.com"
# sin sesiones atadas al dispositivo, que no se pueden copiar a otro navegador
BROWSER_ARGS = "--disable-features=DeviceBoundSessions,EnableBoundSessionCredentials"


def cookies_to_dicts(cookies):
    """Lista de http.cookies.SimpleCookie (pywebview) -> [{name, value, domain, path, secure, httponly, expires}]."""
    return [{"name": m.key, "value": m.value, "domain": m["domain"], "path": m["path"] or "/",
             "secure": bool(m["secure"]), "httponly": bool(m["httponly"]), "expires": m["expires"]}
            for c in cookies for m in c.values()]


def command(out):
    """Orden para lanzar el proceso hijo (el propio .exe, o run.py si se ejecuta desde el código)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--login", out]
    return [sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run.py"),
            "--login", out]


def unblock(root):
    """Quita la marca «descargado de internet» (Zone.Identifier) a las DLL de .NET bajo `root`.
    Con ella, .NET Framework no carga Python.Runtime.dll y la ventana de Google no se abre (zip descomprimido)."""
    for sub in ("pythonnet", "webview"):
        for folder, _, files in os.walk(os.path.join(root, sub)):
            for f in files:
                if f.lower().endswith(".dll"):
                    try:
                        os.remove(os.path.join(folder, f) + ":Zone.Identifier")
                    except OSError:
                        pass  # sin marca, o en un disco sin flujos alternativos


def run(out):
    """Proceso hijo: 0 si acabó (con o sin sesión; sin sesión `out` queda vacío), 1 si no pudo abrir la ventana."""
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = BROWSER_ARGS
    if getattr(sys, "frozen", False):
        unblock(sys._MEIPASS)
    import traceback

    state = {"done": False, "err": None}
    try:
        import time

        import webview

        def watch(win):
            while not state["done"]:
                time.sleep(1)
                try:
                    if not (win.get_current_url() or "").startswith(DONE):
                        continue
                    cookies = cookies_to_dicts(win.get_cookies())
                except Exception:  # se reintenta; si la ventana se cierra con el error, se informa
                    state["err"] = traceback.format_exc()
                    with open(out, "w", encoding="utf-8") as fh:
                        fh.write(state["err"])
                    continue
                if any(c["name"] == "SAPISID" for c in cookies):
                    with open(out, "w", encoding="utf-8") as fh:
                        json.dump(cookies, fh)
                    state["done"] = True
                    win.destroy()

        # ESTELA_LOGIN_URL: solo para probar el .exe sin cuenta (lectura de cookies en music.youtube.com)
        win = webview.create_window("Estela · Iniciar sesión con Google", os.environ.get("ESTELA_LOGIN_URL", START),
                                    width=480, height=720)
        webview.start(watch, win, gui="edgechromium", private_mode=True)  # private_mode: nada queda en WebView2
        os._exit(1 if state["err"] and not state["done"] else 0)  # _exit: el hilo watch podría seguir vivo
    except Exception:  # el .exe no tiene consola: el error va en `out` para el registro de Estela
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(traceback.format_exc())
        return 1

"""Busca una canción en YouTube Music (InnerTube, cliente WEB_REMIX) para abrirla en el invitado."""
import json
import re
import urllib.request

URL = "https://music.youtube.com/youtubei/v1/search?prettyPrint=false"
CLIENT = {"clientName": "WEB_REMIX", "clientVersion": "1.20241023.01.00", "hl": "es"}
SONGS = "EgWKAQIIAWoKEAkQBRAKEAMQBA=="  # filtro "Canciones"
TIMEOUT = 8.0
MAX_BYTES = 3_000_000
TOLERANCE = 5.0
_DUR = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{2})$")
_VID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def valid_id(v):
    return isinstance(v, str) and bool(_VID.match(v))


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def _vid(item):
    for d in _walk(item):
        v = d.get("videoId")
        if isinstance(v, str) and _VID.match(v):
            return v
    return None


def _thumb(item):
    """URL https de la miniatura más grande del elemento (o "")."""
    for d in _walk(item.get("thumbnail")):
        th = d.get("thumbnails")
        if isinstance(th, list):
            urls = [t.get("url") for t in th if isinstance(t, dict) and isinstance(t.get("url"), str)]
            urls = [u for u in urls if u.startswith("https://")]
            if urls:
                return urls[-1]
    return ""


def cards(data):
    """[{"id","title","artist","dur" (s),"thumb" (url)}] en orden de la búsqueda."""
    out = []
    for d in _walk(data):
        item = d.get("musicResponsiveListItemRenderer")
        if not isinstance(item, dict):
            continue
        cols = []
        for c in item.get("flexColumns") or []:
            runs = (((c or {}).get("musicResponsiveListItemFlexColumnRenderer") or {}).get("text") or {}).get("runs")
            cols.append([r.get("text", "") for r in runs or [] if isinstance(r, dict)])
        vid = _vid(item)
        if not vid or not cols or not cols[0]:
            continue
        parts = [p.strip() for col in cols[1:] for p in "".join(col).split("•") if p.strip()]
        dur = 0.0
        for p in parts:
            m = _DUR.match(p)
            if m:
                dur = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        artist = next((p for p in parts if p.lower() not in ("canción", "song", "vídeo", "video")
                       and not _DUR.match(p)), "")
        out.append({"id": vid, "title": "".join(cols[0]), "artist": artist, "dur": float(dur), "thumb": _thumb(item)})
    return out


def parse(data):
    """[(videoId, título, artista, duración s)] en orden de la búsqueda."""
    return [(c["id"], c["title"], c["artist"], c["dur"]) for c in cards(data)]


def pick(results, duration, tol=TOLERANCE):
    """El primer resultado con la duración ±5 s (sin duración conocida, el primero)."""
    for r in results:
        if not duration or (r[3] and abs(r[3] - duration) <= tol):
            return r
    return None


def _request(query):
    """Respuesta JSON de la búsqueda de canciones. Fallo de red -> OSError."""
    body = json.dumps({"context": {"client": CLIENT}, "query": query.strip(), "params": SONGS}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json", "Origin": "https://music.youtube.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise OSError("Respuesta de YouTube Music demasiado grande")
    return json.loads(raw)


def search(title, artist):
    return parse(_request(f"{title} {artist}"))


def cards_for(query):
    """Tarjetas de la búsqueda libre del usuario. Fallo de red -> OSError."""
    return cards(_request(query))


def find(title, artist, duration):
    """(videoId, título, artista, duración) o None. Fallo de red → OSError."""
    return pick(search(title, artist), duration)

"""Spotify Web API: one-time OAuth login and daily 'recently played' fetch.
Only scope user-read-recently-played is requested. The result stays private (data/private/), it is only used
as input for a style summary; artist and track names are never published."""
import base64, collections, json, os, secrets as pysecrets, sys, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from . import config as C
from .util import jdump, jload, log

APP_FILE = os.environ.get("SPOTIFY_APP_FILE", str(C.SECRETS / "spotify-app.json"))
TOKEN_FILE = os.environ.get("SPOTIFY_TOKEN_FILE", str(C.SECRETS / "spotify-token.json"))

def _app():
    app = jload(APP_FILE, {}) or {}
    cid = C.SPOTIFY_CLIENT_ID or app.get("client_id"); sec = C.SPOTIFY_CLIENT_SECRET or app.get("client_secret")
    if not cid or not sec:
        sys.exit("Spotify client id/secret missing: set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET (see README).")
    return cid, sec, app.get("redirect_uri") or C.SPOTIFY_REDIRECT_URI

def _token_request(data, cid, sec):
    auth = base64.b64encode(f"{cid}:{sec}".encode()).decode()
    req = urllib.request.Request("https://accounts.spotify.com/api/token", urllib.parse.urlencode(data).encode(),
                                 {"Authorization": "Basic " + auth, "Content-Type": "application/x-www-form-urlencoded"})
    return json.load(urllib.request.urlopen(req, timeout=30))

def _save_token(tok):
    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    old = os.umask(0o077)
    try:
        jdump(tok, TOKEN_FILE, private=True)
    finally:
        os.umask(old)

def login(open_browser=True):
    """Authorization-code flow with a local callback server. Run once on the machine that has a browser."""
    cid, sec, redirect = _app()
    u = urllib.parse.urlparse(redirect)
    state = pysecrets.token_urlsafe(16); got = {}
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                got.update({k: v[0] for k, v in q.items()})
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(b"OK - you can close this tab.")
        def log_message(self, *a):
            pass
    bind = os.environ.get("SPOTIFY_CALLBACK_BIND", u.hostname or "127.0.0.1")
    srv = HTTPServer((bind, u.port or 80), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode(
        {"client_id": cid, "response_type": "code", "redirect_uri": redirect, "scope": "user-read-recently-played", "state": state})
    print("Open this address in your browser and accept:\n\n  " + url + "\n", flush=True)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    for _ in range(300):
        if got:
            break
        time.sleep(1)
    srv.shutdown()
    if "code" not in got:
        sys.exit("No authorization code received (error: %s)" % got.get("error", "timeout"))
    tok = _token_request({"grant_type": "authorization_code", "code": got["code"], "redirect_uri": redirect}, cid, sec)
    _save_token({"refresh_token": tok["refresh_token"], "scope": tok.get("scope"), "obtained": time.strftime("%Y-%m-%d %H:%M")})
    print("Saved refresh token to", TOKEN_FILE)

def _access_token():
    cid, sec, _ = _app()
    tok = jload(TOKEN_FILE)
    if not tok:
        sys.exit("No Spotify token yet: run `biisi spotify-login` once.")
    t = _token_request({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]}, cid, sec)
    if t.get("refresh_token") and t["refresh_token"] != tok["refresh_token"]:
        tok["refresh_token"] = t["refresh_token"]; tok["rotated"] = time.strftime("%Y-%m-%d %H:%M"); _save_token(tok)
    return t["access_token"]

def fetch():
    """Fetch the last 50 plays -> data/private/taste-YYYY-MM-DD.json (mode 600). Returns the dict."""
    H = {"Authorization": "Bearer " + _access_token()}
    def get(url):
        for i in range(4):
            try:
                return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30))
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(int(e.headers.get("Retry-After", "5")) + 1); continue
                if e.code in (403, 404):
                    return None
                if e.code >= 500 and i < 3:
                    time.sleep(5 * (i + 1)); continue
                raise
    rp = get("https://api.spotify.com/v1/me/player/recently-played?limit=50") or {"items": []}
    items = rp.get("items", [])
    artists = collections.Counter(); ids = {}; genres = collections.Counter(); years = []; durs = []; explicit = 0; tracks = []
    for it in items:
        tr = it["track"]; durs.append(tr.get("duration_ms", 0) / 1000); explicit += bool(tr.get("explicit"))
        y = (tr.get("album") or {}).get("release_date", "")[:4]
        if y.isdigit():
            years.append(int(y))
        for a in tr.get("artists", []):
            artists[a["name"]] += 1; ids[a["name"]] = a["id"]
        tracks.append({"track": tr["name"], "artists": [a["name"] for a in tr["artists"]], "played_at": it["played_at"]})
    for name, n in artists.most_common(15):   # genres are empty for many new apps; best effort
        a = get(f"https://api.spotify.com/v1/artists/{ids[name]}")
        for g in (a or {}).get("genres", []) or []:
            genres[g] += n
        time.sleep(0.3)
    ys = sorted(years)
    out = {"date": time.strftime("%Y-%m-%d"), "n_plays": len(items), "top_artists": artists.most_common(15),
           "genres": genres.most_common(20),
           "release_years": {"min": ys[0], "median": ys[len(ys) // 2], "max": ys[-1]} if ys else {},
           "avg_duration_s": round(sum(durs) / len(durs)) if durs else None,
           "explicit_share": round(explicit / len(items), 2) if items else 0, "tracks": tracks}
    (C.DATA / "private").mkdir(parents=True, exist_ok=True)
    jdump(out, C.DATA / "private" / f"taste-{out['date']}.json", private=True)
    log(f"spotify: {len(items)} plays, {len(artists)} artists")
    return out

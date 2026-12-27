"""python3 preview/svc.py port: the service as the code is NOW, own settings in a temporary folder, cached data only (LIVE=1: STRATZ too). Works on a copy of the cache and never writes a scene into the folder of Dota: two of these services wrote the same one."""
import os, sys, tempfile, time; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shutil, threading; import data, render, serve, themes
from http.server import ThreadingHTTPServer
T = tempfile.mkdtemp(); import atexit, signal; atexit.register(shutil.rmtree, T, True); signal.signal(signal.SIGTERM, lambda *a: sys.exit()); import json; json.dump({**json.load(open(themes.FILE)), **json.loads(os.environ.get("SET", "{}"))}, open(T + "/s.json", "w")); data.TTL = dict.fromkeys(data.TTL, 10 ** 10)
themes.FILE = T + "/s.json"; serve.LOG = T + "/log"; serve.AUTOEXEC = []; serve.GEM_POS = T + "/gem.json"; serve.BAR_POS = T + "/bar.json"
shutil.copy(data.HOME + "/cache.db", T + "/c.db"); st = data.Store(T + "/c.db"); st.art = render.get_items; st.log = serve.event
_event = serve.event
def event(kind, /, **kw):
    if kind == "error": print("ERROR", kw.get("path"), kw.get("tb", "")[-900:], file=sys.stderr, flush=True)      # the log goes away with the folder: a failure in a test has to be seen
    _event(kind, **kw)
serve.event = event
if os.environ.get("LIVE"): st.start_worker()          # really asks STRATZ (OpenDota is held off)
else: st._fetch = lambda kind, key, path, old: old
st.blocked = time.time() + 9e9
serve.Handler.app = serve.App(st, data.my_id()); _s = serve.Handler.app.sk; _s.path, _s.out = T + "/skins.json", T + "/dota/pak65_dir.vpk"; _s.st.update({"maps": [], "lowpoly": False})      # never the player's own sets and packages: a test rebuilt the map of a running Dota on 2026-12-27
serve.Handler.app.sk.home = lambda m: 0; serve.Handler.app.dress = lambda: None; threading.Thread(target=serve.Handler.app.prepare_loop, daemon=True).start(); ThreadingHTTPServer.request_queue_size = 128; ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), serve.Handler).serve_forever()

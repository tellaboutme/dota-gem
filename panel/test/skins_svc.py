"""The skins part of the service alone, with an empty state in a temporary folder: test/skins_svc.py <port>"""
import http.server, os, signal, sys, tempfile, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import skins
signal.signal(signal.SIGTERM, lambda *a: sys.exit()); T = tempfile.TemporaryDirectory(); sk = skins.Skins(T.name + "/s.json", out=T.name + "/dota/pak65_dir.vpk"); sk.c(); go = sk.go; sk.go = lambda w: (go(w), time.sleep(.3 if w else 0))[0]      # slow enough to be seen


class Q(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/tabs.png": u = u._replace(path="/sk/state.png")      # drawn by the whole service; any picture will do here
        try: b, code = skins.reply(sk, u.path, dict(urllib.parse.parse_qsl(u.query)), lambda: None), 200
        except (ValueError, OSError) as e: b, code = repr(e).encode(), 404; print(u.path, e, file=sys.stderr)
        self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


http.server.ThreadingHTTPServer.request_queue_size = 128; s = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Q); print("up", flush=True); s.serve_forever()

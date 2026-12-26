"""sync.py and bulk.py against a made-up Steam folder and answers. Run: python3 test/test_sync.py"""
import io, json, os, sys, tempfile
os.environ["HOME"] = os.environ["USERPROFILE"] = H = tempfile.mkdtemp(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sync
new = lambda n: json.dumps({"version": 3, "configs": [{"config_name": f"D2PT {n} · {i}", "categories": []} for i in range(3)]}).encode()
answer = [new(1)]
def ask(*a, **k):
    if isinstance(answer[0], Exception): raise answer[0]
    return io.BytesIO(answer[0])
sync.urllib.request.urlopen = ask; on = [False]; sync.dota_on = lambda: on[0]; sys.argv = ["x"]
assert sync.main() == 1                                   # no Steam at all
d = H + "/.local/share/Steam/userdata/123/570/remote/cfg"; os.makedirs(d); f = d + "/hero_grid_config.json"; names = lambda: [c["config_name"] for c in json.load(open(f))["configs"]]
on[0] = True; assert sync.main() == 2 and not os.path.exists(f); on[0] = False
assert sync.main() == 0 and len(names()) == 3             # an account without a grid file gets one
j = json.load(open(f)); j["configs"].append({"config_name": "Мои герои", "categories": []}); json.dump(j, open(f, "w"), ensure_ascii=False)
answer[0] = new(2); assert sync.main() == 0 and names() == ["D2PT 2 · 0", "D2PT 2 · 1", "D2PT 2 · 2", "Мои герои"]      # mine stay
json.dump({"version": 3, "configs": [{"config_name": "Мои герои", "categories": []}]}, open(f, "w")); assert sync.main() == 0 and len(names()) == 4      # the cloud brought an old file
t = os.stat(f).st_mtime_ns; assert sync.main() == 0 and os.stat(f).st_mtime_ns == t
answer[0] = OSError("offline"); assert sync.main() == 1 and len(names()) == 4
print("sync ok")

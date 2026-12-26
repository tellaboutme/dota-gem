#!/usr/bin/env python3
"""What must not go wrong on somebody else's computer: the signature, Steam's settings, the choice of packs. No network, no Dota."""
import hashlib, os, sys, tempfile
T = tempfile.mkdtemp(); os.environ.update(GEM_ROOT=T + "/root", GEM_STEAM=T + "/steam", GEM_QUIET="1"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gem

# RFC 8032, 7.1, tests 1 to 3
for key, text, sig in (("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "", "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
                       ("3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72", "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
                       ("fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82", "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")):
    b = bytes.fromhex(text); assert gem.signed(b, sig, key)
    assert not gem.signed(b + b"x", sig, key) and not gem.signed(b, sig[:-2] + "ff", key) and not gem.signed(b, "", key) and not gem.signed(b, sig, "00" * 32) and not gem.signed(b, "zz", key)
assert not gem.signed(b"x", "00" * 64), "a program without its key believes nobody"

apps = lambda inner: '"UserLocalConfigStore"\n{\n\t"friends"\n\t{\n\t\t"570"\t\t"{"\n\t}\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"Apps"\n\t\t\t\t{' + inner + '\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n'
game = lambda o: apps('\n\t\t\t\t\t"730"\n\t\t\t\t\t{\n\t\t\t\t\t\t"LaunchOptions"\t\t"-other"\n\t\t\t\t\t}\n\t\t\t\t\t"570"\n\t\t\t\t\t{\n\t\t\t\t\t\t"cloud"\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\t"LaunchOptions"\t\t"no"\n\t\t\t\t\t\t}' + o + '\n\t\t\t\t\t}')
p = T + "/steam/userdata/7/config/localconfig.vdf"; os.makedirs(os.path.dirname(p)); os.makedirs(T + "/steam/userdata/7/570"); get = lambda: open(p, newline="").read()
for o, want, back in ((r'"LaunchOptions"  "A=\"b c\" %command% -novid"', r"A=\"b c\" %command% -novid -language dutch -gamestateintegration", None), ('"launchoptions"\t\t""', "-language dutch -gamestateintegration", None),
                      ('"LaunchOptions" "-language english -console"', "-language dutch -console -gamestateintegration", None), ("", "-language dutch -gamestateintegration", ""), ('"LaunchOptions" "-language dutch -gamestateintegration"', "-language dutch -gamestateintegration", None)):
    t = game("\n\t" + o); open(p, "w", newline="").write(t); gem.state(steam=T + "/steam", tongue="dutch", borrowed=True, options={}); assert gem.options(True) and gem.vdf(get())[0] == want, (o, gem.vdf(get())[0])
    once = get(); assert gem.options(True) and get() == once, "a second time changes nothing"; assert '"-other"' in once and '"no"' in once
    gem.options(False); assert get() == t if back is None else gem.vdf(get())[0] == "", (o, get())
open(p, "w").write(apps("")); assert gem.options(True) and gem.vdf(get())[0] == "-language dutch -gamestateintegration", "Dota is not in the list yet"
open(p, "w").write('"something" { "else" "1" }'); assert not gem.options(True) and get() == '"something" { "else" "1" }', "a file that is not understood stays"
open(p, "w").write(game('\n"LaunchOptions" "-novid"')); gem.options(True); t = get().replace("-novid", "-high"); open(p, "w").write(t); gem.options(False); assert gem.vdf(get())[0] == "-high -gamestateintegration", "the player's own later change stays"

m = {"version": "1.10.0", "packs": [{"name": "dota", "os": o, "sha256": c * 64, "size": 1, "url": ""} for o, c in (("windows", "a"), ("macos", "b"), ("linux", "c"))] + [{"name": "code", "os": "", "sha256": "d" * 64, "size": 1, "url": ""}]}
for gem.OS, c in (("windows-x86_64", "a"), ("macos-arm64", "b"), ("linux-x86_64", "c")): assert gem.packs(m) == {"dota": os.path.join(gem.PACKS, "dota-" + c * 12), "code": os.path.join(gem.PACKS, "code-" + "d" * 12)}
assert gem.number("1.10.0") > gem.number("1.9.3")
for u in ("http://example.com/x", "file:///etc/passwd", "http://127.0.0.1.example.com/"):
    try: gem.fetch(u); assert False, u
    except ValueError: pass
g = T + "/steam/userdata/7/570/remote/cfg/hero_grid_config.json"; os.makedirs(os.path.dirname(g)); gem.save(g, {"version": 3, "configs": [{"config_name": "D2PT Mid"}, {"config_name": "Мои"}]}); gem.grids(T + "/steam"); assert gem.load(g)["configs"] == [{"config_name": "Мои"}]
# the computer was switched off in the middle of an update: the old program finds its own list again
old = {**m, "version": "1.0.0"}; gem.CODE = gem.packs(old)["code"]; gem.install = lambda: True; gem.swap_in(m, old); gem.save(gem.NEWS, {"state": "ready"}); gem.mend(); assert gem.load(gem.LIST)["version"] == "1.0.0" and gem.load(gem.NEWS)["state"] == "new" and not os.path.exists(gem.LIST + ".old")
print("gem ok")

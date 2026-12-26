"""Expands one set of colour rules into classes for every theme, so the picker and the shop follow the panel's settings.
Rules use {bg} {s1} {s2} {tx} {mu} {win} {loss} {ac} {on} {onfg}. The mods set OPT<theme>, OPA<accent>, OPC<corners> on their root.
The player's own theme and accent are not known when the mods are built: own_files() writes their rules as a layout beside the game's archives, and the mods load it (seen working 2026-12-26)."""
import functools, json, os, re, struct, zlib
import themes

PAL = ("bg", "tx", "mu", "s2", "ac", "winb", "lossb")                    # the colours scripts paint by hand
HERE = os.path.dirname(os.path.abspath(__file__)); RULES = os.path.join(HERE, "own_rules.json")
KINDS = {"menu": "dashboard", "shop": "hud/dota_hud_shop", "pick": "hud/dota_hud_pregame"}      # the layout each of our roots stands in: its styles stay under the own ones


def expand(rules, root, own=None):
    """rules: CSS text, one rule per line, each selector relative to `root` ('&' = the root itself). own: the settings with an own theme or accent, then only the rules for these come out."""
    out, light = [], [i for i in range(themes.OWN) if themes.lum(themes.palette({"theme": i, "accent": 0})["bg"]) > .18]
    for line in filter(None, (l.strip() for l in rules.splitlines())):
        sel, body = re.fullmatch(r"(.+?)\s*\{ (.+) \}", line).groups()
        parts = [x.strip() for x in sel.split(",")]
        full = lambda *cls: ", ".join(x.replace("&", f"{root}.{c}") if "&" in x else f"{root}.{c} {x}" for c in cls for x in parts)
        fill = lambda text, **s: re.sub(r"\{(\w+)\}", lambda m: "#%02x%02x%02x" % themes.palette({**(own or {}), **s})[m[1]], text)
        ac = "; ".join(d.strip() for d in body.split(";") if "{ac}" in d)
        if own:
            out.append(f"{full(f'OPT{themes.OWN}')} {{ {fill(body, theme=themes.OWN, accent=0)} }}")
            for i, j in [(themes.OWN, j) for j in range(1, themes.OWN_AC + 1)] + [(i, themes.OWN_AC) for i in range(themes.OWN)] if ac else ():
                out.append(f"{full(f'OPT{i}.OPA{j}')} {{ {fill(ac, theme=i, accent=j)}; }}")
            continue
        for i in range(themes.OWN): out.append(f"{full(f'OPT{i}')} {{ {fill(body, theme=i, accent=0)} }}")
        for j in range(1, themes.OWN_AC) if ac else ():      # on the light themes the same accent is darker, or it could not be read
            out.append(f"{full(f'OPA{j}')} {{ {fill(ac, theme=0, accent=j)}; }}\n{full(*(f'OPT{i}.OPA{j}' for i in light))} {{ {fill(ac, theme=light[0], accent=j)}; }}")
    return "\n".join(out) + "\n"


def bake():
    """The rules of all three mods in one file for the service: the sources of the mods do not travel with it."""
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read(); mods = {}
    for kind, root, path in (("menu", "#OPSkins", ("mod-src", "skins.rules")), ("shop", "#D2PTWrap", ("..", "shop", "src", "theme.rules")), ("pick", "#D2PTDraft", ("..", "draft", "mod-src", "theme.rules"))):
        mods[kind] = [root, rd(*path)]
    json.dump(mods, open(RULES, "w", encoding="utf-8"), indent=1)


@functools.lru_cache(1)
def bases(paks):
    """What own_files() starts from; opening the archives takes a second, so it is done once for a state of theirs. The last archive wins, as in the game."""
    import skins
    paks = [skins.Pak(p) for p, _ in paks]; rd = lambda n: next(p for p in reversed(paks) if n in p.index).read(n)
    return rd("panorama/layout/empty.vxml_c"), rd("panorama/styles/temp.vcss_c"), {k: rd(f"panorama/layout/{n}.vxml_c") for k, n in KINDS.items()}


def own_files(s):
    """layout/gem/<kind><n>.vxml_c + styles/gem/<kind><n>.vcss_c in the folder of our language. n = ownrev: Dota keeps what it has read under a name, so new colours need a new one."""
    import gems, refit, skins
    at = f"{skins.GAME}/dota_{skins.TONGUE}/panorama"; paks = [p for p in (f"{skins.GAME}/dota/pak01_dir.vpk", f"{skins.GAME}/dota_{skins.TONGUE}/pak66_dir.vpk") if os.path.exists(p)]
    empty, plain, layouts = bases(tuple((p, os.path.getmtime(p)) for p in paks))
    for d in ("layout/gem", "styles/gem"): os.makedirs(f"{at}/{d}", exist_ok=True)
    part = lambda b, kind: next(b[o:o + z] for _, k, o, z in refit.blocks(b) if k == kind)
    for kind, (root, rules) in json.load(open(RULES, encoding="utf-8")).items():
        name, text = f"{kind}{s['ownrev']}", expand(rules, root, s).encode()
        styles = [c["child"]["name"] for c in next(x for x in gems.Tree(part(layouts[kind], "LaCo")).tree["m_AST"]["m_pRoot"]["vecChildren"] if x["eType"] == "STYLES")["vecChildren"]]
        t = gems.Tree(part(empty, "LaCo")).tree; box = next(c for c in t["m_AST"]["m_pRoot"]["vecChildren"] if c["eType"] == "STYLES"); one = box.pop("child", None) or box["vecChildren"][0]
        box["vecChildren"] = [{**one, "child": {**one["child"], "name": n}} for n in (*map(str, styles), f"panorama/styles/gem/{name}.vcss")]
        put(f"{at}/styles/gem/{name}.vcss_c", gems.rebuild(plain, {"DATA": struct.pack("<IH", zlib.crc32(text), 0) + text}))
        put(f"{at}/layout/gem/{name}.vxml_c", gems.rebuild(empty, {"LaCo": gems.write(t, part(empty, "LaCo")[4:20])}))
        for d in ("layout", "styles"):                                   # the last few stay: a mod may still be on its way to them
            for f in sorted((f"{at}/{d}/gem/{f}" for f in os.listdir(f"{at}/{d}/gem") if f.startswith(kind)), key=os.path.getmtime)[:-4]: os.remove(f)


def put(path, data):
    with open(path + ".tmp", "wb") as f: f.write(data)
    os.replace(path + ".tmp", path)


# The same small function is added to both mods. The service being off just leaves the default look.
JS = """
var OPS = { last: -1, lang: 0 };      // v: theme * 100 + accent * 10 + corners * 2 + language, and 1000 * the number of the own colours when they are in use
function opStyleSet(p, v) {
  if (v < 0 || !p || !p.IsValid()) return;
  var c = function (n) { return ["OPT" + Math.floor(n / 100) % 10, "OPA" + Math.floor(n / 10) % 10, "OPC" + Math.floor(n % 10 / 2)]; };
  if (p.opStyle >= 0) c(p.opStyle).forEach(function (k) { p.RemoveClass(k); });
  c(v).forEach(function (k) { p.AddClass(k); }); p.opStyle = OPS.last = v; OPS.lang = v % 2;
}
function opDress(p, v, kind) {      // the own colours come as a layout for the root p, which empties it: true = build it again
  var n = Math.floor(v / 1000); if (v < 0 || !n || !p || !p.IsValid() || p.opOwn === n) return false;
  if (!p.BLoadLayout("file://{resources}/layout/gem/" + kind + n + ".xml", true, false)) { $.Msg("Gem: no own colours " + kind + n); return false; }
  p.opOwn = n; return true;
}
function opShade(q, box, cb) {      // one colour of the service as "#rrggbb"; "" when it does not answer
  opNum("shade.png?i=" + q + "&w=0", box, function (a) { opNum("shade.png?i=" + q + "&w=1", box, function (b) { cb(a < 0 || b < 0 ? "" : "#" + ("00000" + (a * 4096 + b).toString(16)).slice(-6)); }); });
}
function opNum(url, box, cb) {
  var img = $.CreatePanel("Image", box, ""), n = 0, was = "";
  img.hittest = false; img.style.opacity = "0.01"; img.style.width = "fit-children"; img.style.height = "fit-children";
  img.SetImage("http://127.0.0.1:27140/" + url + (url.indexOf("?") < 0 ? "?" : "&") + "r=" + Math.random());
  (function poll() {
    if (!img.IsValid()) return;
    var ui = img.actualuiscale_x || 1, w = Math.round(img.contentwidth / ui), h = Math.round(img.contentheight / ui);      // the game counts in units of its window: in a small one 803 was read as 303, another theme (2026-12-24)
    if (w > 0 && h > 0 && was === w + "x" + h) { img.DeleteAsync(0); return cb(w - 1 + 100 * (h - 1)); }      // a picture still loading can have a size of its own (seen: style=-83, and a button left in the colours of another theme): only the same size twice counts
    if (++n > 64) { img.DeleteAsync(0); return cb(-1); } if (w > 0 && h > 0) { was = w + "x" + h; return $.Schedule(0, poll); }
    $.Schedule(n < 30 ? 0.02 : 0.1, poll);      // an answer takes about 5 ms: do not wait a tenth of a second for it
  })();
}
"""

"""Skins: the catalogue of everything wearable, read from the installed Dota, and the package that shows the chosen looks in the game.
Nothing is downloaded. A look replaces the files of the default items, so only this computer sees it. python3 skins.py = refresh the catalogue."""
import array, bisect, collections, concurrent.futures, contextlib, copy, ctypes, functools, gc, glob, hashlib, io, json, math, multiprocessing, os, re, shutil, struct, subprocess, sys, tempfile, threading, time, zlib
import numpy as np
from PIL import Image, ImageFilter
import gems, lowpoly

GAME = os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta/game")
SHARE = os.path.expanduser("~/.local/share/d2-overplus"); CATALOG, STATE = SHARE + "/skins-catalog.json", SHARE + "/skins.json"
APP = os.path.expanduser("~/.local/share/minify/current/app")
WIN = os.name == "nt"; TONGUE = os.environ.get("GEM_LANG", "dutch")      # Dota reads game/dota_<language> before its own files
PAK = "pak65_dir.vpk"                            # Minify owns pak66 and the lower number wins when both hold a file
FORMAT = 36                                       # of the catalogue: raise it when its shape changes
RAR = ("common", "uncommon", "rare", "mythical", "legendary", "ancient", "immortal", "arcana", "seasonal")
SLOTS = ("weapon", "offhand_weapon", "head", "body_head", "shoulder", "arms", "gloves", "armor", "back", "neck", "belt", "legs", "tail", "mount", "misc", "costume",
         "disguise", "hero_base", "persona_selector", "summon", "shapeshift", "size1", "size2", "size3", "size4", "ability1", "ability2", "ability3", "ability4", "ability_ultimate", "taunt")
PART = "_persona_1"                              # the things of a persona have places of their own
OWN = (*SLOTS[16:], "summon" + PART, "taunt" + PART); SLOTS = (*SLOTS[:16], *(s + PART for s in SLOTS[:16]), *OWN)
TINY = {"shoulder": "size1", "belt": "size2", "neck": "size3", "back": "size4"}; TINY_OLD = ("head", "armor", "arms", "offhand_weapon")      # a thing of Tiny is a whole body for one of his sizes; the old separate parts are in the lists, but the game does not show them
# arcanas, creatures, forms, abilities: these have no default item, they change models and effects by name
WORLD = ("courier", "ward", "terrain", "cursor", "radiant_tower", "dire_tower", "radiant_creep", "dire_creep", "radiant_siege", "dire_siege", "ancient", "roshan", "tormentor",
         "versus", "loading", "music", "announcer", "megakill", "teleport", "blink", "shader")
PREFAB = {"cursor_pack": "cursor", "radianttowers": "radiant_tower", "diretowers": "dire_tower", "radiantcreeps": "radiant_creep", "direcreeps": "dire_creep", "radiantsiegecreeps": "radiant_siege", "diresiegecreeps": "dire_siege",
          "versus_screen": "versus", "loading_screen": "loading", "teleport_effect": "teleport", "blink_effect": "blink", "map_effect": "shader"}
GEMMED = ("courier", "teleport", "blink")      # world things that take a gem
SEEN = ("courier", "ward", *WORLD[4:13], "teleport", "blink")      # world things that the menu shows from the files of the game itself: live()
VOICE = {"announcer": "sounds/vo/announcer", "megakill": "sounds/vo/announcer_killing_spree", "music": "sounds/music/valve_dota_001"}
LOGO = "panorama/images/loadingscreens/default/dota_logo"; NOTHING = "panorama/images/control_icons/blank_background_png.vtex"
SCENE = re.compile("loading_?screen")      # a picture that is all scene, nothing to cut out
STYLES = ("panorama/styles/loading_screen_background_image.vcss_c", "panorama/styles/loading_screen_default.vcss_c"); SCREEN = "panorama/images/loadingscreens/hs_flying_arrow_loadingscreen/loadingscreen_tga.vtex"      # the picture Valve's loading screen is made with
BLANK = "blank.vpcf_c"
CODE = zlib.crc32(b"".join(open(f, "rb").read() for f in (__file__, gems.__file__, gems.refit.__file__, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fast.c")) if os.path.exists(f)))      # finished pieces are made again when the code that makes them changes
SHARED = re.compile(r"particles/(generic_|items\d*_fx/|msg_fx/|neutral_fx/|status_fx/status_effect_(illusion|frost|null)\.)")      # what every hero shows: Spectre's arcana must not change everybody's illusions, stuns, and items
STAGE = "maps/scenes/dota_ui_particle_scene_panel_empty"      # Valve's scene with nothing in it


# ---- Valve's packages
ASKED = {}      # {check sum and size of a file: the files it asks for}. Kept on the disk by for_all(): 11600 small reads took 12 s after a start of Dota (2026-12-25)


HUED = {}       # {check sum and size of a picture: has it colours that a gem may change}: most have none, and half of the time went into looking at them again
LIGHT = {}      # {a picture, its mask, how: gems.light()}, the last ones
THRONE = "particles/econ/items/wraith_king/arcana/wk_arcana_versus_throne.vpcf_c"      # an effect of Valve's that is a model, for gems.stand()
COLD = {}       # {check sum and size of a picture of a reflection: gems.cold()}
LISTS = {}      # {a large package: (its time and size, folders() of it)}


def folders(path, t):
    """Where the files of each folder begin in the list `t` of a large package: {ending: [check sum of the folder's name << 32 | place], sorted}. Found once for a package: to go through 400000 files takes a quarter of a second, and every click did it."""
    s = os.stat(path); key = s.st_mtime_ns, s.st_size
    if (e := LISTS.get(path, (0,)))[0] != key:
        if gems.refit.FAST: d = gems.refit.FAST.folders(t)
        else:
            d, i, end = {}, 0, t.index
            while (e := end(0, i)) > i:
                l = d.setdefault(t[i:e].decode("utf8", "replace"), array.array("Q")); i = e + 1
                while (e := end(0, i)) > i:
                    l.append(zlib.crc32(t[i:e]) << 32 | e + 1); i = e + 1
                    while (e := end(0, i)) > i: i = e + 19 + (t[e + 5] | t[e + 6] << 8)
                    i += 1
                i += 1
        e = LISTS[path] = key, {ext: array.array("Q", np.sort(np.frombuffer(l, "<u8")).tobytes()) for ext, l in d.items()}
    return e[1]


class List(collections.abc.Mapping):
    """The list of a large package as Pak.index: a folder is read when a file in it is asked for. at(folder, ending): only the files there."""
    def __init__(self, t, places, at=None): self.t, self.places, self.at, self.got, self.names = t, places, at, {}, {}

    def begin(self, folder, ext):
        n = folder[:-1].encode() or b" "; l = self.places.get(ext, ()); key = zlib.crc32(n) << 32; i = bisect.bisect_left(l, key)
        while i < len(l) and l[i] >> 32 == key >> 32:
            at = l[i] & 0xffffffff; i += 1
            if self.t[at - len(n) - 2:at] == b"\0" + n + b"\0": return at

    def files(self, folder, ext, i=None):
        """{path: (package, place, size, first bytes, check sum)} of one folder."""
        if (l := self.got.get((folder, ext))) is None:
            l, t = {}, self.t; i = i or (self.begin(folder, ext) if not self.at or self.at(folder, ext) else None)
            while i and (e := t.index(0, i)) > i: crc, small, arc, off, n, _ = ROW(t, e + 1); p = f"{folder}{t[i:e].decode('utf8', 'replace')}.{ext}"; i = e + 19 + small; l[p] = arc, off, n, t[i - small:i], crc
            self.got[folder, ext] = l
        return l

    def get(self, p, d=None): folder, slash, name = p.rpartition("/"); return self.files(folder + slash, name.rpartition(".")[2]).get(p, d)
    def __contains__(self, p): return self.get(p) is not None
    def __getitem__(self, p):
        if (e := self.get(p)) is None: raise KeyError(p)
        return e

    def under(self, starts, ext):
        """The files whose folder begins with one of `starts`."""
        if ext not in self.names: t = self.t; self.names[ext] = [("" if (n := t[t.rfind(b"\0", 0, (i := x & 0xffffffff) - 1) + 1:i - 1]) == b" " else n.decode("utf8", "replace") + "/", i) for x in sorted(self.places.get(ext, ()), key=lambda x: x & 0xffffffff)]      # in the order of the package
        return [p for f, i in self.names[ext] if f.startswith(starts) and (not self.at or self.at(f, ext)) for p in self.files(f, ext, i)]

    def __iter__(self): return (p for ext in self.places for p in self.under("", ext))
    def __len__(self): return sum(1 for _ in self)


ROW = struct.Struct("<IHHIIH").unpack_from


class Pak:
    """Reader of one VPK: index holds the paths, read(path) gives the bytes. keep: only these paths (a set, or a question that takes longer); at(folder, ending): only the files there. The list of the whole game takes 150 MB; lazy: read as it is asked for."""
    def __init__(self, path, keep=None, at=None, lazy=False):
        self.path, self.index = path, {}
        with open(path, "rb") as f:
            magic, ver, size = struct.unpack("<III", f.read(12)); assert magic == 0x55aa1234, path
            if ver == 2: f.read(16)
            self.base = f.tell() + size; t = f.read(size)
        if lazy: self.index = List(t, folders(path, t), at); return
        if keep is not None and not callable(keep) and size > 1 << 22:      # a few files of the whole game, in the order of its list
            l = List(t, folders(path, t)); there = {(d + s, n.rpartition(".")[2]) for d, s, n in (p.rpartition("/") for p in keep)}; keep = keep if isinstance(keep, (set, dict)) else set(keep)
            self.index.update((p, e) for _, f in sorted((l.begin(*f) or 0, f) for f in there) for p, e in l.files(*f).items() if p in keep); return
        if callable(keep): want = keep
        elif keep is not None: want = keep.__contains__; at = lambda folder, ext, there={(d + s, e) for d, s, n in (p.rpartition("/") for p in keep) for e in (n.rpartition(".")[2],)}: (folder, ext) in there
        else: want = None
        i, end, item, index = 0, t.index, ROW, self.index; word = lambda a, b: t[a:b].decode("utf8", "replace")
        while (e := end(0, i)) > i:
            ext = word(i, e); i = e + 1
            while (e := end(0, i)) > i:
                folder = word(i, e); i = e + 1; pre = "" if folder == " " else folder + "/"
                if at and not at(pre, ext):
                    while (e := end(0, i)) > i: i = e + 19 + (t[e + 5] | t[e + 6] << 8)
                else:
                    while (e := end(0, i)) > i:
                        crc, small, arc, off, n, _ = item(t, e + 1); p = f"{pre}{word(i, e)}.{ext}"; i = e + 19 + small
                        if not want or want(p): index[p] = (arc, off, n, t[i - small:i], crc)
                i += 1
            i += 1

    asked = None      # for_all(): what all of its files ask for
    def __contains__(self, p): return p in self.index

    def under(self, starts, ext):
        """The files with this ending whose folder begins with `starts`."""
        return self.index.under(starts, ext) if isinstance(self.index, List) else [p for p in self.index if p.startswith(starts) and p.endswith("." + ext)]

    def place(self, p):
        """(file on the disk, where p begins in it)."""
        arc, off = self.index[p][:2]; return (self.path, off + self.base) if arc == 0x7fff else (self.path.replace("_dir.vpk", f"_{arc:03d}.vpk"), off)

    def read(self, p, at=0, most=None):
        """The file p, or `most` bytes of it from `at` on."""
        _, _, n, small, _ = self.index[p]
        if not n: return small[at:][:most]
        src, start = self.place(p)
        with open(src, "rb") as f:
            f.seek(start)
            if small or most is None: return (small + f.read(n))[at:][:most]
            f.seek(at, 1); return f.read(max(0, min(most, n - at)))

    def asks(self, p):
        """The names of the files that p asks for, without reading all of it."""
        e = self.index[p]; key = f"{e[4]:x}.{e[2] + len(e[3])}"
        if key not in ASKED: l = [(s, z) for _, k, s, z in gems.refit.blocks(self.read(p, 0, 1 << 14)) if k == "RERL"]; ASKED[key] = [n for _, n in gems.refs(self.read(p, *l[0]))] if l and l[0][1] else []
        return ASKED[key]


OPEN, FACTS = {}, {}


def opened(path):
    """The package at `path` with its list as it was read before, while the file is the same one: of the packages with everything in them, which every click looks into."""
    s = os.stat(path); key = s.st_mtime_ns, s.st_size, s.st_ino
    if (e := OPEN.get(path, (0,)))[0] != key: e = OPEN[path] = key, Pak(path)
    return e[1]


def fact(c, name, make):
    """make(): what follows from the catalogue `c` alone, made once for it."""
    if FACTS.get("of") is not c: FACTS.clear(); FACTS["of"] = c      # an older catalogue is not kept in memory
    if (v := FACTS.get(name)) is None: v = FACTS[name] = make()
    return v


def settle(out, new=None):
    """Puts new in the place of out, or removes out. Windows does not allow it while Dota has the file open: then out.new or out.del waits for swap()."""
    try: os.replace(new, out) if new else os.remove(out)
    except PermissionError:
        if not WIN: raise
        late = {True: ".new", False: ".del"}
        if new: os.replace(new, out + ".new")
        else: open(out + ".del", "w").close()
        if os.path.exists(old := out + late[not new]): os.remove(old)
        return False
    for e in (".new", ".del") if WIN else ():
        if os.path.exists(out + e): os.remove(out + e)
    return True


def swap(folder):
    """Windows: does what settle() had to put off. True when nothing waits any more, so Dota is closed."""
    done = True
    for d, _, fs in os.walk(folder):
        for f in fs:
            p, e = os.path.splitext(os.path.join(d, f))
            if e == ".new": done &= settle(p, p + e)
            elif e == ".del": done &= settle(p) if os.path.exists(p) else os.remove(p + e) is None
    return done


PAGE = 4096      # what the disk can share between files


def pour(f, src, at, n):
    """n bytes of the file src from `at` on, written at the end of f. On btrfs and xfs they are shared, not copied, when both places are whole pages."""
    with open(src, "rb") as g:
        try:
            f.flush(); to = f.tell()
            while n > 0 and (k := os.copy_file_range(g.fileno(), f.fileno(), n, at, to)): at += k; to += k; n -= k
            f.seek(to)
        except (AttributeError, OSError): f.seek(to)      # Windows, or two disks of an old Linux
        g.seek(at)
        while n > 0 and (b := g.read(min(n, 1 << 22))): f.write(b); n -= len(b)


GAP = 4 << 20      # room for the list of a package that grows


def shares(folder):
    """Can the disk under `folder` share pages between files (btrfs, xfs)? Then a package that is made and never used costs nothing."""
    try:
        import fcntl
        with tempfile.TemporaryFile(dir=folder) as a, tempfile.TemporaryFile(dir=folder) as b: a.write(bytes(PAGE)); a.flush(); fcntl.ioctl(b.fileno(), 0x40049409, a.fileno()); return True      # FICLONE
    except (ImportError, OSError): return False


def pack(files, out, grow=False, later=None):
    """Writes {path: bytes, or (Pak, path in it)} as one package, never much of it in memory: a map is 250 MB and the service may use 400 (it was killed for that on 2026-12-24).
    What lies in other packages is taken over in long runs, see pour(): that makes 600 MB in a second. The old package is replaced in one step: a running Dota keeps reading the file it has open.
    later: a list that gets what puts the new package in the place of the old one, for apply(); without it that is done at once.
    grow: what the old package holds stays where it lies and the new contents go behind it. Dota opens the package of a demo again by its name but with the list it read before: that gave rubbish and a crash when "Apply" came while a demo was closing (2026-12-25)."""
    tree = collections.defaultdict(lambda: collections.defaultdict(list)); same, far = {}, collections.defaultdict(list)      # same: {contents: [size, place]}, they lie there only once
    for p, b in files.items():
        folder, _, name = p.rpartition("/"); name, _, ext = name.rpartition("."); e = None if isinstance(b, bytes) else b[0].index[b[1]]; key = (e[4], e[2] + len(e[3])) if e else (zlib.crc32(b), len(b)); tree[ext][folder or " "].append((name, key))
        if key in same: continue
        same[key] = b
        if e and not e[3] and e[2]: src, start = b[0].place(b[1]); far[src].append((start, e[2], key))
    size = 1 + sum(len(ext.encode()) + 2 + sum(len(d.encode()) + 2 + sum(len(n.encode()) + 19 for n, _ in l) for d, l in ds.items()) for ext, ds in tree.items()); base = 12 + size; where = {}; left = 0
    if sum(n for _, n in same) >> 32: raise ValueError("a package cannot hold 4 GB")      # before the disk is full
    if grow and os.path.exists(out) and os.path.getsize(out) < 3 << 29:
        with contextlib.suppress(OSError, ValueError, AssertionError, struct.error):
            old = opened(out); there = {(e[4], e[2]): old.base + e[1] for e in old.index.values() if e[0] == 0x7fff and not e[3]}
            if there and min(there.values()) >= max(base, GAP): left = os.path.getsize(out); where = {k: there[k] - base for k in same if k in there}
    far = {s: l for s, l in ((s, [x for x in l if x[2] not in where]) for s, l in far.items()) if l}
    os.makedirs(os.path.dirname(out), exist_ok=True); new = out + (".tmp" if later is None else ".next")
    with open(new, "wb") as f:
        f.seek(max(base, GAP) if grow else base)
        if left: pour(f, out, f.tell(), left - f.tell())
        def page(): f.write(bytes(-f.tell() % PAGE))
        for src, l in far.items():
            l.sort(); full = os.path.getsize(src); i = 0
            while i < len(l):
                j, end = i + 1, l[i][0] + l[i][1]
                while j < len(l) and l[j][0] - end < PAGE: end = max(end, l[j][0] + l[j][1]); j += 1
                a = l[i][0]
                if end - a >= 16 * PAGE: a -= a % PAGE; end = min(full, end + -end % PAGE); page()
                to = f.tell(); pour(f, src, a, end - a); where.update((key, to + start - a - base) for start, _, key in l[i:j]); i = j
        for key, b in same.items():
            if key not in where: where[key] = f.tell() - base; f.write(b if isinstance(b, bytes) else b[0].read(b[1]))
        page()
    with open(new, "r+b") as f:
        f.write(struct.pack("<III", 0x55aa1234, 1, size))
        for ext, folders in tree.items():
            f.write(ext.encode() + b"\0")
            for folder, names in folders.items():
                f.write(folder.encode() + b"\0" + b"".join(n.encode() + b"\0" + struct.pack("<IHHIIH", k[0], 0, 0x7fff, where[k], k[1], 0xffff) for n, k in names) + b"\0")
            f.write(b"\0")
        f.write(b"\0")
    settle(out, new) if later is None else later.append(functools.partial(settle, out, new))


def kv(text):
    """Valve's key-values into dicts. A key met twice: blocks are merged, a plain value wins by being last."""
    root = {}; st = [root]; key = None
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*|#base[^\n]*', text):
        if m[2] == "{":
            if key == "asset_modifier" and key in st[-1]: key = f"asset_modifier#{len(st[-1])}"      # the newer items give all their rules the same name
            d = st[-1].get(key); d = d if isinstance(d, dict) else {}; st[-1][key] = d; st.append(d); key = None
        elif m[2]: st.pop(); key = None
        elif m[1] is not None:
            if key is None: key = m[1]
            else: st[-1][key] = m[1]; key = None
    return root


# ---- the catalogue
EMPTY = ("econ/testitem_slot_empty", "econ/cursor_pack/cursor_pack_default")      # Valve's empty pictures: the name is shown instead
STAND = {"cursor": "cursor/cursor_default", "ancient": "econ/loading_screens/radiantancient", "tormentor": "heroes/npc_dota_tormentor_radiant", "radiant_siege": "heroes/npc_dota_goodguys_siege", "dire_siege": "econ/creeps/lane_creeps/creep_2021_dire/dire_2021_radiant_siege", "versus": "econ/tools/default_versus",
         "teleport": "items/tpscroll", "blink": "items/blink", "shader": "econ/terrain/default_terrain", "ward": "econ/items/wards/ward_default"}      # a picture for things that Valve has left without one
def picture_of(img): return f"panorama/images/{img}_png.vtex_c"


def signature():
    s = os.stat(GAME + "/dota/pak01_dir.vpk"); return f"{FORMAT}:{int(s.st_mtime)}:{s.st_size}"


def modifiers(x):
    v = x.get("visuals"); v = v if isinstance(v, dict) else {}
    return [m for k, m in v.items() if k.startswith("asset_modifier") and isinstance(m, dict)]


def looks(x):
    """The variants of an item: [(name key, model, skin number)]. One without styles has a single entry."""
    v = x.get("visuals"); v = v if isinstance(v, dict) else {}; base, skin = x.get("model_player"), v.get("skin", "0")
    st = v.get("styles"); st = {k: s for k, s in st.items() if k.isdigit() and isinstance(s, dict)} if isinstance(st, dict) else {}
    return [(s.get("name", ""), s.get("model_player", base), s.get("skin", skin)) for _, s in sorted(st.items(), key=lambda t: int(t[0]))] or [("", base, skin)]


def rules(x, units, have):
    """What an item changes by name: [[file, file to put there, style or ""]] and {style or "": {model: the same one made to fit this arcana}}."""
    out, fit = [], {}
    for m in modifiers(x):
        t, a, k = m.get("type"), m.get("asset", ""), m.get("style", ""); b = (m.get("modifier") or a).replace("//", "/") if t == "loading_screen" else m.get("modifier")
        if not isinstance(b, str) or not isinstance(a, str) or not b or m.get("criteria"): continue      # with a condition: what Rubick stole looks another way. Its owner has the same file
        if t in ("particle", "particle_clientside") and a.endswith(".vpcf"): pairs = [(a, b)]
        elif t == "particle_snapshot": pairs = [(a, b)]
        elif t in ("entity_model", "entity_clientside_model"): pairs = [(u, b) for u in units.get(a, ())]
        elif t == "hero_model_change": pairs = [(a, b)]
        elif t == "model":
            if have(a + "_c") and have(b + "_c"): fit.setdefault(k, {})[a] = b
            continue
        elif t == "ability_icon": pairs = [(f"panorama/images/spellicons/{a}_png.vtex", f"panorama/images/spellicons/{b}_png.vtex")]
        elif t == "icon_replacement_hero": pairs = [(f"panorama/images/heroes/{a}_png.vtex", f"panorama/images/heroes/{b}_png.vtex")]
        elif t == "icon_replacement_hero_minimap": pairs = [(f"panorama/images/heroes/icons/{a}_png.vtex", f"panorama/images/heroes/icons/{b}_png.vtex")]
        elif t == "versus_screen": pairs = [(f"panorama/layout/hud/versus/dota_hud_versus_scene_default{'_dire' * a.endswith('dire')}.vxml", b.replace("file://{resources}", "panorama").replace(".xml", ".vxml"))]
        elif t == "map_effect" and a == "map_shader": pairs = [("materials/dev/deferred_post_process.vmat", b)]
        elif t == "loading_screen" and b.startswith("file://"): pairs = [("panorama/layout/loading_screen_default.vxml", b.replace("file://{resources}", "panorama").replace(".xml", ".vxml"))]
        elif t == "loading_screen":
            b = b.removesuffix(".vtex"); img = next((i for e in ("", "_png", "_tga", "_psd", "_jpg") for i in [f"panorama/images/{b}{e}.vtex"] if have(i + "_c")), None)
            pairs = [(SCREEN, img), (LOGO + "_layer1_motion_psd.vtex", NOTHING)] if img else []
        else: continue
        out += [[p, q, k] for p, q in pairs if p != q and have(p + "_c") and have(q + "_c")]
    out = [list(t) for t in dict.fromkeys(map(tuple, out))]; return out, fit


def own_ways(ms):
    """Animations and sounds that a thing brings, colours of its effects, parts of the body that it covers, effects that two things make together: {"act": [modifier], "snd": [[sound, the one instead, style]], "cp": [[effect, control point, numbers, style]], "grp": [[body, part, variant, style]], "mix": [[effect, the one instead, style]]}."""
    act = [m["modifier"] for m in ms if m.get("type") == "activity" and m.get("modifier") and not m.get("style", "0").strip("0")]; snd = [[m["asset"], m["modifier"], m.get("style", "")] for m in ms if m.get("type") == "sound" and m.get("modifier") and m.get("asset")]
    of = lambda t: [m for m in ms if m.get("type") == t and m.get("asset")]
    cp = [[m["asset"], int(m["control_point_number"]), [float(x) for x in m["cp_position"].split()], m.get("style", "")] for m in of("particle_control_point") if len(m.get("cp_position", "").split()) == 3 and m.get("control_point_number", "").isdigit()]
    grp = [[m["asset"], m["modifier"], int(m.get("value", "1")), m.get("style", "")] for m in of("bodygroup_visibility") if m.get("modifier") and m.get("value", "1").isdigit()]
    mix = [[m["asset"], m["modifier"], m.get("style", "")] for m in of("particle_combined") if m.get("modifier")]
    return {k: v for k, v in (("act", list(dict.fromkeys(act))), ("snd", snd), ("cp", cp), ("grp", grp), ("mix", mix)) if v}


def stands(x, have):
    """{style or "": [model under the hero on his page, its skin]}: the throne of Wraith King's arcana, the pedestals of others."""
    return {m.get("style", ""): [m["asset"], int(m.get("skin", "0"))] for m in modifiers(x) if m.get("type") == "portrait_background_model" and have(m.get("asset", "") + "_c")}


def pages(d):
    """The effects that the page of a hero starts, from his entry in the game's list."""
    return [k for k, v in d.items() if v == "loadout" and k.startswith("particles/")] + [q for v in d.values() if isinstance(v, dict) for q in pages(v)]


def shows(x):
    """{style: {part of the thing: variant}}: a style of a few things only takes a part off, like the bracers of Earthshaker's arms."""
    st = (x.get("visuals") or {}).get("styles") if isinstance(x.get("visuals"), dict) else None
    return {k: {g: int(v) for g, v in s["body_groups"].items()} for k, s in st.items() if isinstance(s, dict) and isinstance(s.get("body_groups"), dict)} if isinstance(st, dict) else {}


def styled(l, k, how="", usual=()):
    """The effects of a style. how: "p" on the page of a hero (some are only for it, some only for a match), "a" with an arcana on, "n" on Night Stalker's night body, "z" on the other page of a form (Terrorblade's demon), which in a match the ability itself shows. usual: what the usual thing starts by itself."""
    def right(m):
        page, level, body, rule = m.get("spawn_in_loadout_only"), m.get("required_arcana_level"), m.get("required_model_variant"), re.match(r"isbetween\(\s*style,\s*(\d+),\s*(\d+)", m.get("criteria", ""))
        if m.get("spawn_in_alternate_loadout_only") == "1" and m["modifier"] not in usual: page = "2" if "z" not in how and "p" in how else "1" if "z" not in how else None
        return m.get("style", "") in ("", str(k)) and (page != ("2" if "p" in how else "1") or m["modifier"] in usual) and level in (None, "1" if "a" in how else "0") and body in (None, "1" if "n" in how else "0") and (not rule or int(rule[1]) <= int(k) <= int(rule[2]))
    return [m["modifier"] for m in l if right(m)]


def build(g, ru, en, heroes, have, units={}):
    """The catalogue from parsed files. have(path): is this file in the game? units: {name of a unit: its models}"""
    word = lambda d, k: d.get((k or "").lstrip("#").lower())
    prefab = lambda x: x.get("prefab", "") if isinstance(x, dict) else ""
    def slot(x):
        s = (x.get("item_slot") or g.get("prefabs", {}).get(prefab(x), {}).get("item_slot") or "weapon").lower()      # an item without a slot takes it from its prefab
        if s == "costume" and prefab(x) == "wearable" and not x.get("model_player"): return "disguise"                  # Diretide: other colours for the whole hero
        return ("" if s in TINY_OLD else TINY.get(s, s)) if "npc_dota_hero_tiny" in (x.get("used_by_heroes") or ()) else s
    out = {h: {"id": n["id"], "en": n["en"], "ru": n["ru"], "attr": n["attr"], "alias": n.get("alias", ""), "model": n.get("model", ""), "page": n.get("page", []), "slots": {}, "parts": {}, "items": {}, "sets": []} for h, n in heroes.items()}
    dropped = collections.Counter(); files = {}; glow = {}
    def shown(h, s, img):
        """The picture of a slot's default item. Without one of its own: the ability it belongs to, or the hero's portrait."""
        if img and img not in EMPTY and have(picture_of(img)): return img
        name = heroes[h].get("slots", {}).get(s, ["", ""])[1].lower(); spells = heroes[h].get("spells", []); k = {"ability_ultimate": 6}.get(s, int(s[7:]) if s[7:].isdigit() else 0) if s.startswith("ability") else 0
        by = [a for _, a, n in spells if name and n and (name in n.lower() or n.lower() in name)] + [a for j, a, _ in spells if j == k] + [a for _, a, n in spells if name and name.rstrip("s") in n.lower()]
        return next((i for i in (*(f"spellicons/{a}" for a in by), f"heroes/{h}") if have(picture_of(i))), "")
    def entry(i, x, ls, part): return {"en": word(en, x.get("item_name")) or x.get("name", "?"), "ru": word(ru, x.get("item_name")) or "", "rar": RAR.index(x["item_rarity"]) if x.get("item_rarity") in RAR else 0,
                                       "img": x.get("image_inventory", "") if x.get("image_inventory") not in EMPTY and have(picture_of(x.get("image_inventory", ""))) else "", "gem": int(any(m.get("type") in ("particle_create", "particle") for m in modifiers(x))), "date": x.get("creation_date", ""), "styles": [[k, word(en, n) or "", word(ru, n) or ""] for k, n in ls], "part": part}
    for i, x in g["items"].items():
        if prefab(x) == "default_item" and slot(x).endswith(PART) and isinstance(x.get("used_by_heroes"), dict):      # what a persona wears by itself
            ms = modifiers(x); s = slot(x)
            for h in x["used_by_heroes"]:
                if h not in out: continue
                swap, fit = rules(x, units, have); out[h]["parts"][s] = int(i); files[i] = {"m": [x["model_player"]] if x.get("model_player") and have(x["model_player"] + "_c") else [], "fx": [m["modifier"] for m in ms if m.get("type") == "particle_create" and m.get("modifier") and have(m["modifier"] + "_c")], "swap": swap, **({"fit": fit} if fit else {}), **own_ways(ms)}
                if s in SLOTS: out[h]["slots"][s] = {"id": int(i), "img": shown(h, s, x.get("image_inventory", "")), "name": ["", ""]}
        if prefab(x) != "default_item" or "persona" in slot(x): continue      # a default item without a model (Jakiro's heads): the slot is there, but only an item the player wears can be replaced
        for h in x["used_by_heroes"] if isinstance(x.get("used_by_heroes"), dict) else ():
            if h in out and slot(x) == "ambient_effects": glow[h] = [m["modifier"] for m in modifiers(x) if m.get("type") == "particle_create" and m.get("modifier")]
            if h in out and slot(x) in SLOTS and slot(x) not in OWN: out[h]["slots"].setdefault(slot(x), {"id": int(i), "img": shown(h, slot(x), x.get("image_inventory", "")), "name": heroes[h].get("slots", {}).get(slot(x), ["", ""])}); files[i] = {"m": [m for k in ("model_player", "model_player1") if (m := x.get(k)) and (k == "model_player" or have(m + "_c"))], "fx": [m["modifier"] for m in modifiers(x) if m.get("type") == "particle_create" and m.get("modifier")], **{k: v for k, v in own_ways(modifiers(x)).items() if k == "grp"}}
    for i, x in g["items"].items():
        if prefab(x) not in ("wearable", "taunt"): continue
        own = slot(x) in OWN; hs = [h for h in x["used_by_heroes"] if h in out and (own or slot(x) in out[h]["slots"])] if isinstance(x.get("used_by_heroes"), dict) else []
        if not hs: dropped["slot"] += 1; continue
        swap, fit = rules(x, units, have); ls = [(k, n, m) for k, (n, m, _) in enumerate(looks(x)) if m and have(m + "_c")]
        ms = modifiers(x); kinds = {m.get("type") for m in ms}; glows = [m for m in ms if m.get("type") == "particle_create" and m.get("modifier") and have(m["modifier"] + "_c")]
        skin = {str(k): int(s) for k, (_, _, s) in enumerate(looks(x)) if str(s).isdigit() and int(s)}; body = {m.get("style", ""): int(m["skin"]) for m in ms if m.get("type") == "model_skin" and str(m.get("skin", "")).isdigit()}      # colours of the thing and of the hero under it, by style
        if not own and not x.get("model_player") and (not ms or any(a == out[h]["model"] for a, _, _ in swap for h in hs)): ls = [(k, n, None) for k, (n, _, _) in enumerate(looks(x))]      # nothing is worn here: the arcana of Faceless Void has the head in the body
        if own:                                                      # a second style counts when it has a model of its own, not only another skin
            ls = [(k, n, None) for k, (n, _, _) in enumerate(looks(x)) if not k or str(k) in body or any(e == str(k) for _, _, e in swap) or styled(glows, k) != styled(glows, 0)] if swap or body else []
            if slot(x).startswith("taunt"): ls = [(0, "", None)] if (joke := next((m["modifier"] for m in modifiers(x) if m.get("type") == "activity" and m.get("asset") == "ACT_DOTA_TAUNT" and m.get("modifier")), None)) else []
        if not ls: dropped["model"] += 1; continue
        usual = {e for h in hs for e in (glow.get(h, ()) if own else files.get(str(out[h]["slots"][slot(x)]["id"]), NONE)["fx"])}; fx = styled(glows, 0, "", usual); fxs = {str(k): l for k, _, _ in ls if (l := styled(glows, k, "", usual)) != fx}
        fxe = {f"{k}{how}": l for k, _, _ in ls for how in ("a", "ap", "n", "p", "z") if (l := styled(glows, k, how, usual)) != fxs.get(str(k), fx)}; plus = [m["asset"] for m in ms if m.get("type") == "additional_wearable" and have(m.get("asset", "") + "_c")]
        files[i] = {"m": {str(k): m for k, _, m in ls if m}, "fx": fx, "swap": swap, **{k: v for k, v in (("stand", stands(x, have)), ("fit", fit), ("skin", skin), ("body", body), ("fxs", fxs), ("fxe", fxe), ("plus", plus), ("low", sorted({m["asset"] for m in ms if m.get("minimum_priority") and str(m.get("asset", "")).endswith(".vpcf")})), ("night", x.get("model_player1") if have(str(x.get("model_player1")) + "_c") else ""), ("show", shows(x))) if v}, **own_ways(ms)}
        if slot(x).startswith("taunt"): files[i] = {"m": {}, "fx": [], "swap": [], "taunt": joke}
        for h in hs:
            if own: out[h]["slots"].setdefault(slot(x), {"id": 0, "img": shown(h, slot(x), ""), "name": heroes[h].get("slots", {}).get(slot(x), ["", ""])})
            d = files.get(str(out[h]["slots"][slot(x)]["id"]), {"fx": []})
            out[h]["items"][i] = {**entry(i, x, [(k, n) for k, n, _ in ls], 0), "slot": slot(x)}
            if slot(x).startswith("taunt"): out[h]["items"][i].update({l: re.sub(r"^(Taunt|Насмешка|Таунт)\s*[:—-]\s*", "", out[h]["items"][i][l]) for l in ("en", "ru")})
    for d in out.values():
        full = {x["slot"] for x in d["items"].values()}; d["slots"] = {s: v for s, v in d["slots"].items() if s in full or files.get(str(v["id"]), {}).get("m")}
        seen = [tuple(v["name"]) for v in d["slots"].values()]
        for v in d["slots"].values():
            if seen.count(tuple(v["name"])) > 1: v["name"] = ["", ""]      # Invoker has two parts called "Head": the mod's own words tell them apart
    names = {x.get("name"): i for i, x in g["items"].items() if isinstance(x, dict)}
    for s in g.get("item_sets", {}).values():
        ids = [names[n] for n in s.get("items", {}) if n in names] if isinstance(s.get("items"), dict) else []
        for h, d in out.items():
            mine = [i for i in ids if i in d["items"]]
            if len(mine) > 1: d["sets"].append({"en": word(en, s.get("name")) or "?", "ru": word(ru, s.get("name")) or "", "items": [int(i) for i in mine]})
    world = {w: {} for w in WORLD}; auras = {}      # {courier: {its model: the effects around it}}
    for i, x in g["items"].items():
        w = PREFAB.get(prefab(x), prefab(x)); w = "megakill" if w == "announcer" and slot(x) == "mega_kills" else w
        if w == "misc" and slot(x) == "teleport_effect": w = "teleport"
        if w not in world: continue
        v = x.get("visuals") if isinstance(x.get("visuals"), dict) else {}; ms = modifiers(x)
        if w == "courier":
            l = [m for m in ms if m.get("type") in ("courier", "courier_flying") and have(m.get("modifier", "") + "_c")]; one = min((m.get("style") or "0" for m in l), key=int, default="0"); paint = str(v.get("skin", "0"))      # its first style
            f = {f"{m['type']}/{m.get('asset')}": m["modifier"] + (f"@{paint}" if paint.strip("0") else "") for m in l if (m.get("style") or "0") == one}
            if "courier/radiant" not in f: dropped[w] += 1; continue
            fits_ = lambda m, part: m.get("style") in (None, "", one) and m.get("spawn_in_loadout_only") != "1" and not (m.get("flying_courier_only") == "1" and "flying" not in part or m.get("ground_courier_only") == "1" and "flying" in part or m.get("radiant_only") == "1" and part.endswith("dire") or m.get("dire_only") == "1" and part.endswith("radiant"))
            if aura := {part: l for part in f if (l := list(dict.fromkeys(m["modifier"] for m in ms if m.get("type") == "particle_create" and have(m.get("modifier", "") + "_c") and fits_(m, part))))}: auras[i] = aura
        elif w == "ward":
            f = {m["asset"]: m["modifier"] for m in ms if m.get("type") == "entity_model" and m.get("modifier") and have(m["modifier"] + "_c")}
            if not f and not x.get("baseitem"): dropped[w] += 1; continue
        elif w == "cursor":
            f = {"cursor": next((d for m in ms if m.get("type") == "cursor_pack" for d in (m.get("modifier"), m.get("asset")) if d and os.path.isdir(f"{GAME}/dota/{d}")), "")}
            if not f["cursor"] and not x.get("baseitem"): dropped[w] += 1; continue
        elif w in VOICE:
            f = {"voice": next((os.path.dirname(os.path.dirname(m["asset"])) if w == "music" else os.path.dirname(m["asset"]) for m in ms if m.get("type") == "announcer_preview" and m.get("asset", "").endswith(".vsnd")), "")}
            f["voice"] = f["voice"].lower(); f["hear"] = [m["asset"].lower() for m in ms if m.get("type") == "announcer_preview" and m.get("asset", "").endswith(".vsnd")][:3]
            if not f["voice"]: dropped[w] += 1; continue
        elif w != "terrain":
            f = {"swap": rules(x, units, have)[0]}
            if not f["swap"] and not x.get("baseitem"): dropped[w] += 1; continue
        else:
            f = {"map": next((re.sub(r"^maps/|\.vmap$", "", m["modifier"]) for m in ms if m.get("type") in ("map_override", "map") and m.get("modifier")), "")}
        world[w][i] = entry(i, x, [(0, "")], 0); files[i] = f; world[w][i]["base"] = int(bool(x.get("baseitem")))
        for n, m in enumerate(m for m in ms if m.get("type") == "cursor_pack" and m.get("style", "0").strip("0")) if w == "cursor" else ():      # the other styles of an arcana's cursors, as packs of their own
            d = m.get("modifier") or m.get("asset"); icon = ((v.get("alternate_icons") or {}).get(m["style"]) or {}).get("icon_path", ""); j = str(65000 + zlib.crc32(d.encode()) % 500)
            if os.path.isdir(f"{GAME}/dota/{d}"): e = world[w][i]; world[w][j] = {**e, "en": f"{e['en']} · {n + 2}", "ru": e["ru"] and f"{e['ru']} · {n + 2}", "img": icon if icon and have(picture_of(icon)) else e["img"], "base": 0}; files[j] = {"cursor": d}
        if w == "loading" and not world[w][i]["img"]: world[w][i]["img"] = next((b.removeprefix("panorama/images/") for a, b, _ in f["swap"] if a == SCREEN), "")      # the screen itself
    for w, l in world.items():
        if not any(x["base"] for x in l.values()): l["0"] = {"en": "Default", "ru": "Стандарт", "rar": 0, "img": "", "date": "", "styles": [[0, "", ""]], "part": 0, "base": 1}; files["0"] = {}      # Dota has no item for the usual one
        for x in l.values():
            if not x["img"] and w in STAND and have(picture_of(STAND[w])): x["img"] = STAND[w]; x["part"] = 1
    return {"heroes": {h: d for h, d in out.items() if d["slots"] and d["items"]}, "world": world, "files": files, "glow": glow, "auras": auras, "gems": jewels(g, ru, en, world, have), "dropped": dict(dropped)}


def bodies(f, style, have):
    """[(model of the game that the thing replaces, or "" for its own, the model of the thing)]: what an "Unusual" effect can grow on. A creature or an arcana replaces a whole model."""
    m = f.get("m") or (); l = [("", x) for x in (m.values() if isinstance(m, dict) else m)] + [(a, b) for a, b, e in f.get("swap", ()) if a.endswith(".vmdl") and b.endswith(".vmdl") and (not style or e in ("", style))]
    return [(a, b) for a, b in l if b + "_c" in have]


def ways(f):
    """[(style, model)] of all models of a thing; None instead of a style when it is the only one that the thing wears."""
    m = f.get("m") or (); m = m if isinstance(m, dict) else dict(enumerate(m)); own = [(None, x) for x in set(m.values())] if len(set(m.values())) == 1 else [(str(k), x) for k, x in m.items()]
    return own + [(e, b) for _, b, e in f.get("swap", ()) if b.endswith(".vmdl")]


RARE = range(826, 838)      # the numbers of the effects of "Unusual" things (items_unusual_lists and their family): Frostbloom, Candy Caster, Snowdrift, ...


def jewels(g, ru, en, world, have):
    """What can be put into the things, as in Dota: colours (prismatic gems), animations (kinetic gems, each made for the heroes that know it), the effects of "Unusual" things, effects for a courier. refresh() adds the heroes to the animations."""
    word = lambda d, k: d.get(k.lower(), ""); fx = g.get("attribute_controlled_attached_particles", {}); named = lambda ns: [[word(en, f"attrib_particle{n}"), word(ru, f"attrib_particle{n}"), fx[n]["system"]] for n in ns if word(en, f"attrib_particle{n}") and have(fx[n].get("system", "") + "_c")]
    colours = [[word(en, c["color_name"]) or c["color_name"], word(ru, c["color_name"]), c["hex_color"].lower()] for c in g.get("colors", {}).values() if c.get("color_name", "").startswith("Unusual")]
    dance = [[m["modifier"], *(word(d, a.get("loc_key", "").lstrip("#")) for d in (en, ru))] for a in g.get("asset_modifiers", {}).values() if isinstance(a, dict) for m in a.values() if isinstance(m, dict) and m.get("type") == "activity" and m.get("modifier")]
    rare = {str(n) for n in RARE}; return {"colour": colours, "trail": named([n for n in fx if n not in rare]), "rare": named([n for n in fx if n in rare]), "dance": dance}


SEASON = {"ti": ("The International {}", "The International {}"), "fall": ("Fall {}", "Осень {}"), "winter": ("Winter {}", "Зима {}"), "spring": ("Spring {}", "Весна {}"), "summer": ("Summer {}", "Лето {}"), "compendium": ("Compendium {}", "Компендиум {}")}


def events(names):
    """The teleport and blink effects that events gave out and that are not items: {(folder, "teleport" or "blink", level): {"start": file, "end": file}}. The parts of an effect have longer names than the effect."""
    out, tag = {}, {}
    for f in names:
        m = re.match(r"particles/econ/events/(.+)/([^/]*)\.vpcf_c$", f)
        if not m or "_team" in f: continue
        w = m[2].split("_"); kind = "teleport" if "teleport" in w else "blink" if "blink" in w else None
        if not kind: continue
        left = [x for x in w if x not in ("teleport", "blink", "dagger", "start", "end") and not re.fullmatch(r"lvl\d", x)]; k = m[1], kind, next((int(x[3:]) for x in w if re.fullmatch(r"lvl\d", x)), 1), "end" if "end" in w else "start"
        if k not in out or len("_".join(left)) < tag[k]: out[k] = f[:-2]; tag[k] = len("_".join(left))
    short = {}
    for (folder, kind, _, _), n in tag.items(): short[folder, kind] = min(n, short.get((folder, kind), 99))
    out = {k: f for k, f in out.items() if tag[k] == short[k[0], k[1]]}; return {k[:3]: {"start": f, "end": out[(*k[:3], "end")]} for k, f in out.items() if k[3] == "start" and (*k[:3], "end") in out}


def grants(c, names, movies):
    """Adds them to the catalogue, with the video of the effect when Dota has one."""
    plain = {"teleport": ("particles/items2_fx/teleport_start.vpcf", "particles/items2_fx/teleport_end.vpcf"), "blink": ("particles/items_fx/blink_dagger_start.vpcf", "particles/items_fx/blink_dagger_end.vpcf")}
    had = {b for w in plain for i in c["world"][w] for _, b, _ in c["files"].get(i, {}).get("swap", ())}; most = collections.Counter((f, k) for f, k, _ in events(names))
    for (folder, kind, lvl), e in sorted(events(names).items()):
        year = re.search(r"\d{4}", folder); ti = re.match(r"ti(\d+)", folder); key = "ti" if ti else next((k for k in SEASON if k in folder), None)
        if e["start"] in had or not key or not (ti or year): continue
        n = ti[1] if ti else year[0]; en, ru = (t.format(n) + (f" · {lvl}" if most[folder, kind] > 1 else "") for t in SEASON[key]); i = str(60000 + zlib.crc32(f"{folder}/{kind}/{lvl}".encode()) % 5000)
        film = next((m for m in movies if (f"/{key}{n}/" in m or folder == "fall_2022/" + kind and "international2022/" in m) and "abilityfx" in m and kind in m and (f"lvl{lvl}." in m or "lvl" not in m)), "")
        c["world"][kind][i] = {"en": en, "ru": ru, "rar": 5, "img": STAND[kind], "date": f"{n if not ti else 2010 + int(n)}-{lvl}", "styles": [[0, "", ""]], "part": 1, "base": 0}; c["files"][i] = {"swap": [[plain[kind][0], e["start"], ""], [plain[kind][1], e["end"], ""]], **({"film": film} if film else {})}


def hear(c, pak):
    """Which file of the game describes a sound that a thing changes: c["sounds"]."""
    want = {x for f in c["files"].values() for a, b, _ in f.get("snd", ()) for x in (a, b)}; c["sounds"] = {}
    for p in pak.index:
        if p.endswith(".vsndevts_c"):
            try: c["sounds"].update((k, p) for k in gems.Tree(gems.data(pak.read(p))).tree if k in want)
            except (ValueError, KeyError, IndexError, StopIteration, struct.error): continue
    for f in c["files"].values():
        if f.get("hear"): f["hear"] = [p for p in f["hear"] if p + "_c" in pak.index]


SHOW = ("LOADOUT", "IDLE", "RUN", "ATTACK", *(f"CAST_ABILITY_{n}" for n in range(1, 7)), "VICTORY", "SPAWN", "TELEPORT", "DIE")


def _moves(b):
    acts = sorted({a.decode() for a in re.findall(rb"ACT_DOTA_[A-Z0-9_]+", b"\0".join(gems.words(b)))})
    try: return {**{k: sorted(v) for k, v in gems.dances(b).items()}, "": acts}
    except (ValueError, KeyError, IndexError, struct.error): return {"": acts}      # Treant: names that cannot be read


def moves(models):
    """{hero: its animations' extra names}. Reading 125 big models one by one takes too long."""
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing
    with ProcessPoolExecutor(4, multiprocessing.get_context("spawn" if WIN else "forkserver")) as p: return dict(zip(models, p.map(_moves, models.values(), chunksize=4)))


def _veils(todo):
    pak, out = Pak(GAME + "/dota/pak01_dir.vpk", set(todo)), []
    for f in todo:
        try: b = pak.read(f); t = gems.Tree(gems.data(b)).tree; out.append((f, bool(gems.lighten(t)), gems.native(t), [k + "_c" for k in gems.children(b)], gems.paints(t)))
        except (ValueError, KeyError, IndexError, StopIteration, struct.error): pass
    return out


def effects(roots, have):
    """{effect file: (does it hide the panel behind the hero under black (gems.unveil), does it read the colour of a gem, its parts, can its colour be changed)}, for these effects and all their parts."""
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing
    todo = sorted({r + "_c" for r in roots if r + "_c" in have}); seen, out = set(todo), {}
    with ProcessPoolExecutor(4, multiprocessing.get_context("spawn" if WIN else "forkserver")) as p:
        while todo:
            got = [x for l in p.map(_veils, [todo[i:i + 120] for i in range(0, len(todo), 120)]) for x in l]; out.update((f, x) for f, *x in got)
            todo = sorted({q for x in got for q in x[3]} - seen); todo = [q for q in todo if q in have]; seen.update(todo)
    return out


def parts(tree, roots, near=()):
    """The files that the effects `roots` are made of; with `near`, only those in these folders: the others are shared with other things."""
    todo, done = [r + "_c" for r in roots], set()
    while todo:
        p = todo.pop()
        if p in done or p not in tree or near and not p.startswith(near): continue
        done.add(p); todo += tree[p][2]
    return done


def refresh():
    """Reads the game's own lists (about 10 s) and stores the catalogue. The old one stays when something goes wrong."""
    pak = Pak(GAME + "/dota/pak01_dir.vpk"); raw = lambda p: pak.read(p).decode("utf-8-sig", "replace")
    lang = lambda p: {k.lower(): v for k, v in next(iter(kv(raw(p)).values()))["Tokens"].items() if isinstance(v, str)}
    g = next(iter(kv(raw("scripts/items/items_game.txt")).values())); ru, en = lang("resource/localization/items_russian.txt"), lang("resource/localization/items_english.txt")
    names = {l: {**lang(f"resource/localization/dota_{f}.txt"), **lang(f"resource/localization/abilities_{f}.txt")} for l, f in (("ru", "russian"), ("en", "english"))}
    npc = next(iter(kv(raw("scripts/npc/npc_heroes.txt")).values())); ids = {}
    act = next(iter(kv(raw("scripts/npc/activelist.txt")).values())) if "scripts/npc/activelist.txt" in pak else {}
    for h in {h for x in g["items"].values() if isinstance(x, dict) and x.get("prefab") == "default_item" and isinstance(x.get("used_by_heroes"), dict) for h in x["used_by_heroes"]}:
        d = npc.get(h) or (next(iter(kv(raw(f"scripts/npc/heroes/{h}.txt")).values())).get(h) if f"scripts/npc/heroes/{h}.txt" in pak else None)
        if not isinstance(d, dict) or not str(d.get("HeroID", "")).isdigit(): continue
        part = {v["SlotName"].lower(): [names[l].get(v.get("SlotText", "").lstrip("#").lower(), "") for l in ("ru", "en")] for v in (d.get("ItemSlots") or {}).values() if isinstance(v, dict) and v.get("SlotName")}      # "Left head", "Wings": the game's own words
        ids[h] = {"id": int(d["HeroID"]), "slots": part, "model": d.get("Model", ""), "page": [e for e in pages(d) if e + "_c" in pak], "sizes": [d[k] for k in ("Model", "Model1", "Model2", "Model3") if d.get(k)], "spells": [[n, d[f"Ability{n}"], names["en"].get(f"dota_tooltip_ability_{d[f'Ability{n}']}".lower(), "")] for n in range(1, 25) if isinstance(d.get(f"Ability{n}"), str)], "attr": ("STRENGTH", "AGILITY", "INTELLECT", "ALL").index(re.sub(r".*_", "", d.get("AttributePrimary", "ALL"))) if re.sub(r".*_", "", d.get("AttributePrimary", "ALL")) in ("STRENGTH", "AGILITY", "INTELLECT", "ALL") else 3,
                  "alias": ";".join(filter(None, (names[l].get(h + "__name_alias") for l in names))).lower(), **{l: re.sub(r"#\|.*?\|#", "", names[l].get(h + ":n", names[l].get(h, h[14:]))) for l in names}}
    npcs = next(iter(kv(raw("scripts/npc/npc_units.txt")).values())); units = collections.defaultdict(set)
    for n, d in npcs.items():
        if isinstance(d, dict) and d.get("Model"): units[n].add(d["Model"]); units[re.sub(r"_?\d+$", "", n)].add(d["Model"])      # a creature has one entry for every level
    for n in units:                              # the map gives its towers models of its own, and others when they are damaged (maps/dota.vpk, default_ents)
        for side, own in (("good", "radiant_tower002"), ("bad", "dire_tower002")):
            if n.startswith(f"npc_dota_{side}guys_tower"): units[n] |= {f"models/props_structures/{own}.vmdl", *(f"models/props_structures/default/{own}_dest_lvl{k}.vmdl" for k in (1, 2))}
    for h, n in ids.items():
        units[h] = {n["model"]} - {""}
        for k, m in enumerate(n["sizes"]) if len(n["sizes"]) > 1 else (): units[f"{h}_variant_{k}"] = {m}      # Tiny grows
    for l, d in (("ru", ru), ("en", en)): d.update({k: v for k, v in names[l].items() if k.startswith(("attrib_particle", "unusual", "dota_anim_mod", "dota_asset_mod"))})
    c = build(g, ru, en, ids, lambda p: p in pak, {n: sorted(m) for n, m in units.items()}); c["sig"] = signature()
    other = {h + PART: next((b for a, b, _ in c["files"][i]["swap"] if a == d["model"]), "") for h, d in c["heroes"].items() for i, x in d["items"].items() if x["slot"] == "persona_selector"}      # the bodies of the personas
    has = moves({h: pak.read(m + "_c") for h, m in (*((h, d["model"]) for h, d in c["heroes"].items()), *other.items()) if m + "_c" in pak}); known = c["gems"]["dance"]; c["gems"]["dance"] = []
    for h, d in c["heroes"].items():
        first = next((s for s in SLOTS if s in d["slots"] and s not in OWN and not s.endswith(PART)), None)
        for m, *n in known:                      # Dota puts a kinetic gem into any thing of its hero: here it has one place, the first row
            if first and m in has.get(h, {}): l = [a[9:] for a in has[h][m]]; c["gems"]["dance"].append([h, first, m, *(x or m for x in n), next((a for a in SHOW if a in l), l[0] if l else "IDLE")])      # and where the preview shows it
    # some of the newer things bring effects inside their models ("in": effect, style): a gem colours these too, and one that sits in a thing's only model becomes an effect like the others, so that it stays after a death
    from concurrent.futures import ThreadPoolExecutor
    inner, sold = collections.defaultdict(list), {i for d in c["heroes"].values() for i in d["items"]}
    for i, f in c["files"].items():
        for e, m in ways(f): inner[m + "_c"].append((i, e))
    inner = {m: l for m, l in inner.items() if m in pak}
    with ThreadPoolExecutor(8) as p: some = [m for m, l in zip(inner, p.map(pak.asks, inner)) if any(n.endswith(".vpcf") for n in l)]
    for m in some:
        for e, k in dict.fromkeys(gems.carried(pak.read(m))):
            for i, style in inner[m] if e + "_c" in pak else ():
                f = c["files"][i]; f.setdefault("in", []).append([e, style])
                if style is None and i in sold and "fxs" not in f and k == gems.config(pak.read(e + "_c")) and e not in f.get("fx", ()): f["fx"] = [*f.get("fx", ()), e]
    flat = lambda l: [e if isinstance(e, str) else e[0] for e in l]; fx = {i: flat(f.get("fx", ())) for i, f in c["files"].items()}; own = {i: brought(f, "") for i, f in c["files"].items()}
    tree = effects({e for l in own.values() for e in l}, pak.index); c["veils"] = sorted(p for p in parts(tree, {e for l in fx.values() for e in l}) if tree[p][0])
    asks = {i for i, x in g["items"].items() if isinstance(x, dict) and any(m.get("affected_by_color_gems") == "1" for m in modifiers(x) if isinstance(m, dict))}
    near = {i: parts(tree, l, tuple({r.rpartition("/")[0] + "/" for r in l})) for i, l in own.items() if l}
    c["gem"] = {i: n for i, f in c["files"].items() if (n := (2 if i in asks or any(tree[p][1] for p in near.get(i, ())) else int(any(tree[p][3] for p in near.get(i, ())))) + 4 * bool(bodies(f, "", pak.index)))}      # what goes into a thing: 2 a prismatic gem (an effect reads its colour), 1 only our own recolouring, + 4 an "Unusual" effect (there is a model for it to grow on)
    all_folds = {p.rpartition("/")[0] + "/" for p in pak.index if p.startswith("particles/units/heroes/")}
    for h, d in c["heroes"].items():
        near = collections.Counter(a.rpartition("/")[0] + "/" for i in d["items"] for a, _, _ in c["files"][i].get("swap", ()) if a.startswith("particles/units/heroes/")); first = f"particles/units/heroes/hero_{h[14:]}/"
        d["folds"] = sorted({first} & all_folds or {f for f, _ in near.most_common(1)})      # where the effects of his attacks and abilities lie
        for i in (*(i for i, x in d["items"].items() if not x["slot"].startswith("taunt")), *(str(b["id"]) for b in d["slots"].values() if b["id"])) if d["folds"] else (): c["gem"][i] = c["gem"].get(i, 0) | (not c["gem"].get(i, 0) & 2)      # a gem colours them too, whatever thing it sits in
        for i, x in d["items"].items(): x["gem"] = c["gem"].get(i, 0)
    whose = {f: h for h, d in c["heroes"].items() for f in d["folds"]}
    for h, d in c["heroes"].items():                     # Rubick's arcana has a look for every spell that he steals: put over the files, everybody else would cast in that look too (Faceless Void's dome was red, seen 2026-12-25)
        for i in d["items"]:
            if f := c["files"][i].get("swap"): c["files"][i]["swap"] = [w for w in f if whose.get(w[0].rpartition("/")[0] + "/", h) == h]
    for h, d in c["heroes"].items():
        d["acts"], d["acts" + PART] = ([a[9:] for a in has.get(k, {}).get("", ())] for k in (h, h + PART))
        for i in [i for i, x in d["items"].items() if x["slot"].startswith("taunt") and "ACT_DOTA_TAUNT" not in has.get(h + x["slot"][5:], {}).get(c["files"][i]["taunt"], ())]: del d["items"][i]; c["dropped"]["taunt"] = c["dropped"].get("taunt", 0) + 1
        for s in ("taunt", "taunt" + PART):
            if s in d["slots"] and not any(x["slot"] == s for x in d["items"].values()): del d["slots"][s]
    for d in c["heroes"].values():
        for x in d["sets"]: x["items"] = [i for i in x["items"] if str(i) in d["items"]]
        d["sets"] = [x for x in d["sets"] if len(x["items"]) > 1]
    at = GAME + "/dota/panorama/videos"; grants(c, pak.index, [os.path.relpath(os.path.join(d, f), at) for d, _, l in os.walk(at) for f in l if f.endswith(".webm")]); hear(c, pak)
    names = [n for n in pak.index if n.endswith(".vsnd_c")]
    for w, least in (("announcer", 60), ("megakill", 9), ("music", 20)):      # a pack whose files are named in a way of their own would be heard only now and then
        for i in [i for i in c["world"][w] if len(voices(names, VOICE[w], c["files"][i]["voice"])) < least]: del c["world"][w][i], c["files"][i]; c["dropped"][w] = c["dropped"].get(w, 0) + 1
    if len(c["heroes"]) < 100: raise RuntimeError(f"only {len(c['heroes'])} heroes understood: the format of the game's files has changed")
    os.makedirs(SHARE, exist_ok=True)
    with open(f"{CATALOG}.{os.getpid()}", "w") as f: json.dump(c, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(f"{CATALOG}.{os.getpid()}", CATALOG); return c


def catalog(fresh=True):
    try:
        with open(CATALOG) as f: c = json.load(f)
        if not fresh or c.get("sig") == signature(): return c
    except (OSError, ValueError): pass
    return refresh()


def equipped(b):
    """Numbers of the things that are equipped in Dota, from the list that it keeps on the disk (game/dota/cache_<account>_1.soc): protobuf, a thing = {1: id, 4: number of the kind, 18: where it is worn}."""
    def fields(b):
        p, out = 0, []
        def number():
            nonlocal p; v = s = 0
            while True:
                c = b[p]; p += 1; v |= (c & 127) << s; s += 7
                if c < 128: return v
        while p < len(b):
            k = number(); kind = k & 7
            if kind == 0: v = number()
            elif kind in (1, 2, 5): n = number() if kind == 2 else 8 if kind == 1 else 4; v = b[p:p + n]; p += n
            else: raise ValueError("not a protobuf")
            if p > len(b) or not k >> 3: raise ValueError("not a protobuf")
            out.append((k >> 3, v))
        return out
    out, todo = [], [(b, 0)]
    while todo:
        b, deep = todo.pop()
        try: l = fields(b)
        except (ValueError, IndexError): continue
        d = dict(l)
        if deep and isinstance(d.get(1), int) and isinstance(d.get(4), int):
            if isinstance(d.get(18), bytes): out.append(d[4])
        elif deep < 5: todo += [(v, deep + 1) for _, v in l if isinstance(v, bytes) and len(v) > 1]
    if not out: raise ValueError("no things in it")      # another format after an update: what was known stays
    return out


# ---- the chosen looks and their package
# Arcanas that hold a weapon by a bone of their own. An ordinary one is seated on that bone (refit.py): name of its main bone, the hero's bone, its place there.
# Found on 2026-12-24 from Valve's animations: where the palm is on both, and which way the shot goes.
ABYSM = "particles/econ/items/terrorblade/terrorblade_horns_arcana/terrorblade_ambient_body_arcana_horns.vpcf"
TONES = {"5957": ((ABYSM, 15, [255.0, 45.0, 30.0], ""), (ABYSM, 16, [1.0, 0.0, 0.0], ""))}      # Terrorblade's arcana without a gem is red, on Valve's picture and in its materials, but the light around him has blue written in it: the game says red when it hangs it on
SEAT = {"19090": ("Bow1_0", "drow_arcana_weapon_0", ((1, 0, 0, 20.3), (0, 0, -1, -10.5), (0, 1, 0, 2.5), (0, 0, 0, 1)))}
COPIES = ("npc_dota_hero_monkey_king",)          # he keeps hidden copies of himself for his ult: any effect in the list of his body or of his things makes Dota crash on the way back to the menu, even one that ends at once (tried eight ways, 2026-12-25; Meepo, Arc Warden, Phantom Lancer are fine). In a match he shows only what Dota makes by itself
OWN_WEAPON = ("5810",)                           # two blades in place of a spear: Dota itself keeps other weapons out


def full_screen(b):
    """Valve's style of the loading screen, where its own picture (SCREEN) is seen instead of the logo even when the player has equipped nothing. The text keeps its length."""
    for old, new in ((b"width: 253px;height: 253px;", b"visibility: collapse;"), (b"height: 100%;visibility: collapse;overflow: clip;}", b"height: 100%;overflow: clip;}")): b = b.replace(old, new.ljust(len(old)))
    return b


def glow_of(x, k, how=""): return x.get("fxe", {}).get(f"{k}{how}", x.get("fxs", {}).get(str(k), x.get("fx", [])))      # the effects of a thing in this style; how: see styled()
def glows_of(x, k): return [*glow_of(x, k), *(e for w, l in x.get("fxe", {}).items() if str(k) in ("", w.rstrip("anpz")) for e in l)]      # wherever and whenever they are seen
def regal(d, look): return "a" if any(d["items"].get(str(i), {}).get("rar") == 7 for i, _ in look.values()) else ""      # an arcana is on: some things have other effects then
def shared(usual, glow):
    """How the effects of a thing are shown by a model that starts the `usual` ones: ({usual: what takes its place}, [those that have to be added]). A usual one that the thing has too stays. None is written into the file of a usual one: a running Dota may go on with what it has read under that name."""
    return {e: BLANK for e in dict.fromkeys(usual) if e not in glow}, [e for e in glow if e not in usual]
def paged(c, h, o):
    """Dota's own page of the hero shows more than a match does, see home()."""
    look = worn(c, h, o)[0]; how = regal(c["heroes"][h], look); return h in COPIES or any(x and glow_of(x, k, how + "p") != glow_of(x, k, how) for s, (i, k) in look.items() if not s.startswith("ability") for x in [thing(c, c["heroes"][h], i)])
def brought(x, k):      # and all others that come with it; k "": in any style
    k = str(k); of = lambda e: not k or not e or e == k; return list(dict.fromkeys([*(e if isinstance(e, str) else e[0] for e in glows_of(x, k)), *(b for _, b, e in x.get("swap", ()) if b.endswith(".vpcf") and of(e)), *(e for e, s in x.get("in", ()) if of(s))]))


def closure(whole, roots):
    """The files of these effects. An effect is made of many; those from other folders are shared with other things and stay."""
    near = tuple({r.rpartition("/")[0] + "/" for r in roots}); todo = [r + "_c" for r in roots]; done = set()
    while todo:
        p = todo.pop()
        if p in done or p not in whole or not p.startswith(near): continue
        done.add(p); todo += [k + "_c" for k in whole.asks(p) if k.endswith(".vpcf")]
    return done


def dressed(x, k, fit={}, night=False):
    """The model of a thing in this style, as plan() writes it: "file", "file@number of its colours". night: the other one that Night Stalker wears at night."""
    m = x["m"] if isinstance(x["m"], dict) else dict(enumerate(x["m"])); model = m.get(str(k)) or next(iter(m.values()), None); n = x.get("skin", {}).get(str(k)); show = ",".join(f"{g}={v}" for g, v in sorted(x.get("show", {}).get(str(k), {}).items()))
    if night and x.get("night"): model = x["night"]
    return model and fit.get(model, model) + (f"@{n}" if n else "") + (f"%{show}" if show else "")


def fits(F, look):
    fit = {}
    for i, k in look.values():
        for a, b in [p for e in (str(k), "") for p in F.get(str(i), {}).get("fit", {}).get(e, {}).items()]: fit.setdefault(a, b)      # an arcana has its own cut of every bow, cape and quiver
    return fit


AURA = ("hero_base", "persona_selector")      # these bring another glow of the hero himself
NONE = {"m": [], "fx": [], "swap": []}


def thing(c, d, i): return NONE if not i else c["files"].get(str(i)) if str(i) in d["items"] or i in d.get("parts", {}).values() else None      # 0 = nothing to see here; None: gone after a patch


def worn(c, h, o):
    """({slot: [item, style]} of the active look, {part of a persona: the usual slot that carries it}). Under a persona the usual things are not on the hero: their files get the parts of the persona, the files that are left are hidden."""
    d = c["heroes"].get(h); look = o["looks"][o["active"]] if d else {}
    if str(look.get("persona_selector", [0])[0]) not in (d or {}).get("items", ()): return {s: v for s, v in look.items() if not s.endswith(PART)}, {}
    parts = {**{s: [i, 0] for s, i in d["parts"].items()}, **{s: v for s, v in look.items() if s.endswith(PART) and thing(c, d, v[0])}}; at = {}
    free = [s for s, b in d["slots"].items() if s not in OWN and not s.endswith(PART) and c["files"][str(b["id"])]["m"]]
    out = {s: v for s, v in look.items() if s in OWN and s not in ("hero_base", "disguise", "taunt") and not s.endswith(PART)}
    for s, v in sorted(parts.items(), key=lambda t: t[0].removesuffix(PART) not in free):      # each to its own place first
        p = s.removesuffix(PART); p = s if not thing(c, d, v[0])["m"] or not free else p if p in free else free[0]; out[p] = v; at[s] = p
        if p in free: free.remove(p)
    return {**{s: v for s, v in out.items() if s.endswith(PART)}, **{s: v for s, v in out.items() if not s.endswith(PART)}, **{s: [0, 0] for s in free}}, at


def plan(c, st, page=""):
    """{file in the game to replace: file to put there} for the active looks. page: "p" for home(). Names come only from the catalogue, never from a request."""
    out, notes = {}, []
    def put(target, source):
        if target != source: out.setdefault(target + "_c", source + "_c" if source != BLANK else BLANK)
    F = c["files"]; none = NONE
    for h, o in st["heroes"].items():
        d = c["heroes"].get(h); look = worn(c, h, o)[0] if d else {}; fit = fits(F, look)
        arcana = str(look.get("hero_base", [0])[0]); alone = arcana in OWN_WEAPON and "weapon" in look and not any(m in fit for m in F.get(str(look["weapon"][0]), none)["m"].values())
        for slot, base in d["slots"].items() if fit else ():
            if slot not in look or slot == "weapon" and alone:
                for m in (F.get(str(base["id"])) or none)["m"]: put(m, fit.get(m, m))
        later = []                                                # an arcana leaves some effects to any other thing that has its own
        for slot, (i, k) in look.items():
            if slot == "weapon" and alone: continue
            x, base = thing(c, d, i), d["slots"].get(slot) or slot.endswith(PART) and {"id": 0}
            if not x or not base: notes.append(i); continue          # gone after a patch: the default stays
            model = dressed(x, k, fit); std = none if slot.endswith(PART) else F.get(str(base["id"])) or none; own = F.get(str(o.get("own", {}).get(slot)))
            if slot in AURA: std = {"m": [], "fx": c.get("glow", {}).get(h, [])}
            for m in std["m"][1:2] if model and x.get("night") else (): put(m, dressed(x, k, fit, True))      # the second model of a usual thing
            for m in std["m"] + (list(own["m"].values()) if own else []) if model or slot not in OWN else (): put(m, f"{m}@hide" if not model else f"{model}#{arcana}" if slot == "weapon" and arcana in SEAT and model.partition("@")[0] not in fit.values() else model)
            glow = glow_of(x, k, regal(d, look) + page * (not slot.startswith("ability")))      # a slot without a model in the game: Skins.graft()
            for w in [std["fx"]] + ([own["fx"]] if own else []):
                for fx, new in shared(w, glow)[0].items(): put(fx, new)
            for a, b, e in x["swap"]:
                if e in ("", str(k)) and not SHARED.match(a): later.append((a, b)) if a in x.get("low", ()) else put(a, b)
        for a, b in later: put(a, b)
        for i, k in look.values() if d else ():              # an arcana paints the hero under it too
            x = F.get(str(i), none); n = x.get("body", {}).get(str(k), x.get("body", {}).get("")); t = d["model"] + "_c"; now = out.get(t, t).removesuffix("_c")
            if n and str(i) in d["items"] and "@" not in now: out[t] = f"{now}@{n}_c"
        if not look or not d: continue
        worn_ = [*look.values(), *([b["id"], 0] for s, b in d["slots"].items() if s not in look and b["id"])]; of = lambda key: [l[:-1] for i, k in worn_ for l in F.get(str(i), none).get(key, ()) if l[-1] in ("", str(k))]
        then = {**{a: b for a, b in of("swap") if a.endswith(".vpcf")}, **{a: b for a, b in of("mix")}}      # what one thing brings another may change once more: the arcana's second style its bowstring, or there is a third effect for both together
        def last(e):
            seen = {e}
            while (n := then.get(e)) and n not in seen: seen.add(n); e = n
            return e
        for a, b in of("mix"): put(a, last(b))
        for t, s in list(out.items()):
            if s.endswith(".vpcf_c") and s != BLANK and (e := last(s.removesuffix("_c")) + "_c") != t: out[t] = e
        parts = collections.defaultdict(dict)
        for m, g, v in of("grp"): parts[m][g] = v
        for t in {d["model"] + "_c": 0, **out}:
            if (now := out.get(t, t)).endswith(".vmdl_c") or "@" in now or "#" in now:
                if want := parts.get(raw(now).removesuffix("_c")): out[t] = f"{now.removesuffix('_c')}%{','.join(f'{g}={v}' for g, v in sorted(want.items()))}_c"
    w = st["world"]
    for kind in ("courier", "ward"):
        i = w.get(kind); x = F.get(str(i)); base = next((F[k] for k, v in c["world"][kind].items() if v["base"]), None)
        if not i or not x or not base: continue
        for shown in filter(None, (base, F.get(str(st.get("mine", {}).get(kind))))):          # the default one and the one the player has equipped
            for part, target in shown.items():
                src = x.get(part) or x.get(part.replace("/dire", "/radiant")) or next(iter(x.values()), None)
                if src: put(raw(target).removesuffix("_c"), src)
    if (i := str(w.get("courier") or "")) in F: around = c.get("auras", {}); keep = {e for l in around.get(i, {}).values() for e in l}; [put(e, BLANK) for l in around.get(str(st.get("mine", {}).get("courier")), {}).values() for e in l if e not in keep]      # what flies around the equipped one belongs to a body that is gone
    for kind, i in w.items():
        new = F.get(str(i), {}).get("swap", ())
        for a, b, e in new if i else ():
            if e in ("", "0"): put(a, b)
        there = {a: b for a, b, e in new if e in ("", "0")}
        for a, b, e in F.get(str(st.get("mine", {}).get(kind)), {}).get("swap", ()) if i else ():
            if e in ("", "0") and NOTHING != b: put(b, there.get(a, a))              # what the player has equipped is shown instead of the usual one
        for j in c["world"][kind] if kind in ("teleport", "blink") and there else ():      # nobody can tell which effect the player has from an event: the chosen one stands in for each of them
            for a, b, e in F.get(j, {}).get("swap", ()) if j != str(i) else ():
                if e in ("", "0") and a in there and b not in there.values(): put(b, there[a])
    return out, notes


HIDDEN = "nothing.vmdl_c"


def dark_of(whole, model): return [m] if (m := model.replace(".vmdl", "_night.vmdl_c")) in whole else []      # Night Stalker has another body at night


def ways_of(f): return {*((f.get("m") or {}).values() if isinstance(f.get("m"), dict) else f.get("m") or ()), *filter(None, [f.get("night")])}
def all_of(f): return {*ways_of(f), *f.get("plus", ()), *(e for l in (f.get("fx", ()), *f.get("fxs", {}).values(), *f.get("fxe", {}).values()) for e in l), *(b for _, b, _ in f.get("swap", ()))}      # every file of a thing, in any style


def others(c, st):
    """{file of another thing for a place that the look fills: the usual file of that place, whose new contents it gets; BLANK or HIDDEN when there is none}. The player may really have any of them on, and a file belongs to a thing.
    Files that a thing in a place outside the look needs too stay as they are."""
    F, out, full = c["files"], {}, set()
    def places():
        used = collections.defaultdict(set)
        for h, d in c["heroes"].items():
            for slot, i in [(x["slot"], i) for i, x in d["items"].items()] + [(s, str(b["id"])) for s, b in d["slots"].items()]:
                for p in all_of(F.get(i, NONE)): used[p].add((h, slot))
        return dict(used)
    def of(h, o):
        d, out, full = c["heroes"].get(h), {}, set()
        for slot, (i, _) in worn(c, h, o)[0].items() if d else ():
            if slot.endswith(PART) or slot.startswith("taunt") or slot not in d["slots"]: continue
            std = F.get(str(d["slots"][slot]["id"])) or NONE; full.add((h, slot))
            for x, thing_ in d["items"].items():
                f = F[x]
                if thing_["slot"] != slot or slot in OWN and x == str(i): continue      # a body that the player really has is right by itself
                for m in ways_of(f): out.setdefault(m, (std["m"][1:2] * (m == f.get("night")) or std["m"][:1] or [HIDDEN])[0])
                for m in f.get("plus", ()): out.setdefault(m, HIDDEN)
                for l in (f.get("fx", ()), *f.get("fxs", {}).values(), *f.get("fxe", {}).values()):
                    for n, e in enumerate(l): out.setdefault(e, std["fx"][n] if n < len(std["fx"]) else BLANK)
                for a, b, _ in f.get("swap", ()): out.setdefault(b, a)
        return out, full
    used, was = fact(c, "places", places), fact(c, "others", dict); now = {}
    for h, o in st["heroes"].items():
        key = h, json.dumps(o); a, b = now[key] = was.get(key) or of(h, o); full |= b
        for k, v in a.items(): out.setdefault(k, v)
    was.clear(); was.update(now)      # the heroes who have not changed since the last time
    end = lambda p: p if p in (BLANK, HIDDEN) else p + "_c"
    return {t + "_c": end(p) for t, p in out.items() if t != p and used.get(t, full) <= full and t.rpartition(".")[2] == end(p).rpartition(".")[2].removesuffix("_c")}


def line(f):
    """(what a line of an announcer or a piece of music is for, which take it is) from the name of its file."""
    t = [w for w in re.sub(r"\.vsnd_c$", "", f).lower().replace("firstblood", "1stblood").replace("first_blood", "1stblood").split("_") if w not in ("announcer", "ann", "killing", "kill", "dlc")]; n = 1
    if len(t) > 1 and t[-1].isdigit(): n = int(t.pop())
    return tuple(t), n


def voices(files, base, new):
    """{file: file to put there} for a pack of sounds. Lines that a pack does not have stay as they were: better the usual voice than silence."""
    old, want = [[f[len(d) + 1:] for f in files if f.startswith(d + "/")] for d in (base, new)]; have = set(want); by = collections.defaultdict(list); words = {f: line(f.rsplit("/", 1)[-1])[0] for f in want}
    while want:                                                      # every name starts with the name of the pack
        top, n = collections.Counter(w[:1] for w in words.values()).most_common(1)[0]
        if not top or n <= .6 * len(want): break
        words = {f: w[1:] if w[:1] == top else w for f, w in words.items()}
    for f in sorted(want): by[words[f]].append(f)
    out = {}
    for f in old:
        w, n = line(f.rsplit("/", 1)[-1]); l = [x for x in by.get(w, ()) if x.rpartition("/")[0] == f.rpartition("/")[0]] or by.get(w); src = f if f in have else l[(n - 1) % len(l)] if l else None
        if src: out[f"{base}/{f}"] = f"{new}/{src}"
    return out


MISTAKES = (ValueError, KeyError, IndexError, StopIteration, AttributeError, struct.error)
def raw(source): return re.sub(r"[@#%].*", "_c", source)      # the game's file behind a source of plan()


class Shelf(Pak):
    """Made files that wait on the disk; read like a package."""
    def __init__(self, at): self.at, self.index = at, {}

    def put(self, b):
        """Returns what stands for b in {path: contents}."""
        n = str(len(self.index)); self.index[n] = (0, 0, len(b), b"", zlib.crc32(b))
        with open(os.path.join(self.at, n), "wb") as f: f.write(b)
        return self, n

    def place(self, p): return os.path.join(self.at, p), 0

    def read(self, p, at=0, most=None):
        with open(os.path.join(self.at, p), "rb") as f: f.seek(at); return f.read() if most is None else f.read(most)


def told(kind, **kw):
    """A line for the log; serve.py puts its own writer here. Names of files and heroes only."""


BALL = ("models/heroes/wisp/wisp.vmdl",)                             # Io: his things are bodies of their own, with the same points and animations. Joined into the usual one they were not drawn (seen 2026-12-25)

class Skins:
    """What the player has chosen. Every change is written at once; the package is made only by apply()."""
    said = set(); _note = None; page = ""; loops = {}      # what the log has already; see unloop()
    @property
    def note(self): return self._note
    @note.setter
    def note(self, v):
        self._note = v
        if v and v not in self.said and len(self.said) < 500: self.said.add(v); told("skins_note", m=str(v)[:300])

    def __init__(self, path=STATE, cat=None, out=None):
        self.path, self.cat, self.lock = path, cat, threading.RLock(); self.out = out or f"{GAME}/dota_{TONGUE}/{PAK}"
        self.fixed = cat is not None; self.seen = 0; self.pics = PICTURES; self.busy = self.error = False; self.todo, self.took, self.top = [], {}, 0; self.packs = {}; self.kept = self.shelf = self.soon = self.built = self.share = None; self.making, self.shop = threading.RLock(), os.path.dirname(path) + "/looks"; self.homes = 0, 0; self.homing = threading.Lock(); self.trial, self.known, self.tries = threading.Lock(), {}, int(time.time() / 2) % 65000; self.st = self.load(); self.mark()

    def load(self):
        for p in (self.path, self.path + ".bak"):
            try:
                with open(p) as f: d = json.load(f)
                if d.get("format") == 1: return d
            except (OSError, ValueError): pass
        return {"format": 1, "on": True, "heroes": {}, "world": {}, "applied": None}

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if os.path.exists(self.path): os.replace(self.path, self.path + ".bak")
        with open(self.path + ".tmp", "w") as f: json.dump(self.st, f, ensure_ascii=False, indent=1)
        os.replace(self.path + ".tmp", self.path)

    def c(self):
        """The catalogue, read again when the installer or minify-repatch.sh has made a new one. Never made here: that takes more memory than the service may use."""
        if self.fixed: return self.cat
        with self.lock:
            t = os.stat(CATALOG).st_mtime if os.path.exists(CATALOG) else 0
            if self.cat is None or t != self.seen: self.cat = catalog(False); self.seen = os.stat(CATALOG).st_mtime
            return self.cat

    def hero(self, n): return next((h for h, d in self.c()["heroes"].items() if d["id"] == n), None)

    def of(self, h): return self.st["heroes"].get(h) or {"active": 0, "looks": [{}, {}, {}], "own": {}}

    def slots(self, h): return [s for s in SLOTS if s in self.c()["heroes"][h]["slots"]]

    def get(self, h, k, what):
        """One number about slot k: 0 = the default item."""
        s = self.slots(h); o = self.of(h)
        if not 0 <= k < len(s): return 0
        if what == "now": return self.now(h, s[k])
        return o["own"].get(s[k], 0) if what == "own" else o["looks"][o["active"]].get(s[k], (0, 0))[what == "style"]

    def now(self, h, slot):
        """Whose file stands in for the default item in the installed packages: 0 nobody's, 1 this program's, 2 another mod's (pak66)."""
        d = self.c()["heroes"][h]["slots"].get(slot); files = [m + "_c" for m in self.c()["files"].get(str(d["id"]), {}).get("m", ())] if d else []
        for n, p in ((1, self.out), (2, os.path.join(os.path.dirname(self.out), "pak66_dir.vpk"))):
            if os.path.exists(p + ".new"): p += ".new"
            try: t = os.stat(p).st_mtime
            except OSError: continue
            if self.packs.get(p, (0,))[0] != t: self.packs[p] = (t, set(Pak(p).index))
            if any(f in self.packs[p][1] for f in files): return n
        return 0

    def text(self, h):
        """The active look as text for the clipboard, and back."""
        o = self.of(h); return json.dumps({"gem-look": 1, "hero": h, "items": o["looks"][o["active"]]}, separators=(",", ":"))

    def paste(self, text):
        """Puts on a look from text; returns the hero's number, 0 when the text is something else. Unknown items are left out by wear()."""
        try: d = json.loads(text[:4000]); h, it = d["hero"], d["items"]; assert d["gem-look"] == 1 and h in self.c()["heroes"]
        except (ValueError, KeyError, TypeError, AssertionError): return 0
        one = lambda v: ".".join(map(str, v)) if isinstance(v, list) and len(v) == 2 and all(isinstance(y, int) for y in v) else "0"
        self.wear(h, ",".join(one(it.get(s)) if isinstance(it, dict) else "0" for s in self.slots(h))); return self.c()["heroes"][h]["id"]

    def star(self, h, i):
        if str(i) not in self.c()["heroes"][h]["items"]: return
        with self.lock:
            l = self.st.setdefault("stars", {}).setdefault(h, []); l.remove(i) if i in l else l.append(i); self.save()

    def wear(self, h, text):
        """The whole active look at once ("id.style,id.style,.." by slots, 0 = default): repeating a request changes nothing."""
        s, items, new = self.slots(h), self.c()["heroes"][h]["items"], {}
        for slot, t in zip(s, text.split(",")):
            i, _, k = t.partition(".")
            if i in items and items[i]["slot"] == slot: new[slot] = [int(i), int(k) if k.isdigit() and int(k) in [y[0] for y in items[i]["styles"]] else items[i]["styles"][0][0]]
        with self.lock:
            o = self.st["heroes"].setdefault(h, self.of(h)); o["looks"][o["active"]] = new; self.save()

    def switch(self, h, n):
        with self.lock: self.st["heroes"].setdefault(h, self.of(h))["active"] = max(0, min(2, n)); self.save()

    def own(self, h, i):
        """The item the player really wears in this slot: its files are replaced too, or the chosen one would not be seen."""
        x = self.c()["heroes"][h]["items"].get(str(i))
        if not x: return
        with self.lock:
            o = self.st["heroes"].setdefault(h, self.of(h)); same = o["own"].get(x["slot"]) == i
            if same: del o["own"][x["slot"]]
            else: o["own"][x["slot"]] = i
            self.save()

    def world(self, kind, i=None):
        if i is not None and kind in WORLD and (i == 0 or str(i) in self.c()["world"][kind]):
            with self.lock: self.st["world"][kind] = i; self.save()
        return self.st["world"].get(kind, 0)

    def mine(self, kind, i=None):
        """The courier, ward or terrain the player has equipped in Dota: the chosen one has to replace it too. A second request with the same one clears the mark."""
        d = self.st.setdefault("mine", {})
        if i is not None and kind in WORLD and str(i) in self.c()["world"][kind]:
            with self.lock: d[kind] = 0 if d.get(kind) == i else i; self.save()
        return d.get(kind, 0)

    def switch_on(self, v):
        with self.lock: self.st["on"] = bool(v); self.save()

    def kind_of(self, i): return next((k for k in GEMMED if str(i) in self.c()["world"][k] and str(i) != "0"), None)

    def jewel(self, h, i):
        """What can be put into the thing `i` of a hero, or of the courier when h is None: [(name of the part, its values, how much one step counts in the number)]."""
        g = self.c()["gems"]; colour = [x[2] for x in g["colour"]] + self.st.get("colours", [])
        if h:
            d = self.c()["heroes"][h]; worn = d["items"].get(str(i), {}).get("slot"); slot = worn or next((s for s, b in d["slots"].items() if i and b["id"] == i), None)
            if not slot: raise ValueError("unknown item")
            return [("colour", colour, 1), ("dance", [x[2] for x in g["dance"] if x[:2] == [h, slot]], 64), ("rare", [x[2] for x in g["rare"]] if self.c().get("gem", {}).get(str(i), 0) & 4 and h not in COPIES else [], 4096)]
        kind = self.kind_of(i)
        if kind: return [("colour", colour, 1), ("trail", [x[2] for x in g["trail"]] if kind == "courier" else [], 64)]
        raise ValueError("unknown item")

    def own_colour(self, rgb):
        """The player's own colour "rrggbb" -> its number in a gem, 1.. as for Valve's; 0 when there is no room. Numbers never move: a colour that nothing uses gives its place to a new one."""
        if not re.fullmatch(r"[0-9a-f]{6}", rgb := rgb.lower()): raise ValueError("not a colour")
        c, base = "#" + rgb, [x[2] for x in self.c()["gems"]["colour"]]
        with self.lock:
            l = self.st.setdefault("colours", [])
            if c not in base + l:
                used = json.dumps([self.st.get("gems"), self.st.get("favs")]); free = next((k for k, x in enumerate(l) if x not in used), None)
                if len(base) + len(l) < 63: l.append(c)
                elif free is None: return 0
                else: l[free] = c
                self.save()
            return (base + l).index(c) + 1

    def gems_of(self, h, i, v): return {k: l[v // m % 64 - 1] for k, l, m in self.jewel(h, i) if 0 < v // m % 64 <= len(l)}

    def gem(self, h, i, v=None):
        """The gems in a thing as one number: colour + 64 x (animation or, for a courier, effect) + 4096 x rare effect; 0 in a part means nothing."""
        kind = h or self.kind_of(i) or "courier"; now = self.st.get("gems", {}).get(kind, {}).get(str(i), {})
        if v is not None:
            now = self.gems_of(h, i, v)
            with self.lock:
                own = self.st.setdefault("gems", {}).setdefault(kind, {}); own.pop(str(i), None)
                if now: own[str(i)] = now
                if not own: del self.st["gems"][kind]
                self.save()
        return self.code(h, i, now)

    def code(self, h, i, now): return sum(m * (l.index(now[k]) + 1) for k, l, m in self.jewel(h, i) if now.get(k) in l)

    def fav(self, h, w, text):
        """Saves ("add") or forgets ("del") a whole look, "id.style.gem,.." by slots. Repeating a request changes nothing."""
        items, new = self.c()["heroes"][h]["items"], {}
        for slot, t in zip(self.slots(h), text.split(",")):
            i, k, v = ([int(x) if x.isdigit() else 0 for x in t.split(".")] + [0, 0])[:3]
            if str(i) not in items or items[str(i)]["slot"] != slot: continue
            new[slot] = [i, k, self.gems_of(h, i, v)]
        with self.lock:
            l = self.st.setdefault("favs", {}).setdefault(h, [])
            if w == "add" and new and new not in l: l.append(new)
            elif w == "del" and new in l: l.remove(new)
            self.save()

    def favs(self, h, n=None, k=0, what=None):
        """How many looks are saved; or the thing in slot k of the look n; or its style + 32 x colour of its gem ("more"); or the rest of its gems ("rest")."""
        l = self.st.get("favs", {}).get(h, [])
        if n is None: return len(l)
        s = self.slots(h); i, style, g = l[n].get(s[k], (0, 0, {})) if 0 <= n < len(l) and 0 <= k < len(s) else (0, 0, {})
        if str(i) not in self.c()["heroes"][h]["items"]: return 0
        v = self.code(h, i, g); return style + 32 * (v % 64) if what == "more" else v // 64 if what == "rest" else i

    def set_gems(self):
        """[(hero or "courier", slot, item, its gems)] of the things that are on now, the usual ones too."""
        out = []
        for h, own in self.st.get("gems", {}).items():
            if h in GEMMED:
                l = self.c()["world"][h]; i = str(self.st["world"].get(h) or next((k for k, x in l.items() if x["base"]), 0)); out += [(h, h, i, own[i])] if i in own and i in l else []; continue
            d = self.c()["heroes"].get(h); o = self.of(h)
            on = o["looks"][o["active"]].get("persona_selector")
            for s, b in d["slots"].items() if d else ():
                if s.endswith(PART) if not on else s not in OWN and not s.endswith(PART) or s in ("hero_base", "disguise", "taunt"): continue      # the persona and the usual hero are never seen together
                i = str(o["looks"][o["active"]].get(s, [b["id"]])[0]); out += [(h, s, i, own[i])] if i in own else []
        return out

    def equips(self):
        """Which courier, ward, cursors.. the player has equipped in Dota: the chosen one has to stand in for exactly these. Read again when Dota has written its list anew (at its end); what is marked by hand stays where the list says nothing."""
        l = glob.glob(f"{GAME}/dota/cache_*_1.soc"); f = max(l, key=os.path.getmtime, default=None); at = f and os.path.getmtime(f)
        if not f or at == getattr(self, "worn_at", 0): return
        self.worn_at = at
        try: have = {str(i) for i in equipped(open(f, "rb").read())}
        except (OSError, ValueError) as e: return told("equipped_failed", err=repr(e)[:200])
        with self.lock:
            mine = self.st.setdefault("mine", {}); was = dict(mine)
            for k, l in self.c()["world"].items():
                if i := next((i for i in l if i in have and not l[i]["base"]), None): mine[k] = int(i)      # shortcut: one of each kind, with Dota's shuffle on the others keep their look
                elif k in ("courier", "ward", "terrain"): mine[k] = 0
            if {k: v for k, v in mine.items() if v} != {k: v for k, v in was.items() if v}: self.save(); told("equipped", **{k: v for k, v in mine.items() if v})

    def wanted(self):
        """What the game should show, item by item: the number of differences from the last package is the number on the button."""
        if not self.fixed: self.equips()
        if not self.st["on"]: return {}
        d = {f"{h}/{s}": [*v, o.get("own", {}).get(s, 0)] for h, o in self.st["heroes"].items() for s, v in o["looks"][o["active"]].items()}
        d = {**d, **{"world/" + k: [i, self.st.get("mine", {}).get(k, 0)] for k, i in self.st["world"].items() if i and not self.c()["world"][k].get(str(i), {}).get("base")}}
        for h, s, i, g in self.set_gems(): k = f"world/{h}" if h in GEMMED else f"{h}/{s}"; d[k] = [*d.get(k, [int(i), 0, 0]), g]
        return d

    def pending(self):
        a, b = self.wanted(), self.st["applied"] or {}
        return sum(a.get(k) != b.get(k) for k in {**a, **b})

    def number(self):
        """For the mod: pending changes (up to 199) + 200 x state: 0 rest, 1 preparing, 2 error."""
        return min(199, self.pending()) + 200 * (1 if self.busy else 2 if self.error else 0)

    def heroes_with(self): return [d["id"] for h, d in self.c()["heroes"].items() if self.of(h)["looks"][self.of(h)["active"]]]

    def apply(self):
        """Makes the package and returns the number of files. A Dota that is running keeps the package of its start; the next match and the next demo show the new one all the same, see at_once()."""
        with contextlib.suppress(Exception), self.lock: self.begin([self.name(st) for st in self.parts() if not self.ready(self.c(), st)])      # before the wait: ahead() may be making the first of them right now
        with self.making, self.lock:      # in this order, as ahead() does it
            self.busy, self.error = True, False; began = time.time(); steps = [began]
            try:
                c, want = self.c(), self.wanted(); new, done = 0, []
                for st in self.parts():
                    if not self.ready(c, st): new += 1; self.go(self.name(st))
                    done.append(self.made_part(c, st))
                steps.append(time.time()); self.go("match")
                files = self.gathered(done)
                ready = self.built and self.built[0] == self.like(c); more, maps, later = self.built[1:] if ready else self.build(c, files, want); self.built = None; steps.append(time.time()); self.go("write")
                self.over(more); [f() for f in later]; self.st.update(maps); self.cursor(*want.get("world/cursor", [0]))
                self.st["applied"] = want; self.save(); self.tidy({pak.path for pak, _ in done}); told("skins_apply", ms=round(1000 * (time.time() - began)), heroes=len(done), made=new, files=len(files), at_once=len(more), steps=[round(b - a, 1) for a, b in zip(steps, [*steps[1:], time.time()])]); return len(files)      # steps: the pieces, what a match has to show, the packages
            except Exception as e: self.error = True; told("skins_apply_failed", ms=round(1000 * (time.time() - began)), err=repr(e)[:300]); raise
            finally:
                if self.todo and not self.error: self.go(None)
                self.busy, self.todo = False, []

    def build(self, c, files, want):
        """All packages for {file: contents}, beside the ones that Dota has: (the names of what a match has to show, what to remember of the maps, [what puts them in place])."""
        one = copy.copy(self); one.st, one.cat, one.fixed, later = {**self.st}, c, True, []; more = one.at_once(files, bool(want)); more.update(one.for_all(c, files) if more else {}); self._note = one._note; self.go("write")
        if not files and os.path.exists(self.out): later.append(functools.partial(settle, self.out))
        with concurrent.futures.ThreadPoolExecutor(3) as e:      # side by side: most of it is waiting for the disk
            for f in [*([e.submit(pack, files, self.out, later=later)] if files else ()), e.submit(one.demo, more, later), e.submit(one.terrain, *want.get("world/terrain", [0, 0]), more, later)]: f.result()
        return set(more), {k: one.st[k] for k in ("maps", "maps of", "lowpoly of") if k in one.st}, later

    def like(self, c):
        """What the packages of build() depend on."""
        when = lambda p: (lambda s: [s.st_mtime_ns, s.st_size])(os.stat(p)) if os.path.exists(p) else 0; at = os.path.dirname(self.out) + "/maps"
        return json.dumps([[self.kept_at(c, st) for st in self.parts()], self.wanted(), *(self.st.get(k) for k in ("on", "heroes", "mine", "maps", "maps of", "lowpoly", "lowpoly of")), signature(), *map(when, (self.path + ".start", self.out, self.addon(), *(f"{at}/{t}.vpk" for t in self.st.get("maps") or ())))])

    def gathered(self, done):
        """{file: where it lies} of the finished pieces; their effects on the heroes go to self.gates."""
        files, self.gates = {}, {}
        for pak, gates in done:
            self.gates.update(gates)
            for p in pak.index: files.setdefault(p, (pak, p))
        return files

    def name(self, st): return next(iter(st["heroes"] or [h for h in st["gems"] if h not in GEMMED]), "world")

    def begin(self, heroes):
        """The steps of one apply(): [what, began, ended]. The first one starts at once."""
        self.top, self.todo = 0, [[w, None, None] for w in (*heroes, "match", "write")]; self.go(self.todo[0][0])

    def go(self, what):
        now = time.time()
        for s in self.todo:
            if s[0] == what: s[1] = s[1] or now
            elif s[1] and not s[2]:
                s[2] = now
                if s[0] in ("match", "write") and s[2] - s[1] > .1: self.took[s[0]] = now - s[1]      # less: it had been made ahead

    def progress(self):
        """(percent, seconds left, the hero being made or "match", "write"). Judged by how long each step took the last time; a hero never made yet by the others."""
        known = [v for k, v in self.took.items() if k not in ("match", "write")]; first = {"match": .8, "write": .7}; usual = lambda w: self.took.get(w) or first.get(w) or (sum(known) / len(known) if known else 1.5)
        todo, now = [*self.todo], time.time(); real = sum((b or now) - a for _, a, b in todo if a); hoped = sum(usual(w) if b else min(usual(w), now - a) for w, a, b in todo if a)
        slow = min(4, max(1, real / hoped)) if hoped > .3 else 1; done = left = 0; what = None      # a cold disk after a restart: the rest will be as slow as what is done
        for w, a, b in todo:
            u = usual(w) * slow
            if b: done += b - a
            elif a: x = now - a; done += x; left += max(u, x / .9) - x; what = w
            else: left += u
        self.top = max(self.top, int(100 * done / (done + left)) if what else 0); return self.top, min(99, math.ceil(left)), what

    def parts(self):
        """The choices cut into pieces that do not touch each other: one for each hero who shows something, and the rest (courier, wards, announcers, the menu)."""
        st = json.loads(json.dumps({k: self.st.get(k) or {} for k in ("heroes", "gems", "world", "mine")})) if self.st["on"] else dict(heroes={}, gems={}, world={}, mine={})
        with_gems = {h for h, *_ in self.set_gems()} if self.st["on"] else set(); one = lambda h: {"on": True, "applied": {}, "world": {}, "mine": {}, "heroes": {h: {**o, "active": 0, "looks": [o["looks"][o["active"]]]}} if (o := st["heroes"].get(h)) else {}, "gems": {h: g} if (g := st["gems"].get(h)) else {}}
        return [one(h) for h in dict.fromkeys([*st["heroes"], *sorted(with_gems)]) if h not in GEMMED and (h in with_gems or (o := st["heroes"].get(h)) and o["looks"][o["active"]])] + [{"on": True, "applied": {}, "world": st["world"], "mine": st["mine"], "heroes": {}, "gems": {k: g for k, g in st["gems"].items() if k in GEMMED}}]

    def kept_at(self, c, st):
        key = hashlib.sha1(json.dumps([c.get("sig") or zlib.crc32(json.dumps(c).encode()), CODE, GAME, st, *filter(None, [self.page])], sort_keys=True).encode()).hexdigest()[:20]; return f"{self.shop}/{next(iter(st['heroes'] or [h for h in st['gems'] if h not in GEMMED]), 'world')}-{key}.vpk"

    def made_part(self, c, st):
        """(package with the finished files of one of parts(), {hero: what his body carries}). Made once and kept, so "Apply" makes only what has changed."""
        out = self.kept_at(c, st); h = os.path.basename(out).partition("-")[0]
        with self.making:
            if not os.path.exists(out):
                began = time.time(); gc.disable()      # its walks over a million values take a tenth of the time; nothing here points in circles
                one = copy.copy(self); one.st, one.cat, one.fixed, one.shelf, one.gates, one.alone = st, c, True, None, {}, h != "world"; files, swaps, want = {}, plan(c, st, self.page)[0], one.wanted(); all_ = [v for v in VOICE if f"world/{v}" in want]
                try:
                    base = tuple({f"{d}/" for v in all_ for d in (VOICE[v], c["files"][str(want[f"world/{v}"][0])]["voice"])}); list_ = Pak(GAME + "/dota/pak01_dir.vpk", lazy=True).index if all_ else None; names = [p for e in list_.places for p in list_.under(base, e)] if all_ else ()
                    for v in all_: swaps.update(voices(names, VOICE[v], c["files"][str(want[f"world/{v}"][0])]["voice"]))
                    files = one.fetch(swaps); one.finish(c, swaps, files, self.game())
                    if want.get("world/loading"): css = Pak(GAME + "/dota/pak01_dir.vpk", STYLES); files.update({f: full_screen(css.read(f)) for f in STYLES})
                    pack({**files, "gates.json": json.dumps(one.gates).encode()}, out); self._note = one._note or self._note; self.took[h] = time.time() - began; told("skins_piece", hero=h, ms=round(1000 * (time.time() - began)), files=len(files), mb=round(os.path.getsize(out) / 1e6, 1))
                finally:
                    gc.enable()
                    if one.shelf: one.shelf.cleanup()
            if time.time() - os.path.getmtime(out) > 3600: os.utime(out)      # for tidy()
            pak = opened(out)
            if "gates.json" in pak.index: pak.gates = json.loads(pak.read("gates.json")); del pak.index["gates.json"]
            return pak, pak.gates

    def ready(self, c, st): return os.path.exists(self.kept_at(c, st))

    def ahead(self):
        """The player has changed something: the pieces are made while he is still choosing, a quarter of a second after his last click."""
        if self.soon: self.soon.cancel()
        def work():
            try:
                with self.lock: c, l = self.c(), self.parts()
                for st in l:
                    if self.soon is not t: return      # chosen anew
                    if not self.ready(c, st): self.made_part(c, st)
                time.sleep(.6)      # he has stopped choosing: the packages too, so that "Apply" only puts them in place
                if self.share is None: self.share = shares(os.path.dirname(self.out))
                with self.making:
                    with self.lock: one = copy.copy(self); one.st = json.loads(json.dumps(self.st)); one.todo = []; key = self.like(c)
                    if self.soon is not t or not self.share or self.built and self.built[0] == key or not one.pending() or not all(one.ready(c, st) for st in l): return
                    self.built = None; made = one.build(c, one.gathered([one.made_part(c, st) for st in one.parts()]), one.wanted())
                    with self.lock: self.built = (key, *made) if self.like(c) == key else None; self._note = one._note or self._note
            except Exception as e: self.note = f"ahead: {e}"      # apply() meets it again and says so
        t = self.soon = threading.Timer(.25, work); t.daemon = True; t.start()

    def tidy(self, used):
        """Keeps what is in use and the newest 60 others: a look that he comes back to is ready."""
        old = sorted((f"{self.shop}/{f}" for f in os.listdir(self.shop)), key=os.path.getmtime, reverse=True)
        for f in {*OPEN} - {*used, self.out, self.addon()}: OPEN.pop(f, None)
        for f in [f for f in old if f not in used][60:]:
            try: os.remove(f)
            except OSError: pass

    def at_once(self, files, any_):
        """{file: what a match has to show} for a Dota that is running: it opens the map anew for every match, and for every demo the package of the add-on, and what is inside wins over all other packages (seen in the game, 2026-12-25).
        It still has the package of its start open, so what that one changes and the new one does not is Valve's own again. No need for all that when nothing is chosen and nothing was."""
        try: gone = set(json.load(open(self.path + ".start"))) - set(files)
        except (OSError, ValueError): gone = (set(opened(self.out).index) if os.path.exists(self.out) else set()) - set(files)
        pak = Pak(GAME + "/dota/pak01_dir.vpk", gone); back = {p: (pak, p) for p in pak.index}; return {**back, **files} if any_ or back else {}

    def for_all(self, c, files):
        """{file: contents} for whatever the player really has on: a match shows the look on it, see others(). Not in the package that the menu reads: there every thing must look like itself."""
        same, pak, out = {t: s for t, s in others(c, self.st).items() if t not in files}, self.game(), {}; same = {t: s for t, s in same.items() if t in pak}
        for h, on in self.gates.items():        # an arcana of his own carries the effects too
            d = c["heroes"][h]
            for b in {b + "_c" for i, x in d["items"].items() if x["slot"] in AURA for a, b, _ in c["files"][i].get("swap", ()) if a == d["model"]} - files.keys() - same.keys():
                try: out[b] = gems.carry(pak.read(b), on)
                except (*MISTAKES, KeyError) as e: self.note = f"{b}: {e}"
        if not same: return out
        store = self.path + ".asks"
        if not ASKED and os.path.exists(store):
            with contextlib.suppress(OSError, ValueError), open(store) as f: ASKED.update(json.load(f))
        was = len(ASKED)
        ask = lambda n, b: pak.asks(n) if b is None else (n for _, n in gems.needs(b)) if isinstance(b, bytes) else b[0].asks(b[1]); need, todo = set(), []; whole = {id(p): p for p, n in collections.Counter(b[0] for b in files.values() if not isinstance(b, bytes)).items() if n == len(p.index)}      # the pieces of which nothing is left out: what they ask for is found once
        for p in whole.values():
            if p.asked is None:
                p.asked = set()
                for n in p.index:
                    with contextlib.suppress(*MISTAKES): p.asked |= {x + "_c" for x in p.asks(n) if x.endswith((".vpcf", ".vmdl"))} if n.endswith((".vpcf_c", ".vmdl_c")) else set()
            need |= p.asked
        todo = [(n, None) for n in need if n in pak and n not in files] + [(n, b) for n, b in files.items() if n.endswith((".vpcf_c", ".vmdl_c")) and (isinstance(b, bytes) or id(b[0]) not in whole)]
        while todo:                             # what the look itself asks for by name keeps its contents
            try: new = {n + "_c" for n in ask(*todo.pop()) if n.endswith((".vpcf", ".vmdl"))} - need
            except MISTAKES: continue
            need |= new; todo += [(n, None) for n in new if n in pak and n not in files]
        if len(ASKED) > max(was, 60000): ASKED.clear()      # after many updates of Dota
        if len(ASKED) > was:
            with open(store + ".tmp", "w") as f: json.dump(ASKED, f)
            os.replace(store + ".tmp", store)
        there = {}
        if BLANK in same.values(): there[BLANK] = open(APP + "/_internal/bin/blank-files/blank.vpcf_c", "rb").read()
        if HIDDEN in same.values():
            try: there[HIDDEN] = gems.hide(pak.read(min((s for s in same.values() if s in pak and s.endswith(".vmdl_c")), key=lambda p: pak.index[p][2])))
            except MISTAKES as e: self.note = f"nothing to hide with: {e}"
        crc = lambda b: zlib.crc32(b) if isinstance(b, bytes) else b[0].index[b[1]][4]; new = {t: there.get(s) or files.get(s) or ((pak, s) if s in pak else None) for t, s in same.items() if t not in need}
        return {**out, **{t: b for t, b in new.items() if b and crc(b) != pak.index[t][4]}}

    def addon(self): return os.path.dirname(self.out) + "_addons/hero_demo/pak01_dir.vpk"

    def demo(self, more, later=None):
        """The add-on "Demo Hero" has a folder of its own for every language; Dota opens the package in it when the demo is started from the menu."""
        out = self.addon()
        if more: pack(more, out, True, later)
        elif os.path.exists(out): settle(out) if later is None else later.append(functools.partial(settle, out))

    def started(self):
        """Dota has just started: it has the newest package open. Copies of the game's maps from before an update of Dota would be another map than the server's: away with them."""
        with self.lock:
            with open(self.path + ".start", "w") as f: json.dump(list(Pak(self.out).index) if os.path.exists(self.out) else [], f)      # what it has open until it is closed, see at_once()
            if os.path.exists(self.path + ".over"): os.remove(self.path + ".over")      # what lies in the packages now is all there is
            if self.st.get("maps") and self.st.get("maps of", now := signature()) != now: self.demo({}); self.terrain(0); self.save()      # with the LowPoly map on, terrain() makes the new one here
        return self.mark()

    def game(self):
        """The list of the game's files that a thing may need. It takes a second to read and much memory to keep: it stays for a minute after the last use. Then all that finish() has left is given back too: 330 MB became 90."""
        if self.kept: self.kept[1].cancel()
        def drop():
            self.kept = None; gc.collect()
            if sys.platform == "linux": ctypes.CDLL(None).malloc_trim(0)
        pak = self.kept[0] if self.kept else Pak(GAME + "/dota/pak01_dir.vpk", at=lambda f, e: e in ("vmdl_c", "vsndevts_c", "vsnap_c") or e in ("vtex_c", "vmat_c") and not f.startswith("panorama/") or e == "vpcf_c" and f.startswith("particles/"), lazy=True)
        t = threading.Timer(60, drop); t.daemon = True; t.start(); self.kept = pak, t; return pak

    def finish(self, c, swaps, files, whole, only=None):
        """What Dota does not do by itself, because it does not know that another thing is shown: the rest of its effects, its animations and sounds, and the gems. Copies of the game's files are changed.
        only: the files that the menu shows, for live(); abilities and sounds, which it does not show, are left out."""
        menu = only is not None or self.page      # nobody dies there, and there are no copies of Monkey King: a thing carries its effects itself
        F, dances, songs, jokes = c["files"], collections.defaultdict(list), {}, {}; mistakes = MISTAKES; effects = brought if only is None else lambda f, k: [e for e in brought(f, k) if e + "_c" in only]
        def now(t): f = files.get(t); return f if isinstance(f, bytes) else f[0].read(f[1]) if f else whole.read(t)
        def edit(targets, what):
            for t in targets:
                try: b = now(t); b = what(b) if b else b; files[t] = aside(b) if len(b) > 1 << 17 else b      # Dota has a few empty files
                except mistakes as e: self.note = f"{t}: {e}"
        reach = functools.partial(closure, whole)
        greys, copies = {}, {}; self.shelf = tempfile.TemporaryDirectory(prefix="gem-", dir=os.path.dirname(self.out)); shelf, held = Shelf(self.shelf.name), 0
        def aside(b):      # what is large waits on the disk when there is much of it: the service has little memory
            nonlocal held; held += len(b); return b if held < 48 << 20 else shelf.put(b)
        def grey(name, colour=None):      # the same picture without its colours, or in the gem's, under a name of its own: other effects keep the usual one
            if (name, colour) not in greys:
                greys[name, colour] = name; new = f"materials/gem/{colour[1:] + '/' if colour else ''}{gems.number(name):016x}.vtex"
                try:
                    e = whole.index[name + "_c"]; key = e[4], e[2] + len(e[3])
                    if HUED.get(key) is not False:
                        b = gems.grey(whole.read(name + "_c"), rgb(colour) if colour else None, key in HUED); HUED[key] = b is not None
                        if b: files[new + "_c"] = aside(b); greys[name, colour] = new
                except (*mistakes, StopIteration): pass
            return greys[name, colour]
        def skin(name, colour):           # the picture on the body of a courier, a grey one too
            if "_color" not in name or (n := grey(name, colour)) != name: return n if "_color" in name else grey(name, colour)
            if (name, colour, "body") not in greys:
                greys[name, colour, "body"] = name; new = f"materials/gem/{colour[1:]}/body_{gems.number(name):016x}.vtex"
                try:
                    if b := gems.grey(whole.read(name + "_c"), rgb(colour), True): files[new + "_c"] = aside(b); greys[name, colour, "body"] = new
                except (*mistakes, StopIteration): pass
            return greys[name, colour, "body"]
        def solid(name, colour, dye=None):          # a material or a model inside an effect
            if (name, colour) not in greys:
                greys[name, colour] = name; new = f"{name.partition('/')[0]}/gem/{colour[1:]}/{gems.number(name):016x}{name[-5:]}"
                try:
                    b = whole.read(name + "_c"); names = {n: solid(n, colour) for _, n in gems.needs(b) if n.endswith(".vmat")} if name.endswith(".vmdl") else {}; names = {a: n for a, n in names.items() if a != n}
                    made = gems.clad(b, names) if names else gems.stuff(b, lambda n: (dye or grey)(n, colour), rgb(colour)) if name.endswith(".vmat") else b
                    if made != b: files[new + "_c"] = aside(made); greys[name, colour] = new
                except (*mistakes, StopIteration): pass
            return greys[name, colour]
        def lit(name, colour):            # a material of a worn thing: only what shines on it takes the colour
            def once(key, new, make):
                if key not in greys:
                    greys[key] = key[0]
                    try:
                        if b := make(): files[new + "_c"] = aside(b); greys[key] = new
                    except (*mistakes, StopIteration): pass
                return greys[key]
            def shone(c, m, how, colour):      # gems.shine(), but where a picture shines is kept: that takes the most time and is the same for every gem
                key = *(whole.index[n + "_c"][2:] for n in (c, m)), repr(how); l = LIGHT.pop(key, 0)
                if l == 0: l = gems.light(raw(c), raw(m), *how)
                LIGHT[key] = l
                while sum(x[1].nbytes for x in [*LIGHT.values()] if x) > 24 << 20: LIGHT.pop([*LIGHT][0], None)
                return l and gems.lit(raw(c), *l, rgb(colour))
            at = f"materials/gem/{colour[1:]}/lit_"; raw = lambda n: whole.read(n + "_c")
            dye = lambda c, m, *how: once((c, colour, m), f"{at}{gems.number(c + m):016x}.vtex", lambda: shone(c, m, how, colour))
            return once((name, colour, "lit"), f"{at}{gems.number(name):016x}.vmat", lambda: b if (b := gems.glow(raw(name), rgb(colour), dye, lambda n: grey(n, colour), cold)) != raw(name) else None)
        def cold(name):                    # a reflection that is light, not metal; the same for every gem
            if (key := whole.index.get(name + "_c", (0, 0, name))[2:]) not in COLD:
                try: COLD[key] = gems.cold(whole.read(name + "_c"))
                except (*mistakes, StopIteration): COLD[key] = False
            return COLD[key]
        def shiny(models, colour): edit(sorted(models), lambda b: gems.clad(b, new) if (new := {n: v for _, n in gems.needs(b) if n.endswith(".vmat") and "/gem/" not in n and (v := lit(n, colour)) != n}) else b)
        def prism(b, colour, child): return gems.prism(b, rgb(colour), grey, child, lambda n: solid(n, colour))
        def rgb(colour): return [int(colour[n:n + 2], 16) for n in (1, 3, 5)]
        def copy(root, colour, rare=False):  # an effect that other things have too, in the colour of this gem and under a name of its own. rare: an "Unusual" one, which needs a copy without a colour too
            if (root, colour, rare) not in copies:
                p = swaps.get(root + "_c", root + "_c"); copies[root, colour, rare] = root; dots = points.get(p.removesuffix("_c"))
                if p not in whole and p not in files: return root
                new = f"particles/gem/{colour[1:] if colour else 'plain'}/{'rare_' * rare}{gems.number(root):016x}.vpcf"; b = self.loops.get(p) or (whole.read(p) if p in whole else now(p)); copies[root, colour, rare] = new
                if dots: b = gems.fixed(b, {n: [x * max(v) / 255 for x in rgb(colour)] if colour and max(v) > 2 else v for n, v in dots.items()})
                try:
                    if rare: b = gems.strew(b)
                    files[new + "_c"] = prism(b, colour, lambda n: copy(n, colour, rare)) if colour else gems.renamed(b, {n: copy(n, None, rare) for n in gems.children(b)})
                except mistakes: copies[root, colour, rare] = root
            return copies[root, colour, rare]
        points = collections.defaultdict(dict)                    # the colours that a style gives to an effect
        for h, o in self.st["heroes"].items():
            for i, k in worn(c, h, o)[0].values():
                for e, n, v, y in (*F.get(str(i), {}).get("cp", ()), *TONES.get(str(i), ())):
                    if y in ("", str(k)): points[e][n] = v
        for e, l in points.items():
            if e + "_c" in whole: files[e + "_c"] = gems.fixed(self.loops.get(e + "_c") or whole.read(e + "_c"), l); files.update({t: files[e + "_c"] for t, s in swaps.items() if s == e + "_c"})
        when = {}      # effects of one body only: "d" the usual one, "n" the one that Night Stalker has at night
        self.gates = collections.defaultdict(list); hung = collections.defaultdict(lambda: ({}, []))      # (hero, slot): the files of a worn thing, its effects
        def bring(targets, effects, place=None):      # place: a worn thing in a match, which loses what it carries when the hero dies; hang() gives that to the hero
            l = []
            for e in effects:
                e, colour = e if isinstance(e, tuple) else (e, "")
                try: b = now(e + "_c"); gems.config(b); l.append((copy(e, colour, True) if colour != "" else e, b)); when[l[-1][0]] = when.get(e, "")
                except mistakes as x: self.note = f"{e}: {x}"
            if place and not menu: hung[place][0].update(dict.fromkeys(targets)); hung[place][1].extend(l)
            elif l: edit(targets, lambda b: gems.carry(b, [(n, gems.config(e)) for n, e in l]))
        def bodies_of(h):                 # what the hero himself is read from: the usual model and the one put there, the arcana that the player has equipped
            m, own = c["heroes"][h]["model"], [F.get(str(self.of(h).get("own", {}).get(s)), {}) for s in AURA]; return {m + "_c", *(raw(s) for t, s in swaps.items() if t == m + "_c"), *(b + "_c" for x in own for a, b, _ in x.get("swap", ()) if a == m and b + "_c" in whole), *dark_of(whole, m)}
        def hang():
            for (h, slot), (targets, l) in hung.items():
                tag = "overplus_" + slot; places = {str(x.get("m_attachmentName") or "").lower() for _, e in l for x in gems.drivers(e).get("m_drivers") or ()}
                try:
                    switch = whole.read(gems.SWITCH + "_c"); have = gems.spots(now(next(iter(targets)))); marked = {t: gems.mark(now(t), tag, places) for t in targets}
                    for j, (n, e) in enumerate(l):      # under a name of its own: for_all() silences the effects of a thing that the player really has
                        when[f"particles/gem/on/{gems.number(n):016x}_.vpcf"] = when.get(n, "")
                        if not n.startswith("particles/gem/"): l[j] = f"particles/gem/on/{gems.number(n):016x}_.vpcf", e; files[l[j][0] + "_c"] = now(n + "_c")
                    time_of = {f"particles/gem/on/{gems.number(f'{h} {slot} {n}'):016x}.vpcf": when.get(n) for n, _ in l}; gates = {f"particles/gem/on/{gems.number(f'{h} {slot} {n}'):016x}.vpcf": (gems.gate(switch, e, n, tag, have), gems.config(e)) for n, e in l}
                except mistakes as x: self.note = f"{h} {slot}: {x}"; edit(targets, lambda b: gems.carry(b, [(n, gems.config(e)) for n, e in l])); continue      # as before: seen until the hero dies
                files.update(marked); files.update({n + "_c": b for n, (b, _) in gates.items()}); on = [(n, k) for n, (_, k) in gates.items()]; dark = dark_of(whole, c["heroes"][h]["model"]); day, night = ([x for x in on if time_of[x[0]] != no] for no in "nd"); self.gates[h] += day; edit(sorted(bodies_of(h) - {*dark}), lambda b: gems.carry(b, day)); edit(dark, lambda b: gems.carry(b, night))
        for (h, slot), (t, fx) in self.graft(c, files, whole).items() if only is None else (): h in COPIES and not menu or bring([t], fx, None if t in (m := c["heroes"][h]["model"] + "_c", *dark_of(whole, m[:-2])) else (h, slot))
        for h, o in self.st["heroes"].items():
            d = c["heroes"].get(h)
            for slot, (i, k) in worn(c, h, o)[0].items():
                part = slot.endswith(PART); x, base = thing(c, d, i), d["slots"].get(slot) or part and {"id": 0}; own = F.get(str(o.get("own", {}).get(slot)))
                if not x or not base: continue
                body = slot in OWN or part and not x["m"]; how = regal(d, worn(c, h, o)[0]); glow = glow_of(x, k, how + "p" * bool(menu and not slot.startswith("ability"))); usual = c.get("glow", {}).get(h, []) if slot in AURA else [] if part else (F.get(str(base["id"])) or {}).get("fx", [])
                for ms, fx in ([[d["model"]], usual],) if body else ((F.get(str(base["id"]), {}).get("m", ()), usual), (own["m"].values() if own else (), own["fx"] if own else [])):
                    ts = [m + "_c" for m in ms if body and only is None or m + "_c" in files]
                    if x.get("in") and not body: edit(ts, lambda b: gems.bare(b, glow))      # what it brings inside is shown with the rest of its effects, not twice
                    if ts and not menu and (dark := glow_of(x, k, "n")) != glow: when.update({e: "n" for e in dark if e not in glow}); when.update({e: "d" for e in glow if e not in dark}); glow = [*glow, *(e for e in dark if e not in glow)]
                    if ts and (rest := shared(fx, glow)[1]) and (h not in COPIES or menu): bring(ts, rest, None if body else (h, slot))
                if x.get("taunt"): jokes[h] = x["taunt"]
                dances[h] += x.get("act", ()); songs.update({a: b for a, b, e in x.get("snd", ()) if e in ("", str(k))})
        def ink(done, colour, but=()):
            edit(sorted({t for t, s in swaps.items() if s in done and t not in but} | done - set(swaps) - set(but)), lambda b: prism(b, colour, lambda n: n if n + "_c" in done else copy(n, colour)))      # the game's own place too: a thing that the player really wears is read from there
        i = str(self.st["world"].get("courier") or ""); around = c.get("auras", {}).get(i, {}); hosts = [next((F[k] for k, x in c["world"]["courier"].items() if x["base"]), {}), F.get(str(self.st.get("mine", {}).get("courier")), {})]
        for part, m in [(part, raw(m).removesuffix("_c")) for d in hosts for part, m in d.items()] if around else ():      # its effects come with the item, and in a match the item is another one: they grow on the model
            if m + "_c" in swaps: bring([m + "_c"], around.get(part) or around.get(part.replace("/dire", "/radiant"), ()))
        inked, chief, order = collections.defaultdict(set), {}, ("persona_selector", "hero_base", "weapon" + PART, "weapon")
        for h, slot, i, g in self.set_gems():
            if h in GEMMED:
                f = F.get(i, {}); bodies_ = sorted({raw(m + "_c") for d in (*hosts, f) for m in d.values()}) if h == "courier" else []; fx = {e for l in c.get("auras", {}).get(i, {}).values() for e in l} if h == "courier" else {b for _, b, _ in f.get("swap", ())}
                if g.get("trail"): bring(bodies_, [g["trail"]])      # its own model too: the menu shows that one
                if not (colour := g.get("colour")): continue
                done = {p for p in reach([*fx, *filter(None, [g.get("trail")])]) if p.startswith("particles/econ/")}; inked[h] |= done; ink(done, colour)
                edit(bodies_, lambda b: gems.clad(b, new) if (new := {n: v for _, n in gems.needs(b) if n.endswith(".vmat") and "/gem/" not in n and (v := solid(n, colour, skin)) != n}) else b)      # and the body itself: what shines or flies around most couriers is too small to be noticed
                continue
            if g.get("colour"):
                n = order.index(slot) if slot in order else len(order)
                if n < chief.get(h, (9,))[0]: chief[h] = n, g["colour"]
            f = F.get(i, {}); look, at = worn(c, h, self.of(h)); slot = at.get(slot, slot); style = str(look.get(slot, [0, 0])[1])
            base = c["heroes"][h]["slots"].get(slot, {}).get("id") if not slot.endswith(PART) else 0; mine = F.get(str(self.of(h).get("own", {}).get(slot)), {}).get("m") or {}; body = bodies(f, style, whole); fit = fits(F, look); body += [("", fit[m]) for _, m in body if fit.get(m, m) != m and fit[m] + "_c" in whole]
            under = {m + "_c" for m in (*F.get(str(base), {}).get("m", ()), *(mine.values() if isinstance(mine, dict) else mine))} if slot not in OWN else set()
            all_ = {m + "_c" for p in body for m in p if m and (m == p[1] or m + "_c" in files)} | {m for m in under if m in files or str(base) == i}      # every file that shows this thing. Its own model too: the menu shows that one
            if g.get("rare") and (h not in COPIES or menu):         # as Valve does it: the effect grows on the model itself
                one = [(g["rare"], g.get("colour"))]; edit(sorted(all_), gems.boxes); bring(sorted(all_ - under), one)
                if all_ & under: bring(sorted(all_ & under), one, (h, slot))
            if g.get("colour"):
                done = reach(effects(f, style)); inked[h] |= done; ink(done, g["colour"]); shiny(all_, g["colour"])
            if g.get("dance"): dances[h] = [m for m in dances[h] if m != g["dance"]] + [g["dance"]]
        for h, (_, colour) in chief.items():      # attacks and abilities: the colour of the gem in the persona, the arcana or the weapon, else of the first gem. A thing with a gem of its own keeps its own colour
            look = worn(c, h, self.of(h))[0]; folds = tuple(c["heroes"][h].get("folds", ())); usual = {p for p in only or whole.under(folds, "vpcf_c") if p.startswith(folds) and p.endswith(".vpcf_c")} if folds else set()
            acts = [n for b in bodies_of(h) for _, n in gems.needs(now(b)) if n.endswith(".vpcf") and not n.startswith(("particles/gem/", "particles/econ/taunts/")) and not SHARED.match(n)] if only is None else []      # effects that his animations start: the swing, a raze from the hands (95 heroes have some)
            rest = reach([e for i, k in look.values() for e in effects(F.get(str(i), {}), str(k))] + acts) - inked[h]; mine = {t for t, s in swaps.items() if s in inked[h]} | inked[h]
            ink(rest, colour); edit(sorted(usual - mine - {t for t, s in swaps.items() if s in rest} - rest - {t for t, s in swaps.items() if s == BLANK}), lambda b: prism(b, colour, lambda n: n if n + "_c" in usual | rest | inked[h] else copy(n, colour)))
            if h.endswith("_terrorblade"):      # only his materials ask for the colour of a gem ($GemColor), all of them: there it paints the whole hero, his body and the demon too
                shiny({m for m in only or whole.under("models/heroes/terrorblade/", "vmdl_c") if m.startswith("models/heroes/terrorblade/") and m.endswith(".vmdl_c")}, colour)
        hang()
        for t in [t for t in swaps if t.endswith(".vmdl_c")]:      # bodies and creeps that borrow the animations of the very file they stand in for, see gems.adopt()
            def own(b): l = [n for n in map(str, gems.Tree(gems.data(b)).tree.get("m_refAnimIncludeModels") or ()) if n + "_c" in whole]; return gems.adopt(b, [whole.read(n + "_c") for n in l]) if l else b
            edit([t], own)
        parts = fact(c, "parts", lambda: {m + "_c" for f in F.values() if isinstance(f.get("m"), list) for m in f["m"]})      # worn things move with the hero
        for t, s in swaps.items():               # another body or creature: its animations under the numbers of the usual one
            if t.endswith(".vmdl_c") and t not in parts and t in whole and raw(s) != t:      # the usual body in another paint has them already
                try: usual = whole.read(t); edit([t], lambda b: gems.order(gems.aim(b, "dire_" in t) if "tower" in t.rpartition("/")[2] else b, usual))
                except (StopIteration, KeyError): pass      # it has no animations
        for h, l in dances.items():
            if (l or h in jokes) and (only is None or c["heroes"][h]["model"] + "_c" in files): edit(sorted(bodies_of(h)), lambda b: gems.dance(b, dict.fromkeys(l), jokes.get(h)))
        # Dota puts an arcana's throne or pedestal only under a thing that is really equipped: here it comes with the effect that the page of the hero starts, which no match plays. Juggernaut, Spectre and Marci have no such effect
        for h, o in self.st["heroes"].items():
            if not (page := next((e + "_c" for e in (c["heroes"].get(h) or {}).get("page", ())), None)) or only is not None and page not in only: continue
            l = [(F.get(str(i)) or {}).get("stand", {}) for i, _ in worn(c, h, o)[0].values()]; l = [s.get(str(k)) or s.get("") for s, (_, k) in zip(l, worn(c, h, o)[0].values())]; model, skin = next(filter(None, l), (None, 0))
            if not model: continue
            try:
                b = whole.read(model + "_c"); own = now(page); t = gems.Tree(gems.data(own)).tree; name = f"particles/gem/page/{gems.number(page):016x}.vpcf"; own = own if t.get("m_Renderers") or t.get("m_Children") else None
                if skin and (new := gems.reskinned(b, skin)) != b: b, model = new, f"models/gem/stand/{gems.number(f'{model} {skin}'):016x}.vmdl"; files[model + "_c"] = b
                made = gems.stand(whole.read(THRONE), model, b, name, own)
            except (*mistakes, StopIteration) as e: self.note = f"{page}: {e}"; continue
            if own: files[name + "_c"] = own
            files[page] = made
        if only is not None: return
        by = collections.defaultdict(dict); at = c.get("sounds", {})
        for a, b in songs.items():
            if a in at and b in at and not at[a].startswith("soundevents/game_sounds_items"): by[at[a]][a] = b
        for p, new in by.items():
            try: other = {q: gems.Tree(gems.data(whole.read(q))).tree for q in {at[b] for b in new.values()}}
            except mistakes as e: self.note = f"{p}: {e}"; continue
            edit([p], lambda b: gems.sounds(b, {a: other[at[n]][n] for a, n in new.items()}))
        alone = getattr(self, "alone", False); edit([v for v in c.get("veils", ()) if not alone or v in files], gems.unveil)
        if alone: return      # one hero: the rest is not his, see parts()
        # what the menu plays: Dota's own music and announcers are silent there when the player has turned them down
        one = "soundevents/soundevents_dark_carnival.vsndevts_c"
        def heard(b):
            like = next(v for k, v in gems.Tree(gems.data(b)).tree.items() if k.endswith("music_pack_preview")); return gems.sounds(b, {f"gem.hear.{i}.{n}": {**{k: v for k, v in like.items() if k != "vsnd_duration"}, "vsnd_files": [p]} for i, f in F.items() for n, p in enumerate(f.get("hear", ()))}, True)
        edit([one], heard)

    def shown(self, c, h, whole):
        """The files that the menu reads for a hero (None: the courier) in the usual things and in those that are on now: models and effects, each from its own place. Effects of abilities are not among them."""
        F = c["files"]; f = lambda i: F.get(str(i), {})
        if not h:
            (kind, i), = self.st["world"].items(); i = i or next((k for k, x in c["world"][kind].items() if x["base"]), 0)
            if kind in ("courier", "ward"): return {raw(m + "_c") for m in f(i).values() if raw(m + "_c") in whole} | closure(whole, [e for l in c.get("auras", {}).get(str(i), {}).values() for e in l])
            return {p for _, b, _ in f(i).get("swap", ()) for p in ([b + "_c"] if not b.endswith(".vpcf") else closure(whole, [b])) if p in whole}
        d, o = c["heroes"][h], self.of(h); on = worn(c, h, o)[0]; fit = fits(F, on); usual = [b["id"] for b in d["slots"].values()]; things = [*((i, 0) for i in usual), *o["looks"][o["active"]].values(), *on.values()]
        fx = [*c.get("glow", {}).get(h, []), *(e for i in usual for e in f(i).get("fx", ()))]; out = {x + "_c" for i, k in things for _, m in bodies(f(i), str(k), whole) for x in (m, fit.get(m, m)) if x + "_c" in whole}
        out |= {e + "_c" for e in d.get("page", ())[:1]}      # see finish(): his throne
        return out | closure(whole, [*fx, *(e for i, k in things for e in glows_of(f(i), k)), *(e for i, k in things for e, s in f(i).get("in", ()) if not s or s == str(k)), *(b for i, k in things for a, b, e in f(i).get("swap", ()) if a in fx and e in ("", str(k)))])

    def live(self, h, m, a, g=False, k="courier"):
        """The menu shows the gems of a hero (None: the world thing of the kind k, always from its own files) before "Apply". Dota opens maps/scenes/<name>.vpk when a panel asks for the scene <name>, also one that is written while the game runs; as long as
        the panel lives, the files inside win over all other packages. Returns the number of the scene that has to be open: m, the one that is open now, when nothing would change; 0 for none. a: mark() of what the menu shows without it.
        g: home() is not open, as on a map. Then every thing of a hero looks like the chosen one (for_all()), so all his things get their own contents back while the player chooses."""
        with self.trial: return self.try_on(h, m, a, g, k)      # one after another: a package is not removed while another request has just made it

    def home(self, m):
        """Dota's own pages in the menu. The running Dota has the package of its start open and, already in the menu, the map of the matches, where every thing of a hero looks like the chosen one (for_all()).
        One more package over both: what is applied now, and the game's own files for all other things. m: the one that is open. The number of the scene, 0 when none is needed."""
        at = os.path.dirname(self.out) + "/maps/scenes/gem"; now = lambda: (self.mark(), os.path.exists(self.out) and os.stat(self.out).st_mtime_ns)
        with self.homing:      # not self.trial: hundreds of MB, and a preview does not wait for them
            for _ in range(5):                           # "Apply" was pressed meanwhile: once more with the new look
                with self.lock: was = now()
                if self.homes[1] == was and (m == self.homes[0] != 0 or not m and time.time() - self.homed < 30): return self.homes[0]      # the second: the menu gave up waiting for this very package and asks again
                own = Pak(self.out) if was[1] else None; files = {p: (own, p) for p in own.index} if own else {}; files.update(self.paged(files)); far = self.over(); far -= set(files)
                if not far: return 0
                pak = Pak(GAME + "/dota/pak01_dir.vpk", far); files = {p: b for p, b in {**{p: (pak, p) for p in pak.index}, **files}.items() if p.startswith(("models/", "materials/", "particles/"))}
                os.makedirs(at, exist_ok=True); n = self.next_scene(); self.homes = n, None; self.staged(files, n)
                with self.lock:
                    if now() == was: break
            else: raise OSError("applied meanwhile")      # the menu asks again
            self.homes, self.homed = (n, was), time.time()
        self.sweep(at, m); return n

    def paged(self, files):
        """What Dota's own page of a hero shows otherwise than a match does, for home(): the effects that are only for that page, and those of Monkey King."""
        c, one, out = self.c(), copy.copy(self), {}; one.page = "p"; was, now = self.st["applied"] or {}, self.wanted(); mine = lambda d, h: {n: v for n, v in d.items() if n.startswith(h + "/") or n == h}
        for st in self.parts() if files else ():
            h = next(iter(st["heroes"]), None)
            if not h or h not in c["heroes"] or not paged(c, h, st["heroes"][h]) or mine(was, h) != mine(now, h): continue      # chosen, but not applied yet: the page shows what a match does
            pak, _ = one.made_part(c, st); out.update({p: (pak, p) for p in pak.index if p in files or p.startswith(("models/gem/", "particles/", "materials/"))})
        return out

    def over(self, more=None):
        """The files that a package of this program has changed since Dota started. more: those of a new one; the menu may still show the older ones."""
        try: old = set(json.load(open(self.path + ".over")))
        except (OSError, ValueError): old = set(opened(self.addon()).index) if os.path.exists(self.addon()) else set()
        if more is not None and not more <= old:
            with open(self.path + ".over", "w") as f: json.dump(sorted(old | more), f)
        return old | (more or set())

    def next_scene(self):
        with self.lock: self.tries = self.tries % 65000 + 1; return self.tries

    def staged(self, files, n=0):
        """An empty scene with these files in its package; returns its number."""
        n = n or self.next_scene(); empty = Pak(f"{GAME}/dota/{STAGE}.vpk"); pack({**gems.scene({p: empty.read(p) for p in empty.index}, f"maps/scenes/gem/{n}"), **files}, f"{os.path.dirname(self.out)}/maps/scenes/gem/{n}.vpk"); return n

    def sweep(self, at, m):
        for f in os.listdir(at):
            if f.split(".")[0] not in map(str, (m, self.tries, self.tries - 1, self.tries - 2, self.homes[0])):
                try: os.remove(f"{at}/{f}")
                except OSError: pass      # Windows: Dota still has it open

    def try_on(self, h, m, a, g=False, k="courier"):
        if not h and k not in SEEN: raise ValueError("nothing to see")
        with self.lock: st = json.loads(json.dumps(self.st))
        c, kind, one = self.c(), h or k, copy.copy(self); mine = lambda d: {n: v for n, v in (d or {}).items() if (n.startswith(h + "/") if h else n == "world/" + k)}
        one.st = {"on": True, "heroes": {h: st["heroes"][h]} if h in st["heroes"] else {}, "world": {} if h else {k: st["world"].get(k, 0)}, "mine": st.get("mine", {}), "gems": {n: x for n, x in st.get("gems", {}).items() if n == kind}}
        held = None if g else self.known.get(a); now = one.wanted(); at = os.path.dirname(self.out) + "/maps/scenes/gem"; os.makedirs(at, exist_ok=True); every = {x + "_c" for i in (*c["heroes"][h]["items"], *(b["id"] for b in c["heroes"][h]["slots"].values())) for x in all_of(c["files"].get(str(i), NONE))} if h else set()
        if held is not None and mine(held) == now:      # what the menu has open shows it; but the usual things look like the chosen ones there, and in Skins each is itself
            own = opened(self.out).index if h and a == self.mark() and os.path.exists(self.out) else {}
            if not h or not own.keys() & {c["heroes"][h]["model"] + "_c", *(x + "_c" for b in c["heroes"][h]["slots"].values() for x in all_of(c["files"].get(str(b["id"]), NONE)))}: return 0
        whole = self.game(); own = opened(self.out).index if a == self.mark() and os.path.exists(self.out) else {}; only = one.shown(c, h, whole) | {p for p in every if g and p in whole}
        if h: only |= {p for x in (c["heroes"][h]["model"], *(a for i in c["heroes"][h]["items"] for a, *_ in c["files"][i].get("swap", ()) if a.endswith(".vmdl"))) if (p := x + "_c") in whole and (g or p in own)}      # his own body too, that an arcana has replaced
        swaps = plan(c, one.st)[0]; swaps = {t: s for t, s in swaps.items() if t.endswith(".vmdl_c") or t in only} if any("#" in s for s in swaps.values()) else {}; files = one.fetch(swaps) if swaps else {}      # a bow in the hand of Drow's arcana is shown by the usual things, all the rest by itself
        try:
            one.finish(c, swaps, files, whole, only | set(swaps)); files.update({p: (whole, p) for p in only - set(files)})
            about = lambda b: zlib.crc32(b) if isinstance(b, bytes) else b[0].index[b[1]][4]; want = {p: about(files[p]) for p in only | set(swaps) & set(files)}; there_ = f"{at}/{m}.vpk"; known = not g and a == self.mark()
            base = collections.ChainMap(opened(self.out).index if os.path.exists(self.out) else {}, whole.index) if known else {} if h else {p: whole.index[p] for p in only - self.over() if p in whole}; now = collections.ChainMap(Pak(there_).index if m and os.path.exists(there_) else {}, base)
            for n, there in ((m, now), (0, base)):
                if all(p in there and there[p][4] == z for p, z in want.items()): return n
            n = self.staged(files)
        finally:
            if one.shelf: one.shelf.cleanup()
        self.sweep(at, m); return n

    def mark(self):
        """A number for what is applied now. The menu asks for it when Dota starts: that is what the running game shows."""
        n = zlib.crc32(json.dumps(self.st["applied"], sort_keys=True).encode()) % 65535; self.known[n] = self.st["applied"] or {}; return n

    def fetch(self, swaps):
        """The files for plan()."""
        need = {*swaps, *map(raw, swaps.values())}; pak = self.game(); blank, files = None, {}
        if any(p not in pak and not p.endswith(".vmdl_c") and not (p.startswith("particles/") and p.endswith((".vpcf_c", ".vsnap_c"))) for p in need): pak = Pak(GAME + "/dota/pak01_dir.vpk", need)      # pictures, sounds, voices
        for target, source in swaps.items():
            if source == BLANK:
                blank = blank or open(APP + "/_internal/bin/blank-files/blank.vpcf_c", "rb").read(); files[target] = blank
            elif raw(source) != source:
                if raw(source) in pak and target in pak: files[target] = self.made(pak, source)
            elif source in pak and target in pak: files[target] = pak, source
        self.loops = self.unloop(self.game(), swaps, files); files.update({t: self.loops[s] for t, s in swaps.items() if s in self.loops and t in files}); files.update({p: b for p, b in self.loops.items() if p not in swaps}); return files

    def unloop(self, pak, swaps, files):
        """{effect: its new contents}. An effect of an arcana, or one that two things make together, often has the usual one somewhere inside. In the place of the usual one it would ask for itself, and Dota throws that half away ("Removing circular reference to particle child", 2026-12-26). It asks for a copy of the usual one instead."""
        out = {}
        for t, s in swaps.items():
            todo, seen, usual = [s] if s.endswith(".vpcf_c") and s != BLANK and t in files else [], set(), t.removesuffix("_c"); own = f"particles/gem/own/{gems.number(usual):016x}.vpcf"
            while todo:
                if (p := todo.pop()) in seen or p not in pak: continue
                seen.add(p); kids = [k for k in pak.asks(p) if k.endswith(".vpcf")]; todo += [swaps.get(k + "_c", k + "_c") for k in kids if k != usual]
                if usual in kids: out[p] = gems.renamed(out.get(p) or pak.read(p), {usual: own}); files[own + "_c"] = pak, t
        return out

    def made(self, pak, source):
        """A model written by plan() as "file@colours#arcana%part=variant,..": in its colours, never drawn ("@hide"), in the arcana's hand, with other parts shown. One that cannot be changed stays as Valve made it."""
        b = pak.read(raw(source)); _, colours, arcana, parts = re.fullmatch(r"([^@#%]+)(?:@(\w+?))?(?:#(\d+))?(?:%([^@#%]+?))?(?:_c)?", source).groups()
        def seat(): import refit; old, bone, place = SEAT[arcana]; return refit.seat(b, old, bone, np.array(place, float))
        for wanted, way in ((colours, lambda: gems.hide(b) if colours == "hide" else gems.paint(b, int(colours))), (arcana, seat), (parts, lambda: gems.part(b, {g: int(v) for g, _, v in (x.rpartition("=") for x in parts.split(","))}))):
            try: b = way() if wanted else b
            except MISTAKES as e: self.note = f"{source}: {e}"
        return b

    def graft(self, c, files, whole):
        """Things whose place has no model in the game (Phantom Lancer's hats) and the second pieces of things are sewn into a model that is always there. Returns {(hero, slot): file}."""
        F, at, gem = c["files"], {}, {(h, s): g for h, s, _, g in self.set_gems()}; now = lambda t: f if isinstance(f := files.get(t), bytes) else f[0].read(f[1]) if f else whole.read(t)
        for h, o in self.st["heroes"].items():
            d, look = c["heroes"].get(h), worn(c, h, o)[0]; fit = fits(F, look); base = lambda s: F.get(str(d["slots"].get(s, {}).get("id")), {}).get("m", [])
            for slot, (i, k) in look.items() if d else ():
                x = i and thing(c, d, i); part = slot.endswith(PART)
                if not x or slot in OWN or slot not in d["slots"]: continue
                bare = part or not base(slot) and not o.get("own", {}).get(slot); add = [dressed(x, k, fit)] * bool(bare and x["m"]) + x.get("plus", [])
                # a piece that is changed anyway comes first: the menu shows chosen things from their own files, so it does not show this one twice
                hosts = [m for s in look if s not in OWN and "weapon" not in s and s != slot and not s.endswith(PART) and len(base(s)) == 1 for m in base(s) if m + "_c" in files] + [d["model"]] if bare else base(slot)
                for m in hosts if add else ():
                    try: b = now(m + "_c"); files[m + "_c"] = gems.order(self.made(whole, add[0] + "_c"), b) if m in BALL else functools.reduce(lambda b, s: gems.join(b, self.made(whole, s + "_c")), add, b)
                    except MISTAKES as e: self.note = f"{i} in {m}: {e}"; continue
                    if bare: at[h, slot] = m + "_c", [*glow_of(x, k, regal(d, look)), *([(g["rare"], g["colour"]) if g.get("colour") else g["rare"]] if (g := gem.get((h, slot), {})).get("rare") else [])]
                    for m in dark_of(whole, d["model"]) if bare else ():
                        try: files[m] = functools.reduce(lambda b, s: gems.join(b, self.made(whole, s + "_c")), [dressed(x, k, fit, True)] * bool(x["m"]) + x.get("plus", []), now(m)); at[h, slot + " "] = m, [*glow_of(x, k, "n"), *at[h, slot][1][len(glow_of(x, k, regal(d, look))):]]
                        except MISTAKES as e: self.note = f"{i} in {m}: {e}"
                    break
        return at

    def cursor(self, i, *_):
        """Cursors are loose files. The folder of the game's language is read before the common one, and only files made here are ever removed.
        The chosen pack is put over the usual one and over every other pack too, because Dota reads the one the player has equipped."""
        top = "resource/cursor"; folders = [os.path.relpath(d, GAME + "/dota").replace(os.sep, "/") for d, _, l in os.walk(f"{GAME}/dota/{top}") if l]; src, root, new = self.c()["files"].get(str(i), {}).get("cursor"), os.path.dirname(self.out), {}
        have = {f for f in os.listdir(f"{GAME}/dota/{src}") if f.endswith((".ani", ".bmp", ".res"))} if src and os.path.isdir(f"{GAME}/dota/{src}") else set()
        for folder in folders if have else ():
            if folder == src: continue
            for f in {*have, *(f for f in os.listdir(f"{GAME}/dota/{folder}") if f.endswith(".bmp"))}:
                s = next((s for s in (f, re.sub(r"_vsz\d\.bmp$", ".bmp", f), f.replace(".bmp", "_vsz0.bmp")) if s in have), None)      # some packs have four sizes, some have one
                if not s and f.startswith("cursor_db_default"): s = next((s for s in ("cursor_default.bmp", "cursor_default_vsz0.bmp") if s in have), None)      # the arrow of the menu, which no pack has
                if s: new[f"{folder}/{f}"] = f"{src}/{s}"
        for f in set(self.st.get("cursors", ())) - set(new):
            f = f if "/" in f else "resource/cursor/" + f
            if f not in new and os.path.exists(f"{root}/{f}"): os.remove(f"{root}/{f}")
        for f, s in new.items(): os.makedirs(os.path.dirname(f"{root}/{f}"), exist_ok=True); shutil.copyfile(f"{GAME}/dota/{s}", f"{root}/{f}")
        if f"{top}/cursor.res" in new:      # where each picture points. The usual one has a size in its names, and a cross without a line of its own would point with its corner
            spots = lambda d: {n.lower(): (x, y) for n, x, y in re.findall(r'"?(cursor_\w+)"?\s*\{\s*"hotx"\s*"(\d+)"\s*"hoty"\s*"(\d+)"', open(f"{GAME}/dota/{d}/cursor.res", errors="replace").read())}; there, usual = spots(src), spots(top)
            line = lambda n: there.get(n) or there.get(re.sub(r"_vsz\d$", "", n)) or (("0", "0") if n.startswith("cursor_db_default") else usual.get(n, ("0", "0")))
            with open(f"{root}/{top}/cursor.res", "w") as o: o.write('"resource/cursor/cursor.res"\n{\n' + "".join(f'\t{n}\n\t{{\n\t\t"hotx"\t\t"{x}"\n\t\t"hoty"\t\t"{y}"\n\t}}\n' for n in sorted({*there, *usual, *(os.path.basename(f)[:-4] for f in new if os.path.dirname(f) == top and f.endswith(".bmp"))}) for x, y in [line(n)]) + "}\n")
        self.st["cursors"] = sorted(new)

    def terrain(self, i, mine=0, more={}, later=None):
        """The game's own map (and the player's equipped one) with another terrain's scenery over it, where the parts a terrain does not have (paths, heights) stay, and with the files of at_once()."""
        at = os.path.join(os.path.dirname(self.out), "maps"); name = lambda x: self.c()["files"].get(str(x), {}).get("map"); top = name(i); done = []; low = {}
        if self.st.get("lowpoly"): low = self.facets(); top = "dota"      # our own map instead of any terrain
        for t in dict.fromkeys(filter(None, ("dota", name(mine)))) if top or more else ():
            if t == top and not more and not low: continue
            base = Pak(f"{GAME}/dota/maps/{t}.vpk"); files = {k: (base, k) for k in base.index}
            if top and t != top: new = Pak(f"{GAME}/dota/maps/{top}.vpk"); files.update({k: (new, k) for k in new.index if k.startswith("maps/dota/")})
            pack({**files, **low, **more}, f"{at}/{t}.vpk", True, later); done.append(t)
        for t in set(self.st.get("maps", ())) - set(done):          # only what this program has made
            if os.path.exists(f"{at}/{t}.vpk"): os.remove(f"{at}/{t}.vpk") if later is None else later.append(functools.partial(os.remove, f"{at}/{t}.vpk"))
        self.st["maps"], self.st["maps of"] = done, signature()

    def facets(self):
        """{path: where it lies} of the LowPoly map, made once for every version of Dota."""
        out, now = os.path.dirname(self.path) + "/lowpoly.vpk", f"{lowpoly.FORMAT}:{signature()}"
        if self.st.get("lowpoly of") != now or not os.path.exists(out): lowpoly.make(out); self.st["lowpoly of"] = now
        p = Pak(out); return {k: (p, k) for k in p.index}

    def low(self, on):
        """The switch in the settings. Everything else stays as it was applied: looks that are chosen but not applied yet wait for their button."""
        with self.making, self.lock:
            began = time.time(); self.st["lowpoly"] = bool(on); out = os.path.join(os.path.dirname(self.out), "maps", "dota.vpk"); more = {}
            try:
                if self.st.get("maps") and self.st.get("maps of") == signature() and os.path.exists(out): have, base = Pak(out), Pak(GAME + "/dota/maps/dota.vpk"); f = os.path.dirname(self.path) + "/lowpoly.vpk"; low = Pak(f) if os.path.exists(f) else None; more = {k: (have, k) for k in have.index if k not in base.index and not k.startswith("maps/") and not (low and k in low and low.read(k) == have.read(k))}      # the files of at_once() of the last apply()
                self.terrain(*(self.st["applied"] or {}).get("world/terrain", [0, 0]), more); self.save(); told("lowpoly", on=bool(on), ms=round(1000 * (time.time() - began)))
            except Exception as e: told("lowpoly_failed", err=repr(e)[:300]); raise


# ---- pictures of the items without Valve's grey backdrop, so that a tile has the colour of the theme
CUT = 4                                                            # raise it when cut() or texture() changes: all pictures are made again
PICS = SHARE + "/skins-pics"; BACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "skins-back.png")


def top(a): return np.maximum(np.maximum(a[..., 0], a[..., 1]), a[..., 2])      # ten times as fast as a.max(2)
def spread(a): return top(a) + top(-a)


def blur(a, r): return np.dstack([np.asarray(Image.fromarray(a[..., i].astype(np.uint8)).filter(ImageFilter.BoxBlur(r)), np.float32) for i in range(a.shape[2])])


def ramp(v, a, b): t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def soft(m, r): return blur(m[..., None] * 255., r)[..., 0] / 255


def backdrop(im, back):
    """The picture without Valve's thin frame and the backdrop it is painted on; None when it has a scene of its own."""
    if im.size != (256, 170) and abs(im.width / im.height - 1.506) < .02: im = im.resize((256, 170), Image.LANCZOS)
    x = np.asarray(im.convert("RGB"), np.float32)
    if x.shape != back.shape[1:]: return None
    d = [top(np.abs(x - b)) for b in back]; same = [(e[6:-6, 6:-6] < 4).mean() for e in d]; edge = [(e[6:-6, [6, -7]] < 20).mean() + (e[[6, -7], 6:-6] < 20).mean() for e in d]
    if len(d) > 3 and (d[3][150:164, 6:-6] < 20).mean() < .5: same[3] = edge[3] = 0      # the film strip of the taunts is told by its holes: light covers the rest
    n = int(np.argmax(np.add(same, edge)))
    return None if max(same) < .05 and max(edge) < .5 else (x[4:-4, 4:-4], back[n][4:-4, 4:-4])


def cut(im, back, mask=None):
    """The item alone. The backdrop is known in every point, so it is subtracted, not guessed: x = a * item + (1 - a) * b with the least `a` that a real colour allows. On Valve's backdrop the result is the original again: nothing can be bitten off, and light and sparks become translucent by themselves. `mask` (masks.py) says where the thing is: there it is solid and keeps its own grey. Haze and shadow outside it fade."""
    known = backdrop(im, back)
    if known is None: return im.convert("RGB").resize((198, 132), Image.LANCZOS)
    x, b = (np.asarray(Image.fromarray(v.astype(np.uint8)).resize((198, 129), Image.LANCZOS), np.float32) for v in known); q = x - b; d = top(np.abs(q))
    a = np.clip(top(np.maximum(q / (255 - b), -q / np.maximum(b, 1))), 0, 1) * ramp(d, 1, 5)
    if mask is not None:
        m = np.asarray(mask.resize((198, 129), Image.BICUBIC), np.float32) / 255; m = np.where(soft(d < 3, 2) > .98, 0, m)      # exactly the backdrop all around: no thing here, whatever the mask says
        k = q / 2 + 128; e = top(np.abs(blur(k, 1) - blur(k, 3))) > 6; e = np.asarray(Image.fromarray(e).convert("L").filter(ImageFilter.MaxFilter(5))) > 0      # a chain or a strap that the mask has missed has edges and stays
        haze = ramp(-top(q), -2, 4) * (1 - ramp(spread(x), 14, 40)) * (1 - np.clip(soft(m, 3) * 2, 0, 1)) * (1 - np.clip(soft(e, 2.5) * 1.5, 0, 1))
        a = np.maximum(a * (1 - .85 * haze), np.clip(soft(m, 1) * 2 - 1, 0, 1))
    a = a[..., None]; f = np.clip(np.where(a > .004, (x - b * (1 - a)) / np.maximum(a, .004), 0), 0, 255)
    return Image.fromarray(np.dstack([f, a * 255]).round().astype(np.uint8), "RGBA")


class Masks:
    """Where the thing is on a picture, by the checksum of Valve's file: a picture that Valve has drawn anew has no mask here. The first line tells the places, the masks follow: 128x84, 16 levels, packed."""
    FILE = SHARE + "/skins-masks.bin"

    def __init__(self):
        try:
            with open(self.FILE, "rb") as f: self.at = json.loads(f.readline()); self.start = f.tell()
        except (OSError, ValueError): self.at = {}

    def get(self, crc):
        if not self.at.get(str(crc), (0, 0))[1]: return None
        at, n = self.at[str(crc)]
        with open(self.FILE, "rb") as f: f.seek(self.start + at); v = np.frombuffer(zlib.decompress(f.read(n)), np.uint8)
        return Image.fromarray((np.stack([v >> 4, v & 15], 1) * 17).astype(np.uint8).reshape(84, 128))


def texture(b):
    """The picture inside a compiled one: nearly all are a png in Valve's wrapping, a few are DXT5 or plain."""
    at = b.find(b"\x89PNG\r\n\x1a\n")
    if at >= 0: return Image.open(io.BytesIO(b[at:]))
    o, n = struct.unpack_from("<II", b, 8); d = next(at + 4 + struct.unpack_from("<I", b, at + 4)[0] for at in range(8 + o, 8 + o + 12 * n, 12) if b[at:at + 4] == b"DATA")
    w, h = struct.unpack_from("<HH", b, d + 20)
    if b[d + 26] == 28: return Image.frombytes("RGBA", (w, h), b[-4 * w * h:], "raw", "BGRA")
    assert b[d + 26] == 2, "unknown kind of texture"; size = (w + 3) // 4 * ((h + 3) // 4) * 16
    im = Image.open(io.BytesIO(struct.pack("<4s7I44s8I5I", b"DDS ", 124, 0x81007, h, w, size, 0, 0, b"", 32, 4, 0x35545844, 0, 0, 0, 0, 0, 0x1000, 0, 0, 0, 0) + b[-size:]))
    if b"YCoCg" in b[:8 + o + 12 * n + 4096]:                       # brightness in alpha, colour in red and green, its scale in blue; 420 older pictures, olive when read as they are
        x = np.asarray(im.convert("RGBA"), np.float32); s = x[..., 2] // 8 + 1; co, cg, y = (x[..., 0] - 128) / s, (x[..., 1] - 128) / s, x[..., 3]
        im = Image.fromarray(np.clip(np.dstack([y + co - cg, y + cg, y - co - cg]), 0, 255).astype("uint8"), "RGB")
    at, k = struct.unpack_from("<II", b, d + 32)
    for q in range(d + 32 + at, d + 32 + at + 12 * k, 12):         # filled up to a power of two: the real size
        kind, off, _ = struct.unpack_from("<III", b, q)
        if kind == 3: im = im.crop((0, 0, *struct.unpack_from("<HH", b, q + 4 + off + 2)))
    return im


class Pics:
    """Made in advance by all() (gen, installer, after a patch) and kept on the disk; one that is missing is made when it is asked for."""
    def __init__(self): self.pak = self.back = None; self.lock = threading.Lock()

    def get(self, img):
        try:
            with open(self.file(img), "rb") as f: return f.read()
        except OSError: return self.make(img)

    @staticmethod
    def file(img): return f"{PICS}/{hashlib.md5(img.encode()).hexdigest()}.png"

    def open(self):
        with self.lock:
            if self.pak is None: self.pak = Pak(GAME + "/dota/pak01_dir.vpk", at=lambda f, e: f.startswith("panorama/images/econ/")); self.masks = Masks(); self.back = np.asarray(Image.open(BACK).convert("RGB"), np.float32).reshape(-1, 170, 256, 3)

    def draw(self, img):
        self.open(); p = picture_of(img); im = texture(self.pak.read(p))
        return im.convert("RGB").resize((198, 132), Image.LANCZOS) if SCENE.search(p) else cut(im, self.back, self.masks.get(self.pak.index[p][4]))      # a loading screen is all scene

    def make(self, img):
        self.open(); p = self.file(img); b = io.BytesIO(); self.draw(img).save(b, "PNG", compress_level=9)      # a tile is 132 wide, 165 on the largest panel
        os.makedirs(PICS, exist_ok=True)
        with open(f"{p}.{threading.get_ident()}", "wb") as f: f.write(b.getvalue())
        os.replace(f"{p}.{threading.get_ident()}", p); return b.getvalue()

    def all(self, c):
        """Every picture of the catalogue that is new or that a patch has changed. Returns how many were made."""
        want = {x["img"] for g in (*(h["items"] for h in c["heroes"].values()), *(l for w, l in c["world"].items() if w != "terrain")) for x in g.values()} | {s["img"] for h in c["heroes"].values() for s in h["slots"].values()} - {""}
        self.open(); note = PICS + "/index.json"; sums = {i: str(self.pak.index[picture_of(i)][4]) for i in want if picture_of(i) in self.pak}; now = {i: s + "m" * (self.masks.at.get(s, (0, 0))[1] > 0) for i, s in sums.items()}      # drawn again when its mask has come
        try:
            with open(note) as f: had = json.load(f)
        except (OSError, ValueError): had = {}
        if had.get("v") != CUT: had = {}
        todo = [i for i, crc in now.items() if had.get(i) != crc or not os.path.exists(self.file(i))]
        if todo:
            with multiprocessing.get_context("fork" if sys.platform == "linux" else "spawn").Pool(max(1, (os.cpu_count() or 4) // 2), *(() if WIN else (os.nice, (15,)))) as p: bad = [i for i in p.imap_unordered(_one, todo, 32) if i]
            for i in bad: now.pop(i)
            with open(note + ".tmp", "w") as f: json.dump({**now, "v": CUT}, f)
            os.replace(note + ".tmp", note)
        return len(todo)


PICTURES = Pics()


def _one(img):
    try: PICTURES.make(img); return ""
    except Exception as e: print("picture", img, repr(e)); return img


# ---- answers for the mod: numbers as the size of an empty picture, 256 to a row, because item numbers go above 9999
def picture(v):
    v = max(0, min(65535, int(v))); w, h = v % 256 + 1, v // 256 + 1; part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress((b"\0" + bytes(4 * w)) * h, 1)) + part(b"IEND", b"")


ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "skins")


def pointers(d):
    """The cursors of a pack as they are in the game, four times larger."""
    from PIL import Image
    im, n = Image.new("RGBA", (1170, 660)), 0
    for w in ("default", "default_team", "default_enemy", "attack_enemy", "attack_team", "attack_illegal", "move", "spell_default", "spell_enemy", "spell_illegal", "learn_ability", "coach"):
        try: b = open(f"{d}/cursor_{w}.bmp", "rb").read(); at, x, y, bits = *struct.unpack("<I", b[10:14]), *struct.unpack("<ii", b[18:26]), *struct.unpack("<H", b[28:30])
        except OSError: continue
        one = Image.frombytes("RGBA", (x, abs(y)), b[at:at + x * abs(y) * 4], "raw", "BGRA", 0, -1 if y > 0 else 1) if bits == 32 else Image.open(io.BytesIO(b)).convert("RGBA")
        one = one.resize((one.width * 4, one.height * 4), Image.LANCZOS); im.alpha_composite(one, (120 + n % 4 * 250, 90 + n // 4 * 180)); n += 1
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def big(sk, i):
    """The large picture of a thing that has no 3D view: the loading screen itself, for the rest the picture of the item."""
    x = next((l[i] for l in (*(l for w, l in sk.c()["world"].items() if w != "terrain"), *(h["items"] for h in sk.c()["heroes"].values())) if i in l), None)
    if not x: raise ValueError("unknown item")
    if d := sk.c()["files"].get(i, {}).get("cursor"): return pointers(f"{GAME}/dota/{d}")
    f = next((b for a, b, _ in sk.c()["files"][i].get("swap", ()) if a == SCREEN), None)
    if not f and not x["img"]: raise ValueError("no picture")
    f = f + "_c" if f else picture_of(x["img"]); im = texture(Pak(GAME + "/dota/pak01_dir.vpk", {f}).read(f)).convert("RGBA"); im.thumbnail((1170, 660)); b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


CLIP = (["clip"], ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"]) if WIN else (["pbcopy"], ["pbpaste"]) if sys.platform == "darwin" else (["wl-copy"], ["wl-paste", "-n"]); QUIET = {"creationflags": 0x08000000} if WIN else {}      # no console window over the game


def reply(sk, path, q, restart):
    """The picture for a request of the mod: a button's icon or a number."""
    if path.startswith("/sk/ic/"):
        with open(os.path.join(ICONS, os.path.basename(path)), "rb") as f: return f.read()
    if path == "/sk/pic.png":
        img = "econ/" + q.get("p", ""); assert picture_of(img)[-7:] == ".vtex_c" and ".." not in img; return sk.pics.get(img)
    if path == "/sk/big.png": return big(sk, q.get("i", ""))
    return picture(answer(sk, path, q, restart))


def answer(sk, path, q, restart):
    """One request of the mod ("/sk/<name>.png"). Every number is checked against the catalogue. restart() starts Dota again."""
    n = lambda k, d=-1: int(q[k]) if q.get(k, "").isdigit() else d; h = sk.hero(n("h")) if "h" in q else None; name = path[4:].removesuffix(".png")
    if "h" in q and not h: raise ValueError("unknown hero")
    if name == "get": return sk.get(h, n("k"), q.get("w"))
    if name == "wear": sk.st["last"] = n("h"); sk.wear(h, q.get("a", "")[:400])
    elif name == "active":
        if "o" in q: sk.switch(h, n("o"))
        return sk.of(h)["active"]
    elif name == "own": sk.own(h, n("i"))
    elif name == "world":
        v = (sk.mine if q.get("w") == "own" else sk.world)(q.get("k"), n("i") if "i" in q else None)
        if "i" not in q: return v
    elif name == "colour":                 # own colours: how many; half w of the colour n (12 bits each); or a new one
        if "v" in q: return sk.own_colour(q["v"])
        l = sk.st.get("colours", []); return len(l) if "n" not in q else int(l[n("n")][1:], 16) >> 12 * (1 - n("w")) & 4095 if 0 <= n("n") < len(l) else 0
    elif name == "gem":
        if "v" not in q: return sk.gem(h, n("i"))
        sk.gem(h, n("i"), n("v"))
    elif name == "fav":
        if q.get("w") not in ("add", "del"): return sk.favs(h, n("n") if "n" in q else None, n("k"), q.get("w"))
        sk.fav(h, q["w"], q.get("a", "")[:600])
    elif name == "prog":                 # percent + 101 x (0 a hero, 1 the match, 2 into Dota) + 303 x seconds left; w=who: the hero's number
        p, left, what = sk.progress(); d = (sk.cat or {"heroes": {}})["heroes"].get(what)      # not c(): apply() holds that lock until it is done
        return (d["id"] if d else 0) if q.get("w") == "who" else p + 101 * {"match": 1, "write": 2}.get(what, 0) + 303 * left
    elif name == "last": return sk.st.get("last", 0)
    elif name == "mark": return sk.started()
    elif name == "live": return sk.live(h, n("m", 0), n("a"), n("g") == 1, q.get("k", "courier"))
    elif name == "home": return sk.home(n("m", 0))
    elif name == "now": return sk.mark()
    elif name == "star":
        if "i" not in q: l = sk.st.get("stars", {}).get(h, []); return l[n("n")] if 0 <= n("n") < len(l) else 0
        sk.star(h, n("i"))
    elif name == "marks":                # which heroes have a look: 15 of them in one number, in the order of the catalogue in the mod
        ids = [d["id"] for _, d in sorted(sk.c()["heroes"].items(), key=lambda t: t[1]["en"])]; have = set(sk.heroes_with()); g = max(0, n("n")) * 15
        return sum(1 << b for b, i in enumerate(ids[g:g + 15]) if i in have)
    elif name == "copy": subprocess.run(CLIP[0], input=sk.text(h).encode(), timeout=9, check=True, **QUIET); return 1
    elif name == "paste": return sk.paste(subprocess.run(CLIP[1], capture_output=True, timeout=9, **QUIET).stdout.decode("utf-8", "replace"))
    elif name == "on":
        if "v" not in q: return int(sk.st["on"])
        sk.switch_on(n("v"))
    elif name == "apply":
        if not sk.busy:
            sk.busy = True
            def work():
                sk.apply()
                if n("go") == 1: restart()
            threading.Thread(target=work, daemon=True).start()
    elif name != "state": raise ValueError("unknown request")
    if name not in ("state", "apply"): sk.ahead()
    return sk.number()


def pieces(k):
    """Every chosen hero whose piece is missing, several at a time: after a change of this program or of Dota all of them are, and one after another takes a minute."""
    missing = [i for i, st in enumerate(k.parts()) if not k.ready(k.c(), st)]
    if sys.platform != "linux" or len(missing) < 2: return      # macOS must not fork here
    import multiprocessing; k.game(); global piece
    def piece(i): k.made_part(k.c(), k.parts()[i])
    with concurrent.futures.ProcessPoolExecutor(min(6, os.cpu_count() or 1), multiprocessing.get_context("fork")) as e: [f.exception() for f in [e.submit(piece, i) for i in missing]]      # what fails here fails again in apply(), which says so


if __name__ == "__main__":
    c = catalog() if "update" in sys.argv else refresh(); print({"heroes": len(c["heroes"]), "items": sum(len(h["items"]) for h in c["heroes"].values()), "sets": sum(len(h["sets"]) for h in c["heroes"].values()), **{w: len(v) for w, v in c["world"].items()}, "dropped": c["dropped"], "pictures": PICTURES.all(c)})
    if {"update", "again"} & {*sys.argv}:      # after a Dota update (minify-repatch.sh) or with new code (install.sh): the same looks, made anew
        k = Skins(cat=c)
        if k.st["applied"]: pieces(k)
        if k.st["applied"]: want = k.st["applied"]; k.wanted = lambda: want; print("files", k.apply())

"""Gems for the skins section: changes copies of Valve's compiled files, so the colour, the trail or the animation of a gem is in the file itself.
prism: the colour of the effects; trail: an effect that a courier carries; dance: animations of a kinetic gem."""
import colorsys, functools, re, struct, zlib
import numpy as np
import collections
import refit

NATIVE = (15, 16)      # Valve's particles read the colour of a gem from control point 15 and its strength from 16


class Flagged(str):
    """A text with a mark: the name of another file of the game."""
    flag = 0


def marked(name, v):
    """The text `name` with the mark of `v`: without it Dota refuses the whole model (seen 2026-12-25, "a value without a resource reference")."""
    q = Flagged(name); q.flag = getattr(v, "flag", 0); return q


class Tree(refit.KV3):
    """The same reader, but the marks of texts are kept, so that the tree can be written again."""
    brief = True
    @property
    def tree(self):
        if self._tree is None: self._tree = self.read()
        return self._tree

    def read(self):
        """The tree of plain values. What KV3.value() does, but numbers come in one go: a hero has a million of them, and "Apply" waited for that."""
        d, blobs, two, five = self.d, self.blobs, bool(self.n2), self.alt is not None; low = 0x3f if self.ver >= 3 else 0x7f; words = [n.decode(errors="surrogateescape") for n in self.names]
        if refit.FAST and (l := refit.FAST.read(d, words, low, bool(blobs), two, (self.c1, self.c2, self.c4, self.c8, self.t if five else self.str), (*self.alt, self.end1) if five else None, self.t, self.obj if five else 0, self.h[24] if five else 0, Flagged, RAW)): self.t = l[1]; return l[0]
        d = bytes(d)
        def reach(at, n, code): return struct.unpack_from(f"<{n}{code}", d, at) if n > 0 else ()
        def part(c1, c2, c4, c8, end):      # the numbers of one half of the block, by their size
            n = (c8 - c4) // 4; m = (end - c8) // 8; return [[c1, 0, 0, 0], [*(reach(c2, (c4 - c2) // 2, c) for c in "hH"), *(reach(c4, n, c) for c in "iIf"), *(reach(c8, m, c) for c in "qQd")]]
        if five: halves = [part(self.c1, self.c2, self.c4, self.c8, self.t), part(*self.alt, self.end1)]; sizes = iter(reach(self.obj, self.h[24], "I"))
        else: halves = [part(self.c1, self.c2, self.c4, self.c8, self.str)]
        (p, (h2, u2, i4, u4, f4, q8, u8, f8)), at = halves[0], self.t      # p: how far each size has been read
        def kind():
            nonlocal at
            t = d[at]; at += 1; mark = 0
            if t & 0x80: mark = d[at]; at += 1
            return t & low, mark
        def many(n, t, mark):               # n values of one kind
            nonlocal p, h2, u2, i4, u4, f4, q8, u8, f8
            if t in refit.FIXED: return [refit.FIXED[t]] * n
            if t in (19, 11, 12): i = p[2]; p[2] = i + n; l = (f4 if t == 19 else i4 if t == 11 else u4)[i:i + n]
            elif t in (5, 3, 4): i = p[3]; p[3] = i + n; l = (f8 if t == 5 else q8 if t == 3 else u8)[i:i + n]
            elif t in (2, 22, 23): i = p[0]; p[0] = i + n; l = d[i:i + n]; l = [x != 0 for x in l] if t == 2 else l if t == 23 else struct.unpack(f"<{n}b", l)
            elif t in (20, 21) and two: i = p[1]; p[1] = i + n; l = (h2 if t == 20 else u2)[i:i + n]
            elif t in (20, 21): i = p[2]; p[2] = i + n; l = i4[i:i + n]
            else: return [one(t, mark) for _ in range(n)]
            if mark: raise ValueError(f"mark {mark} on type {t} is not supported")
            if len(l) != n: raise ValueError("the block ends too early")
            return list(l)
        def one(t, mark):
            nonlocal at, p, h2, u2, i4, u4, f4, q8, u8, f8
            if t == 6:
                i = i4[p[2]]; p[2] += 1; v = words[i] if i >= 0 else ""
                if mark:
                    if mark not in (1, 2) and not blobs: raise ValueError(f"mark {mark} on type {t} is not supported")
                    v = Flagged(v); v.flag = mark
                return v
            if t == 9:
                if mark: raise ValueError(f"mark {mark} on type {t} is not supported")
                if five: n = next(sizes)
                else: n = i4[p[2]]; p[2] += 1
                out = {}
                for _ in range(n):
                    k = words[i4[p[2]]]; p[2] += 1; t = d[at]; at += 1; mark = 0
                    if t & 0x80: mark = d[at]; at += 1
                    t &= low
                    if t == 19 and not mark: out[k] = f4[p[2]]; p[2] += 1
                    elif t in refit.FIXED: out[k] = refit.FIXED[t]
                    else: out[k] = one(t, mark)
                return out
            if t in (8, 10, 24, 25):
                if mark: raise ValueError(f"mark {mark} on type {t} is not supported")
                if t in (8, 10): n = i4[p[2]]; p[2] += 1
                else: n = d[p[0]]; p[0] += 1
                if t == 8: return [one(*kind()) for _ in range(n)]
                k = kind()
                if t != 25: return many(n, *k)
                halves.reverse(); p, (h2, u2, i4, u4, f4, q8, u8, f8) = halves[0]; v = many(n, *k)
                halves.reverse(); p, (h2, u2, i4, u4, f4, q8, u8, f8) = halves[0]; return v
            if t == 7:
                if blobs: return RAW
                n = i4[p[2]]; i = p[0]; p[2] += 1; p[0] = i + n; return d[i:i + n]
            if t not in KNOWN: raise ValueError(f"value type {t} is not supported")
            return many(1, t, mark)[0]
        out = one(*kind()); self.t = at; return out


KNOWN = {*refit.FIXED, 2, 3, 4, 5, 11, 12, 19, 20, 21, 22, 23}
RAW = object()                                   # the place of raw bytes that stand behind the tree in the same order; short ones lie inside it and are read as bytes


def full(d):
    """The tree of the block `d` with its raw bytes in their places, for the blocks that Valve packs with LZ4: materials."""
    k = Tree(d); t = k.tree
    if not k.blobs: return t
    if (k.h[0] if k.ver == 5 else k.comp) != 1: raise ValueError("raw bytes in another packing")
    sizes = struct.unpack_from(f"<{k.blobs}I", k.d, k.t); at, p, done, got = k.t + 4 * k.blobs + 4, 0, b"", []
    for n in sizes:
        l = b""
        while len(l) < n: z, = struct.unpack_from("<H", k.d, at); x = refit.unlz4(k.tail[p:p + z], min(n - len(l), 16384), done); at, p, done, l = at + 2, p + z, done + x, l + x
        got.append(l)
    got = iter(got); fill = lambda v: next(got) if v is RAW else {a: fill(x) for a, x in v.items()} if isinstance(v, dict) else [fill(x) for x in v] if isinstance(v, list) else v
    return fill(t)


def write(tree, guid, raw=None):
    """A tree as a block of format 2. raw = (sizes, the pieces as they were packed): format 4 with zstd, the raw bytes are not touched."""
    if refit.FAST and (l := refit.FAST.write(tree, Flagged, RAW if raw else None)): ints, dbl, text, _, wide, *count, lumps = l; return _write(ints, dbl, text, wide, count, lumps, guid, raw)
    names, ints, dbl, types, lumps, count = {}, [], [], bytearray(), [], [0, 0]; kind, whole, real, eight, more = types.append, ints.append, struct.Struct("<d").pack, struct.Struct("<q").pack, dbl.append
    def put(v):
        c = type(v)
        if c is float:
            if v == 0.0: kind(17)
            elif v == 1.0: kind(18)
            else: kind(5); more(real(v))
        elif c is dict:
            kind(9); count[0] += 1; whole(len(v))
            for k, x in v.items():
                whole(names.setdefault(k, len(names))); c = type(x)
                if c is float and x != 0.0 and x != 1.0: kind(5); more(real(x))
                elif c is int and 1 < x < 1 << 63: kind(3); more(eight(x))
                elif c is str: kind(6); whole(names.setdefault(x, len(names)) if x else -1)
                else: put(x)
        elif c is list:
            kind(8); count[1] += 1; whole(len(v)); c = set(map(type, v))
            if c == {float}: types.extend([17 if x == 0.0 else 18 if x == 1.0 else 5 for x in v]); dbl.extend([real(x) for x in v if x != 0.0 and x != 1.0])
            elif c == {int} and max(v) < 1 << 63: types.extend([15 + x if x == 0 or x == 1 else 3 for x in v]); dbl.extend([eight(x) for x in v if x != 0 and x != 1])
            else:
                for x in v: put(x)
        elif c is int:
            if v in (0, 1): kind(15 + v)
            elif v >= 1 << 63: kind(4); more(struct.pack("<Q", v))
            else: kind(3); more(eight(v))
        elif c is str: kind(6); whole(names.setdefault(v, len(names)) if v else -1)
        elif c is Flagged: types.extend((0x86, v.flag) if v.flag else (6,)); whole(names.setdefault(str(v), len(names)) if v else -1)
        elif c is bool: kind(13 if v else 14)
        elif v is None: kind(1)
        elif v is RAW:
            if not raw: raise ValueError("raw bytes would be lost")
            kind(7)
        elif isinstance(v, bytes): kind(7); lumps.append(v)
        else: put(int(v) if isinstance(v, int) else float(v) if isinstance(v, float) else str(v) if isinstance(v, str) else list(v) if isinstance(v, list) else dict(v.items()))      # what numpy and the like bring
    put(tree); return _write(struct.pack(f"<I{len(ints)}i", len(names), *ints), b"".join(dbl), b"".join(n.encode(errors="surrogateescape") + b"\0" for n in names) + bytes(types), len(dbl), count, lumps, guid, raw)


def _write(ints, dbl, text, wide, count, lumps, guid, raw):
    """The block of what write() has counted: the whole numbers, the wide ones, the names with the types behind them."""
    count = [min(n, 65535) for n in count]; d = ints; d += b"\0" * (-len(d) % 8) + dbl + text; ints = len(ints) // 4
    if raw:
        from compression.zstd import compress, CompressionParameter as C
        d += raw[0] + b"\x00\xdd\xee\xff"; one = compress(d, options={C.compression_level: 3, C.checksum_flag: 1}); n = len(raw[0]) // 4
        return b"\x043VK" + guid + struct.pack("<IHHIIIIHHIIIIII", 2, 0, 0, 0, ints, wide, len(text), *count, len(d), len(one) + len(raw[1]), n, sum(struct.unpack(f"<{n}I", raw[0])), 0, 0) + one + raw[1] + b"\x00\xdd\xee\xff"
    if lumps:                                            # raw bytes lie behind the tree, packed: inside it Dota refuses them ("Exceeded blob count", seen 2026-12-25: the material was pink)
        put = [refit.literal(v[i:i + 16384]) for v in lumps for i in range(0, len(v), 16384)]; d += struct.pack(f"<{len(lumps)}I", *map(len, lumps)) + b"\x00\xdd\xee\xff" + struct.pack(f"<{len(put)}H", *map(len, put)); one = refit.literal(d)
        return b"\x023VK" + guid + struct.pack("<IHHIIIIHHIIII", 1, 0, 16384, 0, ints, wide, len(text), *count, len(d), len(one), len(lumps), sum(map(len, lumps))) + one + b"".join(put) + b"\x00\xdd\xee\xff"
    d += b"\x00\xdd\xee\xff"
    return b"\x023VK" + guid + struct.pack("<IHHIIIIHHIIII", 0, 0, 0, 0, ints, wide, len(text), *count, len(d), len(d), 0, 0) + d


def rebuild(b, new):
    """The compiled file `b` with some of its blocks, {kind: bytes}, replaced or added."""
    v = memoryview(b); t = [(k, new.get(k, v[s:s + z])) for _, k, s, z in refit.blocks(b)]; return bundle(b, t + [(k, v) for k, v in new.items() if k not in dict(t)])


def bundle(b, t):
    """The compiled file `b` made of the blocks t = [(kind, bytes)]."""
    size, head, ver = struct.unpack_from("<IHH", b); out, at, body = [], 16 + 12 * len(t), []
    for i, (k, v) in enumerate(t):
        n = -at % 16; at += n; out.append(k.encode() + struct.pack("<II", at - (16 + 12 * i + 4), len(v))); body += bytes(n), v; at += len(v)
    return b"".join((struct.pack("<IHHII", at, head, ver, 8, len(t)), *out, *body, memoryview(b)[size:]))      # what follows the described part (streamed data) stays behind it


def data(b): return next(b[s:s + z] for _, k, s, z in refit.blocks(b) if k == "DATA")


def nodes(o):
    """Every {..} inside `o`, from the outside in."""
    if refit.FAST: return refit.FAST.nodes(o)
    out, wait = [], [o]
    while wait:
        o = wait.pop()
        if type(o) is dict: out.append(o); o = o.values()
        elif type(o) is not list: continue
        wait += [v for v in o if type(v) is dict or type(v) is list][::-1]
    return out


def native(t): return any(isinstance(v, int) and not isinstance(v, bool) and v in NATIVE for o in nodes(t) for k, v in o.items() if k in ("m_nCPInput", "m_nControlPoint", "m_nInputControlPoint", "m_nOpScaleCP") )


def tint(c, rgb):
    """The colour `c` as a gem paints it: its brightness, the hue of the gem. White becomes the gem's colour too."""
    h, s, top = colorsys.rgb_to_hsv(*(x / 255 for x in rgb)); v = max(min(max(float(x), 0), 255) for x in c[:3]) / 255
    return [int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, s, v * max(top, .6))] + list(c[3:])


def children(b):
    t = Tree(data(b)).tree; return [str(c["m_ChildRef"]) for c in t.get("m_Children") or () if isinstance(c, dict) and c.get("m_ChildRef")]


def colours(t): return [(o, k, v) for o in nodes(t) for k, v in o.items() if "olor" in k and "HSV" not in k and isinstance(v, list) and len(v) in (3, 4) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)]


def paints(t):
    """Does a colour change this effect at all? Some only hold others together, or are black."""
    return native(t) or bool(t.get("m_Renderers")) and (not colours(t) or any(any(v[:3]) for _, _, v in colours(t)))


def pictures(t):
    """The places in an effect that name a picture whose colours are seen: not the ones that bend or mask."""
    return [(o, k, v) for r in t.get("m_Renderers") or () if isinstance(r, dict) for o in nodes(r) for k, v in o.items() if isinstance(v, str) and v.endswith(".vtex")
            and not re.search(r"(?i)normal|motion|distort|warp|mask", k) and "DISTORT" not in str(o.get("m_nTextureType")) and "NORMAL" not in str(o.get("m_nTextureType"))]


def prism(b, rgb, grey=lambda name: name, child=lambda name: name, solid=lambda name: name):
    """The particle file `b` in the colour of a prismatic gem. solid(name of a model or a material in it) -> the name of the painted one. child(name of a part of it) -> the name of the painted one. grey(name of a picture) -> the name of the same one without colours: a golden picture would stay golden under any gem."""
    d = data(b); t = Tree(d).tree; new = {}; rs = t.get("m_Renderers") or []
    # what bends the picture behind it, and what darkens or lightens it (there middle grey changes nothing): the colour of a gem on their neutral places would show the whole square (Shadow Fiend's hands, seen 2026-12-25)
    bends = {id(o) for r in rs if r.get("m_bRefract") for o in nodes(r)}; soft = rs and all(r.get("m_bRefract") or "MOD2X" in str(r.get("m_nOutputBlendMode")) for r in rs); strong = lambda v: max(v[:3]) - min(v[:3]) > .15 * max(v[:3])
    for o, k, v, way in [(*x, grey) for x in pictures(t) if id(x[0]) not in bends] + [(c, "m_ChildRef", c["m_ChildRef"], child) for c in t.get("m_Children") or () if isinstance(c, dict) and c.get("m_ChildRef")] + [
            (o, k, v, solid) for r in t.get("m_Renderers") or () for o in nodes(r) for k, v in o.items() if isinstance(v, str) and v.endswith((".vmat", ".vmdl"))]:
        if (g := way(str(v))) != v: q = o[k] = Flagged(g); q.flag = getattr(v, "flag", 0); new[str(v)] = g
    scale = {id(v) for r in t.get("m_Renderers") or () for _, _, v in colours(r)}      # these multiply the colour of a particle: twice the gem would be another colour
    for o, k, v in [x for x in colours(t) if not soft or strong(x[2])]: o[k] = [int(max(min(max(float(x), 0), 255) for x in v[:3]))] * 3 + list(v[3:]) if id(v) in scale else tint(v, rgb)
    if rs and not soft and "m_ConstantColor" not in t: t["m_ConstantColor"] = tint([255, 255, 255, 255], rgb)      # white when nothing is said
    if native(t):
        world = {"_class": "C_OP_SetControlPointPositions", "m_bUseWorldLocation": True}
        for n, cp in enumerate((15, 16, 15, 16), 1): world[f"m_nCP{n}"] = cp; world[f"m_vecCP{n}Pos"] = [float(x) for x in rgb] if cp == 15 else [1.0, 0.0, 0.0]
        t["m_PreEmissionOperators"] = [world] + list(t.get("m_PreEmissionOperators") or [])
    return renamed(b, new, t)


def renamed(b, new, t=None):
    """The compiled file `b` that asks for other files: {name: new name}. t: its changed contents."""
    d = data(b); old = {n.lower(): v for n, v in new.items()}
    if t is None:
        t = Tree(d).tree
        for o in nodes(t):
            for k, v in o.items():
                if isinstance(v, str) and str(v).lower() in old: o[k] = Flagged(old[str(v).lower()]); o[k].flag = getattr(v, "flag", 0)
    left = {str(x).lower() for o in nodes(t) for v in o.values() for x in (v if type(v) is list else (v,)) if isinstance(x, str)} if new else ()      # a name can be used once more where it is not changed (a picture that also bends the light, a model that also gives places): out of the list, Dota does not load it
    refs = [(number(old[n.lower()]), old[n.lower()]) if n.lower() in old else (h, n) for h, n in needs(b)] + [(h, n) for h, n in needs(b) if n.lower() in old and n.lower() in left]
    return rebuild(b, {"DATA": write(t, d[4:20]), **({"RERL": asks(refs)} if new else {})})


def stuff(b, dye, rgb):
    """The compiled material `b` of an effect in the colour of a gem. dye(name of a picture) -> the name of the painted one. The colours in its numbers too: the light on its rim, or all of it when the picture is only white (the dome of Faceless Void's arcana stayed red, seen 2026-12-25)."""
    new = {n: g for _, n in needs(b) if n.endswith(".vtex") and not re.search(r"(?i)normal|_nrm|mask", n) and (g := dye(n)) != n}; d = data(b); told = False
    if d[1:4] == b"3VK":
        t = full(d)
        for o in nodes(t):
            for k, v in o.items():
                if isinstance(v, str) and str(v) in new: o[k] = Flagged(new[str(v)]); o[k].flag = getattr(v, "flag", 0)
        for x in t.get("m_vectorParams") or ():
            name = str(x.get("m_name")); v = x.get("m_value")
            if "olor" in name and isinstance(v, list) and len(v) > 2 and max(v[:3]) - min(v[:3]) > .15 * max(v[:3]):
                over = "Light" not in name and "Specular" not in name and "Bloom" not in name and any(str(p.get("m_name")) == "g_tColor" and "/gem/" in str(p.get("m_pValue")) for p in t.get("m_textureParams") or ())      # it multiplies a picture that has the colour already
                x["m_value"] = [max(v[:3]) * (1 if over else q / max(rgb)) for q in rgb] + v[3:]; told = True
        d = write(t, d[4:20])
    else:                                                # the oldest way of writing keeps only the numbers of the names
        for a, n in new.items(): d = d.replace(struct.pack("<Q", number(a)), struct.pack("<Q", number(n)))
    return rebuild(b, {"DATA": d, "RERL": asks([(number(new[n]), new[n]) if n in new else (h, n) for h, n in needs(b)])}) if new or told else b


def stand(throne, model, b, name=None, own=None):
    """An effect for the page of a hero that shows the model `model` (its file: b) under him, and the effect `name` (its file: own) that the page had there. throne: the effect in which Valve shows the throne of Wraith King's arcana."""
    d = data(throne); t = Tree(d).tree; here = {"m_nType": "PT_TYPE_CONTROL_POINT", "m_nControlPoint": 20}
    try: moving = any("ACT_DOTA_LOADOUT" in names(q) for q in moves(b)[0].tree["m_animArray"])
    except (ValueError, KeyError, TypeError, StopIteration): moving = False      # a plain stone
    look = t["m_Renderers"][0]; old = look["m_ModelList"][0]["m_model"]; look["m_ModelList"][0]["m_model"] = marked(model, old)
    if not moving: look.pop("m_bAnimated"); look.pop("m_ActivityName"); look.pop("m_bForceLoopingAnimation")
    t["m_PreEmissionOperators"] = []; t["m_Initializers"] = [{**q, "m_TransformInput": dict(here)} if q["_class"] == "C_INIT_CreateWithinSphereTransform" else q for q in t["m_Initializers"]]
    t["m_Operators"] = [{"_class": "C_OP_RemapTransformOrientationToRotations", "m_TransformInput": dict(here)}, {"_class": "C_OP_SetToCP", "m_nControlPointNumber": 20}]      # it stays, where Valve's goes after three seconds
    seen = twin(next((c for c in Tree(data(own)).tree.get("m_controlPointConfigurations") or () if str(c.get("m_name")) == "loadout"), {})) if own else {}
    t["m_controlPointConfigurations"] = [{"m_name": n, "m_drivers": [*(seen.get("m_drivers") or [{"m_iControlPoint": 0, "m_iAttachType": "PATTACH_ABSORIGIN_FOLLOW", "m_entityName": "self"}]), {"m_iControlPoint": 20, "m_iAttachType": "PATTACH_ABSORIGIN", "m_entityName": "self"}]} for n in ("preview", "loadout")]
    if own: t["m_Children"] = [{"m_ChildRef": marked(name, old)}]
    return rebuild(throne, {"DATA": write(t, d[4:20]), "RERL": asks([(number(n), n) for n in (model, *([name] if own else ()))])})


def reskinned(b, n):
    """The model `b` whose usual look is its look number n."""
    g = Tree(data(b)).tree.get("m_materialGroups") or []
    if not 0 < n < len(g): return b
    return clad(b, {str(a): str(z) for a, z in zip(g[0]["m_materials"], g[n]["m_materials"]) if str(a) != str(z)})


def clad(b, names):
    """The model `b` in other materials: {name: new name}."""
    t = Tree(data(b)).tree
    if any(t["m_refMeshes"]): raise ValueError("the meshes lie in other files")
    for g in t.get("m_materialGroups") or (): g["m_materials"] = [marked(names[str(m)], m) if str(m) in names else m for m in g["m_materials"]]
    out = [(k, mesh(b[s:s + z], {a.encode(): n.encode() for a, n in names.items()}) if k == "MDAT" else write(t, b[s + 4:s + 20]) if k == "DATA" else asks([(number(names[n]), names[n]) if n in names else (h, n) for h, n in needs(b)]) if k == "RERL" else b[s:s + z]) for _, k, s, z in refit.blocks(b)]
    return bundle(b, out)


def joined(c): return c[..., 0] << 11 | c[..., 1] << 5 | c[..., 2]


def ends(b, split=True):
    """The compiled picture `b` as blocks of DXT1 or DXT5: (where they start, the blocks, the two colours of each one from 0 to 1), or None when it is kept in another way."""
    size = struct.unpack_from("<I", b)[0]; s = next(s for _, k, s, _ in refit.blocks(b) if k == "DATA"); step = {1: 8, 2: 16}.get(b[s + 26])
    if not step or (len(b) - size) % step or len(b) == size: return None
    a = np.frombuffer(b, np.uint8, offset=size).reshape(-1, step).copy(); two = a[:, -8:-4].copy().view("<u2").astype(int)
    return (size, a, two) if not split else (size, a, np.stack([(two >> 11) / 31, (two >> 5 & 63) / 63, (two & 31) / 31], -1))


ALL = np.stack([np.arange(1 << 16) >> 11, np.arange(1 << 16) >> 5 & 63, np.arange(1 << 16) & 31], -1) / [31, 63, 31]      # every colour that such a block can have: a table is ten times as fast as counting block by block
TOP, SPAN = ALL.max(-1).astype("f4"), np.ptp(ALL, axis=-1).astype("f4"); LEVEL = np.rint((.6 * ALL.max(-1) + .4 * (ALL @ [.3, .59, .11])) * 31).astype(int)
HUES = (lambda top, low: (top, low, ALL - low[:, None], np.maximum(np.linalg.norm(ALL - low[:, None], axis=-1), .01), (top - low) / np.maximum(top, .01)))(ALL.max(-1), ALL.min(-1))      # of each colour, for shine(): the brightest and the darkest part, what is left without the grey, how much that is, how strong it is


def dyed(b, size, a, new):
    """The picture `b` whose blocks `a` have the colours `new`, as Dota writes them: five, six and five bits."""
    if refit.FAST: return refit.FAST.dyed(b, size, a.shape[1], np.ascontiguousarray(new, "<u2"))
    two = a[:, -8:-4].copy().view("<u2").astype(int); pick = a[:, -4:].copy().view("<u4")[:, 0]
    if a.shape[1] == 8:                                  # here the order of the two colours says whether the block can be transparent
        solid = two[:, 0] > two[:, 1]; flat = solid & (new[:, 0] == new[:, 1]); turn = solid & (new[:, 0] < new[:, 1]) | ~solid & (new[:, 0] > new[:, 1])
        new[turn] = new[turn][:, ::-1]; pick = np.where(turn, np.where(solid, pick ^ 0x55555555, pick ^ (~pick >> 1 & 0x55555555)), pick); pick = np.where(flat, 0, pick)
    a[:, -8:-4] = new.astype("<u2").view(np.uint8).reshape(-1, 4); a[:, -4:] = pick.astype("<u4").view(np.uint8).reshape(-1, 4)
    return b[:size] + a.tobytes()


def grey(b, rgb=None, sure=False):
    """The compiled picture `b` without its colours, or in the colour of a gem, or None when it has none, or is kept in a way that is not known here. sure: it has some, as an earlier call has shown."""
    size = struct.unpack_from("<I", b)[0]
    if b[next(s for _, k, s, _ in refit.blocks(b) if k == "DATA") + 26] == 4 and len(b) > size:      # one byte for each colour: small ones, the flare in many effects, the shades of a burning enemy
        a = np.frombuffer(b, np.uint8, offset=size).reshape(-1, 4).copy(); c = a[:, :3] / 255; top = c.max(-1)
        if not sure and ((seen := top > .1).sum() < 1 or np.ptp(c, axis=-1)[seen].mean() < .08): return None
        a[:, :3] = np.rint((.6 * top + .4 * (c @ [.3, .59, .11]))[:, None] * (np.array(rgb) / max(rgb) if rgb else [1, 1, 1]) * 255); return b[:size] + a.tobytes()
    if sure and refit.FAST: return refit.FAST.dyed(b, size, {1: 8, 2: 16}[b[next(s for _, k, s, _ in refit.blocks(b) if k == "DATA") + 26]], shades(rgb and tuple(rgb)), True)
    if not (e := ends(b, False)): return None
    size, a, two = e; big = two[len(two) // 4:]      # the last three quarters are the full size
    if not sure and ((seen := TOP[big] > .1).sum() < 1 or SPAN[big][seen].mean() < .08): return None
    return dyed(b, size, a, shades(rgb and tuple(rgb))[two])


@functools.lru_cache(4)
def shades(rgb):
    """For each of the 65536 colours of a block the one that grey() puts there."""
    v = np.stack([LEVEL, LEVEL * 2 + (LEVEL >> 4), LEVEL], -1); return joined(v * np.array(rgb) // max(rgb) if rgb else v).astype("<u2" if refit.FAST else int)


def shine(b, mask, rgb, runs=False, rim=None, deep=False):
    """The compiled picture `b` of a worn thing whose shining places have the colour of a gem, or None when nothing of it shines."""
    return None if (l := light(b, mask, runs, rim, deep)) is None else lit(b, *l, rgb)


def light(b, mask, runs=False, rim=None, deep=False):
    """(which of the colours of the compiled picture `b` of a worn thing shine, how much each), or None when nothing of it does: the same for every gem. Dota keeps them in another picture, `mask`: in its alpha the model gives light by itself, in its red (runs) a picture of light runs over it.
    Light that is only painted counts too: bright, strong, and of the same tone as the rest of the light or the rim. deep: on a thing that Valve itself lets a gem paint (Terrorblade's) the darker shades of that tone too. A thing without light and without a coloured rim may still have crystals that are only painted: strong, bright, of one tone, on a small part of it."""
    if not (e := ends(b, False)) or not (m := ends(mask, False)) or m[1].shape[1] != 16: return None
    def sizes(b): s = next(s for _, k, s, _ in refit.blocks(b) if k == "DATA"); w, h = struct.unpack_from("<HH", b, s + 20); return [((max(h >> i, 1) + 3) // 4, (max(w >> i, 1) + 3) // 4) for i in reversed(range(b[s + 27]))]      # rows and columns of blocks, the smallest picture first
    if sum(r * c for r, c in sizes(b)) != len(e[1]): return None
    whole = int(np.prod(sizes(mask)[-1]))
    if refit.FAST: lit = np.frombuffer(refit.FAST.alpha(m[1][-whole:]))
    else:
        kinds, which = np.unique(m[1][-whole:, :8].copy().view("<u8")[:, 0], return_inverse=True)      # most blocks of a mask are alike
        x = kinds[:, None].view(np.uint8).astype(np.int64); a, z = x[:, :1], x[:, 1:2]; bits = (x[:, 2:] << 8 * np.arange(6)).sum(1)[:, None] >> 3 * np.arange(16) & 7      # the alpha of a block: two numbers and 16 steps between them
        lit = np.where(bits < 2, np.where(bits, z, a), np.where(a > z, ((8 - bits) * a + (bits - 1) * z) / 7, np.where(bits < 6, ((6 - bits) * a + (bits - 1) * z) / 5, (bits == 7) * 255))) / 255; lit = ((lit.mean(1) + lit.max(1)) / 2)[which]      # a thin line counts
    if runs: lit = np.maximum(lit, ((m[2][-whole:] >> 11) / 31).mean(1))
    def fit(rows, cols):                                 # the mask in as many blocks as this size of the picture has
        q = lit.reshape(sizes(mask)[-1])
        for n, k in ((rows, 0), (cols, 1)):
            cut = np.arange(n) * q.shape[k] // n; q = np.add.reduceat(q, cut, k) / np.diff(np.append(cut, q.shape[k])).reshape((-1, 1) if k == 0 else (1, -1)) if n < q.shape[k] else np.take(q, cut, k)
        return q.ravel()
    # everything but the mask depends on the colour alone: it is counted once for each of the 65536
    size, a, c = e; w = np.clip((np.concatenate([fit(*q) for q in sizes(b)]) - .05) / .3, 0, 1); top, low, own, far, strong = HUES; most = len(w) // 4; used = np.bincount(c.ravel(), minlength=1 << 16)
    own_light = (ALL * (np.bincount(c.ravel(), np.repeat(w, 2), 1 << 16) * strong)[:, None]).sum(0) if (w[most:] > .15).mean() > .004 else None
    painted = 0
    vivid = (top > .75) * (strong > .75); own_paint = (own * (vivid * used)[:, None]).sum(0) if rim is None and own_light is None and .01 < vivid[c[most:]].mean() < .25 else None
    if own_paint is not None and np.linalg.norm(own_paint) < .9 * (far * vivid * used).sum(): own_paint = None
    for tone, up in (rim, 0), (own_light, 0), (own_paint, .15):
        if tone is None: continue
        tone = np.array(tone, float); tone -= tone.min(); tone /= np.linalg.norm(tone) or 1; hot = tone[0] >= max(tone[1:]) and tone[0] > 0; step = lambda v, a: np.clip((v - a) / .2, 0, 1)      # skin, leather and gold are warm too
        if hot and up: continue
        painted = np.maximum(painted, step(own @ tone / far, .7 if deep else .8) * (step(top, .75) * step(strong, .7) if hot else step(top, .15 if deep else .45 + up) * step(strong, .2 if deep else .4)))
    w = np.repeat(w[:, None], 2, 1)
    if np.ndim(painted): w = np.maximum(w, painted[c])
    if (w[most:] > .5).mean() < .002: return None
    some = np.flatnonzero(w > 0); return some.astype("u4"), w.ravel()[some]


def lit(b, some, w, rgb):
    """The compiled picture `b` where the colours `some` are, as much as `w` says, those of a gem."""
    size, a, c = ends(b, False); top, new, w = HUES[0], c.ravel(), w[:, None]; old = new[some]
    new[some] = joined(np.rint((ALL[old] * (1 - w) + (.6 * top + .4 * (ALL @ [.3, .59, .11]))[old][:, None] * np.array(rgb) / max(rgb) * w) * [31, 63, 31]).astype(int)); return dyed(b, size, a, new.reshape(-1, 2))


def cold(b):
    """Is the compiled picture `b` of a reflection blue, green or violet?"""
    if not (e := ends(b, False)): return False
    c = ALL[e[2].ravel()].mean(0); h, s, _ = colorsys.rgb_to_hsv(*c); return s > .3 and .2 < h < .92


def glow(b, rgb, dye, wash, cold=lambda name: False):
    """The compiled material `b` of a worn thing whose light has the colour of a gem. dye(picture, mask, whether light runs over it, colour of its rim or None, whether it asks for the colour of a gem), wash(picture): the name of the painted picture, or the same one. cold(picture): see cold(). A material keeps its numbers in one of two ways of writing."""
    d = data(b); hue = [v / max(rgb) for v in rgb]; kv = d[1:4] == b"3VK" or d[0] == 1
    if (str(Tree(d).tree.get("m_shaderName")) if kv else d[4 + (at := struct.unpack_from("<I", d, 4)[0]):d.index(0, 4 + at)].decode()) != "hero.vfx": return stuff(b, wash, rgb)      # crystal, glass, the whirlwind under Razor: all of it is light
    files_ = {h: n for h, n in needs(b)}
    if kv:
        t = full(d); part = lambda k, v: {str(x["m_name"]): (x, x[v]) for x in t.get(k) or ()}; ints, vectors, pictures_ = part("m_intParams", "m_nValue"), part("m_vectorParams", "m_value"), part("m_textureParams", "m_pValue"); moving = [str(x["m_name"]) for x in t.get("m_dynamicParams") or ()]; gem = "$GemColor" in map(str, t.get("m_renderAttributesUsed") or ()); floats = {k: v for k, (_, v) in part("m_floatParams", "m_flValue").items()}
    else:
        d = bytearray(d); num = lambda o: struct.unpack_from("<I", d, o)[0]; word = lambda o: d[o + num(o):d.index(0, o + num(o))].decode(); l = lambda i, step: [8 + 8 * i + num(8 + 8 * i) + step * n for n in range(num(12 + 8 * i))]
        ints = {word(o): (o, struct.unpack_from("<i", d, o + 4)[0]) for o in l(0, 8)}; vectors = {word(o): (o, list(struct.unpack_from("<4f", d, o + 4))) for o in l(2, 20)}; pictures_ = {word(o): (o, files_.get(struct.unpack_from("<Q", d, o + 8)[0], "")) for o in l(3, 16)}; moving = [word(o) for o in l(4, 12)]; gem = "$GemColor" in [word(o) for o in l(11, 4)]; floats = {word(o): struct.unpack_from("<f", d, o + 4)[0] for o in l(1, 8)}
    new, change = {}, {}; scale = lambda n: floats.get(n, 0); get = lambda n: str(pictures_[n][1]) if n in pictures_ else ""; tone = lambda n: vectors.get(n, (0, [1.0] * 4))[1]
    runs = ints.get("F_DETAIL", (0, 0))[1] in (1, 2); rim = tone("g_vRimLightColor")[:3]; rim = rim if max(rim) - min(rim) > (.1 if scale("g_flRimLightScale") >= 5 else .3) * max(rim) else None
    if (c := get("g_tColor")) and (m := get("g_tMasks1")) and (n := dye(c, m, runs, rim, gem)) != c: new["g_tColor"] = n
    if runs and (c := get("g_tDetail")):                 # a picture that runs over the thing as light
        if (n := wash(c)) != c: new["g_tDetail"] = n
        change["g_vDetail1ColorTint"] = [1.0] * 3 if n != c else hue
    if rim: change["g_vRimLightColor"] = hue
    if gem and "g_vSpecularColor" in moving: change["g_vSpecularColor"] = hue
    # a blue, green or violet reflection is light too (Razor's crest, seen 2026-12-27); a warm one is gold, bronze or copper and stays
    if (c := get("g_tCubeMap")) and scale("g_flCubeMapScalar") >= 1 and cold(c) and (n := wash(c)) != c: new["g_tCubeMap"] = n; change.setdefault("g_vSpecularColor", [1.0] * 3)
    if new or change:
        if max(q := tone("g_vBloomColor")[:3]) - min(q) > .15 * max(q): change["g_vBloomColor"] = hue
    change = {n: [v * max(tone(n)[:3]) for v in c] + list(tone(n)[3:]) for n, c in change.items() if n in vectors}
    if not new and not change: return b
    swap = {get(n): v for n, v in new.items()}; still = [n for n in moving if n not in change]
    if kv:
        for n, c in change.items(): vectors[n][0]["m_value"] = [float(v) for v in c]
        for n, v in new.items(): o = pictures_[n][0]; o["m_pValue"] = marked(v, o["m_pValue"])
        t["m_dynamicParams"] = [x for x in t.get("m_dynamicParams") or () if str(x["m_name"]) in still]; d = write(t, d[4:20])
    else:
        for n, c in change.items(): struct.pack_into("<4f", d, vectors[n][0] + 4, *c)
        for n, v in new.items(): struct.pack_into("<Q", d, pictures_[n][0] + 8, number(v))
        rows = [(num(o) + o, num(o + 4) + o + 4, num(o + 8)) for o, n in zip(l(4, 12), moving) if n in still]
        for o, (a, z, n) in zip(l(4, 12), rows): struct.pack_into("<III", d, o, a - o, z - o - 4, n)      # a list without some of its rows: places are counted from the row itself
        struct.pack_into("<I", d, 8 + 8 * 4 + 4, len(rows)); d = bytes(d)
    return rebuild(b, {"DATA": d, **({"RERL": asks([(number(swap[n]), swap[n]) if n in swap else (h, n) for h, n in needs(b)])} if new else {})})


def lighten(t): return [o for o in t.get("m_Renderers") or [] if "LIGHTEN" in str(o.get("m_nOutputBlendMode"))]


def unveil(b):
    """The particle file without the blend mode that paints a see-through 3D view black behind the glow (Naga's tail, 27 files in all)."""
    d = data(b); t = Tree(d).tree
    for o in lighten(t): o["m_nOutputBlendMode"] = Flagged("PARTICLE_OUTPUT_BLEND_MODE_ADD") if isinstance(o["m_nOutputBlendMode"], Flagged) else "PARTICLE_OUTPUT_BLEND_MODE_ADD"; k = o.get("m_flOverbrightFactor", 1.0); o["m_flOverbrightFactor"] = k * 0.4 if isinstance(k, float) else k      # added light is brighter than the lighter of two
    return rebuild(b, {"DATA": write(t, d[4:20])})


def names(q): return [str(x["m_name"]) for x in q.get("m_activityArray") or ()]


def words(b):
    """The names used in the two lists of a model's animations."""
    out = []
    for _, k, s, z in refit.blocks(b):
        if k in ("ANIM", "ASEQ") and b[s + 1:s + 4] == b"3VK":
            try: out += refit.KV3(b[s:s + z]).names
            except ValueError: pass
    return out


def dances(b):
    """{modifier: activities} of a hero's compiled model: the animations that can take the place of the usual ones."""
    out = {}
    for q in moves(b)[0].tree["m_animArray"]:
        a = names(q); acts = {n for n in a if n.startswith("ACT_")}
        for m in a:
            if m not in acts: out.setdefault(m, set()).update(acts)
    return out


def dance(b, mods, taunt=None):
    """The model `b` where the usual animations move like the ones made for `mods`, and every taunt like the one called `taunt`. In a match Dota does not look at the names here, so the names stay and what stands under them is changed."""
    d = next((b[s:s + z] for _, k, s, z in refit.blocks(b) if k == "ANIM"), None)
    if not d or not (k := Tree(d)).tree.get("m_segmentArray"): return b      # it borrows them all from the usual body, which is changed itself
    k, raw = moves(b, k); qs = [q for q in k.tree["m_animArray"] if names(q)]; keep = ("m_name", "m_activityArray"); new = {}
    cases, mods = {}, {m: n for n, m in enumerate(mods)}                          # some need two names at once (Legion Commander's "dualwield" and "arcana"); the one with the most of them wins, as in the game, then the one named last
    for q in qs:
        if has := mods.keys() & names(q): cases.setdefault(tuple(sorted(set(names(q)) - has)), {}).setdefault((len(has), max(mods[m] for m in has)), []).append(q)
    for case, l in cases.items():
        mine = l[max(l)]
        for n, q in enumerate(q for q in qs if tuple(sorted(set(names(q)))) == case): new[id(q)] = (q, mine[n % len(mine)])
    if taunt:
        mine = [q for q in qs if taunt in names(q) and "ACT_DOTA_TAUNT" in names(q)]; mine = [q for q in mine if "loadout" not in names(q)] or mine
        for q in qs if mine else ():
            if "ACT_DOTA_TAUNT" in names(q) and q is not mine[0]: new[id(q)] = (q, mine[0])
    done = [(q, {**{a: v for a, v in like.items() if a not in keep}, **{a: q[a] for a in keep}}) for q, like in new.values()]
    for q, v in done: q.clear(); q.update(v)
    return rebuild(b, {"ANIM": write(k.tree, k.b[4:20], raw)}) if done else b


SCREEN = re.compile(r"(?i)postgame|versus_screen|front_?page|setpreview|treasurepreview|debut|last_match_screen|mvp_screen|heroselect|takeover")      # an animation for one screen only: Wraith King's arcana stood on the hero page as after a match, instead of sitting on his throne (seen 2026-12-27)


AIMED = {"ACT_DOTA_CUSTOM_TOWER_IDLE": "ACT_DOTA_IDLE", "ACT_DOTA_CUSTOM_TOWER_ATTACK": "ACT_DOTA_ATTACK", "ACT_DOTA_CUSTOM_TOWER_DIE": "ACT_DOTA_CUSTOM_TOWER_DIE"}


def aim(b, back):
    """The tower `b` of a skin that stands and strikes under the names of a usual one. Its own animations are mixed out of five sides by the setting "aim", which a usual tower does not have, so one side stays: straight ahead, or `back`, the one behind it: the map turns the towers of both teams towards the base of Dire.
    No other animation keeps a name: Dota takes the mixed ones first when it finds them, and the tower turns its back to the lane (seen 2026-12-27). The birds of Crownfall have no attack of their own, only a rest of the usual tower's, which turns them round: they stand."""
    parts = {k: b[s:s + z] for _, k, s, z in refit.blocks(b)}
    if "ASEQ" not in parts: return b
    t = Tree(parts["ASEQ"]).tree; seqs = t["m_localS1SeqDescArray"]; table = [str(n) for n in t["m_localSequenceNameArray"]]; new = {}
    for q in seqs:
        f = q.get("m_fetch") or {}; side = [abs(k) for k in f.get("m_poseKeyArray0") or []]
        for n in names(q):
            if n in AIMED and len(side) > 1 and AIMED[n] not in new.values(): new[table[f["m_localReferenceArray"][side.index(max(side) if back else min(side))]].lstrip("@")] = AIMED[n]
    if not new: return b
    def call(l, name):
        for q in l:
            a = new.get(str(q[name]).lstrip("@"))
            q["m_activityArray"] = [{"m_name": a, "m_nActivity": 0, "m_nFlags": 0, "m_nWeight": 1}] if a else []
    call(seqs, "m_sName"); k, raw = moves(b); call(k.tree["m_animArray"], "m_name")
    return rebuild(b, {"ASEQ": write(t, parts["ASEQ"][4:20]), "ANIM": write(k.tree, k.b[4:20], raw)})


def order(b, like):
    """The model `b` with its animations under the numbers that the same animations have in the model `like`. In a match the server names an animation by its number in the usual hero: under that number an arcana or a persona keeps another one (a hit where a spell should be)."""
    acts = lambda q: [n for n in names(q) if n.startswith("ACT_")]; bare = lambda n: str(n).lstrip("@")
    def pair(old, new, name):                            # for every place of `old` the number of the closest one of `new`
        used, out, does, called = {}, [], collections.defaultdict(list), collections.defaultdict(list)
        for j, r in enumerate(new):
            l = names(r); a = dict.fromkeys(n for n in l if n.startswith("ACT_"))
            for n in a: does[n].append((j, set(l), bare(r[name])))
            if not a: called[str(r[name])].append(j)
        for q in old:
            a, extra = acts(q), set(names(q)); best, l = None, [] if a else called[str(q[name])]
            for j, words, own in does[a[0]] if a else ():
                s = len(extra & words) - .5 * len(words - extra) - 9 * any(map(SCREEN.search, words - extra)), own == bare(q[name])
                if best is None or s > best: best, l = s, [j]
                elif s == best: l.append(j)
            j = min(l, key=lambda j: used.get(j, 0)) if l else None
            if j is not None: used[j] = used.get(j, 0) + 1
            out.append(j)
        return out
    def lay(old, new, name):
        """(the new list, {number before: number now})"""
        p = pair(old, new, name); rest = iter([j for j in range(len(new)) if j not in p]); calm = next((j for j, r in enumerate(new) if "ACT_DOTA_IDLE" in names(r)), 0); seen, out = {}, []
        for i, j in enumerate([*p, None]):
            if i == len(p): break
            spare = j is None and acts(old[i]) and calm not in p                  # a copy: its own entry follows behind under its own name (twice the same name, towers and Faceless Void, 2026-12-26)
            if j is None: j = calm if acts(old[i]) else next(rest, calm)           # the usual hero can do something that this one cannot
            q = dict(new[j])
            if acts(old[i]): q["m_activityArray"] = [dict(x) for x in old[i]["m_activityArray"]]      # and called as there: the ult of SF's arcana asks for the word "arcana", which a usual hero never says, and he stood still (seen 2026-12-25)
            if p[i] is None and "m_nLocalWeightlist" in q and "ACT_DOTA_CONSTANT_LAYER" in names(q): q["m_nLocalWeightlist"] = quiet()      # Dota lays it over everything else: a whole pose there hides the attack of a tower
            if j in seen or spare: q[name] = f"{q[name]}_gem{i}"
            else: seen[j] = i
            out.append(q)
        for j in rest: seen[j] = len(out); out.append(new[j])
        return out, seen
    blocks = lambda b: {k: b[s:s + z] for _, k, s, z in refit.blocks(b)}; mine, usual = blocks(b), blocks(like)
    if "ASEQ" not in mine or "ASEQ" not in usual: return b      # a thing that stands still
    s, u = Tree(mine["ASEQ"]).tree, Tree(usual["ASEQ"]).tree
    def quiet():
        """The number of a mask under which an animation moves no bone."""
        bones, known = [str(n) for n in Tree(mine["DATA"]).tree["m_modelSkeleton"]["m_boneName"]], s["m_localBoneNameArray"]; known += [n for n in bones if n not in {*map(str, known)}]
        l = [i for i, n in enumerate(known) if str(n) in bones]; s["m_localBoneMaskArray"].append({"m_sName": "gem_quiet", "m_nLocalBoneArray": l, "m_flBoneWeightArray": [0.0] * len(l), "m_flDefaultMorphCtrlWeight": 0.0, "m_morphCtrlWeightArray": []}); return len(s["m_localBoneMaskArray"]) - 1
    s["m_localS1SeqDescArray"], _ = lay(u["m_localS1SeqDescArray"], s["m_localS1SeqDescArray"], "m_sName")
    # the table of names: the same places as in the usual hero, the numbers inside the animations follow it
    table = list(s["m_localSequenceNameArray"]); index = {str(n): i for i, n in enumerate(table)}; first = {str(q["m_sName"]): i for i, q in enumerate(u["m_localS1SeqDescArray"])}; new, at = [], {}
    def add(n):
        if n is not None and str(n).lower() not in at: at[str(n).lower()] = len(new); new.append(n); return True      # as Dota does, without regard to capitals
    later = iter([n for n in table if str(n) not in {str(q["m_sName"]) for q in s["m_localS1SeqDescArray"][:len(first)]}])
    for n in u["m_localSequenceNameArray"]:
        i = first.get(str(n)); add(s["m_localS1SeqDescArray"][i]["m_sName"] if i is not None else n if str(n) in index else next(later, None)) or add(next(later, None)) or add(f"gem{len(new)}")
    for n in [*(q["m_sName"] for q in s["m_localS1SeqDescArray"]), *table]: add(n)
    move = {i: at[str(n).lower()] for i, n in enumerate(table)}; s["m_localSequenceNameArray"] = new
    for q in [n for g in ("m_localS1SeqDescArray", "m_localMultiSeqDescArray", "m_localSynthAnimDescArray", "m_localCmdSeqDescArray") for n in s.get(g) or ()]:
        if id(q) in at: continue
        at[id(q)] = 0
        for o in list(nodes(q)):
            if id(o) in at: continue                     # two animations can share a piece
            at[id(o)] = 0
            for k, v in o.items():
                if k == "m_localReferenceArray": o[k] = [move.get(x, x) for x in v]
                elif k == "m_nLocalReference": o[k] = move.get(v, v)
    try: k, raw = moves(b); k.tree["m_animArray"], _ = lay(moves(like)[0].tree["m_animArray"], k.tree["m_animArray"], "m_name"); motion = {"ANIM": write(k.tree, k.b[4:20], raw)}
    except ValueError: motion = {}                       # some small creatures: the list above finds its animations by name
    return rebuild(b, {"ASEQ": write(s, mine["ASEQ"][4:20]), **motion})


def adopt(b, likes):
    """The model `b`, which takes animations from other models, with these animations inside it. likes = [these models]. A body of Tiny (and a creep of a holiday) asks the usual body for them; here it stands in the place of that very file, would ask itself, and stayed without any: his tree lay at his feet (seen 2026-12-25). The usual ones come first, under their own numbers: in a match the server names an animation by its number there."""
    from compression.zstd import compress
    blocks = lambda b: {k: b[s:s + z] for _, k, s, z in refit.blocks(b)}; mine = blocks(b); sets = [*likes, b]; keys, anims, seqs, raws = [], [], [], []
    for x in sets:
        l = blocks(x); keys.append(Tree(l["AGRP"]).tree["m_decodeKey"]); seqs.append(Tree(l["ASEQ"]).tree)
        try: k, (sizes, rest) = moves(x); anims.append(k.tree); raws.append((struct.unpack(f"<{len(sizes) // 4}I", sizes), refit.zstd(rest)))
        except ValueError:
            t = Tree(l["ANIM"]).tree                     # a model without one animation of its own
            if t.get("m_segmentArray"): raise
            anims.append(t); raws.append(((), b""))
    # one list of bones and one of what moves (place, turn and size of every bone); each animation names a value by its number there
    key = {**keys[0], "m_boneArray": [], "m_dataChannelArray": []}; at, chans = {}, {}; low = lambda n: str(n).lower()      # the bones of two models can differ in capitals only (Tiny)
    for k in keys:
        for x in k["m_boneArray"]:
            if low(x["m_name"]) not in at: up = x["m_parent"]; at[low(x["m_name"])] = len(at); key["m_boneArray"].append({**x, "m_parent": at[low(k["m_boneArray"][up]["m_name"])] if up >= 0 else -1})
        for c in k["m_dataChannelArray"]: l = chans.setdefault((str(c["m_szChannelClass"]), str(c["m_szVariableName"])), (c, {}))[1]; [l.setdefault(low(n), n) for n in c["m_szElementNameArray"]]
    place, count, order_ = {}, 0, list(chans)
    for w, (c, l) in chans.items():
        for n in l: place[w, n] = count; count += 1
        key["m_dataChannelArray"].append({**c, "m_szElementNameArray": list(l.values()), "m_nElementIndexArray": [place[w, n] for n in l], "m_nElementMaskArray": [1 << i % 32 for i in range(len(l))]})
    key["m_nChannelElements"] = count; bit = {n: 1 << i % 32 for c in key["m_dataChannelArray"] for i, n in enumerate(c["m_nElementIndexArray"])}
    out = {**anims[0], "m_animArray": [], "m_segmentArray": []}; sizes, body, named, frames = [], [], {}, 0; types = [str(x["m_szName"]) for x in out["m_decoderArray"]]
    for k, t, (sz, raw) in zip(keys, anims, raws):
        cs = k["m_dataChannelArray"]; first = len(out["m_segmentArray"]); p = 0; raw = bytearray(raw)
        if [str(x["m_szName"]) for x in t["m_decoderArray"]] != types and sz: raise ValueError("animations packed in different ways")
        for s, z in zip(t["m_segmentArray"], sz):
            c = cs[s["m_nLocalChannel"]]; w = str(c["m_szChannelClass"]), str(c["m_szVariableName"]); to = dict(zip(c["m_nElementIndexArray"], (place[w, low(n)] for n in c["m_szElementNameArray"])))
            n, = struct.unpack_from("<H", raw, p + 4); ids = [to[i] for i in struct.unpack_from(f"<{n}H", raw, p + 8)]; struct.pack_into(f"<{n}H", raw, p + 8, *ids); p += z
            out["m_segmentArray"].append({**s, "m_nUniqueFrameIndex": s["m_nUniqueFrameIndex"] + frames, "m_nLocalChannel": order_.index(w), "m_nLocalElementMasks": functools.reduce(int.__or__, (bit[i] for i in ids), 0)})
        sizes += sz; body.append(bytes(raw)); frames += t.get("m_nMaxUniqueFrameIndex", 0) + 1; spots = [at[low(x["m_name"])] for x in k["m_boneArray"]]
        for q in t["m_animArray"]:
            d = q["m_pData"]; u = d["m_usageDifferences"]; q = {**q, "m_pData": {**d, "m_frameblockArray": [{**f, "m_segmentIndexArray": [i + first for i in f["m_segmentIndexArray"]]} for f in d["m_frameblockArray"]], "m_usageDifferences": {**u, **{a: [255] * len(at) for a in ("m_bHasRotationBitArray", "m_bHasMovementBitArray") if u.get(a)}}}}
            for a in ("m_vecBoneWorldMin", "m_vecBoneWorldMax"):
                if len(q.get(a) or ()) == len(spots): l = [[0.0, 0.0, 0.0] for _ in at]; [l.__setitem__(i, v) for i, v in zip(spots, q[a])]; q[a] = l
            n = str(q["m_name"])
            if n in named: out["m_animArray"][named[n]] = q      # its own one instead of the usual one
            else: named[n] = len(out["m_animArray"]); out["m_animArray"].append(q)
    out["m_nMaxUniqueFrameIndex"] = frames
    # the list by which the game finds them: its numbers follow the names
    lists = ("m_localS1SeqDescArray", "m_localMultiSeqDescArray", "m_localSynthAnimDescArray", "m_localCmdSeqDescArray"); shared = (("m_localBoneMaskArray", "m_nLocalWeightlist"), ("m_localPoseParamArray", "m_nLocalPose"))
    seq = {**seqs[0], **{a: [] for a in (*lists, "m_localSequenceNameArray", "m_localBoneNameArray", *(a for a, _ in shared))}}; table, found = {}, {}
    for t in seqs:
        names_ = [str(n) for n in t["m_localSequenceNameArray"]]; [table.setdefault(n.lower(), (len(table), n)) for n in names_]; move = {i: table[n.lower()][0] for i, n in enumerate(names_)}      # Dota does not tell "bindPose" from "bindpose": listed twice, that one was let go of twice, a crash on the way into a match (2026-12-26)
        own = {low(n): i for i, n in reversed([*enumerate(seq["m_localBoneNameArray"])])}; bone = [own.setdefault(low(n), len(own)) for n in t.get("m_localBoneNameArray") or ()]; seq["m_localBoneNameArray"] += [n for n, i in dict(zip(map(str, t.get("m_localBoneNameArray") or ()), bone)).items() if i >= len(seq["m_localBoneNameArray"])]; off = {}
        for a, k in shared:      # a list of weights and a parameter are found by name too: the same one is taken over once, another one of that name gets a new name
            off[k] = []
            for m in t.get(a) or ():
                m = {**m, "m_nLocalBoneArray": [bone[i] for i in m["m_nLocalBoneArray"]]} if "m_nLocalBoneArray" in m else m; alike = [i for i, x in enumerate(seq[a]) if low(x["m_sName"]) == low(m["m_sName"])]
                j = next((i for i in alike if a == "m_localPoseParamArray" or {**seq[a][i], "m_sName": ""} == {**m, "m_sName": ""}), None)
                if j is None: j = len(seq[a]); seq[a].append({**m, "m_sName": f"{m['m_sName']}_gem{j}"} if alike else m)
                off[k].append(j)
        done = set()
        for o in [n for a in lists for n in nodes(t.get(a) or [])]:
            if id(o) in done: continue
            done.add(id(o))
            for k, v in o.items():
                if k == "m_localReferenceArray": o[k] = [move.get(x, x) for x in v]
                elif k == "m_nLocalReference": o[k] = move.get(v, v)
                elif k in ("m_nLocalPose", "m_nLocalCyclePoseParameter", "m_nLocalPoseParameter"): to = lambda x, l=off["m_nLocalPose"]: l[x] if 0 <= x < len(l) else -1; o[k] = [*map(to, v)] if isinstance(v, list) else to(v)      # some name a parameter that their own model does not have
                elif k in ("m_nLocalWeightlist", "m_nLocalBonemask"): o[k] = off["m_nLocalWeightlist"][v] if 0 <= v < len(off["m_nLocalWeightlist"]) else v
        for a in lists:
            for q in t.get(a) or ():
                n = str(q["m_sName"]).lower()
                if (a, n) in found: seq[a][found[a, n]] = q
                else: found[a, n] = len(seq[a]); seq[a].append(q)
    seq["m_localSequenceNameArray"] = [n for _, n in table.values()]; agrp = Tree(mine["AGRP"]).tree; agrp["m_decodeKey"] = key; data_ = Tree(mine["DATA"]).tree; gone = {str(n) for n in data_["m_refAnimIncludeModels"]}; data_["m_refAnimIncludeModels"] = []
    have = [(h, n) for h, n in needs(b) if n not in gone]; know = {n for _, n in have}; more = {n: h for l in likes for h, n in needs(l) if n not in know and n.endswith((".vpcf", ".vsndevts", ".vsnd"))}      # effects that the animations start
    big = struct.pack(f"<{len(sizes)}I", *sizes), compress(b"".join(body), 3); guid = mine["ANIM"][4:20]
    return rebuild(b, {"ANIM": write(out, guid, big), "ASEQ": write(seq, mine["ASEQ"][4:20]), "AGRP": write(agrp, mine["AGRP"][4:20]), "DATA": write(data_, mine["DATA"][4:20]), "RERL": asks(have + [(h, n) for n, h in more.items()])})


def moves(b, k=None):
    """(the tree of a model's animations, (the list of sizes of its raw bytes, these bytes as they are packed)). k: this tree when it has been read already."""
    from compression.zstd import compress
    d = next((b[s:s + z] for _, k, s, z in refit.blocks(b) if k == "ANIM"), b""); end = b"\x00\xdd\xee\xff"
    if d[1:4] != b"3VK" or d[0] not in (1, 2, 3, 4, 5): raise ValueError("animations in an unknown format")
    if d[0] == 1:                                        # the oldest form: the raw bytes lie inside the tree
        k = k or Tree(d); l = [q["m_container"] for q in k.tree["m_segmentArray"]]
        for q in k.tree["m_segmentArray"]: q["m_container"] = RAW
        return k, (struct.pack(f"<{len(l)}I", *map(len, l)), compress(b"".join(l), 3))
    k = k or Tree(d); way = k.h[0] if k.ver == 5 else k.comp
    if not k.blobs or way not in (1, 2): raise ValueError("animations in an unknown format")
    k.tree; n = 4 * k.blobs; at = k.t
    if way == 1 and k.ver < 5: body = bytes(k.d); rest = k.tail[:-4]      # small creatures, couriers and most things that hang on a hero
    elif k.ver == 4: body = bytes(k.d); rest = (k.rest + k.tail)[:-4]
    elif k.ver == 5: body = bytes(k.d); rest = d[120 + k.h[16] + k.h[18]:-4]
    else: body = bytes(k.d); rest = compress(body[at + n + 4:], 3)      # Invoker, Lycan: the raw bytes lie in one piece with the tree
    sizes = body[at:at + n]; lens = struct.unpack(f"<{k.blobs}I", sizes) if len(sizes) == n else ()
    if not lens or body[at + n:at + n + 4] != end or d[-4:] != end or way == 2 and k.ver < 4 and len(body) - at - n - 4 != sum(lens): raise ValueError("raw bytes of the animations are not where they should be")
    if way == 1:                                         # Spectre, Io: pieces of up to 16 KB, each leans on the ones before it
        out = b""; p = at + n + 4; q = 0; whole = b""
        for size in lens:
            while size:
                m = min(size, k.h[2] if k.ver == 5 else struct.unpack_from("<H", d, 26)[0]); packed = struct.unpack_from("<H", body, p)[0]; p += 2; x = refit.unlz4(rest[q:q + packed], m, out); q += packed; size -= m; out = (out + x)[-65536:]; whole += x
        if q != len(rest) or p != len(body): raise ValueError("raw bytes of the animations are not where they should be")
        rest = compress(whole, 3)
    return k, (sizes, rest)


@functools.lru_cache(1 << 16)
def number(name):
    """The number by which the game's files name another file: MurmurHash64B."""
    b = name.lower().encode(); m, M = 0x5bd1e995, 0xffffffff; h1, h2 = 0xEDABCDEF ^ len(b), 0; w = [x[0] for x in struct.iter_unpack("<I", b[:len(b) // 4 * 4])]; rest = b[len(b) // 4 * 4:]
    def mix(k): k = k * m & M; k ^= k >> 24; return k * m & M
    for i, k in enumerate(w):
        if i % 2 == 0 : h1 = h1 * m & M ^ mix(k)
        else: h2 = h2 * m & M ^ mix(k)
    if rest: h2 ^= int.from_bytes(rest, "little"); h2 = h2 * m & M
    h1 = (h1 ^ h2 >> 18) * m & M; h2 = (h2 ^ h1 >> 22) * m & M; h1 = (h1 ^ h2 >> 17) * m & M; h2 = (h2 ^ h1 >> 19) * m & M; return h1 << 32 | h2


def needs(b):
    """[(number, name)] of the files that the file `b` asks for."""
    d = next((b[s:s + z] for _, k, s, z in refit.blocks(b) if k == "RERL"), None); return refs(d) if d else []


def refs(d):
    o, n = struct.unpack_from("<II", d); out = []
    for i in range(o, o + 16 * n, 16): h, p = struct.unpack_from("<Qq", d, i); p += i + 8; out.append((h, d[p:d.index(0, p)].decode()))
    return out


def asks(refs):
    """The block with that list."""
    head, text = b"", b""
    for i, (h, n) in enumerate(refs): head += struct.pack("<Qq", h, 16 * len(refs) - 16 * i - 8 + len(text)); text += n.encode() + b"\0"
    return struct.pack("<II", 8, len(refs)) + head + text


def scene(files, new):
    """A map of the game, {path: bytes}, under another name: the files of a map ask for each other by name and number."""
    old = min(files, key=len).removesuffix(".vmap_c"); name = lambda n: new + n[len(old):] if n.startswith(old) else n; out = {}
    for p, b in files.items():
        refs = [(number(name(n)), name(n)) if n.startswith(old) else (h, n) for h, n in needs(b)]; put = {"RERL": asks(refs)} if refs else {}
        if p.endswith(".vrman_c"): a, z = (n.encode() + b"\0" for _, n in refs); put["DATA"] = struct.pack("<6I", 8, 1, 8, 2, 8, len(a) + 4) + a + z      # the same two names once more, as plain text
        if p.endswith(".vwrld_c"):                       # and the list of its things by name: with the old one it opens only while Valve's own scene happens to be open, else Dota crashed in the menu (2026-12-26)
            t = Tree(data(b)); t.tree["m_entityLumps"] = [marked(name(str(v)), v) for v in t.tree["m_entityLumps"]]; put["DATA"] = write(t.tree, t.b[4:20])
        out[name(p)] = rebuild(b, put) if put else b
    return out


def config(b):
    """The name of the settings by which an effect finds its points on a model."""
    n = [str(c.get("m_name")) for c in Tree(data(b)).tree.get("m_controlPointConfigurations") or ()]; return next((x for x in ("game", "preview") if x in n), n[0] if n else "preview")


def carry(b, effects):
    """The model `b` that brings effects with it, the way Valve's newer things do: [(particle file, name of its settings)]."""
    d = data(b); t = Tree(d).tree; info = t["m_modelInfo"]; text = str(info.get("m_keyValueText") or ""); effects = [e for e in effects if e[0] not in text]
    rows = "".join(f'\n\t\t{{\n\t\t\tname = resource:"{p}"\n\t\t\tconfig = "{c}"\n\t\t}},' for p, c in effects); m = re.search(r"particle_cfg_list\s*=\s*\[", text)
    if not effects: return b
    if m: text = text[:m.end()] + rows + text[m.end():]
    else:
        if "{" not in text.partition("-->")[2]: text = "<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:generic:version{7412167c-06e9-4698-aff2-e63eb59037e7} -->\n{\n}"
        cut = text.index("{", text.index("-->")) + 1; text = text[:cut] + "\n\tparticle_cfg_list = \n\t[" + rows + "\n\t]" + text[cut:]
    info["m_keyValueText"] = text; have = needs(b); names = {n for _, n in have}
    return rebuild(b, {"DATA": write(t, d[4:20]), "RERL": asks(have + [(number(p), p) for p in dict.fromkeys(p for p, _ in effects) if p not in names])})


LIST = re.compile(r'\s*\{\s*name = resource:"([^"]+)"\s*config = "([^"]*)"\s*\},?')


def carried(b):
    """[(effect, name of its settings)] that the model `b` brings by itself: some of the newer things, about 40."""
    t = str(Tree(data(b)).tree["m_modelInfo"].get("m_keyValueText") or ""); return LIST.findall(t.partition("particle_cfg_list")[2])


def bare(b, effects):
    """The model `b` without these effects of its own."""
    d = data(b); t = Tree(d).tree; info = t["m_modelInfo"]; text = str(info.get("m_keyValueText") or ""); new = LIST.sub(lambda m: "" if m[1] in effects else m[0], text)
    if new == text: return b
    info["m_keyValueText"] = new; return rebuild(b, {"DATA": write(t, d[4:20])})


# ---- effects that stay. Dota throws away what a worn thing carries when the hero dies, comes back from another form or is reset; what the hero's own model carries it makes anew (seen in the game, 2026-12-25)
SWITCH = "particles/econ/items/razor/razor_arcana/razor_arcana_minigame_progress.vpcf"      # an effect of Valve's that shows its child or not by a number
FAR = 1000.0


def twin(v): return {k: twin(x) for k, x in v.items()} if isinstance(v, dict) else [twin(x) for x in v] if isinstance(v, list) else v      # copy.deepcopy cannot take Text


def spots(b):
    """{small name: place} of the model `b`: the points that effects hang on."""
    return {str(x["key"]).lower(): x["value"] for _, k, s, z in refit.blocks(b) if k == "MDAT" for x in Tree(b[s:s + z]).tree.get("m_attachments") or ()}


def drivers(b):
    """The points of the effect `b`, as config() chooses them. None at all, or an empty list (the bow of Windranger's 35875): it sits on what carries it."""
    n = config(b); c = next((c for c in Tree(data(b)).tree.get("m_controlPointConfigurations") or () if str(c.get("m_name")) == n), {"m_name": n})
    return c if c.get("m_drivers") else {**c, "m_drivers": [{"m_iControlPoint": 0, "m_iAttachType": "PATTACH_ABSORIGIN_FOLLOW", "m_entityName": "self"}]}


def mark(b, tag, names):
    """The model `b` with marks for gate(): its own place, a point far above it, and its places `names` once more, all under names that no other thing on the hero has."""
    def spot(name, up=0.0, like=None):
        v = twin(like) if like else {"m_name": name, "m_influenceNames": ["", "", ""], "m_vInfluenceRotations": [[0.0, 0.0, 0.0, 1.0]] * 3, "m_vInfluenceOffsets": [[0.0, 0.0, up], [0.0] * 3, [0.0] * 3],
                                     "m_influenceWeights": [1.0, 0.0, 0.0], "m_bInfluenceRootTransform": [True, False, False], "m_nInfluences": 1, "m_bIgnoreRotation": False}
        v["m_name"] = name; return {"key": name, "value": v}
    out, done = [], 0
    for _, k, s, z in refit.blocks(b):
        d = b[s:s + z]
        if k == "MDAT":
            t = Tree(d).tree; have = {str(x["key"]).lower(): x["value"] for x in t.setdefault("m_attachments", [])}; done += 1
            t["m_attachments"] += [spot(tag), spot(tag + "_far", FAR), *(spot(f"{tag}_{n}", like=have[n]) for n in sorted(names) if n in have)]; d = write(t, d[4:20])
        out.append((k, d))
    if not done: raise ValueError("no mesh to mark")
    return bundle(b, out)


def token(name):
    """The short number of a name in a model: MurmurHash2."""
    b = name.lower().encode(); m, M = 0x5bd1e995, 0xffffffff; h = 0x31415926 ^ len(b); n = len(b) // 4 * 4
    for k, in struct.iter_unpack("<I", b[:n]): k = k * m & M; k = (k ^ k >> 24) * m & M; h = h * m & M ^ k
    if b[n:]: h = (h ^ int.from_bytes(b[n:], "little")) * m & M
    h = (h ^ h >> 13) * m & M; return h ^ h >> 15


def points(b):
    """{number of the block of a mesh: the points of the mesh, n x 3} of the model `b`."""
    l = [(k, b[s:s + z]) for _, k, s, z in refit.blocks(b)]; out = {}
    for m in (Tree(d).tree.get("embedded_meshes") or () for k, d in l if k == "CTRL"):
        for m in m:
            if "vbib_block" in m:
                d = l[m["vbib_block"]][1]; o, n = struct.unpack_from("<II", d); parts = []
                for p in range(o, o + 24 * n, 24): count, size, _, _, at, whole = struct.unpack_from("<6I", d, p); size &= 0x3FFFFFF; parts.append((count, size, d[p + 16 + at:p + 16 + at + whole]))
            else: parts = [(v["m_nElementCount"], v["m_nElementSizeInBytes"], l[v["m_nBlockIndex"]][1]) for v in m["m_vertexBuffers"]]
            q = [np.frombuffer((d if len(d) == n * z else unmesh(d, n, z)), np.uint8).reshape(n, z)[:, :12].copy().view("<f4") for n, z, d in parts]      # the place of a point always comes first
            if q: out[m.get("data_block", m.get("m_nDataBlock"))] = np.concatenate(q).astype(float)
    return out


def unmesh(d, count, size):
    """A list of points packed by meshoptimizer (the first and the second version of its way), as plain bytes."""
    if d[:4] == b"\x28\xb5\x2f\xfd": d = refit.zstd(d)
    if len(d) == count * size: return d
    if d[0] not in (0xa0, 0xa1): raise ValueError("a buffer in an unknown format")
    new = d[0] & 1; tail = d[len(d) - size - new * size // 4:]; last, ways = np.frombuffer(tail[:size], np.uint8), tail[size:] or bytes(size); out, at, step = np.zeros((count, size), np.uint8), 1, min(8192 // size & ~15, 256)
    for first in range(0, count, step):
        n = min(step, count - first); groups = -(-n // 16); heads_ = d[at:at + new * size // 4]; at += len(heads_); part = np.zeros((size, n), np.uint8)
        for k in range(size):
            how = heads_[k >> 2] >> (k & 3) * 2 & 3 if new else 0
            if how == 3: part[k] = np.frombuffer(d[at:at + n], np.uint8); at += n; continue
            if how == 2: continue
            widths = (0, 1, 2, 4, 8)[how:] if new else (0, 2, 4, 8); heads = d[at:at - (-groups // 4)]; at += len(heads); l = bytearray()
            for g in range(groups):
                bits = widths[heads[g >> 2] >> (g & 3) * 2 & 3]
                if bits == 8: l += d[at:at + 16]; at += 16; continue
                if not bits: l += bytes(16); continue
                pack = d[at:at + 2 * bits]; at += 2 * bits; full = (1 << bits) - 1
                for byte in pack:
                    for shift in range(8) if bits == 1 else range(8 - bits, -1, -bits):
                        v = byte >> shift & full
                        if v == full: v = d[at]; at += 1
                        l.append(v)
            part[k] = np.frombuffer(l, np.uint8)[:n]
        for k in range(0, size, 4):      # four bytes go together: as bytes, as two short numbers, or as one number whose bits changed
            way = ways[k >> 2]; w = (1, 2, 4)[way & 3]; v = part[k:k + 4].T.copy().view(f"<u{w}"); old = last[k:k + 4].copy().view(f"<u{w}")
            if w == 4: turn = 32 - (way >> 4) & 31; v = np.bitwise_xor.accumulate(np.concatenate([old[None], v << np.uint32(turn) | v >> np.uint32(32 - turn & 31) if turn else v]))[1:]
            else: v = (np.cumsum(-(v & 1).astype(int) ^ (v >> 1).astype(int), axis=0) + old).astype(f"<u{w}")
            out[first:first + n, k:k + 4] = v.copy(order="C").view(np.uint8)
        last = out[first + n - 1]
    return out.tobytes()


BOXES = "overplus"      # the name of our own list of boxes: clicks on the hero never ask for it


BUILT = collections.OrderedDict()      # {a model: the boxes along its bones, block by block}, the last 64: a new colour does not move them


def boxes(b, piece=22.0, most=48):
    """The model `b` with small boxes close to its mesh, for strew()."""
    key = zlib.crc32(b), len(b), piece, most; built = BUILT.pop(key, {}); out, all_, own, now = [], None if built else points(b), {}, {}
    for i, (_, k, s, z) in enumerate(refit.blocks(b)):
        d = b[s:s + z]
        if k == "MDAT":
            t = Tree(d).tree; made = built.get(i)
            if made is None:
                l = []; p = all_.get(i, np.zeros((0, 3)))
                for x in (t.get("m_skeleton") or {}).get("m_bones") or ():
                    m = refit.four(x["m_invBindPose"]); q = p @ m[:3, :3].T + m[:3, 3]; c, r = (np.array([float(v) for v in x["m_bbox"][n]]) for n in ("m_vecCenter", "m_vecSize")); q = q[(abs(q - c) <= r + .1).all(1)]
                    if len(q) and r.max() > 1: l.append((str(x["m_boneName"]), c, r, q))
                l = sorted(l, key=lambda x: -x[2].max())[:most]; long = lambda size: [max(1, round(2 * r.max() / size)) for _, _, r, _ in l]
                while sum(long(piece)) > most and piece < 1e4: piece *= 1.25
                made = []
                for (name, c, r, q), n in zip(l, long(piece)):      # along its longest side a bone gets n boxes, each as thin as the mesh is there
                    a = int(r.argmax()); cut = np.linspace(c[a] - r[a], c[a] + r[a], n + 1); at = np.clip(np.searchsorted(cut, q[:, a], "right") - 1, 0, n - 1); has = [j for j in range(n) if (at == j).any()]
                    ends = [np.array([np.interp(range(n), has, [f(q[at == j, e]) for j in has]) for e in range(3)]).T for f in (np.min, np.max)]      # a long smooth shaft has no points in its middle
                    for j in range(n): lo, hi = ends[0][j].copy(), ends[1][j].copy(); lo[a], hi[a] = cut[j], cut[j + 1]; made.append((name, lo, hi))
            now[i] = made; own[i] = sum(len(x["value"]["m_HitBoxes"]) for x in t.get("m_hitboxsets") or () if str(x["key"]) == BOXES), [m[0].lower() for m in made]
            t["m_hitboxsets"] = [*(x for x in t.get("m_hitboxsets") or () if str(x["key"]) != BOXES), {"key": BOXES, "value": {"m_name": BOXES, "m_nNameHash": token(BOXES), "m_SourceFilename": "", "m_HitBoxes": [
                {"m_name": str(j), "m_sSurfaceProperty": "default", "m_sBoneName": n, "m_vMinBounds": [float(v) for v in lo], "m_vMaxBounds": [float(v) for v in hi], "m_flShapeRadius": 0.0, "m_nBoneNameHash": token(n), "m_nGroupId": 0,
                 "m_cRenderColor": [0, 0, 0, 0], "m_nHitBoxIndex": j, "m_nShapeType": 0, "m_bTranslationOnly": False, "m_bVisible": False, "m_bSelected": False} for j, (n, lo, hi) in enumerate(made)]}}]; d = write(t, d[4:20])
        out.append((k, d))
    at = {k: i for i, (k, _) in enumerate(out)}
    if "CTRL" in at:                                     # the model keeps the bone of every box behind the bones of its mesh
        t = Tree(out[at["DATA"]][1]).tree; bones = {str(n).lower(): i for i, n in enumerate(t["m_modelSkeleton"]["m_boneName"])}; table = t["m_remappingTable"]; ends = [*t["m_remappingTableStarts"], len(table)]; l = [table[a:e] for a, e in zip(ends, ends[1:])]
        for m in Tree(out[at["CTRL"]][1]).tree.get("embedded_meshes") or ():
            old, new = own.get(m.get("data_block", m.get("m_nDataBlock")), (0, ())); n = m.get("mesh_index", m.get("m_nMeshIndex")); l[n] = l[n][:len(l[n]) - old] + [bones.get(x, -1) for x in new]
        t["m_remappingTable"] = [x for q in l for x in q]; t["m_remappingTableStarts"] = [sum(map(len, l[:n])) for n in range(len(l))]; out[at["DATA"]] = "DATA", write(t, out[at["DATA"]][1][4:20])
    BUILT[key] = now
    if len(BUILT) > 64: BUILT.popitem(False)
    return bundle(b, out)


def strew(b):
    """A part of an "Unusual" effect whose sparks grow in boxes(). Valve's grow on the mesh, which works in the menu only: in a match Dota melts all things of a hero into one model, and everything sat in one point at the hand. The dark haze under the light stays away: it was dirt on snow and on a light panel."""
    d = data(b); t = Tree(d).tree
    if t.get("m_Children"): t["m_Children"] = [c for c in t["m_Children"] if "_shadow" not in str(c.get("m_ChildRef"))]
    for o in t.get("m_Initializers") or ():
        if o.get("_class") == "C_INIT_CreateOnModel": o.update(m_bUseMesh=False, m_HitboxSetName=BOXES)
    return rebuild(b, {"DATA": write(t, d[4:20])})


def gate(switch, b, name, tag, have):
    """An effect for the hero's model that shows the effect `name` (its file: b) on the thing marked with tag, and nothing while no such thing is there: other players' heroes have the same model. have: the names of the thing's places."""
    d = data(switch); t = Tree(d).tree; c = twin(drivers(b)); l = c["m_drivers"] = list(c.get("m_drivers") or ())
    for x in l:
        who, at, how = str(x.get("m_entityName") or "self"), str(x.get("m_attachmentName") or "").lower(), str(x.get("m_iAttachType") or "PATTACH_ABSORIGIN_FOLLOW")
        if who == "parent" or how in ("PATTACH_WORLDORIGIN", "PATTACH_CUSTOMORIGIN"): x["m_entityName"] = "self"      # the hero, who is the thing's parent
        elif not at or at in have: x.update(m_entityName="self_with_wearables", m_attachmentName=f"{tag}_{at}" if at else tag, m_iAttachType="PATTACH_POINT" if how in ("PATTACH_POINT", "PATTACH_ABSORIGIN") else "PATTACH_POINT_FOLLOW")
    l += [{"m_iControlPoint": 57, "m_iAttachType": "PATTACH_ABSORIGIN_FOLLOW", "m_entityName": "self"}, {"m_iControlPoint": 58, "m_iAttachType": "PATTACH_POINT_FOLLOW", "m_attachmentName": tag + "_far", "m_entityName": "self_with_wearables"}]
    pick = next(o for o in t["m_PreEmissionOperators"] if o["_class"] == "C_OP_SelectivelyEnableChildren"); pick["m_nNumChildrenToEnable"].update(m_nControlPoint=56, m_nVectorComponent=0)
    t["m_PreEmissionOperators"] = [{"_class": "C_OP_DistanceBetweenCPsToCP", "m_nStartCP": 57, "m_nEndCP": 58, "m_nOutputCP": 56, "m_nOutputCPField": 0, "m_flInputMin": FAR * .4, "m_flInputMax": FAR * .5, "m_flOutputMin": 0.0, "m_flOutputMax": 1.0}, pick]
    old = t["m_Children"][0]["m_ChildRef"]; ref = type(old)(name); ref.flag = getattr(old, "flag", 0); t.update(m_Children=[{"m_ChildRef": ref}], m_controlPointConfigurations=[c], m_Initializers=[])
    return rebuild(switch, {"DATA": write(t, d[4:20]), "RERL": asks([(number(name), name)])})


def sounds(b, new, add=False):
    """The list of sounds `b` where some of them, {name: another list's entry}, sound differently; with add, also names that are not there yet."""
    d = data(b); t = Tree(d).tree; t.update({k: v for k, v in new.items() if add or k in t}); return rebuild(b, {"DATA": write(t, d[4:20])})


def mesh(d, names):
    """A block with a mesh, in other materials."""
    if d[0] != 1: return refit.KV3(d).bytes(names)
    t = Tree(d).tree                                      # the oldest way of writing: the whole block is written again
    for o in nodes(t):
        for k, v in o.items():
            if isinstance(v, str) and v.encode() in names: o[k] = Flagged(names[v.encode()].decode()); o[k].flag = getattr(v, "flag", 0)
    return write(t, d[4:20])


def paint(b, n):
    """The model `b` in its colours number n: the names of the materials change inside the meshes."""
    t = Tree(data(b)).tree; groups = t.get("m_materialGroups") or []
    if not 0 < n < len(groups): return b      # some styles ask for colours that Valve never made: the usual ones stay, as in the game
    if any(t["m_refMeshes"]): raise ValueError("the meshes lie in other files")
    new = groups[n]["m_materials"]; names = {str(o).encode(): str(v).encode() for o, v in zip(groups[0]["m_materials"], new)}; groups[0]["m_materials"] = new; out = []
    for _, k, s, z in refit.blocks(b): out.append((k, mesh(b[s:s + z], names) if k == "MDAT" else write(t, b[s + 4:s + 20]) if k == "DATA" else b[s:s + z]))
    return bundle(b, out)


def part(b, want):
    """The body `b` with other parts of it shown, {name of the part: number of its variant}: an arcana takes its own arm off for a bracer. Dota does that by the name of the arcana's file, which here has the name of the usual one."""
    d = data(b); t = Tree(d).tree; mask = was = t["m_nDefaultMeshGroupMask"]
    for g, v in want.items():
        own = {int(m[1]): 1 << i for i, n in enumerate(map(str, t["m_meshGroups"])) if (m := re.fullmatch(re.escape(g) + r"_@(\d+)_#&.*", n))}
        if v in own: mask = mask & ~sum(own.values()) | own[v]
    if mask == was: return b
    t["m_nDefaultMeshGroupMask"] = mask; return rebuild(b, {"DATA": write(t, d[4:20])})


def fixed(b, points):
    """The effect `b` with these numbers in its control points, {number: [x, y, z]}: how Dota gives one effect the colours of a style."""
    d = data(b); t = Tree(d).tree
    t["m_PreEmissionOperators"] = [{"_class": "C_OP_SetSingleControlPointPosition", "m_nCP1": n, "m_vecCP1Pos": [float(x) for x in v], "m_bUseWorldLocation": True} for n, v in points.items()] + list(t.get("m_PreEmissionOperators") or ())
    return rebuild(b, {"DATA": write(t, d[4:20])})


def hide(b):
    """The model `b` that is never drawn."""
    d = data(b); t = Tree(d).tree; t["m_refLODGroupMasks"] = [0] * len(t["m_refLODGroupMasks"]); return rebuild(b, {"DATA": write(t, d[4:20])})


FIELDS = {("POSITION", 6): "PosXyz", ("BLENDINDICES", 30): "BlendIndices", ("BLENDWEIGHT", 28): "BlendWeight", ("NORMAL", 42): "CompressedTangentFrame", ("TEXCOORD", 37): "LowPrecisionUv", ("TEXCOORD", 34): "LowPrecisionUv", ("TEXCOORD", 16): "LowPrecisionUv"}


def modern(blocks, meshes, like):
    """Meshes of the older way of writing in the newer one: every buffer gets a block of its own, added to `blocks`. like: a mesh written the newer way."""
    out = []
    for m in meshes:
        d = blocks[m["vbib_block"]][1]; new = {k: [] if isinstance(v, list) else -1 for k, v in like.items() if k != "morph_texture"}; at = struct.unpack_from("<4I", d)
        for key, kind, o, n in (("m_vertexBuffers", "MVTX", at[0], at[1]), ("m_indexBuffers", "MIDX", 8 + at[2], at[3])):
            for p in range(o, o + 24 * n, 24):
                count, size, ao, ac, do, whole = struct.unpack_from("<IiIIIi", d, p); fields = []
                if size >> 26 == 1 and whole == count * (size & 0x3FFFFFF): size &= 0x3FFFFFF      # the mark of a list that was left unpacked
                if size < 0 or size >> 26: raise ValueError("a buffer in an unknown format")
                for q in range(p + 8 + ao, p + 8 + ao + 56 * ac, 56):
                    name = d[q:q + 32].split(b"\0")[0].decode(); index, form, off, place, by, _ = struct.unpack_from("<iIIiIi", d, q + 32)
                    if by: raise ValueError("a buffer in an unknown format")
                    fields.append({"m_pSemanticName": name, "m_nSemanticIndex": index, "m_Format": form, "m_nOffset": off, "m_nSlot": place, "m_nSlotType": "RENDER_SLOT_PER_VERTEX", "m_szShaderSemantic": FIELDS.get((name, form), "") if not index else ""})
                new[key].append({**like[key][0], "m_nBlockIndex": len(blocks), "m_nElementCount": count, "m_nElementSizeInBytes": size, "m_bMeshoptCompressed": whole != count * size, "m_bMeshoptIndexSequence": False, "m_bCompressedZSTD": False, "m_inputLayoutFields": fields})
                blocks.append((kind, d[p + 16 + do:p + 16 + do + whole]))
        new.update(m_Name=m["name"], m_nMeshIndex=m["mesh_index"], m_nDataBlock=m["data_block"], m_nMorphBlock=m["morph_block"])
        if "morph_texture" in like or m.get("morph_texture"): new["morph_texture"] = m.get("morph_texture", "")
        out.append(new)
    return out


def join(b, guest):
    """The model `b` that shows the meshes of the model `guest` too: for things whose place has no model in the game that could be replaced. Its own animations and cloth stay behind."""
    def parts(b):
        l = [(k, b[s:s + z]) for _, k, s, z in refit.blocks(b)]; at = {k: i for i, (k, _) in enumerate(l)}; read = lambda k: Tree(l[at[k]][1]).tree
        return l, at, read("DATA"), read("CTRL") if "CTRL" in at else {}
    if len(guest) > struct.unpack_from("<I", guest)[0]: raise ValueError("streamed meshes")
    gl, _, g, gc = parts(guest)
    if not g["m_refLODGroupMasks"]: return b               # a thing made of effects only
    hl, hat, h, hc = parts(b); mine, new = hc.get("embedded_meshes") or [], gc.get("embedded_meshes") or []; old = lambda l: "name" in l[0]
    if new and not mine: raise ValueError("the meshes lie in other files")
    if new and old(new) and not old(mine): new = modern(gl, new, mine[0])
    elif new and old(mine) and not old(new): mine = hc["embedded_meshes"] = modern(hl, mine, new[0])
    # bones: the same name is the same bone
    hs, gs = h["m_modelSkeleton"], g["m_modelSkeleton"]; names = {str(n).lower(): i for i, n in enumerate(hs["m_boneName"])}; bone = []; was = len(names)
    if was != len(hs["m_boneName"]): raise ValueError("two bones of one name")
    for i, n in enumerate(gs["m_boneName"]):
        j = names.get(str(n).lower())
        if j is None:
            j = names[str(n).lower()] = len(names); up = gs["m_nParent"][i]
            for k, l in hs.items(): l.append((bone[up] if up >= 0 else -1) if k == "m_nParent" else gs[k][i] if k in gs else 1.0)
        elif j < was: hs["m_nFlag"][j] |= gs["m_nFlag"][i]; hs["m_boneSphere"][j] = max(hs["m_boneSphere"][j], gs["m_boneSphere"][i])
        bone.append(j)
    # meshes that the thing shows by itself, at the distances of `b`
    full = (1 << 64) - 1; far, near = len(h["m_lodGroupSwitchDistances"]) or 1, len(g["m_lodGroupSwitchDistances"]) or 1; starts = [*g["m_remappingTableStarts"], len(g["m_remappingTable"])]; move, place = {}, {}
    inside = {m.get("mesh_index", m.get("m_nMeshIndex")): m.get("data_block", m.get("m_nDataBlock")) for m in new}
    for n, lod in enumerate(g["m_refLODGroupMasks"]):
        lod = sum(1 << i for i in range(far) if lod >> min(i, near - 1) & 1); group = g["m_refMeshGroupMasks"]; ref = g["m_refMeshes"][n] if g["m_refMeshes"] else ""
        if not lod or group and not group[n] & full & g["m_nDefaultMeshGroupMask"]: continue
        if n not in inside and not (ref and h["m_refMeshes"]): raise ValueError("the meshes lie in other files")
        place[n] = len(h["m_refLODGroupMasks"]); h["m_refLODGroupMasks"].append(lod); h["m_remappingTableStarts"].append(len(h["m_remappingTable"]))
        if h["m_refMeshes"]: h["m_refMeshes"].append(ref)
        if h["m_refMeshGroupMasks"]: h["m_refMeshGroupMasks"].append(-1 if min(h["m_refMeshGroupMasks"]) < 0 else full)
        own = g["m_remappingTable"][starts[n]:starts[n + 1]]; mesh = Tree(gl[inside[n]][1]).tree if n in inside else {}
        if k := len((mesh.get("m_skeleton") or {}).get("m_bones") or ()): own = own[:k] + own[max(k, len(own) - sum(len((v.get("value") or v).get("m_HitBoxes") or ()) for v in mesh.get("m_hitboxsets") or ())):]      # between the bones and the hit boxes lie the shapes of the face, which stay behind
        h["m_remappingTable"] += [bone[i] if 0 <= i < len(bone) else -1 for i in own]      # some of Valve's own hit boxes name bones that are not there
    if not place: raise ValueError("no meshes")
    # behind the bones of each mesh lie those of its hit boxes, -1 for one that the model does not have. It may have it now
    ends = [*h["m_remappingTableStarts"], len(h["m_remappingTable"])]
    for l, all_, to in ((hl, mine, None), (gl, new, place)):
        for m in all_:
            n = m.get("mesh_index", m.get("m_nMeshIndex")); n = n if to is None else to.get(n); t = Tree(l[m.get("data_block", m.get("m_nDataBlock"))][1]).tree if n is not None else {}
            hit = [str(x.get("m_sBoneName")).lower() for v in t.get("m_hitboxsets") or () for x in (v.get("value") or v).get("m_HitBoxes") or ()]; first = ends[n + 1] - len(hit) if hit else 0
            for i, x in enumerate(hit):
                if h["m_remappingTable"][first + i] < 0: h["m_remappingTable"][first + i] = names.get(x, -1)
    def shift(o):                                    # the numbers of blocks: the block comes along and gets a new number
        for k, v in o.items():
            if isinstance(v, list): [shift(x) for x in v if isinstance(x, dict)]
            elif k.lower().endswith(("block", "blockindex")) and isinstance(v, int) and v >= 0:
                if v not in move: move[v] = len(hl); hl.append(gl[v])
                o[k] = move[v]
    for m in new:
        k = "mesh_index" if "mesh_index" in m else "m_nMeshIndex"
        if m[k] in place:
            # the shapes of a face or of muscles stay behind with the animations that move them: nothing here would move them
            m.update({q: -1 if q.lower().endswith("block") else "" for q in m if "morph" in q.lower()}); m[k] = place[m[k]]; shift(m); mine.append(m)
    for k in ("pool_size_hint_mesh", "pool_size_hint"):
        if k in hc and k in gc: hc[k] += gc[k]
    # each list of the model's paints names the materials of all its meshes. What puts another surface on a hero (the Diretide costume does) walks through both together: one too few crashed Dota: Axe's belt with a second piece (seen 2026-12-25)
    used = [m for n in place if n in inside for o in Tree(gl[inside[n]][1]).tree["m_sceneObjects"] for m in (x["m_material"] for x in o["m_drawCalls"])]
    more = list(dict.fromkeys(m for m in used if m not in h["m_materialGroups"][0]["m_materials"])) if h["m_materialGroups"] else []
    for q in h["m_materialGroups"]: q["m_materials"] += more
    have = needs(b); known = {n for n, _ in have}
    for k, v in (("DATA", h), ("CTRL", hc)):
        if v: hl[hat[k]] = k, write(v, hl[hat[k]][1][4:20])
    refs = asks(have + [r for r in needs(guest) if r[0] not in known])
    if "RERL" in hat: hl[hat["RERL"]] = "RERL", refs
    else: hl.append(("RERL", refs))
    return bundle(b, hl)

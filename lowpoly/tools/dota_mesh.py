"""Reads and writes compiled Dota meshes (.vmdl_c), Dota's pictures and one shared palette material. Taken from the LowPoly draft of Gem (d2-overplus/research/lowpoly/v2_draft.py).
Model(bytes).parts: every draw call with rows/tri/fields; places(part): k x 3 x 3 corners in units of the game; Model.write([rows or None per part]) gives the new file."""
import io, os, re, struct, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "panel"))
import gems, refit, skins

GAME = skins.GAME; NAME = "materials/gem/lowpoly/palette"


def paks(): return skins.Pak(GAME + "/dota/maps/dota.vpk"), skins.Pak(GAME + "/dota/pak01_dir.vpk")      # the map's package wins over the main one


def triangles(d, count, size):
    """A list of triangles packed by meshoptimizer, as numbers."""
    if d[:4] == b"\x28\xb5\x2f\xfd": d = refit.zstd(d)
    if len(d) == count * size: return np.frombuffer(d, f"<u{size}").astype(np.int64)
    if d[0] >> 4 != 14: raise ValueError("a list of triangles in an unknown format")
    most = 13 if d[0] & 15 else 15; edges, points, e, p, new, last = [(0, 0)] * 16, [0] * 16, 0, 0, 0, 0; at = 1 + count // 3; aux = d[-16:]; out = []
    def number():
        nonlocal at, last
        v = shift = 0
        while True:
            b = d[at]; at += 1; v |= (b & 127) << shift; shift += 7
            if b < 128: break
        last = last + (v >> 1 ^ -(v & 1)) & 0xffffffff; return last
    for code in d[1:1 + count // 3]:
        if code < 0xf0:
            a, b = edges[e - 1 - (code >> 4) & 15]; f = code & 15
            if f < most:
                if f: c = points[p - 1 - f & 15]
                else: c = new; new += 1; points[p & 15] = c; p += 1
            else:
                if f != 15: last += f - (f ^ 3); c = last
                else: c = number()
                points[p & 15] = c; p += 1
            pairs = ((c, b), (a, c))
        else:
            if code < 0xfe: x = aux[code & 15]; first = 0
            else:
                x = d[at]; at += 1; first = 0 if code == 0xfe else 15
                if x == 0: new = 0
            got = []
            for f in (first, x >> 4, x & 15):      # the old places are looked up before the new points are added
                if f == 0: got.append((new, True)); new += 1
                elif f == 15 and code >= 0xfe: got.append((None, True))
                else: got.append((points[p - f & 15], False))
            got = [(number() if v is None else v, n) for v, n in got]
            for v, n in got:
                if n: points[p & 15] = v; p += 1
            a, b, c = (v for v, _ in got); pairs = ((b, a), (c, b), (a, c))
        for q in pairs: edges[e & 15] = q; e += 1
        out += (a, b, c)
    return np.array(out, np.int64)


def frame(n):
    """Flat normals, k x 3, in the 32 bits that Dota's shaders read: the direction folded into a square, the tangent left at zero."""
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); q = n / abs(n).sum(1, keepdims=True); x, y = q[:, 0], q[:, 1]
    down = np.maximum(-q[:, 2], 0); x, y = x + np.where(x >= 0, down, -down), y + np.where(y >= 0, down, -down)      # the lower half lies around the corners
    bits = lambda v: np.clip(np.round((v + 1) / 2 * 1023), 0, 1023).astype(np.uint32)
    return (bits(x) << 12 | bits(y) << 22 | 1).astype("<u4")


def unframe(v):
    v = v.astype(np.uint32); x, y = ((v >> s & 1023) / 1023 * 2 - 1 for s in (12, 22)); z = 1 - abs(x) - abs(y); down = np.clip(-z, 0, 1)
    n = np.stack([x + np.where(x >= 0, -down, down), y + np.where(y >= 0, -down, down), z], 1); return n / np.linalg.norm(n, axis=1, keepdims=True)


def frame8(n):
    """The older way: four bytes, the first two for the side, the last two (which way a picture runs) are of no use here."""
    n = n / np.abs(n).sum(1, keepdims=True); v = np.where(n[:, :2] >= 0, 64 + 63 * n[:, :2], 63 + 63 * n[:, :2]).round(); v[:, 0] = np.where(n[:, 2] >= 0, 128 + v[:, 0], 127 - v[:, 0]); v[:, 1] += 128; return np.concatenate([v, np.full((len(v), 2), 192)], 1).clip(0, 255).astype(np.uint8).copy().view("<u4")[:, 0]


class Model:
    """The meshes of a compiled model as plain lists that can be replaced. parts: [{pos, tri, mat, call, rows, fields, ...}], one for each thing drawn."""
    def __init__(self, b):
        self.b, self.l = b, [(k, b[s:s + z]) for _, k, s, z in refit.blocks(b)]; self.at = {k: i for i, (k, _) in enumerate(self.l)}
        self.ctrl = gems.Tree(self.l[self.at["CTRL"]][1]).tree; self.parts, self.trees, self.old = [], {}, None
        if any("vbib_block" in m for m in self.ctrl["embedded_meshes"]): return self.older()
        for m in self.ctrl["embedded_meshes"]:
            t = self.trees[m["m_nDataBlock"]] = gems.Tree(self.l[m["m_nDataBlock"]][1]).tree
            vs = [(np.frombuffer(gems.unmesh(self.l[v["m_nBlockIndex"]][1], v["m_nElementCount"], v["m_nElementSizeInBytes"]), np.uint8).reshape(v["m_nElementCount"], -1), v) for v in m["m_vertexBuffers"]]
            ix = [triangles(self.l[v["m_nBlockIndex"]][1], v["m_nElementCount"], v["m_nElementSizeInBytes"]) for v in m["m_indexBuffers"]]
            for o in t["m_sceneObjects"]:
                for c in o["m_drawCalls"]:
                    rows, v = vs[c["m_vertexBuffers"][0]["m_hBuffer"]]; i = ix[c["m_indexBuffer"]["m_hBuffer"]][c["m_nStartIndex"]:c["m_nStartIndex"] + c["m_nIndexCount"]] + c["m_nBaseVertex"]
                    self.parts.append({"mesh": m, "call": c, "rows": rows, "tri": i.reshape(-1, 3), "buffer": v, "fields": {(str(f["m_pSemanticName"]), f["m_nSemanticIndex"]): f["m_nOffset"] for f in v["m_inputLayoutFields"]}})

    def older(self):
        """A file whose points and triangles lie plainly in a block of their own."""
        self.old = []; words = lambda b, at: struct.unpack_from("<6I", b, at)
        for m in self.ctrl["embedded_meshes"]:
            t = self.trees[m["data_block"]] = gems.Tree(self.l[m["data_block"]][1]).tree; b = self.l[m["vbib_block"]][1]; vo, vn, io_, in_ = struct.unpack_from("<4I", b); vs, ix = [], []
            for i in range(vn):
                at = vo + 24 * i; n, size, ao, ac, do, dz = words(b, at); size &= 0xffff; heads = b[at + 8 + ao:at + 8 + ao + 56 * ac]; vs.append((np.frombuffer(gems.unmesh(b[at + 16 + do:at + 16 + do + dz], n, size), np.uint8).reshape(n, size), {"m_inputLayoutFields": [dict(zip(("m_pSemanticName", "m_nSemanticIndex", "m_Format", "m_nOffset"), (heads[j:j + 32].split(b"\0")[0].decode(), *struct.unpack_from("<3I", heads, j + 32)))) for j in range(0, len(heads), 56)]}, heads))
            for i in range(in_): at = 8 + io_ + 24 * i; n, size, _, _, do, dz = words(b, at); ix.append(triangles(b[at + 16 + do:at + 16 + do + dz], n, size & 0xffff))
            if vn != 1 or in_ != 1: raise ValueError("more than one buffer")
            self.old.append((m, vs[0][2]))
            for o in t["m_sceneObjects"]:
                for c in o["m_drawCalls"]:
                    rows, v, _ = vs[0]; i = ix[0][c["m_nStartIndex"]:c["m_nStartIndex"] + c["m_nIndexCount"]] + c["m_nBaseVertex"]; self.parts.append({"mesh": m, "call": c, "rows": rows, "tri": i.reshape(-1, 3), "buffer": v, "fields": {(str(f["m_pSemanticName"]), f["m_nSemanticIndex"]): f["m_nOffset"] for f in v["m_inputLayoutFields"]}})

    def write_older(self, l, new):
        for m, heads in self.old:
            ps = [(p, p["rows"][p["tri"].ravel()] if r is None else r) for p, r in zip(self.parts, new) if p["mesh"] is m]; rows = np.concatenate([r for _, r in ps]); n = len(rows); wide = 4 if n > 65535 else 2; first = 0
            for p, r in ps: p["call"].update(m_nVertexCount=n, m_nIndexCount=len(r), m_nStartIndex=first, m_nBaseVertex=0); first += len(r)
            body = rows.tobytes(); a, d = 64, 64 + len(heads); d += -d % 16; e = d + len(body); e += -e % 16; idx = np.arange(n, dtype=f"<u{wide}").tobytes()      # the two lists of buffers, what a point holds, the points, the triangles
            b = struct.pack("<4I", 16, 1, 32, 1) + struct.pack("<6I", n, rows.shape[1], a - 24, len(heads) // 56, d - 32, len(body)) + struct.pack("<6I", n, wide, 0, 0, e - 56, len(idx)); b = b.ljust(a, b"\0") + heads; b = b.ljust(d, b"\0") + body; l[m["vbib_block"]] = "MBUF", b.ljust(e, b"\0") + idx

    def write(self, new):
        """new: for every part its points as rows of bytes, three for each triangle, or None: it stays."""
        l = list(self.l); by = {}
        if self.old: self.write_older(l, new)
        for p, rows in () if self.old else zip(self.parts, new): c = p["call"]; by.setdefault((id(p["mesh"]), c["m_vertexBuffers"][0]["m_hBuffer"], c["m_indexBuffer"]["m_hBuffer"]), []).append((p, p["rows"][p["tri"].ravel()] if rows is None else rows))
        for (_, vb, ib), ps in by.items():               # what lay in one buffer stays in one: merged models are drawn all at once from it
            m = ps[0][0]["mesh"]; rows = np.concatenate([r for _, r in ps]); n = len(rows); wide = 4 if n > 65535 else 2; first = 0
            for v, size, kind, d in ((m["m_vertexBuffers"][vb], rows.shape[1], "MVTX", rows.tobytes()), (m["m_indexBuffers"][ib], wide, "MIDX", np.arange(n, dtype=f"<u{wide}").tobytes())):
                l[v["m_nBlockIndex"]] = kind, d; v.update(m_nElementCount=n, m_nElementSizeInBytes=size, m_bMeshoptCompressed=False, m_bMeshoptIndexSequence=False, m_bCompressedZSTD=False)
            for p, r in ps: p["call"].update(m_nVertexCount=n, m_nIndexCount=len(r), m_nStartIndex=first, m_nBaseVertex=0); first += len(r)
        for i, t in self.trees.items(): l[i] = l[i][0], gems.write(t, l[i][1][4:20])
        l[self.at["CTRL"]] = "CTRL", gems.write(self.ctrl, l[self.at["CTRL"]][1][4:20]); refs = "RERL", gems.asks([r for r in gems.needs(self.b) if r[1] != NAME + ".vmat"] + [(gems.number(NAME + ".vmat"), NAME + ".vmat")])      # a file names everything it loads
        if "RERL" in self.at: l[self.at["RERL"]] = refs
        else: l.append(refs)
        return gems.bundle(self.b, l)



NEED = re.compile(r"materials/(?!models/(heroes|items|courier))|models/props_(tree|structures|debris|magic|nature|wildlife|consumables)/|particles/(world_|dire_fx|addons_gameplay)")      # all it reads in the main package
FORMAT = 2                                  # raise it when the look changes: the map is made again
SIDE = 256, 16; STEP = 6
PLAIN, PICTURE = "materials/maps/backgrounds/guilds/guilds_bg.vmat_c", "materials/default/default_fresnelwarprim_tga_af004cb2.vtex_c"      # Valve's plainest material and an unpacked picture of the right size: the moulds


class Palette:
    def __init__(self): self.all = {}

    def uv(self, rgb):
        """Colours, k x 3, light as it is, as places in the picture. Near ones share a place."""
        q = np.clip(np.round(screen(rgb) * 255 / STEP) * STEP, 0, 255).astype(int)
        keys, back = np.unique(q[:, 0] << 16 | q[:, 1] << 8 | q[:, 2], return_inverse=True); at = np.array([self.all.setdefault(int(k), len(self.all)) for k in keys], int)[back.ravel()]
        return np.stack([(at % SIDE[0] + .5) / SIDE[0], (at // SIDE[0] + .5) / SIDE[1]], 1)

    def files(self, whole):
        w, h = SIDE
        if len(self.all) > w * h: raise ValueError(f"{len(self.all)} colours")
        px = np.zeros((w * h, 4), np.uint8); px[:, 3] = 255; px[:len(self.all), :3] = [(k >> 16, k >> 8 & 255, k & 255) for k in self.all]; b = whole.read(PICTURE); size = struct.unpack_from("<I", b)[0]
        if len(b) - size != 4 * w * h: raise ValueError("the mould of the picture has changed")
        v = whole.read(PLAIN); t = gems.Tree(gems.data(v)).tree; t["m_materialName"] = NAME + ".vmat"; t["m_textureParams"][0]["m_pValue"] = gems.Flagged(NAME + ".vtex"); t["m_textureParams"][0]["m_pValue"].flag = getattr(gems.Tree(gems.data(v)).tree["m_textureParams"][0]["m_pValue"], "flag", 0)
        o = next(s for _, k, s, _ in refit.blocks(b) if k == "DATA"); b = bytearray(b); struct.pack_into("<H", b, o + 2, 0)      # the mould is a strip of light, "one line": an ordinary flat picture now
        return {NAME + ".vtex_c": bytes(b[:size]) + px.tobytes(), NAME + ".vmat_c": gems.rebuild(v, {"DATA": gems.write(t, gems.data(v)[4:20]), "RERL": gems.asks([(gems.number(NAME + ".vtex"), NAME + ".vtex")])})}


def facets(p, colour, pal, pos=None):
    """The rows of a part where every triangle stands alone, has its own flat side and one colour. colour(places k x 3 x 3, normals, rows of the old points k x 3 x size, which of the triangles are left)."""
    R = p["rows"][p["tri"]]; P = R[..., :12].copy().view("<f4").astype(float) if pos is None else pos; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ok = np.linalg.norm(N, axis=1) > 1e-6; R, P, N = R[ok].copy(), P[ok], N[ok]; f = p["fields"]
    if not len(P): return p["rows"][:1].repeat(3, 0)      # nothing left: one empty triangle
    N /= np.linalg.norm(N, axis=1, keepdims=True); uv = pal.uv(colour(P, N, R, ok)); put = lambda at, v: R.__setitem__((slice(None), slice(None), slice(at, at + v.dtype.itemsize * v.shape[-1])), np.repeat(np.ascontiguousarray(v).view(np.uint8).reshape(len(v), 1, -1), 3, 1))
    R[..., :12] = P.astype("<f4").view(np.uint8).reshape(*P.shape[:2], 12)
    form = {(str(x["m_pSemanticName"]), x["m_nSemanticIndex"]): x["m_Format"] for x in p["buffer"]["m_inputLayoutFields"]}
    put(f["NORMAL", 0], (frame if form["NORMAL", 0] == 42 else frame8)(N)[:, None]); kind = form["TEXCOORD", 0]; put(f["TEXCOORD", 0], uv.astype({16: "<f4", 34: "<f2"}[kind]) if kind in (16, 34) else np.round(uv * {35: 65535, 37: 32767}[kind]).astype({35: "<u2", 37: "<i2"}[kind]))
    return R.reshape(-1, R.shape[-1])


def linear(c): c = np.asarray(c, float); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def screen(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


class Paint:
    """The colours of Dota's own materials: `at` gives one colour and the share that is not cut out for every triangle."""
    def __init__(self, *paks): self.paks = paks; self.known = {}; self.flat = {}

    def read(self, name): return next((p.read(name + "_c") for p in self.paks if name + "_c" in p.index), None)

    def picture(self, name):
        """A small copy of a compiled picture, height x width x 4, light as it is (not as a screen shows it)."""
        if name in self.known: return self.known[name]
        b = self.read(name); out = None
        if b:
            size = struct.unpack_from("<I", b)[0]; o = next(s for _, k, s, _ in refit.blocks(b) if k == "DATA"); w, h = struct.unpack_from("<HH", b, o + 20); levels, form = b[o + 27], b[o + 26]; end = len(b); unit = {1: 8, 2: 16, 4: 4}.get(form)
            for _ in range(levels if unit else 0):
                n = w * h * 4 if form == 4 else (w + 3) // 4 * ((h + 3) // 4) * unit
                if max(w, h) <= 128 or end - n <= size:
                    d = b[end - n:end]
                    if len(d) == n and end - n >= size:
                        x = Image.frombytes("RGBA", (w, h), d) if form == 4 else Image.open(io.BytesIO(struct.pack("<4s7I44s8I5I", b"DDS ", 124, 0x81007, h, w, n, 0, 0, b"", 32, 4, 0x31545844 if form == 1 else 0x35545844, 0, 0, 0, 0, 0, 0x1000, 0, 0, 0, 0) + d)).convert("RGBA")
                        x = np.asarray(x, float) / 255; out = np.dstack([linear(x[..., :3]), x[..., 3:]]).astype("f4")
                    break
                end -= n; w, h = max(1, w // 2), max(1, h // 2)
        self.known[name] = out; return out

    def material(self, name):
        """(picture, tint, whether it has holes, the ground's four colours, their second ones and the share of those, or None)"""
        if name in self.flat: return self.flat[name]
        b = self.read(name); d = gems.data(b) if b else b""; pic = None; tint = np.ones(3); ground = None
        if d[1:4] == b"3VK":
            t = gems.Tree(d).tree; tex = {str(x["m_name"]): str(x["m_pValue"]) for x in t["m_textureParams"]}; vec = {str(x["m_name"]): x["m_value"] for x in t["m_vectorParams"]}; pic = tex.get("g_tColor"); tint = np.array((vec.get("g_vColorTint") or [1, 1, 1])[:3], float)
            if "g_tColor0" in tex:                       # every layer has two tints and a picture that says where the second one is: the trodden paths of the Radiant
                mask = self.picture(tex["g_tTintMasks"]).mean((0, 1)) if "g_tTintMasks" in tex else np.zeros(4); of = lambda i, tint: self.picture(tex[f"g_tColor{i}"])[..., :3].mean((0, 1)) * (vec.get(tint + str(i)) or [1, 1, 1])[:3] if f"g_tColor{i}" in tex else np.zeros(3)
                ground = np.array([of(i, "g_vColorTint") for i in range(4)]), np.array([of(i, "g_vColorTintB") for i in range(4)]), mask
        elif b:                                          # an old one keeps only the numbers of the names: the picture is known by its own name
            names = [n for _, n in gems.needs(b) if n.endswith(".vtex") and not re.search(r"(?i)noise|normal|_nrm|_refl|mask|spec|illum|fresnel|warp|_ao_|/default/", n)]; own = name.split("/")[-1][:-5]; names.sort(key=lambda n: (own[:8] not in n, "color" not in n)); pic = names[0] if names else None
        got = self.flat[name] = pic and self.picture(pic), tint, bool(re.search(rb"F_ALPHA_TEST|F_TRANSLUCENT", d)), ground; return got

    def at(self, name, uv):
        pic, tint, holes, _ = self.material(name)
        if pic is None: return None, None
        h, w = pic.shape[:2]; c = np.zeros((len(uv), 4))
        for k in SPOTS: p = np.nan_to_num(np.tensordot(uv, k, (1, 0))); c += pic[np.floor(p[:, 1] % 1 * h).astype(int) % h, np.floor(p[:, 0] % 1 * w).astype(int) % w]
        c /= len(SPOTS); return c[:, :3] * tint, c[:, 3] if holes else np.ones(len(c))


SPOTS = np.array([[4, 4, 4], [8, 2, 2], [2, 8, 2], [2, 2, 8], [6, 5, 1], [1, 6, 5], [5, 1, 6]]) / 12


def places(p): return p["rows"][p["tri"]][..., :12].copy().view("<f4").astype(float)


def corner(p):
    """The places in the picture of every triangle of a part, k x 3 x 2."""
    f = p["fields"]["TEXCOORD", 0]; form = next(x["m_Format"] for x in p["buffer"]["m_inputLayoutFields"] if (str(x["m_pSemanticName"]), x["m_nSemanticIndex"]) == ("TEXCOORD", 0)); kind, n, by = {16: ("<f4", 8, 1), 34: ("<f2", 4, 1), 35: ("<u2", 4, 65535), 37: ("<i2", 4, 32767)}[form]
    return p["rows"][p["tri"]][..., f:f + n].copy().view(kind).astype(float) / by



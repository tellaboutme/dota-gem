"""Seats an ordinary weapon in the hand of an arcana that moves its weapon by a bone of its own (Drow's: skins.SEAT).
Only names of bones and the bind matrices change, on a copy of Valve's compiled model; the meshes stay as they are."""
import ctypes, importlib.util, os, struct, subprocess, sys, sysconfig, zlib
import numpy as np


def _fast():
    """fast.c, the slow loops of gems.py, built once for this Python and this text of it. None without gcc, on Windows and macOS: then the same is done in Python. GEM_PLAIN=1 asks for that."""
    if sys.platform != "linux" or os.environ.get("GEM_PLAIN"): return None
    try:
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fast.c")
        with open(src, "rb") as f: at = f"{os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')}/d2-overplus/fast-{zlib.crc32(f.read()):08x}-{sysconfig.get_config_var('SOABI')}.so"
        if not os.path.exists(at):
            os.makedirs(os.path.dirname(at), exist_ok=True); new = f"{at}.{os.getpid()}"
            subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-I" + sysconfig.get_path("include"), src, "-o", new], check=True, capture_output=True, timeout=60); os.replace(new, at)
        spec = importlib.util.spec_from_file_location("fast", at); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    except (OSError, ImportError, subprocess.SubprocessError): return None


FAST = _fast()

try: LZ4 = ctypes.CDLL("liblz4.so.1").LZ4_decompress_safe_usingDict      # the system's own reader is about 50 times as fast; without it (Windows, macOS) the one below does the same
except (OSError, AttributeError): LZ4 = None


def unlz4(b, size, before=b""):
    """before: what was unpacked earlier, for pieces that lean on it."""
    if LZ4 and size:
        b, before = bytes(b), bytes(before[-65536:]); out = ctypes.create_string_buffer(size)
        if LZ4(b, out, len(b), size, before, len(before)) != size: raise ValueError("broken block")
        return out.raw
    out, i = bytearray(before), 0; size += len(before)
    def more(n):
        nonlocal i
        while n >= 15 and b[i] == 255: n += 255; i += 1
        if n >= 15: n += b[i]; i += 1
        return n
    while i < len(b):
        t = b[i]; i += 1; n = more(t >> 4); out += b[i:i + n]; i += n
        if i >= len(b): break
        back = b[i] | b[i + 1] << 8; i += 2; n = more(t & 15) + 4; at = len(out) - back
        if back <= 0 or at < 0: raise ValueError("broken block")
        if back >= n: out += out[at:at + n]
        else:
            for k in range(n): out.append(out[at + k])
    if len(out) != size: raise ValueError("broken block")
    return bytes(out[len(before):])


def literal(b):
    """A valid LZ4 block that holds the bytes as they are."""
    n = len(b); head = bytes([min(n, 15) << 4])
    if n >= 15: head += b"\xff" * ((n - 15) // 255) + bytes([(n - 15) % 255])
    return head + b


CODES = {c: struct.Struct("<" + c) for c in "bBhHiIqQfd"}
I4, F4, F8 = (struct.Struct(x).unpack_from for x in ("<i", "<f", "<d")); FIXED = {1: None, 13: True, 14: False, 15: 0, 16: 1, 17: 0.0, 18: 1.0, 26: 0, 27: 1}


def texts(d, at, count):
    """(count texts from `at` on, each with a zero behind it; where they end)."""
    l = bytes(memoryview(d)[at:]).split(b"\0", count)
    if len(l) <= count: raise ValueError("the texts end too early")
    l.pop(); return l, at + sum(map(len, l)) + count


class KV3:
    """A block of format 2 to 5: the tree, where each number lies, and the list of strings."""
    brief = False      # True: raw bytes that stand behind the tree in pieces of their own (format 4, zstd) stay packed, in `rest`
    def __init__(self, b):
        self.ver = b[0]; self.b = b
        self.alt = None
        if b[1:4] == b"3VK" and self.ver == 5: return self.five(b)
        if b[1:4] == b"3VK" and self.ver == 1: return self.one(b)
        if b[1:4] != b"3VK" or not 2 <= self.ver <= 4: raise ValueError(f"block format {b[0]} is not supported")
        self.comp, _, _, self.nb, self.ni, self.nd, self.ns, _, _, self.size, self.packed, self.blobs, _ = struct.unpack_from("<IHHIIIIHHIIII", b, 20); self.head = 72 if self.ver >= 4 else 64
        self.n2 = struct.unpack_from("<I", b, 64)[0] if self.ver >= 4 else 0
        raw = b[self.head:self.head + (self.packed if self.comp else self.size)]; self.tail = b[self.head + len(raw):]
        if self.comp not in (0, 1, 2): raise ValueError("compression is not supported")
        if self.brief and self.comp == 2 and self.ver == 4: from compression.zstd import ZstdDecompressor; z = ZstdDecompressor(); self.d = bytearray(z.decompress(raw)); self.rest = z.unused_data
        else: self.d = bytearray(zstd(raw) if self.comp == 2 else unlz4(raw, self.size) if self.comp else raw)      # with zstd the raw bytes of the block follow in the same piece
        up = lambda n, k: (n + k - 1) // k * k
        self.at2 = up(self.nb, 2) if self.n2 else self.nb; self.ints = up(self.at2 + 2 * self.n2, 4); self.dbl = up(self.ints + 4 * self.ni, 8); self.str = self.dbl + 8 * self.nd
        self.names, p = texts(self.d, self.str, struct.unpack_from("<I", self.d, self.ints)[0]); self.types = p
        self.c1, self.c2, self.c4, self.c8, self.t = 0, self.at2, self.ints + 4, self.dbl, p; self._tree = None

    def one(self, b):
        """The oldest form: one part, no lengths of the lists."""
        comp, self.nb, self.ni, self.nd, size = struct.unpack_from("<5I", b, 20); self.n2 = self.blobs = 0; self.d = bytearray(unlz4(b[40:], size) if comp == 1 else b[40:40 + size]); up = lambda n, k: (n + k - 1) // k * k
        self.at2 = self.nb; self.ints = up(self.nb, 4); self.dbl = up(self.ints + 4 * self.ni, 8); self.str = self.dbl + 8 * self.nd; self.names, p = texts(self.d, self.str, struct.unpack_from("<I", self.d, self.ints)[0]); self.types = p; self.c1, self.c2, self.c4, self.c8, self.t = 0, self.at2, self.ints + 4, self.dbl, p; self._tree = None

    def five(self, b):
        """Two parts: the first has the strings and the long lists, the second the rest and the types."""
        self.h = h = list(struct.unpack_from("<IHHIIIIHHIIIII13I", b, 20)); self.head = 120
        if h[0] not in (0, 1, 2) or h[0] == 1 and h[11] and not h[1] == 0: raise ValueError("compression is not supported")
        u1, c1, u2, c2 = h[15:19]; c1, c2 = (c1, c2) if h[0] else (u1, u2); un = {0: lambda x, n: x[:n], 1: unlz4, 2: zstd}[h[0]]; one = un(b[120:120 + c1], u1); two = un(b[120 + c1:120 + c1 + c2], u2); self.tail = b[120 + c1 + c2:]; self.d = bytearray(one + two); self.u1, self.packed2 = u1, b[120 + c1:120 + c1 + c2]
        def lay(at, base, n1, n2, n4, n8):
            up = lambda n, k: base + (n - base + k - 1) // k * k
            p1 = at; p2 = up(p1 + n1, 2) if n2 else p1 + n1; p4 = up(p2 + 2 * n2, 4) if n4 else p2 + 2 * n2; p8 = up(p4 + 4 * n4, 8) if n8 else p4 + 4 * n4; return [p1, p2, p4, p8], p8 + 8 * n8
        first, self.end1 = lay(0, 0, h[3], h[13], h[4], h[5]); count = struct.unpack_from("<I", self.d, first[2])[0]; first[2] += 4; self.names, p = texts(self.d, 0, count)
        first[0] = self.types = p; self.obj = u1; (self.c1, self.c2, self.c4, self.c8), self.t = lay(u1 + 4 * h[24], u1, *h[19:23]); self.alt = first; self.n2 = 1; self.blobs = h[11]; self._tree = None

    def flip(self): (self.c1, self.c2, self.c4, self.c8), self.alt = self.alt, [self.c1, self.c2, self.c4, self.c8]

    @property
    def tree(self):
        if self._tree is None: self._tree = self.value(*self.kind())
        return self._tree

    def take(self, name, size, code):
        at = getattr(self, name); setattr(self, name, at + size); return CODES[code].unpack_from(self.d, at)[0]

    # the same for the usual sizes: a model has a million of them
    def i4(self): at = self.c4; self.c4 = at + 4; return I4(self.d, at)[0]

    def byte(self): at = self.c1; self.c1 = at + 1; return self.d[at]

    def kind(self):
        t = self.d[self.t]; self.t += 1; more = t & 0x80; t &= 0x3f if self.ver >= 3 else 0x7f
        if more: self.t += 1
        return (t,)

    def value(self, t):
        if t == 6:
            at = self.c4; self.c4 = at + 4; i = I4(self.d, at)[0]; return Text("" if i < 0 else self.names[i].decode(errors="surrogateescape"), at)
        if t in FIXED: return FIXED[t]
        if t == 19: at = self.c4; self.c4 = at + 4; return Number(F4(self.d, at)[0], at, "<f")
        if t == 5: at = self.c8; self.c8 = at + 8; return Number(F8(self.d, at)[0], at, "<d")
        if t == 11: return self.i4()
        kind, value = self.kind, self.value
        if t == 9:
            n = self.take("obj", 4, "I") if self.alt else self.i4(); out, names, i4 = {}, self.names, self.i4
            for _ in range(n): k = names[i4()].decode(); out[k] = value(*kind())
            return out
        if t == 8: return [value(*kind()) for _ in range(self.i4())]
        if t in (10, 24): n = self.i4() if t == 10 else self.byte(); k = kind(); return [value(*k) for _ in range(n)]
        if t == 25:
            n = self.byte(); k = kind(); self.flip(); v = [value(*k) for _ in range(n)]; self.flip(); return v
        if t == 2: return bool(self.byte())
        if t == 23: return self.byte()
        if t == 22: return self.take("c1", 1, "b")
        if t in (20, 21): return self.take("c2", 2, "h" if t == 20 else "H") if self.n2 else self.i4()
        if t == 12: return self.take("c4", 4, "I")
        if t in (3, 4): return self.take("c8", 8, "q" if t == 3 else "Q")
        if t == 7: n = 0 if self.blobs else self.i4(); self.c1 += n; return None      # raw bytes are not needed here
        raise ValueError(f"value type {t} is not supported")

    def put(self, numbers, new):
        for x, v in zip(numbers, new):
            if isinstance(x, Number): struct.pack_into(x.code, self.d, x.at, v)
            elif abs(x - v) > 1e-4: raise ValueError("a number has no room of its own")

    def bytes(self, rename):
        s = b"".join(rename.get(n, n) + b"\0" for n in self.names)
        if self.alt:
            h = self.h[:]
            if not h[0]:                         # a small block that Valve left unpacked: written the usual way
                if h[11]: raise ValueError("an unpacked block with raw bytes is not written again")
                self.packed2 = literal(bytes(self.d[self.u1:])); h[0], h[2], h[18] = 1, 16384, len(self.packed2)
            n1 = h[3] + len(s) - self.types; d = s + bytes(self.d[self.types:h[3]]); at = h[3]
            for n, k in ((2 * h[13], 2), (4 * h[4], 4), (8 * h[5], 8)):
                if n: at = (at + k - 1) // k * k; d += b"\0" * (-len(d) % k) + bytes(self.d[at:at + n]); at += n
            d += bytes(self.d[at:self.u1]); body = literal(d); new = h[:]; new[3] = n1; new[9] = len(d) + h[17]; new[10] = len(body) + h[18]; new[15], new[16] = len(d), len(body)
            if bytes(self.d[self.u1:]) != unlz4(self.packed2, h[17]): self.packed2 = literal(bytes(self.d[self.u1:])); new[10] = len(body) + len(self.packed2); new[18] = len(self.packed2)
            return self.b[:20] + struct.pack("<IHHIIIIHHIIIII13I", *new) + body + self.packed2 + self.tail
        grow = len(s) - (self.types - self.str); d = bytes(self.d[:self.str]) + s + bytes(self.d[self.types:]); body = literal(d) if self.comp else d
        h = bytearray(self.b[:self.head]); struct.pack_into("<I", h, 40, self.ns + grow); struct.pack_into("<II", h, 48, len(d), len(body) if self.comp else self.packed and len(d)); return bytes(h) + body + self.tail


class Number(float):
    def __new__(cls, v, at, code): x = float.__new__(cls, v); x.at, x.code = at, code; return x


def zstd(raw, size=None):
    from compression.zstd import decompress      # part of Python since 3.14
    d = decompress(raw); assert size in (None, len(d)); return d


class Text(str):
    def __new__(cls, v, at): x = str.__new__(cls, v); x.at = at; return x


def turn(q):
    x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def quat(m):
    """The rotation as x, y, z, w: the eigenvector way, which has no special cases."""
    a, b, c = m; k = np.array([[a[0] - b[1] - c[2], b[0] + a[1], c[0] + a[2], c[1] - b[2]], [b[0] + a[1], b[1] - a[0] - c[2], c[1] + b[2], a[2] - c[0]], [c[0] + a[2], c[1] + b[2], c[2] - a[0] - b[1], b[0] - a[1]], [c[1] - b[2], a[2] - c[0], b[0] - a[1], a[0] + b[1] + c[2]]]); return np.linalg.eigh(k)[1][:, -1]


def four(rows): return np.vstack([np.array([float(v) for v in rows]).reshape(3, 4), [0, 0, 0, 1]])


def blocks(b):
    o, n = struct.unpack_from("<II", b, 8); return [(at, b[at:at + 4].decode(), at + 4 + struct.unpack_from("<I", b, at + 4)[0], struct.unpack_from("<I", b, at + 8)[0]) for at in range(8 + o, 8 + o + 12 * n, 12)]


def seat(b, old, bone, move):
    """The model `b` whose main bone `old` now follows the hero's bone `bone`; `move`, 4x4, is the place of the weapon on it."""
    table = blocks(b); kv = {at: KV3(b[s:s + n]) for at, _, s, n in table if b[s + 1:s + 4] == b"3VK"}; kinds = {at: k for at, k, _, _ in table}
    names = next(kv[at].tree["m_modelSkeleton"]["m_boneName"] for at in kv if kinds[at] == "DATA")
    old = next((n for n in names if n.lower() == old.lower()), None)      # the game does not tell the case of a bone
    if old is None: raise ValueError("no such bone")
    rename = {n.encode(): b"~" + n.encode()[1:] for n in names}; rename[old.encode()] = bone.encode()      # the hero has the other bones too, but far from the hand: under new names they follow this model
    for at in kv:
        if kinds[at] != "MDAT": continue
        t = kv[at].tree; inv = {x["m_boneName"]: four(x["m_invBindPose"]) for x in t["m_skeleton"]["m_bones"]}; root = inv.get(old)
        if root is None: raise ValueError("the mesh does not know the bone")
        shift = {n: m @ np.linalg.inv(root) @ move @ root @ np.linalg.inv(m) for n, m in inv.items()}
        for x in t["m_skeleton"]["m_bones"]: n = x["m_boneName"]; kv[at].put(x["m_invBindPose"], (shift[n] @ inv[n])[:3].ravel())
        for x in t.get("m_attachments") or []:
            x = x.get("value", x)
            for n, q, o in zip(x["m_influenceNames"], x["m_vInfluenceRotations"], x["m_vInfluenceOffsets"]):
                if n not in shift: continue
                m = np.eye(4); m[:3, :3] = turn([float(v) for v in q]); m[:3, 3] = [float(v) for v in o]; m = shift[n] @ m; kv[at].put(q, quat(m[:3, :3])); kv[at].put(o, m[:3, 3])
    head = bytearray(b[:min(s for _, _, s, _ in table)]); out = b""; place = {}
    for at, k, s, n in table:
        d = kv[at].bytes(rename) if at in kv else b[s:s + n]; out += b"\0" * (-(len(head) + len(out)) % 16); place = len(head) + len(out); out += d; struct.pack_into("<II", head, at + 4, place - at - 4, len(d))
    struct.pack_into("<I", head, 0, len(head) + len(out)); return bytes(head) + out

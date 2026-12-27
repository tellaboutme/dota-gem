"""Draws the panel as one picture. All coordinates are for a 1180x800 panel; Canvas scales them."""
import concurrent.futures, functools, io, json, math, os, random, time, unicodedata, urllib.request
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import themes
from backdrop import DIM
from themes import tr

W, H, LW = 1180, 800, 372                    # panel size, width of the player list
X0, X1 = LW + 32, W - 32
DATA = os.path.expanduser("~/.local/share/d2-overplus")
HEROES = {int(k): v for k, v in json.load(open(os.path.expanduser("~/.local/share/d2pt-shop/constants/heroes.json"))).items()}
HEROES.setdefault(150, {"img": "/apps/dota2/images/dota_react/heroes/bex.png", "localized_name": "Bex"})   # newer than the shop's table
RANKS = ["", "Рекрут", "Страж", "Рыцарь", "Герой", "Легенда", "Властелин", "Божество", "Титан"]
ROLES = ("Керри", "Мид", "Оффлейн", "Саппорт", "Фулл-саппорт")
MONTHS = ("янв фев мар апр мая июн июл авг сен окт ноя дек".split(), "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())
ROW, SLOTS = 38, (1, 4, 5, 5)                # rows reserved per list section: hit areas never move
FORM_Y, SEARCH = 256, (X1 - 316, 24, 220, 36)


DOTA_FONTS = os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta/game/dota/panorama/fonts/")
FONTS = (None, "/usr/share/fonts/TTF/Rubik[wght].ttf", "/usr/share/fonts/noto/NotoSans-%s.ttf", "/usr/share/fonts/inter/InterVariable.ttf")
FALLBACK = ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", *(f"/usr/share/fonts/noto/NotoSans{x}.ttf" for x in ("-Medium", "Math-Regular", "Symbols-Medium", "Symbols2-Regular", "Arabic-Medium", "Hebrew-Medium", "Devanagari-Medium", "Thai-Medium")))
SS = 4                                       # text is drawn 4x larger and scaled down: letters keep their exact spacing


@functools.lru_cache(None)
def font(size, weight, face=0):
    name = {400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold"}[weight]
    try:
        if face == 0:                        # Dota's own Radiance has no medium cut
            return ImageFont.truetype(DOTA_FONTS + "radiance-" + name.lower().replace("medium", "semibold") + ".otf", round(size * 1.06))
        f = ImageFont.truetype(FONTS[face].replace("%s", name), size)
        if face != 2:
            axes = [a["name"] for a in f.get_variation_axes()]
            f.set_variation_by_axes([weight if a == b"Weight" else 32 for a in axes])
        return f
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/inter/InterVariable.ttf", size)


@functools.lru_cache(None)
def fallbacks(size):
    return [ImageFont.truetype(p, size) for p in FALLBACK if os.path.exists(p)] or [font(size, 500, 3)]


@functools.lru_cache(4096)
def has_glyph(ch, face, weight):
    f = font(40, weight, face)
    return ch.isspace() or bytes(f.getmask(ch)) != bytes(f.getmask("\uffff"))


@functools.lru_cache(4096)
def in_fallback(ch):
    """Number of the first spare font that has this letter, None: nobody has it."""
    return next((i for i, f in enumerate(fallbacks(40)) if ch.isspace() or bytes(f.getmask(ch)) != bytes(f.getmask("\uffff"))), None)


@functools.lru_cache(4096)
def text_mask(text, size, weight, face):
    """(alpha picture, ascent line) of one string, with missing letters (e.g. Chinese names) taken from Noto."""
    f, runs = font(size * SS, weight, face), []
    for ch in text:
        if runs and runs[-1][0] is not f and unicodedata.category(ch)[0] == "M": runs[-1][1] += ch; continue      # an Indian or Thai vowel sign belongs to the letter before it
        if unicodedata.category(ch)[0] == "M" and not has_glyph(ch, face, weight): continue      # frames and strokes over Latin letters: alone they are a dotted circle or an empty box
        i = None if has_glyph(ch, face, weight) else in_fallback(ch); g = f if i is None else fallbacks(size * SS)[i]
        if i is None and not has_glyph(ch, face, weight): continue          # emoji: no font here has them, and an empty box is worse than nothing
        if runs and runs[-1][0] is g:
            runs[-1][1] += ch
        else:
            runs.append([g, ch])
    if not runs and text.strip(): return text_mask("•••", size, weight, face)      # a name of emoji only
    w = sum(g.getlength(t) for g, t in runs)
    im = Image.new("L", (int(w) + 6 * SS, size * SS * 2)); d, x = ImageDraw.Draw(im), 2 * SS
    for g, t in runs:
        d.text((x, size * SS * 1.4), t, font=g, fill=255, anchor="ls"); x += g.getlength(t)
    return im.resize((round(im.width / SS), round(im.height / SS)), Image.LANCZOS), w / SS


def mask(w, h, r):
    return (mask_big if w * h > 60000 else mask_small)(w, h, r)


def mask_new(w, h, r):
    m = Image.new("L", (w * 4, h * 4))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), min(r * 4, w * 2, h * 2), fill=255)
    return m.resize((w, h), Image.LANCZOS)


mask_small, mask_big = functools.lru_cache(512)(mask_new), functools.lru_cache(8)(mask_new)      # a mask of the whole panel is a megabyte: dragging the corner kept one for every size
MISS = {}                                    # hero -> when to ask for the picture again


def hero_img(hid, w, h, r):
    p = os.path.join(DATA, "heroes", f"{hid}.png")
    try:
        if not os.path.exists(p):
            if time.time() < MISS.get(hid, 0): return None
            MISS[hid] = time.time() + 300
            os.makedirs(os.path.dirname(p), exist_ok=True)
            url = "https://cdn.cloudflare.steamstatic.com" + HEROES[hid]["img"].rstrip("?")
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=5).read()
            Image.open(io.BytesIO(data)).load()
            with open(p + ".tmp", "wb") as f:
                f.write(data)
            os.replace(p + ".tmp", p)
        return hero_file(p, w, h, r)
    except OSError:
        return None


@functools.lru_cache(512)
def hero_file(p, w, h, r):
    im = Image.open(p).convert("RGBA")
    k = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h)); im.putalpha(mask(w, h, r))
    return im


ITEMS = {}


def item_path(i):
    """File of an item's picture and where it comes from; Dota's own number -> name table is the shop's."""
    if not ITEMS:
        c = os.path.expanduser("~/.local/share/d2pt-shop/constants/"); d = json.load(open(c + "items.json"))
        ITEMS.update({int(k): (n, d.get(n, {}).get("img", "")) for k, n in json.load(open(c + "item_ids.json")).items()})
    n, img = ITEMS.get(i, ("", ""))
    return os.path.join(DATA, "items", os.path.basename(n) + ".png"), img


def get_items(m=None):
    """Downloads the item pictures of a match (or of all items, once) that are not here yet. Called by the loader, never while drawing."""
    item_path(0); ids = set(ITEMS) if m is None else {p.get(f"item_{k}") for p in m["players"] for k in (0, 1, 2, 3, 4, 5, "neutral")} - {0, None}
    os.makedirs(os.path.join(DATA, "items"), exist_ok=True)
    def one(i):
        p, img = item_path(i)
        if img and not os.path.exists(p):
            try:
                b = urllib.request.urlopen(urllib.request.Request("https://cdn.cloudflare.steamstatic.com" + img.split("?")[0], headers={"User-Agent": "curl/8"}), timeout=5).read(); Image.open(io.BytesIO(b)).load()
                with open(p + ".tmp", "wb") as f: f.write(b)
                os.replace(p + ".tmp", p)
            except OSError: pass
    with concurrent.futures.ThreadPoolExecutor(8) as ex: list(ex.map(one, ids))


@functools.lru_cache(1024)
def item_file(p, stamp, w, h, r, sq):
    im = Image.open(p).convert("RGBA")
    if sq: d = (im.width - im.height) // 2; im = im.crop((d, 0, d + im.height, im.height))
    im = im.resize((w, h), Image.LANCZOS); im.putalpha(mask(w, h, r)); return im


def item_img(i, w, h, r, sq=False):
    p = item_path(i)[0]
    try: return item_file(p, os.path.getmtime(p), w, h, r, sq)
    except OSError: return None


@functools.lru_cache(None)
def role_img(pos, size, col):
    """The game's own role icon, recoloured to the theme's text colour."""
    try:
        a = Image.open(os.path.join(DATA, "medals", f"role{pos}.png")).convert("RGBA").getchannel("A")
    except OSError:
        return None
    a = a.crop(a.getbbox()); k = size / max(a.size); a = a.resize((max(1, round(a.width * k)), max(1, round(a.height * k))), Image.LANCZOS)
    im = Image.new("RGBA", (size, size), col + (0,)); at = ((size - a.width) // 2, (size - a.height) // 2)
    im.paste(Image.new("RGBA", a.size, col + (255,)), at, a)
    return im


@functools.lru_cache(None)
def medal_img(tier, size):
    try:
        im = Image.open(os.path.join(DATA, "medals", f"rank{tier // 10}_psd.png")).convert("RGBA")
        if tier % 10 and tier < 80:
            im.alpha_composite(Image.open(os.path.join(DATA, "medals", f"pip{tier % 10}_psd.png")).convert("RGBA"))
    except OSError:
        return None
    return im.resize((size, size), Image.LANCZOS)


def rank(t, s):
    return "" if not t else tr(s, RANKS[t // 10]) + (f" {t % 10}" if t % 10 and t < 80 else "")


def games(n, s):
    if s["lang"]:
        return f"{n}\u00a0game" + ("s" if n != 1 else "")
    f = "игр" if n % 10 == 0 or n % 10 > 4 or 11 <= n % 100 <= 14 else "игра" if n % 10 == 1 else "игры"
    return f"{n}\u00a0{f}"


MODES = {1: "All Pick", 22: "All Pick", 23: "Turbo", 2: "Captains Mode", 3: "Random Draft", 4: "Single Draft", 5: "All Random", 18: "Ability Draft", 20: "ARDM", 21: "Solo Mid"}


def mode(gm, lobby, s):
    return ", ".join(x for x in (MODES.get(gm, ""), tr(s, "рейтинг") if lobby == 7 else "") if x)


def dec(x, s):
    return "—" if x is None else f"{x:.1f}" if s["lang"] else f"{x:.1f}".replace(".", ",")


class Canvas:
    def __init__(self, s, w=W, h=H, radius=16, bg="bg", top=0):
        self.s, self.p, self.k, self.cr = s, themes.palette(s), s["zoom"] / 100, themes.CORNERS[s["corners"]]
        self.oy = 0
        self.im = Image.new("RGBA", (self.q(w), self.q(h + top)), (0, 0, 0, 0)); self.d = ImageDraw.Draw(self.im)
        alpha = themes.ALPHA[s["opacity"]] if bg == "bg" else 255
        self.oy = self.q(top); self.box(0, 0, w, h, radius, self.p[bg] + (alpha,))
        self.oy = self.q(top)                    # everything drawn from here on sits below the strip

    def q(self, v):
        return round(v * self.k)

    def col(self, c):
        return self.p[c] if isinstance(c, str) else c

    def wr(self, v):
        return "mu" if v is None else "tx" if not self.s["colors"] or 47 < v < 53 else "win" if v >= 53 else "loss"

    def box(self, x, y, w, h, r, c, ins=0):
        # ins: this box lies so far inside one with corners r (less than 0: around it); only then the two edges run parallel at every setting of the corners. Edges are rounded, not sizes: neighbours stay evenly spaced at any scale
        x2, y2, x, y = self.q(x + w), self.q(y + h) + self.oy, self.q(x), self.q(y) + self.oy
        w, h, c = max(1, x2 - x), max(1, y2 - y), self.col(c)
        self.im.paste(Image.new("RGBA", (w, h), c if len(c) == 4 else c + (255,)), (x, y), mask(w, h, round(max(0, r * self.cr - ins) * self.k)))

    def text(self, x, y, s, size=15, weight=400, c="tx", a="lm", maxw=None):
        size, face, s = self.q(size), self.s["font"], str(s)
        if maxw and text_mask(s, size, weight, face)[1] > maxw * self.k:
            while s and text_mask(s + "…", size, weight, face)[1] > maxw * self.k:
                s = s[:-1]
            s = s.rstrip() + "…"
        m, w = text_mask(s, size, weight, face)
        cap = -font(size * SS, weight, face).getbbox("H", anchor="ls")[1] / SS          # centre on capital letters, same for every font
        px = x * self.k - {"l": 0, "m": w / 2, "r": w}[a[0]] - 2
        self.im.paste(self.col(c) + (255,), (round(px), round(y * self.k + cap / 2 - size * 1.4) + self.oy), m)

    def line(self, pts, c, w=2):
        q = 4; P = [(x * self.k * q, (y * self.k + self.oy) * q) for x, y in pts]; r = max(1, w * self.k) * q / 2; X, Y = zip(*P); x0, y0 = (int((min(v) - r) // q) - 1 for v in (X, Y)); x1, y1 = (int((max(v) + r) // q) + 2 for v in (X, Y))
        m = Image.new("L", ((x1 - x0) * q, (y1 - y0) * q)); d = ImageDraw.Draw(m); P = [(x - x0 * q, y - y0 * q) for x, y in P]; d.line(P, fill=255, width=round(2 * r), joint="curve")      # drawn large and scaled down, like everything else here, with round ends
        for x, y in (P[0], P[-1]): d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        self.im.paste(self.col(c) + (255,), (x0, y0), m.resize((x1 - x0, y1 - y0), Image.LANCZOS))

    def paste(self, im, x, y):
        if im:
            self.im.alpha_composite(im, (self.q(x), self.q(y) + self.oy))

    def frame(self, x, y, w, h, r, c, fill, t=1):
        """A box with an edge t wide. Counted in real pixels, or an edge would be lost in the rounding."""
        x0, y0, x1, y1, e = self.q(x), self.q(y) + self.oy, self.q(x + w), self.q(y + h) + self.oy, max(1, self.q(t)); c, fill = (z if len(z) == 4 else z + (255,) for z in map(self.col, (c, fill))); r = r * self.cr * self.k
        for i, z in ((0, c), (e, fill)): size = x1 - x0 - 2 * i, y1 - y0 - 2 * i; self.im.paste(Image.new("RGBA", size, z), (x0 + i, y0 + i), mask(*size, round(max(0, r - i))))

    def party(self, x, y, w, h, g, sure=True):
        """The tinted card behind the players of one party. A bar at the left: Dota says so; a paler one without it: a guess."""
        col = self.p[f"p{g % 2}"]; mix = lambda t: themes.mix(self.p["bg"], col, t); self.frame(x, y, w, h, 10, mix(.6 if sure else .5), mix(.16 if sure else .08), 1.5)
        if sure: self.box(x, y + 9, 4, h - 18, 2, col)

    def note(self, right, y, g, text):
        """How good a guess is, on the upper edge of its card; drawn after the rows, the row above may be highlighted."""
        w = text_mask(text, self.q(12), 600, self.s["font"])[1] / self.k + 16; self.box(right - w, y - 8, w, 17, 9, themes.mix(self.p["bg"], self.p[f"p{g % 2}"], .3)); self.text(right - w / 2, y + .5, text, 12, 600, "tx", "mm")

    def hero(self, hid, x, y, w, h, r):
        if hid in HEROES:
            self.paste(hero_img(hid, self.q(w), self.q(h), round(r * self.k * self.cr)), x, y)

    def role(self, pos, x, y, size, col="mu"):
        self.paste(role_img(pos, self.q(size), self.col(col)), x, y)

    def medal(self, tier, x, y, size):
        if tier:
            self.paste(medal_img(tier, self.q(size)), x, y)


# ------------------------------------------------------------------ hit areas (fixed, baked into the mod)
def tiles():
    tw = (X1 - X0 - 24) / 3
    return [(X0 + i * (tw + 12), 104, tw, 104) for i in range(3)]


def bars():
    bw = (X1 - X0 - 19 * 6) / 20
    return [(X0 + (19 - i) * (bw + 6), bw) for i in range(20)]      # game 0 is the newest and stands on the right


SECTIONS = ((27, 23, 112), (139, 23, 76))      # the header switch: this page and the skins (skins.src.js draws its own at the same place)


def list_rows():
    y, out, keys = 66, [], (["me"], [f"f{i}" for i in range(4)], [f"a{i}" for i in range(5)], [f"e{i}" for i in range(5)])
    for ks in keys:
        y += 28
        for k in ks:
            out.append((k, y)); y += ROW
        y += 10
    return out


def theme_tiles():
    w = (X1 - X0 - 4 * 12) / 5
    return [(X0 + (i % 5) * (w + 12), 104 + (i // 5) * 62, w, 52) for i in range(len(themes.NAMES))]


CW = 364; CARDS_Y = 278                              # the cards of the settings: two columns


def cards():
    """[(title, x, y, h, [setting])]: rows of 40, in the lower cards of 52."""
    out = []
    for i, col in enumerate(themes.CARDS):
        y = CARDS_Y
        for n, (title, keys) in enumerate(col):
            h = 12 + (52 if n else 40) * len(keys); out.append((title, X0 + i * (X1 - X0 - CW), y + 24, h, keys)); y += 24 + h + 16
    return out


def switches():
    """[(setting, x, y, w, h)]: a whole row is the button of its switch."""
    return [(k, x + 6, y + 6 + n * r, CW - 12, r) for _, x, y, h, keys in cards() for r in [(h - 12) // len(keys)] for n, k in enumerate(keys) if themes.switch(k)]


def option_rows():
    """[(setting, y, [(x, w)])]: right-aligned segments of equal width, 34 high."""
    n = themes.limit("accent"); out = [("accent", 230, [(X1 - (n - i) * 44 + 6, 44) for i in range(n)])]
    for _, x, y, h, keys in cards():
        r = (h - 12) // len(keys)
        for a, k in enumerate(keys):
            if k == "key" or themes.switch(k): continue
            n = len(themes.OPTIONS[k][1]); w = {2: 98, 3: 85, 4: 58, 5: 49}[n]
            out.append((k, y + 6 + a * r + (r - 34) // 2, [(x + CW - 8 - (n - i) * w, w) for i in range(n)]))
    return out


def label_room(k):
    """How wide the name of a setting may be before it runs under its buttons."""
    x = next(c[1] for c in cards() if k in c[4]) + 14
    return (binds()["key"][0] if k == "key" else x + CW - 90 if themes.switch(k) else next(r[2][0][0] for r in option_rows() if r[0] == k)) - x - 4


def binds():
    """The caps of the two keys, and the cross that takes the bar's key away."""
    _, x, y, h, keys = cards()[-1]; r = (h - 12) // len(keys); y0 = overlay_rows()[-1][1] + 36
    return {"key": (x + CW - 8 - 150, y + 6 + keys.index("key") * r + (r - 32) // 2, 150, 32), "ovkey": (X1 - 150, y0 - 1, 150, 32), "clear": (X1 - 188, y0 - 1, 32, 32)}


def cap(c, s, key, wait):
    """The key that is bound, or the wait for a new one."""
    x, y, w, h = binds()[key]; i = s[key] - (key == "ovkey"); c.box(x, y, w, h, 12, "ac" if wait else "on" if i >= 0 else "s1")
    c.text(x + w / 2, y + h / 2, tr(s, "Нажми клавишу…" if wait else "Нет") if wait or i < 0 else themes.BINDS[i][1], 13, 600, "bg" if wait else "onfg" if i >= 0 else "tx", "mm", maxw=w - 12)


def hits():
    """(key, x, y, w, h, corners, margin): the light under the cursor has the corners of what is drawn there and lies that far inside the area."""
    left = [(k, x, y, w, 30, 15, 0) for k, (x, y, w) in zip(("stats", "skins"), SECTIONS)] + [(f"sel:{k}", 12, y, LW - 24, ROW, 10, 0) for k, y in list_rows()]
    top = [("close", X1 - 36, 24, 36, 36, 18, 0), ("gear", X1 - 84, 24, 36, 36, 18, 0)]
    main = [(f"days:{d}", *t, 14, 0) for d, t in zip((7, 30, 180), tiles())] + [(f"tip:{i}", x - 3, 248, w + 6, 48, 4, 0) for i, (x, w) in enumerate(bars())]
    sets = [(f"set:theme:{i}", *t, 10, 0) for i, t in enumerate(theme_tiles())]
    sets += [(f"set:{k}:{i}", *((x + 6, y + 1, 32, 32, 999, 0) if k == "accent" else (x, y, w, 34, 14, 3))) for k, y, segs in option_rows() for i, (x, w) in enumerate(segs)] + [(f"set:{k}", *r, 14, 0) for k, *r in switches()] + [("bind:key", *binds()["key"], 12, 0), ("overlay", *OV_BUTTON, 16, 0), ("menubg", *BG_BUTTON, 16, 0), ("update", *NEW_BUTTON, 18, 0)]
    over = [(f"preset:{i}", *t, 18, 0) for i, t in enumerate(preset_tiles())] + [(f"set:{k}", *t, 16, 0) for k, t in part_tiles()] + [("home", *home_tile(), 16, 0)]
    over += [(f"set:{k}:{i}", x, y, w, 30, 12, 3) for k, y, segs in overlay_rows() for i, (x, w) in enumerate(segs)] + [("bind:ovkey", *binds()["ovkey"], 12, 0), ("set:ovkey:0", *binds()["clear"], 16, 0)]
    match = [("back", X0, 24, 36, 36, 18, 0)] + [(f"mp:{i}", X0 - 10, y + 1, X1 - X0 + 20, MROW - 2, 10, 0) for i, y in enumerate(match_rows())]
    main.append(("back", SEARCH[0] - 48, 24, 36, 36, 18, 0)); main.append(("live", *NOW_BUTTON, 15, 0)); match.append(("live", *NOW_BUTTON, 15, 0))
    return {"match": left + top + match, "main": left + top + main, "settings": left + top + sets, "overlay": left + top + over, "menubg": left + top + back_hits()}


MROW = 46


def match_rows():
    return [226 + i * MROW for i in range(5)] + [498 + i * MROW for i in range(5)]


NEW_BUTTON = (X1 - 324, 24, 224, 36); NOW_BUTTON = (X1 - 164, 66, 164, 30); OV_BUTTON = (X0, 690, 364, 50); BG_BUTTON = (X1 - 364, 690, 364, 50)
BG_VIEW, BG_PICK, BG_DOTA = (X0, 104, 480, 270), (X0 + 500, 104, X1 - X0 - 500, 44), (X0 + 500, 158, X1 - X0 - 500, 44)


def dim_row(): return [(X1 - (4 - i) * 104, 398, 104, 34) for i in range(4)]


def recent_tiles():
    w = (X1 - X0 - 3 * 12) / 4
    return [(X0 + i * (w + 12), 478, w, w * 9 / 16) for i in range(4)]


def back_hits():
    return [("bgpick", *BG_PICK, 14, 0), ("set:bg:0", *BG_DOTA, 14, 0)] + [(f"set:bgdim:{i}", *t, 14, 3) for i, t in enumerate(dim_row())] + [(f"bgsel:{i}", *t, 10, 0) for i, t in enumerate(recent_tiles())]


def preset_tiles():
    w = (X1 - X0 - 10) / 2
    return [(X0 + i * (w + 10), 112, w, 36) for i in range(len(themes.PRESETS))]


def part_tiles():
    w = (X1 - X0 - 4 * 10) / 5
    return [(k, (X0 + (i % 5) * (w + 10), 184 + (i // 5) * 40, w, 32)) for i, k in enumerate(themes.PARTS)]


def home_tile():
    x, y, w, h = part_tiles()[-1][1]
    return (x + w + 10, y, w, h)


def overlay_rows():
    out, y = [], 270
    for k, (_, names) in themes.OVERLAY.items():
        w = 68 if len(names) > 5 else 112; out.append((k, y, [(X1 - (len(names) - i) * w, w) for i in range(len(names))])); y += 36
    return out


# ------------------------------------------------------------------ drawing
BAND, GAR_H = 34, 72                         # New Year mode: the garland lies over the panel's top edge, so the picture gets this much free room above it


def ball(r, col, q):
    """A glass bauble: shaded sphere, soft window highlight, rim light from below, gold cap."""
    R = r * q; n = int(2 * R) + 2; y, x = np.mgrid[0:n, 0:n]; u, v = (x - R) / R, (y - R) / R; d2 = u * u + v * v; z = np.sqrt(np.clip(1 - d2, 0, 1))
    light = np.clip(-.45 * u - .62 * v + .64 * z, 0, 1); base = np.array(col, float)
    c = base[None, None] * (.22 + .95 * light[..., None]); c += 235 * (np.clip(light, 0, 1)[..., None] ** 26) * .95
    rim = np.clip(d2 - .62, 0, 1) * np.clip(.5 * u + .8 * v, 0, 1); c += (base * .5 + 70)[None, None] * (rim * 1.5)[..., None]
    a = np.clip((1 - np.sqrt(d2)) * R, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(c, 0, 255), a]).astype("uint8"), "RGBA")

@functools.lru_cache(3)
def garland_base(ac):
    """(branch with baubles, first lights, second lights) at double size: a snow-dusted fir garland lying over the panel's top edge."""
    q = 3; size = (W * q, GAR_H * q); im = Image.new("RGBA", size, (0, 0, 0, 0)); d = ImageDraw.Draw(im); rnd = random.Random(11)
    n, x0, span = 4, 14, (W - 28) / 4
    y_at = lambda x: BAND - 7 + 15 * (lambda t: 4 * t * (1 - t))(((x - x0) / span) % 1 if x0 < x < W - x0 else 0)
    slope = lambda x: math.atan2(y_at(min(W - x0, x + 2)) - y_at(max(x0, x - 2)), 4)
    needles = []
    for layer, (cnt, lo, hi, spread) in enumerate(((2100, 11, 16, 1.15), (2300, 9, 14, .95), (1500, 6, 11, .7))):
        for _ in range(cnt):
            x = rnd.uniform(x0 - 4, W - x0 + 4); side = rnd.choice((-1, 1)); a = slope(x) + (0 if x < W / 2 else math.pi) + side * rnd.uniform(.35, spread)
            needles.append((layer, x + rnd.uniform(-1, 1), y_at(x) + rnd.uniform(-1.6, 1.6), a, rnd.uniform(lo, hi), rnd.random()))
    tone = (((10, 34, 26), (16, 50, 36)), ((22, 70, 48), (34, 92, 60)), ((52, 120, 78), (96, 160, 112)))
    for k, (layer, x, y, a, ln, t) in enumerate(needles):
        c0, c1 = tone[layer]; up = max(0, -math.sin(a)); m = min(1, t * .6 + up * .5); col = tuple(round(p + (r - p) * m) for p, r in zip(c0, c1))
        x2, y2 = x + ln * math.cos(a), y + ln * math.sin(a)
        d.line((x * q, y * q, x2 * q, y2 * q), fill=col + (255,), width=round((1.5 if layer < 2 else 1.1) * q))
        if up > .45 and t > .72 and layer:                       # frost on the needles that point up
            xm, ym = x + ln * .55 * math.cos(a), y + ln * .55 * math.sin(a); d.line((xm * q, ym * q, x2 * q, y2 * q), fill=(236, 244, 250, 235), width=round(1.3 * q))
    gold, pearl = (226, 178, 92), (222, 226, 234)
    marks = [(x0 + i * span, 8.5 if 0 < i < n else 7.5, ac) for i in range(n + 1)]
    marks += [(x0 + i * span + s * 15, 5.6, gold if s < 0 else pearl) for i in range(1, n) for s in (-1, 1)] + [(x0 + 16, 5.4, gold), (W - x0 - 16, 5.4, gold)]
    marks += [(x0 + (i + .5) * span, 6.2, gold) for i in range(n)] + [(x0 + (i + f) * span, 4.4, pearl if f < .5 else ac) for i in range(n) for f in (.27, .73)]
    shade = Image.new("RGBA", size, (0, 0, 0, 0)); sd = ImageDraw.Draw(shade); balls = []
    for x, r, col in marks:
        x = min(max(x, 12), W - 12); y = y_at(x) + 3 + r * .55; balls.append((x, y, r, col)); sd.ellipse([v * q for v in (x - r, y - r + 2.5, x + r, y + r + 2.5)], fill=(0, 0, 0, 130))
    im.alpha_composite(shade.filter(ImageFilter.GaussianBlur(2 * q))); d = ImageDraw.Draw(im)
    for x, y, r, col in sorted(balls, key=lambda b: b[2]):
        d.rounded_rectangle([v * q for v in (x - r * .26, y - r * 1.24, x + r * .26, y - r * .8)], q, fill=(214, 176, 104, 255)); b = ball(r, col, q); im.alpha_composite(b, (round((x - r) * q), round((y - r) * q)))
    alpha = im.getchannel("A"); drop = Image.new("RGBA", size, (0, 0, 0, 0)); drop.putalpha(ImageChops.offset(alpha, 0, 3 * q).filter(ImageFilter.GaussianBlur(3 * q)).point(lambda v: round(v * .45))); drop.alpha_composite(im)
    pts = []
    for i in range(64):
        x = x0 + 8 + (i + rnd.uniform(.2, .8)) * (W - 2 * x0 - 16) / 64; y = y_at(x) + rnd.uniform(-7, 8)
        if all((x - bx) ** 2 + (y - by) ** 2 > (br + 2.5) ** 2 for bx, by, br, _ in balls): pts.append((x, y))
    lights = []
    for k in (0, 1):
        g = Image.new("RGBA", size, (255, 190, 96, 0)); m = Image.new("L", size); md = ImageDraw.Draw(m); core = Image.new("RGBA", size, (0, 0, 0, 0)); cd = ImageDraw.Draw(core)
        for x, y in pts[k::2]:
            md.ellipse([v * q for v in (x - 4.4, y - 4.4, x + 4.4, y + 4.4)], fill=255); cd.ellipse([v * q for v in (x - 1.9, y - 1.9, x + 1.9, y + 1.9)], fill=(255, 214, 140, 255)); cd.ellipse([v * q for v in (x - 1.1, y - 1.1, x + 1.1, y + 1.1)], fill=(255, 250, 232, 255))
        wide = m.filter(ImageFilter.GaussianBlur(7 * q)).point(lambda v: min(255, round(v * 1.5))); near = m.filter(ImageFilter.GaussianBlur(2.2 * q)).point(lambda v: round(v * .75))
        g.putalpha(ImageChops.lighter(wide, near)); g.alpha_composite(core.filter(ImageFilter.GaussianBlur(.3 * q))); lights.append(g)
    return (drop, *lights)

@functools.lru_cache(6)
def garland_png(ac, zoom, lit):
    return png(garland_base(ac)[lit].resize((round(W * zoom / 100), round(GAR_H * zoom / 100)), Image.LANCZOS))


@functools.lru_cache(3)
def flake(kind):
    """0, 1: soft round flakes, 2: a six-pointed crystal."""
    im = Image.new("RGBA", (96, 96), (255, 255, 255, 0)); m = Image.new("L", (96, 96)); d = ImageDraw.Draw(m)
    if kind < 2:
        r = (22, 30)[kind]; d.ellipse((48 - r, 48 - r, 48 + r, 48 + r), fill=(255, 190)[kind]); m = m.filter(ImageFilter.GaussianBlur((5, 11)[kind]))
    else:
        for i in range(6):
            a = math.pi / 3 * i; at = lambda r, da=0: (48 + r * math.cos(a + da), 48 + r * math.sin(a + da))
            d.line([(48, 48), at(42)], fill=255, width=5)
            for r in (20, 31):
                for da in (.36, -.36):
                    d.line([at(r), at(r + 9, da)], fill=255, width=4)
    im.putalpha(m)
    return png(im.resize((32, 32), Image.LANCZOS))


@functools.lru_cache(16)
def gem(ac, size, lit=0):
    """lit 0: the stone; 1, 2: facets that catch the light (the mod fades them in turn); 3: the glow behind it. A brilliant seen from the side, lit from the upper left; every facet has its own gradient, the edges are thin highlights."""
    q = 8; N = 100 * q; mix = lambda a, b, t: tuple(round(x + (y - x) * t) for x, y in zip(a, b)); white, deep = (255, 255, 255), mix(ac, (6, 6, 26), .78)
    T = [(29, 17), (43, 17), (57, 17), (71, 17)]; G = [(6, 40), (24, 40), (50, 40), (76, 40), (94, 40)]; K = [(17, 28.5), (36, 27), (64, 27), (83, 28.5)]; C = (50, 92)
    f = [((T[0], T[3], (64, 27), (50, 31), (36, 27)), .72, .34), ((T[0], K[1], K[0]), .15, .55), ((T[3], K[2], K[3]), .05, -.25), ((K[0], T[0], G[0]), .62, .3), ((K[3], T[3], G[4]), -.12, -.35),
         ((K[0], G[0], G[1]), .3, .05), ((K[0], K[1], G[1]), -.1, .3), ((K[1], G[1], G[2]), .5, .12), ((K[1], (50, 31), G[2]), .05, .35), ((K[2], (50, 31), G[2]), .55, .2), ((K[2], G[2], G[3]), -.05, -.3), ((K[2], K[3], G[3]), .32, .05), ((K[3], G[3], G[4]), -.35, -.1),
         ((G[0], G[1], (33, 62), C), .22, -.45), ((G[1], G[2], (33, 62)), .62, .1), ((G[2], (33, 62), C), -.3, .22), ((G[2], (67, 62), C), .42, -.2), ((G[2], G[3], (67, 62)), -.05, -.42), ((G[3], G[4], (67, 62)), .12, -.3), ((G[4], (67, 62), C), -.5, -.72)]
    im = Image.new("RGBA", (N, N), (*ac, 0))
    if lit == 3:
        m = Image.new("L", (N, N)); ImageDraw.Draw(m).ellipse([v * q for v in (24, 24, 76, 76)], fill=170); im.putalpha(m.filter(ImageFilter.GaussianBlur(11 * q))); return im.resize((size, size), Image.LANCZOS)
    if lit:
        m = Image.new("L", (N, N)); md = ImageDraw.Draw(m)
        for i in ((1, 5, 8, 15), (3, 9, 11, 17))[lit - 1]: md.polygon([(x * q, y * q) for x, y in f[i][0]], fill=125)
        w = Image.new("RGBA", (N, N), (255, 255, 255, 0)); w.putalpha(m.filter(ImageFilter.GaussianBlur(q))); return w.resize((size, size), Image.LANCZOS)
    tone = lambda t: mix(ac, white if t > 0 else deep, abs(t))
    for pts, a, b in f:
        m = Image.new("L", (N, N)); ImageDraw.Draw(m).polygon([(x * q, y * q) for x, y in pts], fill=255)
        x0, y0, x1, y1 = m.getbbox(); yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]; t = ((xx / max(1, x1 - x0) + yy / max(1, y1 - y0)) / 2)[..., None]
        g = Image.fromarray((np.array(tone(a)) * (1 - t) + np.array(tone(b)) * t).astype("uint8"), "RGB"); im.paste(g, (x0, y0), m.crop((x0, y0, x1, y1)))
    e = Image.new("RGBA", (N, N), (*mix(ac, white, .8), 0)); ed = ImageDraw.Draw(e)
    for pts, *_ in f: ed.line([(x * q, y * q) for x, y in (*pts, pts[0])], fill=(*mix(ac, white, .82), 105), width=round(.7 * q), joint="curve")
    ed.line([(x * q, y * q) for x, y in (G[0], T[0], T[3], G[4], C, G[0])], fill=(*mix(ac, white, .7), 190), width=round(1.1 * q), joint="curve"); im.alpha_composite(e)
    return im.resize((size, size), Image.LANCZOS)


def canvas(s, w, h, k):
    """An empty transparent canvas of its own size, k = pixels per unit."""
    c = Canvas(s, 1, 1); c.k = k; c.im = Image.new("RGBA", (math.ceil(w * k), math.ceil(h * k)), (0, 0, 0, 0)); c.d = ImageDraw.Draw(c.im); c.cr = 1
    return c


def switch(c, s, x, y, tab):
    """Statistics / Skins, at the same place and of the same look on both pages. tab: Skins is lit."""
    w, w1 = SECTIONS[0][2], SECTIONS[1][2]; x1 = x + 3 + w; c.box(x, y, w + w1 + 6, 36, 18, "s1"); c.box(*((x1, y + 3, w1) if tab else (x + 3, y + 3, w)), 30, 15, "on")
    c.text(x + 3 + w / 2, y + 18, tr(s, "Статистика"), 15, 600, "mu" if tab else "onfg", "mm"); c.text(x1 + w1 / 2, y + 18, tr(s, "Скины"), 15, 600, "onfg" if tab else "mu", "mm")


def tabs(s, k=1.0):
    """The switch for the skins section. The game rounds every letter to whole pixels, so live text never comes out like the drawn one."""
    c = canvas(s, 194, 36, k); c.cr = themes.CORNERS[s["corners"]]; c.im.paste(c.col("s1")[:3] + (0,), (0, 0) + c.im.size)      # not black under the soft edge
    switch(c, s, 0, 0, True); return c.im


def pill(s, wr, n, form, right, k=1.0):
    """What the Gem button opens to: name, games, win rate, last ten games. Drawn here so that font and colours are the panel's own."""
    ok = wr is not None; w = 224 if ok else 124; c = canvas(s, w, 50, k); a, b = (22, 6) if right else (8, 22)      # more air at the rounded end
    c.text(a, 17, "Gem", 17, 700); c.text(a, 35, games(n, s) if ok else "статистика" if not s["lang"] else "statistics", 13, 400, "mu")
    if ok:
        c.text(w - b, 17, f"{wr}%", 20, 700, "tx", "rm")
        for i, up in enumerate(form[:10][::-1]): c.box(w - b - 9 * len(form[:10]) + 2 + i * 9, 32, 7, 7, 2, "winb" if up else "lossb")
    return c.im


WHO_W, WHO_H = 116, 52


def who(s, d, k=1.0, slim=False):
    """The card under a player's place on the pick screen, see view.who(). slim: one line, for the screen after the picks, where there is less room.
    It lies on Dota's own dark bar, so it is dark in every theme; a closed profile takes one line only."""
    if themes.lum(themes.palette(s)["bg"]) > .18: s = {**s, "theme": 0, "accent": 0}
    low = slim or d["state"] == "hidden"; h = 28 if low else WHO_H; c = canvas(s, WHO_W, 28 if slim else WHO_H, k); c.cr = themes.CORNERS[s["corners"]]; bg = c.p["bg"] + (226,); x = 8
    if d.get("party") is None: c.box(0, 0, WHO_W, h, 9, bg)
    else: col = c.p[f"p{d['party'] % 2}"]; c.frame(0, 0, WHO_W, h, 9, col if d["sure"] else themes.mix(c.p["bg"], col, .7), bg, 2)      # one colour side by side = one party
    if d["rank"] and not (slim and d["hero"]): c.medal(d["rank"], 6, 2, 24); x = 34
    if d["state"] == "hidden": c.text((x + WHO_W - 8) / 2, 14, tr(s, "скрыт"), 13, 500, "mu", "mm"); return c.im
    if d["state"]:                                                          # still loading: the shape of what is coming
        c.box(x, 9, 38, 11, 5, "s2"); c.box(WHO_W - 30, 10, 22, 9, 4, "s1")
        for i in range(0 if slim else 3): c.box(6 + i * 35, 29, 34, 18, 4, "s2")
        return c.im
    c.text(x, 14, "—" if d["wr"] is None else f"{d['wr']}%", 17, 700, c.wr(d["wr"]))
    if slim and d["hero"]: c.text(WHO_W - 8, 14, f"{d['on'][1]}%·{d['on'][0]}" if d["on"][0] else tr(s, "впервые"), 12, 600, c.wr(d["on"][1]) if d["on"][0] else "loss" if s["colors"] else "tx", "rm"); return c.im
    c.text(WHO_W - 8, 14, games(d["games"], s) if d["games"] < 100 and x < 33 and not s["lang"] else d["games"], 12, 500, "mu", "rm")
    if slim: return c.im
    if d["hero"]:
        n, wr = d["on"]; c.text(8, 38, tr(s, "Герой" if n else "Герой впервые"), 12, 500, "mu" if n else "loss" if s["colors"] else "tx")
        if n: c.text(WHO_W - 8, 38, f"{wr}% · {n}", 13, 600, c.wr(wr), "rm")
    else:
        for i, f in enumerate(d["top"]): c.hero(f, 6 + i * 35, 29, 34, 18, 4)
    return c.im


BAR_SIZE = (.8, .9, 1.0, 1.2, 1.45)


def bar(s, v, k=1.0):
    """The overlay as one picture in the theme's own font and colours. v: fps, ping, cpu, cput, gpu, gput, ram, vram; None = unknown, not shown."""
    bare = s["ovfill"] == 3; k *= BAR_SIZE[s["ovsize"]]; p = themes.palette(s)
    if bare and sum(p["bg"]) > 380: p = {**themes.palette({**s, "theme": 0})}                    # with no background the game is behind it: light text for every theme
    heat = lambda x, warm, hot, low=False: 2 if (x < hot if low else x >= hot) else 1 if (x < warm if low else x >= warm) else 0
    tone = lambda h: p["loss"] if h == 2 else p["warn"] if h and s["ovtone"] != 1 else p["ac"] if s["ovtone"] == 1 else p["win"] if s["ovtone"] == 2 else p["tx"]
    cells = []
    def add(key, cap, *vals):
        if s[key] and vals[0][0] is not None: cells.append((cap if s["ovcaps"] else "", [x for x in vals if x[0] is not None]))
    fps = v.get("fps"); ping = v.get("ping") or None; T = s["ovtemp"]
    add("ovfps", "FPS", (fps, "", tone(heat(fps or 0, 58, 40, True))))
    add("ovping", "PING" if s["lang"] else "ПИНГ", (ping, "", tone(heat(ping or 0, 70, 120))))
    for key, cap, a, b, hot in (("ovcpu", "CPU", "cpu", "cput", 95), ("ovgpu", "GPU", "gpu", "gput", 85)):
        add(key, cap, (v.get(a), "%", tone(heat(v.get(a) or 0, 97, 101))), (v.get(b) if T else None, "°", tone(heat(v.get(b) or 0, hot - 12, hot))))
    add("ovram", "RAM", (v.get("ram"), "%", tone(heat(v.get("ram") or 0, 85, 95)))); add("ovvram", "VRAM", (v.get("vram"), "%", tone(heat(v.get("vram") or 0, 88, 95))))
    if s["ovtime"]: cells.append(("", [(time.strftime("%H:%M"), "", p["tx"])]))
    face = s["font"]; width = lambda t, size, wt: text_mask(str(t), round(size * k), wt, face)[1] / k; dig = max(width(d, 15, 600) for d in "0123456789")      # every digit takes the same room: nothing trembles
    num = lambda t: sum(dig if ch.isdigit() else width(ch, 15, 600) for ch in str(t)); H_ = 34; pad = 11 if s["ovlines"] else 8
    size = lambda cap, vals: (width(cap, 11, 600) + 6 if cap else 0) + sum(num(t) + (width(u, 11, 600) + 1 if u else 0) for t, u, _ in vals) + 7 * (len(vals) - 1)
    name = 20 + 6 + width("Gem", 15, 700) if s["ovname"] else 0; ws = ([name] if name else []) + [size(*x) for x in cells]; edge = 14 if s["ovround"] == 2 and not bare else 12
    total = max(20, 2 * edge + sum(ws) + 2 * pad * max(0, len(ws) - 1)); c = canvas(s, total, H_, k); c.p = p; R = (2, 9, 17)[s["ovround"]]
    if not bare:
        W_, HH = c.im.size; m = mask(W_, HH, round(R * k)); a = (255, 232, 165)[s["ovfill"]]; top = themes.mix(p["bg"], p["s2"], .55)
        t = np.linspace(0, 1, HH)[:, None, None]; g = np.broadcast_to(np.array(top) * (1 - t) + np.array(p["bg"]) * t, (HH, W_, 3)).astype("uint8")
        if s["ovedge"]: c.im.paste(Image.new("RGBA", c.im.size, (p["ln"] if s["ovedge"] == 1 else p["ac"]) + (255,)), (0, 0), m)
        b = max(1, round(k)) if s["ovedge"] else 0; m2 = mask(W_ - 2 * b, HH - 2 * b, max(0, round(R * k) - b)); body = Image.fromarray(g, "RGB").convert("RGBA"); body.putalpha(a); c.im.paste(body.crop((b, b, W_ - b, HH - b)), (b, b), m2)
    x = edge; mid = H_ / 2
    def rule():
        nonlocal x
        x += pad
        if s["ovlines"]: c.box(x - .5, 9, 1, 16, 0, p["ln"] if not bare else (255, 255, 255, 90))
        x += pad
    if name:
        g = gem(p["ac"], round(20 * k)); c.im.alpha_composite(g, (round(x * k), round((mid - 10) * k))); c.text(x + 26, mid, "Gem", 15, 700, p["ac"]); x += name
    for i, (cap, vals) in enumerate(cells):
        if i or name: rule()
        if cap: c.text(x, mid, cap, 11, 600, p["mu"] if not bare else (214, 214, 220)); x += width(cap, 11, 600) + 6
        for j, (t, u, col) in enumerate(vals):
            x += 7 if j else 0
            for ch in str(t):
                w = dig if ch.isdigit() else width(ch, 15, 600); c.text(x + w / 2, mid, ch, 15, 600, col, "mm"); x += w
            if u: c.text(x + 1, mid, u, 11, 600, p["mu"] if u == "%" and not bare else col); x += width(u, 11, 600) + 1
    if bare:
        sh = Image.new("RGBA", c.im.size, (0, 0, 0, 0)); sh.putalpha(c.im.getchannel("A").filter(ImageFilter.GaussianBlur(1.6 * k)).point(lambda z: min(255, round(z * 1.7)))); sh.alpha_composite(c.im); return sh
    return c.im


def draw(view, s):
    c = Canvas(s, top=BAND if s["newyear"] else 0)
    c.box(LW, 0, 1, H, 0, "ln")
    e = 6 * max(1, .2 + .8 * c.cr)                                 # round corners cut the first line off
    for i in range(3): c.line(((W - e - 5 * i - 4, H - e), (W - e, H - e - 5 * i - 4)), "mu", 1.4)      # the corner to drag
    pos = dict(list_rows())
    y0 = {"me": pos["me"] - 16, "f0": pos["f0"] - 16, "a0": pos["a0"] - 16, "e0": pos["e0"] - 16}
    x, y, _ = SECTIONS[0]; switch(c, s, x - 3, y - 3, view["settings"] and view.get("tab"))
    for first, title in view["titles"].items():
        c.text(24, y0[first], title, 13, 600, "mu")
    wx = LW - 80
    if s["party"]:
        spans = {}
        for key, y in pos.items():
            r = view["rows"].get(key)
            if r and r["party"] is not None:
                spans.setdefault(r["party"], []).append(y)
        for g, ys in spans.items():                              # a party shares one tinted card with a coloured edge
            c.party(12, ys[0] + 1.5, LW - 24, ys[-1] - ys[0] + ROW - 3, g, all(r["sure"] for r in view["rows"].values() if r["party"] == g))      # 0, 1 = allies, 2, 3 = enemies
    for key, y in pos.items():
        r = view["rows"].get(key)
        if not r:
            continue
        if key == view["sel"]:
            inside = r["party"] is not None and s["party"]
            c.box(20 if inside else 12, y + 3 if inside else y, LW - 36 if inside else LW - 24, ROW - 6 if inside else ROW, 8 if inside else 10, "s2")
        x, m = 26, wx - 64
        if r["hero"]:
            c.hero(r["hero"], x, y + 8, 42, 24, 5); x += 52
        elif r["hero"] == 0 and any(q["hero"] for q in view["rows"].values()): c.box(x, y + 8, 42, 24, 5, "s2"); x += 52      # not picked yet: the names stay in line. Before the first pick there is nothing to line up with
        if r["pos"]:
            c.role(r["pos"], x - 3, y + 11, 18); x += 22
        if s["medals"]:
            c.medal(r["rank"], m, y + 6, 28)
        c.text(x, y + 20, r["name"], 15, 500, "mu" if r["hidden"] else "tx", maxw=(m if s["medals"] else wx - 28) - 6 - x)
        if r["hidden"]:
            c.text((wx + LW - 36) / 2, y + 20, r["hidden"], 13, 400, "mu", "mm")
        else:
            c.text(wx, y + 20, "—" if r["wr"] is None else f"{r['wr']}%", 15, 600, c.wr(r["wr"]), "mm")
            c.text(LW - 36, y + 20, r["games"], 13, 400, "mu", "mm")
    c.box(X1 - 36, 24, 36, 36, 18, "s1"); c.line(((X1 - 23, 37), (X1 - 13, 47)), "tx"); c.line(((X1 - 23, 47), (X1 - 13, 37)), "tx")
    c.box(X1 - 84, 24, 36, 36, 18, "on" if view["settings"] else "s1")
    for i, dx in enumerate((4, -4, 2)):                       # sliders icon
        y, col = 36 + i * 6, "onfg" if view["settings"] else "tx"
        c.line(((X1 - 75, y), (X1 - 57, y)), col, 2); c.box(X1 - 66 + dx - 3, y - 3, 6, 6, 99, col)
    if (view.get("update") or {}).get("state") == "new" and not view["settings"]: c.box(X1 - 58, 24, 10, 10, 99, "ac")      # a new version waits in the settings
    backdrop(c, view["bg"], s) if view["settings"] == "menubg" else overlay(c, s, view.get("bind")) if view["settings"] == "overlay" else settings(c, s, view.get("update") or {}, view.get("bind")) if view["settings"] else (live if view["match"].get("live") else match)(c, view, s) if view.get("match") else card(c, view, s)
    return c.im


def plus(c, x, y, col):
    c.line(((x - 5, y), (x + 5, y)), col, 2); c.line(((x, y - 5), (x, y + 5)), col, 2)


def trial(s, k=1.0):
    """What an own colour would make of the panel, before it is taken: a small page of it."""
    w, h = 220, 186; c = canvas(s, w, h, k); c.cr = themes.CORNERS[s["corners"]]
    c.box(0, 0, w, h, 10, "ln"); c.box(1, 1, w - 2, h - 2, 10, "bg", 1)
    c.text(14, 22, "Gem", 17, 700); c.text(w - 14, 22, "54%", 17, 700, "win", "rm"); c.text(14, 44, games(128, s), 13, 400, "mu")
    for i, up in enumerate((1, 1, 0, 1, 0, 0, 1, 1, 1, 0)): c.box(14 + i * 19.5, 60, 16, 14, 4, "winb" if up else "lossb")
    c.box(14, 86, w - 28, 34, 8, "s1"); c.box(18, 90, 26, 26, 8, "ac", 4); c.text(54, 103, tr(s, "Герои"), 13, 600); c.text(w - 26, 103, "12", 13, 400, "mu", "rm")
    c.box(14, 124, w - 28, 22, 8, "s2"); c.text(24, 135, tr(s, "Выбрано"), 12, 500); c.text(w - 26, 135, "47%", 12, 600, "loss", "rm")
    c.box(14, 152, 92, 24, 12, "on"); c.text(60, 164, tr(s, "Кнопка"), 12, 600, "onfg", "mm"); c.box(114, 152, 92, 24, 12, "ac"); c.text(160, 164, tr(s, "Акцент"), 12, 600, "bg", "mm")
    return c.im


def update(c, u, s):
    """The version, and the button that brings the next one. u: root/update.json of app/gem.py, empty when this runs from its sources."""
    x, y, w, h = NEW_BUTTON; st = u.get("state"); on = st == "new" or st == "fail"; ver = u.get("new") or u.get("have", "")
    t = {"new": f'{tr(s, "Обновить до")} {ver}', "load": f'{tr(s, "Скачиваю")} {u.get("pc", 0)}%', "ready": tr(s, "Встанет, когда закроешь Доту"), "fail": tr(s, "Не вышло. Ещё раз"), "look": tr(s, "Проверяю…")}.get(st) or (f'{tr(s, "Версия")} {ver}' if ver else tr(s, "Из исходников"))
    c.box(x, y, w, h, 18, "on" if on else "s1")
    if st == "load" and u.get("pc", 0) > 9: c.box(x, y, w * u["pc"] / 100, h, 18, "s2")
    c.text(x + w / 2, y + h / 2, t, 13, 600, "onfg" if on else "tx", "mm", maxw=w - 20)


def settings(c, s, u, wait=""):
    c.text(X0, 44, tr(s, "Настройки"), 28, 700, maxw=NEW_BUTTON[0] - X0 - 12); update(c, u, s); c.text(X0, 86, tr(s, "Тема"), 13, 600, "mu")
    for i, ((x, y, w, h), name) in enumerate(zip(theme_tiles(), themes.NAMES)):
        t = themes.palette({**s, "theme": i, "accent": 0})
        if i == s["theme"]:
            c.box(x - 4, y - 4, w + 8, h + 8, 10, "ac", -4); c.box(x - 2, y - 2, w + 4, h + 4, 10, "bg", -2)
        c.box(x, y, w, h, 10, t["ln"]); c.box(x + 1, y + 1, w - 2, h - 2, 10, t["bg"], 1)
        c.text(x + 12, y + 17, tr(s, name), 13, 600, t["tx"])
        for j, k in enumerate(("ac", "winb", "lossb", "s2")):
            c.box(x + 12 + j * 18, y + 31, 12, 12, 99, t[k])
        if i == themes.OWN: plus(c, x + w - 20, y + h / 2, t["mu"])
    for title, x, y, h, keys in cards():
        c.text(x + 4, y - 13, tr(s, title), 13, 600, "mu"); c.box(x, y, CW, h, 16, "s1"); r = (h - 12) // len(keys)
        for n, k in enumerate(keys):
            m = y + 6 + n * r + r / 2; note = themes.NOTES.get(k)
            if n: c.line(((x + 14, m - r / 2), (x + CW - 14, m - r / 2)), "s2", 1)
            c.text(x + 14, m - (9 if note else 0), tr(s, themes.OPTIONS[k][0] if k != "key" else "Клавиша"), 15, 500, maxw=label_room(k))
            if k == "key": cap(c, s, k, wait == k)
            if note: c.text(x + 14, m + 11, tr(s, note), 12, 400, "mu", maxw=CW - 84)
            if themes.switch(k):
                on = s[k]; X = x + CW - 14 - 42; c.box(X, m - 12, 42, 24, 99, "win" if on else "s2"); c.box(X + (21 if on else 3), m - 9, 18, 18, 99, "bg" if on else "mu")
    c.text(X0, 247, tr(s, "Акцент"), 13, 600, "mu")
    for key, y, segs in option_rows():
        if key == "accent":
            for i, (x, w) in enumerate(segs):
                base = themes.palette({**s, "accent": i})["ac"]
                if i == s["accent"]:
                    c.box(x + 6, y + 1, 32, 32, 99, "tx"); c.box(x + 8, y + 3, 28, 28, 99, "bg")
                c.box(x + 11, y + 6, 22, 22, 99, base)
                if i == 0:
                    c.text(x + 22, y + 17, "T", 12, 700, "bg", "mm")
                if i == themes.OWN_AC: plus(c, x + 22, y + 17, "bg")
            continue
        c.box(segs[0][0], y + 1, sum(w for _, w in segs), 32, 16, "bg")
        for i, ((x, w), t) in enumerate(zip(segs, themes.OPTIONS[key][1])):
            on = (themes.ZOOMS[i] if key == "zoom" else i) == s[key]
            if on: c.box(x + 3, y + 4, w - 6, 26, 13, "on")
            c.text(x + w / 2, y + 17, t if key in ("lang", "zoom", "font") else tr(s, t), 13, 600 if on else 500, "onfg" if on else "tx", "mm", maxw=w - 4)
    for (x, y, w, h), t, note in ((OV_BUTTON, "Оверлей", "FPS, пинг и нагрузка поверх игры"), (BG_BUTTON, "Фон меню", "Своя картинка в меню Доты")):
        c.box(x, y, w, h, 16, "s1"); c.text(x + 14, y + 16, tr(s, t), 15, 600); c.text(x + 14, y + 35, tr(s, note), 12, 400, "mu", maxw=w - 60)
        X = x + w - 20; c.line(((X - 5, y + h / 2 - 5), (X, y + h / 2), (X - 5, y + h / 2 + 5)), "mu", 2)


def backdrop(c, b, s):
    """b: the Backdrop, which knows the pictures and what it is doing now."""
    c.text(X0, 44, tr(s, "Фон меню"), 28, 700); c.text(X0, 74, tr(s, "Фото или видео за главным меню Dota. В матче фон выключен."), 14, 400, "mu", maxw=X1 - X0)
    now = s["bg"] if b.file(s["bg"]) else 0; shade = lambda x, y, w, h, r, a: c.paste(Image.merge("RGBA", [Image.new("L", (c.q(w), c.q(h)))] * 3 + [mask(c.q(w), c.q(h), round(r * c.cr * c.k)).point(lambda v: v * a // 255)]), x, y)

    def wrap(t, size, weight, w):
        out = [""]
        for word in t.split():
            if out[-1] and text_mask(out[-1] + " " + word, c.q(size), weight, s["font"])[1] > w * c.k: out.append("")
            out[-1] = (out[-1] + " " + word).strip()
        return out

    def pic(n, x, y, w, h, r):
        im = b.small(n)
        if not im: return c.box(x, y, w, h, r, "s1")
        im = im.resize((c.q(w), c.q(h)), Image.LANCZOS); m = Image.new("L", (im.width * 2, im.height * 2)); ImageDraw.Draw(m).rounded_rectangle((0, 0, m.width - 1, m.height - 1), 2 * r * c.k * c.cr, 255); im.putalpha(m.resize(im.size, Image.LANCZOS)); c.paste(im, x, y)
    x, y, w, h = BG_VIEW; pic(now, x, y, w, h, 14)
    if now and s["bgdim"]: shade(x, y, w, h, 14, round(255 * DIM[s["bgdim"]] / 100))
    if not now: c.text(x + w / 2, y + h / 2, tr(s, "Сейчас фон самой Dota"), 15, 500, "mu", "mm")
    for (x, y, w, h), t, on in ((BG_PICK, "Выбрать файл", True), (BG_DOTA, "Как в Dota", False)): c.box(x, y, w, h, 14, "on" if on else "s1"); c.text(x + w / 2, y + h / 2, tr(s, t), 15, 600, "onfg" if on else "tx" if now else "mu", "mm", maxw=w - 16)
    x, y, w, _ = BG_DOTA; c.text(x, y + 68, tr(s, "Размер фото"), 13, 600, "mu"); c.text(x, y + 91, f"{b.screen[0]}×{b.screen[1]} {tr(s, 'или больше')}", 15, 600, maxw=w); y += 124; bad = b.poor(now)
    said = {"pick": ("Выбери файл в открывшемся окне", "Окна не видно? Сверни Dota или нажми кнопку ещё раз"), "work": ("Готовлю фон…",), "bad file": ("Этот файл не открылся, попробуй другой",), "no ffmpeg": ("Для видео нужна программа ffmpeg",), "no window": ("Окно выбора файла не открылось",)}.get(b.state, (f"{tr(s, 'Твоё фото')}: {bad[0]}×{bad[1]}", "Маленькое для экрана, поэтому мыльное") if bad else ())
    for i, t in enumerate(said):
        for line in wrap(tr(s, t), 14, 600 if not i else 400, w): c.text(x, y, line, 14, 600 if not i else 400, "tx" if not i else "mu"); y += 20
        y += 4
    if b.state == "work" and b.done: c.box(x, y + 6, w, 8, 4, "s2"); c.box(x, y + 6, max(8, w * b.done / 100), 8, 4, "ac"); c.text(x, y + 32, f"{b.done}%", 14, 600, "mu")
    row = dim_row(); y = row[0][1]; c.text(X0, y + 17, tr(s, "Затемнение"), 15, 500); c.box(row[0][0], y, 416, 34, 17, "s1")
    for i, (x, y, w, h) in enumerate(row):
        on = i == s["bgdim"]
        if on: c.box(x + 3, y + 3, w - 6, 28, 14, "on")
        c.text(x + w / 2, y + 17, f"{DIM[i]}%" if i else tr(s, "нет"), 13, 600 if on else 500, "onfg" if on else "tx", "mm")
    c.text(X0, 458, tr(s, "Недавние"), 13, 600, "mu")
    for t, n in zip(recent_tiles(), b.shown() + [0] * 4):
        x, y, w, h = t
        if n and n == now: c.box(x - 4, y - 4, w + 8, h + 8, 12, "ac"); c.box(x - 2, y - 2, w + 4, h + 4, 11, "bg")
        pic(n, x, y, w, h, 10)
        if n and b.file(n)[1]: shade(x + 8, y + h - 28, 58, 20, 10, 170); c.text(x + 37, y + h - 18, tr(s, "видео"), 12, 600, (255, 255, 255), "mm", maxw=50)
    y = recent_tiles()[0]; c.text(X0, y[1] + y[3] + 28, tr(s, "Видео: первые 60 секунд по кругу, без звука. Лишнее по краям обрезается под 16:9."), 13, 400, "mu", maxw=X1 - X0)


def overlay(c, s, wait=""):
    c.text(X0, 44, tr(s, "Оверлей"), 28, 700); c.text(X0, 72, tr(s, "Тащи его левой кнопкой, правая вернёт на место."), 14, 400, "mu")
    chip = lambda x, y, w, h, t, on: (c.box(x, y, w, h, h / 2, "on" if on else "s1"), c.text(x + w / 2, y + h / 2, tr(s, t), 14, 600 if on else 500, "onfg" if on else "tx", "mm", maxw=w - 16))
    c.text(X0, 100, tr(s, "Готовые виды"), 13, 600, "mu")
    for t, (name, look) in zip(preset_tiles(), themes.PRESETS.items()): chip(*t, name, all(s[k] == v for k, v in look.items()))
    c.text(X0, 172, tr(s, "Что показывать"), 13, 600, "mu")
    for k, t in part_tiles(): chip(*t, themes.PARTS[k], s[k])
    x, y, w, h = home_tile(); c.text(x + w / 2, y + h / 2, tr(s, "Вернуть на место"), 14, 600, "ac", "mm", maxw=w - 4)
    for key, y, segs in overlay_rows():
        c.text(X0, y + 15, tr(s, themes.OVERLAY[key][0]), 15, 500); c.box(segs[0][0], y, sum(w for _, w in segs), 30, 15, "s1")
        for i, ((x, w), t) in enumerate(zip(segs, themes.OVERLAY[key][1])):
            on = i == s[key]
            if on: c.box(x + 3, y + 3, w - 6, 24, 12, "on")
            c.text(x + w / 2, y + 15, t if key == "ovsize" else tr(s, t), 13, 600 if on else 500, "onfg" if on else "tx", "mm", maxw=w - 10)
    x, y, w, h = binds()["clear"]; c.text(X0, y + 16, tr(s, "Спрятать и вернуть"), 15, 500); cap(c, s, "ovkey", wait == "ovkey")
    if s["ovkey"]: X, Y = x + w / 2, y + h / 2; c.line(((X - 5, Y - 5), (X + 5, Y + 5)), "mu", 2); c.line(((X - 5, Y + 5), (X + 5, Y - 5)), "mu", 2)


def card(c, v, s):
    k = v["card"]
    x = X0 + (72 if k["rank"] else 0)
    c.medal(k["rank"], X0 - 4, 26, 64)
    c.box(*SEARCH, 18, "s1")                                    # the mod puts a text field here
    if v["back"]: back(c, SEARCH[0] - 48)
    c.text(x, 46, k["name"], 26, 700, maxw=SEARCH[0] - (64 if v["back"] else 16) - x)
    c.text(x, 76, " · ".join(t for t in (rank(k["rank"], s), k["note"]) if t), 15, 400, "mu", maxw=X1 - x - now(c, v, s))
    if k["hidden"]:
        c.text((X0 + X1) / 2, 380, k["hidden"], 24, 600, "tx", "mm"); c.text((X0 + X1) / 2, 414, k["shared"], 15, 400, "mu", "mm")
        return
    for (x, y, w, h), (days, d) in zip(tiles(), k["windows"]):
        on = days == v["days"]; fg, mu = ("onfg", "onmu") if on else ("tx", "mu")
        c.box(x, y, w, h, 14, "on" if on else "s1")
        c.text(x + 18, 126, tr(s, f"{days} дней"), 14, 500, mu)
        c.text(x + 18, 168, "—" if d["wr"] is None else f"{d['wr']}%", 40, 700, fg)
        c.text(x + w - 18, 160, games(d["games"], s), 14, 500, fg, "rm")
        c.text(x + w - 18, 182, f"{d['wins']}–{d['games'] - d['wins']}", 14, 400, mu, "rm")
    d = dict(k["windows"])[v["days"]]
    c.text(X0, 236, tr(s, "Последние 20 игр"), 13, 600, "mu")
    for i, (x, w) in enumerate(bars()):
        if i < len(d["form"]):
            up = d["form"][i]; c.box(x, FORM_Y if up else FORM_Y + 16, w, 16, 4, "winb" if up else "lossb")
        else:
            c.box(x, FORM_Y + 14, w, 4, 2, "s2")
    rx = X0 + 476
    c.text(X0, 322, tr(s, "Герои"), 13, 600, "mu")
    cols = (254, 332, 412)                                       # centres of the three number columns
    for t, off in zip((tr(s, "игры"), tr(s, "винрейт"), "KDA"), cols):
        c.text(X0 + off, 322, t, 13, 400, "mu", "mm")
    hs = sorted((h for h in d["heroes"] if h[1] >= 3), key=lambda h: (-h[2], -h[1])) if s["sort"] else d["heroes"]
    for i, (h, g, wr, kda) in enumerate(hs[:8]):
        y = 340 + i * 54
        c.hero(h, X0, y + 4, 74, 42, 8)
        c.text(X0 + 88, y + 25, HEROES.get(h, {}).get("localized_name", "?"), 15, 500, maxw=142)
        c.text(X0 + cols[0], y + 25, g, 15, 500, "tx", "mm"); c.text(X0 + cols[1], y + 25, f"{wr}%", 15, 600, c.wr(wr), "mm")
        c.text(X0 + cols[2], y + 25, dec(kda, s), 15, 400, "tx", "mm")
    if not hs:
        c.text(X0, 365, tr(s, "За этот срок игр мало" if d["heroes"] else "За этот срок игр нет"), 15, 400, "mu")
    c.text(rx, 322, tr(s, "Роли, оценка"), 13, 600, "mu")
    for i, (nm, sh) in enumerate(zip(ROLES, k["roles"])):
        y = 352 + i * 44
        c.role(i + 1, rx - 2, y - 3, 18); c.text(rx + 24, y + 6, tr(s, nm), 15, 500); c.text(X1, y + 6, f"{round(sh * 100)}%", 15, 500, "tx", "rm")
        c.box(rx, y + 20, X1 - rx, 4, 2, "s2")
        if sh > .02:
            c.box(rx, y + 20, (X1 - rx) * sh, 4, 2, "ac")
    f = lambda t: tr(s, "нет игр") if not t[0] else f"{t[1]}% · {t[0]}"
    for i, (nm, val) in enumerate((("KDA", dec(d["kda"], s)), ("GPM", d["gpm"] or "—"), ("XPM", d["xpm"] or "—"), (tr(s, "Соло"), f(d["solo"])), (tr(s, "В пати"), f(d["party"])))):
        y = 601 + i * 38
        c.text(rx, y, nm, 15, 400, "mu"); c.text(X1, y, val, 15, 600, "tx", "rm")


def now(c, v, s):
    """The way back to the match that is on, from any player and any older match. How much room it takes from the line beside it."""
    if not v.get("live"): return 0
    x, y, w, h = NOW_BUTTON; c.box(x, y, w, h, 15, "on"); c.text(x + w / 2, y + h / 2, tr(s, "К текущей игре"), 13, 600, "onfg", "mm", maxw=w - 20); return w + 12


def back(c, x):
    c.box(x, 24, 36, 36, 18, "s1"); c.line(((x + 21, 35), (x + 14, 42), (x + 21, 49)), "tx")


def live(c, v, s):
    """The match that is on now: my party first, then the others; a row opens that player."""
    m = v["match"]; c.box(*SEARCH, 18, "s1"); x = X0
    if v["back"]: back(c, X0); x += 52
    c.text(x, 42, tr(s, "Текущая игра"), 26, 700, maxw=SEARCH[0] - 16 - x)
    c.text(x, 74, tr(s, "Твоя пати") + ": " + ", ".join(m["party"]) if m["party"] else tr(s, "Винрейт за выбранный период, герои за 180 дней") if m["seen"] else tr(s, "Dota ещё не показала игроков, страница обновится сама"), 14, 500 if m["party"] else 400, "mu", maxw=X1 - x)
    a, b = m["teams"]; mid = (X0 + X1) / 2; c.box(X0, 104, X1 - X0, 78, 14, "s1")
    for tm, at, al in ((a, X0 + 18, "lm"), (b, X1 - 18, "rm")):
        c.text(at, 126, tm["name"], 16, 600, "tx", al); c.text(at, 148, " · ".join(x for x in (rank(tm["rank"], s), f"{tr(s, 'открыты')}: {tm['known']}/5") if x), 13, 500, "mu", al)
    c.text(mid, 118, tr(s, "Средний винрейт"), 12, 400, "mu", "mm")
    for tm, at, al in ((a, mid - 14, "rm"), (b, mid + 14, "lm")): c.text(at, 145, "—" if tm["wr"] is None else f"{tm['wr']}%", 30, 700, c.wr(tm["wr"]) if tm["wr"] is not None else "mu", al)
    c.text(mid, 143, ":", 22, 600, "mu", "mm"); wx, gx, hx, ix = X0 + 306, X0 + 362, X0 + 430, X0 + 494
    for i, tm in enumerate((a, b)):
        ys = match_rows()[5 * i:5 * i + 5]; y0 = ys[0] - 15; spans = {}; c.text(X0, y0, tm["name"], 13, 600, "mu")
        for h, at in ((tr(s, "винрейт"), wx), (tr(s, "игры"), gx), (tr(s, "на герое" if any(p["hero"] for p in tm["players"]) else "последние 10"), hx)): c.text(at, y0, h, 13, 400, "mu", "mm")
        c.text(ix, y0, tr(s, "любимые герои"), 13, 400, "mu")
        for p, y in zip(tm["players"], ys):
            if s["party"] and p["party"] is not None: spans.setdefault(p["party"], [p]).append(y)
        for g, (p, *l) in spans.items(): c.party(X0 - 12, l[0] + 1, X1 - X0 + 24, l[-1] - l[0] + MROW - 2, g, p["p"] == 1)
        for p, y in zip(tm["players"], ys):
            my = y + MROW / 2; card = p["party"] in spans
            if p["me"]: c.box(X0 - 5 if card else X0 - 10, y + (4 if card else 1), X1 - X0 + (13 if card else 20), MROW - (8 if card else 2), 8 if card else 10, "s2")
            if p["hero"]: c.hero(p["hero"], X0, y + 8, 52, 30, 6)
            else: c.box(X0, y + 8, 52, 30, 6, themes.mix(c.p["s2"], c.p["bg"], .45) if p["me"] else "s1")
            if p["pos"]: c.role(p["pos"], X0 + 62, y + 14, 18)
            if s["medals"]: c.medal(p["rank"], X0 + 238 if p["hero"] else X0 + 11, y + 9 if p["hero"] else y + 8, 28 if p["hero"] else 30)      # no hero yet: the medal stands in his place
            c.text(X0 + 88, my, p["name"], 15, 600 if p["me"] else 500, "tx" if p["pid"] else "mu", maxw=144 if s["medals"] and p["hero"] else 176)
            if p["state"] == "loading" and p["pid"]:                          # the shape of what is coming
                for bx, w, h in ((wx - 20, 40, 12), (gx - 13, 26, 12), (hx - 26, 52, 12), *((ix + j * 51, 45, 26) for j in range(5))): c.box(bx, my - h / 2, w, h, 5, "s2")
            if p["state"]:
                if p["pid"] and p["state"] != "loading": [c.text(at, my, "—", 15, 600, "mu", "mm") for at in (wx, gx, hx)]; c.text(ix, my, tr(s, "профиль закрыт") + (f" · {tr(s, 'виделись')}: {games(p['met'], s)}" if p["met"] else ""), 13, 400, "mu", maxw=X1 - ix - 4)
                continue
            c.text(wx, my, "—" if p["wr"] is None else f"{p['wr']}%", 15, 600, c.wr(p["wr"]) if p["wr"] is not None else "mu", "mm"); c.text(gx, my, p["games"], 14, 400, "tx", "mm")
            n, wr = p["on"]
            if p["hero"]: c.text(hx, my, f"{wr}% · {n}" if n else "—", 14, 600, c.wr(wr) if n else "mu", "mm")
            else:
                for j, up in enumerate(p["form"][::-1]): c.box(hx - 44 + j * 9, my - 4, 7, 8, 2, "winb" if up else "lossb")
            for j, h in enumerate(p["top"]): c.hero(h, ix + j * 51, y + 10, 45, 26, 5)
        for g, (p, *l) in spans.items():
            if p["why"]: c.note(X1 - 4, l[0] + 1, g, f"{round(100 * p['p'])}% · {p['why']}")
    if m["guess"]: n, ok = m["score"]; c.text(X0, 768, tr(s, "Процент: насколько вероятно, что это пати") + (f". {tr(s, 'Верно в твоих матчах')}: {ok} {tr(s, 'из')} {n}" if n > 9 else ""), 13, 400, "mu", maxw=X1 - X0 - 40)


def match(c, v, s):
    """One game: score, both teams, items. A player's row opens that player."""
    m = v["match"]; back(c, X0); c.box(*SEARCH, 18, "s1"); x = X0 + 52; less = now(c, v, s); room = SEARCH[0] - 16 - x; mid = (X0 + X1) / 2
    if not m["teams"]:
        load = m["state"] == "loading"; none = m["state"] == "none"
        c.text(x, 42, f"{tr(s, 'Матч')} {m['id']}", 26, 700, maxw=room)
        if load:                                                 # the page's own shape, so that nothing jumps when the data comes
            c.box(X0, 104, X1 - X0, 78, 14, "s1")
            for y in match_rows():
                c.box(X0, y + 8, 52, 30, 6, "s1"); c.box(X0 + 84, y + 17, 130, 12, 6, "s1"); c.box(X0 + 270, y + 17, 190, 12, 6, "s1"); c.box(X0 + 484, y + 10, X1 - X0 - 484, 26, 6, "s1")
            c.text(mid, 143, tr(s, "Загружаю матч…"), 17, 600, "mu", "mm"); return
        c.text(mid, 380, tr(s, "Матч не найден" if none else "Матч пока не загрузился"), 24, 600, "tx", "mm")
        c.text(mid, 414, tr(s, "Проверь номер: такого матча нет ни в STRATZ, ни в OpenDota" if none else "STRATZ его не знает, а OpenDota сейчас не отвечает. Загляни позже"), 15, 400, "mu", "mm"); return
    a, b = m["teams"]; t = time.localtime(m["start"])
    head = tr(s, "Победа" if a["won"] else "Поражение") if m["mine"] else tr(s, f"Победа {'Сил Света' if a['won'] else 'Сил Тьмы'}")
    c.text(x, 42, head, 26, 700, ("win" if a["won"] else "loss") if m["mine"] else "tx", maxw=room)
    c.text(x, 74, " · ".join(z for z in (f"{m['duration'] // 60}\u00a0{tr(s, 'мин')}", f"{t.tm_mday} {MONTHS[s['lang']][t.tm_mon - 1]}, {t.tm_hour:02}:{t.tm_min:02}", m["mode"], f"{tr(s, 'Матч')} {m['id']}") if z), 14, 400, "mu", maxw=X1 - x - less)
    thou = lambda n: dec(n / 1000, s) + "k"
    c.box(X0, 104, X1 - X0, 78, 14, "s1")
    for tm, at, al in ((a, X0 + 18, "lm"), (b, X1 - 18, "rm")):
        c.text(at, 126, tm["name"], 16, 600, "tx", al)
        c.text(at, 148, tr(s, "Победа" if tm["won"] else "Поражение") + (f" · {thou(tm['nw'])}" if tm["nw"] else ""), 13, 500, "win" if tm["won"] else "loss", al)
    if a["kills"] is not None and b["kills"] is not None:
        c.text(mid - 16, 137, a["kills"], 34, 700, "tx", "rm"); c.text(mid, 135, ":", 26, 600, "mu", "mm"); c.text(mid + 16, 137, b["kills"], 34, 700, "tx", "lm")
    if a["nw"] and b["nw"]:                                      # who held more of the gold at the end
        w = X1 - X0 - 36; p = w * a["nw"] / (a["nw"] + b["nw"]); c.box(X0 + 18, 166, p - 2, 4, 2, "winb" if a["won"] else "lossb"); c.box(X0 + 20 + p, 166, w - p - 2, 4, 2, "winb" if b["won"] else "lossb")
    kx, nx, gx, ix = X0 + 306, X0 + 376, X0 + 440, X0 + 490
    for i, tm in enumerate((a, b)):
        ys = match_rows()[5 * i:5 * i + 5]; y0 = ys[0] - 15; full = any(p["items"] is not None for p in tm["players"])
        c.text(X0, y0, tm["name"], 13, 600, "mu")
        if i == 0 or full:
            for h, hx in (("KDA", kx), (tr(s, "ценность"), nx), ("GPM", gx)) if full else (("KDA", kx), ("GPM", gx)): c.text(hx, y0, h, 13, 400, "mu", "mm")
            if full: c.text(ix, y0, tr(s, "предметы"), 13, 400, "mu")
        spans = {}
        for p, y in zip(tm["players"], ys):
            if s["party"] and p["party"] is not None: spans.setdefault(p["party"], []).append(y)
        for g, l in spans.items(): c.party(X0 - 12, l[0] + 1, X1 - X0 + 24, l[-1] - l[0] + MROW - 2, g)
        for p, y in zip(tm["players"], ys):
            my = y + MROW / 2; card = p["party"] in spans
            if p["me"]: c.box(X0 - 5 if card else X0 - 10, y + (4 if card else 1), X1 - X0 + (13 if card else 20), MROW - (8 if card else 2), 8 if card else 10, "s2")
            c.hero(p["hero"], X0, y + 8, 52, 30, 6)
            if p["level"]: c.box(X0 + 34, y + 25, 20, 15, 5, "bg"); c.text(X0 + 44, y + 32.5, p["level"], 11, 700, "tx", "mm")
            if p["pos"]: c.role(p["pos"], X0 + 62, y + 14, 18)
            if s["medals"]: c.medal(p["rank"], X0 + 238, y + 9, 28)
            c.text(X0 + 88, my, p["name"], 15, 600 if p["me"] else 500, "tx" if p["pid"] else "mu", maxw=144 if s["medals"] else 176)
            c.text(kx, my, p["kda"], 14, 600, "tx", "mm")
            if p["nw"]: c.text(nx, my, thou(p["nw"]), 14, 600, "tx", "mm")
            c.text(gx, my, "—" if p["gpm"] is None else p["gpm"], 14, 400, "tx", "mm")
            if p["items"] is None: continue
            empty = themes.mix(c.p["s2"], c.p["bg"], .45) if p["me"] else themes.mix(c.p["s1"], c.p[f"p{p['party'] % 2}"], .16) if card else "s1"
            for j, it in enumerate(p["items"]):
                ax = ix + j * 37
                c.box(ax, y + 10, 35, 26, 5, empty)
                if it: c.paste(item_img(it, c.q(35), c.q(26), round(5 * c.k * c.cr)), ax, y + 10)
            c.box(X1 - 26, y + 10, 26, 26, 13, empty)
            if p["neutral"]: c.paste(item_img(p["neutral"], c.q(26), c.q(26), c.q(13), True), X1 - 26, y + 10)
    if m["state"]: c.text(X0, 752, tr(s, "Остальных игроков пока нет: OpenDota сейчас не отвечает"), 14, 400, "mu")


TIP_W, TIP_H = 332, 172


def tip(m, role, win, s):
    """The card that appears over one of the last 20 games."""
    c = Canvas(s, TIP_W, TIP_H, 14, "s2")
    c.hero(m["hero_id"], 16, 16, 74, 42, 8)
    c.text(104, 26, HEROES.get(m["hero_id"], {}).get("localized_name", "?"), 15, 600, maxw=TIP_W - 120)
    c.text(104, 48, tr(s, "Победа" if win else "Поражение"), 14, 600, "win" if win else "loss")
    t = time.localtime(m["start_time"])
    c.text(TIP_W - 16, 48, f"{(m.get('duration') or 0) // 60}\u00a0{tr(s, 'мин')}", 14, 500, "tx", "rm")
    vals = ((f"{m['kills']}/{m['deaths']}/{m['assists']}", "KDA"), (m.get("gold_per_min") or "—", "GPM"), (m.get("xp_per_min") or "—", "XPM"), (m.get("last_hits") if m.get("last_hits") is not None else "—", tr(s, "крипы")))
    for i, (v, n) in enumerate(vals):
        x = (16, 124, 194, 264)[i]
        c.text(x, 86, v, 17, 700); c.text(x, 107, n, 13, 400, "mu")
    c.box(16, 124, TIP_W - 32, 1, 0, "ln")
    p = m.get("party_size") or 0
    c.text(16, 146, " · ".join(x for x in (tr(s, ROLES[role]), tr(s, "соло") if p == 1 else f"{tr(s, 'пати')} {p}" if p else "") if x), 13, 500)
    c.text(TIP_W - 16, 146, f"{t.tm_mday} {MONTHS[s["lang"]][t.tm_mon - 1]}, {t.tm_hour:02}:{t.tm_min:02}", 13, 400, "mu", "rm")
    return c.im


def png(im):
    b = io.BytesIO(); im.save(b, "PNG", compress_level=1)
    return b.getvalue()

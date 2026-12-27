"""Colour themes and user settings."""
import functools, json, math, os, sys

FILE = os.path.expanduser("~/.local/share/d2-overplus/settings.json")
# name: bg, tile, selected, text, muted, win, loss, accent, active tile, text on it, muted on it
T = {
    "Графит":   ("1c1c1e", "2c2c2e", "38383b", "ececef", "a8a8ad", "30d158", "ff8078", "2997ff", "d9d9df", "1d1d1f", "5a5a5f"),
    "Чёрная":   ("000000", "161618", "28282b", "e6e6ea", "98989d", "30d158", "ff6961", "2997ff", "d2d2d8", "1d1d1f", "5a5a5f"),
    "Светлая":  ("e3e3e8", "d5d5dc", "c5c5ce", "1d1d1f", "48484e", "12592a", "a3130b", "0058b3", "2b2b30", "ececf0", "b5b5ba"),
    "Полночь":  ("0f1729", "1b2540", "2a3658", "e3e9fa", "9aa7c7", "4ade80", "ff8a8a", "6ea8ff", "c3d2f5", "0f1729", "45527a"),
    "Лес":      ("101c16", "1b2c23", "294235", "dfeae2", "95b3a1", "5ee08a", "ff8f80", "4fc98a", "b9dcc7", "10251a", "38574a"),
    "Янтарь":   ("1e1810", "30271a", "453927", "efe5d2", "c0aa86", "8bd450", "ff8a73", "f5b03e", "ecd09a", "2c2110", "5f4d2e"),
    "Лаванда":  ("1a1628", "2a2440", "3c345a", "e7e2f6", "aba1cc", "5fdc9a", "ff8aa0", "a78bfa", "cdbff3", "211a38", "4b4270"),
    "Сакура":   ("efdbe1", "e5cad3", "d9b6c2", "381722", "66394a", "17582b", "a3122b", "a62553", "4a1f2d", "f6e6eb", "e0b4c1"),
    "Арктика":  ("d9e5ed", "c9d9e4", "b5cada", "102636", "37525f", "11572f", "a51a1a", "085a8e", "12344c", "e6eff5", "a5c3d6"),
}
OWN = len(T); NAMES = (*T, "Своя")                    # the last theme is made from one colour of the player
KEYS = ("bg", "s1", "s2", "tx", "mu", "win", "loss", "ac", "on", "onfg", "onmu")
ACCENTS = (None, "2997ff", "30d158", "ff9f0a", "ff453a", "ff5fa2", "a970ff", "2fd6c8")
OWN_AC = len(ACCENTS)                                  # the last accent is the player's own
SEEDS = ("4a0f22", "0b3d3a", "14213d", "3d1a5b", "3a2a14", "f3e3d3", "dfe8d8", "e8def5")      # ready starts for an own theme: burgundy, deep sea, ink, plum, coffee, sand, mint, lilac
# setting: (title, options)
OPTIONS = {
    "font":    ("Шрифт", ("Dota", "Rubik", "Noto", "Inter")),
    "zoom":    ("Размер", ("80%", "90%", "100%", "110%", "125%")),
    "corners": ("Углы", ("Прямые", "Средние", "Круглые")),
    "opacity": ("Фон", ("Плотный", "Лёгкий", "Стекло")),
    "newyear": ("Новый год", ("Выкл", "Гирлянда", "Со снегом")),
    "accept":  ("Автопринятие", ("Выкл", "Вкл")),
    "lowpoly": ("LowPoly Map", ("Выкл", "Вкл")),
    "lang":    ("Язык", ("Русский", "English")),
    "period":  ("Период", ("7 дней", "30 дней", "180 дней")),
    "sort":    ("Герои", ("По играм", "По винрейту")),
    "medals":  ("Медали в списке", ("Выкл", "Вкл")),
    "party":   ("Пати вместе", ("Выкл", "Вкл")),
    "colors":  ("Цветной винрейт", ("Выкл", "Вкл")),
}
# Keys that can be bound: Dota's name for the menu, what we write, the number that GameUI.IsKeyDown takes over a match, whether it types a letter. Settings keep the place in this list: only add to its end.
# Not here: F11 belongs to the builder, F12 to Steam; Escape, Enter, Tab, Space and the arrows to Dota's own menus.
BINDS = [("insert", "Ins", 73, 0), ("home", "Home", 75, 0), ("end", "End", 76, 0), ("pageup", "PgUp", 77, 0), ("pagedown", "PgDn", 78, 0), ("delete", "Del", 74, 0), *((f"f{i}", f"F{i}", 92 + i, 0) for i in range(1, 11)),
         *((c, c.upper(), 11 + i, 1) for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")), *((str(i), str(i), 1 + i, 1) for i in range(10)),
         *((n, c, k, 1) for n, c, k in (("lbracket", "[", 53), ("rbracket", "]", 54), ("semicolon", ";", 55), ("apostrophe", "'", 56), ("comma", ",", 58), ("period", ".", 59), ("slash", "/", 60), ("backslash", "\\", 61), ("minus", "-", 62), ("equal", "=", 63))),
         *((f"pad_{i}", f"Num {i}", 37 + i, 1) for i in range(10)), *((f"pad_{n}", f"Num {c}", k, 1) for n, c, k in (("divide", "/", 47), ("multiply", "*", 48), ("minus", "-", 49), ("plus", "+", 50), ("decimal", ".", 52)))]
MAC_KEY = next(i for i, b in enumerate(BINDS) if b[0] == "rbracket")      # a Mac keyboard has no Insert
# The cards of the settings page, column by column; an option with Off and On is a switch, NOTES say what it does.
CARDS = ((("Внешний вид", ("font", "zoom", "corners", "opacity", "newyear")), ("Матч", ("accept", "lowpoly"))), (("Статистика", ("period", "sort", "medals", "party", "colors")), ("Управление", ("lang", "key"))))
NOTES = {"accept": "Сам нажмёт «Принять». Будь рядом", "lowpoly": "Простая карта, со следующего матча"}
# The bar over the game: its own page. Parts are switched one by one, the rest are rows; "bar" kept its old name so that saved settings stay.
PARTS = {"ovname": "Gem", "ovfps": "FPS", "ovping": "Пинг", "ovcpu": "Процессор", "ovgpu": "Видеокарта", "ovtemp": "Температура", "ovram": "Память", "ovvram": "Видеопамять", "ovtime": "Часы"}
OVERLAY = {
    "bar":     ("Где показывать", ("Выкл", "В матче", "Везде")),
    "ovpick":  ("На экране пиков", ("Нет", "Да")),
    "ovsize":  ("Размер", ("80%", "90%", "100%", "120%", "145%")),
    "ovfill":  ("Фон", ("Плотный", "Лёгкий", "Прозрачный", "Нет")),
    "ovround": ("Углы", ("Прямые", "Средние", "Круглые")),
    "ovedge":  ("Рамка", ("Нет", "Тонкая", "Яркая")),
    "ovtone":  ("Цвет цифр", ("Обычный", "Акцент", "По нагрузке")),
    "ovcaps":  ("Подписи", ("Нет", "Да")),
    "ovlines": ("Разделители", ("Нет", "Да")),
    "ovlock":  ("Двигать мышью", ("Можно", "Закреплён")),
    "ovanim":  ("Движение", ("Без анимации", "Плавное", "Пружина")),
    "ovrate":  ("Обновлять", ("1 с", "2 с", "4 с")),
}
_bar = lambda parts, **kw: {**{k: int(k[2:] in parts) for k in PARTS}, "ovsize": 2, "ovfill": 1, "ovround": 1, "ovedge": 1, "ovtone": 0, "ovcaps": 1, "ovlines": 1, **kw}
PRESETS = {                                                       # ready looks: they never touch where it is shown, keys and motion
    "Обычный": _bar(("name", "fps", "ping", "cpu", "time"), ovtone=2),
    "Минимум": _bar(("fps", "ping"), ovfill=3, ovedge=0, ovlines=0),
}
DEFAULT = {**PRESETS["Обычный"], "bg": 0, "bgdim": 0, "accept": 0, "lowpoly": 0, "owntheme": int(SEEDS[0], 16), "ownaccent": 0xffd166, "ownrev": 1, "ovpick": 1, "ovlock": 0, "ovanim": 2, "ovrate": 1, "ovkey": 0, "lang": 0, "font": 0, "key": 0, "theme": 0, "accent": 0, "newyear": 2, "bar": 2, "zoom": 100, "corners": 1, "opacity": 0, "period": 1, "sort": 0, "medals": 1, "party": 1, "colors": 1}
ZOOMS, ZOOM = (80, 90, 100, 110, 125), (75, 125)                       # percent: the buttons, the limits of the corner
CORNERS, ALPHA = (.15, 1.0, 1.6), (255, 240, 220)


MOD_KEYS = ("bar", "ovpick", "ovround", "ovfill", "ovlock", "ovanim", "ovrate", "ovkey", "ovfps", "ovping", "key", "accept")      # the service draws the bar, the mod needs only these


def overlay_groups():
    """The settings the mod itself needs, as mixed-radix numbers below 9999 each; the mod gets the same list and takes them apart again."""
    out, n = [[]], 1
    for k in MOD_KEYS:
        m = limit(k)
        if n * m > 9000: out.append([]); n = 1
        out[-1].append((k, m)); n *= m
    return out


def limit(key):
    return len(BINDS) if key == "key" else len(BINDS) + 1 if key == "ovkey" else 1 << 24 if key == "bg" else 4 if key == "bgdim" else ZOOM[1] + 1 if key == "zoom" else len(NAMES) if key == "theme" else OWN_AC + 1 if key == "accent" else 1 << 24 if key in ("owntheme", "ownaccent") else 100 if key == "ownrev" else 2 if key in PARTS else len({**OPTIONS, **OVERLAY}[key][1])


def switch(key): return key in OPTIONS and OPTIONS[key][1] == ("Выкл", "Вкл")


def load():
    s = dict(DEFAULT)
    try:
        old = json.load(open(FILE))
        if "owntheme" not in old and old.get("theme", 0) >= 4: old["theme"] = OWN if old["theme"] == 4 else old["theme"] - 1      # Burgundy (4) left the row on 2026-12-26: it is the first own colour now
        for k, v in old.items():
            if k in s and isinstance(v, int) and 0 <= v < limit(k):
                s[k] = v
            elif k == "scale" and v in (0, 1, 2, 3):        # settings saved before the size became free
                s["zoom"] = 90 + 10 * v
    except (OSError, ValueError, AttributeError):
        pass
    if sys.platform == "darwin" and not s["key"]: s["key"] = MAC_KEY
    s["zoom"] = max(ZOOM[0], min(ZOOM[1], s["zoom"]))
    return s


def save(s):
    with open(FILE + ".tmp", "w") as f:
        json.dump(s, f)
    os.replace(FILE + ".tmp", FILE)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def lch(c):
    """sRGB 0..255 -> OKLCH: lightness 0..1, chroma, hue in turns. Equal steps in it look equal, which HLS does not give."""
    r, g, b = (v / 255 / 12.92 if v <= 10.3 else ((v / 255 + .055) / 1.055) ** 2.4 for v in c)
    l, m, s = ((x * r + y * g + z * b) ** (1 / 3) for x, y, z in ((.4122214708, .5363325363, .0514459929), (.2119034982, .6806995451, .1073969566), (.0883024619, .2817188376, .6299787005)))
    a, b = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .8086757660 * s
    return .2104542553 * l + .7936177850 * m - .0040720468 * s, math.hypot(a, b), math.atan2(b, a) / math.tau % 1


def unlch(L, C, h):
    """Back to sRGB; a colour the screen cannot show loses chroma, never its hue."""
    while True:
        a, b = C * math.cos(h * math.tau), C * math.sin(h * math.tau)
        l, m, s = ((L + x * a + y * b) ** 3 for x, y in ((.3963377774, .2158037573), (-.1055613458, -.0638541728), (-.0894841775, -1.2914855480)))
        rgb = 4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.7076147010 * s
        if C < .002 or all(-.0005 <= v <= 1.0005 for v in rgb): break
        C *= .96
    return tuple(round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)) for v in (max(0, min(1, v)) for v in rgb))


def lum(c): return sum(k * (v / 255 / 12.92 if v <= 10.3 else ((v / 255 + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), c))


def contrast(a, b): a, b = sorted((lum(a), lum(b))); return (b + .05) / (a + .05)


def fit(c, on, ratio):
    """The nearest colour of the same hue that can be read on `on`."""
    L, C, h = lch(c); step = -.01 if lum(on) > .18 else .01
    while contrast(c, on) < ratio and 0 <= L <= 1:
        L += step; c = unlch(max(0, min(1, L)), C, h)
    return c


def away(h, other, gap):
    """Hue h pushed out of the neighbourhood of `other`, so that two meanings never share one colour."""
    d = (h - other + .5) % 1 - .5
    return h if abs(d) >= gap else (other + (gap if d >= 0 else -gap)) % 1


@functools.lru_cache(64)
def own_theme(seed):
    """All eleven colours from one. A pale pick makes a light theme, any other a dark one; a bright pick is too loud for a background, so it tints it and becomes the accent itself."""
    L, C, h = lch(rgb("%06x" % seed)); light = L > .78 and C < .1; at = lambda l, c: unlch(l, min(c, C * 1.2), h)
    if light:
        b = max(.87, min(.935, L)); c = min(C, .045)
        p = {"bg": at(b, c), "s1": at(b - .045, c * 1.25), "s2": at(b - .105, c * 1.5), "on": at(.27, .06), "onfg": at(.95, .015), "onmu": at(.78, .035), "tx": at(.24, .05), "mu": at(.42, .06)}
    else:
        b = L if L <= .25 else max(.19, .25 - (L - .25) * .25); c = min(C, .055)
        p = {"bg": at(b, c), "s1": at(max(.2, b + .06), c * 1.15), "s2": at(max(.275, b + .125), c * 1.3), "on": at(.87, .045), "onfg": at(.21, .05), "onmu": at(.46, .06), "tx": at(.93, .018), "mu": at(.74, .045)}
    p["mu"], p["onmu"] = fit(p["mu"], p["s2"], 4.6), fit(p["onmu"], p["on"], 4.6)
    ac = unlch(.7, max(C, .13), h) if C > .012 else rgb("2997ff")      # a grey says nothing about the accent: the usual blue
    if not light and L > .5 and C > .09: ac = rgb("%06x" % seed)
    p["ac"] = fit(ac, p["s1"], 4.5); hue = lch(p["ac"])[2]
    p["win"], p["loss"] = (fit(unlch(.48 if light else .8, .15, away(x, hue, .055)), p["s2"], 4.6) for x in (.42, .06))
    return p


def light_ref():
    """The darkest tile of the ready light themes: an accent that can be read on it fits all of them, so one rule per accent is enough."""
    return min((rgb(t[1]) for t in T.values() if lum(rgb(t[0])) > .18), key=lum)


def ideas(s):
    """Accents that go well with the theme: its own hue, two neighbours, two thirds and the opposite one, all equally strong."""
    p = palette({**s, "accent": 0}); h = lch(p["ac"])[2]; L = .52 if lum(p["bg"]) > .18 else .76
    return [fit(unlch(L, .16, (h + d) % 1), p["s1"], 4.5) for d in (0, .09, -.09, 1 / 3, -1 / 3, .5)]


def palette(s):
    own = s["theme"] == OWN
    p = dict(own_theme(s.get("owntheme", DEFAULT["owntheme"]))) if own else {k: rgb(v) for k, v in zip(KEYS, list(T.values())[s["theme"]])}
    light = lum(p["bg"]) > .18
    if s["accent"]:
        c = s.get("ownaccent", DEFAULT["ownaccent"]) if s["accent"] == OWN_AC else int(ACCENTS[s["accent"]], 16)
        p["ac"] = fit(rgb("%06x" % c), p["s1"] if own else light_ref() if light else rgb("38383b"), 4.5 if light or own else 3)
    if 2 < s["theme"] < OWN:                            # coloured themes: green and red take a little of the theme's own tone
        p["win"], p["loss"] = mix(p["win"], p["tx"], .2), mix(p["loss"], p["tx"], .2)
    p["ln"] = mix(p["bg"], p["mu"], .38 if light else .26)      # hairlines: visible on every background
    p["warn"] = rgb("744300") if light else mix(rgb("ffc24d"), p["tx"], .15)
    for k in ("win", "loss"): L, C, h = lch(p[k]); p[k + "b"] = fit(unlch(.62, max(C, .15), h), p["bg"], 3) if light else p[k]      # strips and squares need less contrast than letters: on a light theme the letters' green is almost black
    turn = lambda a, b: abs((a - b + .5) % 1 - .5); (_, C, ground), ac, won, lost = (lch(p[k]) for k in ("bg", "ac", "win", "loss"))
    other = max((h for h in (.71, .83, .92, .54) if C < .012 or turn(h, ground) < .42), key=lambda h: turn(h, ac[2]) + .5 * min(turn(h, won[2]), turn(h, lost[2])))      # first and second party of a team: the second far from the first and from green and red, which mean won and lost; a hue opposite to the background would turn to mud on it
    p["p0"], p["p1"] = p["ac"], unlch(.5 if light else .74, .15, other)
    return p


EN = {
    "Графит": "Graphite", "Чёрная": "Black", "Светлая": "Light", "Полночь": "Midnight", "Своя": "Custom", "Выбрано": "Selected", "Кнопка": "Button", "Лес": "Forest", "Янтарь": "Amber",
    "Оверлей": "Overlay", "Настроить": "Customise", "Готовые виды": "Ready looks", "Что показывать": "What to show", "Пинг": "Ping", "Процессор": "CPU", "Видеокарта": "GPU", "Температура": "Temperature", "Память": "Memory", "Видеопамять": "Video memory", "Часы": "Clock", "Где показывать": "Where to show", "На экране пиков": "On the pick screen", "Нет": "No", "Да": "Yes", "Рамка": "Border", "Тонкая": "Thin", "Яркая": "Bright", "Цвет цифр": "Number colour", "Обычный": "Normal", "По нагрузке": "By load", "Подписи": "Labels", "Разделители": "Dividers", "Двигать мышью": "Drag with mouse", "Можно": "Allowed", "Закреплён": "Locked", "Движение": "Motion", "Без анимации": "None", "Плавное": "Smooth", "Пружина": "Springy", "Обновлять": "Refresh", "1 с": "1 s", "2 с": "2 s", "4 с": "4 s", "Спрятать и вернуть": "Hide and bring back", "Минимум": "Minimal", "Вернуть на место": "Reset position", "Тащи его левой кнопкой, правая вернёт на место.": "Drag it with the left button, the right one puts it back.", "← Назад": "← Back",
    "Лаванда": "Lavender", "Сакура": "Sakura", "Арктика": "Arctic", "Язык": "Language", "Клавиша": "Hotkey", "Нажми клавишу…": "Press a key…", "Шрифт": "Font", "Новый год": "New Year",
    "Размер": "Size", "Внешний вид": "Appearance", "Управление": "Controls", "Автопринятие": "Auto accept", "Стекло": "Glass", "Сам нажмёт «Принять». Будь рядом": "Presses Accept itself. Stay close", "Углы": "Corners", "Фон": "Backdrop", "Период": "Period", "FPS, пинг и нагрузка поверх игры": "FPS, ping and load over the game", "Своя картинка в меню Доты": "Your own picture in Dota's menu", "Герои по порядку": "Sort heroes",
    "LowPoly Map": "LowPoly Map", "Простая карта, со следующего матча": "A simple map, from the next match", "Медали в списке": "Medals in list", "Пати вместе": "Show parties", "Цветной винрейт": "Coloured winrate", "В матче": "In match", "Везде": "Everywhere", "Выкл": "Off", "Вкл": "On",
    "Гирлянда": "Lights", "Со снегом": "With snow", "Прямые": "Square", "Средние": "Medium", "Круглые": "Round", "Плотный": "Solid", "Лёгкий": "Light",
    "Прозрачный": "Clear", "7 дней": "7 days", "30 дней": "30 days", "180 дней": "180 days", "По играм": "By games", "По винрейту": "By winrate",
    "Акцент": "Accent", "Пати": "Party", "Настройки": "Settings", "Статистика": "Statistics", "Скины": "Skins", "Тема": "Theme", "Последние 20 игр": "Last 20 games",
    "Герои": "Heroes", "игры": "games", "винрейт": "winrate", "Роли, оценка": "Roles, estimate", "Соло": "Solo", "В пати": "In party", "нет игр": "no games",
    "За этот срок игр нет": "No games in this period", "За этот срок игр мало": "Too few games in this period", "Керри": "Carry", "Мид": "Mid", "Оффлейн": "Offlane",
    "Саппорт": "Support", "Фулл-саппорт": "Hard support", "Победа": "Win", "Поражение": "Loss", "крипы": "last hits", "соло": "solo", "пати": "party", "одна гильдия": "same guild", "похожие ники": "alike names", "прошлую игру играл в пати": "last game was in a party", "по местам и рангам": "by places and medals", "Процент: насколько вероятно, что это пати": "Percentage: how likely they are a party", "последние 10": "last 10", "профиль закрыт": "private profile", "виделись": "met before", "Верно в твоих матчах": "Right in your matches", "из": "of", "сегодня": "today", "вчера": "yesterday", "мин": "min",
    "Рекрут": "Herald", "Страж": "Guardian", "Рыцарь": "Crusader", "Герой": "Archon", "Легенда": "Legend", "Властелин": "Ancient", "Божество": "Divine", "Титан": "Immortal",
    "Обновить до": "Update to", "Скачиваю": "Downloading", "Встанет, когда закроешь Доту": "Ready: close Dota to finish", "Не вышло. Ещё раз": "Failed. Try again", "Проверяю…": "Checking…", "Версия": "Version", "Из исходников": "From sources",
    "Фон меню": "Menu background", "Фото или видео за главным меню Dota. В матче фон выключен.": "A photo or a video behind the main menu of Dota. It is off in a match.",
    "Выбрать файл": "Choose a file", "Размер фото": "Photo size", "или больше": "or larger", "Твоё фото": "Your photo", "Маленькое для экрана, поэтому мыльное": "Too small for the screen, so it looks blurry", "Как в Dota": "Dota's own", "Затемнение": "Darkening", "Недавние": "Recent", "нет": "none", "Сейчас фон самой Dota": "Dota's own background is on", "видео": "video",
    "Выбери файл в открывшемся окне": "Choose a file in the window that has opened", "Окна не видно? Сверни Dota или нажми кнопку ещё раз": "No window? Minimise Dota or press the button again", "Готовлю фон…": "Preparing the background…",
    "Этот файл не открылся, попробуй другой": "This file could not be opened, try another one", "Для видео нужна программа ffmpeg": "Videos need the program ffmpeg", "Окно выбора файла не открылось": "The file window did not open",
    "Видео: первые 60 секунд по кругу, без звука. Лишнее по краям обрезается под 16:9.": "Video: the first 60 seconds in a loop, without sound. The edges are cut to 16:9.",
    "Текущая игра": "Current match", "К текущей игре": "To current match", "Твоя пати": "Your party", "Винрейт за выбранный период, герои за 180 дней": "Winrate for the chosen period, heroes over 180 days", "Dota ещё не показала игроков, страница обновится сама": "Dota has not shown the players yet, this page updates by itself",
    "Союзники": "Allies", "Враги": "Enemies", "открыты": "public", "Средний винрейт": "Average winrate", "винрейт": "winrate", "игры": "games", "на герое": "on hero", "любимые герои": "favourite heroes", "Ещё не видно": "Not shown yet",
    "Ты": "You", "Часто в пати": "Often in party", "Последний матч: союзники": "Last match: allies", "Последний матч: враги": "Last match: enemies", "Этот матч: союзники": "This match: allies", "Этот матч: враги": "This match: enemies", "в этом матче": "in this match", "Герой": "Hero", "Герой впервые": "New on this hero", "впервые": "new", "скрыт": "hidden",
    "Силы Света": "Radiant", "Силы Тьмы": "Dire", "Победа Сил Света": "Radiant victory", "Победа Сил Тьмы": "Dire victory", "рейтинг": "ranked", "Матч": "Match", "ценность": "net worth", "предметы": "items",
    "Загружаю матч…": "Loading the match…", "Обычно это секунда-две": "Usually a second or two", "Матч не найден": "Match not found", "Проверь номер: такого матча нет ни в STRATZ, ни в OpenDota": "Check the number: neither STRATZ nor OpenDota has it",
    "Матч пока не загрузился": "The match is not available yet", "STRATZ его не знает, а OpenDota сейчас не отвечает. Загляни позже": "STRATZ does not have it and OpenDota does not answer now. Try again later",
    "Остальных игроков пока нет: OpenDota сейчас не отвечает": "Other players are missing for now: OpenDota does not answer",
    "Поиск": "Search", "Ничего не нашёл": "Nothing found", "Подойдёт ID игрока, номер матча или ссылка": "Use a player ID, a match number or a link",
    "загрузка": "loading", "Загружаю…": "Loading…", "Данных нет": "No data", "Аноним": "Anonymous", "Без имени": "No name", "в последнем матче": "in the last match",
    "Обычно это занимает до 30 секунд": "This usually takes up to 30 seconds", "Игрок закрыл историю матчей или не играл 180 дней": "Match history is private, or no games in 180 days",
}


def tr(s, text):
    """Interface text in the chosen language; Russian strings are the keys."""
    return EN.get(text, text) if s["lang"] else text

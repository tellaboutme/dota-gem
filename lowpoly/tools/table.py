"""What to do with every model of the map: python3 tools/table.py -> docs/INVENTORY.md, data/plan.csv. The rules below are the plan: change them here, never in the table."""
import collections, csv, json, os, re
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); rows = json.load(open(here + "/data/inventory.json"))["rows"]
# (kind, name, what, triangles of the new one or None, how). The first line that fits counts.
RULES = [(k, re.compile(n), w, t, h) for k, n, w, t, h in (
    ("entity:ent_dota_tree", "", "NEW", 90, "12 своих деревьев: ствол + 2–4 гранёных кроны, один материал вместо трёх; высота, ширина кроны и место ствола как у Dota"),
    ("entity:ambient_creatures", "", "DROP", 0, "жуки, рыбы, птицы: пустая модель"),
    ("entity:prop_dynamic_clientside", "cattails|lily_pads|flag|banner", "DROP", 0, "камыш, кувшинки, тряпки с анимацией: пустая модель"),
    ("entity:prop_dynamic_clientside", "neutral_creep_camp", "NEW", 150, "метка лагеря крипов: силуэт обязан читаться, без анимации"),
    ("entity:prop_dynamic_clientside", "river_statue", "NEW", 400, "ориентир: сохранить силуэт"),
    ("entity:prop_dynamic_clientside", "waterfall", "NEW", 30, "водопад: гранёные плоскости без движения"),
    ("entity:npc_dota_(xp_fountain|lotus|lantern|watch|unit_twin)", "", "LATER", None, "игровой объект с анимацией: отдельный этап после карты, кости и анимации сохранить"),
    ("entity:", "", "KEEP", None, "здание, магазин или объект со скином: не трогать"),
    ("overlay", "ward|spot|camp_marking", "KEEP", None, "метка варда или лагеря: она помогает в игре"), ("overlay", "", "DROP", 0, "наклейка на земле: её цвет уходит в узор земли"),
    ("water", "", "WATER", 12, "одна гранёная вода на плиту, край ровно по берегу"), ("ground", "", "GROUND", None, "новая сетка по старым высотам"),
    ("merged", "black", "KEEP", None, "чёрная подложка за краем карты: одна заливка"), ("merged", "", "GROUND", None, "разобрать: лава и мелочь, в общую сетку"),
    ("", "wardspot", "KEEP", None, "метка места под вард"),
    ("", "vapors|lightrays|glow|water_edges|splash|contact|web_|petals|exit_water|flowers|mushrooms|plants001|lily_|leaves_0|roots_radiant_leaves|cattails|vines|liquid_pour|fountain_(radiant|dire)_00|fountain_waterfall", "DROP", 0, "мелкая трава, листья, пар, паутина, блики: вырезать"),
    ("", "bones_tint", "NEW", 40, "кость: 3–5 крупных рёбер одним телом"), ("", "campfire_rocks|clay_pots|present|candles|sticks001", "NEW", 24, "мелочь: одно тело на камень, самые мелкие (меньше 40 единиц) вырезать"),
    ("", "river_rocks|ground_rock|riveredge|crystal", "NEW", 28, "камень или кристалл: цельное тело"), ("", "temple_stairs|ramp_", "NEW", 100, "лестница: remesh + decimate в sculta; ступени и проход видны, наклон как у Dota"),
    ("", "cliff_wall|rock_forest", "NEW", 100, "скала: главный край высоты, верх точно на уровне земли, цельное тело"), ("", "stone_wall|base_wall|radiant_wall|wood_walls|tower_base", "NEW", 90, "стена базы: силуэт и длина те же"),
    ("", "stone_block", "NEW", 40, "столб у лестницы"), ("", "huts", "NEW", 160, "хижина водного лагеря"), ("", "fish_|torch|leanto|log00|urn|chain|fence|roots", "NEW", 40, "мелкий предмет: простой силуэт"), ("", "waterfall_hole", "NEW", 24, "дыра водопада"),
    ("", "statue|cathedral|skeleton|sentinel", "NEW", 220, "крупный ориентир: силуэт узнаётся"), ("", "gnarly|neutral_creep_camp|creep_camps|bridge|well|shop|pool|pit|liquid", "NEW", 200, "заметный объект: свой силуэт"), ("", "oak_leaves_blank", "NEW", 60, "куст"), ("", "", "NEW", 60, "проверить глазами"))]
def rule(q):
    n = q["model"].split("/")[-1]
    for k, r, w, t, h in RULES:
        if re.match(k, q["kind"]) and r.search(n): return w, t, h
size = lambda q: "×".join(str(int(v)) for v in q["size"]); short = lambda q: q["model"].split("/")[-1].replace(".vmdl", "").replace(".vmat", ""); num = lambda v: f"{v:,}".replace(",", " "); merged = collections.OrderedDict()
for q in sorted(rows, key=lambda q: -q["tris_total"]):
    w, t, h = rule(q); z = merged.setdefault((q["kind"], q["model"]), {**q, "what": w, "new": t, "how": h, "count": 0, "tris_total": 0, "draws": 0, "layers": set()}); z["layers"].add(q["layer"]); z["tris_one"] = max(z["tris_one"], q["tris_one"])
    for k in ("count", "tris_total", "draws"): z[k] += q[k]
SUM = {"GROUND": 45000, "WATER": 3000}; total = collections.defaultdict(lambda: [0, 0, 0, 0, 0]); all_ = list(merged.values()); all_.sort(key=lambda q: -q["tris_total"])
for q in all_: q["after"] = q["tris_total"] if q["what"] in ("KEEP", "LATER") else 0 if q["what"] in SUM else q["count"] * min(q["new"], q["tris_one"]); s = total[q["what"]]; s[0] += 1; s[1] += q["count"]; s[2] += q["tris_total"]; s[3] += q["draws"]; s[4] += q["after"]
for k, v in SUM.items(): total[k][4] = v
word = {"NEW": "новая модель", "DROP": "вырезать", "GROUND": "новая земля", "WATER": "новая вода", "KEEP": "не трогать", "LATER": "потом, отдельно"}; out = ["# Вся карта Dota в цифрах", "", "Собрано `tools/inventory.py`, план задан в `tools/table.py`. Треугольники: ближняя детализация. «Кусков» = сколько отдельных частей с материалом движок ставит на карту.", "", "| Что делаем | Моделей | Штук | Треуг. сейчас | Кусков | Треуг. будет |", "|---|--:|--:|--:|--:|--:|"]
for k in word: s = total[k]; out.append(f"| {word[k]} | {s[0]} | {num(s[1])} | {num(s[2])} | {num(s[3])} | {num(s[4])} |")
s = [sum(v[i] for v in total.values()) for i in range(5)]; out += [f"| **всего** | {s[0]} | {num(s[1])} | {num(s[2])} | {num(s[3])} | {num(s[4])} |", "", "## Каждая модель", "", "| Модель | Штук | Треуг. одной | Треуг. всего | Кусков | Размер | Костей | Что делаем | Треуг. новой | Как |", "|---|--:|--:|--:|--:|---|--:|---|--:|---|"]
for q in all_: out.append(f"| {short(q)[:60]} | {num(q['count'])} | {num(q['tris_one'])} | {num(q['tris_total'])} | {num(q['draws'])} | {size(q)} | {q['bones'] or ''} | {word[q['what']]} | {'' if q['new'] is None else min(q['new'], q['tris_one'])} | {q['how']} |")
open(here + "/docs/INVENTORY.md", "w").write("\n".join(out) + "\n"); f = csv.writer(open(here + "/data/plan.csv", "w")); f.writerow("kind model count tris_one tris_total draws size bones layers shaders flags action new_tris".split())
for q in all_: f.writerow([q["kind"], q["model"], q["count"], q["tris_one"], q["tris_total"], q["draws"], size(q), q["bones"], "+".join(sorted(q["layers"])), "+".join(q["shader"]), "+".join(q["flags"]), q["what"], "" if q["new"] is None else min(q["new"], q["tris_one"])])
print("\n".join(out[4:15])); print("unsure:", [(short(q), q["count"]) for q in all_ if q["how"] == "проверить глазами"]); by = collections.defaultdict(list); [by[q["what"]].append(short(q)[:22]) for q in all_]; print({k: v[:40] for k, v in by.items() if k in ("KEEP", "DROP")})

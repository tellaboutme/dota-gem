// node preview/real_shop.js out.html hero pos [style] [port]: the shop module inside Dota's real HUD layout
"use strict";
const fs = require("fs"), { Panel, sim, loc } = require("./pano.js"), R = require("./real.js");
const [, , out, hero = "void_spirit", pos = "2", style = "", port = "27120"] = process.argv, npc = "npc_dota_hero_" + hero, ST = JSON.parse(process.env.STATE || "{}");
const hud = R.world("hud/hud_reborn.xml"), f = id => hud.FindChildTraverse(id), shop = f("shop"); shop.AddClass("ShopOpen"); (ST.shop || "").split(" ").filter(Boolean).forEach(c => shop.AddClass(c)); hud.AddClass("AspectRatio16x9"); hud.AddClass("Reborn");
(function clean(p) { if (p.paneltype === "Label" && /[{#]/.test(p.text)) p.text = ""; p.kids.forEach(clean); })(hud);
const items = ST.items || ["power_treads", "magic_wand", "wraith_band"], miss = [];
items.forEach((n, i) => { const s = f("inventory_slot_" + i) || new Panel("Panel", f("inventory"), "inventory_slot_" + i);   /* the game makes the slots itself */ let im = s.FindChildTraverse("ItemImage"); if (!im) im = new Panel("DOTAItemImage", s, "ItemImage"); im.itemname = "item_" + n; });
const L = f("LevelLabel"), fr = f("level_stats_frame"); L ? L.text = String(ST.level || 7) : miss.push("LevelLabel"); fr ? fr.AddClass("SkillUpgradable") : miss.push("level_stats_frame"); const bar = f("abilities"); if (!bar) miss.push("abilities");
const en = ST.enemies || ["phantom_assassin", "lion", "zuus", "pudge", "juggernaut"];
const ru = {}; if (process.env.LOC) for (const m of fs.readFileSync(process.env.LOC, "utf8").matchAll(/"([^"\n]+)"[ \t]+"((?:[^"\\\n]|\\.)*)"/g)) ru["#" + m[1].toLowerCase()] = m[2];      // LOC=abilities_russian.txt: the long texts of another language
global.$ = sim.dollar(shop, s => ru[s.toLowerCase()] || loc(s)); global.GameUI = { GetCursorPosition: () => [0, 0], IsMouseDown: () => false, IsKeyDown: () => false, IsShiftDown: () => false, SetMouseCallback() {}, CustomUIConfig: () => ({}) };
global.Game = { Time: () => sim.t, GetDOTATime: () => 60 * (ST.minute || 14), GetState: () => 5, IsGamePaused: () => false, GetPlayerIDsOnTeam: t => t === 2 ? [0, 1, 2, 3, 4] : [5, 6, 7, 8, 9], GetAllPlayerIDs: () => [], AddCommand() {}, CreateCustomKeyBind() {}, EmitSound() {} };
global.Players = { GetLocalPlayer: () => 0, GetPlayerHeroEntityIndex: () => 5, GetSelectedEntities: () => [], GetLocalPlayerPortraitUnit: () => 5, GetGold: () => ST.gold || 1240, GetTeam: () => 2, GetPlayerSelectedHero: p => p === 0 ? npc : p >= 5 && en[p - 5] ? "npc_dota_hero_" + en[p - 5] : "" };
global.Entities = { GetAllHeroEntities: () => [], GetUnitName: () => "", IsValidEntity: () => false, GetAbilityPoints: () => 0, GetItemInSlot: () => -1, GetNumBuffs: () => 0, GetAbilityByName: () => -1, GetAbility: () => -1, GetLevel: () => -1 }; global.Abilities = {}; global.Items = {}; global.Buffs = {};
(async () => {
  (0, eval)(fs.readFileSync(R.G + "scripts/d2pt_shop.js", "utf8").replace(/^"use strict";/, "").replace("http://127.0.0.1:27120", "http://127.0.0.1:" + port)); const D = global.D2PT;
  await sim.run(.8); D.pos = pos; global.d2ptLoad(); await sim.run(8);      /* the first tick (0.5 s) sets the hero and asks for the usual role */ if (style) { global.opNum = (p, b, cb) => cb(/^style/.test(p) ? +style : -1); global.d2ptStyle();       /* for good: the module asks again every 3 seconds */ }
  const learned = {}; (D.seq || []).slice(0, (ST.level || 7) - 1).forEach(n => { learned[n] = (learned[n] || 0) + 1; });
  [...new Set(D.seq || [])].forEach((n, i) => { const a = R.make({ t: "DOTAAbilityPanel", a: { id: "Ability" + i }, k: [] }, bar, hud.sc, 0), im = a.FindChildTraverse("AbilityImage"); if (!im) return miss.push("AbilityImage"); im.abilityname = n; const lc = a.FindChildTraverse("AbilityLevelContainer"); if (!lc) return miss.push("AbilityLevelContainer"); for (let k = 0; k < (D.seq[5] === n ? 3 : 4); k++) { const q = new Panel("Panel", lc, "LevelUp" + k); q.AddClass("LevelPanel"); if (k < (learned[n] || 0)) q.AddClass("active_level"); } });
  D.abPanels = null; await sim.run(20);
  R.only(hud, ["shop", "abilities"]); console.log(JSON.stringify({ miss, errs: sim.log.filter(l => !/status state/.test(l) && /error|fail|not found|ERR/i.test(l)).slice(0, 6) })); await R.page(out, R.html(hud, hud.sc)); process.exit(0);
})();

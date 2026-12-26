// node preview/shop.js out.html hero pos [style] [port]: the shop module in the middle of a match
"use strict";
const fs = require("fs"), { Panel, sim, html, page, loc } = require("./pano.js"), S = __dirname + "/../../shop/";
const [, , out, hero = "void_spirit", pos = "2", style = "", port = "27120"] = process.argv, npc = "npc_dota_hero_" + hero;
const hud = new Panel("DOTAHud", null, "Hud"), shop = new Panel("DOTAHUDShop", hud, "shop"), wrap = new Panel("Panel", shop, "D2PTWrap"); wrap.AddClass("D2PTWrap"); new Panel("Panel", wrap, "D2PTTabs").AddClass("D2PTTabs"); new Panel("Panel", wrap, "D2PTPanel").AddClass("D2PTPanel");
const cb = new Panel("Panel", hud, "center_block"), inv = new Panel("Panel", cb, "inventory"), ST = JSON.parse(process.env.STATE || "{}");
(ST.items || ["power_treads", "magic_wand", "wraith_band"]).forEach((n, i) => { new Panel("DOTAItemImage", new Panel("Panel", inv, "inventory_slot_" + i), "ItemImage").itemname = "item_" + n; });
const lf = new Panel("Panel", cb, "level_stats_frame"), ll = new Panel("Label", cb, "LevelLabel"); lf.AddClass("SkillUpgradable"); ll.text = String(ST.level || 7);
const bar = new Panel("Panel", new Panel("Panel", cb, "AbilitiesAndStatBranch"), "abilities"), lv = ST.abil || {};
const en = ST.enemies || ["phantom_assassin", "lion", "zuus", "pudge", "juggernaut"];
global.$ = sim.dollar(shop, loc); global.GameUI = { GetCursorPosition: () => [0, 0], IsMouseDown: () => false, IsKeyDown: () => false, IsShiftDown: () => false, SetMouseCallback() {}, CustomUIConfig: () => ({}) };
global.Game = { Time: () => sim.t, GetDOTATime: () => 60 * (ST.minute || 14), GetState: () => 5, IsGamePaused: () => false, GetPlayerIDsOnTeam: t => t === 2 ? [0, 1, 2, 3, 4] : [5, 6, 7, 8, 9], GetAllPlayerIDs: () => [], AddCommand() {}, CreateCustomKeyBind() {}, EmitSound() {} };
global.Players = { GetLocalPlayer: () => 0, GetPlayerHeroEntityIndex: () => 5, GetSelectedEntities: () => [], GetLocalPlayerPortraitUnit: () => 5, GetGold: () => ST.gold || 1240, GetTeam: () => 2, GetPlayerSelectedHero: p => p === 0 ? npc : p >= 5 ? "npc_dota_hero_" + en[p - 5] : "" };
global.Entities = { GetAllHeroEntities: () => [], GetUnitName: () => "", IsValidEntity: () => false, GetAbilityPoints: () => 0, GetItemInSlot: () => -1, GetNumBuffs: () => 0, GetAbilityByName: () => -1, GetAbility: () => -1, GetLevel: () => -1 }; global.Abilities = {}; global.Items = {}; global.Buffs = {};
let src = fs.readFileSync(S + "mod/D2PT Shop/files_uncompiled/panorama/scripts/d2pt_shop.js", "utf8").replace(/^"use strict";/, "").replace("http://127.0.0.1:27120", "http://127.0.0.1:" + port);
(async () => {
  (0, eval)(src); const D = global.D2PT;
  await sim.run(.4); D.pos = pos; await sim.run(8);
  const learned = {}; (D.seq || []).slice(0, (ST.level || 7) - 1).forEach(n => { learned[n] = (learned[n] || 0) + 1; });
  [...new Set(D.seq || [])].forEach((n, i) => { const a = new Panel("Panel", bar, "Ability" + i), im = new Panel("DOTAAbilityImage", new Panel("Panel", a, "AbilityButton"), "AbilityImage"); im.abilityname = n; const lc = new Panel("Panel", a, "AbilityLevelContainer"), l = lv[n] !== undefined ? lv[n] : learned[n] || 0, ult = D.seq[5] === n; for (let k = 0; k < (ult ? 3 : 4); k++) { const q = new Panel("Panel", lc, "LevelUp" + k); if (k < l) q.AddClass("active_level"); } });
  shop.AddClass("ShopOpen"); D.abPanels = null; await sim.run(20);
  if (style) { global.opNum = (path, box, cb) => cb(/^style/.test(path) ? +style : -1); global.d2ptStyle();   /* the real path: also redraws on a language change */ }
  console.log(sim.log.filter(l => /error|suggest|rendered|ERR/i.test(l)).slice(0, 12).join("\n"));
  await page(out, `<div id="stage" class="${[...shop.cls].join(" ")}" style="width:540px;height:836px">${html(wrap)}</div>`, fs.readFileSync(S + "mod/D2PT Shop/styling.css", "utf8")); process.exit(0);
})();

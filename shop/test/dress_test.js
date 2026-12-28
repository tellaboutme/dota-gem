// node test/dress_test.js <built script> [port of the shop service]: own colours arrive as a layout that empties our root in the middle of a match with the shop open
"use strict";
const fs = require("fs"), assert = require("assert"), { Panel, sim, loc } = require(__dirname + "/../../panel/preview/pano.js"), [, , js, port = "27120"] = process.argv, npc = "npc_dota_hero_antimage";
const stale = []; for (const k of ["AddClass", "RemoveClass", "SetHasClass", "BHasClass", "FindChild", "FindChildTraverse", "RemoveAndDeleteChildren", "BCreateChildren", "GetChildCount", "GetChild", "GetPositionWithinWindow"]) {
  const f = Panel.prototype[k]; Panel.prototype[k] = function (...a) { if (!this.ok) stale.push(k + " " + this.paneltype + "#" + this.id + "." + [...this.cls]); return f.apply(this, a); }; }
const hud = new Panel("DOTAHud", null, "Hud"), shop = new Panel("DOTAHUDShop", hud, "shop"), wrap = new Panel("Panel", shop, "D2PTWrap"); new Panel("Panel", wrap, "D2PTTabs"); new Panel("Panel", wrap, "D2PTPanel"); shop.AddClass("ShopOpen"); wrap.AddClass("D2PTWrap");
const orders = []; let down = false, cur = [0, 0], minute = 14; const box = new Panel("Panel", hud, "GlowHost");
global.$ = sim.dollar(shop, loc); global.GameUI = { GetCursorPosition: () => cur, IsMouseDown: () => down, IsKeyDown: () => false, IsShiftDown: () => false, SetMouseCallback() {} };
global.Game = { Time: () => sim.t, GetDOTATime: () => 60 * minute, GetState: () => 5, IsGamePaused: () => false, GetPlayerIDsOnTeam: t => t === 3 ? [5] : [0], GetAllPlayerIDs: () => [], EmitSound() {}, PrepareUnitOrders: o => orders.push(o.ShopItemName) };
global.Players = { GetLocalPlayer: () => 0, GetPlayerHeroEntityIndex: () => 5, GetSelectedEntities: () => [], GetLocalPlayerPortraitUnit: () => 5, GetGold: () => 9000 + Math.floor(sim.t), GetTeam: () => 2, GetPlayerSelectedHero: p => p === 0 ? npc : p === 5 ? "npc_dota_hero_riki" : "" };
global.Entities = { GetAllHeroEntities: () => [], GetUnitName: () => npc, IsValidEntity: () => true, GetAbilityPoints: () => 0, GetItemInSlot: () => -1, GetNumBuffs: () => 0, GetAbilityByName: () => -1, GetAbility: () => -1, GetLevel: () => 9 }; global.Abilities = {}; global.Items = {}; global.Buffs = {};
let style = 3, shade = "#abcdef";
(async () => {
  (0, eval)(fs.readFileSync(js, "utf8").replace(/^"use strict";/, "").replace("http://127.0.0.1:27120", "http://127.0.0.1:" + port).replace(/127\.0\.0\.1:27140/g, "127.0.0.1:9")); const D = global.D2PT;
  global.opNum = (u, b, cb) => cb(/^style/.test(u) ? style : -1); global.opShade = (q, b, cb) => { assert.equal(q, "c4"); cb(shade); };
  const load = Panel.prototype.BLoadLayout, asked = []; wrap.BLoadLayout = function (p) { asked.push(p); return load.call(this); };
  const look = () => { const n = {}; (function go(p) { p.kids.forEach(k => { n[k.paneltype] = (n[k.paneltype] || 0) + 1; go(k); }); })(wrap); return JSON.stringify(n); };
  await sim.run(12); assert(D.d && D.d.has, "no build came from the service"); assert.equal(wrap.kids.map(k => k.id).join(), "D2PTTabs,D2PTPanel");
  const before = look(), number = D.nonce; assert.equal(asked.length, 0);
  for (const [v, n] of [[7983, 7], [8983, 8], [803, 8], [9082, 9]]) {           // own colours, new own colours, a ready theme, own accent + Russian
    style = v; await sim.run(sim.t + 4); const kept = [...D.itemPanels.map(x => x.p), ...D.nodes.map(x => x.row), ...D.rows.map(x => x.row), ...D.cells, D.now];
    assert.equal(wrap.opOwn, n); assert(wrap.BHasClass("OPT" + Math.floor(v / 100) % 10) && wrap.BHasClass("OPA" + Math.floor(v / 10) % 10) && wrap.BHasClass("D2PTWrap")); assert.equal([...wrap.cls].filter(c => /^OP/.test(c)).length, 3);
    assert.equal(look(), before, "the page is not whole again at " + v); assert(kept.length > 20 && kept.every(p => p.ok), "a deleted panel is kept"); assert.equal(D.nonce, number, "loaded again for nothing");
    assert.equal(global.d2ptAccent(), v >= 1000 ? shade : global.OP_ACCENT[8][0]); global.d2ptGlow(box, true, "", ["0px", "2px"]); assert(box.FindChild("D2PTGlow").style.border.includes(global.d2ptAccent())); shade = "#12345" + n;
  }
  assert.deepEqual(asked.map(x => /shop(\d+)\.xml/.exec(x)[1]), ["7", "8", "9"]);
  const tab = wrap.FindChildTraverse("D2PTTabGuide"); tab.ev.onactivate(); assert(!shop.BHasClass("D2PTWide") && tab.BHasClass("Active")); wrap.FindChildTraverse("D2PTTabOurs").ev.onactivate(); assert(shop.BHasClass("D2PTWide"));
  const it = D.itemPanels.find(x => global.d2ptItemName(x.id) === "item_black_king_bar") || D.itemPanels[5]; D.itemPanels.forEach((x, i) => { x.p.GetPositionWithinWindow = () => ({ x: 200 * (i + 1), y: 9 }); }); const body = wrap.FindChildTraverse("D2PTBody"); body.actuallayoutheight = 600;
  const at = it.p.GetPositionWithinWindow(); cur = [at.x + 5, 700]; it.p.GetPositionWithinWindow = () => ({ x: at.x, y: 680 }); down = true; await sim.run(sim.t + .5); down = false; await sim.run(sim.t + .5); assert.equal(orders.length, 0, "an item scrolled out of sight was bought");
  it.p.GetPositionWithinWindow = () => ({ x: at.x, y: 9 }); cur = [at.x + 5, 12]; await new Promise(r => setTimeout(r, 150)); down = true; await sim.run(sim.t + .5); down = false; assert(orders.length > 0, "a click on a new item does nothing");
  const role = wrap.FindChildrenWithClassTraverse("D2PTSegBtn")[0]; role.ev.onactivate(); style = 10083; await sim.run(sim.t + 12); assert(D.nonce > number && D.d && D.d.has); assert.equal(wrap.opOwn, 10);      // colours change while a page is loading
  minute = 61; await sim.run(sim.t + 3); assert(D.rows[D.rows.length - 1].row.BHasClass("Now"), "after an hour the last stretch is still the present one");
  const bad = sim.log.concat((sim.sent || [])).filter(l => /TypeError|ERROR|live update error/.test(l) && !/status|hudmap/.test(l)); assert.deepEqual(bad, []); assert.deepEqual([...new Set(stale)], []);
  console.log("dress ok", before); process.exit(0);
})().catch(e => { console.log(e.message || e, stale.slice(0, 5), sim.log.filter(l => /ERROR|error/.test(l)).slice(0, 3).map(l => l.slice(0, 300))); process.exit(1); });

"use strict";
// D2PT Shop v3: Dota2ProTracker builds in the shop guide column, "Plus-style" one column, 460px.
//
// Channels (the main-client HUD cannot make web requests, but loads images from localhost):
//   * numbers come through image SIZES: /p.png?k=v2&i=N returns a (v%100+1) x (v/100+1) transparent PNG;
//   * debug messages go out as /log.png?m=...;
//   * everything visible is native: DOTAShopItem (buy/combine/drag/tooltip), DOTAAbilityImage, Labels.
// D2PT_ITEMS ({id: [name, cost, [components], recipeId]}) and D2PT_ABILS ({id: name}) are prepended
// by gen_tables.py.

var D2PT = {
  base: "http://127.0.0.1:27120",
  hero: null,
  pos: "auto",
  on: true,          // our panel (true) or the native guide (false)
  nonce: Date.now() % 1e8,      // not 0: the next match would ask for the same addresses, and the game or the service could answer with the old pictures
  d: null,           // parsed data
  startSet: 0,
  seq: [],           // ability names, D2PT skill order
  shopItemMode: null,
  logged: {},
  kept: {},          // HUD panels found so far
  itemPanels: []
};

// ------------------------------------------------------------------ basics
function d2ptCtx() { return $.GetContextPanel(); }
function d2ptFind(id) { return d2ptCtx().FindChildTraverse(id); }

// Panels of the game's HUD are looked for once: a search from the root walks thousands of panels, and the ticks below ask up to 40 times a second.
function d2ptKeep(key, find) {
  var p = D2PT.kept[key];
  return p && p.IsValid() ? p : (D2PT.kept[key] = find());
}
function d2ptGet(id) { return d2ptKeep(id, function () { return d2ptHud().FindChildTraverse(id); }); }

function d2ptHud() {
  return d2ptKeep("hud root", function () { var p = d2ptCtx(); while (p.GetParent()) p = p.GetParent(); return p; });
}

function d2ptShop() {
  return d2ptKeep("our shop", function () {
    var p = d2ptCtx();
    for (var q = p; q; q = q.GetParent()) if (q.paneltype === "DOTAHUDShop" || q.id === "shop") return q;
    return d2ptHud().FindChildTraverse("shop") || p;
  });
}

function d2ptDataBox() {
  var hud = d2ptHud(), box = d2ptGet("D2PTData");
  if (!box) {
    box = $.CreatePanel("Panel", hud, "D2PTData");
    box.style.width = "0px";
    box.style.height = "0px";
    box.style.overflow = "noclip";
    box.hittest = false;
    box.hittestchildren = false;
  }
  return box;
}

function d2ptLog(msg) {
  try { $.Msg("[D2PT] " + msg); } catch (e0) {}
  try {
    var img = $.CreatePanel("Image", d2ptDataBox(), "");
    img.SetImage(D2PT.base + "/log.png?m=" + encodeURIComponent(msg) + "&t=" + Game.Time() + "_" + Math.random());
    $.Schedule(5.0, function () { if (img.IsValid()) img.DeleteAsync(0); });
  } catch (e) {}
}

// Breadcrumb: console only (synchronous). If Dota crashes, the last "[D2PT] @" line in the dump's console
// tail (strings /tmp/dumps/crash_*.dmp) says which step of the mod was running.
function d2ptShown() { return D2PT.on && d2ptShop().BHasClass("ShopOpen"); }   // nothing in the column is drawn or measured while the shop is closed
function d2ptCrumb(step) { try { $.Msg("[D2PT] @" + step); } catch (e) {} }

function d2ptLogOnce(key, msg) {
  if (D2PT.logged[key]) return;
  D2PT.logged[key] = true;
  d2ptLog(msg);
}

// The local hero entity. GetPlayerHeroEntityIndex alone is not reliable in real matches (logs: purchases
// "NOTHING CHANGED", no skill hints), so candidates are validated: a real hero, owned by us, with our hero's
// name. Cached for 1 s once found.
function d2ptHeroEnt() {
  var now = Game.Time();
  if (D2PT.heroEntT !== undefined && Math.abs(now - D2PT.heroEntT) < 1) return D2PT.heroEntV;
  var pid = Players.GetLocalPlayer(), want = D2PT.hero || d2ptHero(), cands = [], tried = [];
  function add(e) { if (e !== undefined && e !== null && e >= 0 && cands.indexOf(e) < 0) cands.push(e); }
  try { add(Players.GetPlayerHeroEntityIndex(pid)); } catch (e1) {}
  try { (Players.GetSelectedEntities(pid) || []).forEach(add); } catch (e2) {}
  try { add(Players.GetLocalPlayerPortraitUnit()); } catch (e3) {}
  try { (Entities.GetAllHeroEntities() || []).forEach(add); } catch (e4) {}
  var best = -1;
  for (var i = 0; i < cands.length && best < 0; i++) {
    var nm = "?";
    try { nm = Entities.GetUnitName(cands[i]); } catch (ex) { nm = "THROW"; }
    tried.push(cands[i] + ":" + nm);
    if (want && nm === want) best = cands[i];
  }
  if (best < 0 && cands.length && pid >= 0) best = cands[0];   // name unreadable: trust the player's hero index
  D2PT.heroEntT = now;
  D2PT.heroEntV = best;
  if (D2PT.heroEntLog !== best + "|" + want) {
    D2PT.heroEntLog = best + "|" + want;
    d2ptLog("hero ent " + best + " want=" + want + " pid=" + pid + " cands=" + tried.join(","));
  }
  return best;
}

function d2ptHero() {
  var pid = Players.GetLocalPlayer();
  var name = Players.GetPlayerSelectedHero(pid);
  if (!name || name === "invalid index") {
    var ent = Players.GetPlayerHeroEntityIndex(pid);
    if (ent > 0 && Entities.IsValidEntity(ent)) name = Entities.GetUnitName(ent);
  }
  return name || "";
}

function d2ptT(ru, en) { return OPS.lang ? en : ru; }
function d2ptItem(id) { return D2PT_ITEMS[id] || null; }
function d2ptItemName(id) { var it = d2ptItem(id); return it ? it[0] : ""; }

function d2ptInt(n) {
  var s = String(Math.round(n));
  return s.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}
function d2ptPct(x, nd) { return (x * 100).toFixed(nd === undefined ? 1 : nd) + "%"; }

function d2ptWrClass(wr) {
  var base = D2PT.d && D2PT.d.wr ? D2PT.d.wr : 0.5;
  if (wr >= base + 0.03) return "WrGood";
  if (wr <= base - 0.03) return "WrBad";
  return "WrMid";
}

function d2ptIsInside(p, anc) {
  for (var q = p; q; q = q.GetParent()) if (q === anc) return true;
  return false;
}

// ------------------------------------------------------------------ panel factories
function d2ptP(parent, cls, id) {
  var p = $.CreatePanel("Panel", parent, id || "");
  if (cls) cls.split(" ").forEach(function (c) { if (c) p.AddClass(c); });
  return p;
}

function d2ptL(parent, text, cls) {
  var l = $.CreatePanel("Label", parent, "");
  if (cls) cls.split(" ").forEach(function (c) { if (c) l.AddClass(c); });
  l.text = text;
  return l;
}

function d2ptBtn(parent, text, cls, onClick, id) {
  var b = $.CreatePanel("Button", parent, id || "");
  b.AddClass("D2PTBtn");
  if (cls) cls.split(" ").forEach(function (c) { if (c) b.AddClass(c); });
  d2ptL(b, text, "D2PTBtnLabel");
  b.SetPanelEvent("onactivate", onClick);
  return b;
}

// Native shop item (left-click combine view, shift-click quickbuy, drag, tooltip); RMB buy is ours.
// abilityid = item id is what selects the item (itemname alone is ignored).
function d2ptShopItem(parent, id, cls) {
  var name = d2ptItemName(id);
  var p = null;
  if (D2PT.shopItemMode !== "fallback") {
    try {
      parent.BCreateChildren('<DOTAShopItem abilityid="' + id + '" itemname="' + name + '" />');
      p = parent.GetChild(parent.GetChildCount() - 1);
      if (p && p.paneltype !== "DOTAShopItem") p = null;
    } catch (e) { p = null; }
    if (!p) {
      try { p = $.CreatePanel("DOTAShopItem", parent, "", { abilityid: String(id), itemname: name }); } catch (e2) { p = null; }
    }
    if (p && !D2PT.logged.itemcheck) {
      var img = p.FindChildTraverse("ItemImage");
      var shown = img ? img.itemname : "?";
      d2ptLogOnce("itemcheck", "shop item " + name + " -> image " + shown);
      if (img && shown && shown !== name) { d2ptLog("native item shows wrong icon, switching to fallback"); D2PT.shopItemMode = "fallback"; }
      else D2PT.shopItemMode = "native";
      if (D2PT.shopItemMode === "fallback") { p.DeleteAsync(0); p = null; }
    }
  }
  if (!p) {
    p = $.CreatePanel("DOTAItemImage", parent, "");
    p.itemname = name;
    p.SetPanelEvent("onmouseover", function () { $.DispatchEvent("DOTAShowAbilityTooltip", p, name); });
    p.SetPanelEvent("onmouseout", function () { $.DispatchEvent("DOTAHideAbilityTooltip", p); });
  }
  if (cls) cls.split(" ").forEach(function (c) { if (c) p.AddClass(c); });
  D2PT.itemPanels.push({ id: id, p: p });     // RMB hit-test, owned dimming, stock hiding
  ["StockAmount", "SuggestionPct"].forEach(function (cid) {
    var c = p.FindChildTraverse(cid);
    if (c) { c.style.visibility = "collapse"; c.style.opacity = "0"; }
  });
  return p;
}

// ------------------------------------------------------------------ inventory & purchase
// stackable consumables: charges one purchase gives (the stack is ONE inventory item)
var D2PT_PACK = { item_tango: 3, item_clarity: 1, item_flask: 1, item_enchanted_mango: 1, item_faerie_fire: 1,
  item_ward_observer: 1, item_ward_sentry: 1, item_blood_grenade: 1, item_dust: 1, item_smoke_of_deceit: 1 };

function d2ptOwned() {
  var api = d2ptApiOwned();
  if (Object.keys(api).length) { D2PT.ownedSrc = "api"; return api; }
  var hud = {};
  try { hud = d2ptHudOwned(); } catch (e) { d2ptLogOnce("hudinv" + e, "hud inventory error " + e); }
  D2PT.ownedSrc = Object.keys(hud).length ? "hud" : "none";
  return hud;
}

function d2ptApiOwned() {
  var hero = d2ptHeroEnt(), owned = {};
  if (hero < 0) return owned;
  for (var s = 0; s < 21; s++) {
    var it = Entities.GetItemInSlot(hero, s);
    if (it && it > 0) {
      var n = Abilities.GetAbilityName(it);
      if (n === "item_ward_dispenser") {   // combined observer+sentry stack
        try {
          owned.item_ward_observer = (owned.item_ward_observer || 0) + Items.GetCurrentCharges(it);
          owned.item_ward_sentry = (owned.item_ward_sentry || 0) + Items.GetSecondaryCharges(it);
        } catch (e0) {}
        continue;
      }
      var per = D2PT_PACK[n];
      var cnt = 1;
      if (per) { try { cnt = Math.max(1, Math.ceil(Items.GetCurrentCharges(it) / per)); } catch (e) { cnt = 1; } }
      owned[n] = (owned[n] || 0) + cnt;
    }
  }
  try {
    for (var b = 0; b < Entities.GetNumBuffs(hero); b++) {
      var bn = Buffs.GetName(hero, Entities.GetBuff(hero, b));
      if (bn === "modifier_item_aghanims_shard") owned.item_aghanims_shard = (owned.item_aghanims_shard || 0) + 1;
      if (bn.indexOf("modifier_item_ultimate_scepter_consumed") === 0) {      // also ..._alchemist, his gift
        owned.item_ultimate_scepter = (owned.item_ultimate_scepter || 0) + 1; owned.item_ultimate_scepter_2 = 1; }
      if (bn === "modifier_item_moon_shard_consumed") owned.item_moon_shard = (owned.item_moon_shard || 0) + 1;
    }
  } catch (e) { d2ptLogOnce("buffs", "buff scan failed " + e); }
  return owned;
}

// ---- HUD fallbacks: in real matches the Entities API returned nothing for our hero (status logs),
// while the native HUD still shows everything. Read the HUD panels instead.
function d2ptScan(root, test, out, depth) {
  if (!root || depth > 40) return out;
  for (var i = 0; i < root.GetChildCount(); i++) {
    var c = root.GetChild(i);
    if (test(c)) out.push(c); else d2ptScan(c, test, out, depth + 1);
  }
  return out;
}

// Facts from the real-match logs (Entities.* answers nothing there, Players.* works) and Dota's own CSS
// (pak01 panorama/styles/hud/*.vcss_c):
//   level_stats_frame .SkillUpgradable = skill points free, .CanLevelStats = talent/stat point free;
//   DOTAAbilityPanel .could_level_up; pips #LevelUpN .active_level; talents #UpgradeN .BranchChosen;
//   #AghsStatusContainer .HasShard / .HasScepter; #LevelLabel = hero level.
function d2ptMine() {
  try {
    var idx = Players.GetPlayerHeroEntityIndex(Players.GetLocalPlayer());
    return !(idx >= 0) || Players.GetLocalPlayerPortraitUnit() === idx;
  } catch (e) { return true; }
}

function d2ptHudFlag(id, cls) {
  var p = d2ptGet(id);
  return !!p && p.BHasClass(cls);
}

function d2ptHudLevel() {
  var l = d2ptGet("LevelLabel");
  var v = l && l.text ? parseInt(l.text, 10) : NaN;
  return v > 0 ? v : -1;
}

// The ability-bar Aghanim status (not the scoreboard copies).
function d2ptAghs() {
  var root = d2ptGet("center_block") || d2ptHud();
  var a = root.FindChildTraverse("AghsStatusContainer");
  return a && !a.BHasClass("Scoreboard") ? a : null;
}

function d2ptHudSlots() {
  var now = Game.Time();
  if (D2PT.hudSlots && Math.abs(now - D2PT.hudSlotsT) < 10) return D2PT.hudSlots;
  var hud = d2ptHud(), shop = d2ptShop(), out = [];
  ["inventory", "stash", "inventory_neutral_slot_container"].forEach(function (id) {
    var root = hud.FindChildTraverse(id);
    if (root && !d2ptIsInside(root, shop)) d2ptScan(root, function (c) { return /^inventory_slot_\d+$|^inventory_neutral_slot$/.test(c.id); }, out, 0);
  });
  D2PT.hudSlots = out;
  D2PT.hudSlotsT = now;
  if (D2PT.hudSlotsLog !== out.length) { D2PT.hudSlotsLog = out.length; d2ptLog("hud inventory slots " + out.length); }
  return out;
}

function d2ptHudOwned() {
  if (!d2ptMine()) return D2PT.hudOwnedLast || {};     // bear / other unit selected: keep the hero's last view
  var owned = {};
  d2ptHudSlots().forEach(function (slot) {
    if (!slot.IsValid()) return;
    var img = slot.FindChildTraverse("ItemImage");
    var n = img ? (img.itemname || "") : "";
    if (n.indexOf("item_") !== 0) return;
    var cnt = 1, per = D2PT_PACK[n];
    if (per) {
      var lab = slot.FindChildTraverse("ItemCharges") || slot.FindChildTraverse("Charges") || slot.FindChildTraverse("ChargeCount");
      var ch = lab ? parseInt(lab.text, 10) : NaN;
      if (!(ch > 0)) {
        if (!D2PT.loggedSlot) {
          D2PT.loggedSlot = true;
          var kids = d2ptScan(slot, function (c) { return c.paneltype === "Label"; }, [], 0).map(function (c) { return c.id + "=" + c.text; });
          d2ptLog("hud slot labels (" + n + "): " + kids.join(","));
        }
      } else cnt = Math.max(1, Math.ceil(ch / per));
    }
    owned[n] = (owned[n] || 0) + cnt;
  });
  // consumed Shard / Scepter live on the hero, not in a slot; once seen, they stay (they can't be lost)
  var ag = d2ptAghs();
  if (ag && ag.BHasClass("HasShard")) D2PT.hasShard = D2PT.hero;
  if (ag && ag.BHasClass("HasScepter") && !owned.item_ultimate_scepter) owned.item_ultimate_scepter = 1;
  if (D2PT.hasShard === D2PT.hero) owned.item_aghanims_shard = 1;
  D2PT.hudOwnedLast = owned;
  return owned;
}

// Ability state from the ability bar: level pips + the native "could_level_up" class.
function d2ptHudAbilities() {
  if (!d2ptMine()) return D2PT.hudAbLast || {};
  var out = {};
  d2ptAbilityPanels().forEach(function (pi) {
    var panel = pi[0], img = pi[1];
    if (!panel.IsValid() || !img.abilityname) return;
    var lc = panel.FindChildTraverse("AbilityLevelContainer"), lvl = 0, max = 0;
    if (lc) for (var k = 0; k < lc.GetChildCount(); k++) { max++; if (lc.GetChild(k).BHasClass("active_level")) lvl++; }
    var ap = panel.FindChildTraverse("AbilityPanel") || panel;
    var can = panel.BHasClass("could_level_up") || ap.BHasClass("could_level_up") ||
      (panel.GetChildCount() && panel.GetChild(0).BHasClass("could_level_up"));
    out[img.abilityname] = { lvl: lvl, max: max, can: !!can };
  });
  D2PT.hudAbLast = out;
  return out;
}

// Enemy heroes from the top bar (hero portraits are there for both teams).
function d2ptHudEnemies(team) {
  var bar = d2ptHud().FindChildTraverse("topbar");
  if (!bar) return [];
  var out = [];
  d2ptScan(bar, function (c) { return c.paneltype === "DOTAHeroImage"; }, [], 0).forEach(function (hi) {
    var side = 0;
    for (var q = hi; q && q !== bar; q = q.GetParent()) {
      var id = (q.id || "").toLowerCase();
      if (id.indexOf("radiant") >= 0) { side = 2; break; }
      if (id.indexOf("dire") >= 0) { side = 3; break; }
    }
    var h = hi.heroname || "";
    if (h && h.indexOf("npc_dota_hero_") !== 0) h = "npc_dota_hero_" + h;
    if (side && side !== team && h && out.indexOf(h) < 0) out.push(h);
  });
  return out;
}

// Names you effectively have: owned items plus every component (recursively) of owned items.
// e.g. owning Manta Style counts Yasha (and its parts) as done.
function d2ptHave(owned) {
  var have = {};
  function add(name, depth) {
    have[name] = (have[name] || 0) + 1;
    if (depth > 6) return;
    var id = D2PT.byName ? D2PT.byName[name] : null;
    var it = id ? d2ptItem(id) : null;
    if (it) (it[2] || []).forEach(function (c) { var ci = d2ptItem(c); if (ci) add(ci[0], depth + 1); });
  }
  Object.keys(owned).forEach(function (n) { for (var k = 0; k < owned[n]; k++) add(n, 0); });
  return have;
}

function d2ptRemaining(id, owned) {
  var it = d2ptItem(id);
  if (!it) return 99999;
  if (owned[it[0]] > 0) { owned[it[0]]--; return 0; }
  var comps = it[2] || [];
  if (!comps.length) return it[1];
  var sum = 0;
  for (var i = 0; i < comps.length; i++) sum += d2ptRemaining(comps[i], owned);
  if (it[3]) sum += (d2ptItem(it[3]) || [0, 0])[1];
  return sum;
}

// Purchase orders only work for basic items (logs: quelling blade / morbid mask bought, phase boots / diffusal
// "nothing changed"). So a combined item is always bought as its missing components + recipe; the game
// assembles it. Parts we can't afford yet are skipped, the affordable ones are bought now.
function d2ptBuyParts(id, owned, gold, out) {
  var it = d2ptItem(id);
  if (!it) return;
  if (owned[it[0]] > 0) { owned[it[0]]--; return; }
  var comps = it[2] || [];
  if (!comps.length) {
    if (it[1] <= gold.v) { out.push(id); gold.v -= it[1]; }
    return;
  }
  for (var i = 0; i < comps.length; i++) d2ptBuyParts(comps[i], owned, gold, out);
  if (it[3]) d2ptBuyParts(it[3], owned, gold, out);
}

function d2ptBuy(id, n) {
  var it = d2ptItem(id);
  if (!it) return;
  var pid = Players.GetLocalPlayer(), before = Players.GetGold(pid), list = [];
  var owned = d2ptOwned(), gold = { v: before };
  var copies = Math.max(1, (n || 1) - (owned[it[0]] || 0));
  for (var c = 0; c < copies; c++) {
    owned[it[0]] = 0;                     // the clicked item itself is always bought anew (components still count)
    d2ptBuyParts(id, owned, gold, list);
  }
  if (!list.length) { Game.EmitSound("General.CastFail_NoMana"); return; }
  var hero = d2ptHeroEnt(), sig0 = JSON.stringify(d2ptOwned());
  list.forEach(function (x) {
    Game.PrepareUnitOrders({ OrderType: 16, UnitIndex: hero, AbilityIndex: x, ShopItemName: d2ptItemName(x), Queue: false, ShowEffects: false });
  });
  Game.EmitSound("General.Buy");
  $.Schedule(0.7, function () {
    var ok = JSON.stringify(d2ptOwned()) !== sig0;
    d2ptLog("buy " + it[0] + " [" + list.join(",") + "] hero=" + hero + " " + (ok ? "OK" : "NOTHING CHANGED") +
      " gold " + before + "->" + Players.GetGold(pid) + (ok ? "" : " inv=" + Object.keys(d2ptOwned()).join(",")));
  });
}

// ------------------------------------------------------------------ number channel
function d2ptUrl(i, retry) {
  return D2PT.base + "/p.png?k=v2&hero=" + encodeURIComponent(D2PT.hero) + "&pos=" + D2PT.pos +
    "&i=" + i + "&n=" + D2PT.nonce + (retry ? "&r=" + retry : "");
}

// Several matches read wrong sizes for up to a minute after the hero pick (296 came as 496): two ways to measure, switched after a bad read.
function d2ptReadValues(from, count, cb) {
  var box = d2ptDataBox(), tag = D2PT.nonce, imgs = [], t0 = Game.Time(), retries = 0;
  for (var i = 0; i < count; i++) {
    var img = $.CreatePanel("Image", box, "");
    img.hittest = false;
    img.SetImage(d2ptUrl(from + i));
    imgs.push(img);
  }
  function size(im) {
    if (D2PT.rawSize) return [Math.round(im.contentwidth), Math.round(im.contentheight)];
    var s = im.actualuiscale_x || 1;       // contentwidth is in units of the window: a picture 3 px wide is 2.13 in a window 768 px high; the layout sizes are rounded and cannot be used (20 bad reads in a row, 2026-12-24)
    return [Math.round(im.contentwidth / s), Math.round(im.contentheight / s)];
  }
  function done(vals) {
    imgs.forEach(function (x) { if (x.IsValid()) x.DeleteAsync(0); });
    cb(vals);
  }
  function poll() {
    if (tag !== D2PT.nonce) { done(null); return; }
    var vals = [], missing = [];
    for (var j = 0; j < imgs.length; j++) {
      var wh = size(imgs[j]);
      if (wh[0] > 0 && wh[1] > 0) vals.push((wh[0] - 1) + 100 * (wh[1] - 1));
      else { vals.push(-1); missing.push(j); }
    }
    if (!missing.length) {
      if (from === 0) { var m0 = imgs[1] || imgs[0]; D2PT.sizeDbg = [m0.contentwidth, m0.contentheight, m0.desiredlayoutwidth, m0.desiredlayoutheight, m0.actuallayoutwidth, m0.actuallayoutheight, m0.actualuiscale_x].join("/"); }
      done(vals); return;
    }
    var waited = Game.Time() - t0;
    if (waited > 6 * (retries + 1) && retries < 8) {
      retries++;
      missing.forEach(function (k) { imgs[k].SetImage(d2ptUrl(from + k, retries)); });
    }
    if (retries >= 8 && waited > 60) {
      d2ptLogOnce("readfail" + D2PT.nonce, "value read failed: " + missing.length + "/" + imgs.length + " missing");
      done(null);
      return;
    }
    $.Schedule(0.2, poll);
  }
  $.Schedule(0.2, poll);
}

function d2ptParse(v) {
  var i = 0;
  function n() { return v[i++]; }
  function take(k) { var a = v.slice(i, i + k); i += k; return a; }
  function items() {
    var out = [], k = n();
    for (var a = 0; a < k; a++) out.push({ id: n(), wr: n() / 1000, min: n() / 10, pr: n() / 1000 });
    return out;
  }
  var d = { ver: n(), pos: n(), ban: n() };
  d.saved = d.pos > 10;
  if (d.saved) d.pos -= 10;
  if (i >= v.length) return d;
  d.age = n();
  d.has = n();
  if (!d.has) return d;
  d.wr = n() / 1000;
  var hi = n(), lo = n();
  d.matches = hi * 10000 + lo;
  d.roles = [];
  for (var p = 1; p <= 5; p++) d.roles.push({ pos: p, share: n() / 1000, wr: n() / 1000 });
  d.starts = [];
  var ns = n();
  for (var s = 0; s < ns; s++) {
    var ids = take(n());
    d.starts.push({ ids: ids, wr: n() / 1000, count: n(), lane: (n() - 5000) / 10 });
  }
  d.core = items();
  d.sit = items();
  d.late = take(n());
  d.seq = take(n());
  d.seqWr = n() / 1000;
  d.seqCount = n();
  d.tal = [];
  var nt = n();
  for (var t = 0; t < nt; t++) d.tal.push({ lvl: n(), side: n(), aid: n(), pr: n() / 1000, wr: n() / 1000 });
  d.lvl = [];
  if (i < v.length) {
    var nl = n();
    for (var L = 0; L < nl; L++) {
      var row = [], k2 = n();
      for (var z2 = 0; z2 < k2; z2++) row.push({ aid: n(), share: n() / 1000 });
      d.lvl.push(row);
    }
  }
  d.pro = null;
  if (i < v.length) {
    var kp = n();
    if (kp) {
      d.pro = { ids: take(kp), count: n(), name: "" };
      var nl2 = n();
      if (nl2) {
        d.pro.name = take(nl2).map(function (c) { return String.fromCharCode(c); }).join("");
        d.pro.mmr = n(); d.pro.k = n(); d.pro.d = n(); d.pro.a = n(); d.pro.minutes = n();
        // names in exotic scripts/emoji don't survive the 0..9999 channel: hide them instead of showing "?r??"
        if ((d.pro.name.match(/\?/g) || []).length * 3 >= d.pro.name.length) d.pro.name = "";
      }
    }
  }
  d.src = 0;
  if (i < v.length) d.src = n();
  d.core.concat(d.sit).forEach(function (x) { x.lift = i < v.length ? (n() - 5000) / 1000 : 0; });
  d.pool = [];                             // rarer items people do buy on this hero, for the answers to the enemy draft
  if (i < v.length) for (var np = n(); np > 0; np--) { var po = { id: n() }, pw = n(); po.pr = Math.floor(pw / 100) / 100; po.wr = pw % 100 / 100; po.lift = (n() - 5000) / 1000; d.pool.push(po); }
  d.lateMin = {}; if (i < v.length) d.late.forEach(function (id) { d.lateMin[id] = n(); });
  d.pros = [];                             // whole builds of single pro games
  if (i < v.length) for (var ng = n(); ng > 0; ng--) {
    var g = { name: take(n()).map(function (c) { return String.fromCharCode(c); }).join("") }; g.won = n(); g.min = n(); g.kda = take(3).join("/"); g.items = [];
    for (var gi = n(); gi > 0; gi--) g.items.push({ id: n(), min: n() });
    d.pros.push(g);
  }
  return d;
}

// Leveled items (Dagon 1-5, Necronomicon 1-3, Diffusal 1-2, BoT 1-2) -> base item; Aghanim's Blessing stays separate.
var D2PT_BASE = null;
D2PT.byName = (function () { var m = {}; Object.keys(D2PT_ITEMS).forEach(function (k) { m[D2PT_ITEMS[k][0]] = +k; }); return m; })();
function d2ptBaseId(id) {
  if (!D2PT_BASE) {
    D2PT_BASE = {};
    var byName = {};
    Object.keys(D2PT_ITEMS).forEach(function (k) { byName[D2PT_ITEMS[k][0]] = +k; });
    Object.keys(D2PT_ITEMS).forEach(function (k) {
      var m = /^(item_.+)_(\d)$/.exec(D2PT_ITEMS[k][0]);
      if (m && byName[m[1]] && m[1].indexOf("ultimate_scepter") < 0 && m[1].indexOf("recipe") < 0) D2PT_BASE[k] = byName[m[1]];
    });
  }
  return D2PT_BASE[id] || id;
}

// Merge leveled variants: keep the first entry (best rank), drop later duplicates.
function d2ptDedupe(list) {
  var seen = {}, out = [];
  list.forEach(function (x) {
    var b = d2ptBaseId(x.id);
    if (seen[b]) return;
    seen[b] = true;
    x.id = b;
    out.push(x);
  });
  return out;
}

function d2ptPostProcess(d) {
  if (!d || !d.has) return d;
  // an item newer than this build of the mod has no name and no price here: leave it out, one such item used to stop the whole live update
  ["core", "sit", "pool"].forEach(function (k) { d[k] = d[k].filter(function (x) { return !!d2ptItem(x.id); }); });
  d.late = d.late.filter(d2ptItem); d.starts.forEach(function (s) { s.ids = s.ids.filter(d2ptItem); }); d.pros.forEach(function (g) { g.items = g.items.filter(function (x) { return !!d2ptItem(x.id); }); });
  d.core = d2ptDedupe(d.core);
  var coreIds = {};
  d.core.forEach(function (x) { coreIds[x.id] = true; });
  d.sit = d2ptDedupe(d.sit).filter(function (x) { return !coreIds[x.id]; });
  var seenLate = {};
  d.sit.forEach(function (x) { seenLate[x.id] = true; });
  Object.keys(coreIds).forEach(function (k) { seenLate[k] = true; });
  // late game: only what neither the core path nor the situational list already shows
  d.late = d.late.map(d2ptBaseId).filter(function (x) { if (seenLate[x]) return false; seenLate[x] = true; return true; });
  return d;
}

// ------------------------------------------------------------------ tabs / widening
/*STYLE*/
function d2ptStyle() {                  // theme and corners are chosen in the menu panel (Insert -> settings)
  opNum("style.png", d2ptDataBox(), function (v) {
    if (v < 0) return;
    var own = Math.floor(v / 10);         // the player's own colours are known only to the service; no answer = asked again next time
    if (v >= 1000 && (!D2PT.ownAc || D2PT.ownAc.k !== own)) opShade("c4", d2ptDataBox(), function (hex) { if (hex) D2PT.ownAc = { k: own, hex: hex }; });
    if (v === OPS.last) return;
    var w = d2ptFind("D2PTWrap"), old = OPS.lang, empty = opDress(w, v, "shop"); opStyleSet(w, v); d2ptLog("style=" + v);
    if (empty || OPS.lang !== old) d2ptBuild(w);
  });
}
// Everything inside our root, from nothing: at the start, in another language, and after own colours came as a new layout, which empties the root (also in a match with the shop open).
function d2ptBuild(w) {
  w.RemoveAndDeleteChildren();
  d2ptP(w, "D2PTTabs", "D2PTTabs"); d2ptP(w, "D2PTPanel", "D2PTPanel");
  d2ptBuildTabs(); d2ptApplyMode(); d2ptRender(D2PT.d);
  try { if (d2ptShown()) d2ptLiveUpdate(); } catch (e) { d2ptLogOnce("liveerr" + e, "live update error " + e); }      // what is owned shows at once, not half a second later
}
function d2ptStyleTick() {              // changed in the settings during a match: the shop and the glow follow, as the bar does
  d2ptStyle(); $.Schedule(3.0, d2ptStyleTick);
}
function d2ptFold() {                   // Valve's button that folds the guide stays in the corner of our page, which is as tall as what is in it and stands in the middle of the shop
  var b = d2ptShop().FindChildTraverse("GuidesButton"), w = d2ptFind("D2PTWrap"), k = b && b.actualuiscale_x || 1; if (!b || !w) return;
  var y = D2PT.on && w.actuallayoutheight > 0 ? Math.round((w.GetPositionWithinWindow().y - b.GetParent().GetPositionWithinWindow().y) / k) + 12 + "px" : null;
  if (y !== null && !/^-?\d+px$/.test(y) || y === D2PT.foldAt) return; D2PT.foldAt = b.style.marginTop = y;
}
function d2ptApplyMode() {
  d2ptShop().SetHasClass("D2PTWide", D2PT.on);
  var a = d2ptFind("D2PTTabOurs"), b = d2ptFind("D2PTTabGuide");
  if (a) a.SetHasClass("Active", D2PT.on);
  if (b) b.SetHasClass("Active", !D2PT.on);
}

function d2ptBuildTabs() {
  var bar = d2ptFind("D2PTTabs");
  if (!bar || bar.GetChildCount() > 0) return;
  d2ptBtn(bar, d2ptT("Билд", "Build"), "D2PTTab", function () { D2PT.on = true; d2ptApplyMode(); }, "D2PTTabOurs");
  d2ptBtn(bar, d2ptT("Гайд", "Guide"), "D2PTTab", function () { D2PT.on = false; d2ptApplyMode(); }, "D2PTTabGuide");
  var rf = $.CreatePanel("Button", bar, ""); rf.AddClass("D2PTTabIcon"); rf.SetPanelEvent("onactivate", function () { d2ptLoad(); });
  var ri = $.CreatePanel("Image", rf, ""); ri.SetImage("s2r://panorama/images/control_icons/refresh_psd.vtex"); ri.AddClass("D2PTRefresh");
}

// ------------------------------------------------------------------ rendering
// Our item under the cursor (shop open on our tab): exact hit, else the nearest one within 6 px.
function d2ptUnderCursor() {
  D2PT.hitN = 1;
  var cur = GameUI.GetCursorPosition();
  if (!cur || !D2PT.on || !d2ptShop().BHasClass("ShopOpen")) return null;
  var hud = d2ptHud(), best = null, bestD = 7, body = d2ptFind("D2PTBody"), bp = body && body.actuallayoutheight > 0 ? body.GetPositionWithinWindow() : null;
  var hid = !!bp && (cur[1] < bp.y || cur[1] > bp.y + body.actuallayoutheight);      // outside the page: items scrolled out of sight still have a place there
  (D2PT.itemPanels || []).forEach(function (ip) {
    if (!ip.id || !ip.p.IsValid() || !ip.p.IsSizeValid() || ip.p.actuallayoutwidth <= 0) return;
    for (var q = ip.p; q && q !== hud; q = q.GetParent()) if (!q.visible || (hid && q === body)) return;
    var pp = ip.p.GetPositionWithinWindow();
    if (!pp || isNaN(pp.x)) return;
    var dx = Math.max(pp.x - cur[0], 0, cur[0] - (pp.x + ip.p.actuallayoutwidth));
    var dy = Math.max(pp.y - cur[1], 0, cur[1] - (pp.y + ip.p.actuallayoutheight));
    if (dx + dy < bestD) { bestD = dx + dy; best = ip; }
  });
  if (!best) return null;
  D2PT.hitN = best.n || 1;
  return best.id;
}

// One RMB press = one purchase, whichever source (poll or mouse callback) sees it first.
function d2ptRmbPressed() {
  var now = Date.now();
  if (now - (D2PT.lastPress || 0) < 120) return !!D2PT.lastPressHit;
  D2PT.lastPress = now;
  var id = d2ptUnderCursor();
  D2PT.lastPressHit = !!id;
  if (!id) return false;
  if (!GameUI.IsShiftDown()) d2ptBuy(id, D2PT.hitN || 1);   // shift+click = native quickbuy, leave it
  return true;
}

function d2ptMouseTick() {
  var open = false;
  try {
    open = d2ptShown();
    var down = GameUI.IsMouseDown(1);
    if (open && D2PT.wasOpen && down && !D2PT.rmbDown) d2ptRmbPressed();      // a button held since before the shop opened (walking) is not a purchase
    D2PT.rmbDown = down; D2PT.wasOpen = open;
  } catch (e) { d2ptLogOnce("mouse" + e, "mouse tick error " + e); }
  $.Schedule(open ? 0.03 : 0.15, d2ptMouseTick);      // a click lasts 60 ms and more; the mouse callback sees most of them first
}

function d2ptSection(parent, title) {
  var r = d2ptP(parent, "D2PTSecRow");
  d2ptL(r, title, "D2PTSecTitle");
  d2ptP(r, "D2PTSecLine");
  return r;
}

function d2ptRenderHeader(panel, d) {
  var h = d2ptP(panel, "D2PTHeader");
  if (D2PT.hero) [["landscape", "D2PTArtWash"], ["portrait", "D2PTArt"]].forEach(function (a) {
    try { $.CreatePanel("DOTAHeroImage", h, "", { heroname: D2PT.hero, heroimagestyle: a[0] }).AddClass(a[1]); } catch (e) { d2ptLogOnce("heroimg", "hero image failed " + e); }
  });
  d2ptP(h, "D2PTArtSide"); d2ptP(h, "D2PTArtFloor");
  if (!D2PT.hero) { d2ptL(h, d2ptT("Жду выбора героя", "Waiting for the hero pick"), "D2PTHeroName"); return; }
  var col = d2ptP(h, "D2PTHeaderText");
  var nm = $.Localize("#" + D2PT.hero); d2ptL(col, nm, "D2PTHeroName" + (/^[\x20-\x7e]+$/.test(nm) ? " Black" : ""));      // the blackletter has no Cyrillic
  var sub = d2ptP(col, "D2PTRowFlow");
  var msg = null;
  if (d && d.has) {
    d2ptL(sub, d2ptPct(d.wr), "D2PTSubStrong " + d2ptWrClass(d.wr));
    d2ptL(sub, d2ptInt(d.matches) + (d.src === 5 ? d2ptT(" про-матчей", " pro matches") : d2ptT(" игр", " games") + (d.src === 5 ? "" : d.src ? " · " + [d2ptT("Рекрут–Страж", "Herald–Guardian"), d2ptT("Рыцарь–Герой", "Crusader–Archon"), d2ptT("Легенда–Властелин", "Legend–Ancient"), d2ptT("Божество–Титан", "Divine–Immortal")][d.src - 1] : " · D2PT")), "D2PTDim D2PTGames");
    if (d.matches < 300 && d.src !== 5) msg = d2ptT("мало игр", "few games");
    else if (d.age > 24 * 4) msg = d2ptT("данным ", "data ") + Math.round(d.age / 24) + d2ptT(" дн.", " d old");
  } else if (d && d.ban) msg = d2ptT("источник на паузе, ~", "source paused, ~") + d.ban + d2ptT(" мин", " min");
  else if (d && d.pos) msg = d2ptT("нет данных для роли ", "no data for position ") + d.pos;
  else msg = d2ptT("загружаю…", "loading…");
  if (msg) d2ptL(sub, msg, d && d.has ? "D2PTWarn" : "D2PTWarn Alone");
  var seg = d2ptP(h, "D2PTSeg");
  var cur = d && d.pos ? d.pos : 0;
  for (var p = 1; p <= 5; p++) {
    (function (pp) {
      var share = d && d.roles ? d.roles[pp - 1].share : 0;
      var b = d2ptBtn(seg, String(pp), "D2PTSegBtn", function () {
        // clicking the saved position again forgets it (back to the most popular one)
        D2PT.pos = (d && d.saved && pp === cur) ? "0" : String(pp);
        d2ptLoad();
      });
      b.SetHasClass("Active", pp === cur);
      b.SetHasClass("Saved", !!(d && d.saved && pp === cur));
      b.SetHasClass("Rare", !!(d && d.roles && share < 0.03));
      if (d && d.roles) {
        b.SetPanelEvent("onmouseover", function () {
          $.DispatchEvent("DOTAShowTextTooltip", b, d2ptT("Роль ", "Position ") + pp + ": " + d2ptPct(share, 0) + d2ptT(" игр, винрейт ", " of games, WR ") + d2ptPct(d.roles[pp - 1].wr) +
            (d.saved && pp === cur ? d2ptT("<br>Запомнена для героя. Клик вернёт самую частую.", "<br>Saved for this hero. Click to reset to the most popular.") : d2ptT("<br>Клик: выбрать и запомнить для героя.", "<br>Click to pick and remember for this hero.")));
        });
        b.SetPanelEvent("onmouseout", function () { $.DispatchEvent("DOTAHideTextTooltip", b); });
      }
    })(p);
  }
}

// The page follows the clock: one row per stretch of the game with its items.
var D2PT_PHASES = [{ t: "0–12", to: 12 }, { t: "12–25", to: 25 }, { t: "25–40", to: 40 }, { t: "40+", to: 1e9 }];
function d2ptTile(parent, it, main, big) {    // main = the usual path of the build; the others are bought less often and are smaller, unless they stand alone
  var c = d2ptP(parent, main || big ? "D2PTTile" : "D2PTTile Small");
  d2ptShopItem(d2ptP(c, "D2PTTileIcon"), it.id, main || big ? "D2PTItemL" : "D2PTItemM");
  var r = d2ptP(c, "D2PTTileRow"), sub = d2ptL(r, it.min ? Math.round(it.min) + "′" : "", "D2PTItemSub");
  if (main) D2PT.nodes.push({ id: it.id, row: c, sub: sub, min: it.min });
}
function d2ptRenderPhases(outer, d) {
  var box = d2ptP(outer, "D2PTTime"), page = d2ptP(box, "D2PTTimeRows"); D2PT.rows = []; D2PT.now = d2ptP(box, "D2PTNow");
  var used = {}, pool = {}, from = 0; D2PT.placed = {}; d.core.forEach(function (x) { used[x.id] = 1; }); d.pool.forEach(function (x) { pool[x.id] = x; });
  var late = d.late.filter(function (id) { return !used[id]; }).map(function (id) { var x = pool[id] || {}; return { id: id, min: (d.lateMin || {})[id] || 0, wr: x.wr || 0, lift: x.lift || 0, pr: x.pr || 0 }; });
  late = late.concat(d.sit.filter(function (x) { return !used[x.id] && d.late.indexOf(x.id) < 0; }));
  D2PT_PHASES.forEach(function (ph, k) {
    var start = from, here = function (x) { var m = x.min || 1e6; return m >= start && m < ph.to; }, byMin = function (a, b) { return a.min - b.min; };
    var core = d.core.filter(here).sort(byMin), opt = late.filter(here).sort(function (a, b) { return b.pr - a.pr; });
    var free = 382 - core.length * 60;
    opt = opt.slice(0, Math.max(0, Math.floor(free / (core.length ? 50 : 60)))).sort(byMin);      // rarer items only fill the line up, they never start another one
    opt.forEach(function (x) { D2PT.placed[x.id] = 1; });
    from = ph.to;
    if (!core.length && !opt.length && (k || !d.starts.length)) return;
    var row = d2ptP(page, "D2PTPh"), tm = d2ptP(row, "D2PTPhTime"), body = d2ptP(row, "D2PTPhBody"), n = core.length + opt.length;
    D2PT.rows.push({ row: row, from: start, to: ph.to, end: Math.min(60, ph.to) });
    d2ptL(tm, ph.t, "D2PTPhName");
    if (!k) d2ptRenderStart(body, d);
    if (n) {
      var line = d2ptP(body, "D2PTPhLine"), items = d2ptP(line, "D2PTPhItems");
      core.forEach(function (x) { d2ptTile(items, x, true); }); opt.forEach(function (x) { d2ptTile(items, x, false, !core.length); });
    }
  });
  if (d.tal.length) d2ptRenderTalents(d2ptP(outer, "D2PTPhTal"), d.tal);
}
function d2ptRenderSkills(page, d) {
  if (!d.seq.length) return;
  D2PT.seq = d.seq.map(function (x) { return D2PT_ABILS[x] || ""; });
  var strip = d2ptP(page, "D2PTStrip"); D2PT.cells = [];
  D2PT.seq.forEach(function (name, k) {
    var c = d2ptP(strip, "D2PTStripCell"); D2PT.cells.push(c); var ai = $.CreatePanel("DOTAAbilityImage", c, "");
    ai.abilityname = name; ai.AddClass("D2PTMatrixIcon");
    ai.SetPanelEvent("onmouseover", function () { $.DispatchEvent("DOTAShowAbilityTooltip", ai, name); });
    ai.SetPanelEvent("onmouseout", function () { $.DispatchEvent("DOTAHideAbilityTooltip", ai); });
    d2ptL(c, String(k + 1), "D2PTStripNum");
  });
}
function d2ptRenderTalents(box, list) {
  list.sort(function (a, b) { return a.lvl - b.lvl; }).forEach(function (t) {
    var row = d2ptP(box, list.length > 1 ? "D2PTTalRow Half" : "D2PTTalRow");
    d2ptL(row, String(t.lvl), "D2PTTalLvl");
    d2ptL(row, d2ptTalentName(t.aid) || (t.side === 0 ? d2ptT("левый", "left") : d2ptT("правый", "right")), "D2PTTalText");
    d2ptL(row, d2ptPct(t.pr, 0), "D2PTTalStat");
  });
}


function d2ptRenderStart(col, d) {
  if (!d.starts.length) return;
  if (D2PT.startSet < 0) D2PT.startSet = 0;      // the service puts the advised one first
  var set = d.starts[Math.min(D2PT.startSet, d.starts.length - 1)];
  var row = d2ptP(col, "D2PTStartRow");
  var icons = d2ptP(row, "D2PTStartIcons");
  var counts = {}, order = [];
  set.ids.forEach(function (x) { if (!counts[x]) order.push(x); counts[x] = (counts[x] || 0) + 1; });
  order.forEach(function (x) {
    var wrap = d2ptP(icons, "D2PTStackWrap");
    var sp = d2ptShopItem(wrap, x, "D2PTItemS");
    D2PT.itemPanels.forEach(function (ip) { if (ip.p === sp) ip.n = counts[x]; });
    if (counts[x] > 1) d2ptL(wrap, "×" + counts[x], "D2PTStackNum");
  });
  if (d.starts.length > 1) {
    for (var s = 0; s < d.starts.length; s++) {
      (function (k) {
        var b = d2ptBtn(row, String(k + 1), "D2PTMiniBtn", function () { D2PT.startSet = k; d2ptRender(D2PT.d); });
        b.SetHasClass("Active", k === D2PT.startSet);
      })(s);
    }
  }
}


// The most common complete purchase order, with the best player who played exactly it.
function d2ptRenderPro(col, d) {
  if (d.pros.length) {
    d2ptSection(col, d2ptT("Сборки про", "Pro builds"));
    d.pros.forEach(function (g) {
      var row = d2ptP(col, "D2PTProRow" + (g.won ? " Won" : "") + (g.items.length > 9 ? " Many" : "")); d2ptP(row, "D2PTProBar"); var who = d2ptP(row, "D2PTProTag");
      d2ptL(who, g.name || g.kda, "D2PTProName"); d2ptL(who, (g.name ? g.kda + " · " : "") + g.min + "′", "D2PTDim");
      g.items.forEach(function (x) { var c = d2ptP(row, "D2PTProCell"); d2ptShopItem(c, x.id, "D2PTItemS"); d2ptL(c, x.min + "′", "D2PTItemSub"); });
    });
    return;
  }
  if (!d.pro || !d.pro.ids.length) return;
  d2ptSection(col, d2ptT("Сборка про", "Pro build"));
  if (d.pro.mmr) {
    var who = d2ptP(col, "D2PTRowFlow D2PTProWho");
    if (d.pro.name) d2ptL(who, d.pro.name + "  ", "D2PTProName");
    d2ptL(who, d2ptInt(d.pro.mmr) + " MMR · " + d.pro.k + "/" + d.pro.d + "/" + d.pro.a, "D2PTDim D2PTGames");
  }
  var r = d2ptP(col, "D2PTRowWrap");
  var seen = {};
  d.pro.ids.forEach(function (x, k) {
    var id = d2ptBaseId(x);
    if (seen[id] && d2ptItem(id) && d2ptItem(id)[1] > 600) return;   // repeated big items are upgrades of the same slot
    seen[id] = true;
    var cell = d2ptP(r, "D2PTStackWrap");
    d2ptShopItem(cell, id, "D2PTItemS");
    d2ptL(cell, String(k + 1), "D2PTOrderNum");
  });
}

function d2ptRenderSituational() {      // drawn again when the enemy draft changes: an item is listed once, under the enemy or here
  var col = d2ptFind("D2PTSit"), d = D2PT.d, used = D2PT.counterIds || {}; if (!col || !d) return;
  col.RemoveAndDeleteChildren(); D2PT.itemPanels = D2PT.itemPanels.filter(function (ip) { return ip.p.IsValid(); });
  var list = d.sit.filter(function (x) { return !used[x.id] && !D2PT.placed[x.id]; }).slice(0, Object.keys(used).length ? 4 : 8); col.visible = !!list.length; if (!list.length) return;
  d2ptSection(col, d2ptT("По ситуации", "Situational"));
  var grid = d2ptP(col, "D2PTGrid");
  list.forEach(function (x) {
    var cell = d2ptP(grid, "D2PTCell");
    d2ptShopItem(cell, x.id, "D2PTItemM");
  });
}


function d2ptTalentName(aid) {
  var n = D2PT_ABILS[aid] || "";
  var t = n ? $.Localize("#DOTA_Tooltip_ability_" + n) : "", known = D2PT_TALENTS[aid] || "", nums = known.match(/[+-]?\d+(\.\d+)?/g) || [], k = 0;
  if (!t || t.charAt(0) === "#") return known;
  // the game leaves the values out ("+{s:bonus} Health", seen in a match as "+ Health"): put them back, or take the whole English line
  if (nums.length && (t.match(/\{[^}]*\}/g) || []).length === nums.length) t = t.replace(/([+\-–−—]?)\{[^}]*\}/g, function (m, sign) { var v = nums[k++]; return sign ? sign + v.replace(/^[+-]/, "") : v; });
  else if (nums.length && !/\d/.test(t)) return known;
  return t.replace(/\{[^}]*\}/g, "").replace(/\s+/g, " ").replace(/^([+-])\s+(?=\d)/, "$1").trim();
}



// Live state: dim owned items, highlight the next core item with gold still needed and timing vs pros.
function d2ptLiveUpdate() {
  var d = D2PT.d;
  if (!d || !d.has || !D2PT.itemPanels) return;
  var realOwned = d2ptOwned(), owned = d2ptHave(realOwned);
  var gold = Players.GetGold(Players.GetLocalPlayer());
  var minute = Math.floor(Game.GetDOTATime(false, false) / 60);
  // native stock counter ("10" on tango) is re-shown by the item itself: keep it hidden
  D2PT.itemPanels.forEach(function (ip) {
    if (!ip.p || !ip.p.IsValid()) return;
    if (!ip.hid || ip.hid.length < 2) ip.hid = ["StockAmount", "SuggestionPct"].map(function (cid) { return ip.p.FindChildTraverse(cid); }).filter(Boolean);      // looked for once: 44 items twice a second
    ip.hid.forEach(function (c) {
      if (c.IsValid() && c.visible) { c.style.visibility = "collapse"; c.style.opacity = "0"; c.text = ""; }
    });
  });
  var spent = 0, ab = d2ptHudAbilities(); Object.keys(ab).forEach(function (n) { if (D2PT.seq.indexOf(n) >= 0) spent += ab[n].lvl; });
  d2ptNow(Game.GetDOTATime(false, false) / 60);
  var sig = JSON.stringify(owned) + "|" + minute + "|" + spent;
  if (sig === D2PT.ownedSig) { if (gold !== D2PT.nextGold) d2ptNext(D2PT.nextNode, realOwned, gold, minute); return; }
  D2PT.ownedSig = sig;
  D2PT.itemPanels.forEach(function (ip) {
    if (!ip.p.IsValid()) return;
    var have = owned[d2ptItemName(ip.id)] || 0, need = ip.n || 1;
    ip.p.SetHasClass("D2PTOwned", have >= need);
    var fill = ip.p.FindChild("D2PTOwnFill");
    var part = have > 0 && have < need;
    if (part && !fill) {
      fill = $.CreatePanel("Panel", ip.p, "D2PTOwnFill");
      fill.hittest = false;
      fill.style.height = "100%";
      fill.style.horizontalAlign = "left";
      fill.style.verticalAlign = "top";
      fill.AddClass("D2PTOwnFill");
      fill.style.zIndex = "10";
    }
    if (fill) {
      fill.visible = part;
      if (part) fill.style.width = Math.round(100 * have / need) + "%";
    }
  });
  if (D2PT.cells && D2PT.cells.length && D2PT.cells[0].IsValid()) D2PT.cells[0].GetParent().visible = spent < D2PT.cells.length;
  (D2PT.cells || []).forEach(function (c, k) { if (c.IsValid()) { c.SetHasClass("Done", k < spent); c.SetHasClass("Now", k === spent); } });
  var left = JSON.parse(JSON.stringify(owned)), next = null, shod = D2PT_BOOTS.some(function (n) { return owned[n] > 0; });
  (D2PT.nodes || []).forEach(function (nd) {
    if (!nd.row.IsValid()) return;
    var nm = d2ptItemName(nd.id), have = left[nm] > 0;
    if (have) left[nm]--; else have = shod && D2PT_BOOTS.indexOf(nm) >= 0;      // other boots than the usual ones: nobody buys a second pair
    nd.row.SetHasClass("Owned", have);
    if (!have && !next && !d2ptPassed(nd, minute)) next = nd;
    nd.row.SetHasClass("Next", nd === next);
  });
  d2ptNext(next, realOwned, gold, minute);
}

// A cheap thing of a phase that is over is not bought any more: the bracers of minute 5 are not the next item at minute 21.
var D2PT_BOOTS = ["item_power_treads", "item_phase_boots", "item_arcane_boots", "item_tranquil_boots", "item_travel_boots"];
function d2ptPassed(nd, minute) {
  var ph = D2PT_PHASES.filter(function (p) { return (nd.min || 1e6) < p.to; })[0], it = d2ptItem(nd.id); return !!ph && minute >= ph.to && !!it && it[1] < 1500;
}

// The dot on the time line: where the game is now, between the phases as they stand on the page.
function d2ptNow(min) {
  var dot = D2PT.now; if (!dot || !dot.IsValid()) return;
  var y = 0, k = dot.actualuiscale_y || 1, at = -1;
  D2PT.rows.forEach(function (r) {
    var h = r.row.actuallayoutheight / k, past = min >= r.to, now = min >= r.from && !past;
    r.row.SetHasClass("Past", past); r.row.SetHasClass("Now", now);
    if (now) at = y + 14 + (h - 28) * Math.min(1, (min - r.from) / (r.end - r.from)); else if (past) at = y + h - 6;
    y += h;
  });
  dot.SetHasClass("On", at >= 0 && y > 0); at = Math.round(at); if (at >= 0 && at !== dot.at) { dot.at = at; dot.style.transform = "translateY(" + at + "px)"; }
}

// The next item of the build: its parts, and how much of its price is already there (parts owned + gold).
function d2ptNext(nd, owned, gold, minute) {
  D2PT.nextNode = nd; D2PT.nextGold = gold;
  var box = d2ptFind("D2PTNext"); if (!box) return;
  box.SetHasClass("On", !!nd); if (!nd) return;
  var it = d2ptItem(nd.id), need = d2ptRemaining(nd.id, JSON.parse(JSON.stringify(owned))) - gold;
  if (D2PT.nextId !== nd.id || !box.GetChildCount()) {
    D2PT.nextId = nd.id; box.RemoveAndDeleteChildren(); D2PT.itemPanels = D2PT.itemPanels.filter(function (ip) { return ip.p.IsValid() && !d2ptIsInside(ip.p, box); });
    d2ptShopItem(d2ptP(box, "D2PTNextPic"), nd.id, "D2PTItemXL");
    var col = d2ptP(box, "D2PTNextCol"), top = d2ptP(col, "D2PTNextTop"), tr = d2ptP(col, "D2PTNextBar"), parts = d2ptP(col, "D2PTNextParts");
    d2ptL(top, $.Localize("#DOTA_Tooltip_ability_" + it[0]), "D2PTNextName"); D2PT.nextUi = { min: d2ptL(top, "", "D2PTNextMin"), need: d2ptL(top, "", "D2PTNextNeed"), fill: d2ptP(tr, "D2PTNextFill"), parts: [] };
    (it[2] || []).concat(it[3] ? [it[3]] : []).forEach(function (c) { D2PT.nextUi.parts.push([c, d2ptShopItem(parts, c, "D2PTItemS")]); });
  }
  var ui = D2PT.nextUi, left = JSON.parse(JSON.stringify(owned));
  ui.min.text = nd.min ? Math.round(nd.min) + "′" : ""; ui.min.SetHasClass("Late", minute - Math.round(nd.min) >= 3);
  ui.need.text = need > 0 ? "−" + d2ptInt(need) : d2ptT("хватает", "ready"); box.SetHasClass("Ready", need <= 0);
  ui.fill.style.width = Math.round(100 * Math.max(0, Math.min(1, 1 - need / (it[1] || 1)))) + "%";
  ui.parts.forEach(function (p) { if (p[1].IsValid()) p[1].SetHasClass("Got", d2ptRemaining(p[0], left) === 0); });
}

function d2ptRender(d) {
  var panel = d2ptFind("D2PTPanel");
  if (!panel) return;
  panel.RemoveAndDeleteChildren();
  D2PT.itemPanels = []; D2PT.nodes = []; D2PT.rows = []; D2PT.cells = [];
  D2PT.now = D2PT.nextNode = D2PT.nextUi = D2PT.ownedSig = null;      // nothing may point at a deleted panel
  d2ptRenderHeader(panel, d);
  if (!d || !d.has) return;
  D2PT.nextId = 0; d2ptP(panel, "D2PTNextBox", "D2PTNext");
  var body = d2ptP(panel, "D2PTBody", "D2PTBody");
  var page = d2ptP(body, "D2PTPage"); if (D2PT.fresh !== D2PT.nonce) { D2PT.fresh = D2PT.nonce; panel.AddClass("Fresh"); $.Schedule(1, function () { if (panel.IsValid()) panel.RemoveClass("Fresh"); }); }
  d2ptRenderSkills(page, d);
  d2ptRenderPhases(page, d);
  var two = d2ptP(page, "D2PTPh D2PTTwo");
  d2ptP(two, "D2PTHalf", "D2PTSit");
  var cbox = d2ptP(two, "D2PTHalf", "D2PTCounters");
  D2PT.counterSig = null;
  try { d2ptRenderCounters(cbox); D2PT.counterSig = d2ptEnemies().join(",") + "|" + D2PT.nonce + "|" + d.pos; } catch (e) { cbox.visible = false; }
  d2ptRenderSituational();
  d2ptRenderPro(page, d);
  d2ptLogOnce("render" + D2PT.hero + d.pos, "rendered " + D2PT.hero + " pos=" + d.pos + " core=" + d.core.length +
    " sit=" + d.sit.length + " late=" + d.late.length + " seq=" + d.seq.length + " tal=" + d.tal.length + " items=" + D2PT.shopItemMode);
}

// ------------------------------------------------------------------ counter items vs. the enemy draft
// D2PT_ANSWERS (answers.py): {enemy hero: {item: 100 * log(how much more often pros buy it against this hero)}}. Final inventories hold no
// dust or sentries, so detection stays a rule.
var D2PT_INVIS = " riki bounty_hunter clinkz weaver nyx_assassin mirana invoker sand_king treant hoodwink ";

// Enemy heroes from every source the client exposes (player ids per team, player info, hero entities):
// a single API returned nothing in a real match, so the box never showed.
function d2ptEnemies() {
  var me = Players.GetLocalPlayer(), team = -1, out = [], src = [];
  try { team = Players.GetTeam(me); } catch (e1) {}
  if (team !== 2 && team !== 3) { try { team = Game.GetLocalPlayerInfo().player_team_id; } catch (e2) {} }
  if (team !== 2 && team !== 3) { var he = d2ptHeroEnt(); if (he >= 0) try { team = Entities.GetTeamNumber(he); } catch (e3) {} }
  var enemy = team === 2 ? 3 : team === 3 ? 2 : -1;
  function add(h, how) {
    if (h && h.indexOf("npc_dota_hero_") === 0 && h !== D2PT.hero && out.indexOf(h) < 0) { out.push(h); if (src.indexOf(how) < 0) src.push(how); }
  }
  if (enemy > 0) {
    try { (Game.GetPlayerIDsOnTeam(enemy) || []).forEach(function (pid) { add(Players.GetPlayerSelectedHero(pid), "team"); }); } catch (e4) {}
    try {
      (Game.GetAllPlayerIDs() || []).forEach(function (pid) {
        var inf = Game.GetPlayerInfo(pid);
        if (inf && inf.player_team_id === enemy) add(inf.player_selected_hero || Players.GetPlayerSelectedHero(pid), "info");
      });
    } catch (e5) {}
    try {
      (Entities.GetAllHeroEntities() || []).forEach(function (e) {
        if (Entities.IsRealHero(e) && Entities.GetTeamNumber(e) === enemy) add(Entities.GetUnitName(e), "ent");
      });
    } catch (e6) {}
  }
  if (!out.length && enemy > 0) { try { d2ptHudEnemies(enemy === 2 ? 3 : 2).forEach(function (h) { add(h, "topbar"); }); } catch (e7) { d2ptLogOnce("tb" + e7, "topbar error " + e7); } }
  var sig = team + ":" + out.join(",");
  if (D2PT.enemyLog !== sig) { D2PT.enemyLog = sig; d2ptLog("enemies team=" + team + " via " + (src.join("+") || "none") + ": " + out.join(",")); }
  return out;
}

// Only items people do buy on MY hero in this role; core items are left out, they are bought anyway.
function d2ptCounterPicks(enemies, support) {
  var score = {}, who = {}, d = D2PT.d || {}, core = {}, out = [];
  (d.core || []).forEach(function (x) { core[x.id] = 1; });
  (d.sit || []).concat(d.pool || []).forEach(function (x) {
    if (core[x.id]) return;
    var sum = 0, by = [];
    enemies.forEach(function (h) { var v = (D2PT_ANSWERS[h.replace("npc_dota_hero_", "")] || {})[x.id] || 0; sum += v; if (v >= 20) by.push([h, v]); });
    if (sum < 30 || !by.length) return;
    out.push({ id: x.id, score: sum * (0.5 + Math.min(0.5, x.pr * 4) + Math.max(-0.3, Math.min(0.3, x.lift * 5))),
      who: by.sort(function (a, b) { return b[1] - a[1]; }).map(function (a) { return a[0]; }) });
  });
  out = out.sort(function (a, b) { return b.score - a.score; });
  var inv = enemies.filter(function (h) { return D2PT_INVIS.indexOf(" " + h.replace("npc_dota_hero_", "") + " ") >= 0; });
  if (!inv.length) return out.slice(0, 4);
  var see = support ? ["item_dust", "item_ward_sentry"] : ["item_dust"];      // supports carry both, cores only dust
  return out.slice(0, 4 - see.length).concat(see.map(function (n) { return { id: D2PT.byName[n], score: 0, who: inv }; }));
}

function d2ptRenderCounters(box) {
  var d = D2PT.d;
  box.RemoveAndDeleteChildren();
  // forget the old counter items and re-run the owned dimming for the new ones
  D2PT.itemPanels = D2PT.itemPanels.filter(function (ip) { return ip.p.IsValid() && !d2ptIsInside(ip.p, box); });
  D2PT.ownedSig = null;
  var enemies = d2ptEnemies(); D2PT.counterIds = {};
  if (!d || !d.has || !enemies.length) { box.visible = false; return; }
  var picks = d2ptCounterPicks(enemies, d.pos >= 4);
  if (!picks.length) { box.visible = false; d2ptLogOnce("nopicks" + enemies.join(), "counters: no rule matches " + enemies.join(",")); return; }
  box.visible = true;
  d2ptSection(box, d2ptT("Против их пика", "Against their draft"));
  var grid = d2ptP(box, "D2PTGrid");
  picks.forEach(function (pk) {
    D2PT.counterIds[pk.id] = 1;
    var cell = d2ptP(grid, "D2PTCell");
    d2ptShopItem(cell, pk.id, "D2PTItemM");
    var heroes = d2ptP(cell, "D2PTCounterHeroes");
    pk.who.slice(0, 3).forEach(function (h) {
      var hi = $.CreatePanel("DOTAHeroImage", heroes, "", { heroname: h, heroimagestyle: "icon" });
      hi.AddClass("D2PTCounterHero");
    });
  });
}

function d2ptCountersTick() {
  try {
    var box = d2ptFind("D2PTCounters");
    if (box && D2PT.d && D2PT.d.has) {
      var sig = d2ptEnemies().join(",") + "|" + D2PT.nonce + "|" + D2PT.d.pos;
      if (sig !== D2PT.counterSig) { D2PT.counterSig = sig; d2ptRenderCounters(box); d2ptRenderSituational(); }
    }
  } catch (e) { d2ptLogOnce("cnt" + e, "counters error " + e); }
  $.Schedule(2.0, d2ptCountersTick);
}

// ------------------------------------------------------------------ load
function d2ptLoad() {
  if (!D2PT.hero) return;
  D2PT.nonce++;
  D2PT.d = null;
  D2PT.seq = [];
  D2PT.startSet = -1;
  d2ptRender(null);
  var tag = D2PT.nonce;
  d2ptReadValues(0, 2, function (c) {      // length and version first: a wrong read costs 2 pictures, not 300
    if (tag !== D2PT.nonce) return;
    if (c && c[0] > 0 && c[1] !== 2) {
      D2PT.badReads = (D2PT.badReads || 0) + 1;
      if (D2PT.badReads <= 6 || D2PT.badReads % 20 === 0) d2ptLog("bad read " + D2PT.badReads + " got " + c.join(",") + " raw=" + !!D2PT.rawSize + " state=" + Game.GetState() + " sizes=" + D2PT.sizeDbg);
      D2PT.rawSize = !D2PT.rawSize;
      $.Schedule(1.0, function () { if (tag === D2PT.nonce) d2ptLoad(); });
      return;
    }
    if (!c || c[0] <= 0 || c[0] > 2000) { d2ptLog("load: no stream length for " + D2PT.hero + " pos=" + D2PT.pos + " (" + (c ? c[0] : "read failed") + "), retry 3s"); $.Schedule(3.0, function () { if (tag === D2PT.nonce) d2ptLoad(); }); return; }
    d2ptReadValues(1, c[0], function (vals) {
      if (tag !== D2PT.nonce) return;
      if (!vals) { d2ptLog("load: value read failed, retry 15s"); $.Schedule(15.0, function () { if (tag === D2PT.nonce) d2ptLoad(); }); return; }
      var d = d2ptParse(vals);
      // sanity check: a bad read (e.g. a placeholder image) must never be rendered as data
      if (d.ver !== 2 || d.pos > 15 || (d.has && (d.wr <= 0 || d.wr >= 1 || d.matches <= 0 || !d.roles))) {
        d2ptLog("bad stream (ver=" + d.ver + " pos=" + d.pos + " n=" + vals.length + "), reloading");
        $.Schedule(1.0, function () { if (tag === D2PT.nonce) d2ptLoad(); });
        return;
      }
      d = d2ptPostProcess(d);
      if (D2PT.pos === "0") D2PT.pos = "auto";
      D2PT.d = d;
      d2ptRender(d);
      if (!d.has) {
        // banned / no data yet: try again later (the service answers from cache, it never hammers D2PT)
        // a role without games stays without games: asking every 2 seconds only made the page blink
        D2PT.tries = (D2PT.tries || 0) + 1;
        $.Schedule(d.ban || d.pos ? 60.0 : D2PT.tries < 10 ? 2.0 : 15.0, function () { if (tag === D2PT.nonce) d2ptLoad(); });
      } else D2PT.tries = 0;
    });
  });
}

// ------------------------------------------------------------------ skills & talents (native Dota Plus classes)

// The bar is not to be trusted about ultimates. Seen in a real match (Witch Doctor, 28.12.2026): "could_level_up" stays on after the first point, and from
// level 10 on one pip more is lit than was paid for. So the hero's level and the game's own rules decide: 6/12/18, other skills every second level.
var D2PT_ULTS = { ogre_magi_multicast: 1, kez_ravens_veil: 1, ogre_magi_dumb_luck: 0 }, D2PT_LATE = { meepo_divided_we_stand: [4, 7] };
function d2ptUlt(n) { return n in D2PT_ULTS ? !!D2PT_ULTS[n] : D2PT_SLOT[n] === 5; }
function d2ptCan(n, a, hl) {
  if (hl < 0) return a.can && a.lvl < a.max;
  var ult = d2ptUlt(n), r = D2PT_LATE[n] || [6, 6], top = ult ? 3 : a.max, cap = Math.min(top, ult ? Math.floor((hl - r[0]) / r[1]) + 1 : Math.ceil(hl / 2));
  var o = D2PT.over, k = n + "?";
  if (!o || o.hero !== D2PT.hero || hl < o.hl) o = D2PT.over = { hero: D2PT.hero };
  o.hl = hl;
  if (a.lvl - cap <= (o[n] || 0)) o[k] = 0;                                      // more pips than the level allows, for a second: those are a gift, not points
  else if (!o[k]) o[k] = Game.Time();
  else if (Game.Time() - o[k] >= 1) { o[n] = a.lvl - cap; o[k] = 0; d2ptLog("extra pips " + n + " " + o[n] + " at level " + hl); }
  a.lvl -= o[n] || 0;
  return a.lvl < cap;
}

// name -> {lvl, can, ult}; API first, the ability bar when the API sees no points.
function d2ptAbState() {
  var hero = d2ptHeroEnt(), st = {}, pts = false, src = "none";
  if (hero >= 0) {
    try {
      pts = Entities.GetAbilityPoints(hero) > 0;
      D2PT.seq.forEach(function (n) {
        if (!n || st[n]) return;
        var ab = Entities.GetAbilityByName(hero, n);
        if (ab >= 0) st[n] = { lvl: Abilities.GetLevel(ab), can: d2ptCanUpgrade(hero, ab), ult: Abilities.GetAbilityType(ab) === 1 };
      });
      if (Object.keys(st).length) src = "api";
    } catch (e) { st = {}; }
  }
  if (!pts) {
    var mine = d2ptMine(), hs = mine ? d2ptHudAbilities() : {}, any = mine && d2ptHudFlag("level_stats_frame", "SkillUpgradable"), hl = d2ptHudLevel();      // the bar and the level belong to whoever is selected
    Object.keys(hs).forEach(function (n) { hs[n].can = d2ptCan(n, hs[n], hl); if (hl < 0 && hs[n].can) any = true; });
    if (any || src === "none") {
      st = {};
      Object.keys(hs).forEach(function (n) { st[n] = { lvl: hs[n].lvl, can: hs[n].can, ult: d2ptUlt(n) }; });
      pts = any;
      src = "hud";
    }
  }
  D2PT.abSrc = src;
  return { st: st, pts: pts };
}

function d2ptSuggest() {
  if (!D2PT.seq.length) return null;
  var a = d2ptAbState(), st = a.st;
  if (!a.pts) return null;
  function ok(n) { return !!st[n] && st[n].can; }
  // 1) follow the D2PT order level by level
  var need = {}, order = [];
  for (var i = 0; i < D2PT.seq.length; i++) {
    var n = D2PT.seq[i];
    if (!n) continue;
    need[n] = (need[n] || 0) + 1;
    if (order.indexOf(n) < 0) order.push(n);
    if (st[n] && st[n].lvl < need[n] && ok(n)) { D2PT.suggestIdx = i; return n; }
  }
  // 2) after the listed levels: a talent if one is due (the tree handles its own glow), else ult, then maxing order
  D2PT.suggestIdx = -1;
  if (d2ptDueTalent()) return null;
  for (var k = 0; k < order.length; k++) if (st[order[k]] && st[order[k]].ult && ok(order[k])) return order[k];
  var counts = {};
  D2PT.seq.forEach(function (x) { counts[x] = (counts[x] || 0) + 1; });
  var pri = order.slice().sort(function (x, y) { return counts[y] - counts[x]; });
  for (var j = 0; j < pri.length; j++) if (ok(pri[j])) return pri[j];
  return null;
}

function d2ptCanUpgrade(hero, ab) {
  // not Abilities.CanAbilityBeUpgraded: it wants a second argument nobody documents and only threw errors
  var lvl = Abilities.GetLevel(ab), max = Abilities.GetMaxLevel(ab);
  if (lvl >= max) return false;
  var req = 0;
  try { req = Abilities.GetHeroLevelRequiredToUpgrade(ab); } catch (e2) { req = 0; }
  return Entities.GetLevel(hero) >= req;
}

// Talents are listed as 4 consecutive pairs (10/15/20/25): true if the other talent of the pair is learned.
function d2ptTierTaken(hero, name) {
  var tal = [];
  for (var i = 0; i < 40; i++) {
    var ab = Entities.GetAbility(hero, i);
    if (ab === undefined || ab < 0) continue;
    var n = Abilities.GetAbilityName(ab);
    if (n && n.indexOf("special_bonus_") === 0 && n !== "special_bonus_attributes") tal.push([n, ab]);
  }
  for (var k = 0; k < tal.length; k++)
    if (tal[k][0] === name) { var o = tal[k ^ 1]; return !!o && Abilities.GetLevel(o[1]) > 0; }
  return false;
}

// The recommended talent that can be taken right now (hero level reached, not learned yet).
function d2ptDueTalent() {
  if (!D2PT.d || !D2PT.d.tal) return null;
  var hero = d2ptHeroEnt(), lvl = -1, pts = false, api = false;
  try {
    if (hero >= 0) { lvl = Entities.GetLevel(hero); pts = Entities.GetAbilityPoints(hero) > 0; api = lvl > 0; }
  } catch (e) { api = false; }
  if (!api || !pts) {
    // HUD: level frame .CanLevelStats = a talent can be learned now; #UpgradeN .BranchChosen = learned
    if (!d2ptMine() || !d2ptHudFlag("level_stats_frame", "CanLevelStats")) return null;
    if (!api) lvl = d2ptHudLevel();
    var tiers = D2PT.d.tal.slice().sort(function (x, y) { return x.lvl - y.lvl; });
    for (var t2 = 0; t2 < tiers.length; t2++) {
      var tt = tiers[t2];
      if (lvl > 0 && lvl < tt.lvl) continue;
      var n0 = d2ptTalentN(tt), pair = n0 % 2 ? n0 + 1 : n0 - 1;
      var a0 = d2ptUpgradePanel(n0), a1 = d2ptUpgradePanel(pair);
      if ((a0 && a0.BHasClass("BranchChosen")) || (a1 && a1.BHasClass("BranchChosen"))) continue;
      return tt;
    }
    return null;
  }
  for (var i = 0; i < D2PT.d.tal.length; i++) {
    var t = D2PT.d.tal[i];
    if (lvl < t.lvl) continue;
    var name = D2PT_ABILS[t.aid];
    var ab = name ? Entities.GetAbilityByName(hero, name) : -1;
    if (ab < 0 || Abilities.GetLevel(ab) > 0 || d2ptTierTaken(hero, name)) continue;
    return t;
  }
  return null;
}

function d2ptTalentN(t) { return ((t.lvl - 10) / 5) * 2 + (t.side === 0 ? 2 : 1); }
function d2ptUpgradePanel(n) {
  return d2ptKeep("Upgrade" + n, function () { var dlg = d2ptGet("statbranchdialog"); return dlg ? dlg.FindChildTraverse("Upgrade" + n) : null; });
}

// [abilityPanel, AbilityImage] pairs of the LOCAL hero's ability bar.
// Note: the HUD has two #abilities lists (query unit + main bar); the main one lives in #AbilitiesAndStatBranch.
function d2ptAbilityPanels() {
  var now = Game.Time();
  if (D2PT.abPanels && D2PT.abPanels.length && now - (D2PT.abPanelsT || 0) < 5) return D2PT.abPanels;
  var out = [];
  var bar = d2ptGet("AbilitiesAndStatBranch");
  var abl = bar ? bar.FindChildTraverse("abilities") : null;
  function walk(p, depth) {
    if (!p || depth > 3) return;
    for (var i = 0; i < p.GetChildCount(); i++) {
      var ch = p.GetChild(i);
      var img = ch.FindChildTraverse("AbilityImage");
      if (img && /^Ability\d+$/.test(ch.id)) out.push([ch, img]);
      else walk(ch, depth + 1);
    }
  }
  walk(abl, 0);
  D2PT.abPanels = out;
  D2PT.abPanelsT = now;
  if (D2PT.abPanelsLogged !== out.length) {
    D2PT.abPanelsLogged = out.length;
    d2ptLog("ability bar: " + (abl ? "found" : "MISSING") + ", panels=" + out.length + " [" + out.map(function (x) { return x[1].abilityname; }).join(",") + "]");
  }
  return out;
}

// Share of pros taking ability `name` at level index idx (0-based), from per-level stats if the service sent them.
function d2ptLevelPct(idx, name) {
  var d = D2PT.d;
  if (!d || !d.lvl || !d.lvl[idx]) return null;
  var row = d.lvl[idx];
  for (var i = 0; i < row.length; i++) if (D2PT_ABILS[row[i].aid] === name) return row[i].share;
  return null;
}

function d2ptAccent() {                // the glow sits in the HUD, outside our stylesheet, so it takes the theme colour by hand
  var v = Math.max(0, OPS.last), own = D2PT.ownAc;
  if (v >= 1000 && own && own.k === Math.floor(v / 10)) return own.hex;
  return (OP_ACCENT[Math.floor(v / 100) % 10] || OP_ACCENT[0])[Math.floor(v / 10) % 10] || OP_ACCENT[0][0];
}

// Our own highlight inside a HUD panel (the engine never touches panels it doesn't know).
// shape: where the visible edge of the thing lies, [margin, corners]: the frame of an ability starts 3-4 px inside its panel (measured on a photo of the game), the tree is a circle.
function d2ptGlow(host, on, pctText, shape) {
  if (!host || !host.IsValid()) return;
  var g = host.FindChild("D2PTGlow");
  if (!on) { if (g) g.visible = false; return; }
  if (!g) {
    g = $.CreatePanel("Panel", host, "D2PTGlow");
    g.hittest = false;
    var st = g.style;
    st.width = "100%";
    st.height = "100%";
    st.margin = shape[0];
    st.borderRadius = shape[1];
    var l = $.CreatePanel("Label", g, "D2PTGlowPct");
    l.hittest = false;
    l.style.horizontalAlign = "center";
    l.style.verticalAlign = "top";
    l.style.marginTop = "1px";
    l.style.fontSize = "13px";
    l.style.fontWeight = "bold";
    l.style.color = "#ffffff";
    l.style.textShadow = "0px 0px 4px 3.0 #000000";
  }
  var ac = d2ptAccent();
  if (g.d2ptAc !== ac) {                 // also later: the theme arrives after the first glow, and it can be changed in a match
    g.d2ptAc = ac; g.style.border = "2px solid " + ac; g.style.boxShadow = "hollow " + ac + "aa 0px 0px 8px 0px";
  }
  g.visible = true;
  var lab = g.FindChild("D2PTGlowPct");
  if (lab) { lab.text = pctText || ""; lab.visible = !!pctText; }
}

// Highlight our suggestion (ability by D2PT order, talent when due) with our own overlay + percent.
function d2ptSkillTick() {
  var want = null;
  try { want = d2ptSuggest(); } catch (e) { d2ptLogOnce("sugg" + e, "suggest error " + e + " " + (e.stack || "")); }
  try {
    d2ptAbilityPanels().forEach(function (pi) {
      var panel = pi[0], img = pi[1];
      if (!panel.IsValid()) return;
      var on = !!want && img.abilityname === want;
      var share = on ? d2ptLevelPct(D2PT.suggestIdx, want) : null;
      // the icon's own parent: the overlay sits exactly on the visible icon
      var host = (img.GetParent && img.GetParent()) || panel.FindChildTraverse("ButtonSize") || panel;
      var pct = share !== null && share !== undefined ? Math.round(share * 100) + "%" : "";
      d2ptGlow(host, on, pct, ["2px", "3px"]);
      panel.SetHasClass("D2PTOwnHint", !!want);   // hides the guide's or Dota Plus's own hint: the game keeps switching its classes, two hints at once blink
      if (on && D2PT.glowLog !== want) {
        D2PT.glowLog = want;
        d2ptLog("glow " + want + " host=" + host.id + " " + host.actuallayoutwidth + "x" + host.actuallayoutheight + " vis=" + host.visible +
          " overlay=" + !!panel.FindChildTraverse("RecommendedUpgradeOverlay"));
      }
    });
    if (want && D2PT.lastWant !== want + D2PT.suggestIdx) {
      D2PT.lastWant = want + D2PT.suggestIdx;
      d2ptLog("skill suggest " + want + " step=" + D2PT.suggestIdx);
    }
  } catch (e1) { d2ptLogOnce("skillerr" + e1, "skill highlight error " + e1 + " " + (e1.stack || "")); }
  try {
    var due = d2ptDueTalent();
    var dueN = due ? d2ptTalentN(due) : -1;
    for (var n = 1; n <= 8; n++) {
      var b = d2ptUpgradePanel(n);
      if (b) { d2ptGlow(b, n === dueN, n === dueN ? Math.round(due.pr * 100) + "%" : "", ["0px", "2px"]); b.SetHasClass("D2PTOwnHint", !!due); }
    }
    var tree = d2ptKeep("tree", function () { var t = d2ptGet("AbilitiesAndStatBranch"); return t ? t.FindChildTraverse("StatBranch") : null; });
    if (tree) d2ptGlow(tree, !!due, "", ["8px", "50%"]);      // its ball is 54 px in a panel of 74; the picture inside has a mask that would cut the frame
    var frame = d2ptGet("level_stats_frame"); if (frame) frame.SetHasClass("D2PTOwnHint", !!due);      // the game's own orange square around the tree
    if (due && D2PT.lastDue !== dueN) {
      D2PT.lastDue = dueN;
      d2ptLog("talent suggest lvl " + due.lvl + " Upgrade" + dueN + " dialog=" + !!d2ptGet("statbranchdialog") + " tree=" + !!tree);
    }
  } catch (e2) { d2ptLogOnce("talerr" + e2, "talent highlight error " + e2 + " " + (e2.stack || "")); }
  $.Schedule(0.25, d2ptSkillTick);
}

function d2ptLiveTick() {
  try { if (d2ptShop().BHasClass("ShopOpen")) d2ptFold(); } catch (e1) { d2ptLogOnce("fold" + e1, "fold error " + e1); }
  try { if (d2ptShown()) d2ptLiveUpdate(); } catch (e2) { d2ptLogOnce("liveerr" + e2, "live update error " + e2); }
  $.Schedule(0.5, d2ptLiveTick);
}

// ------------------------------------------------------------------ status log
// Every 5 s a snapshot of each feature with the REASON it shows nothing; logged when it changes
// (gold/time excluded) and in full every 2 min. Read it after a match: grep "MOD status".
function d2ptStatus() {
  if (!D2PT.hero) return;
  var r = {}, n = 0;
  function t(key, fn) { try { r[key] = fn(); } catch (e) { r[key] = "THROWS " + e; } }
  var hero = -1;
  t("state", function () { return Game.GetState() + (Game.IsGamePaused() ? "/paused" : ""); });
  t("hero", function () { return (D2PT.hero || "none") + " ent=" + (hero = d2ptHeroEnt()) + " pid=" + Players.GetLocalPlayer() +
    " portrait=" + Players.GetLocalPlayerPortraitUnit() + " idx=" + Players.GetPlayerHeroEntityIndex(Players.GetLocalPlayer()); });
  t("data", function () {
    var d = D2PT.d;
    if (!D2PT.hero) return "no hero picked yet";
    if (!d) return "loading (nonce " + D2PT.nonce + ")";
    if (!d.has) return d.ban ? "rate limited " + d.ban + " min" : "no data for pos " + d.pos;
    return "pos " + d.pos + " core " + d.core.length + " sit " + d.sit.length + " seq " + d.seq.length;
  });
  t("shop", function () { return (d2ptShop().BHasClass("ShopOpen") ? "open" : "closed") + " tab=" + (D2PT.on ? "d2pt" : "guide") + " mode=" + D2PT.shopItemMode; });
  t("items", function () {
    var valid = (D2PT.itemPanels || []).filter(function (ip) { return ip.p.IsValid(); });
    var dim = valid.filter(function (ip) { return ip.p.BHasClass("D2PTOwned"); }).length;
    return valid.length + " panels, " + dim + " dimmed";
  });
  t("owned", function () {
    var o = d2ptOwned(), k = Object.keys(o);
    return D2PT.ownedSrc + ": " + (k.length ? k.map(function (x) { return x.replace("item_", "") + (o[x] > 1 ? "x" + o[x] : ""); }).join(",") :
      "EMPTY (hud slots " + d2ptHudSlots().length + ")");
  });
  t("skills", function () {
    if (!D2PT.seq.length) return "no D2PT skill order";
    var want = d2ptSuggest(), a = d2ptAbState(), names = Object.keys(a.st);
    return "src " + D2PT.abSrc + " pts " + a.pts + " bar " + d2ptAbilityPanels().length + " [" +
      names.map(function (n) { return n.replace(/^[a-z_]*?_/, "") + ":" + a.st[n].lvl + (a.st[n].can ? "+" : "") + (a.st[n].ult ? "u" : ""); }).join(" ") +
      "] suggest " + (want || (a.pts ? (d2ptDueTalent() ? "talent" : "NONE although points") : "none (no points)"));
  });
  t("api", function () {   // raw API answers for our hero index: tells WHY the API path fails
    var idx = Players.GetPlayerHeroEntityIndex(Players.GetLocalPlayer()), q = [];
    if (!(idx >= 0) || !D2PT.hero) return "skipped (idx " + idx + ")";
    function a(nm, fn) { try { q.push(nm + "=" + fn()); } catch (e) { q.push(nm + "!" + e); } }
    a("valid", function () { return Entities.IsValidEntity(idx); });
    a("real", function () { return Entities.IsRealHero(idx); });
    a("name", function () { return Entities.GetUnitName(idx); });
    a("owner", function () { return Entities.GetPlayerOwnerID(idx); });
    a("lvl", function () { return Entities.GetLevel(idx); });
    a("pts", function () { return Entities.GetAbilityPoints(idx); });
    a("slot0", function () { var it = Entities.GetItemInSlot(idx, 0); return it + "/" + (it > 0 ? Abilities.GetAbilityName(it) : ""); });
    a("ab0", function () { var ab = Entities.GetAbility(idx, 0); return ab + "/" + (ab >= 0 ? Abilities.GetAbilityName(ab) + "@" + Abilities.GetLevel(ab) : ""); });
    a("byname", function () { var n0 = D2PT.seq[0]; var ab = n0 ? Entities.GetAbilityByName(idx, n0) : -2; return n0 + "=" + ab; });
    a("heroes", function () { return (Entities.GetAllHeroEntities() || []).length; });
    a("ids2", function () { return (Game.GetPlayerIDsOnTeam(2) || []).join(","); });
    a("ids3", function () { return (Game.GetPlayerIDsOnTeam(3) || []).join(","); });
    a("sel", function () { var r = []; for (var k = 0; k < 10; k++) r.push(Players.GetPlayerSelectedHero(k)); return r.join(","); });
    return "idx " + idx + " " + q.join(" ");
  });
  t("flags", function () {
    var ag = d2ptAghs(), lf = d2ptHud().FindChildTraverse("level_stats_frame");
    return "mine=" + d2ptMine() + " lvl=" + d2ptHudLevel() + " frame=" + (lf ? ["SkillUpgradable", "CanLevelStats"].filter(function (c) { return lf.BHasClass(c); }).join("+") || "-" : "none") +
      " aghs=" + (ag ? ["HasShard", "HasScepter"].filter(function (c) { return ag.BHasClass(c); }).join("+") || "-" : "missing");
  });
  t("talent", function () { var d = d2ptDueTalent(); return d ? "due lvl " + d.lvl + " side " + d.side : "none due"; });
  t("counters", function () {
    var box = d2ptFind("D2PTCounters"), en = d2ptEnemies();
    if (!box) return "no box (no data rendered)";
    if (!en.length) return "HIDDEN: no enemies found (team " + Players.GetTeam(Players.GetLocalPlayer()) + ")";
    var pk = D2PT.d && D2PT.d.has ? d2ptCounterPicks(en, D2PT.d.pos >= 4) : [];
    return (box.visible ? "shown " : "HIDDEN ") + pk.length + " picks vs " + en.length + " enemies";
  });
  var keys = Object.keys(r), line = keys.map(function (k) { return k + "=" + r[k]; }).join(" | ");
  var now = Game.Time();
  if (line !== D2PT.statusLine || now - (D2PT.statusT || -999) > 120) {
    D2PT.statusLine = line;
    D2PT.statusT = now;
    d2ptLog("status " + line);
  }
  n++;
  var tm = 0;
  try { tm = Game.GetDOTATime(false, false); } catch (e2) {}
  var stage = tm > 600 ? 2 : tm > 20 ? 1 : 0;
  if (stage && D2PT.reportStage !== D2PT.hero + stage) {
    D2PT.reportStage = D2PT.hero + stage;
    d2ptHudReport();
  }
}

// One-time map of the native HUD pieces the fallbacks read (real ids, types, names, state classes):
// after one match the log shows exactly which ids/classes exist, so no more guessing.
var D2PT_CLS = ["could_level_up", "show_level_up_tab", "show_level_up_frame", "active_level", "next_level", "no_level",
  "CanLevelUp", "LevelUp", "learned", "Learned", "BranchChosen", "Chosen", "upgraded", "Upgraded", "Selected", "Activated",
  "is_passive", "Hidden", "AbilityLearnMode", "recommended_upgrade", "Empty", "empty", "HasItem", "inactive"];
function d2ptTree(p, depth, maxDepth, budget) {
  if (!p || budget.n <= 0) return "";
  budget.n--;
  var t = (p.id || "_") + ":" + p.paneltype;
  try {
    if (p.abilityname) t += "<" + p.abilityname + ">";
    if (p.itemname) t += "<" + p.itemname + ">";
    if (p.heroname) t += "<" + p.heroname + ">";
    if (p.paneltype === "Label" && p.text) t += "'" + String(p.text).slice(0, 12) + "'";
    var cls = D2PT_CLS.filter(function (c) { return p.BHasClass(c); });
    if (cls.length) t += "." + cls.join(".");
    if (!p.visible) t += "#hid";
  } catch (e) { t += "!"; }
  if (depth < maxDepth && p.GetChildCount() > 0) {
    var kids = [];
    for (var i = 0; i < p.GetChildCount() && i < 14; i++) kids.push(d2ptTree(p.GetChild(i), depth + 1, maxDepth, budget));
    t += "{" + kids.join(" ") + (p.GetChildCount() > 14 ? " +" + (p.GetChildCount() - 14) : "") + "}";
  }
  return t;
}

function d2ptLogLong(tag, text) {
  for (var i = 0, k = 0; i < text.length && k < 8; i += 900, k++) d2ptLog(tag + "[" + k + "] " + text.slice(i, i + 900));
}

function d2ptHudReport() {
  var hud = d2ptHud();
  function part(tag, fn) {
    d2ptCrumb("report " + tag);
    try { d2ptLogLong("hudmap " + tag, fn() || "NOT FOUND"); } catch (e) { d2ptLog("hudmap " + tag + " error " + e); }
  }
  part("inv", function () { var x = hud.FindChildTraverse("inventory_slot_0"); return x ? d2ptTree(x.GetParent(), 0, 3, { n: 60 }) : null; });
  part("invroots", function () {
    return ["inventory", "inventory_items", "stash", "inventory_neutral_slot_container", "inventory_neutral_slot", "inventory_slot_9"].map(function (id) {
      var x = hud.FindChildTraverse(id); return id + "=" + (x ? x.paneltype + "/par:" + (x.GetParent() ? x.GetParent().id : "") + (d2ptIsInside(x, d2ptShop()) ? "/INSHOP" : "") : "none");
    }).join(" ");
  });
  part("ability", function () { var ap = d2ptAbilityPanels(); return ap.length ? d2ptTree(ap[0][0], 0, 4, { n: 70 }) : null; });
  part("abilitystate", function () { return JSON.stringify(d2ptHudAbilities()); });
  part("statbranch", function () { var b = hud.FindChildTraverse("StatBranch"); return b ? d2ptTree(b, 0, 2, { n: 30 }) : null; });
  part("talentdlg", function () { var b = hud.FindChildTraverse("statbranchdialog"); return b ? d2ptTree(b, 0, 3, { n: 60 }) : null; });
  part("level", function () {
    return ["LevelLabel", "level_stats_frame", "HeroLevel", "LevelBackground", "XPProgress"].map(function (id) {
      var x = hud.FindChildTraverse(id); return id + "=" + (x ? x.paneltype + (x.text ? "'" + x.text + "'" : "") : "none");
    }).join(" ");
  });
  part("topbar", function () {
    var bar = hud.FindChildTraverse("topbar");
    if (!bar) return null;
    return d2ptScan(bar, function (c) { return c.paneltype === "DOTAHeroImage"; }, [], 0).map(function (hi) {
      var path = [];
      for (var q = hi.GetParent(), k = 0; q && q !== bar && k < 6; q = q.GetParent(), k++) path.push(q.id || "_");
      return (hi.heroname || "?") + "@" + path.join("<");
    }).join(" | ");
  });
  part("flags", function () {
    var ag = d2ptAghs(), lf = hud.FindChildTraverse("level_stats_frame"), ups = [];
    for (var u = 1; u <= 8; u++) { var up = d2ptUpgradePanel(u); ups.push(u + (up ? (up.BHasClass("BranchChosen") ? "C" : "-") + (up.BHasClass("RecommendedUpgrade") ? "R" : "") : "?")); }
    return "mine=" + d2ptMine() + " level=" + d2ptHudLevel() + " frame=" + (lf ? ["SkillUpgradable", "CanLevelStats"].filter(function (c) { return lf.BHasClass(c); }).join("+") || "plain" : "none") +
      " aghs=" + (ag ? ["HasShard", "HasScepter"].filter(function (c) { return ag.BHasClass(c); }).join("+") || "none" : "missing") + " upgrades=" + ups.join(",");
  });
  part("enemies", function () { return "team " + Players.GetTeam(Players.GetLocalPlayer()) + " -> " + d2ptEnemies().join(","); });
  part("owned", function () { return "api " + JSON.stringify(d2ptApiOwned()) + " hud " + JSON.stringify(d2ptHudOwned()); });
}

function d2ptStatusTick() {
  try { d2ptStatus(); } catch (e) { d2ptLogOnce("status" + e, "status error " + e); }
  $.Schedule(5.0, d2ptStatusTick);
}

// ------------------------------------------------------------------ main

// F11 switches D2PT <-> the native guide. A command made by a script exists on custom maps only (it worked in Demo Hero, never in a real match: seen 2026-12-25), so the keyboard is asked
function d2ptKey() {
  try { var on = GameUI.IsKeyDown(103); if (on && !D2PT.f11 && Game.GetState() > 0) { D2PT.on = !D2PT.on; d2ptApplyMode(); } D2PT.f11 = on; } catch (e) { d2ptLogOnce("key", "key failed " + e); }
  $.Schedule(0.03, d2ptKey);
}
function d2ptTick() {
  try {
    var hero = d2ptHero();
    if (hero && hero !== D2PT.hero) {
      D2PT.hero = hero; D2PT.tries = 0;
      D2PT.pos = "auto";
      d2ptLog("hero " + hero);
      d2ptLoad();
    }
  } catch (e) { d2ptLogOnce("tick" + e, "ERROR tick " + e); }
  $.Schedule(1.0, d2ptTick);
}

function d2ptSafe(name, fn) {
  return function () {
    try { return fn.apply(null, arguments); }
    catch (e) { d2ptLogOnce("err_" + name + String(e), "ERROR in " + name + ": " + e + " " + (e && e.stack ? e.stack : "")); }
  };
}
d2ptRender = d2ptSafe("render", d2ptRender);
d2ptLoad = d2ptSafe("load", d2ptLoad);

(function () {
  d2ptLog("v3 start ctx=" + d2ptCtx().id);
  d2ptSafe("build", d2ptBuild)(d2ptFind("D2PTWrap"));
  d2ptStyle = d2ptSafe("style", d2ptStyle); d2ptStyleTick();
  d2ptLog("v3 loaded, shop=" + d2ptShop().id);
  $.Schedule(0.5, d2ptTick); $.Schedule(0.5, d2ptKey);
  $.Schedule(1.0, d2ptSkillTick);
  $.Schedule(1.5, d2ptLiveTick);
  $.Schedule(4.0, d2ptStatusTick);
  $.Schedule(3.0, d2ptCountersTick);
  $.Schedule(1.0, d2ptMouseTick);
  try {
    GameUI.SetMouseCallback(function (ev, btn) {
      if (ev === "pressed" && btn === 1) return d2ptRmbPressed();
      return false;
    });
  } catch (e) { d2ptLog("mouse callback failed " + e); }
})();

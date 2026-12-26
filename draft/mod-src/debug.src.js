// ---- DEBUG: dumps what the pick screen really looks like, so every guess can be checked from the log ----
// All lines go to ~/.local/share/d2pt-shop/d2pt-shop.log as "MOD DRAFT[tag] ...". Everything is wrapped: debug must never break the mod.
var DBG = { last: {}, seq: 0, inst: Math.floor(Math.random() * 9000 + 1000) };   // inst: several script instances may log
function dbgLong(tag, text) {          // URL-safe chunks
  var n = 0, size = 500, id = DBG.inst * 100 + (++DBG.seq);
  for (var i = 0; i < text.length; i += size) { n++; drLog("[" + tag + " #" + id + "." + n + "] " + text.substr(i, size)); }
}
function dbgTrue(p, names) {           // which of the candidate classes does this panel have?
  var out = [];
  for (var i = 0; i < names.length; i++) { try { if (p.BHasClass(names[i])) out.push(names[i]); } catch (e) { return ["<BHasClass failed: " + e + ">"]; } }
  return out;
}
function dbgRect(p) {
  try { return p.actuallayoutx + "," + p.actuallayouty + " " + p.actuallayoutwidth + "x" + p.actuallayoutheight; } catch (e) { return "?"; }
}
function dbgLabel(p, id) { try { var l = p.FindChildTraverse(id); return l ? String(l.text) : "-"; } catch (e) { return "!"; } }
function dbgSlots(rootId, label) {
  var root = $.GetContextPanel().FindChildTraverse(rootId), lines = [];
  if (!root) return label + ": root missing";
  var kids = root.Children();
  for (var i = 0; i < kids.length; i++) {
    var k = kids[i], img = k.FindChildTraverse("HeroImage"), lane = k.FindChildTraverse("LaneSelection");
    lines.push(label + " child" + i + " type=" + k.paneltype + " id=" + k.id + " [" + dbgRect(k) + "]"
      + " img=" + (img ? ("heroid=" + img.heroid + " heroname=" + img.heroname + " style=" + img.heroimagestyle) : "none")
      + " hero=" + dbgLabel(k, "HeroName") + " rank=" + dbgLabel(k, "PlayerRank") + " lanelabel=" + dbgLabel(k, "LaneSelectionLabel")
      + " lane=" + (lane ? ("yes cls=" + dbgTrue(lane, DRAFT_CLASSES.slot).join("|")) : "no")
      + " cls=" + dbgTrue(k, DRAFT_CLASSES.slot).join("|"));
  }
  return lines.join("\n");
}
function dbgInfo(pi) { return pi ? "id" + pi.player_id + " team" + pi.player_team_id + " hero" + pi.player_selected_hero_id : "null"; }   // never log SteamIDs
function dbgApi() {
  var o = [];
  try { o.push("GetLocalPlayer=" + Players.GetLocalPlayer()); } catch (e) { o.push("GetLocalPlayer!" + e); }
  try { o.push("LocalInfo=" + dbgInfo(Game.GetLocalPlayerInfo())); } catch (e) { o.push("LocalInfo!" + e); }
  try { o.push("State=" + Game.GetState()); } catch (e) { o.push("State!"); }
  try {
    var ids = Game.GetAllPlayerIDs(); o.push("PlayerIDs=" + ids.join(","));
    for (var i = 0; i < ids.length; i++) { var pi = Game.GetPlayerInfo(ids[i]); o.push("P" + ids[i] + "=" + dbgInfo(pi)); }
  } catch (e2) { o.push("AllPlayers!" + e2); }
  return o.join("\n");
}
function dbgCards() {
  var grid = $.GetContextPanel().FindChildTraverse("HeroGrid");
  if (!grid) return "HeroGrid missing";
  var cards = grid.FindChildrenWithClassTraverse("HeroCard"), cnt = {}, sample = [];
  for (var i = 0; i < cards.length; i++) {
    if (i % 8) continue; var t = dbgTrue(cards[i], DRAFT_CLASSES.card);      // every eighth: all of them cost 27 000 questions to the game at once
    t.forEach(function (c) { cnt[c] = (cnt[c] || 0) + 1; });
    if (i < 24 || t.indexOf("Banned") >= 0 && sample.length < 5) { var im = cards[i].FindChildTraverse("HeroImage"); sample.push("card" + i + " heroid=" + (im ? im.heroid : "?") + " cls=" + t.join("|") + " [" + dbgRect(cards[i]) + "]"); }
  }
  var cs = []; for (var c in cnt) cs.push(c + "=" + cnt[c]);
  return "cards=" + cards.length + " classcounts: " + cs.join(" ") + "\n" + sample.join("\n") + "\ngridrect=" + dbgRect(grid);
}
function dbgFull(reason) {
  try {
    var ctx = $.GetContextPanel(), o = ["=== DUMP " + reason + " ==="];
    o.push("rootcls=" + dbgTrue(ctx, DRAFT_CLASSES.root).join("|") + " rect=" + dbgRect(ctx));
    ["HeroPickScreen", "HeroGrid", "HeroPickRightColumn", "HeroInspect", "LockInButton", "BanButton", "StrategyScreen", "Header", "D2PTDraft", "MainContents", "ScreenContainer"].forEach(function (id) {
      var p = ctx.FindChildTraverse(id); o.push(id + ": " + (p ? ("[" + dbgRect(p) + "] vis=" + p.visible + " cls=" + dbgTrue(p, DRAFT_CLASSES.root).slice(0, 12).join("|")) : "missing"));
    });
    o.push(dbgSlots("RadiantTeamPlayers", "RAD")); o.push(dbgSlots("DireTeamPlayers", "DIRE"));
    o.push(dbgCards()); o.push(dbgApi());
    o.push("state: pos=" + DR.pos + " auto=" + DR.auto + " marked=" + DR.marked.length + " lastKey=" + DR.lastKey);
    dbgLong("dump", o.join("\n"));
  } catch (e) { drLog("dump failed: " + e); }
}
// called every tick: one dump when the pick screen is first seen
function dbgTick(visible) {
  try {
    if (visible === !!DBG.last.vis) return; DBG.last.vis = visible;
    drLog("pick screen " + (visible ? "visible" : "hidden (rootcls=" + dbgTrue($.GetContextPanel(), DRAFT_CLASSES.root).slice(0, 12).join("|") + ")"));
    if (visible && !DBG.last.first) { DBG.last.first = 1; dbgFull("first-visible"); }
  } catch (e) {}
}

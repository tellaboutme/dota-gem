"use strict";
// D2PT Draft: counter/tier hints on the hero pick screen. Data is baked in (from D2PT grid presets), no network.
/*DATA*/
var DR = { cards: null, marked: [], tickN: 0, pos: 0, auto: true, lastKey: "", shown: "", ready: false, logged: {}, pool: {}, styleT: 0, sentRole: 0 };
function drNum(x) { var t = x.toFixed(1); return t === "-0.0" ? "0.0" : (t > 0 ? "+" : "") + t; }
var W_VS = 0.6, W_SYN = 0.5;       // deltas overlap (same games, correlated), so they are damped before summing
var TIERBONUS = { S: 1.5, A: 1.0, B: 0.5, C: 0 };
var TIERPTS = { S: 3, A: 2, B: 1, C: 0 };
var POSNAME = ["", "1", "2", "3", "4", "5"];

function drLog(msg) {
  try { $.Msg("[D2PTDraft] " + msg); } catch (e) {}
  try {
    var ctx = $.GetContextPanel();
    var img = $.CreatePanel("Image", ctx, "");
    img.style.width = "1px"; img.style.height = "1px"; img.style.opacity = "0.01";
    img.SetImage("http://127.0.0.1:27120/log.png?m=" + encodeURIComponent("DRAFT " + msg) + "&r=" + Math.random());
    $.Schedule(5.0, function () { if (img.IsValid()) img.DeleteAsync(0); });
  } catch (e2) {}
}
function drSendRole(pos) {             // the shop opens the build for the role I really queued for
  var img = $.CreatePanel("Image", $.GetContextPanel(), ""); img.style.width = "1px"; img.style.height = "1px"; img.style.opacity = "0.01";
  img.SetImage("http://127.0.0.1:27120/role.png?pos=" + pos + "&r=" + Math.random());
  $.Schedule(5.0, function () { if (img.IsValid()) img.DeleteAsync(0); });
}
function drLogOnce(k, m) { if (!DR.logged[k]) { DR.logged[k] = 1; drLog(m); } }

/*STYLE*/
/*DEBUG*/
// ---- matrix scoring (bulk D2PT data): base winrate of hero@pos + shrunk deltas vs each enemy and with each ally ----
// My rank's table (rank.py): role win rate + counters + synergies, all in percent of win chance; a plain sum predicts results best.
function drScoreR(pos, enemies, allies, taken, mine) {     // mine: my own heroes are scored even when few people play them on this role (rare)
  var R = DRAFT_DATA.r, tab = R && R.pos[pos], out = [], all = 0; if (!tab) return null;
  for (var k in tab) all += tab[k][1];
  var tiers = DRAFT_DATA.tier[pos] || {};
  for (var hs in tab) {
    var h = +hs, e = tab[hs], rare = e[1] < all * 0.003; if (taken[h] || !R.v[hs] || rare && !mine[h]) continue;      // really played on this role at my rank
    var row = function (t) { return function (x) { return [x, t[hs][x] || 0]; }; }, vsd = enemies.map(row(R.v)), synd = allies.map(row(R.s)), s = e[0] / 10;
    vsd.concat(synd).forEach(function (x) { s += x[1] / 10; });
    var ids = function (l, f) { return l.filter(f).map(function (x) { return x[0]; }); }, good = function (x) { return x[1] >= 10; };
    out.push({ id: h, score: s, base: e[0] / 10, games: e[1], rare: rare, tier: tiers[hs] || "", up: ids(vsd, good), down: ids(vsd, function (x) { return x[1] <= -10; }), syn: ids(synd, good), vsd: vsd, synd: synd });
  }
  return out.sort(function (a, b) { return b.score - a.score; });
}
function drScoreM(pos, enemies, allies, taken) {
  var tab = DRAFT_DATA.m && DRAFT_DATA.m.pos[pos], out = [];
  if (!tab) return null;
  var tiers = DRAFT_DATA.tier[pos] || {};
  for (var hs in tab) {
    var h = +hs; if (taken[h] || !tiers[hs]) continue;          // only heroes D2PT lists for this role (no off-role flukes)
    var e = tab[hs], base = e[0] / 10, s = base + (TIERBONUS[tiers[hs]] || 0), up = [], down = [], syn = [];
    for (var i = 0; i < enemies.length; i++) { var d = e[2][enemies[i]] || 0; s += W_VS * d / 10; if (d >= 10) up.push(enemies[i]); else if (d <= -10) down.push(enemies[i]); }
    for (var j = 0; j < allies.length; j++) { var y = e[3][allies[j]] || 0; s += W_SYN * y / 10; if (y >= 10) syn.push(allies[j]); }
    out.push({ id: h, score: s, base: base, games: e[1], tier: tiers[hs], up: up, down: down, syn: syn, vsd: enemies.map(function (x) { return [x, e[2][x] || 0]; }), synd: allies.map(function (x) { return [x, e[3][x] || 0]; }) });
  }
  out.sort(function (a, b) { return b.score - a.score; });
  return out;
}
// ---- roles of the picked heroes: every way to hand out five positions, weighted by where each hero is played ----
function drRoles(ids, past) {        // past: role shares from the player's own games, or null; -> [{pos, p, alt}] in the same order; p = how sure we are (0..1), alt = second most likely role
  var n = ids.length, pr = ids.map(function (h, i) {
    var a = DRAFT_DATA.rp[h] || [200, 200, 200, 200, 200], q = past && past[i];
    return q ? a.map(function (v, k) { return Math.max(v, 1) * Math.pow(Math.max(q[k], 1) / 100, h > 0 ? 0.7 : 1); }) : a;   // 0.7: the best weight on real matches
  });
  var m = ids.map(function () { return [0, 0, 0, 0, 0]; }), used = [], at = [], top = -1, best = [];
  (function go(i, w) {
    if (i === n) { for (var j = 0; j < n; j++) m[j][at[j]] += w; if (w > top) { top = w; best = at.slice(); } return; }
    for (var k = 0; k < 5; k++) if (!used[k]) { used[k] = true; at[i] = k; go(i + 1, w * pr[i][k] / 1000); used[k] = false; }
  })(0, 1);
  return m.map(function (x, i) { var t = x[0] + x[1] + x[2] + x[3] + x[4], b = best[i]; var a = -1; x.forEach(function (v, k) { if (k !== b && v > 0 && (a < 0 || v > x[a])) a = k; }); return { pos: b + 1, p: t ? x[b] / t : 0, alt: a + 1, all: x.map(function (v) { return t ? v / t : 0; }) }; });
}
// ---- what the enemy players usually play: their public matches, known before the first pick ----
function drFoes(rd) {
  if (DR.foes || DR.foeTry >= 180) return;            // twice a second for a minute and a half
  DR.foeTry = (DR.foeTry || 0) + 1;
  var box = DR.data, my = rd.enemyRoot === "DireTeamPlayers" ? 2 : 3, ps = [], has = 0;
  Game.GetAllPlayerIDs().forEach(function (id) { var p = Game.GetPlayerInfo(id); if (p && (p.player_team_id === 2 || p.player_team_id === 3) && p.player_team_id !== my) ps.push(p); });
  ps.sort(function (a, b) { return a.player_id - b.player_id; });
  var ids = ps.slice(0, 5).map(function (p) { var s = String(p.player_steamid || "0"); if (/^7656\d{13}$/.test(s)) has++; else s = "0"; return s; });
  if (DR.foeTry === 1 || has || DR.foeTry === 180) drLogOnce("foes" + has + !!DR.afterPick, (DR.afterPick ? "after" : "during") + " the pick: enemy players=" + ps.length + " with an account=" + has);     // never the ids themselves
  if (!has || ps.length < 5 && DR.foeTry < 40) return;      // players appear one by one: a list frozen at three of them left the other two without roles
  DR.foes = { past: [], ids: ps.map(function (p) { return p.player_id; }) };
  var mine = DR.foes;
  opNum("team.png?a=" + ids.join(","), box, function (n) { if (n > 0) for (var i = 0; i < n; i++) if (ids[i] !== "0") drPast(mine, box, i, 0); });
}
function drSeats(ids, slots) {         // which of the players sits in each place. They go in slot order; a picked hero proves whose slot it is, so a different order is corrected by it
  var who = [], free, hero = ids.map(function (id) { try { return Game.GetPlayerInfo(id).player_selected_hero_id | 0; } catch (e) { return 0; } });
  slots.forEach(function (h, i) { var j = h > 0 ? hero.indexOf(h) : -1; who[i] = j; });
  free = ids.map(function (x, j) { return j; }).filter(function (j) { return who.indexOf(j) < 0; });
  slots.forEach(function (h, i) { if (who[i] < 0) { var at = free.indexOf(i); who[i] = at >= 0 ? free.splice(at, 1)[0] : -2; } });
  slots.forEach(function (h, i) { if (who[i] === -2) who[i] = free.shift(); if (who[i] !== i) drLogOnce("order", "slots and players are in a different order"); });
  return who;
}
function drPastBySlot(slots) { return DR.foes ? drSeats(DR.foes.ids, slots).map(function (j) { return DR.foes.past[j]; }) : []; }
// ---- all ten players of the match: a card with rank, win rate and heroes under each place at the top of the screen, drawn by Gem's service; a click opens Gem on that player ----
function drTen() {
  var ctx = $.GetContextPanel(), T = DR.ten = DR.ten || { acc: {}, rev: -1, cards: [] }, box = ctx.FindChildTraverse("D2PTTen"), slim = !DR.wasVis;
  if (!box) { box = $.CreatePanel("Panel", ctx, "D2PTTen"); box.hittest = false; } if (!T.box) { T.box = true; box.RemoveAndDeleteChildren(); }
  var data = ctx.FindChildTraverse("D2PTTenData"); if (!data) { data = $.CreatePanel("Panel", ctx, "D2PTTenData"); data.hittest = false; }      // of its own: pictures do not load in the helper's panel once it is hidden
  if (T.slim !== slim) { T.slim = slim; box.SetHasClass("Slim", slim); T.cards.forEach(function (c) { c.old = true; }); }      // after the picks Dota's own headings stand closer
  var teams = [2, 3].map(function (team) {
    var ps = Game.GetAllPlayerIDs().map(function (id) { return Game.GetPlayerInfo(id); }).filter(function (p) { return p && p.player_team_id === team; }).sort(function (a, b) { return a.player_id - b.player_id; }).slice(0, 5);
    ps.forEach(function (p) { var s = String(p.player_steamid || "0"); if (/^7656\d{13}$/.test(s)) T.acc[p.player_id] = s; });      // an account once seen is kept: Valve may hide it again
    return { ps: ps, ids: ps.map(function (p) { return p.player_id; }), at: drTeamSlots(team === 2 ? "RadiantTeamPlayers" : "DireTeamPlayers") };
  });
  var acc = [], heroes = [], known = 0;
  teams.forEach(function (t) { for (var i = 0; i < 5; i++) { var p = t.ps[i], s = p && T.acc[p.player_id] || "0"; if (s !== "0") known++; acc.push(s); heroes.push(p && p.player_selected_hero_id > 0 ? p.player_selected_hero_id : 0); } });
  box.SetHasClass("Show", known > 0); if (!known) { if (!T.told && !T.key) { T.told = true; opNum("live.png?a=" + acc.join() + "&h=" + heroes.join() + "&m=" + (drMyTeam() === 2 ? 1 : 0), data, function (v) { if (v < 0) T.told = false; }); } return; }      // a new match: Gem forgets the last one at once
  var key = acc.join() + "&h=" + heroes.join() + "&m=" + (drMyTeam() === 2 ? 1 : 0), fresh = key !== T.key;
  if (!T.ask && (fresh || DR.tickN % 2 === 0)) {      // one question at a time: without the service each waits four seconds
    T.ask = true; if (fresh) T.key = key;
    opNum("live.png" + (fresh ? "?a=" + key : ""), data, function (v) { T.ask = false; if (v < 0) { T.key = ""; return; } if (v !== T.rev) { T.rev = v; T.cards.forEach(function (c) { c.old = true; }); } });      // -1: the service is off, tell it again
  }
  if (fresh) { if (T.known !== known) drLog("players with an account: " + (T.known = known) + " of " + (teams[0].ps.length + teams[1].ps.length)); }
  if (T.rev >= 0) teams.forEach(function (t, side) { if (t.at) drSeats(t.ids, t.at.ids.slice(0, 5)).forEach(function (j, i) { if (t.at.img[i]) drCard(box, T, side * 5 + i, t.ps[j] ? side * 5 + j : -1, t.at.img[i]); }); });
}
function drCard(box, T, n, who, img) {      // n: the place on the screen, who: the player's number for the service
  var c = T.cards[n], k = box.actualuiscale_x || 1, at = img.GetPositionWithinWindow(), left = Math.round(at.x / k + img.actuallayoutwidth / k / 2 - 58) + "px"; if (!(img.actuallayoutwidth > 0) || !isFinite(at.x)) return;
  if (!c) { c = T.cards[n] = { old: true, p: $.CreatePanel("Button", box, "") }; c.p.AddClass("D2PTWho"); c.p.SetPanelEvent("onactivate", function () { var g = GameUI.CustomUIConfig().opGem; if (g && c.who >= 0) g.show("w" + c.who); }); }
  if (c.left !== left) c.p.style.marginLeft = c.left = left;
  if (c.who !== who) { c.who = who; c.old = true; } c.p.visible = who >= 0; if (!c.old || who < 0) return; c.old = false;
  var im = $.CreatePanel("Image", c.p, ""), my = c.im = im, tries = 0; im.hittest = false; im.AddClass("D2PTWhoImg"); im.SetImage("http://127.0.0.1:27140/who.png?i=" + who + "&k=" + Math.round(100 * k) + (T.slim ? "&s=1" : "") + "&v=" + T.rev + "&n=" + Date.now());
  (function wait() {      // the old card stays until the new one is here
    if (!im.IsValid()) return; if (c.im !== my) return im.DeleteAsync(0); if (!(im.contentwidth > 1)) { if (++tries < 80) return $.Schedule(0.05, wait); c.old = true; return im.DeleteAsync(0); }
    im.AddClass("Ready"); c.p.Children().forEach(function (o) { if (o !== im) o.DeleteAsync(0); });
  })();
}
function drPast(f, box, i, tries) {
  if (DR.foes !== f || tries > 30) return;           // another draft has begun
  opNum("prior.png?i=" + i + "&k=0", box, function (a) {
    if (a === 0 || a < 0) { $.Schedule(1, function () { drPast(f, box, i, tries + 1); }); return; }
    if (a === 9999) return;
    opNum("prior.png?i=" + i + "&k=1", box, function (b) {
      if (!(b > 0 && b < 9999)) return;
      var q = [Math.floor(a / 100), a % 100, Math.floor(b / 100), b % 100]; q.push(Math.max(1, 100 - q[0] - q[1] - q[2] - q[3]));
      f.past[i] = q; DR.lastKey = ""; DR.lastSlots = "";
    });
  });
}
// Slots that have not picked yet: the roles the picked heroes leave free. Follows every pick. null = still too open for two icons.
function drFree(er) {
  var left = 5 - er.length; if (left < 1 || left > 2) return null;
  var f = [1, 2, 3, 4, 5].map(function (pos, k) { return { pos: pos, p: er.reduce(function (s, r) { return s - r.all[k]; }, 1) }; }).sort(function (a, b) { return b.p - a.p; });
  if ((f[0].p + f[1].p) / left < 0.6) return null;
  return { pos: f[0].pos, p: left > 1 ? 0 : f[0].p, alt: f[1].pos };       // two free slots share the same two roles
}
var ROLEIMG = ["", "safelaneicon", "midlaneicon", "offlaneicon", "softsupporticon", "hardsupporticon"];
// Checked on 224 real teams: one icon at 70% or more is right 9 times out of 10; below that the two likeliest roles are shown, right in 88%.
function drRoleIcon(parent, r, cls, one) {   // one = narrow place: only the likeliest role, dimmed when unsure
  (r.p < 0.7 && r.alt && !one ? [r.pos, r.alt] : [r.pos]).forEach(function (pos, i) {
    var im = $.CreatePanel("Image", parent, ""); im.AddClass(cls); im.hittest = false; im.SetHasClass("Second", i === 1 || !!one && r.p < 0.7);
    im.SetImage("s2r://panorama/images/rank_tier_icons/handicap/" + ROLEIMG[pos] + "_psd.vtex");
  });
}
function drEnemySlots(rd) {          // role icon on each enemy hero at the top of the pick screen
  var root = $.GetContextPanel().FindChildTraverse(rd.enemyRoot); if (!root) return;
  var kids = root.Children(), roles = {}, free = drFree(rd.eroles), slot = -1;
  rd.enemies.forEach(function (h, i) { roles[h] = rd.eroles[i]; });
  for (var i = 0; i < kids.length; i++) {
    var img = kids[i].FindChildTraverse("HeroImage"); if (!img) continue;
    var hero = drHeroId(img), old = kids[i].FindChildTraverse("D2PTSlotBox"), r; slot++; r = hero > 0 ? roles[hero] : rd.past[slot] ? rd.all5[slot] : free;
    if (old) old.DeleteAsync(0);
    if (!r) continue;
    var box = $.CreatePanel("Panel", kids[i], "D2PTSlotBox"); box.hittest = false;   // as wide as the portrait: a long player name widens the slot
    var b = $.CreatePanel("Panel", box, "D2PTSlotRole"); b.hittest = false;
    b.SetHasClass("Free", !(hero > 0)); drRoleIcon(b, r, "D2PTSlotRoleImg");
    if (DR.paint) { b.style.backgroundColor = DR.paint.bg + "e0"; b.Children().forEach(function (x) { x.style.washColor = DR.paint.tx; }); }
  }
}
// ---- my own heroes on this position (from the menu panel's service; my account only) ----
function drPool(pos) {
  if (DR.pool[pos]) return;
  var all = DR.pool, me = all[pos] = { list: [], bonus: {} };      // held here: another draft may begin before the answer comes
  var box = DR.data, out = [], left;
  opNum("pool.png?pos=" + pos + "&i=0", box, function (n) {
    if (!(n > 0 && n <= 12)) { drLogOnce("pool" + pos + n, "pool pos=" + pos + " n=" + n); $.Schedule(10, function () { delete all[pos]; }); return; }      // 0: my matches are still loading
    left = 2 * n;
    for (var i = 1; i <= 2 * n; i++) (function (i) {
      opNum("pool.png?pos=" + pos + "&i=" + i, box, function (v) { out[i] = v; if (--left === 0) done(n); });
    })(i);
  });
  function done(n) {
    for (var j = 0; j < n; j++) {
      var a = out[1 + 2 * j], b = out[2 + 2 * j]; if (!(a >= 0 && b >= 0)) continue;
      var h = Math.floor(a / 51), e = { id: h, games: a % 51, wr: Math.floor(b / 61), bonus: (b % 61 - 30) / 10 };
      me.list.push(e); me.bonus[h] = e;
    }
    drLog("pool pos=" + pos + " heroes=" + me.list.length); DR.lastKey = "";
  }
}
function drRank(pos, enemies, allies, taken) {
  var mine = DR.pool[pos] ? DR.pool[pos].bonus : {}, r = drScoreR(pos, enemies, allies, taken, mine) || drScoreM(pos, enemies, allies, taken);
  if (r && r.length) {
    r.forEach(function (x) { var o = mine[x.id]; x.own = o || null; if (o) x.score += o.bonus; });
    return r.sort(function (a, b) { return b.score - a.score; });
  }
  return drScore(pos, enemies, taken);        // lists-only fallback (no matrix baked in)
}
// ---- scoring (pure; also used by the offline test) ----
function drScore(pos, enemies, taken) {
  var out = [], tiers = DRAFT_DATA.tier[pos] || {}, mine = DRAFT_DATA.top;
  for (var hs in tiers) {
    var h = +hs; if (taken[h]) continue;
    var s = TIERPTS[tiers[hs]] || 0, up = [], down = [];
    var own = DRAFT_DATA.cnt[pos + ":" + h];
    for (var i = 0; i < enemies.length; i++) {
      var e = enemies[i], d = 0;
      if (own) {
        if (own.gm.indexOf(e) >= 0) d += 1.5; if (own.bm.indexOf(e) >= 0) d -= 1.5;
        if (own.gl.indexOf(e) >= 0) d += 0.6; if (own.bl.indexOf(e) >= 0) d -= 0.6;
      }
      for (var q = 1; q <= 5; q++) {            // enemy is a top hero somewhere: reverse lookup
        var er = DRAFT_DATA.cnt[q + ":" + e];
        if (!er) continue;
        if (er.bm.indexOf(h) >= 0) d += 1.2; if (er.gm.indexOf(h) >= 0) d -= 1.2;
        if (er.bl.indexOf(h) >= 0) d += 0.4; if (er.gl.indexOf(h) >= 0) d -= 0.4;
      }
      if (d > 0.3) up.push(e); else if (d < -0.3) down.push(e);
      s += d;
    }
    out.push({ id: h, score: s, tier: tiers[hs], up: up, down: down });
  }
  out.sort(function (a, b) { return b.score - a.score; });
  return out;
}

// ---- reading the pick screen ----
function drHeroId(img) {
  var id = 0;
  try { id = img.heroid | 0; } catch (e) {}
  if (!id) { try { var n = img.heroname; if (n) id = DRAFT_DATA.npc[n] || DRAFT_DATA.npc["npc_dota_hero_" + n] || 0; } catch (e2) {} }
  return id;
}
var DRROLES = { SafeLane: 1, MidLane: 2, OffLane: 3, Support: 4, HardSupport: 5 };
function drSlotRole(k) {
  var lane = null; try { lane = k.FindChildTraverse("LaneSelection"); } catch (e) {}
  for (var n in DRROLES) {
    try { if (k.BHasClass("LaneSelection__" + n) || (lane && lane.BHasClass("LaneSelection__" + n))) return DRROLES[n]; } catch (e2) {}
  }
  return 0;
}
function drTeamSlots(rootId) {
  var root = $.GetContextPanel().FindChildTraverse(rootId), ids = [], roles = [], imgs = [], local = -1, lanes = 0;
  if (!root) return null;
  var kids = root.Children();
  for (var i = 0; i < kids.length; i++) {
    var k = kids[i], img = k.FindChildTraverse("HeroImage");
    if (!img) continue;                       // skips the DraftPreferredRoles panel
    var id = drHeroId(img);
    ids.push(id); roles.push(drSlotRole(k)); imgs.push(img);
    try { if (k.BHasClass("IsLocalPlayerPawn") || k.BHasClass("IsLocalPlayer")) local = ids.length - 1; } catch (e3) {}
    try { if (k.BHasClass("HasLaneSelection")) lanes++; } catch (e4) {}     // only MY team's slots carry lane/role info
  }
  return { ids: ids, local: local, roles: roles, lanes: lanes, img: imgs };
}
function drCards() {
  var grid = $.GetContextPanel().FindChildTraverse("HeroGrid"), by = {}, taken = {}, n = 0;
  if (!grid) return null;
  var cards = grid.FindChildrenWithClassTraverse("HeroCard");
  for (var i = 0; i < cards.length; i++) {
    var c = cards[i], img = c.FindChildTraverse("HeroImage"), id = img ? drHeroId(img) : 0;
    if (!id) continue;
    n++; (by[id] = by[id] || []).push(c);      // a grid of one's own may hold a hero several times
    if (c.BHasClass("Banned") || c.BHasClass("AlreadyPicked") || c.BHasClass("Unavailable")) taken[id] = 1;
  }
  return { by: by, taken: taken, n: n };
}
function drApiPicks() {          // fallback when the slot panels expose no hero id
  var en = [], al = [], my = drMyTeam(), me = -1; try { me = Players.GetLocalPlayer(); } catch (e0) {}
  try {
    var ids = Game.GetAllPlayerIDs();
    for (var i = 0; i < ids.length; i++) {
      var pi = Game.GetPlayerInfo(ids[i]); if (!pi || !(pi.player_selected_hero_id > 0)) continue;
      if (ids[i] === me) continue;      // my own hero is not my teammate
      (pi.player_team_id === my ? al : en).push(pi.player_selected_hero_id);
    }
  } catch (e) {}
  return { enemies: en, allies: al };
}
function drCaptain(side, ids) {   // Captains Mode: the picks stand in a table of their own until the players share them out
  var ctx = $.GetContextPanel(), t = ctx.BHasClass("CaptainsModeHeroPicking") && ctx.FindChildTraverse("CaptainsModePicksBans"); if (!t) return;
  for (var i = 1; i <= 5; i++) { var s = t.FindChildTraverse(side + "Pick" + i), img = s && s.FindChildTraverse("HeroImage"), h = img ? drHeroId(img) : 0; if (h > 0 && ids.indexOf(h) < 0) ids.push(h); }
}
function drMyTeam() {
  try { var pi = Game.GetLocalPlayerInfo(); if (pi && (pi.player_team_id === 2 || pi.player_team_id === 3)) return pi.player_team_id; } catch (e) {}
  try { var t = Players.GetTeam(Players.GetLocalPlayer()); if (t === 2 || t === 3) return t; } catch (e2) {}
  return 2;
}
function drRead() {
  var rad = drTeamSlots("RadiantTeamPlayers"), dire = drTeamSlots("DireTeamPlayers");
  if (!rad || !dire) return null;
  var mineRad = rad.local >= 0 ? true : dire.local >= 0 ? false : rad.lanes > 0 ? true : dire.lanes > 0 ? false : drMyTeam() === 2;   // local slot (IsLocalPlayerPawn), then the team that has lane roles
  var mine = mineRad ? rad : dire, enemy = mineRad ? dire : rad;
  var en = [], al = [], taken = {};
  enemy.ids.forEach(function (h) { if (h > 0) { en.push(h); taken[h] = 1; } });
  // my own slot shows the hero I am only HOVERING (it flips on every click in the grid, seen in the logs):
  // it is not a teammate pick, and counting it makes the list redraw on every hover
  mine.ids.forEach(function (h, i) { if (h > 0 && i !== mine.local) { al.push(h); taken[h] = 1; } });
  drCaptain(mineRad ? "Dire" : "Radiant", en); drCaptain(mineRad ? "Radiant" : "Dire", al); en.concat(al).forEach(function (h) { taken[h] = 1; });
  if (!en.length && !al.length) {                       // slot images gave nothing: try the player API
    var ap = drApiPicks(); en = ap.enemies; al = ap.allies;
    en.concat(al).forEach(function (h) { taken[h] = 1; });
    if (en.length || al.length) drLogOnce("apifallback", "slot images empty, using Game.GetPlayerInfo");
  }
  var cd = DR.cards; if (cd) for (var k in cd.taken) taken[k] = 1;
  var ids5 = enemy.ids.slice(0, 5), past = drPastBySlot(ids5), all5 = drRoles(ids5, past), er = [];
  ids5.forEach(function (h, i) { if (h > 0) er.push(all5[i]); });
  if (er.length !== en.length) er = drRoles(en);          // heroes came from the player API: no slot to match them with
  return { enemyRoot: mineRad ? "DireTeamPlayers" : "RadiantTeamPlayers", eroles: er, all5: all5, past: past, enemies: en, allies: al, taken: taken, slot: mine.local, role: mine.local >= 0 ? mine.roles[mine.local] : 0, roles: mine.roles };
}

// ---- UI ----
function drBuild() {
  var ctx = $.GetContextPanel(), box = DR.box && DR.box.IsValid() ? DR.box : DR.box = ctx.FindChildTraverse("D2PTDraft");      // kept: the search walks the whole pick screen, also during the match
  if (!box) return null;
  if (!DR.data || !DR.data.IsValid()) { DR.data = $.CreatePanel("Panel", ctx, "D2PTDraftData"); DR.data.hittest = false; }      // beside the box: pictures do not load in a hidden panel, and the own colours empty the box
  if (!box.BHasClass("Built")) {
    box.AddClass("Built");
    var bar = $.CreatePanel("Panel", box, "D2PTDraftBar");
    for (var p = 1; p <= 5; p++) {
      (function (p) {
        var b = $.CreatePanel("Button", bar, "D2PTPos" + p); b.AddClass("D2PTPosBtn");
        var l = $.CreatePanel("Label", b, ""); l.text = String(p);
        b.SetPanelEvent("onactivate", function () { drLog("pos button " + p); DR.pos = p; DR.auto = false; DR.lastKey = ""; drTick1(true); });
      })(p);
    }
    var ts = $.CreatePanel("Panel", box, "D2PTTeams");
    ["E", "A"].forEach(function (k) { var r = $.CreatePanel("Panel", ts, "D2PTTeam" + k); r.AddClass("D2PTTeamRow"); r.AddClass(k === "E" ? "Enemy" : "Ally"); });
    $.CreatePanel("Panel", box, "D2PTDraftRows");
    var ot = $.CreatePanel("Label", box, "D2PTOwnTitle"); ot.AddClass("D2PTTitle"); $.CreatePanel("Panel", box, "D2PTOwn");
  }
  return box;
}
function drMark(parent, id, d, cls) {
  var m = $.CreatePanel("Panel", parent, ""); m.AddClass("D2PTMark"); m.AddClass(cls); m.AddClass(d >= 0 ? "Pos" : "Neg");
  var c = $.CreatePanel("DOTAHeroImage", m, ""); c.AddClass("D2PTMarkImg"); c.heroimagestyle = "icon"; c.heroid = id;
  var l = $.CreatePanel("Label", m, ""); l.AddClass("D2PTMarkNum"); l.text = drNum(d / 10);
}
function drTeamStrip(box, rd) {
  [["E", rd.enemies], ["A", rd.allies]].forEach(function (t) {
    var row = box.FindChildTraverse("D2PTTeam" + t[0]); if (!row) return;
    row.RemoveAndDeleteChildren();
    var lab = $.CreatePanel("Label", row, ""); lab.AddClass("D2PTTeamLabel"); lab.text = OPS.lang ? (t[0] === "E" ? "Enemy" : "Ally") : (t[0] === "E" ? "Враги" : "Свои");
    t[1].forEach(function (h, i) {
      var cell = $.CreatePanel("Panel", row, ""); cell.AddClass("D2PTTeamCell");
      var c = $.CreatePanel("DOTAHeroImage", cell, ""); c.AddClass("D2PTTeamHero"); c.heroimagestyle = "icon"; c.heroid = h;
      if (t[0] === "E") drRoleIcon(cell, rd.eroles[i], "D2PTTeamRole", true);
    });
    if (!t[1].length) { var d = $.CreatePanel("Label", row, ""); d.AddClass("D2PTTeamLabel"); d.text = "—"; }
  });
}
function drRender(res, rd) {
  var box = drBuild(); if (!box) return;
  for (var p = 1; p <= 5; p++) { var b = box.FindChildTraverse("D2PTPos" + p); if (b) b.SetHasClass("On", p === DR.pos); }
  drTeamStrip(box, rd);
  var rows = box.FindChildTraverse("D2PTDraftRows");
  rows.RemoveAndDeleteChildren();
  res.slice(0, 5).forEach(function (r, i) {
    var row = $.CreatePanel("Button", rows, ""); row.AddClass("D2PTRow");
    (function (hid) { row.SetPanelEvent("onactivate", function () { drPick(hid); }); })(r.id);
    var head = $.CreatePanel("Panel", row, ""); head.AddClass("D2PTHead");
    var img = $.CreatePanel("DOTAHeroImage", head, ""); img.AddClass("D2PTHero");
    img.heroimagestyle = "landscape"; img.heroid = r.id;
    var t = $.CreatePanel("Label", head, ""); t.AddClass("D2PTTier"); t.AddClass("T" + (r.tier || "C")); t.text = r.tier;
    var side = $.CreatePanel("Panel", head, ""); side.AddClass("D2PTSide");
    var sc = $.CreatePanel("Label", side, ""); sc.AddClass("D2PTScore"); var adv = r.score - 50; sc.text = r.vsd ? drNum(adv) : ""; sc.AddClass(adv >= 0.5 ? "Pos" : adv <= -0.5 ? "Neg" : "Mid");
    if (r.own) { var ow = $.CreatePanel("Label", side, ""); ow.AddClass("D2PTOwnMini"); ow.text = (OPS.lang ? "you " : "ты ") + r.own.wr + "%"; }
    var vsr = r.vsd ? r.vsd.filter(function (x) { return Math.abs(x[1]) >= 5; }).sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); }).slice(0, 3) : [];
    var syr = r.synd ? r.synd.filter(function (x) { return Math.abs(x[1]) >= 5; }).sort(function (a, b) { return Math.abs(b[1]) - Math.abs(a[1]); }).slice(0, 3) : [];
    if (vsr.length) { var m1 = $.CreatePanel("Panel", row, ""); m1.AddClass("D2PTMarks"); vsr.forEach(function (x) { drMark(m1, x[0], x[1], "Vs"); }); }
    if (syr.length) { var m2 = $.CreatePanel("Panel", row, ""); m2.AddClass("D2PTMarks"); syr.forEach(function (x) { drMark(m2, x[0], x[1], "Syn"); }); }
  });
}
function drOwn(all, taken) {           // my heroes for this role, the best one for THIS draft first; taken and banned ones are left out
  var box = $.GetContextPanel().FindChildTraverse("D2PTDraft"), own = box && box.FindChildTraverse("D2PTOwn"); if (!own) return;
  var list = DR.pool[DR.pos] ? DR.pool[DR.pos].list : [], t = box.FindChildTraverse("D2PTOwnTitle"), by = {};
  all.forEach(function (r) { if (r.vsd) by[r.id] = r.score - 50; });
  list = list.filter(function (e) { return !taken[e.id]; }).sort(function (a, b) { var x = by[a.id], y = by[b.id]; return x === undefined ? (y === undefined ? 0 : 1) : y === undefined ? -1 : y - x; });
  t.text = OPS.lang ? "Yours for this draft" : "Твои под этот пик"; t.visible = list.length > 0;
  own.RemoveAndDeleteChildren();
  list.slice(0, 4).forEach(function (e) {
    var row = $.CreatePanel("Button", own, ""); row.AddClass("D2PTOwnRow"); row.SetPanelEvent("onactivate", function () { drPick(e.id); });
    var im = $.CreatePanel("DOTAHeroImage", row, ""); im.AddClass("D2PTOwnHero"); im.heroimagestyle = "icon"; im.heroid = e.id;
    var v = by[e.id], w = $.CreatePanel("Label", row, ""); w.AddClass("D2PTOwnWr"); w.AddClass(v >= 0.5 ? "Pos" : v <= -0.5 ? "Neg" : "Mid"); w.text = v === undefined ? "—" : drNum(v);
    var g = $.CreatePanel("Label", row, ""); g.AddClass("D2PTOwnGames"); g.text = e.wr + "% · " + e.games + (e.games === 50 ? "+" : "");
  });
}
function drPick(hid) {          // click on a suggestion = click that hero's card in the grid (best effort)
  try {
    var c = DR.cards && (DR.cards.by[hid] || [])[0];
    if (!c || !c.IsValid()) { drLog("click " + hid + ": card not found"); return; }
    $.DispatchEvent("Activated", c, "mouse");
    drLog("click " + hid + ": activated card");
  } catch (e) { drLog("click " + hid + " failed: " + e); }
}
function drMarkGrid(res) {          // classes, not inline styles: removing them restores the native look exactly
  var cd = DR.cards; if (!cd) return;
  var edge = function (c, v) { var b = c.FindChildrenWithClassTraverse("HeroCardContents")[0]; if (!b) return; b.style.border = v; if (!v) try { b.ClearPropertyFromCode("border"); } catch (e) {} };
  DR.marked.forEach(function (o) { if (o.IsValid()) { o.RemoveClass("D2PTRec1"); o.RemoveClass("D2PTRec2"); if (DR.painted) edge(o, null); } }); DR.painted = !!DR.paint;
  DR.marked = [];
  res.slice(0, 3).forEach(function (r, i) { (cd.by[r.id] || []).forEach(function (c) { if (c.IsValid()) { c.AddClass(i === 0 ? "D2PTRec1" : "D2PTRec2"); DR.marked.push(c); if (DR.paint) edge(c, "2px solid " + DR.paint.ac + (i ? "80" : "")); } }); });
}
function drPaint(v) {                    // Valve's cards and slots cannot take our layout: the own colours are put on their few marks by hand
  var key = v < 1000 ? 0 : Math.floor(v / 10), c = {}, left = 3; if (v < 0 || key === DR.paintKey) return; DR.paintKey = key; DR.paint = null; if (!key) return;
  [["bg", 0], ["tx", 1], ["ac", 4]].forEach(function (x) { opShade("c" + x[1], DR.data, function (hex) { c[x[0]] = hex; if (--left || key !== DR.paintKey) return; if (c.bg && c.tx && c.ac) { DR.paint = c; DR.lastKey = DR.lastSlots = ""; } else DR.paintKey = -1; }); });
}
function drTheme(box, v) {              // our box, and the whole pick screen for the marks on Valve's own cards and slots
  var ctx = $.GetContextPanel(); if (opDress(box, v, "pick")) { box.RemoveClass("Built"); drBuild(); }      // the own colours empty the box
  opStyleSet(box, v); ctx.AddClass("D2PTThemed"); opStyleSet(ctx, v); drPaint(v);
}
function drVisible() {                 // the dump showed several DOTAHudPreGame instances (600x306, 544x306 previews): only the full-screen one counts, see drTick1
  var ctx = $.GetContextPanel();
  var hp = ctx.FindChildTraverse("HeroPickScreen");
  return !!hp && hp.actuallayoutwidth > 0 && !ctx.BHasClass("StrategyVisible") && !ctx.BHasClass("StrategyPhase");
}
function drTick(force) { drTick1(force); $.Schedule(0.5, drTick); }
function drSafe(what, f) { try { f(); } catch (e) { drLogOnce("err" + what + e, what + " error " + e + " " + String(e.stack || "").slice(0, 300)); } }
function drSlotsOnly() {                 // the last picks land when the pick screen has already turned into the strategy screen: the role icons follow
  var rd = drRead(); if (!rd) return;
  if (!DR.afterPick) { DR.afterPick = true; DR.foeTry = 0; }      // Valve hides accounts while heroes are picked (patch of 28 Feb 2023): ask once more when it is over
  drSafe("foes", function () { drFoes(rd); });
  var key = "s" + rd.enemies.join(","); if (!rd.enemies.length || key === DR.lastSlots) return;
  DR.lastSlots = key; drEnemySlots(rd); drLog("slots after the pick: enemies=" + rd.enemies.join(",") + " eroles=" + rd.eroles.map(function (r) { return r.pos; }).join(""));
}
function drTick1(force) {
  try {
    var box = drBuild();
    if (box) {
      var ctx = $.GetContextPanel(), full = ctx.actuallayoutwidth >= 1000 && !ctx.BHasClass("Hidden"), vis = full && drVisible(); DR.tickN++;      // counted in the strategy screen too: with the count standing still the ten cards could stay empty there
      if (!full && !DR.wasVis) return;                   // a match is on, or this is one of the small copies: nothing to do
      dbgTick(vis);
      box.SetHasClass("Show", vis);
      if (vis && !DR.wasVis) {                           // a new draft: same theme and language as the panel, fresh own-hero data
        DR.pool = {}; DR.foes = null; DR.foeTry = 0; DR.afterPick = false; DR.ten = null; DR.sentRole = 0;
        opNum("style.png", DR.data, function (v) { drTheme(box, v); DR.lastKey = ""; drLog("style=" + v); });
      } else if (vis && DR.tickN % 6 === 5) {            // changed in the settings during the picks
        opNum("style.png", DR.data, function (v) { if (v >= 0 && v !== OPS.last) { drTheme(box, v); DR.lastKey = ""; drLog("style=" + v); } });
      }
      DR.wasVis = vis; if (full) drSafe("ten", drTen);
      if (vis) {
        if (DR.tickN % 2 === 0 || !DR.cards) {
          DR.cards = drCards();
          if (DR.cards) drLogOnce("cards", "grid cards found: " + DR.cards.n + ", taken=" + Object.keys(DR.cards.taken).join(","));
          else drLogOnce("nogrid", "HeroGrid not found");
        }
        var rd = drRead();
        if (rd) {
          if (DR.auto && rd.role > 0) DR.pos = rd.role;       // role comes from the slot's LaneSelection__* class (slot order is NOT role order)
          if (!DR.pos) DR.pos = 1;
          if (rd.role > 0 && DR.sentRole !== rd.role) { DR.sentRole = rd.role; drSendRole(rd.role); }
          drPool(DR.pos); drSafe("foes", function () { drFoes(rd); });
          var key = DR.pos + "|" + rd.enemies.join(",") + "|" + rd.allies.join(",") + "|" + Object.keys(rd.taken).join(",");
          if (key !== DR.lastKey || force) {
            DR.lastKey = key;
            drSafe("slots", function () { drEnemySlots(rd); });
            var all = drRank(DR.pos, rd.enemies, rd.allies, rd.taken), res = all.filter(function (r) { return !r.rare; });
            drSafe("panel", function () { drRender(res, rd); });
            drSafe("own", function () { drOwn(all, rd.taken); }); drSafe("grid", function () { drMarkGrid(res); });
            drLog("role=" + rd.role + " roles=" + rd.roles.join("") + " pos=" + DR.pos + " enemies=" + rd.enemies.join(",") + " allies=" + rd.allies.join(",") + " eroles=" + rd.eroles.map(function (r) { return r.pos + (r.p < 0.7 ? "/" + r.alt : "") + ":" + Math.round(r.p * 100); }).join(",") + " top=" + res.slice(0, 5).map(function (r) { return r.id + ":" + r.score.toFixed(1); }).join(","));
          }
        } else drLogOnce("noslots", "team slot panels not found");
      } else if (full) drSafe("after", drSlotsOnly);
    } else drLogOnce("nobox", "D2PTDraft panel missing");
  } catch (e) { drLogOnce("err" + e, "tick error " + e); }
}
if (typeof $ !== "undefined" && typeof module === "undefined") $.Schedule(1.0, function () { drLog("loaded, picks=" + Object.keys(DRAFT_DATA.cnt).length); drTick(); });
if (typeof module !== "undefined") module.exports = { drScore: drScore, drRank: drRank, DRAFT_DATA: typeof DRAFT_DATA !== "undefined" ? DRAFT_DATA : null };

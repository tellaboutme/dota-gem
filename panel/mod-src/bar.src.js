// ---- the Gem bar (overlay): FPS, ping, CPU, GPU, memory, clock. The same code runs in the menu and in the match HUD (OP_BAR_HUD) ----
// The service draws the whole bar as one picture (render.bar): Dota only offers its own fonts to scripts, and this way the bar has the panel's font and colours exactly.
var GB = { n: 0, box: null, c: null, rev: -1, pos: {}, off: false, img: null, seq: 0, lost: 0 };
function gbRoot() {                      // in a match the script sits in the shop's layout (hud_reborn.xml itself cannot be compiled: it names videos closed in Dota's archive), so the bar goes to the top of the HUD
  if (GB.root && GB.root.IsValid()) return GB.root;      // asked several times a second, and a search through the whole HUD is not free
  var p = $.GetContextPanel(); while (OP_BAR_HUD && p.GetParent()) p = p.GetParent();
  var h = OP_BAR_HUD && p.FindChildTraverse("Hud"); if (h) GB.root = h; return h || p;      // not the very top (base_hud.xml): styles do not reach it, and a hidden bar stayed on the screen (seen 2026-12-25)
}
function gbGraph() { return GB.graph && GB.graph.IsValid() ? GB.graph : GB.graph = OP_BAR_HUD ? gbRoot().FindChildTraverse("NetGraph") : null; }
function gbLog(m) { if (GB.data && GB.data.IsValid()) opNum("log.png?m=" + encodeURIComponent((OP_BAR_HUD ? "BAR hud " : "BAR menu ") + m), GB.data, function () {}); }
function gbP(par, cls, id) { var p = $.CreatePanel("Panel", par, id || ""); if (cls) p.AddClass(cls); p.hittest = false; return p; }
function gbBuild() {
  var root = gbRoot(), old = root.FindChildTraverse("GemBar"); if (old) old.DeleteAsync(0);
  GB.box = gbP(root, OP_BAR_HUD ? "GBHud" : "GBMenu", "GemBar"); GB.data = gbP(root, "", "GemBarData"); GB.at = GB.place = ""; GB.img = null; GB.busy = GB.again = GB.was = undefined;
  if (!OP_BAR_HUD) GB.box.SetPanelEvent("oncontextmenu", gbHome);      // not in a match: there a right click is an order to walk
  gbDrag(GB.box, function () { return GB.c ? GB.c.ovanim : 1; }, function (x, y) { GB.pos[GB.place] = [x, y]; GB.at = ""; opNum("move.png?w=" + GB.place + "&x=" + x + "&y=" + y, GB.data, function () {}); gbLog("moved " + GB.place + " " + x + "," + y); });
}
function gbHome() { if (GB.c && GB.c.ovlock) return; GB.pos[GB.place] = null; GB.at = ""; gbPlace(); opNum("move.png?w=" + GB.place + "&x=-1", GB.data, function () {}); }

// ---- dragging with the left button, shared by the bar and the Gem button. The panel itself follows the cursor and leans into the turn, sticks to the edges and settles.
// anim() 0 = at once, 1 = smooth, 2 = springy; done(x, y) in per mille of the screen, x > 500 is the right edge
function gbDrag(p, anim, done) {
  var on = 0, W, H, k, w, h, L, T, c0, x, y, lean, root;      // sizes and places in layout pixels (1080 lines), the cursor in screen pixels
  function cur() { var c = GameUI.GetCursorPosition(); return [c[0] / k, c[1] / k]; }
  function show(lift) { p.style.transform = "translateX(" + x.toFixed(1) + "px) translateY(" + y.toFixed(1) + "px) rotateZ(" + lean.toFixed(2) + "deg) scale3d(" + lift + ", " + lift + ", 1)"; }
  function step(run) {
    if (run !== on || !p.IsValid()) return;
    var c = cur(), a = anim(), q = a ? 0.38 : 1, dx = c[0] - c0[0] - x, dy = c[1] - c0[1] - y; x += dx * q; y += dy * q; lean += ((a === 2 ? Math.max(-7, Math.min(7, dx * 0.16)) : 0) - lean) * 0.25;
    show(a ? 1.06 : 1); $.Schedule(0, function () { step(run); });
  }
  p.SetDraggable(true);
  $.RegisterEventHandler("DragStart", p, function (id, drag) {
    root = p.GetParent(); k = root.actualuiscale_x || 1; W = root.actuallayoutwidth / k; H = root.actuallayoutheight / k;
    var g = $.CreatePanel("Panel", root, ""), at = p.GetPositionWithinWindow(); g.hittest = false; g.style.width = "1px"; g.style.height = "1px"; g.style.opacity = "0.01"; drag.displayPanel = g; drag.offsetX = 0; drag.offsetY = 0;
    w = p.actuallayoutwidth / k; h = p.actuallayoutheight / k; L = at.x / k; T = at.y / k; c0 = cur(); x = y = lean = 0;
    p.RemoveClass("GBSettle"); p.AddClass("GBDrag"); step(++on); return true;
  });
  $.RegisterEventHandler("DragEnd", p, function (id, ghost) {
    var run = ++on, c = cur(), right = L + w / 2 > W / 2, w2 = p.actuallayoutwidth / k || w, L0 = right ? L + w - w2 : L;      // the Gem button folds while it moves; its outer edge stays
    if (ghost && ghost.IsValid()) ghost.DeleteAsync(0);
    var sx = L0 + x, sy = T + y, l = Math.max(8, Math.min(W - w2 - 8, L0 + c[0] - c0[0])), t = Math.max(8, Math.min(H - h - 8, T + c[1] - c0[1]));
    if (l < 26) l = 8; else if (W - l - w2 < 26) l = W - w2 - 8; else if (Math.abs(l + w2 / 2 - W / 2) < 18) l = (W - w2) / 2;
    if (t < 26) t = 8; else if (H - t - h < 26) t = H - h - 8;
    var far = l + w2 / 2 > W / 2; done(Math.round(1000 * (far ? l + w2 : l) / W), Math.round(1000 * t / H)); gbEdge(p, far, far ? W - l - w2 : l, t);
    x = sx - l; y = sy - t; lean = 0; if (anim()) show(1.06); else { x = y = 0; show(1); }
    $.Schedule(0.03, function () {
      if (run !== on || !p.IsValid()) return; p.RemoveClass("GBDrag"); p.AddClass("GBSettle"); p.SetHasClass("GBSpring", anim() === 2); x = y = 0; show(1);
      $.Schedule(0.6, function () { if (run !== on || !p.IsValid()) return; p.RemoveClass("GBSettle"); try { p.ClearPropertyFromCode("transform"); } catch (e) {} });
    });
    return true;
  });
}
function gbEdge(p, right, side, top) { p.style.horizontalAlign = right ? "right" : "left"; p.style.marginLeft = right ? "0px" : side.toFixed(1) + "px"; p.style.marginRight = right ? side.toFixed(1) + "px" : "0px"; p.style.marginTop = top.toFixed(1) + "px"; }

function gbPlace() {                     // m = menu, p = picks, g = match: each has its own place
  var root = gbRoot(), k = root.actualuiscale_x || 1, W = root.actuallayoutwidth / k, H = root.actuallayoutheight / k, h = GB.h || 34; if (!(W > 0)) return;
  var d = { m: [980, 72], p: [996, 961], g: [996, 7] }[GB.place], q = GB.pos[GB.place] || d, key = [GB.place, q, Math.round(W), Math.round(h)].join(); if (GB.at === key || GB.box.BHasClass("GBDrag") || GB.box.BHasClass("GBSettle")) return;
  GB.at = key; gbEdge(GB.box, q[0] > 500, q[0] > 500 ? W * (1 - q[0] / 1000) : W * q[0] / 1000, Math.max(0, Math.min(H - h - 4, H * q[1] / 1000)));
}
function gbSkin() {
  var c = GB.c, b = GB.box; if (!c) return;
  b.SwitchClass("round", "GBRound" + c.ovround); b.SetHasClass("Bare", c.ovfill === 3); b.hittest = !c.ovlock; b.SetDraggable(!c.ovlock); GB.at = ""; GB.soft = true;      // a new look fades in; the numbers of every second just change
}
function gbCfg() {                       // one small question; the settings are read again only when something has changed
  if (!GB.data) return; if (GB.busy) { GB.again = true; return; } GB.busy = true;      // one round at a time: a late old answer must never win over a new one
  var data = GB.data, done = function () { if (data !== GB.data) return; GB.busy = false; if (GB.again) { GB.again = false; gbCfg(); } };
  opNum("bar.png?k=rev", data, function (r) {
    if (r < 0 || r === GB.rev) return done();
    var qs = OP_DATA.ov.map(function (g, i) { return i; }).concat(["mx", "my", "px", "py", "gx", "gy"]), got = {}, left = qs.length;
    qs.forEach(function (q) { opNum("bar.png?k=" + q, data, function (v) {
      got[q] = v; if (--left) return; for (var i = 0; i < qs.length; i++) if (got[qs[i]] < 0) return done();            // an answer is missing: ask again next time
      var c = {}; OP_DATA.ov.forEach(function (g, i) { var n = got[i]; g.forEach(function (o) { c[o[0]] = n % o[1]; n = Math.floor(n / o[1]); }); });
      ["m", "p", "g"].forEach(function (w) { GB.pos[w] = got[w + "x"] <= 1000 && got[w + "y"] <= 1000 ? [got[w + "x"], got[w + "y"]] : null; }); GB.c = c; GB.rev = r; gbSkin(); gbTick1();
      done();
    }); });
  });
}
function gbWhere() {                     // "" = not shown now
  GB.edit = !OP_BAR_HUD && OP.open && OP.screen === "overlay"; if (GB.edit) return "m";
  var c = GB.c; if (!c || GB.off || !c.bar) return "";
  if (!OP_BAR_HUD) return c.bar === 2 || gbRoot().BHasClass("IsInGame") ? "m" : "";            // Dota hides its whole menu while the match itself is on the screen, so there are never two bars
  var s = Game.GetState(); return s >= 8 && s <= 11 ? "g" : s >= 4 && s <= 7 && c.ovpick ? "p" : "";
}
function gbCount(cb) {                   // twelve frames in a row tell the FPS; nothing runs in between
  var n = 0, t0 = Date.now(); (function step() { if (n++ < 12) return $.Schedule(0, step); var d = Date.now() - t0; cb(d > 0 ? Math.min(999, Math.round(12000 / d)) : 0); })();
}
function gbNative(net, id) { var l = net && net.FindChildTraverse(id), v = l ? parseInt(l.text, 10) : NaN; return v > 0 ? v : 0; }
function gbNet(hide) { var net = gbGraph(); if (net) net.style.opacity = hide ? "0" : "1"; return net; }
function gbDraw(f, p) {                  // asks for the next picture and swaps it in when it has arrived; the old one stays until then
  var my = ++GB.seq, ui = gbRoot().actualuiscale_x || 1, im = $.CreatePanel("Image", GB.box, ""), n = 0; im.AddClass("GBImg"); im.hittest = false; var soft = GB.soft; GB.soft = false; if (soft) im.AddClass("Soft");
  im.SetImage(GB_BASE + "ov.png?k=" + Math.round(100 * ui) + (f ? "&f=" + f : "") + (p ? "&p=" + p : "") + "&n=" + Date.now());
  (function poll() {
    if (!im.IsValid()) return; if (my !== GB.seq) return im.DeleteAsync(0);
    var w = im.contentwidth, h = im.contentheight; if (!(w > 1 && h > 1)) { if (++n < 60) return $.Schedule(0.05, poll); im.DeleteAsync(0); if (++GB.lost > 3) GB.box.RemoveClass("Ready"); return; }      // the service is off
    var px = ui * Math.max(0.5, Math.min(3, Math.round(100 * ui) / 100)); GB.lost = 0; w = (w / px).toFixed(1) + "px"; GB.h = h / px; h = GB.h.toFixed(1) + "px"; im.style.width = w; im.style.height = h; if (GB.w !== w) { GB.w = w; GB.box.style.width = w; } GB.box.style.height = h; GB.box.style.borderRadius = ([2, 9, 17][GB.c.ovround] * GB.h / 34).toFixed(1) + "px";      // the shadow has the corners of the picture at every size
    im.AddClass("Shown"); GB.box.AddClass("Ready"); if (GB.img && GB.img.IsValid()) { if (soft) GB.img.DeleteAsync(0.22); else { GB.img.RemoveClass("Shown"); GB.img.DeleteAsync(0); } } GB.img = im; gbPlace();
  })();
}
function gbFade(on) {                    // appears and leaves softly: first the place, then the light, and the other way round
  var b = GB.box; if (on) b.AddClass("On"); else b.RemoveClass("Lit");
  $.Schedule(on ? 0.03 : 0.22, function () { if (b.IsValid() && GB.was === on) { if (on) b.AddClass("Lit"); else b.RemoveClass("On"); } });
}
function gbTick1() {
  if (!GB.box || !GB.box.IsValid()) { gbBuild(); gbSkin(); }
  if (GB.n % 12 === 0 || !GB.c) gbCfg();
  var w = gbWhere(), on = w !== "" && !!GB.c; if (w && w !== GB.place) { GB.place = w; GB.at = ""; }
  if (on !== GB.was) { GB.was = on; gbFade(on); gbLog((on ? "shown " : "hidden ") + w + " state=" + Game.GetState()); if (!on) gbNet(false); }
  if (!on || !OP_BAR_HUD && !gbRoot().BReadyForDisplay()) return; gbPlace();      // during a match the menu is hidden behind it: its bar was drawn there every second for nobody
  var net = gbGraph(), f = gbNative(net, "NetGraph_FPS"), p = gbNative(net, "NetGraph_PING"); gbNet(f && GB.c.ovfps);      // Dota's own FPS counter stood in the same corner; it goes on counting unseen
  if (f || !GB.c.ovfps) gbDraw(f, p); else gbCount(function (c) { gbDraw(c, p); });
  if (f && !GB.cmp) { GB.cmp = true; gbCount(function (c) { gbLog("fps native=" + f + " counted=" + c + " ping=" + p); }); }
}
function gbTen() {                      // the ten players of the match, Radiant first; Game.GetAllPlayerIDs() is empty here
  var l = [], all = []; for (var id = 0; id < 24; id++) all.push(Game.GetPlayerInfo(id));
  [2, 3].forEach(function (team) { var t = all.filter(function (p) { return p && p.player_team_id === team; }).sort(function (a, b) { return a.player_id - b.player_id; }).slice(0, 5); for (var i = 0; i < 5; i++) l.push(t[i] && t[i].player_selected_hero_id > 0 ? t[i] : null); }); return l;
}
function gbScore() {                    // the match is over and its score is on the screen: Gem gets it from here, the sites learn of the match minutes later
  if (Game.GetState() !== 11) { GB.scored = false; return; } if (GB.scored || !GB.data) return; var w = Game.GetGameWinner(), ten = gbTen(); if (w !== 2 && w !== 3 || ten.indexOf(null) >= 0) return; GB.scored = true;
  var d = ten.map(function (p) { var i = p.player_id; return [p.player_selected_hero_id, p.player_kills, p.player_deaths, p.player_assists, Players.GetLastHits(i), Players.GetGoldPerMin(i), Players.GetXPPerMin(i)].map(function (x) { return Math.max(0, Math.round(x) || 0); }).join("."); }).join();
  opNum("score.png?w=" + w + "&t=" + Math.round(Game.GetDOTATime(false, false)) + "&d=" + d, GB.data, function (v) { gbLog("score " + (v < 0 ? "lost" : "told")); });
}
function gbHeroes() {                    // the last two picks land when the pick screen is already gone, and its helper with it: the ten heroes are told once more from the match itself
  var s = Game.GetState(); if (s < 6 || s > 10) { GB.told = ""; return; } if (GB.n % 4 || !GB.data) return;
  var l = gbTen().map(function (p) { return p ? p.player_selected_hero_id : 0; });
  var h = l.join(); if (h === GB.told) return; GB.told = h; opNum("live.png?h=" + h, GB.data, function (v) { if (v < 0) GB.told = ""; else gbLog("heroes " + l.filter(function (x) { return x; }).length); });
}
function gbTick() {
  try { if (OP_BAR_HUD) { GameUI.CustomUIConfig().opBar = GBKEY; gbHeroes(); gbScore(); } gbTick1(); GB.n++; } catch (e) { if (GB.err !== String(e)) { GB.err = String(e); gbLog("error " + e); } }
  $.Schedule(GB.c && GB.was ? [1, 2, 4][GB.c.ovrate] : 1.5, gbTick);
}
function gbToggle(i) { if (GB.c && GB.c.ovkey === i + 1) { GB.off = !GB.off; gbTick1(); return true; } return false; }
// What the menu's script needs from the match HUD when a hotkey is pressed (see opKeys): the bar's own key, whether the player is typing, and Dota's menu over the map, which only the HUD can bring up.
// Published at every tick, because Dota makes the shared object anew for every map.
function gbTyping(i) {                    // Delete, Home and End belong to the text while there is some
  var r = gbRoot(); return [[r, "ChatInput"], [r.FindChildTraverse("PreGame"), "ChatInput"], [r, "SearchTextEntry"], [r, "EditBuildTitle"]].some(function (x) { var f = x[0] && x[0].FindChildTraverse(x[1]); return !!f && (f.BHasKeyFocus() || f.BHasDescendantKeyFocus()) && (f.text !== "" || !!(OP_DATA.binds[i] || [])[2]); });
}
var GBKEY = { key: gbToggle, cfg: gbCfg, typing: gbTyping, menu: function () { var r = gbRoot(), b = r.BReadyForDisplay() && r.FindChildTraverse("DashboardButton"); if (b) $.DispatchEvent("Activated", b, "mouse"); } };
$.Schedule(OP_BAR_HUD ? 1.0 : 2.0, gbTick);

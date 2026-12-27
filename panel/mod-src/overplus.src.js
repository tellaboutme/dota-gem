"use strict";
// Gem: player statistics in the Dota main menu. All pictures come from the local service (serve.py).
// It never reads match data and hides itself while a game is running.
/*DATA*/
var OP = { accN: 0, reg: {}, bind: "", pages: ["main", "settings", "overlay", "match", "menubg"], base: "http://127.0.0.1:27140/", open: false, screen: "main", state: -1, img: null, n: 0, tipFor: -1, bars: [], nums: [], inGame: false, late: 0, home: "main", hov: "", backs: [], lives: [], plates: [], down: [], stale: [], typing: ["OPSearch", "SKFind", "SKHeroFind"] };
function opId(id) { return $.GetContextPanel().FindChildTraverse(id); }
function opSeen() { return $.GetContextPanel().BReadyForDisplay(); }      // false while the menu is hidden behind a match
function opInGame() { var s = Game.GetState(); return s > 0 && s < 11 || $.GetContextPanel().BHasClass("IsInGame"); }      // the class comes only when the map is on the screen, the state already with the picks

// Loads one picture; cb(image panel or null). Dota never loads a picture whose opacity is exactly 0, so a waiting one is almost invisible instead.
// If the game does not tell the size, the picture is shown after a second anyway (seen 2026-12-24: the panel stayed empty).
function opLoad(url, parent, cb) {
  var img = $.CreatePanel("Image", parent, ""), t0 = Date.now();
  img.AddClass("OPImg"); img.hittest = false;
  img.SetImage(OP.base + url + (url.indexOf("?") < 0 ? "?" : "&") + "n=" + Date.now() + "_" + (++OP.n));
  (function poll() {
    if (!img.IsValid()) return;
    var sized = img.contentwidth > 0 && img.contentheight > 0;
    if (sized || Date.now() - t0 > 1000) {
      if (!OP.sized) { OP.sized = true; opLog("first picture " + (sized ? "ok" : "WITHOUT SIZE") + " after " + (Date.now() - t0) + " ms, " + [img.contentwidth, img.contentheight, img.desiredlayoutwidth, img.actuallayoutwidth].join("/")); }
      return cb(img);
    }
    $.Schedule(0.03, poll);
  })();
}
function opNumber(url, cb) { opNum(url, opId("OPData"), cb); }

function opShow(action, done) {              // send an action, swap the picture when the new one is ready (no blinking)
  var mine = ++OP.late, q = OP.q = (OP.q || 0) + 1;
  if (action) opTip(-1, true);          // new data alone does not take the card away from under the cursor
  opLoad("panel.png?q=" + q + "&a=" + encodeURIComponent(action), opId("OPPics"), function (im) {
    if (mine !== OP.late || !OP.open) { if (im) im.DeleteAsync(0); return; }
    if (!OP.first) OP.first = Date.now() - OP.t0 || 1; opSwap(im, !!done); if (done) done(); opId("OPRoot").AddClass("In"); opAfter(mine, q);
  });
}
function opAfter(mine, q) {               // the picture of page q is on the screen: what is on it?
  gbCfg(); if (OP.screen === "menubg") opBack(); opNumber("page.png?q=" + q, function (v) { if (mine !== OP.late) return; if (v >= 0) opPage(v); opSync(false); });      // in this order: opSync has to know whether the page is still loading
  opLook(); opNumber("style.png", opGemLook);      // asked only now: before the answer the service still had the previous theme
  [0, 1].forEach(function (k) { opNumber("form.png?q=" + q + "&k=" + k, function got(v) { if (mine !== OP.late) return; if (v >= 0) opForm(k, v); else opNumber("form.png?q=" + q + "&k=" + k, got); }); });
}
function opHome() { if (opInGame() && !OP.liveSeen) return "open:live"; return "open:" + (OP.once ? OP.screen : "start"); }
function opAdopt() {                      // the picture taken in advance becomes the picture of the panel
  var im = OP.warm && OP.warm.IsValid() ? OP.warm : null; OP.warm = null; if (!im) return;
  if (OP.img && OP.img.IsValid()) OP.img.DeleteAsync(0); OP.img = null; im.SetParent(opId("OPPics")); opSwap(im, true);
}
function opFirst() {                      // opening: the picture is here already, taken in advance or left from the last time; the service only says whether it is still right
  opAdopt(); if (opInGame() && !OP.liveSeen) { if (OP.img && OP.img.IsValid()) OP.img.DeleteAsync(0); OP.img = null; opShow(opHome()); OP.liveSeen = true; return; }      // the first opening in a match: the ten players of this match, not the page of the last time
  if (!OP.img || !OP.img.IsValid()) return opShow(opHome());
  var mine = ++OP.late, q = OP.q = (OP.q || 0) + 1; OP.first = Date.now() - OP.t0 || 1; OP.ahead = true;
  $.Schedule(0, function () { if (OP.open && mine === OP.late) opId("OPRoot").AddClass("In"); });
  opNumber("open.png?q=" + q + "&a=" + encodeURIComponent(opHome()), function (v) { if (mine !== OP.late || !OP.open) return; if (v === 1) opAfter(mine, q); else opShow(""); });
}
function opWarm() {                       // the menu is closed: take the picture of the page it will open on
  if (OP.open || opInGame()) return;
  opLoad("panel.png?q=0&a=" + encodeURIComponent(opHome()), opId("OPData"), function (im) {
    if (!(im.contentwidth > 1) && (OP.warmTry = (OP.warmTry || 0) + 1) < 6) $.Schedule(3, opWarm);      // seen 2026-12-24 while a map was loading: no picture came at all
    if (OP.open || !(im.contentwidth > 1)) return im.DeleteAsync(0); OP.warmTry = 0; if (OP.warm && OP.warm.IsValid()) OP.warm.DeleteAsync(0); OP.warm = im;
  });
}
function opReady(i) {                     // the buttons of the pages, one page at a time while nobody looks, not all of them in the frame of the first opening
  var l = OP.pages; OP.built = OP.built || 0;
  while (OP.built < l.length && (i === undefined || OP.built <= i)) { opBuildHits(l[OP.built], OP_DATA.hits[l[OP.built]]); if (++OP.built === l.length) opSizer(); }
  if (i !== undefined) { if (OP.built < l.length) $.Schedule(0.15, function () { opReady(i + 1); }); else { if (!OP.once) opDry(true); $.Schedule(2.0, skReady); } }
}
function opDry(on) {                      // a rehearsal while the menu is still loading: everything is laid out and the lights are fetched once, unseen and without catching clicks, so the first opening is as light as the later ones
  var r = opId("OPRoot"); if (on && (OP.open || opInGame()) || !on && !OP.dry) return; OP.dry = on;
  r.SetHasClass("Dry", on); r.hittest = r.hittestchildren = !on;
  if (on) { opAdopt(); opNewYear(OP.year || 0, OP.k || 1); $.Schedule(1.5, function () { opDry(false); }); }
}
function opSwap(im, now) {              // the new picture fades in over the old one, which leaves only when it is covered (a see-through panel must not blink)
  var old = OP.img; OP.img = im; im.SetHasClass("Now", !!now || !old); im.AddClass("Ready"); if (!old || !old.IsValid()) return;
  if (now) return old.DeleteAsync(0.05);
  $.Schedule(0.2, function () { if (old.IsValid()) old.AddClass("Gone"); }); old.DeleteAsync(0.36);
}
function opPage(v) {                   // which page the service has drawn (a number typed into the search may be a player or a match)
  OP.away = v >= 10000; v %= 10000; var s = OP.pages[v % 5]; v = Math.floor(v / 5);
  OP.back = v % 2 === 1; v = Math.floor(v / 2); OP.wait = v % 2 === 1; v = Math.floor(v / 2);
  OP.days = [7, 30, 180][v % 3]; v = Math.floor(v / 3); OP.sel = OP_DATA.rows[v % 16] || ""; OP.nums.forEach(function (b) { b.visible = v < 16; });      // no numbers on the page: nothing to press or to light up there
  OP.backs.forEach(function (b) { b.visible = OP.back; }); OP.lives.forEach(function (b) { b.visible = OP.away; }); opId("OPBusy").SetHasClass("On", OP.wait); if (OP.wait) opSoon(90);
  if (s !== OP.screen) opScreen(s); if (OP.finding && !OP.wait) { OP.finding = false; if (s === "match") opId("OPSearch").text = ""; }
}
function opSoon(left) {                    // something on the page is still loading: look again quickly, not every two seconds
  var run = OP.soon = (OP.soon || 0) + 1; $.Schedule(0.15, function () { if (OP.open && OP.wait && run === OP.soon && left) { opSync(true); opSoon(left - 1); } });
}
// ---- movement: a soft plate glides from the pressed place to the new one while the pictures cross-fade
function opRect(key) { var l = OP_DATA.hits[OP.screen] || []; for (var i = 0; i < l.length; i++) if (l[i][0] === key) return l[i].slice(1); return null; }
function opPut(p, r) { p.style.position = (100 * r[0] / OP_DATA.w).toFixed(2) + "% " + (100 * r[1] / OP_DATA.h).toFixed(2) + "% 0px"; p.style.width = (100 * r[2] / OP_DATA.w).toFixed(2) + "%"; p.style.height = (100 * r[3] / OP_DATA.h).toFixed(2) + "%"; }
function opFly(from, to, col) {
  if (!from || !to) return; var f = $.CreatePanel("Panel", opId("OPFx"), ""); f.hittest = false; f.AddClass("OPFly"); if (OP.pal) f.style.backgroundColor = OP.pal[col]; opPut(f, from);
  $.Schedule(0.03, function () { if (f.IsValid()) { f.AddClass("Go"); opPut(f, to); } }); f.DeleteAsync(0.5);
}
function opMove(key) {                 // what glides where for a press
  var k = key.split(":")[0], r = opRect(key), page = [OP_DATA.x0 - 16, 92, OP_DATA.x1 - OP_DATA.x0 + 32, OP_DATA.h - 108];
  if (k === "sel") opFly(opRect("sel:" + OP.sel) || r, r, 2);
  else if (k === "days") opFly(opRect("days:" + OP.days) || r, r, 4);
  else if (k === "match") { var i = +key.slice(6), b = OP.bars[i], win = b.BHasClass("Win"); r = opRect("tip:" + i); OP.from = r = [r[0] + 3, win ? 256 : 272, r[2] - 6, 16]; OP.fromCol = win ? 5 : 6; opFly(r, page, OP.fromCol); }
  else if (k === "back") { if (OP.screen === "match" && OP.from) opFly(page, OP.from, OP.fromCol); OP.from = null; }
  else if (k === "mp") opFly(r, [OP_DATA.x0 - 10, 20, r[2], 60], 2);
  else if (r) opFly(r, r, 4);
}
function opPre(key) {                  // the cursor rests on a button: the service draws the page behind it in advance, so the click finds it ready
  OP.hov = key; if (!key || key === "close" || key === "home") return;
  $.Schedule(key.indexOf("tip:") === 0 ? 0.18 : 0.06, function () { if (OP.hov === key) opNumber("pre.png?a=" + encodeURIComponent(key.replace("tip:", "match:")), function () {}); });
}
function opForm(part, v) {                // which half of the strip each of the last 20 games stands in, for the light under the cursor
  for (var i = 0; i < 10; i++, v = v >> 1) { var g = OP.bars[part * 10 + i]; g.SetHasClass("Win", v > 1 && v % 2 === 1); g.SetHasClass("Loss", v > 1 && v % 2 === 0); }
}
function opShapes() {                    // the light under the cursor, the search field and the card of a game follow the corners and the size of the drawn panel
  var c = OP_DATA.corners[OP.corner === undefined ? 1 : OP.corner], k = OP.k || 1, key = c + "/" + k + "/" + OP.plates.length; if (OP.shape === key) return; OP.shape = key;
  OP.plates.concat([[opId("OPSearch"), 18, 0, 36], [opId("OPTip"), 14, 0, 172]]).forEach(function (a) { a[0].style.borderRadius = (k * Math.min(a[1] * c, a[3] / 2 - a[2])).toFixed(1) + "px"; if (a[2]) a[0].style.margin = (k * a[2]).toFixed(1) + "px"; });
}
function opSize(k) {                   // every size inside is a share of the panel, only the letters of the search field need to be told
  var p = opId("OPPanel"), top = OP.band ? OP_DATA.band : 0, b = opId("OPBody"), l = opId("OPLights"), f = opId("OPSearch"), px = function (v) { return Math.round(v * k) + "px"; };
  OP.k = k; p.style.width = px(OP_DATA.w); p.style.height = px(OP_DATA.h + top); b.style.height = px(OP_DATA.h); b.style.marginTop = px(top);
  l.style.width = px(OP_DATA.w); l.style.height = px(OP_DATA.garland);
  f.style.fontSize = px(15); f.style.padding = px(9) + " " + px(14) + " 0px " + px(14); if (OP.hint) { OP.hint.style.fontSize = px(15); OP.hint.style.marginTop = "0px"; }
  opShapes(); if (typeof skFit === "function") skFit();      // the skins section (skins.src.js) fits itself to the same size
}
function opSizer() {                   // the corner: the panel stretches with the cursor and is drawn anew at the passing size as often as the service answers
  var g = opId("OPSize"), root = opId("OPRoot"), on = 0, busy = false, last = 0;
  function want() {
    var ui = root.actualuiscale_x || 1, c = GameUI.GetCursorPosition(), x = Math.abs(c[0] / ui - root.actuallayoutwidth / ui / 2) * 2 / OP_DATA.w, y = Math.abs(c[1] / ui - root.actuallayoutheight / ui / 2) * 2 / (OP_DATA.h + (OP.band ? OP_DATA.band : 0));
    return Math.round(100 * Math.max(OP_DATA.zoom[0] / 100, Math.min(OP_DATA.zoom[1] / 100, Math.max(x, y))));
  }
  function step(run) {
    if (run !== on || !OP.open) return;
    var z = want(); opSize(z / 100);
    var q = Math.round(z / 3) * 3;      // passing sizes in steps of 3 %: the service has most of them ready after the first pull
    if (!busy && q !== last) { busy = true; last = q; opLoad("panel.png?z=" + q, opId("OPPics"), function (im) { busy = false; if (run === on && OP.open) opSwap(im, true); else im.DeleteAsync(0); }); }
    $.Schedule(0, function () { step(run); });
  }
  g.SetDraggable(true);
  $.RegisterEventHandler("DragStart", g, function (id, drag) {
    var d = $.CreatePanel("Panel", root, ""); d.hittest = false; d.style.width = "1px"; d.style.height = "1px"; d.style.opacity = "0.01"; drag.displayPanel = d; drag.offsetX = 0; drag.offsetY = 0;
    opTip(-1); OP.sizing = true; last = 0; step(++on); return true;
  });
  $.RegisterEventHandler("DragEnd", g, function (id, ghost) { on++; OP.sizing = false; OP.sizedAt = Date.now(); if (ghost && ghost.IsValid()) ghost.DeleteAsync(0); var z = want(); opSize(z / 100); opLog("size " + z); opShow("zoom:" + z); return true; });
}
function opSync(redraw) {              // size, snow, and "new data has arrived"
  opNumber("state.png", function (v) {
    if (!OP.open) return;
    opId("OPError").SetHasClass("On", v < 0); if (v < 0) { OP.lost = true; return; }
    var lang = v % 2; v = Math.floor(v / 2);
    var ny = v % 3; v = Math.floor(v / 3);
    var ver = v; opLang(lang);
    opNumber("zoom.png", function (z) { if (!OP.open || OP.sizing || z < 0) return; OP.band = ny > 0; opSize(z / 100); opNewYear(ny, z / 100); });
    var fresh = OP.state >= 0 && ver !== OP.state;
    OP.state = ver;
    if ((redraw || OP.wait) && (fresh || OP.lost)) opShow("");      // new data, or the service is back after an error. A page that is loading is never "already drawn": its data may have come between the picture and this answer
    OP.lost = false;
  });
}
function opNewYear(ny, k) {              // lights live in their own strip on top, snow falls over the whole screen behind the panel
  var key = ny + "/" + k + "/" + OP.gemLook, box = opId("OPLights"), snow = opId("OPSnow");
  if (OP.ny === key) return;
  OP.ny = key;
  var old = box.Children(); old.forEach(function (o) { if (!ny) o.RemoveClass("Ready"); o.DeleteAsync(ny ? 0.6 : 0.25); }); snow.SetHasClass("On", ny === 2); if (ny !== 2) $.Schedule(0.35, function () { if (!snow.BHasClass("On")) snow.RemoveAndDeleteChildren(); });
  if (ny) {
    for (var i = 0; i < 3; i++) (function (i) { opLoad("garland.png?l=" + i, box, function (im) { if (im) { im.AddClass("OPLight" + i); im.AddClass("Ready"); } }); })(i);
  }
  if (ny === 2 && !snow.GetChildCount()) $.Schedule(0.3, function () { opFlakes(snow, 0); });      // after the panel has settled, a few at a time: 56 pictures in one frame were felt as a hitch
}
function opFlakes(snow, from) {          // moved by CSS only, and only while the panel is open
  if (snow.GetChildCount() !== from || from >= 56) return;
  for (var j = from; j < from + 4; j++) {
    var f = $.CreatePanel("Image", snow, ""), s = 7 + j * 7 % 13; f.AddClass("OPFlake"); f.AddClass("Fall" + j * 5 % 12); f.AddClass("Slow" + j % 5); f.hittest = false;
    f.SetImage(OP.base + "flake.png?l=" + (s > 15 ? 2 : j % 2));
    f.style.width = s + "px"; f.style.height = s + "px"; f.style.position = (j * 61 % 100) + "% 0% 0px";
  }
  $.Schedule(0.05, function () { opFlakes(snow, from + 4); });
}
function opLang(l) {
  if (OP.lang === l) return;
  OP.lang = l; opId("OPError").text = l ? "Gem is not answering, connecting again…" : "Gem не отвечает, подключаюсь снова…";
  opPill();
  OP.hint = OP.hint || opId("OPSearch").FindChildTraverse("PlaceholderText"); if (OP.hint) OP.hint.text = l ? "Player or match ID" : "ID игрока или матча";      // Dota's own hint inside the field stands exactly where the typed text will
}
function opLog(m) { opNumber("log.png?m=" + encodeURIComponent("MENU " + m), function () {}); }
function opPress(i, how) {               // key i of OP_DATA.binds. One press can arrive twice, from the keyboard and through the menu it has just opened: count it once
  if (OP.typing.some(function (id) { var f = opId(id); return f && f.BHasKeyFocus(); })) return;      // Delete, Home and End are editing keys while a field is typed in
  if (how === "menu") { var f = opHolder(); if (f && f.paneltype === "TextEntry" && (f.text || OP_DATA.binds[i][2])) return; }      // Dota's own fields: the chat, the search for a friend
  var t = Date.now(); if (t - (OP.keyT || 0) < 250) return; OP.keyT = t;
  if (OP.bind && OP.open) { var w = OP.bind; if (w === "key") OP.key = i; opLog("bound " + w + " " + OP_DATA.binds[i][0]); return opAct("set:" + w + ":" + (i + (w === "ovkey" ? 1 : 0))); }
  if (OP.key === i) { opLog("key via " + how); opOpen(); } else if (!OP.open || OP.screen === "overlay") gbToggle(i);
  opHud("opBar", "key", i);
}
function opHolder() {                    // the panel of the menu that has the keyboard
  if (!OP.top) for (OP.top = $.GetContextPanel(); OP.top.GetParent();) OP.top = OP.top.GetParent();
  var h = OP.top; for (var n; (n = h.Children().filter(function (c) { return c.BHasKeyFocus() || c.BHasDescendantKeyFocus(); })[0]);) h = n; return h;
}
function opFocus() {                     // a button that had the input focus and is gone (a tile put anew, a hidden page) takes it along, and then no key reaches the menu, ours neither (seen 2026-12-25). Valve gives it back to its pages after a popup; so do we: when nobody has it, or when our closed panel still holds it and would eat Enter
  try {
    if (!OP.top) for (OP.top = $.GetContextPanel(); OP.top.GetParent();) OP.top = OP.top.GetParent();
    if (OP.open && opSeen() && !opId("OPRoot").BHasDescendantKeyFocus()) {      // something else of the menu holds the keyboard: our key would not close the panel (seen on the map 2026-12-25). Only a field that is typed in may keep it
      var h = opHolder(); if (h.paneltype !== "TextEntry") { if (OP.thief !== h.id) opLog("keyboard was with " + (OP.thief = h.id) + " " + h.paneltype); opId("OPRoot").SetFocus(); }
    } else if ((OP.open || !opInGame()) && opSeen() && (!OP.top.BHasDescendantKeyFocus() || !OP.open && opId("OPRoot").BHasDescendantKeyFocus())) { var p = OP.open ? opId("OPRoot") : OP.top.FindChildTraverse("DashboardPages"); if (p) p.SetFocus(); }
  } catch (e) {}
  $.Schedule(0.5, opFocus);
}
function opTick(run) {                   // run = which opening this loop belongs to: a quick close and open must not leave two loops
  if (!OP.open || run !== OP.run) return;
  if (opInGame() !== OP.over || OP.over && !opSeen()) return opClose();      // a match has begun or ended, or the player went back to the game
  opSync(true); if (!SK.on) opNumber("style.png", opGemLook);      // whatever happened to the last answer, the colours are right again in two seconds
  $.Schedule(2.0, function () { opTick(run); });
}

function opAct(key) {
  if (!key.indexOf("bind:")) opBind(key.slice(5)); else OP.bind = "";
  if (SK.ret && (key === "close" || key === "gear") && (OP.screen === "settings" || (OP.screen === "overlay" || OP.screen === "menubg") && key === "close")) return skShow(true);      // the settings were opened from the skins: one step back, not out
  if (key === "stats") { if (SK.ret) { SK.ret = false; opLeave(); } return; }
  if (key === "close") return opClose(); if (key.indexOf("set:") && key !== "overlay" && key !== "menubg" && key.indexOf("bg") && key !== "gear" && key.indexOf("preset:") && key !== "home") SK.ret = false;
  if (key === "skins") return skShow(true);
  if (key.indexOf("tip:") === 0) { var b = OP.bars[+key.slice(4)]; if (!b.BHasClass("Win") && !b.BHasClass("Loss")) return; key = key.replace("tip:", "match:"); }      // an empty place in the strip
  if (key === "back" && !OP.back || key === "live" && !OP.away) return;
  opMove(key);
  if (key === "gear") opScreen(OP.screen === "settings" ? OP.home : "settings");
  else if (key === "overlay" || key === "menubg") opScreen(key);
  else if (key.indexOf("sel:") === 0) opScreen("main");
  opShow(key === "gear" && SK.ret ? "gear:skins" : key);
  if (key === "set:theme:" + OP_DATA.own[0]) opMixer("t"); else if (key === "set:accent:" + OP_DATA.own[1]) opMixer("a");
}
// ---- an own theme or accent: the mixer of the gems (skins.src.js), beside it a small page in the colours the pick would make, below it ready ideas
function opMixer(kind) {                 // "t" the theme, "a" the accent, nothing: away with it
  var old = opId("OPMix"), p = OP.pal; if (old) { old.RemoveClass("On"); old.DeleteAsync(0.16); OP.mixing = null; opMiss(); } if (!kind || !p) return;
  var en = OP.lang === 1, back = skP("Button", opId("OPPanel"), "OPMix"), b = skP("Panel", back, "OPMixBox"), row, side, ideas, m, want, busy, last, l = [];
  back.SetPanelEvent("onactivate", function () { opMixer(); }); b.hittest = true; b.style.uiScale = (100 * (OP.k || 1)).toFixed(1) + "%"; b.SetPanelEvent("onactivate", opMiss);
  l.push(skL(b, kind === "t" ? en ? "Your theme" : "Своя тема" : en ? "Your accent" : "Свой акцент", "OPMixHead")); l.push(skL(b, kind === "t" ? en ? "Pick one colour, the rest is matched to it. Pale makes a light theme" : "Выбери один цвет, остальные подберутся сами. Бледный даст светлую тему" : en ? "Its shade is adjusted so that it can be read on the theme" : "Оттенок сам подстроится, чтобы читаться на теме", "OPMixSay"));
  row = skP("Panel", b, "", "OPMixRow"); side = skP("Panel", row, "OPMixTry"); side.hittest = false;
  function draw(hex) {                   // the service draws the page; while it does, only the last wish is remembered
    want = hex; if (busy) return; busy = true;
    opLoad("try.png?" + kind + "=" + hex.slice(1) + "&k=" + Math.round(100 * (OP.k || 1) * ($.GetContextPanel().actualuiscale_x || 1)), side, function (im) {
      busy = false; if (!side.IsValid()) return; if (!(im.contentwidth > 0)) im.DeleteAsync(0); else { im.AddClass("Now"); im.AddClass("Ready"); if (last && last.IsValid()) last.DeleteAsync(0.2); last = im; }      // no fading here: it took longer than the old picture stayed, and a dragged point made it blink
      if (want !== hex) draw(want);
    });
  }
  m = skMixer(skP("Panel", row, "", "OPMixIn"), "OPMix", en ? ["Apply", "Cancel"] : ["Готово", "Отмена"], function (hex) { opMixer(); opShow("own:" + kind + ":" + hex.slice(1)); }, function () { opMixer(); }, draw);
  ideas = skP("Panel", b, "", "OPMixRow"); l.push(skL(ideas, kind === "t" ? en ? "Ready ones" : "Готовые" : en ? "Go with the theme" : "Подходят к теме", "OPMixName"));
  function idea(c) { var q = skP("Button", ideas, "", "OPMixIdea"); q.style.backgroundColor = c; q.SetPanelEvent("onactivate", function () { m.show(skParse(c)); }); }
  if (kind === "t") OP_DATA.seeds.forEach(function (c) { idea("#" + c); }); else [0, 1, 2, 3, 4, 5].forEach(function (i) { var at = skP("Panel", ideas, ""); opShade("s" + i, opId("OPData"), function (c) { if (c && at.IsValid()) { ideas = at; idea(c); } }); });
  OP.mixDye = function (p) { if (!b.IsValid()) return; b.style.backgroundColor = p[0]; b.style.border = "1px solid " + p[2] + "50"; l.forEach(function (x, i) { x.style.color = i === 1 ? p[2] : p[1]; });
  (function dye(q) { q.Children().forEach(function (c) { if (c.BHasClass("SKMixText")) { c.style.backgroundColor = p[3]; c.style.color = p[1]; } else if (c.BHasClass("SKMixName")) c.style.color = p[2]; else if (c.BHasClass("SKMain")) { c.style.backgroundColor = p[4]; c.Children()[0].style.color = p[0]; } else if (c.BHasClass("SKSecond")) { c.style.backgroundColor = p[3]; c.Children()[0].style.color = p[1]; } else dye(c); }); })(b); }; OP.mixDye(p);      // the press that opens it may have changed the theme: opPaint() calls this again
  opShade(kind + "0", opId("OPData"), function (c) { if (back.IsValid()) m.show(skParse(c || "#4a0f22")); }); OP.mixing = kind; $.Schedule(0.02, function () { if (back.IsValid()) back.AddClass("On"); });
}
function opLeave() { opScreen(OP.home); opShow("open:main"); }      // from the settings back to the page they were opened on
function opLook() { opNumber("look.png", function (v) { if (v < 0) return; if (OP.lookWas !== v) { OP.lookWas = v; opPill(); } ["OPSkins", "OPSearch", "OPError"].forEach(function (id) { var p = opId(id); for (var i = 0; i < 4; i++) { p.SetHasClass("OPF" + i, v % 4 === i); p.SetHasClass("OPO" + i, Math.floor(v / 4) === i); } }); }); }      // font and how see-through the panel is
function opMiss() { try { $.DispatchEvent("DropInputFocus"); } catch (e) {} }      // a click inside the panel that hit no button, or Escape in the search field
function opOut() {                     // a click on the dark around the panel. The panel's own rectangle is checked too: whatever lets a click through, a miss inside must not close it
  var p = opId("OPPanel"), c = GameUI.GetCursorPosition(), at = p.GetPositionWithinWindow();
  if (OP.sizing || Date.now() - (OP.sizedAt || 0) < 400) return;
  if (c[0] >= at.x && c[0] <= at.x + p.actuallayoutwidth && c[1] >= at.y && c[1] <= at.y + p.actuallayoutheight) { if (!OP.told) { OP.told = true; opLog("a miss inside reached the backdrop"); } return opMiss(); }
  opClose();
}
function opScreen(s) {
  if (OP.mixing && s !== "settings") opMixer();
  OP.screen = s; if (s === "main" || s === "match") OP.home = s;
  OP.pages.forEach(function (n) { opId("OPHits_" + n).visible = s === n; });
  var f = opId("OPSearch"), on = OP.home === s; f.SetHasClass("Off", !on); f.hittest = on; if (!on && f.BHasKeyFocus()) opMiss();
  if (GB.box) gbTick1();                    // the bar itself is the live picture of the Overlay page
}
function opTip(i, now) {               // glides along the strip; leaving a bar hides it a moment later, so going from bar to bar does not blink
  OP.tipFor = i;
  var box = opId("OPTip");
  if (i < 0) { var off = function () { if (OP.tipFor >= 0) return; box.RemoveClass("On"); box.Children().forEach(function (o) { o.DeleteAsync(0.2); }); }; return now ? off() : $.Schedule(0.07, off); }
  opLoad("tip.png?i=" + i, box, function (im) {
    if (!im) return;
    if (OP.tipFor !== i || im.contentwidth / (im.actualuiscale_x || 1) < 50) return im.DeleteAsync(0);
    var kids = box.Children(); for (var j = 0; j < kids.length; j++) if (kids[j] !== im) kids[j].DeleteAsync(0.2);
    var k = OP.k || 1, b = OP_DATA.bars[i], x = Math.max(OP_DATA.x0, Math.min(OP_DATA.x1 - OP_DATA.tw, b - OP_DATA.tw / 2));
    box.style.width = Math.round(OP_DATA.tw * k) + "px"; box.style.height = Math.round(OP_DATA.th * k) + "px";
    box.style.position = Math.round(x * k) + "px " + Math.round(300 * k) + "px 0px";
    im.AddClass("Ready"); $.Schedule(0.02, function () { if (OP.tipFor === i) box.AddClass("On"); });      // placed first, shown after: it must not fly in from the last place
  });
}

function opBuildHits(name, list) {
  var root = $.CreatePanel("Panel", opId("OPHits"), "OPHits_" + name); root.AddClass("OPLayer"); root.hittest = false;
  list.forEach(function (h) {
    var b = $.CreatePanel("Button", root, ""); b.AddClass("OPHit"); if (h[0].indexOf("tip:")) { var f = $.CreatePanel("Panel", b, ""); f.AddClass("OPPlate"); f.hittest = false; OP.plates.push([f, h[5], h[6], h[4]]); }
    b.style.position = 100 * h[1] / OP_DATA.w + "% " + 100 * h[2] / OP_DATA.h + "% 0px";
    b.style.width = 100 * h[3] / OP_DATA.w + "%"; b.style.height = 100 * h[4] / OP_DATA.h + "%";
    b.SetPanelEvent("onactivate", function () { opAct(h[0]); }); if (h[0] === "back") { b.visible = false; OP.backs.push(b); } if (h[0] === "live") { b.visible = false; OP.lives.push(b); } if (/^(days|tip):/.test(h[0])) OP.nums.push(b);
    b.SetPanelEvent("onmouseover", function () { opPre(h[0]); }); b.SetPanelEvent("onmouseout", function () { opPre(""); });
    if (h[0].indexOf("tip:") === 0) {
      var i = +h[0].slice(4), l = $.CreatePanel("Panel", b, ""); l.AddClass("OPLit"); l.hittest = false; OP.bars[i] = l; OP.plates.push([l, h[5], 0, 16]);
      b.SetPanelEvent("onmouseover", function () { opTip(i); opPre(h[0]); }); b.SetPanelEvent("onmouseout", function () { opPre(""); if (OP.tipFor === i) opTip(-1); });
    }
  });
}
function opMeter() {                    // one line per opening for the log: time to the first picture and the frames of the first 0.7 s
  var t0 = OP.t0, last = t0, n = 0, worst = 0, slow = 0, run = OP.run;
  (function frame() {
    var t = Date.now(), d = t - last; last = t; if (n++) { worst = Math.max(worst, d); if (d > 25) slow++; }
    if (t - t0 < 700 && OP.open && run === OP.run) return $.Schedule(0, frame);
    if (OP.first) opLog("open picture=" + OP.first + " ms, frames=" + n + " in " + (t - t0) + " ms, worst=" + worst + ", over25=" + slow + (OP.ahead ? ", ahead" : ""));
  })();
}
function opOpen() {
  if (OP.open) { var seen = opSeen(); opClose(); if (seen) return; }
  OP.over = opInGame();
  if (OP.over && !opSeen()) {              // the key on a map: Dota's own menu comes up first, pictures do not load in a hidden one; closing leads back to the game
    if (OP.calling) return; OP.calling = true; opHud("opBar", "menu");
    return (function wait(n) { if (opSeen()) { OP.calling = false; opOpen(); OP.lead = true; } else if (n) $.Schedule(0.05, function () { wait(n - 1); }); else { OP.calling = false; opLog("the menu did not come up"); } })(30);
  }
  opDry(false); OP.open = true; OP.state = -1; OP.t0 = Date.now(); OP.first = 0; OP.ahead = false; opReady();
  opId("OPError").RemoveClass("On");
  if (OP.over && !OP.liveSeen) { SK.back = false; OP.screen = "match"; }
  opScreen(OP.screen); opId("OPRoot").AddClass("Open"); $.Schedule(0.03, function () { if (OP.open) opId("OPRoot").AddClass("Shown"); }); opFirst(); OP.once = true; opTick(OP.run = (OP.run || 0) + 1); opMeter(); if (SK.back) skShow(true); try { opId("OPRoot").SetFocus(); } catch (e) {}
}
function opClose() {
  if (OP.lead && opInGame() && opSeen()) $.DispatchEvent("DOTAReturnToGame"); OP.lead = false;
  if (typeof skShow === "function") { skShow(false, true); if (SK.ret) { SK.ret = false; SK.back = true; opScreen(OP.home); } }
  opHud("opBar", "cfg"); OP.open = false; OP.late++; OP.hov = ""; OP.wait = false; opTip(-1, true); opMixer(); opPill(); opId("OPBusy").RemoveClass("On");
  opId("OPRoot").RemoveClass("Shown"); opId("OPRoot").RemoveClass("In");
  $.Schedule(0.26, function () { if (!OP.open) opId("OPRoot").RemoveClass("Open"); });      // picture, lights and snow stay for the next opening: a panel that is not shown costs no frames
}
function opFind() { var t = opId("OPSearch").text.replace(/^\s+|\s+$/g, ""); if (t) { OP.finding = true; opMove("find"); opId("OPBusy").AddClass("On"); opShow("find:" + t.slice(0, 120)); } }

// ---- the Gem button: glitters, opens on hover to show my win rate, can be dragged anywhere (right click: back to its usual place) ----
function opGemLook(v) {
  if (v < 0) return; OP.corner = Math.floor(v % 10 / 2); opShapes(); var t = Math.floor(v / 100) % 10, a = Math.floor(v / 10) % 10, own = Math.floor(v / 10);
  if (v < 1000) { var c = OP_DATA.pal[t].slice(); c[4] = OP_DATA.acc[t][a]; return opPaint(v, c); }
  if (OP.own && OP.own.of === own) return opPaint(v, OP.own.p); var got = [], left = 7;
  for (var i = 0; i < 7; i++) (function (i) { opShade("c" + i, opId("OPData"), function (c) { got[i] = c; if (--left || got.indexOf("") >= 0) return; OP.own = { of: own, p: got }; opPaint(v, got); }); })(i);
}
function opPaint(v, p) {                // p: the seven colours of OP_DATA.pal with the accent in use
  var g = opId("OPGem"), look = Math.floor(v / 10), f = opId("OPSearch"), ui = $.GetContextPanel().actualuiscale_x || 1;
  OP.pal = p; if (OP.mixing) OP.mixDye(p); opId("OPBusy").style.backgroundColor = p[4]; f.style.color = p[1]; var e = opId("OPError").style; e.backgroundColor = p[3]; e.color = p[1]; if (OP.hint) OP.hint.style.color = p[2];
  if (OP.gemLook === look) return; opPill();
  OP.gemLook = look; g.style.backgroundColor = "gradient( linear, 0% 0%, 0% 100%, from( " + p[3] + " ), to( " + p[0] + " ) )"; g.style.border = "1px solid " + p[4] + "8c";
  var st = opId("OPGemStone"), first = !OP.stone; OP.stone = true; if (!first) st.AddClass("Swap");      // the stone dims, changes its colour and lights up again
  $.Schedule(first ? 0 : 0.16, function () { ["OPGem0", "OPGem1", "OPGem2", "OPGemGlow"].forEach(function (id, l) { opId(id).SetImage(OP.base + "gem.png?l=" + l + "&s=" + Math.round((l === 3 ? 50 : 38) * ui) + "&v=" + OP.gemLook); }); $.Schedule(0.08, function () { st.RemoveClass("Swap"); }); });
}
function opPill() {                      // the text of the opened button is a picture in the panel's font and colours; a short one means "no games yet"
  var box = opId("OPGemText"), g = opId("OPGem"), ui = $.GetContextPanel().actualuiscale_x || 1, mine = OP.pillN = (OP.pillN || 0) + 1;
  var url = "pill.png?r=" + (g.BHasClass("Right") ? 1 : 0) + "&k=" + Math.round(100 * ui);
  opLoad(url, opId("OPData"), function (im) {      // measured outside the button first: a folded box has no width, and pictures in unseen panels do not load
    var w = im.contentwidth / ui / Math.max(0.5, Math.min(3, Math.round(100 * ui) / 100)); im.DeleteAsync(0);      // the picture is made for the size of the screen, and the game counts it once more
    if (mine !== OP.pillN || !(w > 1)) return;
    var now = $.CreatePanel("Image", box, ""); now.hittest = false; now.SetImage(OP.base + url + "&n=" + mine); now.style.width = w.toFixed(1) + "px"; now.style.height = "50px"; now.AddClass("OPPillIm");
    var was = OP.pillIm; OP.pillIm = now; $.Schedule(0.06, function () { if (now.IsValid()) now.AddClass("Ready"); if (was && was.IsValid()) { was.RemoveClass("Ready"); was.DeleteAsync(0.3); } });
    g.SetHasClass("NoStat", w < 180); if (w < 180 && OP.gemTry++ < 20) $.Schedule(6, opPill);      // right after the start the service has not loaded my games yet
  });
}
function opGemPlace(x, y) {              // per mille of the screen; on the right half it is held by its right edge, so it opens to the left
  var g = opId("OPGem"), right = x > 500;
  if (g.BHasClass("Right") !== right) { g.SetHasClass("Right", right); if (OP.pillN) opPill(); } g.style.horizontalAlign = right ? "right" : "left";
  g.style.marginLeft = right ? "0px" : x / 10 + "%"; g.style.marginRight = right ? (1000 - x) / 10 + "%" : "0px"; g.style.marginTop = y / 10 + "%";
}
function opGemHome() { opGemPlace(OP_DATA.home[0], OP_DATA.home[1]); opNumber("move.png?x=-1", function () {}); }
function opGemStart() {
  var g = opId("OPGem"), root = $.GetContextPanel();
  opGemPlace(OP_DATA.home[0], OP_DATA.home[1]);
  opNumber("button.png?k=x", function (x) { opNumber("button.png?k=y", function (y) { if (x >= 0 && x <= 1000 && y >= 0 && y <= 1000) opGemPlace(x, y); g.AddClass("Ready"); }); });
  OP.gemTry = 0; opNumber("style.png", opGemLook);
  g.SetPanelEvent("onmouseover", function () { if (!OP.open) opPre(opHome()); }); g.SetPanelEvent("onmouseout", function () { opPre(""); });
  try {
    gbDrag(g, function () { return GB.c ? GB.c.ovanim : 2; }, function (x, y) { g.SetHasClass("Right", x > 500); opPill(); opNumber("move.png?x=" + x + "&y=" + y, function () {}); opLog("gem moved " + x + "," + y); });
  } catch (e) { opLog("drag failed " + e); }
}

// ---- hotkeys. In the menu Dota carries out no key binds, but its root panel hears the keys. Over a match the menu is hidden and hears nothing, and a command made by a script exists on custom maps only
// (it worked in Demo Hero, never in a real match: seen 2026-12-25). So there the keyboard itself is asked. The parts in the HUD are called through the object that all scripts share.
function opReg(i) {                      // the menu hears a key only after this, and it cannot be taken back: so only what is bound, and all of them while a new one is being chosen
  var b = OP_DATA.binds[i]; if (!b || OP.reg[i]) return; OP.reg[i] = true;
  try { $.RegisterKeyBind($.GetContextPanel(), "key_" + b[0], function () { opPress(i, "menu"); }); } catch (e) { opLog("keybind " + b[0] + " failed " + e); }
}
function opBind(w) {                     // the next key becomes the hotkey; a second click or 8 seconds call it off
  OP.bind = OP.bind === w ? "" : w; var run = OP.bindRun = (OP.bindRun || 0) + 1; if (!OP.bind) return;
  OP_DATA.binds.forEach(function (b, i) { opReg(i); }); $.Schedule(8.0, function () { if (OP.open && OP.bind && OP.bindRun === run) opAct("bind:" + OP.bind); });
}
function opHud(part, what, i) { try { var f = GameUI.CustomUIConfig()[part]; if (f) return f[what](i); } catch (e) { opLog(part + " failed " + e); } }      // never keep the object: every map has another one
function opKeys() {                      // thirty times a second: a quick press lasts about 60 ms
  try {
    if (GB && GB.c && GB.c !== OP.cfg) { OP.cfg = GB.c; OP.key = GB.c.key; opReg(OP.key); opReg(GB.c.ovkey - 1); }
    var bar = GB && GB.c ? GB.c.ovkey - 1 : -1;
    [OP.key, bar].forEach(function (i) {
      if (!OP_DATA.binds[i]) return; var on = !!GameUI.IsKeyDown(OP_DATA.binds[i][1]), was = OP.down[i]; OP.down[i] = on; if (!on && !was) { OP.stale[i] = false; return; }
      if (opSeen()) { OP.stale[i] = on; return; }      // a key let go while the menu is open still counts as down after it (seen 2026-12-25): then only the end of the next press can be noticed
      var end = was && !on && OP.stale[i] && Date.now() - (OP.keyT || 0) > 1000; if (!on) OP.stale[i] = false;
      if ((on && !was || end) && opInGame() && !opHud("opBar", "typing", i)) opPress(i, "keyboard");
    });
  } catch (e) { if (OP.keyErr !== String(e)) opLog("keys " + (OP.keyErr = String(e))); }
  $.Schedule(0.03, opKeys);
}
(function () {
  (function first(n) { opNumber("state.png", function (v) { if (v < 0) return n ? $.Schedule(5.0, function () { first(n - 1); }) : 0; opLog("loaded state=" + v); opLang(v % 2);
    OP.year = Math.floor(v / 2) % 3; OP.band = OP.year > 0; opNumber("zoom.png", function (z) { if (z > 0 && !OP.open) opSize(z / 100); }); $.Schedule(1.0, opWarm); $.Schedule(2.0, function () { opReady(0); }); }); })(12);
  opGemStart(); opFocus(); opKeys();
})();
// ---- the own background of the menu: a photo or a video from the service, over Dota's own, which is switched off by Dota's own class meanwhile and costs nothing
function opBack() {
  if (OP.backAsk) return; OP.backAsk = true;
  opNumber("bg.png", function (v) { OP.backAsk = false; if (v < 0) return; OP.backBusy = Math.floor(v / 8) % 2; OP.backV = v; opBackPut(); });
}
function opTop() { if (!OP.top) for (OP.top = $.GetContextPanel(); OP.top.GetParent();) OP.top = OP.top.GetParent(); return OP.top; }
function opBackPut() {                    // called once a second too: Dota changes its backgrounds and their class by itself
  var v = OP.backV, on = v >= 16 && !opInGame(), b = OP.back0, m = opTop().FindChildTraverse("DashboardBackgroundManager"), n = Math.floor(v / 16), film = v % 2; if (!m) return;
  if (b && !b.IsValid()) b = OP.back0 = null;
  if (!on) { if (b) { b.DeleteAsync(0); OP.back0 = null; m.RemoveClass("HideDashboardBackground"); } return; }
  if (!b || b.n !== n) {
    if (!opSeen() || !(m.actuallayoutwidth > 1)) return; var old = b, w = m.actuallayoutwidth, h = m.actuallayoutheight, wide = w * 9 >= h * 16;
    b = OP.back0 = $.CreatePanel("Panel", m, "OPBackdrop"); b.n = n; b.hittest = false; b.style.width = b.style.height = "100%"; b.style.zIndex = "5"; b.style.opacity = "0.01"; b.style.transition = "opacity 0.4s ease-in 0.0s"; b.style.backgroundColor = "#000000";
    var p = film ? $.CreatePanel("Movie", b, "", { src: OP.base + "bg.webm?v=" + n, autoplay: "onload", repeat: "true", controls: "none", hittest: "false" }) : $.CreatePanel("Image", b, "", { hittest: "false", scaling: "stretch-to-cover-preserve-aspect" });
    p.style.align = "center center"; p.style.width = film && !wide ? "height-percentage( 177.78% )" : "100%"; p.style.height = film && wide ? "width-percentage( 56.25% )" : "100%";
    if (!film) p.SetImage(OP.base + "bg.jpg?v=" + n + "&w=" + Math.round(w) + "&h=" + Math.round(h));
    b.dark = $.CreatePanel("Panel", b, ""); b.dark.hittest = false; b.dark.style.width = b.dark.style.height = "100%"; b.dark.style.backgroundColor = "#000000"; b.dark.style.transition = "opacity 0.2s ease-in 0.0s";
    (function wait(i) { if (!b.IsValid()) return; if (!film && !(p.contentwidth > 1) && i) return $.Schedule(0.05, function () { wait(i - 1); }); b.style.opacity = "1"; $.Schedule(0.5, function () { if (old && old.IsValid()) old.DeleteAsync(0); if (b.IsValid()) b.full = true; opBackPut(); }); })(film ? 0 : 60);
    opLog("background " + (film ? "video " : "photo ") + Math.round(w) + "x" + Math.round(h));
  }
  b.dark.style.opacity = "" + [0, 0.2, 0.4, 0.6][Math.floor(v / 2) % 4]; if (b.full && !m.BHasClass("HideDashboardBackground")) m.AddClass("HideDashboardBackground");
}
function opParty() {                      // who is in my party: Dota's own menu shows it, the service marks these players in the match. Pictures do not load while the menu is hidden, so it is told on every change and once a minute
  if (!opSeen()) return; try {
    var p = opTop().FindChildTraverse("CurrentParty"), l = p && p.FindChildTraverse("PartyMembers"), ids = []; if (!l) return;
    l.Children().forEach(function (m) { var s = String(m.steamid || ""); if (/^7656\d{13}$/.test(s) && ids.indexOf(s) < 0) ids.push(s); });
    var key = ids.sort().join(); if (key === OP.party && Date.now() - OP.partyT < 60000) return; OP.party = key; OP.partyT = Date.now(); opNumber("party.png?a=" + key, function (v) { if (v < 0) OP.party = undefined; });
  } catch (e) { if (OP.partyErr !== String(e)) opLog("party " + (OP.partyErr = String(e))); }
}
var OPGEM = { show: function (who) { if (!OP.open) opOpen(); (function wait(n) { if (OP.open) opAct("sel:" + who); else if (n) $.Schedule(0.05, function () { wait(n - 1); }); })(40); } };      // a card of the pick screen was clicked
function opAccept() {                    // only when it is switched on in the settings: Valve's own Accept button, 2 seconds after the window, so that Decline can still be pressed
  if (!GB || !GB.c || !GB.c.accept) return; var p = opTop().FindChildTraverse("PopupAcceptDeclineMatchPanel");
  if (!p || p === OP.accDone || p.BHasClass("Accepted")) { OP.accN = 0; return; }
  var b = p.FindChildTraverse("Button0"); if (++OP.accN < 3 || !b || !b.enabled) return;
  OP.accDone = p; OP.accN = 0; $.DispatchEvent("Activated", b, "mouse"); opLog("match accepted");
}
(function opWatch() {                    // one check a second: the button leaves with the picks; after a match the service prepares its data
  $.Schedule(1.0, opWatch); var g = opInGame();      // first the next look: whatever fails below must not end them
  if (OP.inGame && !g) { opNumber("warm.png", function () {}); OP.gemTry = 0; $.Schedule(20, opPill); $.Schedule(90, opPill); [3, 25, 95].forEach(function (t) { $.Schedule(t, opWarm); }); }
  if (g !== OP.away) { OP.away = g; opId("OPGem").SetHasClass("Away", g); if (!g) opId("OPGem").RemoveClass("InMatch"); else $.Schedule(0.25, function () { if (OP.away) opId("OPGem").AddClass("InMatch"); }); }
  OP.inGame = g; if (!g) OP.liveSeen = false; opParty();
  try { opAccept(); } catch (e) { if (OP.accErr !== String(e)) opLog("accept " + (OP.accErr = String(e))); }
  try { if (OP.backV === undefined || OP.backBusy || OP.open && OP.screen === "menubg") opBack(); else opBackPut(); } catch (e) { if (OP.backErr !== String(e)) opLog("background " + (OP.backErr = String(e))); }
  if (Game.GetState() > 0) try { GameUI.CustomUIConfig().opGem = OPGEM; } catch (e) {}      // every map has another shared object
})();

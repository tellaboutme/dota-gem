// Skins, the second section of Gem: a hero stands in the middle in Dota's own 3D view and changes at once. Joined to the menu script by gen_mod.py.
// The view is Dota's preview of a default item; ReplaceEconItemSlot dresses it. Nothing here touches the player's real armory.
/*SKDATA*/
var SK = { on: false, built: false, hero: null, world: false, slot: 0, sets: false, worn: {}, own: {}, shown: {}, past: [], next: [], view: null, run: 0, tiles: [], sort: 0, find: "", hov: 0, look: 0, mem: {} };
var SK_RARE = [["Common", "Обычная"], ["Uncommon", "Необычная"], ["Rare", "Редкая"], ["Mythical", "Мифическая"], ["Legendary", "Легендарная"], ["Ancient", "Древняя"], ["Immortal", "Бессмертная"], ["Arcana", "Аркана"], ["Seasonal", "Сезонная"]];
var SK_RAR = ["#b0c3d9", "#5e98d9", "#4b69ff", "#8847ff", "#d32ce6", "#eb4b4b", "#e4ae39", "#ade55c", "#e8d94a"];
var SK_NAMES = { weapon: ["Оружие", "Weapon"], offhand_weapon: ["Вторая рука", "Off hand"], head: ["Голова", "Head"], body_head: ["Лицо", "Face"], shoulder: ["Плечи", "Shoulders"], arms: ["Руки", "Arms"], gloves: ["Перчатки", "Gloves"], armor: ["Броня", "Armor"], back: ["Спина", "Back"], neck: ["Шея", "Neck"], belt: ["Пояс", "Belt"], legs: ["Ноги", "Legs"], tail: ["Хвост", "Tail"], mount: ["Скакун", "Mount"], misc: ["Разное", "Misc"], costume: ["Костюм", "Costume"], courier: ["Курьер", "Courier"], ward: ["Варды", "Wards"], terrain: ["Ландшафт", "Terrain"], cursor: ["Курсор", "Cursor"], radiant_tower: ["Башни Света", "Radiant towers"], dire_tower: ["Башни Тьмы", "Dire towers"], radiant_creep: ["Крипы Света", "Radiant creeps"], dire_creep: ["Крипы Тьмы", "Dire creeps"], radiant_siege: ["Катапульты Света", "Radiant siege"], dire_siege: ["Катапульты Тьмы", "Dire siege"], ancient: ["Трон", "Ancient"], roshan: ["Рошан", "Roshan"], tormentor: ["Терзатель", "Tormentor"],
  versus: ["Экран «против»", "Versus screen"], loading: ["Загрузочный экран", "Loading screen"], music: ["Музыка", "Music"], announcer: ["Диктор", "Announcer"], megakill: ["Диктор серий", "Mega-kills"], teleport: ["Телепорт", "Teleport"], blink: ["Блинк", "Blink"], shader: ["Фильтр картинки", "Screen shader"],
  hero_base: ["Аркана", "Arcana"], persona_selector: ["Персона", "Persona"], disguise: ["Костюм", "Costume"], size1: ["Размер 1", "Size 1"], size2: ["Размер 2", "Size 2"], size3: ["Размер 3", "Size 3"], size4: ["Размер 4", "Size 4"], summon: ["Существа", "Creatures"], shapeshift: ["Облик", "Form"], ability1: ["Способность 1", "Ability 1"], ability2: ["Способность 2", "Ability 2"], ability3: ["Способность 3", "Ability 3"], ability4: ["Способность 4", "Ability 4"], ability_ultimate: ["Ультимейт", "Ultimate"], taunt: ["Насмешка", "Taunt"] };
var SK_FLAT = { cursor: 1, versus: 1, loading: 1, music: 1, announcer: 1, megakill: 1, teleport: 1, blink: 1, shader: 1 };      // nothing to stand in 3D: a large picture instead
var SK_ASIS = { terrain: 1, cursor: 1, versus: 1, loading: 1, music: 1, announcer: 1, megakill: 1, shader: 1 };      // the rest is shown from the game's own files, also when "Apply" has put another thing in their place
function skLiving() { return SK.world && !SK_ASIS[SK_DATA.world[SK.slot][0]]; }
function skAlone(i) { var d = SK.hero && SK.hero[5][i]; return !!d && !!d[8]; }      // creatures, forms and abilities are not on the hero: his camera does not even catch them
function skWho() { var i = SK.hero ? SK.hero[5].findIndex(function (d) { return d[0] === "persona_selector"; }) : -1; return SK.worn[i] ? i : -1; }      // the row of the persona when one is on
function skOut(i) { var d = SK.hero[5][i], k = d[9]; return k === 2 && !SK.hero[6].some(function (x) { return x[4] === i; }) || k > 0 && k !== (skWho() < 0 ? 1 : 2); }      // the usual things and the things of a persona are never on together
function skSeen() { if (skOut(SK.slot)) skRow(Math.max(0, skWho()), SK.tab); }      // the open row has gone away with the persona
function skCount() { var n = SK.rows.filter(function (r, i) { return SK.world || !skOut(i); }).length, b = skId("SKRows"); b.SetHasClass("Many", n > 5); b.SetHasClass("Lots", n > 7); b.SetHasClass("More", n > 9); }
function skBase() { var i = skWho(); return i < 0 ? SK.hero[5][0][2] : SK.worn[i][0]; }      // the item that makes the scene
function skT(ru, en) { return OPS.lang ? en : ru; }
function skId(id) { return SK.root.FindChildTraverse(id); }
function skP(type, parent, id, cls, attrs) { var p = $.CreatePanel(type, parent, id || "", attrs || {}); (cls || "").split(" ").forEach(function (c) { if (c) p.AddClass(c); }); if (type !== "Button" && type !== "TextEntry") p.hittest = false; return p; }
function skL(parent, text, cls, id) { var l = skP("Label", parent, id, cls); l.text = text; return l; }
function skIcon(b, name) { skP("Image", b, "", "SKIcon", { scaling: "stretch-to-fit-preserve-aspect" }).SetImage((SK.base || OP.base + "sk/") + "ic/" + name.toLowerCase() + ".png"); }
function skB(parent, id, cls, icon, click) { var b = skP("Button", parent, id, cls); if (icon) skIcon(b, icon); b.SetPanelEvent("onactivate", click); return b; }
function skPath(p) { if (p.charAt(0) === "~") p = "econ/items/" + p.slice(1); if (p.charAt(p.length - 1) === "/") { p = p.slice(0, -1); p += p.slice(p.lastIndexOf("/")); } return p; }      // the short form of gen_skins.pic()
function skImg(p, path) {                  // an item without Valve's grey backdrop comes from the service; portraits and views of a map are the game's own files
  if (p.path === path) return; p.path = path; if (!path) return p.SetImage(""); path = skPath(path); p.SetImage(path.indexOf("econ/") || path.indexOf("econ/terrain") === 0 ? "s2r://panorama/images/" + path + "_png.vtex" : (SK.base || OP.base + "sk/") + "pic.png?p=" + encodeURIComponent(path.slice(5)));
}
function skTip(b, text) { b.SetPanelEvent("onmouseover", function () { skSay(text(), b); }); b.SetPanelEvent("onmouseout", function () { skSay(""); }); }

// ---- talking to the service. Item numbers go above 9999, so here a picture is 256 wide per row of numbers
function skNum(url, cb) {
  var img = $.CreatePanel("Image", opId("OPData"), ""), n = 0, was = 0; img.hittest = false; img.style.opacity = "0.01"; img.style.width = "fit-children"; img.style.height = "fit-children"; img.SetImage((SK.base || OP.base + "sk/") + url + (url.indexOf("?") < 0 ? "?" : "&") + "r=" + Math.random());
  (function poll() { if (!img.IsValid()) return; var ui = img.actualuiscale_x || 1, w = Math.round(img.contentwidth / ui), h = Math.round(img.contentheight / ui);
    var v = w > 0 && h > 0 ? w - 1 + 256 * (h - 1) : -1; if (v >= 0 && was === v + 1) { img.DeleteAsync(0); return cb(v); } if (++n > 64) { img.DeleteAsync(0); return cb(-1); } was = v + 1; if (v >= 0) return $.Schedule(0, poll); $.Schedule(n < 30 ? 0.02 : 0.1, poll); })();
}
function skSend(url, key) {                // one after another, each repeated until the service answers; a newer request about the same thing (key) takes the place of the one that waits
  var q = SK.queue = SK.queue || []; key = key || url.split("?")[0]; for (var i = q.length - 1; i > 0; i--) if (q[i][0] === key) q.splice(i, 1); q.push([key, url]); if (q.length > 1) return;
  (function go(tries) { skNum(q[0][1], function (v) { if (v < 0 && tries < 40) { skId("SKLost").AddClass("On"); if (!tries && SK.on && SK.world && SK.asking) { SK.asking = false; skStage(SK.staged); } if (!tries && SK.on && SK.ready && SK.hero && !SK.world) { if (SK.view && SK.view.IsValid()) SK.view.AddClass("On"); skDressAll(); } return $.Schedule(1.5, function () { go(tries + 1); }); } skId("SKLost").SetHasClass("On", v < 0); q.shift(); if (q.length) return go(0); if (v >= 0) { skState(v); skLive(); } }); })(0);
}
function skState(v) {                      // pending changes + 200 x (rest, preparing, error)
  var n = v % 200, s = Math.floor(v / 200), b = skId("SKApply"); SK.pending = n;
  if (s === 1) { if (!b.BHasClass("Busy")) skProg(b); return SK.on || SK.applying ? skWait() : 0; }
  SK.waits = 0; if (b.BHasClass("Busy")) { b.RemoveClass("Busy"); if (!s) { skId("SKApplyBar").style.width = "100%"; b.AddClass("Done"); $.Schedule(1.2, function () { if (!b.IsValid()) return; b.RemoveClass("Done"); if (!b.BHasClass("Busy")) skNum("state.png", function (w) { if (w >= 0) skState(w); }); }); } }
  b.SetHasClass("Idle", !n && s !== 2);
  skId("SKApplyText").text = b.BHasClass("Done") ? skT("Готово", "Done") : s === 2 ? skT("Не вышло, ещё раз", "Failed, try again") : n ? skT("Применить · ", "Apply · ") + n : skT("Всё применено", "Up to date");
  if (!s) { if (SK.applying && !n) skHome(); SK.applying = false; }
}
function skProg(b) {                        // the button itself is the progress: it fills up, with the hero being made, the step and the seconds left
  var bar = skId("SKApplyBar"), pic = skId("SKApplyPic"), text = skId("SKApplyText"), last = 0, step = 0, who = 0, secs = 0; b.RemoveClass("Done"); b.RemoveClass("Idle"); b.RemoveClass("Hero"); b.AddClass("Busy"); bar.style.width = "0%"; text.text = skT("Собираю", "Building");
  (function go() {
    if (!b.IsValid() || !b.BHasClass("Busy")) return;
    skNum("prog.png", function (v) {
      if (!b.IsValid() || !b.BHasClass("Busy")) return; if (v < 0) return $.Schedule(0.4, go);
      var left = Math.floor(v / 303); if (secs && left === secs + 1) left = secs; secs = left; step = Math.max(step, Math.floor(v / 101) % 3); last = Math.max(last, v % 101); bar.style.width = last + "%";
      text.text = [skT("Собираю", "Building"), skT("Готовлю матч", "Preparing the match"), skT("Кладу в Доту", "Putting into Dota")][step] + (left ? " · " + left + skT(" с", " s") : "");
      if (step) b.RemoveClass("Hero"); else skNum("prog.png?w=who", function (id) { if (!b.IsValid() || !b.BHasClass("Busy")) return; b.SetHasClass("Hero", id > 0); if (id > 0 && id !== who) SK_DATA.heroes.forEach(function (h) { if (h[0] === id) { who = id; skImg(pic, "heroes/" + h[1]); } }); });
      $.Schedule(0.2, go);
    });
  })();
}
function skWait() { $.Schedule((SK.waits = (SK.waits || 0) + 1) < 12 ? 0.1 : 0.4, function () { skNum("state.png", function (w) { if (w >= 0) skState(w); else if (SK.on || SK.applying) skWait(); }); }); }      // the service may be too busy to answer: ask again, or nobody would ever hear that it is done

// ---- data
function skHero(k) {                       // [id, key, name, aliases, attribute, slots [[name, number in the game, default item, picture]], items, sets]; items and sets wait as text until the hero is opened
  var h = SK_DATA.heroes[k]; if (typeof h[6] === "string") { h[6] = JSON.parse(h[6]); h[7] = JSON.parse(h[7]); h.by = {}; h[6].forEach(function (x, i) { if (!x[5].length) x[5] = [[x[5], ""]]; h.by[x[0]] = x; }); } return h;
}
function skList() {                        // what the strip shows now, newest first: [item id, name, rarity, picture, slot, styles, partly]
  var w = SK_DATA.world, l, s = SK.find.toLowerCase();
  if (SK.world) l = w[SK.slot][1].slice(); else { var h = SK.hero, d = h[5][SK.slot]; l = [[0, skPlain(SK.slot), 0, d[3], SK.slot, [], 0]].concat(h[6].filter(function (x) { return x[4] === SK.slot; })); }
  if (s) l = l.filter(function (x) { return x[1].toLowerCase().indexOf(s) >= 0; });
  var head = l.length && !SK.world && l[0][0] === 0 ? [l[0]] : [], rest = l.slice(head.length);
  if (SK.sort === 1) rest.sort(function (a, b) { return b[2] - a[2]; }); else if (SK.sort === 2) rest.sort(function (a, b) { return a[1] < b[1] ? -1 : 1; });
  if (!SK.world) rest = rest.filter(function (x) { return SK.stars[x[0]]; }).concat(rest.filter(function (x) { return !SK.stars[x[0]]; }));
  return head.concat(rest);
}

// ---- the 3D view
function skSeat() { if (skWho() >= 0) return ""; var b = SK.hero[5].findIndex(function (d) { return d[1] === 16; }), a = SK.worn[b], w = SK.worn[0]; return a && w && a[0] === 19090 ? a.join() + "/" + w.join() : ""; }      // Drow's arcana with a bow that is not her crossbow
function skInGame() { var s = skSeat(); if (s && SK.open && !SK.seat) SK.seat = s; return !!s && (SK.open ? SK.seat : (SK.put || {})[SK.key]) === s; }      // our files seat such a bow in her hand, Valve's preview of the items does not: a look that is installed or in the open package is shown by the usual items
function skDress(slot, id, style) {        // one slot of the standing hero; false while the scene is still loading
  var h = SK.hero, d = h[5][slot]; if ((slot === 0 || d[1] === 16) && skInGame()) id = style = 0; var q = SK.view && SK.view.IsValid() ? SK.view.FindChildTraverse("Preview3DItems") : null, key = id + "." + style; if (SK.solo || d[8] || /^taunt/.test(d[0]) || skOut(slot) || d[1] === 116 && !style) return true; if (!q || !SK.ready) return false; SK.want[slot] = [id, style]; if (SK.shown[slot] === key || !id && !d[2] && !SK.shown[slot]) return true;
  var was = h.by[(SK.shown[slot] || "").split(".")[0]], now = h.by[id];
  if (!id && !d[2] || was && was[7] & 8 && !(now && now[7] & 8)) { skStage(skBase()); return true; }      // there is no "no arcana" to put on, and a thing that changes his body leaves it behind: the hero is built again
  var v = SK.view, gap = 400 - (Date.now() - (SK.at[slot] || 0));      // an item replaced while its model is still loading takes the new one away with it: the last choice waits for its turn
  if (gap > 0) { if (!SK.turn[slot]) { SK.turn[slot] = true; $.Schedule(gap / 1000 + 0.02, function () { if (SK.view !== v) return; SK.turn[slot] = false; skDress(slot, SK.want[slot][0], SK.want[slot][1]); }); } return true; }
  var ok = false; try { ok = q.ReplaceEconItemSlot(d[1], id || d[2], style || 0); } catch (e) { if (!SK.told) { SK.told = true; opLog("skins: " + e); } } if (ok) { SK.shown[slot] = key; SK.at[slot] = Date.now(); if (skForm(slot, id)) skAgain(v); } return ok;
}
function skForm(slot, id) { var x = SK.hero.by[id]; return !!x && (!!(x[7] & 8) || /^(hero_base|persona_selector)$/.test(SK.hero[5][slot][0])); }      // an arcana or a persona
function skAgain(v) {                      // Dota makes all his things anew for another body, in their first style (Pudge's beard, seen 2026-12-27): those in another one are put on once more
  $.Schedule(0.45, function () { if (SK.view !== v || !v.IsValid() || !SK.ready) return; for (var i in SK.shown) if (SK.want[i] && SK.want[i][1] && !skForm(i, SK.want[i][0])) { SK.shown[i] = ""; skDress(+i, SK.want[i][0], SK.want[i][1]); } });
}
function skDressAll(bare) {
  var on = SK.hero[5].map(function (d, i) { var w = bare ? null : SK.tryon && SK.tryon[0] === i ? SK.tryon.slice(1) : SK.worn[i]; return [i, w ? w[0] : 0, w ? w[1] : 0]; });
  [true, false].forEach(function (body) { on.forEach(function (w) { if (skForm(w[0], w[1]) === body) skDress(w[0], w[1], w[2]); }); });      // the body first, his things after it
}
function skFlat() { return SK.solo > 0 || SK.world && !!SK_FLAT[SK_DATA.world[SK.slot][0]]; }
function skShowSlot() {                    // the scene for the row that is open: a creature or the hero
  var w = !SK.sets && skAlone(SK.slot) && SK.worn[SK.slot], id = w ? w[0] : 0; SK.solo = id; if (SK.staged !== (id || skBase())) skStage(id || skBase());
}
function skHush() { var s = SK.song; SK.song = null; if (!s) return; Game.StopSound(s[0]); if (s[1].IsValid()) s[1].RemoveClass("On"); }
function skMedia(item) {                   // what a flat thing can show or play: the video of a teleport, the effect itself, music, the voice of an announcer
  var box = skId("SKMedia"), k = SK.world ? SK_DATA.world[SK.slot] : null, x = k && item > 0 ? k[1].filter(function (y) { return y[0] === item; })[0] : null, m = x ? x[7] : ""; skHush(); box.RemoveAndDeleteChildren(); box.SetHasClass("On", !!m); box.SetHasClass("Sound", !!m && typeof m !== "string"); skId("SKFlat").SetHasClass("Under", typeof m === "string" && !!m); if (!m) return;
  if (typeof m === "string") {
    var both = m.split("|"), g = skGemOf(SK.slot), dyed = g && Math.max(0, (SK.gems || {})[g[0]] || 0) % 64; m = both[1] && dyed ? both[1] : both[0];      // a film cannot show the colour of a gem, the effect itself does
    if (/webm$/.test(m)) return void skP("MoviePanel", box, "", "SKFilm", { src: "file://{resources}/videos/" + m, repeat: "true", autoplay: "onload" });
    var quick = k[0] === "blink", p = skP("DOTAParticleScenePanel", box, "", "SKFilm", { particleName: m, particleonly: "true", startActive: "true", cameraOrigin: quick ? "0 -640 300" : "0 -420 190", lookAt: quick ? "0 0 140" : "0 0 70", fov: "55", squarePixels: "true", hittest: "false" }), run = SK.film = (SK.film || 0) + 1;
    return void (function again() { if (run !== SK.film || !p.IsValid()) return; try { p.StopParticlesImmediately(true); p.StartParticles(); p.SetControlPoint(2, 1, 1, 1); } catch (e) { return opLog("skins: effect " + e); } $.Schedule(quick ? 1.5 : 3.5, again); })();
  }
  var row = skP("Panel", box, "", "SKPlays"); for (var n = 0; n < m; n++) (function (name) {
    var b = skP("Button", row, "", "SKPlay"); skIcon(skP("Panel", b, "", "SKPlayOff"), "Play"); skIcon(skP("Panel", b, "", "SKPlayOn"), "Pause");
    b.SetPanelEvent("onactivate", function () { var mine = SK.song && SK.song[1] === b; skHush(); if (!mine) { SK.song = [Game.EmitSound(name), b]; b.AddClass("On"); } });
  })("gem.hear." + item + "." + n);
}
function skNoStage() { SK.run++; SK.view = null; skId("SKWait").RemoveClass("On"); skId("SKStage").GetChild(0).RemoveAndDeleteChildren(); }
function skStage(item, done) {             // a new scene appears over the old one, which leaves only when the new one is dressed
  SK.staged = item; if (SK.asking) return;
  var flat = skFlat(), im = skId("SKFlat"), still = SK.world; im.SetHasClass("On", flat && item > 0); if (flat || !item) { skNoStage(); if (item > 0) im.SetImage((SK.base || OP.base + "sk/") + "big.png?i=" + item); skMedia(item); return; } skMedia(0);
  var run = ++SK.run, n = 0, t0 = Date.now(), box = skId("SKStage").GetChild(0), v = $.CreatePanel("DOTAUIEconSetPreview", box, "", Object.assign({ itemdef: String(item), drawbackground: "false", renderdeferred: "false", environment: "full_body_loadout", displaymode: "loadout", zoom: SK.hero && SK.hero[1] === "npc_dota_hero_tiny" ? "74" : "92", autorotatespeed: "0", allowrotation: "false", hittest: "false", hittestchildren: "false", antialias: "true", "suppress-intro-effects": "true" }, SK.att || {}));
  v.AddClass("SKView"); if (SK.world && SK_DATA.world[SK.slot][0] === "terrain") v.AddClass("Wide"); SK.view = v; SK.shown = {}; SK.moved = ""; SK.at = {}; SK.want = {}; SK.turn = {}; SK.ready = false; skId("SKWait").AddClass("On");
  (function wait() {                       // the first scene after a start is not a scene yet: its calls throw
    if (run !== SK.run) { if (v.IsValid()) v.DeleteAsync(0); return; } if (!v.IsValid()) return; var q = v.FindChildTraverse("Preview3DItems"), ok = false;
    if (still) ok = !!q && q.BHasClass("SceneLoaded") || n > 50; else if (q && SK.loaded && (q.BHasClass("SceneLoaded") || n > 100)) { SK.ready = true; ok = skDress(0, SK.worn[0] ? SK.worn[0][0] : 0, SK.worn[0] ? SK.worn[0][1] : 0); if (!ok) SK.ready = false; }
    if (!ok && ++n < 400) return $.Schedule(0.05, wait);
    SK.ready = true; if (!still) { skDressAll(); skMove(); } skSpeed(SK.still ? 0 : 1); skId("SKWait").RemoveClass("On"); $.Schedule(0.12, function () { if (run === SK.run && v.IsValid()) v.AddClass("On"); if (run === SK.run && SK.clicked) { opLog("skins: on the stage " + (Date.now() - SK.clicked) + " ms after the click" + (SK.opened ? ", files ready at " + (SK.opened - SK.clicked) : "")); SK.clicked = SK.opened = 0; } if (run === SK.run) box.Children().forEach(function (old) { if (old !== v) { old.RemoveClass("On"); old.DeleteAsync(0.25); } }); }); if (!ok || Date.now() - t0 > 3000) opLog("skins: 3D for " + item + (ok ? " after " : " not ready after ") + (Date.now() - t0) + " ms"); if (done) done();
    if (!still && Date.now() - t0 > 2000) $.Schedule(1, function () { if (run !== SK.run || SK.view !== v || !v.IsValid()) return; for (var i in SK.worn) SK.shown[i] = ""; skDressAll(); });      // after a slow start the usual thing may arrive late and take the chosen one off: it is put on once more
  })();
}

// ---- gems before "Apply": the service packs the changed files as an empty scene. Dota opens that package with the panel of the scene, and what it reads from then on comes out of it
function skLive(item) {                    // item: the stage waits for the answer and starts with it
  if (item !== undefined) { SK.asking = true; SK.staged = item; SK.ready = false; SK.run++; }
  var run = SK.asked = (SK.asked || 0) + 1, what = !SK.world ? "h=" + SK.hero[0] + "&" : skLiving() ? "k=" + SK_DATA.world[SK.slot][0] + "&" : null;
  function go(n) {
    if (run !== SK.asked) return; var first = SK.asking; SK.asking = false; if (!SK.on) return SK.built ? skDrop() : 0; if (n >= 0 && n !== (SK.open || 0)) return skOpen(n);
    if (first) return skStage(SK.staged); SK.clicked = 0; if (skFlat()) return skId("SKWait").RemoveClass("On"); if (SK.view && SK.view.IsValid() && SK.ready) SK.view.AddClass("On"); if (SK.ready) { skId("SKWait").RemoveClass("On"); if (!SK.world) skDressAll(); } if (n < 0) skLater();
  }
  if (what === null) return go(SK.open || 0); var g = SK.calm && !opInGame() ? "" : "&g=1";
  SK.clicked = Date.now(); $.Schedule(SK.asking ? 0 : 0.05, function () { if (run === SK.asked) skNum("live.png?" + what + "m=" + (SK.open || 0) + "&a=" + SK.start + g, go); });
}
function skFade() {                         // the hero starts to leave with the click, while the service makes the files: they are ready before he is gone
  skId("SKWait").AddClass("On"); if (!SK.ready || !SK.view || !SK.view.IsValid()) return; if (SK.view.BHasClass("On")) SK.faded = Date.now(); SK.view.RemoveClass("On");
}
function skOpen(n) {                       // a file in use is not read again: what was put on last has loaded by now, the hero leaves, the old package is closed, the new one opened, and the hero comes back
  SK.opened = Date.now(); var box = skId("SKStage").GetChild(0), run = ++SK.run, t = 0, last = 0; for (var i in SK.at) last = Math.max(last, SK.at[i]); SK.ready = false; skId("SKWait").AddClass("On"); box.Children().forEach(function (v) { v.RemoveClass("On"); });
  $.Schedule(Math.max(0, 0.2 - Math.max(0, SK.opened - (SK.faded || 0) < 2000 ? (SK.opened - SK.faded) / 1000 : 0), 0.9 - (SK.opened - last) / 1000), function () { if (run !== SK.run) return; box.RemoveAndDeleteChildren(); SK.view = null; skShut(); $.Schedule(0.1, function () { if (run !== SK.run || !SK.on) return; if (!n) return skStage(SK.staged);
    var p = SK.scene = $.CreatePanel("DOTAScenePanel", opId("OPData"), "", { map: "scenes/gem/" + n, particleonly: "true", hittest: "false" }); p.style.width = p.style.height = "8px"; p.style.opacity = "0.01"; SK.open = n;
    (function wait() { if (run !== SK.run || !p.IsValid()) return; if (!p.BHasClass("SceneLoaded") && ++t < 60) return $.Schedule(0.05, wait); skStage(SK.staged); })();
  }); });
}
function skShut() { if (SK.scene && SK.scene.IsValid()) SK.scene.DeleteAsync(0); SK.scene = null; SK.open = 0; SK.seat = ""; }
// ---- Dota's own pages. The menu keeps the package that it started with and the map of the matches, where every thing looks like the chosen one: one more package (home.png) shows what is applied now and all other things as they are. A map brings its own: there this one is closed, and in the menu it is asked for again. Never while Skins is open: the hero would leave the stage
function skHome() {
  if (SK.born === undefined || SK.on || opInGame()) return; skNum("home.png?m=" + (SK.home || 0), function (n) {
    if (n < 0) $.Schedule(5, skHome); if (n < 0 || SK.on || opInGame()) return; if (n === (SK.home || 0)) { SK.calm = true; return; } var t = 0, p; if (SK.built) skDrop(); skAway();
    $.Schedule(0.1, function () { if (opInGame()) return; if (n) { p = SK.away = $.CreatePanel("DOTAScenePanel", opId("OPData"), "", { map: "scenes/gem/" + n, particleonly: "true", hittest: "false" }); p.style.width = p.style.height = "8px"; p.style.opacity = "0.01"; SK.home = n; }
      (function wait() { if (p && (!p.IsValid() || SK.away !== p)) return; if (p && !p.BHasClass("SceneLoaded") && ++t < 60) return $.Schedule(0.05, wait); skNum("now.png", function (v) { if (v >= 0) { SK.start = v; SK.calm = !opInGame(); } skPage(); }); })(); }); });
}
function skAway() { if (SK.away && SK.away.IsValid()) SK.away.DeleteAsync(0); SK.away = null; SK.home = 0; SK.calm = false; }
function skDrop() { SK.run++; SK.view = null; SK.gone = true; SK.asking = false; SK.asked = (SK.asked || 0) + 1; skShut(); skId("SKStage").GetChild(0).RemoveAndDeleteChildren(); }      // the hero leaves the stage and his package is closed
function skPage() {                        // the page of a hero reads his things anew only when another hero has been on it
  var p = $.GetContextPanel(); while (p.GetParent()) p = p.GetParent(); p = p.FindChildTraverse("FocusedHeroSetPreview"); while (p && p.paneltype !== "DOTAHeroPageNewV2") p = p.GetParent(); if (!p || opInGame() || !p.BHasClass("PageVisible")) return;
  $.DispatchEvent("DOTAShowNextHeroPageV2"); $.Schedule(0.25, function () { $.DispatchEvent("DOTAShowPreviousHeroPageV2"); });
}
function skMaps() {                        // a map begins or ends: the packages of the other place are closed
  var g = opInGame(); if (g !== !!SK.map) { SK.map = g; var item = SK.staged; if (g) skAway(); if (SK.built && (SK.open || SK.on)) { skDrop(); if (SK.on && item !== undefined) { SK.gone = false; skLive(item); } } if (!g) skHome(); } $.Schedule(1, skMaps);
}
function skLater() { skFlash(skT("Появится после «Применить» в следующем матче", "It appears after Apply, in the next match")); }

// ---- turning and moving
var SK_MOVES = [["Поза", "Pose"], ["Стоит", "Idle"], ["Бежит", "Run"], ["Атака", "Attack"], ["Способность", "Cast"], ["Телепорт", "Teleport"], ["Победа", "Victory"], ["Появление", "Spawn"], ["Смерть", "Death"]];
function skActs() { return SK.hero[skWho() < 0 ? 9 : 10]; }
function skRest() { var m = skActs()[0]; return m ? "ACT_DOTA_" + m[1] : ""; }      // how the hero stands when nothing is chosen
function skSpeed(v) {                      // the only way to turn it: a speed given when the scene is made could never be taken away again
  if (SK.view && SK.view.IsValid()) $.DispatchEvent("DOTAEconSetPreviewSetRotationSpeed", SK.view, v); }
var SK_REEL = 20000;                      // the middle of the long empty panel that the wheel rolls
function skTurning() {                     // the hero as a flywheel: a notch of the wheel pushes it, quick notches add up, then it runs out; the held left button leads it by hand and lets it go with the speed of the hand
  if (SK.turning) return; SK.turning = true; var box = skId("SKWheel"), reel = box.GetChild(0), spin = 0, left = 0, own = 0, auto = 1, idle = 9, wait = 0, last, x0, y0, t0 = Date.now();      // spin: degrees a second; left: degrees the hand is ahead; auto: how much of the slow turning by itself is back
  (function tick() {
    if (!SK.on || !SK.over && !SK.held && !spin && (SK.still || auto === 1)) { if (SK.on && last !== undefined) skSpeed(SK.still ? 0 : 1); SK.turning = false; return; }
    var k = box.actualuiscale_y || 1, y = (box.GetPositionWithinWindow().y - reel.GetPositionWithinWindow().y) / k, t = Date.now(), dt = Math.max(0.001, Math.min(0.1, (t - t0) / 1000)), d = 0; t0 = t; idle += dt;      // Panorama has no event for the wheel. The place of the reel is new in every frame; scrolloffset_y is up to 0.3 s old and jumps
    if (wait) { if (--wait < 90 && Math.abs(y - SK_REEL) < 3) wait = 0; } else if (y0 === undefined ? Math.abs(y - SK_REEL) > 10000 : idle > 1 && Math.abs(y - SK_REEL) > 15000) { box.ScrollToFitRegion(0, 10, SK_REEL * k, SK_REEL * k + box.actuallayoutheight, 3, true, false); wait = 100; } else if (y0 !== undefined && Math.abs(y - y0) > 0.2) d = y - y0;
    y0 = y;
    if (SK.held) {
      var x = GameUI.GetCursorPosition()[0], go = x0 === undefined ? 0 : (x - x0) / (SK.root.actualuiscale_x || 1) * 0.45; x0 = x; left += go - own * 30 * dt; if (Math.abs(left) < 0.2) left = 0; own = left; spin += (go / dt - spin) * 0.3; auto = idle = 0;      // speed 1 is about 30 degrees a second; what was really turned is taken off, so uneven frames lose nothing
    } else {
      x0 = undefined; left = 0; if (d) { if (d * spin < 0) spin = 0; spin += d * 0.75 * (1 + Math.min(1, Math.abs(spin) / 150)); auto = idle = 0; }
      spin = Math.max(-450, Math.min(450, spin * Math.exp(-dt / 0.35))); if (Math.abs(spin) < 3) spin = 0; own = spin / 30; if (idle > 1.5) auto = Math.min(1, auto + dt);
    }
    var v = own + (SK.still ? 0 : auto); if (v !== last) { skSpeed(v); last = v; } $.Schedule(0.005, tick);
  })();
}
function skHold(stage) {
  var box = skP("Panel", stage, "SKWheel"), hand = skP("Panel", box, "SKReel"); hand.hittest = true; hand.SetDraggable(true); box.SetPanelEvent("onmouseover", function () { SK.over = true; skTurning(); }); box.SetPanelEvent("onmouseout", function () { SK.over = false; });      // the inner panel is what the cursor touches: a frame that is touched itself gets no wheel
  $.RegisterEventHandler("DragStart", hand, function (id, drag) { var ghost = $.CreatePanel("Panel", $.GetContextPanel(), ""); ghost.hittest = false; ghost.style.width = ghost.style.height = "1px"; ghost.style.opacity = "0.01"; drag.displayPanel = ghost; drag.offsetX = drag.offsetY = 0; SK.held = true; skTurning(); return true; });
  $.RegisterEventHandler("DragEnd", hand, function (id, ghost) { if (ghost && ghost.IsValid()) ghost.DeleteAsync(0); SK.held = false; return true; });
}
function skFire(input, value) { var q = SK.view && SK.view.IsValid() ? SK.view.FindChildTraverse("Preview3DItems") : null; if (!q || !SK.ready) return; try { q.FireEntityInput("hero", input, value); } catch (e) { opLog("skins: " + input + " " + e); } }
function skMove() {                        // the hero does what is chosen; in the row of taunts, the chosen taunt
  if (SK.world || SK.solo || !SK.hero || !SK.ready) return; var d = SK.hero[5][SK.slot], w = d && /^taunt/.test(d[0]) && !SK.sets ? SK.worn[SK.slot] : null, x = w ? SK.hero.by[w[0]] : null, g = x ? [x[8], "ACT_DOTA_TAUNT"] : skGemAct(), act = g ? g[1] : SK.move || skRest(), key = act + (g ? g[0] : ""); if (!act || SK.moved === key || !SK.moved && key === skRest()) return;
  SK.moved = key; if (g) skFire("SetActivityModifier", g[0]); skFire("SetActivity", act);
}
function skMoves() {                       // what the hero can do, while he does not turn by himself
  var box = skId("SKMoves"); box.RemoveAndDeleteChildren(); skId("SKSpin").SetHasClass("On", !!SK.still); SK.root.SetHasClass("Still", !!SK.still); if (!SK.still || SK.world) return;
  skActs().forEach(function (m) { var a = "ACT_DOTA_" + m[1], t = SK_MOVES[m[0]], b = skP("Button", box, "", "SKSeg"); skL(b, skT(t[0], t[1]), ""); b.SetHasClass("Active", (SK.move || skRest()) === a); b.SetPanelEvent("onactivate", function () { SK.move = a; SK.moved = "-"; skMove(); box.Children().forEach(function (o) { o.SetHasClass("Active", o === b); }); }); });
}

// ---- choosing
function skKeep() { if (SK.loaded && !SK.world && SK.key !== undefined) SK.mem[SK.key] = [SK.worn, SK.own, SK.now, SK.stars, SK.look]; }
function skHeroOpen(k, fresh) {            // a hero seen before in this session opens from memory: nobody but this script changes a look
  skKeep(); if (fresh) delete SK.mem[k]; SK.world = false; SK.tryon = null; SK.solo = 0; SK.loaded = false; SK.hero = skHero(k); SK.key = k; SK.slot = 0; SK.tab = 0; SK.sets = false; SK.past = []; SK.next = []; SK.move = ""; SK.worn = {}; SK.own = {}; SK.now = {}; SK.stars = {}; skPick(false); skClearFind();
  var h = SK.hero, left = h[5].length * 4 + 1, run = ++SK.load, got = {}, m = SK.mem[k]; skLive(h[5][0][2]);      // the scene starts loading at once and is dressed when the answers are here
  if (m) { SK.worn = m[0]; SK.own = m[1]; SK.now = m[2]; SK.stars = m[3]; SK.look = m[4]; SK.loaded = true; skShowSlot(); skNum("active.png?h=" + h[0], function () {}); return skDraw(); }
  var end = function () { if (--left || run !== SK.load) return; h[5].forEach(function (d, i) { if (got["i" + i] > 0 && h.by[got["i" + i]]) SK.worn[i] = [got["i" + i], Math.max(0, got["s" + i])]; SK.own[i] = got["o" + i]; SK.now[i] = got["n" + i]; }); SK.put = SK.put || {}; if (!SK.pending && SK.put[SK.key] === undefined) SK.put[SK.key] = skSeat(); SK.loaded = true; skShowSlot(); skStars(run); skDraw(); };
  h[5].forEach(function (d, i) { [["i", "id"], ["s", "style"], ["o", "own"], ["n", "now"]].forEach(function (w) { skNum("get.png?h=" + h[0] + "&k=" + i + "&w=" + w[1], function (v) { got[w[0] + i] = v; end(); }); }); });
  skNum("active.png?h=" + h[0], function (v) { SK.look = Math.max(0, v); end(); });
}
function skWorldOpen(i) {
  skKeep(); var w = SK_DATA.world; SK.world = true; SK.solo = 0; SK.loaded = false; SK.slot = i || 0; SK.tab = 0; SK.sets = false; SK.load++; skPick(false); skClearFind(); var left = w.length * 2; SK.mine = SK.mine || {};
  w.forEach(function (x, k) { skNum("world.png?k=" + x[0], function (v) { SK.wear = SK.wear || {}; SK.wear[k] = v > 0 ? v : x[1][0][0]; end(); }); skNum("world.png?w=own&k=" + x[0], function (v) { SK.mine[k] = v; end(); }); });
  function end() { if (!--left && SK.world) { SK.loaded = true; skDraw(); skLive(SK.wear[SK.slot]); } }
}
function skStars(run) { var n = 0; (function next() { skNum("star.png?h=" + SK.hero[0] + "&n=" + n, function (v) { if (run !== SK.load || v <= 0) { if (n && run === SK.load) { skStrip(); skMarks(); } return; } SK.stars[v] = 1; n++; next(); }); })(); }
function skStar(x) { if (SK.stars[x[0]]) delete SK.stars[x[0]]; else SK.stars[x[0]] = 1; skNum("star.png?h=" + SK.hero[0] + "&i=" + x[0], function () {}); skMarks(true); }
function skPlain() { return skT("Стандартная", "Default"); }
function skText() { return SK.hero[5].map(function (d, i) { var w = SK.worn[i]; return w ? w[0] + "." + w[1] : "0"; }).join(","); }
function skSave() { skSend("wear.png?h=" + SK.hero[0] + "&a=" + skText(), "wear" + SK.hero[0]); }
function skPut() {                         // a thing with a gem waits for its files (skLive): a model that is being loaded is not read again from the new package, and the gem would be missing
  skSeen(); skShowSlot(); if (!opInGame() && SK.hero[5].some(function (d, i) { var g = skGemOf(i); return g && (SK.gems || {})[g[0]] > 0; })) skFade(); else skDressAll(); skSave(); skMarks();
}
function skChange(f) { SK.tryon = null; SK.past.push(JSON.stringify(SK.worn)); if (SK.past.length > 40) SK.past.shift(); SK.next = []; f(); skPut(); }
function skStep(from, to) { if (SK.world || !from.length) return; to.push(JSON.stringify(SK.worn)); SK.worn = JSON.parse(from.pop()); skPut(); }
function skWear(x) {                       // a click: puts the thing on, a second click takes it off
  if (SK.world) { SK.wear[SK.slot] = x[0]; skSend("world.png?k=" + SK_DATA.world[SK.slot][0] + "&i=" + x[0], "world" + SK.slot); if (skLiving()) { SK.asking = true; SK.staged = x[0]; SK.ready = false; SK.run++; skFade(); } else skStage(x[0]); return skMarks(); }      // the answer of the service puts it on the stage, see skSend()
  skChange(function () { var w = SK.worn[x[4]]; if (!x[0] || w && w[0] === x[0]) delete SK.worn[x[4]]; else SK.worn[x[4]] = [x[0], x[5].length ? x[5][0][0] : 0]; });
}
function skWearSet(s) { skChange(function () {
  var p = SK.hero[5].findIndex(function (d) { return d[0] === "persona_selector"; }), ks = s[1].map(function (id) { var x = SK.hero.by[id]; return x ? SK.hero[5][x[4]][9] : 0; });      // a set of a persona brings the persona, a usual one takes her off
  if (ks.indexOf(2) >= 0 && !SK.worn[p]) SK.worn[p] = SK.hero[6].filter(function (x) { return x[4] === p; }).map(function (x) { return [x[0], x[5][0][0]]; })[0]; else if (ks.indexOf(1) >= 0 && ks.indexOf(2) < 0) delete SK.worn[p];
  s[1].forEach(function (id) { var x = SK.hero.by[id]; if (x) SK.worn[x[4]] = [id, x[5].length ? x[5][0][0] : 0]; }); }); }
function skRandom() { if (!SK.world) skChange(function () { SK.hero[5].forEach(function (d, i) { var l = SK.hero[6].filter(function (x) { return x[4] === i; }); if (l.length && !skAlone(i) && d[0] !== "persona_selector" && !skOut(i)) { var x = l[Math.floor(Math.random() * l.length)]; SK.worn[i] = [x[0], x[5].length ? x[5][0][0] : 0]; } }); }); }
function skHover(x, b) {                   // shown on the hero after the cursor has rested: a quick sweep over the strip loads nothing
  var run = ++SK.hov; skSay(x ? x[1] + (x[0] ? skRare(x) + (!SK.world && (x[7] & 3) === 2 ? skT(" · берёт призматический гем", " · takes a prismatic gem") : "") : "") : "", b); if (SK.world) return;
  $.Schedule(0.12, function () { if (run !== SK.hov || SK.world || !SK.hero) return; SK.tryon = x ? [x[4], x[0], x[5].length ? x[5][0][0] : 0] : null; if (x) skDress.apply(null, SK.tryon); else skDressAll(); });
}
function skOwn(x) { if (SK.world) { var k = SK.slot; SK.mine[k] = SK.mine[k] === x[0] ? 0 : x[0]; skSend("world.png?w=own&k=" + SK_DATA.world[k][0] + "&i=" + x[0], "own" + Date.now()); skMarks(); return skSay(SK.mine[k] ? skT("Отмечено: это стоит у тебя в Доте", "Marked: you have it equipped in Dota") : skT("Отметка снята", "Mark removed")); }
  if (!x[0]) return; SK.own[x[4]] = SK.own[x[4]] === x[0] ? 0 : x[0]; skSend("own.png?h=" + SK.hero[0] + "&i=" + x[0], "own" + Date.now()); skMarks(); skSay(SK.own[x[4]] ? skT("Отмечено: эта вещь надета у тебя в Доте", "Marked: you wear this item in Dota") : skT("Отметка снята", "Mark removed")); }

// ---- gems: colour + 64 x (animation, or an effect for the courier) + 4096 x rare effect, kept by the service for every thing
function skGemOf(i) {                      // [key, address, colours?, the other list, id, rare effects] of the thing in row i
  if (SK.world) { var k = SK_DATA.world[i][0]; return k === "courier" || SK.wear[i] && (k === "teleport" || k === "blink") ? ["c" + SK.wear[i], "gem.png?i=" + SK.wear[i], 1, k === "courier" ? SK_DATA.gems.t : [], SK.wear[i], []] : null; }
  var w = SK.worn[i], d = SK.hero[5][i], id = w ? w[0] : d[2]; if (!id) return null; return [SK.hero[0] + "." + id, "gem.png?h=" + SK.hero[0] + "&i=" + id, (w ? SK.hero.by[id][7] : d[7]) & 3, SK.hero[8].filter(function (x) { return x[0] === i; }).map(function (x) { return x.slice(1); }), id, (w ? SK.hero.by[id][7] : d[7]) & 4 ? SK_DATA.gems.f : []];
}
function skGemPut(g, n) { SK.gems[g[0]] = n; skSend(g[1].replace("?", "?v=" + n + "&"), "gem" + g[0]); if (opInGame()) skLater(); else skFade(); }
function skUnder(i) {                      // the small line of a row: the place, and what is rare about the thing in it
  if (SK.world || !SK.rows[i]) return; var w = SK.worn[i], g = w && skGemOf(i), f = g && g[5][Math.floor(Math.max(0, (SK.gems || {})[g[0]] || 0) / 4096) - 1];
  SK.rows[i][3].text = skPart(SK.hero[5][i]) + (f ? " · " + skT(f[1] || f[0], f[0]) : w ? skRare(SK.hero.by[w[0]]) : "");
}
function skDot(i) {                        // a small mark in the colour of the gem on the picture of the thing
  var g = skGemOf(i), f = SK.rows[i][4], dot = f.GetChild(f.GetChildCount() - 1); SK.gems = SK.gems || {}; if (!g) return dot.RemoveClass("On"); var v = SK.gems[g[0]];
  if (v === undefined) { SK.gems[g[0]] = -1; dot.RemoveClass("On"); return skNum(g[1], function (n) { if (SK.gems[g[0]] !== -1) return; if (n < 0) delete SK.gems[g[0]]; else { SK.gems[g[0]] = n; var now = SK.rows[i] && skGemOf(i); if (n && now && now[0] === g[0]) { skDot(i); if (SK.tab === 3 && SK.slot === i) skGems(); } } }); }
  skUnder(i); dot.SetHasClass("On", v > 0); if (v > 0) { var c = SK_DATA.gems.c[v % 64 - 1]; dot.style.backgroundColor = c ? c[2] : SK_RAR[4]; }
}
function skGemAct() {                      // the animation of the gem in the open row: [modifier, activity]
  var g = SK.tab === 3 && !SK.world ? skGemOf(SK.slot) : null, t = g && g[3][Math.floor(Math.max(0, (SK.gems || {})[g[0]] || 0) / 64) % 64 - 1]; return t ? [t[2], "ACT_DOTA_" + t[3]] : null;
}
function skGems() {                        // the tab: the gems that Dota itself lets into the thing of the open row, each kind under its own name
  var i = SK.slot, g = skGemOf(i), box = skId("SKStrip"), x = SK.world ? SK_DATA.world[i][1].filter(function (y) { return y[0] === SK.wear[i]; })[0] : SK.worn[i] ? SK.hero.by[SK.worn[i][0]] : null, v = g ? Math.max(0, (SK.gems || {})[g[0]] || 0) : 0; box.RemoveAndDeleteChildren(); SK.tiles = []; SK.full = true; SK.strip = (SK.strip || 0) + 1; skId("SKNone").RemoveClass("On");
  var c = SK_DATA.gems.c, colour = g && (g[2] || v % 64), rare = g ? g[5] : [];
  if (!g || !colour && !g[3].length && !rare.length) return void skL(box, skT("Для этой вещи ничего нет", "Nothing for this item"), "SKDim SKNoGem");
  function part(name, now, all) { var p = skP("Panel", box, "", "SKGemPart"), t = skP("Panel", p, "", "SKGemHead"); skL(t, name, "SKDim"); skL(t, now, "SKItem"); if (all) { t = skP("Button", t, "", "SKGemAll"); skL(t, skT("На все вещи", "On all items"), ""); t.SetPanelEvent("onactivate", all); } return [skP("Panel", p, "", "SKGemLine"), skP("Panel", p, "", "SKGemLine")]; }
  function set(n) { skGemPut(g, n); skDot(i); skGems(); skMove(); }
  function pills(name, l, step) {            // a kind of gem whose values have names
    var now = Math.floor(v / step) % 64, none = skT("Нет", "None"), all = [none].concat(l), a = part(name, all[now] || none); all.forEach(function (t, k) { var b = skP("Button", a[all.length > 4 && k >= Math.ceil(all.length / 2) ? 1 : 0], "", "SKSeg"); skL(b, t, ""); b.SetHasClass("Active", now === k); b.SetPanelEvent("onactivate", function () { set(v + (k - now) * step); }); });
  }
  function has(o) { return Math.max(0, SK.gems[o[0]] || 0); }
  var other = SK.world ? [] : SK.rows.map(function (r, j) { return skGemOf(j); }).filter(function (o) { return o && o[2] && has(o) % 64 !== v % 64; });      // the things that this colour is not on yet
  if (colour) { var a = part(g[2] === 2 ? skT("Призматический гем", "Prismatic gem") : skT("Перекраска", "Recolour"), v % 64 ? skT(c[v % 64 - 1][1] || c[v % 64 - 1][0], c[v % 64 - 1][0]) : skT("Нет", "None"), v % 64 && other.length ? function () { other.forEach(function (o) { skGemPut(o, has(o) - has(o) % 64 + v % 64); }); SK.rows.forEach(function (r, j) { skDot(j); }); skGems(); skMove(); } : null), half = Math.ceil((c.length + 2) / 2); skMine();
    [["None", "Нет", ""]].concat(c).forEach(function (t, k) { var b = skP("Button", a[k < half ? 0 : 1], "", "SKGemC"), d = skP("Panel", b, "", "SKGemIn"); if (k) d.style.backgroundColor = t[2]; else skIcon(d, "Close"); b.SetHasClass("Active", v % 64 === k); b.SetPanelEvent("onactivate", function () { set(v - v % 64 + k); }); skTip(b, function () { return skT(t[1] || t[0], t[0]); }); });
    var own = skP("Button", a[1], "SKMixOpen", "SKGemC"); skIcon(own, "Plus"); own.SetPanelEvent("onactivate", function () { var t = c[v % 64 - 1]; skMix(SK.root.BHasClass("Mixing") ? null : skParse(t ? t[2] : "#d1206a")); }); skTip(own, function () { return skT("Свой цвет", "Own colour"); }); }
  var names = function (l) { return l.map(function (t) { return skT(t[1] || t[0], t[0]); }); };
  if (rare.length) pills(skT("Редкий эффект", "Unusual effect"), names(rare), 4096);
  if (g[3].length) pills(SK.world ? skT("Эфирный гем", "Ethereal gem") : skT("Кинетический гем", "Kinetic gem"), names(g[3]), 64);
}

// ---- an own colour for a gem: a field, a strip of hues, R G B and HEX, all showing the same colour
var SK_BASE = SK_DATA.gems.c.length;
function skHex(c) { return "#" + c.map(function (x) { return ("0" + Math.round(x).toString(16)).slice(-2); }).join(""); }
function skRgb(h, s, v) { return [5, 3, 1].map(function (n) { var k = (n + h * 6) % 6; return 255 * (v - v * s * Math.max(0, Math.min(k, 4 - k, 1))); }); }
function skHsv(c, h) { var a = Math.max.apply(null, c), d = a - Math.min.apply(null, c), r = c[0], g = c[1], b = c[2]; return [d ? ((a === r ? (g - b) / d + 6 : a === g ? (b - r) / d + 2 : (r - g) / d + 4) % 6) / 6 : h || 0, a ? d / a : 0, a / 255]; }      // a grey has no hue: the old one stays
function skParse(t) { t = t.trim().replace("#", ""); if (/^[0-9a-f]{3}$/i.test(t)) t = t.replace(/./g, "$&$&"); return /^[0-9a-f]{6}$/i.test(t) ? [0, 2, 4].map(function (n) { return parseInt(t.substr(n, 2), 16); }) : null; }
function skMine() {                        // the own colours stand behind Valve's in the same list, so everything else treats them alike
  if (SK.hues) return; SK.hues = true; skNum("colour.png", function (n) { if (n < 0) { SK.hues = false; return; }
    for (var k = 0; k < n; k++) (function (k) { skNum("colour.png?n=" + k + "&w=0", function (a) { skNum("colour.png?n=" + k + "&w=1", function (b) { if (a < 0 || b < 0) { SK.hues = false; return; } skMineAt(SK_BASE + k, "#" + ("00000" + (a * 4096 + b).toString(16)).slice(-6)); if (!SK.on) return; SK.rows.forEach(function (r, i) { if (skGemOf(i) && ((SK.gems || {})[skGemOf(i)[0]] || 0) % 64 === SK_BASE + k + 1) skDot(i); }); if (SK.tab === 3) skGems(); }); }); })(k); });
}
function skMineAt(at, hex) { SK_DATA.gems.c[at] = [hex.toUpperCase(), "", hex]; }
// b: the empty panel it fills; put(hex) takes the colour, close() leaves, live(hex) hears every change. Returns { show(rgb), left, right } with places for more
function skMixer(b, id, words, put, close, live) {
  var hsv, rgb, held, m = { left: skP("Panel", b, "", "SKMixLeft"), right: skP("Panel", b, "", "SKMixRight") }, field, white, black, dot, hue, mark, now, t = {}, e;
  function draw(but) {                     // but: the text field the player is typing in, it is left alone
    rgb = skRgb(hsv[0], hsv[1], hsv[2]).map(Math.round); var hex = skHex(rgb); field.style.backgroundColor = skHex(skRgb(hsv[0], 1, 1)); now.style.backgroundColor = hex;
    dot.style.position = Math.round(hsv[1] * 220) + "px " + Math.round((1 - hsv[2]) * 150) + "px 0px"; mark.style.position = Math.round(hsv[0] * 220) + "px 0px 0px";
    [["Hex", hex.toUpperCase()], ["R", rgb[0]], ["G", rgb[1]], ["B", rgb[2]]].forEach(function (x) { if (x[0] !== but && t[x[0]].text !== String(x[1])) t[x[0]].text = String(x[1]); }); if (live) live(hex);
  }
  function typed(k) {                      // a field changed by draw() itself holds the same colour and ends here
    if (!rgb) return; var c = k === "Hex" ? skParse(t.Hex.text) : ["R", "G", "B"].map(function (x) { var v = t[x].text.trim(); return /^\d{1,3}$/.test(v) && +v < 256 ? +v : null; });
    if (!c || c.indexOf(null) >= 0 || c.join() === rgb.join()) return; hsv = skHsv(c, hsv[0]); draw(k);
  }
  function drag(p, take) {                 // the held button leads the point, as it turns the hero; a plain press sets it too
    function at() { var o = p.GetPositionWithinWindow(), c = GameUI.GetCursorPosition(), one = function (x) { return Math.max(0, Math.min(1, x)); }; take(one((c[0] - o.x) / p.actuallayoutwidth), one((c[1] - o.y) / p.actuallayoutheight)); draw(); }
    p.hittest = true; p.SetDraggable(true); p.SetPanelEvent("onactivate", at);
    $.RegisterEventHandler("DragStart", p, function (id, d) { var ghost = $.CreatePanel("Panel", $.GetContextPanel(), ""); ghost.hittest = false; ghost.style.width = ghost.style.height = "1px"; ghost.style.opacity = "0.01"; d.displayPanel = ghost; d.offsetX = d.offsetY = 0; held = p; (function tick() { if (held !== p || !p.IsValid() || !OP.open) return; at(); $.Schedule(0.01, tick); })(); return true; });
    $.RegisterEventHandler("DragEnd", p, function (id, ghost) { if (ghost && ghost.IsValid()) ghost.DeleteAsync(0); held = null; return true; });
  }
  function entry(p, k, name, n) { skL(p, name, "SKDim SKMixName"); var f = t[k] = skP("TextEntry", p, id + k, "SKMixText", { maxchars: String(n) }); if (OP.typing.indexOf(id + k) < 0) OP.typing.push(id + k); f.SetPanelEvent("ontextentrychange", function () { typed(k); }); f.SetPanelEvent("oninputsubmit", function () { put(skHex(rgb)); }); f.SetPanelEvent("oncancel", close); }
  field = skP("Button", m.left, "", "SKMixField"); white = skP("Panel", field, "", "SKMixWhite"); black = skP("Panel", field, "", "SKMixBlack"); dot = skP("Panel", field, "", "SKMixDot"); white.hittest = black.hittest = dot.hittest = false; drag(field, function (x, y) { hsv[1] = x; hsv[2] = 1 - y; });
  hue = skP("Button", m.left, "", "SKMixHue"); mark = skP("Panel", hue, "", "SKMixMark"); mark.hittest = false; drag(hue, function (x) { hsv[0] = Math.min(0.999, x); });
  e = skP("Panel", m.right, "", "SKMixRow"); now = skP("Panel", e, "", "SKMixNew"); entry(e, "Hex", "HEX", 7); t.Hex.AddClass("SKMixHex"); e = skP("Panel", m.right, "", "SKMixRow"); entry(e, "R", "R", 3); entry(e, "G", "G", 3); entry(e, "B", "B", 3);
  e = skP("Panel", m.right, "", "SKAskRow"); [["Put", "SKMain", function () { put(skHex(rgb)); }], ["No", "SKSecond", close]].forEach(function (x, i) { var q = skP("Button", e, id + x[0], x[1]); skL(q, words[i], ""); q.SetPanelEvent("onactivate", x[2]); });
  m.show = function (c) { held = null; hsv = skHsv(c, hsv ? hsv[0] : 0); draw(); }; return m;
}
function skMix(open) {                     // open: the colour to begin with, or nothing to close
  SK.root.SetHasClass("Mixing", !!open); if (open) SK.mixer.show(open); else opMiss();
}
function skMixPut(hex) {
  var i = SK.slot, g = skGemOf(i), h = SK.key; if (!g) return skMix();
  skNum("colour.png?v=" + hex.slice(1), function (n) {
    if (n <= 0) return skFlash(n ? skT("Программа Gem не отвечает, попробуй ещё раз", "The Gem service does not answer, try again") : skT("Все места для своих цветов заняты гемами и избранным", "Every place for own colours is used by gems and favourites"));
    if (n > SK_BASE) skMineAt(n - 1, hex); var v = Math.max(0, SK.gems[g[0]] || 0); skGemPut(g, v - v % 64 + n); skMix(); if (SK.key !== h || !SK.rows[i]) return; skDot(i); if (SK.tab === 3 && SK.slot === i) skGems();
  });
}
function skMixBuild(r) { var b = skP("Panel", r, "SKMix"); b.hittest = true; SK.mixer = skMixer(b, "SKMix", [skT("Вставить", "Insert"), skT("Отмена", "Cancel")], skMixPut, function () { skMix(); }); }

// ---- favourites: whole looks with their gems, and the starred things
function skFavText(f) { return SK.hero[5].map(function (d, i) { var w = f.w[i]; return w ? w[0] + "." + w[1] + "." + (f.g[w[0]] || 0) : "0"; }).join(","); }
function skFavNow() { var f = { w: JSON.parse(JSON.stringify(SK.worn)), g: {} }; for (var i in f.w) f.g[f.w[i][0]] = Math.max(0, (SK.gems || {})[SK.hero[0] + "." + f.w[i][0]] || 0); return f; }
function skFavs(done) {                    // the saved looks of this hero, asked for once
  var k = SK.key, h = SK.hero, l = []; SK.favs = SK.favs || {}; if (SK.favs[k]) return done();
  skNum("fav.png?h=" + h[0], function (n) { var left = n * h[5].length; if (n >= 0 && !left) SK.favs[k] = l; if (!(left > 0)) return done();
    function end() { if (--left) return; SK.favs[k] = SK.favs[k] || l; if (SK.key === k && !SK.world) done(); }
    for (var j = 0; j < n; j++) (function (f, u) { l.push(f); h[5].forEach(function (d, i) { skNum(u + i, function (id) { if (id <= 0 || !h.by[id]) return end(); skNum(u + i + "&w=more", function (m) { f.w[i] = [id, Math.max(0, m) % 32]; skNum(u + i + "&w=rest", function (r) { f.g[id] = Math.floor(Math.max(0, m) / 32) + 64 * Math.max(0, r); end(); }); }); }); }); })({ w: {}, g: {} }, "fav.png?h=" + h[0] + "&n=" + j + "&k=");
  });
}
function skFavName(f) {                    // the set most of its things are from, or its first thing
  var ids = Object.keys(f.w).map(function (i) { return f.w[i][0]; }), best = null, most = 1; SK.hero[7].forEach(function (s) { var n = s[1].filter(function (id) { return ids.indexOf(id) >= 0; }).length; if (n > most) { most = n; best = s[0]; } }); return best || (ids.length ? SK.hero.by[ids[0]][1] : "");
}
function skFavSend(f, on) { var a = skFavText(f); skSend("fav.png?h=" + SK.hero[0] + "&w=" + (on ? "add" : "del") + "&a=" + a, "fav" + SK.hero[0] + a); }
function skFavPut(f) {                     // puts a saved look on, with the gems it had
  skChange(function () { SK.worn = JSON.parse(JSON.stringify(f.w)); }); SK.gems = SK.gems || {};
  SK.hero[5].forEach(function (d, i) { var g = f.w[i] && skGemOf(i); if (g && SK.gems[g[0]] !== (f.g[g[4]] || 0)) { skGemPut(g, f.g[g[4]] || 0); skDot(i); } });
}
function skFavTile(box, f) {
  var b = skP("Button", box, "", "SKTile SKFav"), m = skP("Panel", b, "", "SKMosaic"), on = true; Object.keys(f.w).slice(0, 2).forEach(function (i) { skImg(skP("Image", m, "", "SKBit", { scaling: "stretch-to-cover-preserve-aspect" }), SK.hero.by[f.w[i][0]][3]); });
  var name = skFavName(f); skL(b, name, "SKSetName"); var st = skP("Button", b, "", "SKStar"); skIcon(st, "Star"); st.SetPanelEvent("onactivate", function () { var l = SK.favs[SK.key], at = l.indexOf(f); on = !on; if (on && at < 0) l.push(f); if (!on && at >= 0) l.splice(at, 1); b.SetHasClass("SKFav", on); skFavSend(f, on); });
  b.SetPanelEvent("onactivate", function () { skFavPut(f); }); b.SetPanelEvent("onmouseover", function () { skSay(name); }); b.SetPanelEvent("onmouseout", function () { skSay(""); }); SK.tiles.push([b, f, true, function () { return JSON.stringify(f.w) === JSON.stringify(SK.worn); }]);
}
function skFavStrip() {
  var box = skId("SKStrip"), run = SK.strip = (SK.strip || 0) + 1, find = SK.find.toLowerCase(), has = function (n) { return n.toLowerCase().indexOf(find) >= 0; }; box.RemoveAndDeleteChildren(); box.ScrollToLeftEdge(); box.ScrollToTop(); SK.tiles = []; SK.full = false; skId("SKNone").RemoveClass("On");
  skFavs(function () { if (run !== SK.strip || !SK.on) return; var b = skP("Button", box, "", "SKTile SKPlus"); skIcon(b, "Plus"); skL(b, skT("Сохранить образ", "Save this look"), "SKSetName");
    b.SetPanelEvent("onactivate", function () { var f = skFavNow(), l = SK.favs[SK.key]; if (!l) return; if (!Object.keys(f.w).length) return skFlash(skT("На герое нет ни одной выбранной вещи", "Nothing is chosen on this hero yet")); if (l.some(function (o) { return skFavText(o) === skFavText(f); })) return skFlash(skT("Этот образ уже в избранном", "This look is already saved")); l.push(f); skFavSend(f, true); skFavStrip(); skFlash(skT("Образ сохранён", "Look saved")); });
    (SK.favs[SK.key] || []).slice().reverse().forEach(function (f) { if (has(skFavName(f))) skFavTile(box, f); }); SK.hero[6].forEach(function (x) { if (SK.stars[x[0]] && has(x[1])) skTile(box, x); }); SK.full = true; SK.tiles.forEach(skMark); });
}

// ---- drawing
function skSay(text, at) { var t = skId("SKSay"); SK.said = text; if (!text) return $.Schedule(0.08, function () { if (!SK.said) t.RemoveClass("On"); }); t.text = text; t.AddClass("On"); }
function skDraw() {
  var w = SK.world, h = SK.hero, rows = skId("SKRows"), list = w ? SK_DATA.world.map(function (x) { return x[0]; }) : h[5].map(skPart);
  skId("SKName").text = w ? skT("Мир", "World") : h[2]; SK.root.SetHasClass("World", w); rows.RemoveAndDeleteChildren(); SK.rows = [];
  list.forEach(function (n, i) { var b = skP("Button", rows, "", "SKRow"), f = skP("Panel", b, "", "SKThumb"), im = skP("Image", f, "", "SKPic", { scaling: "stretch-to-cover-preserve-aspect" }), t = skP("Panel", b, "", "SKRowText"); var dim = skL(t, w ? skPart([n]) : n, "SKDim"), l = skL(t, "", "SKItem"); skP("Panel", f, "", "SKDot"); SK.rows.push([b, im, l, dim, f]); b.SetPanelEvent("oncontextmenu", function () { skRow(i, 3); }); b.SetPanelEvent("onactivate", function () { skRow(i, SK.tab === 3 ? 3 : 0); });
    if (!w && SK.hero[5][i][0] === "taunt") skTip(b, function () { return skT("Кнопка насмешки Доты сыграет выбранную, если в Доте на герое надета любая своя насмешка: это проверяет сервер", "Dota's taunt key plays the chosen one if any taunt you own is equipped on this hero: the server checks that"); }); });
  [0, 1, 2].forEach(function (i) { skId("SKLook" + i).SetHasClass("Active", i === SK.look); }); skStrip(); skMarks(); skMoves();
}
function skRare(x) { var r = SK_RARE[x[2]]; return r ? " · " + skT(r[1], r[0]) : ""; }
function skFlash(text) { skSay(text); $.Schedule(2.5, function () { if (SK.said === text) skSay(""); }); }
function skPart(d) { var n = SK_NAMES[d[0].replace("_persona_1", "")]; return skT(d[5] || n[0], d[6] || n[1]); }      // the game's own word for the slot
function skRow(i, tab) { var was = SK.slot; SK.slot = i; skClearFind(); if (SK.world && was !== i) skLive(SK.wear[i]); skTab(tab); }
function skTab(n) { if (SK.root.BHasClass("Mixing")) skMix();                         // 0 the things for the open row, 1 sets, 2 favourites, 3 the gem of the open row
  if (n === 3 && SK.world && !skGemOf(SK.slot)) n = 0; if (n === 3) SK.root.RemoveClass("Grid"); SK.tab = n; SK.sets = n === 1 || n === 2; if (!SK.world) skShowSlot(); skStrip(); skMarks();
}
function skStrip() {                       // tiles are made a few at a time, so even 270 items open without a hitch
  ["SKTabItems", "SKTabSets", "SKTabFavs", "SKTabGem"].forEach(function (id, n) { skId(id).SetHasClass("Active", SK.tab === n); }); skId("SKTabGem").SetHasClass("Gone", SK.world && !skGemOf(SK.slot));
  skId("SKTabItemsText").text = skPart(SK.world ? SK_DATA.world[SK.slot] : SK.hero[5][SK.slot]) + " · " + (SK.world ? SK_DATA.world[SK.slot][1].length : SK.hero[6].filter(function (x) { return x[4] === SK.slot; }).length + 1);
  if (SK.tab === 3) return skGems(); if (SK.tab === 2) return skFavStrip();
  var box = skId("SKStrip"), run = SK.strip = (SK.strip || 0) + 1, l = SK.sets ? SK.hero[7].filter(function (s) { return s[0].toLowerCase().indexOf(SK.find.toLowerCase()) >= 0; }) : skList(), i = 0; box.RemoveAndDeleteChildren(); box.ScrollToLeftEdge(); box.ScrollToTop(); SK.tiles = [];
  SK.full = false; skId("SKNone").SetHasClass("On", !l.length);
  (function some() { if (run !== SK.strip || !SK.on) return; for (var k = i ? 5 : 10; k > 0 && i < l.length; k--, i++) { skTile(box, l[i]); skMark(SK.tiles[i]); } if (i < l.length) $.Schedule(0, some); else SK.full = true; })();
}
function skTile(box, x) {
  var set = SK.tab === 1, b = skP("Button", box, "", "SKTile"), first = set ? SK.hero.by[x[1][0]] : x, im = skP("Image", b, "", "SKPic", { scaling: "stretch-to-cover-preserve-aspect" }); skImg(im, first[3]); var named = set || !first[3] || SK.world && first[6];
  var r = skP("Panel", b, "", "SKRar"); r.style.backgroundColor = SK_RAR[first[2]]; if (named) { skL(b, set ? x[0] : x[1], "SKSetName"); b.SetHasClass("Bare", !first[3]); } if (!set) { if (x[0]) { var own = skP("Button", b, "", "SKMine"); skL(own, skT("у меня", "mine"), ""); own.SetPanelEvent("onactivate", function () { skOwn(x); }); skTip(own, function () { return skT("Эта вещь надета у меня в Доте", "I have this item equipped in Dota"); }); } if (!SK.world && x[0]) { var st = skP("Button", b, "", "SKStar"); skIcon(st, "Star"); st.SetPanelEvent("onactivate", function () { skStar(x); }); } }
  b.SetPanelEvent("onactivate", function () { if (set) skWearSet(x); else skWear(x); }); b.SetPanelEvent("oncontextmenu", function () { if (set || SK.world && !skGemOf(SK.slot)) return; if (!b.BHasClass("Active")) skWear(x); skRow(SK.world ? SK.slot : x[4], 3); });
  b.SetPanelEvent("onmouseover", function () { if (set) skSay(x[0]); else skHover(x, b); }); b.SetPanelEvent("onmouseout", function () { if (set) skSay(""); else skHover(null); }); SK.tiles.push([b, x, set]);
}
function skMark(t) { var x = t[1], w = SK.worn[x[4]], on = t[3] ? t[3]() : t[2] ? x[1].every(function (id) { var y = SK.hero.by[id]; return y && SK.worn[y[4]] && SK.worn[y[4]][0] === id; }) : SK.world ? SK.wear[SK.slot] === x[0] : x[0] ? !!w && w[0] === x[0] : !w; t[0].SetHasClass("Active", on); if (t[2]) return; t[0].SetHasClass("SKFav", !SK.world && !!SK.stars[x[0]]); t[0].SetHasClass("SKOwned", x[0] > 0 && (SK.world ? SK.mine[SK.slot] : SK.own[x[4]]) === x[0]); }
function skMarks(tilesOnly) {              // which thing is on, everywhere it is shown
  SK.tiles.forEach(skMark);
  if (tilesOnly) return; skCount();
  SK.rows.forEach(function (r, i) { var x; if (SK.world) x = SK_DATA.world[i][1].filter(function (y) { return y[0] === SK.wear[i]; })[0]; else { var w = SK.worn[i]; x = w ? SK.hero.by[w[0]] : [0, skPlain(i), 0, SK.hero[5][i][3]]; } r[0].SetHasClass("Active", i === SK.slot && !SK.sets); r[0].SetHasClass("Plain", !SK.world && !SK.worn[i]); r[0].SetHasClass("SKOut", !SK.world && skOut(i)); skUnder(i); if (x) { skImg(r[1], x[3]); r[2].text = x[1]; } skDot(i); });
  skId("SKUndo").SetHasClass("Off", !SK.past.length); skId("SKRedo").SetHasClass("Off", !SK.next.length); skStyles(); if (SK.tab === 3) skGems(); skMove();
}
function skStyles() {                      // variants of the chosen item, only when there are any
  var box = skId("SKStyles"), w = SK.world ? null : SK.worn[SK.slot], x = w ? SK.hero.by[w[0]] : null; box.RemoveAndDeleteChildren(); box.SetHasClass("On", !!x && x[5].length > 1); if (!x || x[5].length < 2) return;
  x[5].forEach(function (s, i) { var b = skP("Button", box, "", "SKSeg"); skL(b, String(i + 1), ""); b.SetHasClass("Active", s[0] === w[1]); b.SetPanelEvent("onactivate", function () { skChange(function () { SK.worn[SK.slot] = [x[0], s[0]]; }); }); skTip(b, function () { return s[1] || skT("Стиль ", "Style ") + (i + 1); }); });
}
function skClearFind() { SK.find = ""; var f = skId("SKFind"); if (f.text) f.text = ""; }
function skPick(on) { SK.picking = on; SK.root.SetHasClass("Picking", on); var f = skId("SKHeroFind"); if (on) { f.text = ""; skFilter(); f.SetFocus(); for (var g = 0; g * 15 < SK.cards.length; g++) skGroup(g); skNum("on.png", function (v) { SK.all = v !== 0; skAll(); }); } else opMiss(); }
function skGroup(g) { skNum("marks.png?n=" + g, function (v) { if (v >= 0) for (var b = 0; b < 15; b++) if (SK.cards[g * 15 + b]) SK.cards[g * 15 + b].SetHasClass("Has", Math.floor(v / Math.pow(2, b)) % 2 === 1); }); }
function skAll() { skId("SKOnText").text = SK.all ? skT("Скины включены", "Skins are on") : skT("Скины выключены", "Skins are off"); skId("SKOnBtn").SetHasClass("Active", SK.all); }
function skBack() { if (SK.root.BHasClass("Full")) SK.root.RemoveClass("Full"); else if (SK.root.BHasClass("Asking")) SK.root.RemoveClass("Asking"); else if (SK.root.BHasClass("Mixing")) skMix(); else if (SK.picking) skPick(false); else if (SK.root.BHasClass("Grid")) SK.root.RemoveClass("Grid"); else if (SK.tab === 3) skTab(0); else return false; return true; }      // Escape: one step back, false when there is nowhere to go inside
function skMatch(h, q) { if (!q) return 2; var flip = q.split("").map(function (c) { var i = "qwertyuiop[]asdfghjkl;'zxcvbnm,.".indexOf(c), j = "йцукенгшщзхъфывапролджэячсмитьбю".indexOf(c); return i >= 0 ? "йцукенгшщзхъфывапролджэячсмитьбю"[i] : j >= 0 ? "qwertyuiop[]asdfghjkl;'zxcvbnm,."[j] : c; }).join(""), best = 0;      // also typed in the wrong layout
  [q, flip].forEach(function (s) { var names = [h[2].toLowerCase()].concat(h[3].split(";")); names.forEach(function (n) { var short = n.split(/[ -]/).map(function (w) { return w.charAt(0); }).join(""); if (n.indexOf(s) === 0 || short === s) best = Math.max(best, 2); else if (n.indexOf(s) > 0) best = Math.max(best, 1); }); }); return best; }
function skFilter() { var q = skId("SKHeroFind").text.toLowerCase().replace(/^\s+|\s+$/g, ""), first = -1, some = -1; SK.cards.forEach(function (b, k) { var m = skMatch(SK_DATA.heroes[k], q); b.SetHasClass("Off", !m); if (m === 2 && first < 0) first = k; if (m && some < 0) some = k; }); SK.first = q ? first >= 0 ? first : some : -1; skId("SKHeroSay").text = q && some < 0 ? skT("Никого не нашлось", "Nobody found") : ""; SK.cards.forEach(function (b, k) { b.SetHasClass("Active", k === SK.first); }); }
function skApply(restart) { SK.root.RemoveClass("Asking"); if (restart && opInGame()) return skSay(skT("Сначала выйди с карты", "Leave the map first")); SK.applying = true; if (!skId("SKApply").BHasClass("Busy")) skProg(skId("SKApply")); skNum("apply.png?go=" + (restart ? 1 : 0), function (v) { if (v >= 0) skState(v); else skWait(); }); }

function skBuild() {
  var r = SK.root = opId("OPSkins"), top, b, i; SK.built = true; SK.load = 0; r.RemoveAndDeleteChildren(); r.AddClass("SKRoot");
  skP("Panel", r, "SKLight"); i = skP("Panel", r, "SKStage"); skP("Panel", i, "SKTurn"); skHold(i); skP("Image", r, "SKFlat", "", { scaling: "stretch-to-fit-preserve-aspect" }); skP("Panel", r, "SKMedia"); skP("Panel", r, "SKWait");
  top = skP("Panel", r, "SKTop"); SK.tabs = ""; i = skP("Image", top, "SKTabs0"); i.hittest = false; i = skP("Button", top, "SKToStats"); i.SetPanelEvent("onactivate", function () { skShow(false); });
  b = skP("Panel", r, "SKTopRight"); skB(b, "", "SKRound", "Search", function () { skPick(!SK.picking); }); skB(b, "", "SKRound", "Gear", function () { SK.ret = true; opScreen("settings"); opShow("gear:skins", function () { if (SK.ret) skShow(false); }); }); skB(b, "", "SKRound", "Close", opClose);
  b = skP("Button", r, "SKTitle"); skL(b, "", "", "SKName"); skIcon(b, "Down"); b.SetPanelEvent("onactivate", function () { skPick(!SK.picking); });
  b = skP("Panel", r, "SKLooks"); skL(b, skT("Образ", "Look"), "SKDim"); [0, 1, 2].forEach(function (k) { var s = skP("Button", b, "SKLook" + k, "SKNum"); skL(s, String(k + 1), ""); s.SetPanelEvent("onactivate", function () { if (SK.look === k) return; skNum("active.png?h=" + SK.hero[0] + "&o=" + k, function () { skHeroOpen(SK.key, true); }); }); });
  skP("Panel", r, "SKRows"); b = skB(r, "SKSpin", "SKRound", "", function () { SK.still = !SK.still; skSpeed(SK.still ? 0 : 1); skMoves(); if (!SK.still) { SK.move = ""; skMove(); } }); skIcon(skP("Panel", b, "", "SKPlayOff"), "Pause"); skIcon(skP("Panel", b, "", "SKPlayOn"), "Play"); skTip(b, function () { return SK.still ? skT("Крутить самой", "Turn by itself") : skT("Остановить вращение", "Stop turning"); });
  skTip(skB(r, "SKWhole", "SKRound", "Whole", function () { skSay(""); SK.root.RemoveClass("Asking"); SK.root.AddClass("Full"); }), function () { return skT("На всю панель", "Fill the panel"); }); skB(r, "SKPart", "SKRound", "Back", function () { SK.root.RemoveClass("Full"); });
  skP("Panel", r, "SKMoves"); b = skP("Panel", r, "SKSide");
  skTip(skB(b, "SKUndo", "SKRound", "Undo", function () { skStep(SK.past, SK.next); }), function () { return skT("Отменить", "Undo"); }); skTip(skB(b, "SKRedo", "SKRound", "Redo", function () { skStep(SK.next, SK.past); }), function () { return skT("Повторить", "Redo"); });
  skTip(skB(b, "", "SKRound", "Dice", skRandom), function () { return skT("Случайный образ", "Random look"); }); skTip(skB(b, "", "SKRound", "Bare", function () { if (!SK.world) skChange(function () { SK.worn = {}; }); }), function () { return skT("Снять всё", "Take everything off"); });
  skTip(skB(b, "", "SKRound", "Copy", function () { if (!SK.world) skNum("copy.png?h=" + SK.hero[0], function (v) { skSay(v === 1 ? skT("Образ скопирован", "Look copied") : skT("Не вышло скопировать", "Could not copy")); }); }), function () { return skT("Скопировать образ текстом", "Copy the look as text"); });
  skTip(skB(b, "", "SKRound", "Paste", function () { skNum("paste.png", function (v) { var k = -1; SK_DATA.heroes.forEach(function (h, i) { if (v > 0 && h[0] === v) k = i; }); if (k < 0) skSay(skT("В буфере нет образа", "No look in the clipboard")); else { skHeroOpen(k, true); skNum("state.png", skState); } }); }), function () { return skT("Вставить образ из буфера", "Paste a look from the clipboard"); });
  skTip(skB(b, "", "SKRound", "Near", function () { SK.root.ToggleClass("Near"); }), function () { return skT("Ближе", "Closer"); });
  i = skB(b, "", "SKRound", "Eye", function () {}); i.SetPanelEvent("onmouseover", function () { var mine = !SK.world && SK.hero[5].some(function (d, i) { return SK.now[i] === 1; }); skSay(mine ? skT("Образ уже в игре: стандартный вид вернётся после перезапуска", "The look is already in the game: the default comes back after a restart") : skT("Стандартный вид", "Default look")); if (!SK.world) skDressAll(true); }); i.SetPanelEvent("onmouseout", function () { skSay(""); if (!SK.world) skDressAll(); });
  skP("Panel", skP("Panel", r, "SKStylesRow"), "SKStyles", "SKSegs"); skL(skP("Panel", r, "SKSayRow"), "", "", "SKSay");
  b = skP("Panel", r, "SKBar"); i = skP("Panel", b, "SKTabs", "SKSegs"); var t = skP("Button", i, "SKTabItems", "SKSeg"); skL(t, "", "", "SKTabItemsText"); t.SetPanelEvent("onactivate", function () { skTab(0); }); t = skP("Button", i, "SKTabSets", "SKSeg"); skL(t, skT("Сеты", "Sets"), ""); t.SetPanelEvent("onactivate", function () { skTab(1); }); t = skP("Button", i, "SKTabFavs", "SKSeg"); skL(t, skT("Избранное", "Favourites"), ""); t.SetPanelEvent("onactivate", function () { skTab(2); }); t = skP("Button", i, "SKTabGem", "SKSeg"); skL(t, skT("Гем", "Gem"), ""); t.SetPanelEvent("onactivate", function () { skTab(3); });
  skTip(skB(b, "SKGrid", "SKRound", "Grid", function () { SK.root.ToggleClass("Grid"); }), function () { return skT("Показать сеткой", "Show as a grid"); });
  t = skB(b, "SKSort", "SKRound", "Sort", function () { SK.sort = (SK.sort + 1) % 3; skSay([skT("Сначала новые", "Newest first"), skT("Сначала редкие", "Rarest first"), skT("По названию", "By name")][SK.sort]); skStrip(); skMarks(); }); skTip(t, function () { return [skT("Сначала новые", "Newest first"), skT("Сначала редкие", "Rarest first"), skT("По названию", "By name")][SK.sort]; });
  t = skP("TextEntry", b, "SKFind", "", { placeholder: skT("Название", "Name"), maxchars: "40" }); t.SetPanelEvent("ontextentrychange", function () { var v = skId("SKFind").text; if (v === SK.find) return; SK.find = v; skStrip(); }); t.SetPanelEvent("oncancel", function () { skClearFind(); skStrip(); opMiss(); });
  skP("Panel", b, "", "SKFill"); t = skP("Button", b, "SKApply"); i = skP("Panel", t, "SKApplyBar"); skP("Panel", i, "SKApplyShine"); i = skP("Panel", t, "SKApplyIn"); skP("Image", i, "SKApplyPic", "", { scaling: "stretch-to-cover-preserve-aspect" }); skL(i, "", "", "SKApplyText"); t.SetPanelEvent("onactivate", function () { if (!t.BHasClass("Busy") && (SK.pending || !t.BHasClass("Idle"))) skApply(false); }); t.SetPanelEvent("oncontextmenu", function () { SK.root.ToggleClass("Asking"); }); skTip(t, function () { return t.BHasClass("Busy") ? "" : skT("Появится в следующем матче или демо · правая кнопка: перезапустить Доту", "Shows in the next match or demo · right button: restart Dota"); });
  skP("Panel", r, "SKStrip"); skL(r, skT("Ничего не нашлось", "Nothing found"), "", "SKNone"); skL(r, skT("Не сохранено: программа Gem не отвечает, повторяю", "Not saved: the Gem service does not answer, trying again"), "", "SKLost");
  skMixBuild(r); b = skP("Panel", r, "SKAsk"); b.hittest = true; skL(b, skT("Показать образ в игре?", "Show the look in the game?"), "SKAskHead"); skL(b, skT("Появится в следующем матче или демо, перезапускать Доту не нужно. Образ видишь только ты, и такими же станут другие игроки на этом герое в стандартных вещах. Если в Доте уже надета своя вещь, наведи на неё в ленте и нажми «у меня».", "It appears in the next match or demo, without a restart of Dota. Only you see the look; others on this hero with default items will look the same to you. If you already have an item equipped, point at it in the strip and press “mine”."), "SKAskText");
  i = skP("Panel", b, "", "SKAskRow"); t = skP("Button", i, "", "SKMain"); skL(t, skT("Применить", "Apply"), ""); t.SetPanelEvent("onactivate", function () { skApply(false); }); t = skP("Button", i, "", "SKSecond"); skL(t, skT("И перезапустить Доту", "And restart Dota"), ""); t.SetPanelEvent("onactivate", function () { skApply(true); });
  skP("Panel", r, "SKCorner"); skIcon(skId("SKCorner"), "Corner");
  b = skP("Panel", r, "SKPicker"); b.hittest = true; i = skP("Panel", b, "SKPickTop"); t = skP("TextEntry", i, "SKHeroFind", "", { placeholder: skT("Герой: джаг, сф, pudge", "Hero: jug, sf, pudge"), maxchars: "30" }); t.SetPanelEvent("ontextentrychange", skFilter); t.SetPanelEvent("oninputsubmit", function () { if (SK.first >= 0) skHeroOpen(SK.first); }); t.SetPanelEvent("oncancel", function () { skPick(false); });
  skL(i, "", "", "SKHeroSay"); skP("Panel", i, "", "SKFill"); t = skP("Button", i, "", "SKWorldBtn"); skL(t, skT("Мир и интерфейс", "World and interface"), ""); t.SetPanelEvent("onactivate", function () { skWorldOpen(0); });
  t = skP("Button", i, "SKOnBtn", "SKWorldBtn"); skL(t, "", "", "SKOnText"); t.SetPanelEvent("onactivate", function () { SK.all = !SK.all; skAll(); skSend("on.png?v=" + (SK.all ? 1 : 0)); });
  SK.cards = []; [0, 1, 2, 3].forEach(function (a) { var g = skP("Panel", b, "", "SKAttr"); skL(g, [skT("Сила", "Strength"), skT("Ловкость", "Agility"), skT("Интеллект", "Intelligence"), skT("Универсальные", "Universal")][a], "SKDim"); var c = skP("Panel", g, "", "SKCards"); SK_DATA.heroes.forEach(function (h, k) { if (h[4] !== a) return; var s = skP("Button", c, "", "SKCard"), m = skP("Image", s, "", "SKPic", { scaling: "stretch-to-cover-preserve-aspect" }); skImg(m, "heroes/" + h[1]); s.SetPanelEvent("onactivate", function () { skHeroOpen(k); }); skP("Panel", s, "", "SKHas"); s.SetPanelEvent("onmouseover", function () { skId("SKHeroSay").text = h[2]; }); s.SetPanelEvent("onmouseout", function () { skId("SKHeroSay").text = ""; }); SK.cards[k] = s; }); });
}
function skTabs(v) {                      // the switch at the top is the same picture as on the other pages
  opNumber("look.png", function (l) { var i = skId("SKTabs0"), u = "tabs.png?k=" + Math.round(100 * Math.max(OP.k || 1, opId("OPSkins").actualuiscale_x || 1)) + "&v=" + v + "." + l; if (i && l >= 0 && SK.tabs !== u) { SK.tabs = u; i.SetImage(OP.base + u); } });
}
function skFit() { var r = opId("OPSkins"); if (r) r.style.uiScale = (100 * (OP.k || 1)).toFixed(1) + "%"; }
function skBody(on) { ["OPHits", "OPSearch"].forEach(function (id) { var p = opId(id); if (p) p.SetHasClass("SKUnder", on); }); var im = opId("OPPics"); if (!im) return; if (!on) im.RemoveClass("SKUnder"); else $.Schedule(0.25, function () { if (SK.on && im.IsValid()) im.AddClass("SKUnder"); }); }      // nothing of the page below reacts while the section covers it
function skAlive() { return SK.built && SK.loaded && !SK.gone && SK.view && SK.view.IsValid() && SK.lang === OPS.lang; }
function skShow(on, closing) {     // closing: the whole panel goes away and comes back to this section
  var r = opId("OPSkins"); if (!on) { if (!SK.on) return; SK.back = !!closing; if (SK.pending) skApply(false); else $.Schedule(0.3, skHome);      // a second of work: nobody has to remember the button
    if (SK.built) { r.RemoveClass("Full"); skSay(""); skMedia(0); } skBody(false); SK.on = false; r.RemoveClass("On"); var t = SK.left = Date.now(); $.Schedule(0.24, function () { if (!SK.on) r.RemoveClass("Live"); });
    $.Schedule(opInGame() ? 0.3 : 90, function () { if (SK.on || SK.left !== t) return; SK.load = (SK.load || 0) + 1; if (SK.built) skDrop(); }); return; }      // hidden it costs no frames; after a minute and a half its memory is given back too; on a map at once, the map shows only what is applied
  if (SK.on) return; SK.on = true; SK.ret = false; $.Schedule(0.5, function () { if (SK.on && !SK.ret && (OP.screen === "settings" || OP.screen === "overlay" || OP.screen === "menubg")) opLeave(); });      // the page below changes when it is covered
  opNumber("style.png", function (v) {      // the look and the language first: everything below is written in it
    if (!SK.on) return; if (opDress(r, v, "menu")) SK.built = false; opStyleSet(r, v); opLook(); var ready = skAlive(); if (SK.lang !== OPS.lang) { SK.built = false; SK.lang = OPS.lang; } if (!SK.built) skBuild();
    skBody(true); r.AddClass("Live"); skFit(); skTabs(v); $.Schedule(0.03, function () { if (SK.on) r.AddClass("On"); }); skNum("state.png", function (n) { if (n >= 0) skState(n); });
    if (ready) { if (skFlat() && SK.world) skMedia(SK.wear[SK.slot]); return SK.full ? 0 : skStrip(); } SK.gone = false; if (SK.world) return skWorldOpen(SK.slot); if (SK.key !== undefined) return skHeroOpen(SK.key);
    skNum("last.png", function (id) { if (SK.key !== undefined || SK.world || !SK.on) return; var k = 0; SK_DATA.heroes.forEach(function (h, i) { if (h[0] === id) k = i; }); skHeroOpen(k); });
  });
}
function skReady() { skNum("mark.png", function (v) { SK.start = SK.born = v < 0 ? undefined : v; skHome(); }); SK.map = opInGame(); skMaps(); opNumber("style.png", function (v) { if (v < 0 || SK.built || OP.open || opInGame()) return; opDress(opId("OPSkins"), v, "menu"); opStyleSet(opId("OPSkins"), v); SK.lang = OPS.lang; skBuild(); $.Schedule(4, skWarm); }); }      // the buttons and the portraits are made while nobody looks

function skWarm() {                        // the first scene after a start of Dota takes up to 20 s: a tiny one is made unseen in the menu, and the next is ready at once
  if (SK.warm || SK.on || OP.open || opInGame()) return; SK.warm = true;
  skNum("last.png", function (id) { if (SK.on || opInGame()) return; var h = SK_DATA.heroes.filter(function (x) { return x[0] === id; })[0] || SK_DATA.heroes[0], n = 0, v = $.CreatePanel("DOTAUIEconSetPreview", opId("OPData"), "", { itemdef: String(h[5][0][2]), drawbackground: "false", renderdeferred: "false", environment: "full_body_loadout", displaymode: "loadout", allowrotation: "false", hittest: "false" });
    v.style.width = v.style.height = "64px"; v.style.opacity = "0.01"; (function wait() { if (!v.IsValid()) return; if (++n > 30 || opInGame()) return v.DeleteAsync(0); $.Schedule(1, wait); })(); });
}

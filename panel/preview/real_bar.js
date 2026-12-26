// the look comes from the service: PORT=.. of preview/svc.py; node preview/real_bar.js out.html hud|menu [style]: the Gem bar (and the opened Gem button) in Dota's real layouts
"use strict";
const fs = require("fs"), { Panel, sim, loc } = require("./pano.js"), R = require("./real.js"), [, , out, where = "hud", style = ""] = process.argv, hud = where === "hud";
const w = R.world(hud ? "hud/hud_reborn.xml" : "dashboard.xml"); w.AddClass("AspectRatio16x9"); w.actuallayoutwidth = 1920; w.actuallayoutheight = 1080;
(function clean(p) { if (p.paneltype === "Label" && /[{#]/.test(p.text)) p.text = ""; p.kids.forEach(clean); })(w);
global.$ = Object.assign(sim.dollar(w, loc), { RegisterKeyBind() {}, RegisterEventHandler() {} }); global.Game = { AddCommand() {}, CreateCustomKeyBind() {}, GetState: () => +(process.env.GS || 10) }; global.GameUI = { CustomUIConfig: () => ({}) };
(async () => {
  if (hud) for (const [i, t] of [["NetGraph_FPS", "89"], ["NetGraph_PING", "29"]]) { let l = w.FindChildTraverse(i); if (!l) l = new Panel("Label", w.FindChildTraverse("NetGraph"), i); l.text = t; }
  (0, eval)(fs.readFileSync(R.G + "scripts/" + (hud ? "d2_gem_bar.js" : "d2_overplus.js"), "utf8").replace(/^"use strict";/, "").replace("(function () {", hud ? "" : "(function () {").replace(/\}\)\(\);\s*$/, hud ? "" : "})();").replaceAll("127.0.0.1:27140", "127.0.0.1:" + (process.env.PORT || 27140)));
  await sim.run(14); gbSkin(); gbTick1(); if (style && !hud) opGemLook(+style); await sim.run(22);
  R.only(w, hud ? ["GemBar", "topbar", "NetGraph"] : ["GemBar", "OPGem", "TopBar"].filter(i => w.FindChildTraverse(i))); console.log(sim.log.slice(0, 4).join("\n")); await R.page(out, R.html(w, w.sc)); process.exit(0);
})();

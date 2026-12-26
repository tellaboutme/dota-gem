// node preview/real_menu.js out.html [main|settings|match|do=<action>+do=<action>]: the menu panel inside Dota's real dashboard, pictures from the running service
"use strict";
const fs = require("fs"), http = require("http"), { Panel, sim, loc } = require("./pano.js"), R = require("./real.js"), [, , out, scr = "main"] = process.argv;
const w = R.world("dashboard.xml"); w.AddClass("AspectRatio16x9"); w.actuallayoutwidth = 1920; (function clean(p) { if (p.paneltype === "Label" && /[{#]/.test(p.text)) p.text = "Герои"; p.kids.forEach(clean); })(w);
global.$ = Object.assign(sim.dollar(w, loc), { RegisterKeyBind() {}, RegisterEventHandler() {} }); const cmds = {}; global.Game = { AddCommand(n, f) { cmds[n] = f; }, GetState: () => 0, CreateCustomKeyBind() {} }; global.GameUI = { CustomUIConfig: () => ({}) }; Panel.prototype.SetFocus = () => {}; Panel.prototype.BReadyForDisplay = () => true; for (const n of ["BHasKeyFocus", "ScrollToLeftEdge", "ScrollToTop", "ScrollParentToMakePanelFit"]) Panel.prototype[n] = Panel.prototype[n] || (() => false);
(async () => {
  (0, eval)(fs.readFileSync(R.G + "scripts/d2_overplus.js", "utf8").replace(/^"use strict";/, "").replaceAll("127.0.0.1:27140", "127.0.0.1:" + (process.env.PORT || 27140))); await sim.run(1); global.opOpen(); await sim.run(6); if (scr === "match") { global.opAct("tip:0"); await sim.run(9); } if (scr === "settings") { global.opAct("gear"); await sim.run(12); } for (const x of scr.split("+").filter(x => x.startsWith("do="))) { global.opAct(x.slice(3)); await sim.run(sim.t + 6); }
  R.only(w, ["OPRoot", "TopBar"].filter(i => w.FindChildTraverse(i))); console.log(JSON.stringify(sim.log.slice(0, 5))); await R.page(out, R.html(w, w.sc)); process.exit(0);
})();

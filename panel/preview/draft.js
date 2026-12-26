// node preview/draft.js out.html [style]: the draft helper in the middle of the picks
"use strict";
const fs = require("fs"), { Panel, sim, html, page, loc, heroes } = require("./pano.js"), S = __dirname + "/../../draft/";
const [, , out, style = ""] = process.argv, id = n => +Object.keys(heroes).find(k => heroes[k].name === "npc_dota_hero_" + n);
const ctx = new Panel("DOTAHudPreGame", null, ""); ctx.actuallayoutwidth = 1920; new Panel("Panel", ctx, "HeroPickScreen");
function team(rid, hs, cls) { const r = new Panel("Panel", ctx, rid); hs.forEach((h, i) => { const s = new Panel("DOTAHudHeroPickingPlayer", r, ""); (cls[i] || []).forEach(c => s.AddClass(c)); const im = new Panel("DOTAHeroImage", s, "HeroImage"); im.heroid = h ? id(h) : 0; }); }
const T = JSON.parse(process.env.STATE || "{}");
team("RadiantTeamPlayers", T.allies || ["", "crystal_maiden", "tidehunter", "", ""], [["HasLaneSelection", "IsLocalPlayerPawn", "LaneSelection__MidLane"]]); team("DireTeamPlayers", T.enemies || ["phantom_assassin", "lion", "zuus", "pudge", ""], []);
new Panel("Panel", ctx, "D2PTDraft"); global.$ = sim.dollar(ctx, loc); global.Game = { GetLocalPlayerInfo: () => ({ player_team_id: 2 }), AddCommand() {}, GetAllPlayerIDs: () => [] }; global.GameUI = { CustomUIConfig: () => ({}) }; global.Players = {};
(async () => {
  (0, eval)(fs.readFileSync(S + "mod/D2PT Draft/files_uncompiled/panorama/scripts/d2pt_draft.js", "utf8").replace(/^"use strict";/, "").replace(/if \(typeof module[^\n]*$/, ""));
  await sim.run(12); const box = ctx.FindChildTraverse("D2PTDraft"); if (style) global.opStyleSet(box, +style), global.DR.lastKey = "", global.drTick1(true);
  console.log(sim.log.filter(l => /error|role=/.test(l)).slice(-2).join("\n"));
  await page(out, `<div id="stage" style="width:200px">${html(box)}</div>`, fs.readFileSync(S + "mod/D2PT Draft/styling.css", "utf8")); process.exit(0);
})();

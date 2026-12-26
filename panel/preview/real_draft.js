// node preview/real_draft.js out.html [style]: the draft helper inside Dota's real pick screen; classes as logged in a real match (me on Dire)
"use strict";
const fs = require("fs"), { Panel, sim, loc, heroes } = require("./pano.js"), R = require("./real.js"), id = n => n ? +Object.keys(heroes).find(k => heroes[k].name === "npc_dota_hero_" + n) : 0;
const [, , out, style = ""] = process.argv, T = JSON.parse(process.env.STATE || "{}"), w = R.world("hud/dota_hud_pregame.xml"); w.RemoveClass("Hidden");
"AllDraftMode BothPicking DOTA_GAMERULES_STATE_HERO_SELECTION EndPregameIntro GameEventActive InspectingHero LoadoutArmoryPregame PreGamePhase AspectRatio16x9".split(" ").forEach(c => w.AddClass(c)); w.actuallayoutwidth = 1920;
const enemies = T.enemies || ["phantom_assassin", "lion", "zuus", "pudge", ""], allies = T.allies || ["", "crystal_maiden", "tidehunter", "", ""], lanes = ["MidLane", "HardSupport", "OffLane", "SafeLane", "Support"], names = "maybe in another life|Purger|GraveDigger|asd|Жук завозник".split("|");
for (const [rid, hs, off] of [["RadiantTeamPlayers", enemies, 0], ["DireTeamPlayers", allies, 5]]) {
  const t = w.FindChildTraverse(rid), slots = t.kids.filter(k => k.paneltype === "DOTAHudHeroPickingPlayer");
  hs.forEach((h, i) => { const s = slots[i]; s.actuallayoutwidth = 128; ("HasBattlePass PlayerConnected ShowRank Slot" + (i + off)).split(" ").forEach(c => s.AddClass(c)); if (!h) s.AddClass("HeroPickNone"); else s.AddClass("ShowHeroBadge");
    if (off) { s.AddClass("HasLaneSelection"); s.AddClass("LaneSelection__" + lanes[i]); if (!i) { s.AddClass("IsLocalPlayerPawn"); s.AddClass("IsLocalPlayer"); } }
    s.FindChildTraverse("HeroImage").heroid = id(h); s.FindChildTraverse("PlayerName").text = names[i]; s.FindChildTraverse("GuildTag").text = ""; s.FindChildTraverse("HeroName").text = h ? heroes[id(h)].localized_name : ""; s.FindChildTraverse("PlayerRank").text = "Легенда III"; const l = s.FindChildTraverse("LaneSelection").kids.find(k => k.paneltype === "Label"); if (l) l.text = ""; });
}
(function clean(p) { if (p.paneltype === "Label" && /[{#]/.test(p.text)) p.text = /^#/.test(p.text) ? "Надпись" : "00"; p.kids.forEach(clean); })(w);
global.$ = sim.dollar(w, loc); global.Game = { GetLocalPlayerInfo: () => ({ player_team_id: 3 }), GetState: () => 3, AddCommand() {}, GetAllPlayerIDs: () => [] }; global.GameUI = { CustomUIConfig: () => ({}) }; global.Players = {};
(async () => {
  (0, eval)(fs.readFileSync(R.G + "scripts/d2pt_draft.js", "utf8").replace(/^"use strict";/, "").replace(/if \(typeof module[^\n]*$/m, ""));
  if (process.env.PAST) { const old = global.opNum || opNum, P = JSON.parse(process.env.PAST);      // what the enemies usually play, per slot (null = hidden profile)
    global.opNum = (u, b, cb) => /^team/.test(u) ? cb(5) : /^prior/.test(u) ? cb((P[+/i=(\d)/.exec(u)[1]] || [9999, 9999])[+/k=(\d)/.exec(u)[1]]) : old(u, b, cb);
    Game.GetAllPlayerIDs = () => [0, 1, 2, 3, 4]; Game.GetPlayerInfo = i => ({ player_id: i, player_team_id: 2, player_steamid: "7656119800000000" + i, player_selected_hero_id: 0 }); }
  await sim.run(12); const box = w.FindChildTraverse("D2PTDraft"); if (style) global.drTheme(box, +style), global.DR.lastKey = "", global.drTick1(true);
  console.log(sim.log.filter(l => /error|fail|role=/.test(l)).slice(-2).join("\n")); R.only(w, ["RadiantTeamPlayers", "DireTeamPlayers", "HeroPickScreen", "D2PTDraft", ...(process.env.TOP ? ["topbar"] : [])]); await R.page(out, R.html(w, w.sc)); process.exit(0);
})();

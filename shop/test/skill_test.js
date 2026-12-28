// node test/skill_test.js <built script>: what to level, on the bar of a real match (Witch Doctor, 28.12.2026): the ultimate always "could level up" and shows a pip too many from level 10 on
"use strict";
const fs = require("fs"), assert = require("assert"), all = fs.readFileSync(process.argv[2], "utf8"), cut = (a, b) => all.slice(all.indexOf(a), all.indexOf(b, all.indexOf(a)));
const slot = JSON.parse(/var D2PT_SLOT = (\{.*?\});/.exec(all)[1]); let bar = {}, hl = 0, free = true, mine = true, T = 0, due = null;
const W = "witch_doctor_", [C, V, M, U] = ["paralyzing_cask", "voodoo_restoration", "maledict", "death_ward"].map(x => W + x);
const env = { D2PT: { hero: "wd", seq: [M, C, M, V, M, U, M, C, C, C] }, D2PT_SLOT: slot, Game: { Time: () => T }, Entities: {}, Abilities: {}, d2ptHeroEnt: () => -1, d2ptMine: () => mine, d2ptHudLevel: () => hl, d2ptLog() {}, d2ptDueTalent: () => due,
  d2ptHudFlag: () => free, d2ptHudAbilities: () => JSON.parse(JSON.stringify(bar)) };
const ask = new Function(...Object.keys(env), cut("var D2PT_ULTS", "\nfunction d2ptCanUpgrade") + "\nreturn d2ptSuggest;")(...Object.values(env));
const see = (level, c, v, m, u, pts = true) => { hl = level; free = pts; bar = { [C]: { lvl: c, max: 4 }, [V]: { lvl: v, max: 4 }, [M]: { lvl: m, max: 4 }, [U]: { lvl: u, max: 3, can: true } }; let r; for (let i = 0; i < 8; i++) { T += .25; r = ask(); } return r && r.replace(W, ""); };
const steps = [[1, 0, 0, 0, 0, "maledict"], [2, 0, 0, 1, 0, "paralyzing_cask"], [4, 1, 0, 2, 0, "voodoo_restoration"], [6, 1, 1, 3, 0, "death_ward"], [7, 1, 1, 3, 1, "maledict"], [10, 3, 1, 4, 1, "paralyzing_cask"], [10, 4, 1, 4, 2, null], [11, 4, 1, 4, 2, "voodoo_restoration"], [12, 4, 2, 4, 2, "death_ward"], [13, 4, 2, 4, 3, "voodoo_restoration"], [14, 4, 3, 4, 3, "voodoo_restoration"], [15, 4, 4, 4, 3, null], [18, 4, 4, 4, 3, "death_ward"], [19, 4, 4, 4, 4, null]];
for (const [l, c, v, m, u, want] of steps) assert.strictEqual(see(l, c, v, m, u, !(l === 10 && u === 2)), want, `level ${l}`);
mine = false; hl = 1; assert.strictEqual(ask(), null); mine = true; assert.strictEqual(see(19, 4, 4, 4, 3), "death_ward");      // a creep was selected: its level says nothing about the hero
env.D2PT.hero = "x"; assert.strictEqual(see(12, 4, 2, 4, 1), "death_ward"); assert.strictEqual(see(11, 4, 2, 4, 1), "voodoo_restoration");      // a hero without the extra pip
console.log("skills ok");

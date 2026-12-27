// node test/score.js port: the end of a match as the HUD script sees it, sent to a running test service
"use strict";
const fs = require("fs"), assert = require("assert"), src = fs.readFileSync(__dirname + "/../mod-src/bar.src.js", "utf8"), cut = n => { const i = src.indexOf("function " + n + "("); return src.slice(i, src.indexOf("\n}\n", i) + 2); };
let state = 10, sent = [];
const GB = { data: {} }, gbLog = () => {}, opNum = (p, b, cb) => { sent.push(p); cb(0); }, P = i => i < 10 ? { player_id: i, player_team_id: i % 2 ? 3 : 2, player_selected_hero_id: i + 1, player_kills: i, player_deaths: 2, player_assists: 3 } : null;
const Game = { GetState: () => state, GetGameWinner: () => 3, GetPlayerInfo: P, GetDOTATime: () => 1800.4 }, Players = { GetLastHits: i => 10 * i, GetGoldPerMin: () => 400.6, GetXPPerMin: () => undefined };
eval(cut("gbTen") + cut("gbScore") + "gbScore(); state = 11; gbScore(); gbScore(); state = 0; gbScore(); state = 11; gbScore();");
assert.equal(sent.length, 2, "once for every match"); assert.match(sent[0], /^score\.png\?w=3&t=1800&d=1\.0\.2\.3\.0\.401\.0,3\.2\.2\.3\.20\.401\.0,/);
fetch("http://127.0.0.1:" + process.argv[2] + "/" + sent[0]).then(async r => { assert.equal(r.status, 200); console.log("score ok"); });

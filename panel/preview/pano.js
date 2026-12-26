// Runs a real mod script against a small stand-in for Dota's panel system and writes what it built as HTML,
// styled by the mod's own CSS (translated by pano.css.js rules below). For previews and visual checks, not a perfect copy of the game.
"use strict";
const fs = require("fs"), http = require("http"), path = require("path"), HOME = process.env.HOME;
class Panel {
  constructor(t, par, id, a) { this.paneltype = t; this.id = id || ""; this.kids = []; this.cls = new Set(); this.par = par || null; this.style = {}; this.visible = true; this.text = ""; this.ev = {}; this.vars = {};
    this.contentwidth = this.contentheight = this.desiredlayoutwidth = this.desiredlayoutheight = 0; this.actuallayoutwidth = 100; this.actuallayoutheight = 40; this.actualuiscale_x = 1; if (t === "Image") this.actuallayoutwidth = this.actuallayoutheight = 0; this.ok = true;
    if (a) { for (const k in a) if (k !== "class") this[k] = a[k]; } if (par) par.kids.push(this); }
  Children() { return this.kids; } GetChildCount() { return this.kids.length; } GetChild(i) { return this.kids[i]; } GetParent() { return this.par; }
  AddClass(c) { this.cls.add(c); } RemoveClass(c) { this.cls.delete(c); } BHasClass(c) { return this.cls.has(c); } SetHasClass(c, v) { v ? this.cls.add(c) : this.cls.delete(c); } ToggleClass(c) { this.SetHasClass(c, !this.cls.has(c)); }
  FindChild(id) { return this.kids.find(k => k.id === id) || null; }
  FindChildTraverse(id) { for (const k of this.kids) { if (k.id === id) return k; const r = k.FindChildTraverse(id); if (r) return r; } return null; }
  FindChildrenWithClassTraverse(c) { const o = []; (function w(p) { p.kids.forEach(k => { if (k.cls.has(c)) o.push(k); w(k); }); })(this); return o; }
  SetPanelEvent(e, f) { this.ev[e] = f; } ClearPanelEvent(e) { delete this.ev[e]; } SetDialogVariable(k, v) { this.vars[k] = v; } IsValid() { return this.ok; } SetDraggable() {} ClearPropertyFromCode(k) { delete this.style[k]; } SwitchClass(k, v) { this.sw = this.sw || {}; if (this.sw[k]) this.RemoveClass(this.sw[k]); this.sw[k] = v; this.AddClass(v); } IsSizeValid() { return true; } GetPositionWithinWindow() { return { x: 0, y: 0 }; }
  RemoveAndDeleteChildren() { this.kids.forEach(k => k.kill()); this.kids = []; } kill() { this.ok = false; this.kids.forEach(k => k.kill()); } DeleteAsync() { this.kill(); if (this.par) this.par.kids = this.par.kids.filter(k => k !== this); }
  BLoadLayout() { this.RemoveAndDeleteChildren(); return true; }      // the own colours: their rules have to be in the CSS already (theme_css.expand with own=)
  BCreateChildren(x) { const m = /<(\w+)([^>]*)\/?>/.exec(x), a = {}; m[2].replace(/(\w+)=["']([^"']*)["']/g, (_, k, v) => { a[k] = v; }); new Panel(m[1], this, a.id || "", a); return true; }
  SetImage(u) { this.src = u; if (!/^http/.test(u)) return; if (/\/(log|role|warm)\.png/.test(u)) { (sim.sent = sim.sent || []).push(decodeURIComponent(u)); return; }
    sim.net++; http.get(u, r => { const b = []; r.on("data", d => b.push(d)); r.on("end", () => { sim.net--; const x = Buffer.concat(b); if (x.length > 24) { this.contentwidth = x.readUInt32BE(16); this.contentheight = x.readUInt32BE(20); } }); }).on("error", () => { sim.net--; }); }
}
const sim = { t: 0, q: [], net: 0, log: [], Panel,
  schedule(d, f) { sim.q.push([sim.t + (d || 0), f]); },
  async run(until) { for (;;) { while (sim.net > 0) await new Promise(r => setTimeout(r, 2)); sim.q.sort((a, b) => a[0] - b[0]); if (!sim.q.length || sim.q[0][0] > until) break; const [t, f] = sim.q.shift(); sim.t = Math.max(sim.t, t); f(); } sim.t = until; },
  dollar(ctx, loc) { return { GetContextPanel: () => ctx, CreatePanel: (t, p, id, a) => new Panel(t, p, id, a), Schedule: sim.schedule, Msg: (...a) => sim.log.push(a.join(" ")), Localize: loc || (s => s), DispatchEvent() {}, RegisterForUnhandledEvent() {} }; } };

const C = HOME + "/.local/share/d2pt-shop/constants/", J = n => JSON.parse(fs.readFileSync(C + n + ".json"));
const items = J("items"), abil = J("abilities"), heroes = J("heroes"), byNpc = {}; for (const k in heroes) byNpc[heroes[k].name] = heroes[k];
const loc = s => { const n = s.replace(/^#/, "").replace("DOTA_Tooltip_ability_", ""); return n.startsWith("npc_dota_hero") ? (byNpc[n] || {}).localized_name || n : n.startsWith("item_") ? (items[n.slice(5)] || {}).dname || n : (abil[n] || {}).dname || s; };
const CDN = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/", ASSETS = HOME + "/.local/share/d2-overplus/preview-assets/", want = new Set();
const pic = rel => { want.add(rel); return "file://" + ASSETS + rel; };
function img(p) {
  if (p.paneltype === "DOTAHeroImage") { const h = p.heroid ? heroes[p.heroid] : byNpc[/^npc_/.test(p.heroname || "") ? p.heroname : "npc_dota_hero_" + p.heroname]; return h && pic((p.heroimagestyle === "icon" ? "heroes/icons/" : "heroes/") + h.name.slice(14) + ".png"); }
  if (/^DOTA(ShopItem|ItemImage)$/.test(p.paneltype) && p.itemname) return pic("items/" + p.itemname.slice(5).replace(/^recipe_.*/, "recipe") + ".png");
  if (p.paneltype === "DOTAAbilityImage" && p.abilityname) return pic("abilities/" + p.abilityname + ".png");
  if (/refresh_psd/.test(p.src || "")) return "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.4'%3E%3Cpath d='M20 12a8 8 0 1 1-2.5-5.8M20 3v5h-5'/%3E%3C/svg%3E".replace(/'/g, "%27");
  const r = /handicap\/(\w+?)icon_/.exec(p.src || ""); if (r) return "file://" + HOME + "/.local/share/d2-overplus/medals/role" + { safelane: 1, midlane: 2, offlane: 3, softsupport: 4, hardsupport: 5 }[r[1]] + ".png";
  return null;
}
const esc = s => String(s).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const kebab = k => k.replace(/[A-Z]/g, c => "-" + c.toLowerCase());
function html(p) {
  if (!p.visible) return "";
  const i = img(p), st = Object.keys(p.style).map(k => decl(kebab(k), p.style[k])).join(";"), mask = /refresh_psd/.test(p.src || "") || i && /medals\/role/.test(i);
  return `<div class="p t-${p.paneltype} ${[...p.cls].join(" ")}"${p.id ? ` id="${p.id}"` : ""} style="${st}${i ? mask ? `;-webkit-mask:url('${i}') center/contain no-repeat;background:var(--wash,#fff)` : `;background-image:url('${i}')` : ""}">` + (p.paneltype === "Label" ? esc(p.text) : p.kids.map(html).join("")) + "</div>";
}
function decl(k, v) {
  v = String(v).trim();
  if (k === "flow-children") return "--flow:" + v;
  if (k === "horizontal-align") return "--ha:" + v; if (k === "vertical-align") return "--va:" + v;
  if ((k === "width" || k === "height") && /fill-parent-flow/.test(v)) return `--fill-${k[0]}:1`;
  if ((k === "width" || k === "height") && v === "fit-children") return `${k}:auto`;
  if (k === "visibility") return v === "collapse" ? "--off:1" : "--off:0"; if (k === "ignore-parent-flow") return "position:absolute";
  if (k === "overflow") return "overflow:" + (/noclip/.test(v) ? "visible" : "hidden"); if (k === "saturation") return `filter:saturate(${v})`; if (k === "wash-color") return "--wash:" + v; if (k === "text-overflow") return "white-space:nowrap;overflow:hidden";
  if (k === "font-weight" && v === "medium") return "font-weight:500"; if (k === "text-shadow") return `text-shadow:${v.replace(/(px) [\d.]+ (#)/, "$1 $2")}`;
  if (/^(sound|transition|animation|pre-transform)/.test(k)) return "";
  const g = /^gradient\( ?linear, ?(\S+) (\S+), ?(\S+) (\S+), ?from\( ?(\S+) ?\),(.*)to\( ?(\S+) ?\) ?\)$/.exec(v);
  if (g) { const mid = [...g[6].matchAll(/color-stop\( ?([\d.]+), ?(\S+) ?\)/g)].map(m => `${m[2]} ${m[1] * 100}%,`).join(""); return `background-color:transparent;background-image:linear-gradient(${g[2] !== g[4] ? "180deg" : "90deg"},${g[5]},${mid}${g[7]})`; }
  if (k === "background-color") return `background-image:none;background-color:${v}`;
  return `${k}:${v}`;
}
function css(text) {
  return text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/([^{}]+)\{([^}]*)\}/g, (_, sel, body) => {
    if (sel.includes("@")) return "";
    const s = sel.trim().replace(/(^|[\s,>])(DOTA\w+|Label|Button|Image|Panel)\b/g, "$1.t-$2");
    return `${s} { ${body.split(";").map(d => d.trim()).filter(Boolean).map(d => { const i = d.indexOf(":"); return decl(d.slice(0, i).trim(), d.slice(i + 1)); }).join(";")} }\n`;
  });
}
const FONT = HOME + "/.local/share/Steam/steamapps/common/dota 2 beta/game/dota/panorama/fonts/";
const BASE = `@font-face{font-family:R;src:url("file://${FONT}radiance-regular.otf")}@font-face{font-family:R;font-weight:500 600;src:url("file://${FONT}radiance-semibold.otf")}@font-face{font-family:R;font-weight:700;src:url("file://${FONT}radiance-bold.otf")}
${["flow", "ha", "va", "fill-w", "fill-h", "off"].map(n => `@property --${n}{syntax:"*";inherits:false}`).join("")}
body{margin:0;background:#0e1116;font-family:R,sans-serif;color:#fff}.p{box-sizing:border-box;position:relative;min-width:0;min-height:0;flex-shrink:0;background-size:cover;background-position:center;font-size:16px;line-height:1.2}.t-Label{white-space:pre;flex-shrink:1}.t-DOTAShopItem,.t-DOTAItemImage{background-size:100% 100%}
`;
const LAYOUT = `document.querySelectorAll(".p").forEach(e=>{const c=getComputedStyle(e),g=n=>c.getPropertyValue("--"+n).trim(),f=g("flow");if(g("off")==="1"){e.style.display="none";return}
if(!e.classList.contains("t-Label"))e.style.display=f?"flex":"grid";if(f){e.style.flexDirection=/down/.test(f)?"column":"row";if(/wrap/.test(f))e.style.flexWrap="wrap";e.style.alignItems="flex-start"}else if(!e.classList.contains("t-Label")){e.style.justifyItems="start";e.style.alignItems="start"}
const pf=getComputedStyle(e.parentElement).getPropertyValue("--flow").trim(),A={left:"start",top:"start",center:"center",middle:"center",right:"end",bottom:"end"},h=A[g("ha")],v=A[g("va")];
if(!pf){e.style.gridArea="1/1";if(h)e.style.justifySelf=h;if(v)e.style.alignSelf=v}else if(/down/.test(pf)){if(h)e.style.alignSelf=h}else if(v)e.style.alignSelf=v;
if(g("fill-w")){if(/right/.test(pf))e.style.flex="1 1 0";else e.style.width="100%"}if(g("fill-h")){if(/down/.test(pf))e.style.flex="1 1 0";else e.style.height="100%"}
if(c.position==="absolute"){if(g("ha")==="right")e.style.right=0;if(g("va")==="bottom")e.style.bottom=0}});`;
async function assets() { for (const r of want) { const f = ASSETS + r; if (fs.existsSync(f)) continue; fs.mkdirSync(path.dirname(f), { recursive: true }); const x = await fetch(CDN + r); if (x.ok) fs.writeFileSync(f, Buffer.from(await x.arrayBuffer())); else console.log("no picture", r); } }
async function page(file, body, style) { await assets(); fs.writeFileSync(file, `<!doctype html><meta charset="utf-8"><style>${BASE}${css(style)}</style>${body}<script>${LAYOUT}</script>`); }
module.exports = { Panel, sim, html, page, loc, byNpc, heroes, items, abil, img, decl, FONT, assets };

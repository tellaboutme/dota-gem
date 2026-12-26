// Dota's own layout tree and stylesheets (see extract.sh) rendered in Chromium: our modules in their real surroundings.
// A stylesheet only reaches panels made by its own layout file, so every selector's last part is tied to that file's number.
"use strict";
const fs = require("fs"), path = require("path"), { Panel, img, decl, FONT, assets } = require("./pano.js");
const G = process.env.ASSETS || process.env.HOME + "/.local/share/d2-overplus/preview-assets/game/panorama/", scopes = [], own = {};
(function index(d) { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = d + f.name; if (f.isDirectory()) index(p + "/"); else { const m = /<\/snippets>\s*<(\w+)|^\t<(?!styles|scripts|snippets)(\w+)/m.exec(fs.readFileSync(p, "utf8")); const t = m && (m[1] || m[2]); if (/^DOTA/.test(t || "") && !own[t]) own[t] = p; } } })(G + "layout/");
function parse(file) {
  const s = fs.readFileSync(file, "utf8").replace(/<!--[\s\S]*?-->/g, ""), root = { t: "", a: {}, k: [] }, st = [root], re = /<(\/?)([\w-]+)((?:\s+[\w:.-]+="[^"]*")*)\s*(\/?)>/g; let m;
  while ((m = re.exec(s))) { if (m[1]) { st.pop(); continue; } const n = { t: m[2], a: {}, k: [] }; for (const x of m[3].matchAll(/([\w:.-]+)="([^"]*)"/g)) n.a[x[1]] = x[2].replace(/&apos;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&"); st[st.length - 1].k.push(n); if (!m[4]) st.push(n); }
  return root.k[0];
}
function scope(file) { let i = scopes.findIndex(x => x.file === file); if (i < 0) { const r = parse(file), st = r.k.find(k => k.t === "styles"); i = scopes.push({ file, css: st ? st.k.map(k => k.a.src.replace("s2r://panorama/", G).replace(/\.vcss$/, ".css")) : [], root: r.k.find(k => !/^(styles|scripts|snippets)$/.test(k.t)) }) - 1; } return i; }
function make(n, par, sc, depth) {
  const p = new Panel(n.t, par, n.a.id); p.sc = sc; (n.a.class || "").split(/\s+/).filter(Boolean).forEach(c => p.AddClass(c)); p.text = n.t === "Label" ? (n.a.text || "") : ""; p.inline = n.a.style || ""; if (n.a.visible === "false") p.visible = false;
  for (const k of ["heroimagestyle", "itemname", "src"]) if (n.a[k]) p[k] = n.a[k];
  if (own[n.t] && depth < 6 && scopes[sc].file !== own[n.t]) { const i = scope(own[n.t]), r = scopes[i].root; p.sc = i; p.outer = sc; (r.a.class || "").split(/\s+/).filter(Boolean).forEach(c => p.AddClass(c)); p.inline += ";" + (r.a.style || ""); r.k.forEach(k => make(k, p, i, depth + 1)); }
  n.k.forEach(k => make(k, p, sc, depth)); return p;
}
const world = file => { const i = scope(G + "layout/" + file); return make(scopes[i].root, null, i, 0); };
const PSEUDO = /:(?!hover\b|active\b|focus\b|not\b|first-child\b|last-child\b)[\w-]+/;
function sheet(i) {
  let out = "", defs = {};
  for (const f of scopes[i].css) {
    if (!fs.existsSync(f)) continue;
    let s = fs.readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}/g, "");
    s = s.replace(/@define\s+([\w-]+)\s*:\s*([^;]+);/g, (_, k, v) => { defs[k] = v.trim(); return ""; });
    out += s.replace(/([^{}]+)\{([^{}]*)\}/g, (_, sel, body) => {
      const L = sel.split(",").map(x => x.trim().replace(/:enabled/g, "")).filter(x => x && !PSEUDO.test(x) && !/@/.test(x)); if (!L.length) return "";
      const S = L.map(x => x.replace(/(^|[\s>+~(])([A-Z]\w*)/g, "$1x-$2") + `[s~="${i}"]`).join(",");
      const B = body.split(";").map(d => d.trim()).filter(Boolean).map(d => { const c = d.indexOf(":"); return rdecl(d.slice(0, c).trim(), d.slice(c + 1).trim().replace(/[A-Za-z][\w-]*/g, w => defs[w] !== undefined ? defs[w] : w)); }).filter(Boolean).join(";");
      return B ? `${S}{${B}}\n` : "";
    });
  }
  return out;
}
function rdecl(k, v) {
  if (k === "opacity-brush") { const stops = [...v.matchAll(/(from|to|color-stop)\( ?(?:([\d.]+), ?)?(#\w+) ?\)/g)].map(m => `${m[3]} ${m[1] === "from" ? 0 : m[1] === "to" ? 100 : m[2] * 100}%`); return `-webkit-mask-image:linear-gradient(${/0% 0%, 0% 100%/.test(v) ? "180deg" : "90deg"},${stops.join(",")})`; }
  if (k === "font-family" && /Unifraktur/.test(v)) return "font-family:UnifrakturCook,R";
  if (v.split("(").length !== v.split(")").length) return "";      // Valve's own files have a few; a browser would drop everything after one
  if ((k === "width" || k === "height")) {
    const f = /fill-parent-flow\( ?([\d.]+)/.exec(v); if (f) return `--fill-${k[0]}:${f[1]};--p${k[0]}:;${k}:auto`;
    if (/%$/.test(v)) return `--p${k[0]}:${v};--fill-${k[0]}:;${k}:${v}`;
    const r = /(width|height)-percentage\( ?([\d.]+)%/.exec(v); if (r) return `aspect-ratio:${k === "width" ? r[2] / 100 : 100 / r[2]};${k}:auto`;
    return `--p${k[0]}:;--fill-${k[0]}:;${v === "fit-children" ? `${k}:auto` : `${k}:${v}`}`;
  }
  if (k === "overflow") { const [x, y = x] = v.split(/\s+/), o = z => /noclip/.test(z) ? "visible" : /scroll/.test(z) ? "auto" : /clip/.test(z) ? "clip" : "visible"; return `--ov:${/noclip/.test(v) ? "noclip" : "x"};overflow-x:${o(x)};overflow-y:${o(y)}`; }
  if (k === "text-overflow") return `--to:${v}`; if (k === "position") { const [x, y] = v.split(/\s+/); return `position:relative;left:${x};top:${y}`; } if (k === "x" || k === "y") return `position:relative;${k === "x" ? "left" : "top"}:${v}`;
  if (k === "ignore-parent-flow") return `--ign:${v === "true" ? 1 : ""}`; if (k === "z-index") return `z-index:${v}`;
  if (k === "ui-scale") return "zoom:" + v;
  if (k === "color" && /gradient/.test(v)) return "color:" + (/#\w+/.exec(v) || ["#fff"])[0]; if (k === "brightness" || k === "opacity-mask" || k === "border-brush" || k === "background-img-opacity" || k === "tooltip-position") return "";
  if (k === "blur") return `filter:blur(${(/[\d.]+/.exec(v) || [0])[0]}px)`;
  if (/s2r:|file:/.test(v)) return "";
  return decl(k, v);
}
const esc = s => String(s).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])), kebab = k => k.replace(/[A-Z]/g, c => "-" + c.toLowerCase());
function html(p, sc) {
  if (!p.visible || p.ok === false || p.skip) return ""; const s = p.sc === undefined ? sc : p.sc, i = /^http:/.test(p.src || "") ? p.src : img(p), role = /medals\/role|refresh_psd/.test(i || p.src || "");
  const st = [...p.inline ? p.inline.split(";").filter(x => x.includes(":")).map(x => { const c = x.indexOf(":"); return rdecl(x.slice(0, c).trim(), x.slice(c + 1).trim()); }) : [], ...Object.keys(p.style).map(k => rdecl(kebab(k), String(p.style[k])))].join(";");
  return `<x-${p.paneltype}${p.onpath ? " data-path" : ""} class="p ${[...p.cls].join(" ")}"${p.id ? ` id="${p.id}"` : ""} s="${s}${p.outer !== undefined ? " " + p.outer : ""}" style="${st}${i ? role ? `;-webkit-mask:url('${i}') center/contain no-repeat;background:var(--wash,#fff)` : `;background:url('${i}') center/100% 100%` : ""}">` + (p.paneltype === "Label" ? esc(p.text) : p.kids.map(k => html(k, s)).join("")) + `</x-${p.paneltype}>`;
}
const BASE = `@font-face{font-family:UnifrakturCook;src:url("file://${FONT}unifrakturcook-bold.ttf")}@font-face{font-family:R;font-weight:300;src:url("file://${FONT}radiance-light.otf")}@font-face{font-family:R;font-weight:400;src:url("file://${FONT}radiance-regular.otf")}@font-face{font-family:R;font-weight:500 600;src:url("file://${FONT}radiance-semibold.otf")}@font-face{font-family:R;font-weight:700;src:url("file://${FONT}radiance-bold.otf")}@font-face{font-family:R;font-weight:900;src:url("file://${FONT}radiance-black.otf")}
${["flow", "ha", "va", "fill-w", "fill-h", "off", "pw", "ph", "ov", "to", "ign"].map(n => `@property --${n}{syntax:"*";inherits:false}`).join("")}
body{margin:0;background:#0e1116;color:#fff;font:18px R}:where(.p){box-sizing:border-box;position:relative;min-width:0;min-height:0;display:block;border:0 solid transparent}:where(x-Label){white-space:pre-line;overflow-wrap:break-word;line-height:1.2}.p{font-family:R!important}`;
const LAYOUT = `const V=(c,n)=>c.getPropertyValue("--"+n).trim(),E=[...document.querySelectorAll(".p")];
for(const e of E){const c=getComputedStyle(e),f=V(c,"flow"),lab=e.localName==="x-label";e._c={f,ha:V(c,"ha"),va:V(c,"va"),fw:V(c,"fill-w"),fh:V(c,"fill-h"),pw:V(c,"pw"),ph:V(c,"ph"),ov:V(c,"ov"),to:V(c,"to"),ig:V(c,"ign"),off:V(c,"off")==="1"&&!e.hasAttribute("data-path"),mx:parseFloat(c.marginLeft)+parseFloat(c.marginRight),my:parseFloat(c.marginTop)+parseFloat(c.marginBottom),lab};}
const A={left:"start",top:"start",center:"center",middle:"center",right:"end",bottom:"end"};
for(const e of E){const q=e._c,s=e.style;if(q.off){s.display="none";continue}
if(!q.lab){const fl=q.f&&q.f!=="none";s.display=fl?"flex":"grid";if(fl){s.flexDirection=/down/.test(q.f)?"column":/up/.test(q.f)?"column-reverse":/left/.test(q.f)?"row-reverse":"row";if(/wrap/.test(q.f))s.flexWrap="wrap";s.alignItems="flex-start";s.alignContent="flex-start"}else{s.gridTemplate="minmax(0,1fr)/minmax(0,1fr)";s.justifyItems="start";s.alignItems="start"}}
const P=e.parentElement&&e.parentElement._c;if(!P)continue;const col=/down|up/.test(P.f),row=/right|left/.test(P.f),flow=(col||row)&&!q.ig,h=A[q.ha],v=A[q.va];s.flexShrink=P.ov==="noclip"?0:1;
if(q.pw)s.width="calc("+q.pw+" - "+q.mx+"px)";if(q.ph)s.height="calc("+q.ph+" - "+q.my+"px)";
if(!flow){if(col||row){s.position="absolute";if(q.ha==="right")s.right=0;else if(q.ha==="center"){s.left=0;s.right=0;s.marginInline="auto"}else if(!s.left)s.left=0;if(q.va==="bottom")s.bottom=0;else if(/center|middle/.test(q.va)){s.top=0;s.bottom=0;s.marginBlock="auto"}else if(!s.top)s.top=0}else{s.gridArea="1/1";if(h)s.justifySelf=h;if(v)s.alignSelf=v}}
else if(col){if(h)s.alignSelf=h}else if(v)s.alignSelf=v;
if(q.ph==="100%"&&row&&flow&&!P.lab){s.height="auto";s.alignSelf="stretch"}if(q.pw==="100%"&&col&&flow&&!P.lab){s.width="auto";s.alignSelf="stretch"}
if(q.fw){if(row&&flow)s.flex=q.fw+" 1 0px";else s.width="calc(100% - "+q.mx+"px)"}if(q.fh){if(col&&flow)s.flex=q.fh+" 1 0px";else s.height="calc(100% - "+q.my+"px)"}
if(q.to==="ellipsis"){s.whiteSpace="nowrap";s.overflow="hidden";s.textOverflow="ellipsis"}if(q.to==="shrink"){s.whiteSpace="nowrap";s.overflow="hidden"}}
document.fonts.ready.then(()=>{const o=E.filter(e=>e.offsetParent!==null||e._c&&!e._c.off).map(e=>{const r=e.getBoundingClientRect();return[e.localName.slice(2),e.id,e.className.slice(2),Math.round(r.x*10)/10,Math.round(r.y*10)/10,Math.round(r.width*10)/10,Math.round(r.height*10)/10,e._c.lab?e.textContent:"",e.scrollWidth-e.clientWidth,e.scrollHeight-e.clientHeight,E.indexOf(e.parentElement),E.indexOf(e),getComputedStyle(e).fontSize]});const x=document.createElement("script");x.type="text/plain";x.id="boxes";x.textContent=JSON.stringify(o);document.body.append(x)});`;
async function page(file, body, w = 1920, h = 1080) { await assets(); for (const u of new Set(body.match(/http:\/\/127\.0\.0\.1:[^'"\s)]+/g) || [])) body = body.replaceAll(u, "data:image/png;base64," + Buffer.from(await (await fetch(u.replaceAll("&amp;", "&"))).arrayBuffer()).toString("base64"));      // the service refuses pictures to pages of a browser, this one is a file
  const used = new Set([...body.matchAll(/ s="([\d ]+)"/g)].flatMap(m => m[1].split(" ").map(Number))); fs.writeFileSync(file, `<!doctype html><meta charset="utf-8"><style>${BASE}</style>${scopes.map((_, i) => used.has(i) ? `<style>${sheet(i)}</style>` : "").join("")}<div style="width:${w}px;height:${h}px;position:relative;overflow:hidden;display:grid;grid-template:minmax(0,1fr)/minmax(0,1fr)">${body}</div><script>${LAYOUT}</script>`); }
// draw only the way to the given panels and what is inside them; the rest still exists for the script
function only(root, ids) { const keep = new Set(); for (const id of ids) { let p = root.FindChildTraverse(id); if (!p) { console.log("no panel", id); continue; } (function all(q) { keep.add(q); q.kids.forEach(all); })(p); while ((p = p.par)) keep.add(p), p.onpath = true; } (function go(p) { p.skip = !keep.has(p); p.kids.forEach(go); })(root); }
module.exports = { only, world, make, html, page, scopes, G, own };

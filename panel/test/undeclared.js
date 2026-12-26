// Dota runs the mods in strict mode, the tests do not (they need the functions as globals). Assigning to a name nobody declared works here and
// stops the mod there: 2026-12-24 one ";" instead of "," switched the whole draft helper off. This finds such names.
// node undeclared.js script.js ...
"use strict";
const fs = require("fs");
let bad = 0;
for (const f of process.argv.slice(2)) {
  try { new (require("vm").Script)(fs.readFileSync(f, "utf8")); } catch (e) { bad++; console.log(f.split("/").pop() + ": " + e); }      // 2026-12-26: a "," for a ";" switched the draft helper off once more
  const src = fs.readFileSync(f, "utf8").replace(/\/\/[^\n]*|\/\*[^]*?\*\/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'/g, x => x[0] === "/" ? "" : '""'), known = new Set();
  for (const m of src.matchAll(/\bfunction\s*(\w*)\s*\(([^)]*)\)/g)) { known.add(m[1]); m[2].split(",").forEach(x => known.add(x.trim())); }
  for (const m of src.matchAll(/\bcatch\s*\((\w+)\)/g)) known.add(m[1]);
  for (const m of src.matchAll(/\b(?:var|let|const)\s+/g)) {      // walk one declaration list up to its end at depth 0
    let i = m.index + m[0].length, d = 0, name = true;
    for (; i < src.length; i++) {
      const c = src[i]; if ("([{".includes(c)) d++; else if (")]}".includes(c)) { if (--d < 0) break; } else if (!d && c === ";") break; else if (!d && c === ",") { name = true; continue; }
      if (name && /[\w$]/.test(c)) { const w = /^[\w$]+/.exec(src.slice(i))[0]; known.add(w); i += w.length - 1; name = false; if (/^\s+in\b/.test(src.slice(i + 1))) break; }
    }
  }
  for (const m of src.matchAll(/(^|[^\w$.])([A-Za-z_$][\w$]*)\s*(?:[-+*\/|&]?=(?![=>])|\+\+|--)/gm)) if (!known.has(m[2])) { bad++; console.log(f.split("/").pop() + ": '" + m[2] + "' is never declared, line " + src.slice(0, m.index + 1).split("\n").length); }
}
console.log(bad ? "UNDECLARED " + bad : "names ok"); process.exit(bad ? 1 : 0);

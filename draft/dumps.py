#!/usr/bin/env python3
"""Reassemble the mod's chunked debug dumps from the d2pt-shop log. Usage: dumps.py [dump|tree] [N=1 latest]  ; dumps.py lines (plain DRAFT lines)"""
import re, sys, os
LOG = os.path.expanduser("~/.local/share/d2pt-shop/d2pt-shop.log")
kind = sys.argv[1] if len(sys.argv) > 1 else "dump"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 1
text = open(LOG, errors="replace").read()
if kind == "lines":
    print("\n".join(l[:300] for l in text.splitlines() if "MOD DRAFT " in l and "[dump" not in l and "[tree" not in l)[-6000:]); sys.exit()
# entries start with "<ts> MOD DRAFT [tag #id.n] ..." and may contain embedded newlines
rx = re.compile(r"^\d{4}-\d\d-\d\dT[\d:]+ MOD DRAFT \[(\w+) #(\d+)\.(\d+)\] ", re.M)
ms = list(rx.finditer(text)); groups = {}
for i, m in enumerate(ms):
    end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
    body = text[m.end():end]
    body = re.sub(r"\n\d{4}-\d\d-\d\dT[\d:]+ .*$", "", body, flags=re.S) if re.search(r"\n\d{4}-\d\d-\d\dT", body) else body.rstrip("\n")
    groups.setdefault((m.group(1), int(m.group(2))), []).append((int(m.group(3)), body))
order = {}
for i, m in enumerate(ms): order.setdefault((m.group(1), int(m.group(2))), i)
ids = sorted((k for k in groups if k[0] == kind), key=lambda k: order[k])   # by position in the log = chronological
if not ids: sys.exit("no %s dumps in the log yet" % kind)
for k in ids[-n:]:
    print(f"##### {k[0]} #{k[1]}"); print("".join(b for _, b in sorted(groups[k])))

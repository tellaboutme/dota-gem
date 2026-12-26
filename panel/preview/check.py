"""python3 preview/check.py boxes.json root-id...: faults in our own panels on a real-layout page (see real.js)."""
import json, sys
def faults(boxes, roots):
    by = {b[11]: b for b in boxes}; out = []
    def chain(b):
        while b: yield b; b = by.get(b[10])
    kids = {}
    for b in boxes: kids.setdefault(b[10], []).append(b)
    for b in boxes:
        up = list(chain(b)); root = next((u for u in up if u[1] in roots), None)
        if not root or b is root or b[5] <= 1 or b[6] <= 1: continue
        t, x, y, w, h, fs = b[7], *b[3:7], float(b[12][:-2]); name = f"{b[0]}#{b[1]}.{b[2]} {t[:40]!r}"
        if any('#D2PTData' in str(u[1]) or u[1] in ("D2PTData", "D2PTDraftData", "OPData", "D2PTDataBox") for u in up): continue
        if t and h > fs * 1.2 * (3.6 if "D2PTTalText" in b[2] else 1.6): out.append(("wraps to two lines", name, [w, h]))
        if t and b[8] > max(1, .12 * w):         # up to 12% the game makes the font a little smaller
            out.append(("text cut off", name, b[8]))
        scroll = any(u[1] in ("D2PTPanel", "D2PTCols") for u in up)
        if x < root[3] - 1 or x + w > root[3] + root[5] + 1 or (not scroll and (y < root[4] - 1 or y + h > root[4] + root[6] + 1)): out.append(("outside the window", name, [x, y, w, h]))
        p = by.get(b[10])
        if p and p is not root and t and (x + w > p[3] + p[5] + 1.5 or y + h > p[4] + p[6] + 2.5): out.append(("sticks out of its parent", name, [round(x + w - p[3] - p[5], 1), round(y + h - p[4] - p[6], 1)]))
    lab = [b for b in boxes if b[7] and b[5] > 1 and any(u[1] in roots for u in chain(b))]
    for i, a in enumerate(lab):
        for b in lab[i + 1:]:
            ox, oy = min(a[3] + a[5], b[3] + b[5]) - max(a[3], b[3]), min(a[4] + a[6], b[4] + b[6]) - max(a[4], b[4])
            if ox > 2 and oy > 4: out.append(("texts overlap", f"{a[7][:24]!r} / {b[7][:24]!r}", [round(ox), round(oy)]))
    return out
if __name__ == "__main__":
    boxes = json.load(open(sys.argv[1])); f = faults(boxes, set(sys.argv[2:])); print("panels", len(boxes), "faults", len(f)); [print("  ", *x) for x in f[:20]]

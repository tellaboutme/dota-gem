"""Fits the role model on half of the sample and measures it on the other half (then swaps)."""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import roles_model as R
rows = [json.loads(l) for l in open(os.path.expanduser("~/.local/share/d2-overplus/role_sample.jsonl"))]
teams = []
for m in rows:
    for t in (m["p"][:5], m["p"][5:]):
        by = {1: [], 2: [], 3: []}
        for i, p in enumerate(t): by.get(p["lane_role"], []).append(i)
        if [len(by[k]) for k in (1, 2, 3)] != [2, 1, 2]: continue       # truth only where the lanes are the clear 2-1-2
        a, b = sorted(by[1], key=lambda i: -t[i]["lh10"]), sorted(by[3], key=lambda i: -t[i]["lh10"])
        if min(t[a[0]]["lh10"] - t[a[1]]["lh10"], t[b[0]]["lh10"] - t[b[1]]["lh10"]) < 8: continue
        tr = [0] * 5; tr[a[0]], tr[a[1]], tr[by[2][0]], tr[b[0]], tr[b[1]] = 1, 5, 2, 3, 4
        teams.append((t, m["dur"], tr))
def fit(ts):
    H = {}
    for t, d, tr in ts:
        for p, r in zip(t, tr): H.setdefault(str(p["hero_id"]), [0] * 5)[r - 1] += 1
    T = {k: [[] for _ in range(5)] for k in R.TEAM}; S = {k: [[] for _ in range(5)] for k in R.SOLO}
    for t, d, tr in ts:
        for p, f, r in zip(t, R.team_feats(t, d), tr):
            for k in R.TEAM: T[k][r - 1].append(f[k])
            for k, v in R.solo_feats({**p, "duration": d}).items(): S[k][r - 1].append(v)
    q = lambda D: {k: [(st.mean(x), max(.25, st.pstdev(x))) for x in v] for k, v in D.items()}
    return {"team": q(T), "solo": q(S), "heroes": H}
def score(ts, F, lanes, **kw):
    ok = n = full = 0; core = 0; hi = [0, 0]
    for t, d, tr in ts:
        g, c = R.assign(t, d, lanes, F, **kw)
        ok += sum(a == b for a, b in zip(g, tr)); core += sum((a < 4) == (b < 4) for a, b in zip(g, tr)); n += 5; full += g == tr
        for a, b, x in zip(g, tr, c):
            if x >= .9: hi[0] += a == b; hi[1] += 1
    return ok, n, full, core, hi[0], hi[1]
# split by match order, so both teams of one match never land on both sides
h = len(teams) // 2; A, B = teams[:h], teams[h:]
while h and A[-1][1] == B[0][1]: A, B = A[:-1], [A[-1]] + B
fa, fb = fit(A), fit(B)
def cv(lanes, **kw): return [x + y for x, y in zip(score(B, fa, lanes, **kw), score(A, fb, lanes, **kw))]
print("matches", len(rows), "teams with clear lanes", len(teams))
for lanes in (False, True):
    ok, n, full, core, a, b = cv(lanes)
    print(f"parsed={lanes}: position {ok/n:.1%}, whole team {full*5/n:.1%}, core/support {core/n:.1%}; when confident >=90%: {a}/{b} = {a/max(1,b):.1%}")
one = [(R.solo({**p, 'duration': d, 'lane_role': None}, F).index(max(R.solo({**p, 'duration': d, 'lane_role': None}, F))) + 1 == r) for ts, F in ((B, fa), (A, fb)) for t, d, tr in ts for p, r in zip(t, tr)]
pr = [R.prior(p['hero_id'], {}).index(max(R.prior(p['hero_id'], {}))) + 1 == r for t, d, tr in teams for p, r in zip(t, tr)]
print(f"one player alone {sum(one)/len(one):.1%}; hero only {sum(pr)/len(pr):.1%}")
if "--save" in sys.argv: json.dump(fit(teams), open(R.FITF, "w")); print("saved")

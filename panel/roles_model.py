"""Who played which position (1-5).
Team view: the five positions are handed out once each, choosing the most likely split over all 120 options.
Evidence: where D2PT sees the hero played, farm compared with team mates, support items, and lanes when the replay is parsed."""
import itertools, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
MATRIX = json.load(open(os.path.expanduser("~/.local/share/d2pt-grids/matrix.json")))["pos"]
FITF = os.path.join(HERE, "roles_fit.json")
FIT = json.load(open(FITF)) if os.path.exists(FITF) else None
SUPPORT_ITEMS = {42, 43, 218, 40, 188, 30, 180, 214, 79, 90, 231, 254, 102, 92, 267, 269, 229, 226, 931, 1128, 187, 232, 908, 37, 265, 36}   # wards, dust, smoke, gem, arcane/tranquil boots, mek, pipe, glimmer, force...
TEAM = ("lh", "gpm", "xpm", "tower", "ast", "sup")
SOLO = ("lhm", "gpm", "xpm")


K_BRACKET = 12      # checked with roles/check.py: matches from the user's own bracket, worth this many D2PT games


def prior(hero, counts=None):
    g = [(MATRIX.get(str(p), {}).get(str(hero)) or [0, 0])[1] for p in range(1, 6)]
    s = sum(g)
    base = [(x + 0.02 * s + 5) / (1.1 * s + 25) for x in g]
    c = (counts if counts is not None else (FIT or {}).get("heroes", {})).get(str(hero)) or [0] * 5
    return [(K_BRACKET * x + y) / (K_BRACKET + sum(c)) for x, y in zip(base, c)]


def team_feats(ps, dur):
    """Each player's numbers as a deviation from the team mean, so game length and stomps cancel out."""
    raw = [{"lh": math.sqrt(p.get("last_hits") or 0), "gpm": (p.get("gold_per_min") or 0) / 100, "xpm": (p.get("xp_per_min") or 0) / 100,
            "tower": math.sqrt(p.get("tower_damage") or 0) / 10, "ast": (p.get("assists") or 0) / 5,
            "sup": sum((p.get(f"item_{i}") or 0) in SUPPORT_ITEMS for i in range(6))} for p in ps]
    mean = {k: sum(r[k] for r in raw) / len(raw) for k in TEAM}
    return [{k: r[k] - mean[k] for k in TEAM} for r in raw]


def solo_feats(m):
    mins = max(1, m["duration"] / 60)
    return {"lhm": (m.get("last_hits") or 0) / mins, "gpm": (m.get("gold_per_min") or 0) / 100, "xpm": (m.get("xp_per_min") or 0) / 100}


def loglik(f, fit, pos, keys):
    return sum(-0.5 * ((f[k] - fit[k][pos][0]) / fit[k][pos][1]) ** 2 - math.log(fit[k][pos][1]) for k in keys)


def lane_ll(p, pos, w=4.0):
    """Parsed replay: 1 = safe lane (pos 1, 5), 2 = mid (pos 2), 3 = off lane (pos 3, 4)."""
    lr = p.get("lane_role")
    return 0 if lr not in (1, 2, 3) else w * (pos in {1: (0, 4), 2: (1,), 3: (2, 3)}[lr])


def assign(ps, dur, lanes=True, fit=None, wf=0.3, wp=1.0):
    """Five players of one team -> (positions 1..5 in the same order, confidence 0..1)."""
    fit = fit or FIT; heroes, fit = fit.get("heroes", {}), fit["team"]
    fs = team_feats(ps, dur)
    sc = [[wp * math.log(pr[k]) + wf * loglik(f, fit, k, TEAM) + (lane_ll(p, k) if lanes else 0) for k in range(5)] for p, f, pr in ((p, f, prior(p["hero_id"], heroes)) for p, f in zip(ps, fs))]
    opts = sorted(((sum(sc[i][k] for i, k in enumerate(o)), o) for o in itertools.permutations(range(5))), reverse=True)
    z = sum(math.exp(s - opts[0][0]) for s, _ in opts)
    best = opts[0][1]
    conf = [sum(math.exp(s - opts[0][0]) for s, o in opts if o[i] == best[i]) / z for i in range(5)]
    return [k + 1 for k in best], conf


def picks(heroes):
    """Draft stage: only the picked heroes are known -> [(position, probability)] for each, positions not repeated in the odds."""
    pr, m, top, best = [prior(h) for h in heroes], [[0.0] * 5 for _ in heroes], -1, ()
    for o in itertools.permutations(range(5), len(heroes)):
        w = math.prod(pr[i][k] for i, k in enumerate(o))
        for i, k in enumerate(o):
            m[i][k] += w
        if w > top:
            top, best = w, o
    return [(k + 1, x[k] / sum(x)) for x, k in zip(m, best)]


def history(rows, n=20):
    """What a player played lately, before any pick: five shares in percent, or None for a hidden or nearly empty history.
    Checked on 24 matches (games before the match only): right in 59%, 20% by chance; with the hero added 86% instead of 81%."""
    ms = [m for m in rows or [] if m.get("game_mode") != 19][:n]
    if len(ms) < 5:
        return None
    c = [1.0] * 5
    for m in ms:
        for i, x in enumerate(solo(m)): c[i] += x
    return [round(100 * x / sum(c)) for x in c]


def solo(m, fit=None, w=0.6):
    """One player's match without team data -> probability of each position."""
    if m.get("pos"):                                 # STRATZ has seen the lanes
        return [float(k + 1 == m["pos"]) for k in range(5)]
    fit = fit or FIT
    f, pr, fit = solo_feats(m), prior(m["hero_id"], fit.get("heroes", {})), fit["solo"]
    s = [math.log(pr[k]) + w * loglik(f, fit, k, SOLO) + lane_ll(m, k) for k in range(5)]
    t = max(s); e = [math.exp(x - t) for x in s]
    return [x / sum(e) for x in e]


def shares(rows):
    out = [0.0] * 5
    for m in rows:
        for i, x in enumerate(solo(m)):
            out[i] += x
    return [x / len(rows) for x in out] if rows else out


KEEP = "player_slot hero_id lane_role last_hits gold_per_min xp_per_min tower_damage assists kills deaths account_id item_0 item_1 item_2 item_3 item_4 item_5".split()


def sample_row(m):
    """A parsed ranked match in the form roles/check.py learns from, or None."""
    ps = m.get("players") or []
    if m.get("lobby_type") != 7 or m.get("duration", 0) < 1200 or len(ps) != 10 or not all(p.get("lane_role") and p.get("lh_t") for p in ps):
        return None
    return {"id": m["match_id"], "dur": m["duration"], "p": [{**{k: p.get(k) for k in KEEP}, "lh10": p["lh_t"][min(10, len(p["lh_t"]) - 1)]} for p in ps]}

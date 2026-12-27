"""Builds what the panel shows from cached data."""
import datetime, traceback
import party
from data import WINDOWS, real, summary, won
from render import ROLES, games, mode
from themes import DEFAULT, tr
from roles_model import assign, shares, solo


LAST = [None]                  # the last answer of parties(): (for what, the guesses)


def parties(st, me, live):
    """Who of the ten players of the match that is on now queued together, see party.guess(), as it was when they met: the odds must not fade while they play. My own party is what Dota names (live["mates"])."""
    ids, mates = live["ids"], live.get("mates"); key = (st, ids[:], live["heroes"][:], mates and mates[:], mates is None, getattr(st, "version", 0), live["t"]); was = LAST[0]
    if was and was[0] == key: return was[1]
    try:
        def info(p): q, rows = st.player(p), st.matches(p); return {"rows": rows if isinstance(rows, list) else None, "rank": q.get("rank_tier"), "name": (q.get("profile") or {}).get("personaname"), "guild": st.guild(p)}
        last = [m.get("lobby_type") == 7 for m in (st.matches(me) or [])[:20]]; ranked = min(.9, max(.3, sum(last) / len(last))) if last else .6      # Dota does not say whether this is a ranked match; checked: the odds hardly change
        found = party.guess(ids, live["heroes"], info, st.seats(me), None if mates is None else [me, *mates], ranked, live["t"]) if any(ids) else []
    except Exception: found = []; st.log("error", path="parties", tb=traceback.format_exc()[-1500:])      # an odd answer of a source must not take the page, the cards and the finished match with it
    LAST[0] = key, found; return found


def table(st, me, live):
    """The ten players of the match that is on now: {"a": my team, "e": the other one}, my party first, players of one party side by side. slot: the number that the draft's cards use; None for a friend whom Dota has not put on a place yet.
    party: 0, 1 allies, 2, 3 enemies; p: how sure that is, 1 = Dota names it; why: see party.guess()."""
    ids = live["ids"]; mates = live.get("mates"); out = {}; n = 0
    for letter, first in (("a", 0 if live["mine"] else 5), ("e", 5 if live["mine"] else 0)):
        t = [{"pid": ids[i], "hero": live["heroes"][i] or 0, "slot": i, "party": None, "p": 0, "why": None} for i in range(first, first + 5)]
        if letter == "a" and not any(ids):               # the picks have only begun: my party is known, their places are not
            for p, pid in zip(t, [me] + [x for x in mates or [] if x != me]): p.update(pid=pid, slot=None, **{"party": 0, "p": 1} if mates else {})
        for k, g in enumerate(sorted((g for g in parties(st, me, live) if g["at"][0] // 5 == first // 5), key=lambda g: (me not in [ids[i] for i in g["at"]], g["at"]))):
            for i in g["at"]: t[i - first].update(party=n + k, p=g["p"], why=g["why"])
        t.sort(key=lambda p: (p["pid"] != me, p["party"] is None, p["party"] or 0))
        out[letter] = t; n = 2
    return out


def reason(p, s):
    """Why these players are taken for a party, in a few words."""
    kind, *x = p["why"]
    if kind != "games": return tr(s, {"guild": "одна гильдия", "names": "похожие ники", "fresh": "прошлую игру играл в пати", "places": "по местам и рангам"}[kind])
    n, last = x; d = (datetime.date.today() - datetime.date.fromtimestamp(last)).days
    ago = tr(s, ("сегодня", "вчера")[d]) if d < 2 else (f"{d} days ago" if s["lang"] else f"{d} дн. назад") if d < 60 else f"{d // 30} months ago" if s["lang"] else f"{d // 30} мес. назад"
    return f"{games(n, s)} together, last {ago}" if s["lang"] else f"вместе {games(n, s)}, последняя {ago}"


def middle(ranks):
    """The average medal of a team, in the same numbers: 53 = the fifth medal with three stars."""
    n = [5 * (t // 10) + min(5, t % 10 or 1) - 1 for t in ranks if t]; a = round(sum(n) / len(n)) if n else 0
    return min(80, a // 5 * 10 + a % 5 + 1) if n else None


def now(st, me, live, days, s):
    """The page of the match that is on now, in the shape of match()."""
    teams = []; seats = st.seats(me)
    for letter, team in table(st, me, live).items():
        rows = []
        for p in team:
            d = who(st, p["pid"], p["hero"], days, s); own = st.matches(p["pid"]) if p["pid"] else []; full = summary(own if isinstance(own, list) else [], WINDOWS[-1]); sh = shares(full["rows"]) if full["games"] > 4 else []
            rows.append({**d, **p, "why": reason(p, s) if p["why"] and p["p"] < 1 else "", "me": p["pid"] == me, "name": ((st.player(p["pid"]).get("profile") or {}).get("personaname") if p["pid"] else None) or tr(s, "Аноним" if any(live["ids"]) else "Ещё не видно"),
                         "pos": sh.index(max(sh)) + 1 if sh else 0, "top": [h for h, *_ in full["heroes"][:5]], "form": [won(m) for m in full["rows"][:10]], "met": sum(p["pid"] in ten for _, ten, _ in seats) if p["pid"] and p["pid"] != me else 0})
        wr = [p["wr"] for p in rows if p["wr"] is not None]
        teams.append({"name": tr(s, "Союзники" if letter == "a" else "Враги"), "players": rows, "wr": round(sum(wr) / len(wr)) if wr else None, "known": len(wr), "rank": middle([p["rank"] for p in rows])})
    return {"live": True, "id": 0, "state": "", "teams": teams, "seen": any(live["ids"]), "score": st.score(), "guess": s["party"] and any(p["why"] for t in teams for p in t["players"]), "party": [p["name"] for p in teams[0]["players"] if not p["me"] and p["party"] is not None and p["p"] == 1]}


def people(st, me, want=None, s=DEFAULT, live=None):
    """Everyone in the list: key -> basic facts. Keys: me, f0-3 mates, a0-4 allies, e0-4 enemies, x = searched. live: the ten players of the match that is on now, see App.players(); without it the last match."""
    prof = st.player(me)
    out = {"me": {"pid": me, "name": (prof.get("profile") or {}).get("personaname") or tr(s, "Ты"), "rank": prof.get("rank_tier")}}
    titles = {"me": tr(s, "Ты")}
    mates = [p for p in sorted(st.peers(me), key=lambda p: -p["with_games"]) if p["with_games"] > 1][:4]
    for i, p in enumerate(mates):
        out[f"f{i}"] = {"pid": p["account_id"], "name": p["personaname"] or tr(s, "Без имени"), "rank": st.player(p["account_id"]).get("rank_tier"),
                        "note": (f"together {games(p['with_games'], s)} in 180 days, winrate {round(100 * p['with_win'] / p['with_games'])}%" if s["lang"]
                                 else f"вместе {games(p['with_games'], s)} за 180 дней, винрейт {round(100 * p['with_win'] / p['with_games'])}%")}
    if mates:
        titles["f0"] = tr(s, "Часто в пати")
    mine = st.matches(me)
    mine = [x for x in mine or [] if real(x)]
    last = max(mine, key=lambda x: x["start_time"]) if mine else None; m = st.match(last["match_id"]) if last else None
    if live:
        for letter, team in table(st, me, live).items():
            for i, q in enumerate(team):
                p = st.player(q["pid"]) if q["pid"] else {}
                out[f"{letter}{i}"] = {"pid": q["pid"], "name": (p.get("profile") or {}).get("personaname") or tr(s, "Аноним" if any(live["ids"]) else "Ещё не видно"), "rank": p.get("rank_tier"), "hero": q["hero"], "note": tr(s, "в этом матче"), "party": q["party"], "sure": q["p"] == 1, "slot": q["slot"]}
            for i, q in enumerate(team):
                if s["party"] and q["party"] is not None: out[f"{letter}{i}"]["note"] += f" · {tr(s, 'пати')}: " + ", ".join(out[f"{letter}{j}"]["name"] for j, o in enumerate(team) if o is not q and o["party"] == q["party"]) + (f", {round(100 * q['p'])}% ({reason(q, s)})" if q["p"] < 1 else "")
        titles.update(a0=tr(s, "Этот матч: союзники"), e0=tr(s, "Этот матч: враги"))
    elif m and m.get("players"):
        pl = sorted(m["players"], key=lambda p: p["player_slot"])
        my_side = last["player_slot"] < 128      # from my own list: in the match itself I can be anonymous
        for letter, side in (("a", my_side), ("e", not my_side)):
            t = [p for p in pl if (p["player_slot"] < 128) == side][:5]
            pos = assign(t, m["duration"])[0] if len(t) == 5 else [0] * len(t)
            ids = [p.get("party_id") for p in t]
            groups = [g for g in dict.fromkeys(ids) if g is not None and ids.count(g) > 1]
            first = {g: min(n for n, q in zip(pos, t) if q.get("party_id") == g) for g in groups}
            order = sorted(zip(pos, t), key=lambda x: (first.get(x[1].get("party_id"), x[0]), x[0]))    # by role, but a party stays together
            for i, (n, p) in enumerate(order):
                out[f"{letter}{i}"] = {"pid": p.get("account_id"), "name": p.get("personaname") or tr(s, "Аноним"), "rank": p.get("rank_tier"),
                                       "hero": p["hero_id"], "pos": n, "note": f"{tr(s, ROLES[n - 1])} {tr(s, 'в последнем матче')}" if n else "",
                                       "party": groups.index(p["party_id"]) + (2 if letter == "e" else 0) if p.get("party_id") in groups else None}
        titles.update(a0=tr(s, "Последний матч: союзники"), e0=tr(s, "Последний матч: враги"))
        if not m.get("version") and st.jobs and not getattr(st.tl, "spare", False):
            st.later(f"ask:{m['match_id']}", lambda: st.ask_parse(m["match_id"]))
    if want:
        p = st.player(want)
        out["x"] = {"pid": want, "name": (p.get("profile") or {}).get("personaname") or f"ID {want}", "rank": p.get("rank_tier"), "note": f"ID {want}"}
    return out, titles


def match(st, me, mid, slot, s):
    """The match page. slot = whose game was clicked; without it the user's own place, if they played."""
    m, state = st.detail(mid)
    if not m:                                        # no source has it yet: what the match histories already here say about it
        got = st.known_rows(mid) if state != "loading" else []
        if got:
            r = got[0][1]; m = {**{k: r.get(k) for k in ("radiant_win", "start_time", "duration", "game_mode", "lobby_type")}, "players": []}
            for pid, r in got:
                p = st.player(pid); m["players"].append({**r, "account_id": pid, "personaname": (p.get("profile") or {}).get("personaname"), "rank_tier": p.get("rank_tier")})
    out = {"id": mid, "state": state, "teams": []}
    if not m:
        return out
    pl = m["players"]
    if slot is None:
        slot = next((p["player_slot"] for p in pl if p.get("account_id") == me), None)
    mine = slot is None or slot < 128
    for radiant in (mine, not mine):
        t = [p for p in pl if (p["player_slot"] < 128) == radiant][:5]
        pos = assign(t, m["duration"])[0] if len(t) == 5 else [p.get("pos") or 0 for p in t]
        ids = [p.get("party_id") for p in t]; groups = [g for g in dict.fromkeys(ids) if g is not None and ids.count(g) > 1]
        first = {g: min(n for n, q in zip(pos, t) if q.get("party_id") == g) for g in groups} if s["party"] else {}      # by role, but a party stays together, as in the list on the left
        rows = [{"pid": p.get("account_id"), "name": p.get("personaname") or tr(s, "Аноним"), "rank": p.get("rank_tier"), "hero": p["hero_id"], "pos": n, "me": p["player_slot"] == slot,
                 "kda": f"{p['kills']}/{p['deaths']}/{p['assists']}", "nw": p.get("net_worth"), "gpm": p.get("gold_per_min"), "xpm": p.get("xp_per_min"), "level": p.get("level"),
                 "items": sorted((p.get(f"item_{i}") or 0 for i in range(6)), key=lambda i: not i) if "item_0" in p else None, "neutral": p.get("item_neutral") or 0,
                 "party": groups.index(p["party_id"]) if p.get("party_id") in groups else None} for n, p in sorted(zip(pos, t), key=lambda x: (first.get(x[1].get("party_id"), x[0]), x[0]))]
        kills = m.get("radiant_score" if radiant else "dire_score")
        out["teams"].append({"name": tr(s, "Силы Света" if radiant else "Силы Тьмы"), "won": radiant == bool(m["radiant_win"]), "kills": sum(p["kills"] for p in t) if kills is None and len(pl) == 10 else kills,
                             "nw": sum(p.get("net_worth") or 0 for p in t), "players": rows})
    return {**out, "mine": slot is not None, "duration": m["duration"], "start": m["start_time"], "mode": mode(m.get("game_mode"), m.get("lobby_type"), s)}


def build(st, me, sel="me", days=30, want=None, is_settings=False, s=DEFAULT, game=None, back=False, live=None):
    who, titles = people(st, me, want, s, live)
    rows = {}
    for key, p in who.items():
        p["rows"] = st.matches(p["pid"]) if p["pid"] else []
        if not isinstance(p["rows"], list):
            p["rows"] = [] if p["rows"] else None
        d = summary(p["rows"] or [], days)
        rows[key] = {"name": p["name"], "rank": p["rank"], "hero": p.get("hero"), "pos": p.get("pos"), "party": p.get("party"), "sure": p.get("sure", True),
                     "wr": d["wr"], "games": d["games"], "hidden": "" if p["rows"] else tr(s, "загрузка" if p["rows"] is None else "скрыт")}
    miss = sel == "x" and want is None               # the search field held neither a player nor a match
    sel = sel if sel in who else "me"
    p = who[sel]
    ws = [(d, summary(p["rows"] or [], d)) for d in WINDOWS]
    shared = ""
    if p["rows"] is None:
        shared = tr(s, "Обычно это занимает до 30 секунд")
    elif not p["rows"]:
        sh = [x for x in (p["pid"] and st.shared(me, p["pid"]) or []) if x.get("radiant_win") is not None]
        w = sum(map(won, sh))
        shared = tr(s, "Игрок закрыл историю матчей или не играл 180 дней") if not sh else \
            f"You have {games(len(sh), s)} in common and won {w}" if s["lang"] else f"Общих с тобой: {games(len(sh), s)}, твоих побед {w}"
    card = {"name": p["name"], "rank": p["rank"], "note": p.get("note", ""), "windows": ws, "roles": shares(dict(ws)[days]["rows"]),
            "hidden": "" if p["rows"] else tr(s, "Загружаю…" if p["rows"] is None else "Данных нет"), "shared": shared}
    if miss:
        card.update(name=tr(s, "Поиск"), rank=None, note="", hidden=tr(s, "Ничего не нашёл"), shared=tr(s, "Подойдёт ID игрока, номер матча или ссылка"))
    return {"rows": rows, "titles": titles, "sel": "" if miss else sel, "days": days, "card": card, "settings": is_settings, "back": back, "pids": {k: p["pid"] for k, p in who.items()}, "slots": {f"w{p['slot']}": k for k, p in who.items() if p.get("slot") is not None},
            "match": now(st, me, live, days, s) if game == "live" and live else match(st, me, *game, s) if game and game != "live" else None}


def who(st, pid, hero, days, s):
    """The card of a player under their place on the pick screen: the chosen period; the hero, once picked, and the favourite heroes over all 180 days."""
    rows = st.matches(pid) if pid else []; full = summary(rows if isinstance(rows, list) else [], WINDOWS[-1]); d = summary(full["rows"], days)
    return {"rank": st.player(pid).get("rank_tier") if pid else None, "state": "loading" if rows is None else "" if full["games"] else "hidden", "wr": d["wr"], "games": d["games"], "hero": hero,
            "on": next(((n, wr) for h, n, wr, _ in full["heroes"] if h == hero), (0, None)), "top": [h for h, *_ in full["heroes"][:3]]}


def best_role(m):
    p = solo(m)
    return p.index(max(p))


def pool(st, me, pos, limit=12):
    """My own heroes on one position over 180 days: [(hero, games, winrate, bonus in points)], best evidence first.
    bonus = how much better than my average I play the hero, shrunk by the number of games, for the draft helper."""
    rows = [m for m in st.matches(me) or [] if real(m)]
    if not rows:
        return []
    avg = 100 * sum(map(won, rows)) / len(rows)
    by = {}
    for m in rows:
        p = solo(m)
        if p.index(max(p)) + 1 == pos:
            by.setdefault(m["hero_id"], []).append(won(m))
    out = [(h, len(w), round(100 * sum(w) / len(w)), max(-3, min(3, (100 * sum(w) / len(w) - avg) * len(w) / (len(w) + 25) * .4))) for h, w in by.items() if len(w) > 1]
    return sorted(out, key=lambda x: (-x[1], x[0]))[:limit]

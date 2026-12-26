"""rank.build: a pair that wins as often as the two heroes' own strength predicts gets 0, a real counter gets a plus. Run: python3 test/test_rank.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rank
H = [1, 2, 3, 4]
even = lambda h: {e: [100000, 50000] for e in H if e != h}
got = {(h, k): even(h) for h in H for k in ("vs", "with")}
got[1, "vs"][2] = [100000, 55000]; got[2, "vs"][1] = [100000, 45000]
r = rank.build(got, {1: {1: [10000, 5500], 2: [10000, 4500]}}, H)
# 55% in one of three pairs lifts the hero itself to 51.7%, so 53.3% was expected and 1.7% is the counter
assert r["v"]["1"][2] == 17 and r["v"]["2"][1] == -17, (r["v"]["1"][2], r["v"]["2"][1])
assert abs(r["v"]["3"][4]) <= 1 and abs(r["s"]["1"][2]) <= 1
assert r["pos"]["1"]["1"][0] > 540 and r["pos"]["1"]["2"][0] < 460
print("rank ok")

# role guess: my-rank table gives a proper spread, a hero without enough games falls back to the shared model
import gen_draft as G
t = {"pos": {str(p): {"1": [50, [900, 50, 40, 5, 5][p - 1]], "2": [50, 1]} for p in range(1, 6)}}
x = G.role_prior(1, t); assert abs(sum(x) - 1) < 1e-6 and x[0] > .85 and min(x) > 0
assert G.role_prior(2, t) == G.prior(2); print("role prior ok")

# the end of a match is told to Gem once, with the number the game gives; watching somebody else's match is not mine
import draft as D
told = []; D.tell_gem = told.append
j = lambda state, mid="77", team="radiant": {"map": {"game_state": "DOTA_GAMERULES_STATE_" + state, "matchid": mid}, "player": {"team_name": team}}
r = [D.match_end(j(*a)) for a in (("GAME_IN_PROGRESS",), ("POST_GAME",), ("POST_GAME",), ("GAME_IN_PROGRESS", "78"), ("POST_GAME", "78", "spectator"), ("POST_GAME", "0"))]
import time; time.sleep(.1); assert r == [False, True, False, False, False, True] and told == [77, 0], (r, told); print("match end ok")

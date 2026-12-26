"""Checks the files that skins.py makes against what Valve's own files always satisfy. Nothing is written, Dota is not needed.
python3 test/lint_looks.py [package.vpk ...]     the installed packages when none is named; only contents that are not Valve's are read
python3 test/lint_looks.py --valve 1000          the same rules on that many of Valve's own files: a rule that these break is not a rule"""
import collections, functools, json, multiprocessing, os, random, re, struct, sys, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.environ.get("LOOKS_CODE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # LOOKS_CODE: a folder with another skins.py, gems.py, refit.py
import gems, refit, skins

KINDS = ("vmdl_c", "vpcf_c", "vmat_c", "vsndevts_c", "vtex_c", "vsnap_c"); low = lambda n: str(n).lower()
FXLIST = re.compile(r'name = resource:"([^"]+)"\s*config = "([^"]*)"')


def twice(l): return [n for n, k in collections.Counter(map(low, l)).items() if k > 1]


def frame(b):
    """The container: blocks inside the file, in their order, none over another; the list of files it asks for."""
    size, head, _, off, n = struct.unpack_from("<IHHII", b); end = 16 + 12 * n
    if head != 12 or size > len(b): yield "size", f"{size} of {len(b)}, head {head}"
    for _, k, s, z in refit.blocks(b):
        if z and s < end or s + z > size: yield "block outside or over another", f"{k} {s}+{z}, {end}, {size}"
        if z and s % (4 if k in ("RERL", "NTRO", "REDI") else 8 if k in ("DATA", "RED2") else 16) and b[s + 1:s + 4] == b"3VK": yield "block not aligned", f"{k} {s}"
        end = max(end, s + z)
    try: l = gems.needs(b)
    except (ValueError, IndexError, struct.error) as e: yield "list of files unreadable", repr(e); return
    for h, n in l:
        if h != gems.number(n): yield "wrong number of a name", n
    for n in twice(n for _, n in l): yield "asked for twice", n


def named(trees, b, but=()):
    """Names marked as files must be in the list of files, or Dota does not load them."""
    have = {low(n) for _, n in gems.needs(b)}; out = {}
    for t in trees:
        wait = [t]
        while wait:
            o = wait.pop()
            for v in o.values() if type(o) is dict else o:
                if type(v) in (dict, list): wait.append(v)
                elif getattr(v, "flag", 0) == 1 and v and low(v) not in have: out[str(v)] = 1
    return [("file named inside, not in the list", n) for n in out]


def model(b):
    l = [(k, b[s:s + z]) for _, k, s, z in refit.blocks(b)]; at = {k: i for i, (k, _) in reversed([*enumerate(l)])}; tree = lambda k: gems.Tree(l[at[k]][1]).tree if k in at and l[at[k]][1][1:4] == b"3VK" else {}
    t = tree("DATA"); sk = t["m_modelSkeleton"]; bones = [low(n) for n in sk["m_boneName"]]; n = len(bones); known = set(bones); masks = t["m_refLODGroupMasks"]; table, starts = t["m_remappingTable"], t["m_remappingTableStarts"]
    for x in twice(bones): yield "bone twice", x
    for k, v in sk.items():
        if isinstance(v, list) and len(v) != n: yield "lists of bones of different length", f"{k} {len(v)} of {n}"
    if any(not -1 <= p < i for i, p in enumerate(sk["m_nParent"])): yield "bone before its parent", str([bones[i] for i, p in enumerate(sk["m_nParent"]) if not -1 <= p < i][:4])
    if len(starts) != len(masks) or starts != sorted(starts) or starts and starts[-1] > len(table): yield "table of bones", f"{len(starts)} starts, {len(masks)} meshes, {len(table)} long"
    for k in ("m_refMeshGroupMasks", "m_refMeshes"):
        if t[k] and len(t[k]) != len(masks): yield "lists of meshes of different length", f"{k} {len(t[k])} of {len(masks)}"
    groups = t["m_materialGroups"]; every = {low(m) for g in groups for m in g["m_materials"]}
    if len({len(g["m_materials"]) for g in groups}) > 1: yield "paints of different length", str([len(g["m_materials"]) for g in groups])
    for x in twice(g["m_name"] for g in groups): yield "paint twice", x
    for x in twice(t["m_meshGroups"]): yield "part twice", x
    if len(t["m_meshGroups"]) > 64: yield "more than 64 parts", str(len(t["m_meshGroups"]))
    flat = [t]; spots = set()
    meshes = tree("CTRL").get("embedded_meshes") or (); ends = [*starts, len(table)]; ids = [m.get("mesh_index", m.get("m_nMeshIndex")) for m in meshes]
    if twice(ids) or any(not 0 <= i < len(masks) for i in ids): yield "numbers of meshes", f"{ids} of {len(masks)}"
    if meshes and not any(t["m_refMeshes"]) and len(ids) != len(masks): yield "a mesh without its data", f"{ids} of {len(masks)}"
    blocks_of = lambda o, path="": [x for k, v in o.items() for x in ([(k, v)] if low(k).endswith(("block", "blockindex")) and isinstance(v, int) else blocks_of(v) if isinstance(v, dict) else [y for w in v if isinstance(w, dict) for y in blocks_of(w)] if isinstance(v, list) else [])]
    want = {"m_ndatablock": "MDAT", "data_block": "MDAT", "m_nmorphblock": "MRPH", "morph_block": "MRPH", "vbib_block": "VBIB", "group_data_block": "AGRP", "anim_data_block": "ANIM", "seqgroup_data_block": "ASEQ", "phys_data_block": "PHYS"}
    for k, v in blocks_of(tree("CTRL")):
        if v >= len(l) or v >= 0 and l[v][0] != want.get(low(k), l[v][0]) and (low(k), l[v][0]) != ("vbib_block", "MBUF"): yield "number of a block", f"{k} {v}: {l[v][0] if v < len(l) else len(l)}"
    for m, i in zip(meshes, ids):
        d = gems.Tree(l[m.get("data_block", m.get("m_nDataBlock"))][1]).tree; flat.append(d); own = [low(x["m_boneName"]) for x in (d.get("m_skeleton") or {}).get("m_bones") or ()]; sets = d.get("m_hitboxsets") or (); sets = [(v["key"], v["value"]) if "value" in v else (v["m_name"], v) for v in sets]
        hit = [low(x["m_sBoneName"]) for _, v in sets for x in v["m_HitBoxes"]]; put = table[ends[i]:ends[i + 1]] if 0 <= i < len(masks) else []
        k = m.get("morph_block", m.get("m_nMorphBlock", -1)); face = 0
        if isinstance(k, int) and 0 <= k < len(l) and l[k][1][1:4] == b"3VK": flat.append(gems.Tree(l[k][1]).tree); face = len(flat[-1].get("m_FlexControllers") or ())
        if own and len(put) != len(own) + face + len(hit): yield "table of bones of a mesh", f"mesh {i}: {len(put)}, but {len(own)} bones, {face} shapes and {len(hit)} hit boxes"
        elif own and [bones[j] if j >= 0 else None for j in put[:len(own)]] != own: yield "table of bones of a mesh names others", f"mesh {i}: " + ", ".join(f"{x}/{bones[j] if j >= 0 else None}" for j, x in zip(put, own) if j < 0 or bones[j] != x)[:200]
        elif own and any(j < 0 and x in known or j >= 0 and bones[j] != x for j, x in zip(put[len(own) + face:], hit)): yield "a hit box on another bone", f"mesh {i}"
        for x in twice(own): yield "bone twice in a mesh", x
        for x in twice(k for k, _ in sets): yield "list of hit boxes twice", x
        for k, v in sets:
            if v.get("m_nNameHash") not in (None, gems.token(str(v["m_name"]))): yield "wrong number of a list of hit boxes", str(k)
            if any(x["m_sBoneName"] and x["m_nBoneNameHash"] != gems.token(str(x["m_sBoneName"])) for x in v["m_HitBoxes"]): yield "wrong number of a bone in hit boxes", str(k)
        a = d.get("m_attachments") or (); a = [(x["key"], x["value"]) if "value" in x else (x["m_name"], x) for x in a]; spots |= {low(k) for k, _ in a}
        for x in twice(k for k, _ in a): yield "point twice", x
        for k, v in a:
            c = v["m_nInfluences"]
            if not 0 <= c <= 3 or any(low(x) not in known and x != "root" and not r for x, r in [*zip(v["m_influenceNames"], v["m_bInfluenceRootTransform"])][:c]): yield "point on a bone that is not there", f"{k}: {[str(x) for x in v['m_influenceNames'][:c]]}"
        vs, ns = [[x["m_nElementCount"] for x in m.get(k, ())] for k in ("m_vertexBuffers", "m_indexBuffers")]
        if "vbib_block" in m: vb = l[m["vbib_block"]][1]; q = struct.unpack_from("<4I", vb); vs, ns = [struct.unpack_from("<I", vb, o + 24 * j)[0] for j in range(q[1]) for o in [q[0]]], [struct.unpack_from("<I", vb, 8 + q[2] + 24 * j)[0] for j in range(q[3])]
        for x in m.get("m_vertexBuffers", ()) or ():
            if not x["m_bMeshoptCompressed"] and not x["m_bCompressedZSTD"] and len(l[x["m_nBlockIndex"]][1]) != x["m_nElementCount"] * x["m_nElementSizeInBytes"]: yield "size of a list of points", f"mesh {i}"
        for o in d["m_sceneObjects"]:
            for c in o["m_drawCalls"]:
                if groups and low(c["m_material"]) not in every: yield "material that the paints do not list", str(c["m_material"])
                h = (c.get("m_indexBuffer") or {}).get("m_hBuffer", 0)
                if not h < len(ns) or c["m_nStartIndex"] + c["m_nIndexCount"] > ns[h]: yield "triangles outside the list", f"mesh {i}: {c['m_nStartIndex']}+{c['m_nIndexCount']} of {ns}"
                if any(not x.get("m_hBuffer", 0) < len(vs) for x in c.get("m_vertexBuffers") or ()): yield "points outside the lists", f"mesh {i}"
    clips = set(); anim = tree("ANIM")
    if anim:
        clips = {low(q["m_name"]).lstrip("@") for q in anim["m_animArray"]}; segs = anim["m_segmentArray"]; key = tree("AGRP").get("m_decodeKey") or {}; chans = key.get("m_dataChannelArray") or (); held = len(key.get("m_boneArray") or ()); most = key.get("m_nChannelElements", 0)
        for x in twice(q["m_name"] for q in anim["m_animArray"]): yield "animation twice", x
        for x in twice(x["m_name"] for x in key.get("m_boneArray") or ()): yield "bone of the animations twice", x
        if any(not -1 <= x["m_parent"] < i for i, x in enumerate(key.get("m_boneArray") or ())): yield "bone of the animations before its parent", ""
        for c in chans:
            if not len(c["m_szElementNameArray"]) == len(c["m_nElementIndexArray"]) == len(c["m_nElementMaskArray"]) or any(not 0 <= i < most for i in c["m_nElementIndexArray"]): yield "channel", f"{c['m_szChannelClass']} {c['m_szVariableName']}: {len(c['m_szElementNameArray'])}, {max(c['m_nElementIndexArray'], default=0)} of {most}"
            if str(c["m_szChannelClass"]) == "BoneChannel" and (lost := {low(x) for x in c["m_szElementNameArray"]} - {low(x["m_name"]) for x in key["m_boneArray"]}): yield "channel of a bone that is not there", str(sorted(lost)[:4])
        for q in anim["m_animArray"]:
            p = q["m_pData"]; f = p["m_frameblockArray"]
            if any(not 0 <= i < len(segs) for x in f for i in x["m_segmentIndexArray"]): yield "animation without its data", str(q["m_name"])
            if f and p["m_nFrames"] and (f[-1]["m_nEndFrame"] != p["m_nFrames"] - 1 or f[0]["m_nStartFrame"]): yield "frames of an animation", f"{q['m_name']}: {f[0]['m_nStartFrame']}..{f[-1]['m_nEndFrame']} of {p['m_nFrames']}"
            if held and any(len(q.get(a) or ()) not in (0, held) for a in ("m_vecBoneWorldMin", "m_vecBoneWorldMax")): yield "sizes of an animation", f"{q['m_name']}: {len(q['m_vecBoneWorldMin'])} of {held}"
        if any(not 0 <= s["m_nLocalChannel"] < len(chans) for s in segs): yield "data of an animation without its channel", ""
        if any(not 0 <= s["m_nUniqueFrameIndex"] <= anim["m_nMaxUniqueFrameIndex"] for s in segs): yield "numbers of frames", ""
        if segs:
            sizes, rest = gems.moves(b)[1]; raw = refit.zstd(rest); sizes = struct.unpack(f"<{len(sizes) // 4}I", sizes); p = 0; per = {}
            if len(sizes) != len(segs) or sum(sizes) != len(raw): yield "raw bytes of the animations", f"{len(sizes)} pieces for {len(segs)}, {sum(sizes)} of {len(raw)}"
            for s, z in zip(segs, sizes):
                if z >= 8:
                    how, _, c, _ = struct.unpack_from("<4H", raw, p); j = s["m_nLocalChannel"]; ids = per.setdefault(j, set(chans[j]["m_nElementIndexArray"]) if j < len(chans) else set())
                    if how >= len(anim["m_decoderArray"]) or 8 + 2 * c > z or not ids.issuperset(struct.unpack_from(f"<{c}H", raw, p + 8)): yield "data of an animation for other bones", f"way {how} of {len(anim['m_decoderArray'])}, {c} bones"; break
                p += z
    seq = tree("ASEQ")
    if seq:
        table_ = [low(x) for x in seq["m_localSequenceNameArray"]]; weights, poses = len(seq["m_localBoneMaskArray"]), len(seq["m_localPoseParamArray"]); lists = [seq.get(k) or () for k in ("m_localS1SeqDescArray", "m_localMultiSeqDescArray", "m_localSynthAnimDescArray", "m_localCmdSeqDescArray")]; own = {low(q["m_sName"]) for a in lists for q in a} - {""}
        for x in twice(table_): yield "name of an animation twice", x
        for x in twice(q["m_sName"] for q in lists[0]): yield "sequence twice", x
        for x in twice(x["m_sName"] for x in seq["m_localPoseParamArray"]): yield "pose parameter twice", x
        for x in twice(x["m_sName"] for x in seq["m_localBoneMaskArray"]): yield "weight list twice", x
        if lost := own - set(table_): yield "sequence that the table does not name", str(sorted(lost)[:4])
        for x in twice(seq["m_localBoneNameArray"]): yield "bone of the weight lists twice", x
        if any(not 0 <= i < len(seq["m_localBoneNameArray"]) for m in seq["m_localBoneMaskArray"] for i in m["m_nLocalBoneArray"]) or any(len(m["m_nLocalBoneArray"]) != len(m["m_flBoneWeightArray"]) for m in seq["m_localBoneMaskArray"]): yield "weight list", ""
        if clips and not (t.get("m_refAnimIncludeModels") or ()) and (lost := {x for x in table_ if x.lstrip("@") not in clips and "lookframe" not in x} - own - {""}): yield "name without an animation", str(sorted(lost)[:4])
        for o in gems.nodes(lists):
            for k, v in o.items():
                top = {"m_localReferenceArray": len(table_), "m_nLocalReference": len(table_), "m_nLocalPose": poses, "m_nLocalCyclePoseParameter": poses, "m_nLocalPoseParameter": poses, "m_nLocalWeightlist": weights, "m_nLocalBonemask": weights}.get(k)
                if top is not None and any(not -1 <= i < max(top, 1) for i in (v if isinstance(v, list) else [v])): yield "number in a sequence", f"{k} {v} of {top}"
    phys = tree("PHYS")
    if phys:
        p, c = phys.get("m_boneNames") or (), len(phys["m_parts"])
        if n and (lost := [str(x) for x in p if low(x) not in known]): yield "body of a bone that is not there", str(lost[:4])
        if p and not len(p) == c == len(phys["m_bindPose"] or p): yield "bodies", f"{len(p)} names, {c} parts"
        if any(gems.token(str(x)) != h for x, h in zip(p, phys["m_bonesHash"])): yield "wrong number of a body", ""
    text = str(t["m_modelInfo"].get("m_keyValueText") or "")
    if text and text.count("{") != text.count("}"): yield "text of the model", "brackets"
    have = {low(x) for _, x in gems.needs(b)}; fx = FXLIST.findall(text.partition("particle_cfg_list")[2])
    for x in twice(x for x, _ in fx): yield "effect carried twice", x
    yield from (("effect carried, not in the list", x) for x, _ in fx if low(x) not in have)
    yield from named(flat, b)
    yield "", {"bones": known, "spots": spots, "carry": fx, "borrow": [str(x) for x in (t.get("m_refAnimIncludeModels") or ())]}


def effect(b):
    t = gems.Tree(gems.data(b)).tree; l = t.get("m_controlPointConfigurations") or ()
    for x in twice(c.get("m_name", "") for c in l): yield "configuration twice", x
    yield from named([t], b)
    yield "", {"configs": {str(c.get("m_name")): [(low(d.get("m_attachmentName") or ""), str(d.get("m_entityName") or "self"), d.get("m_iControlPoint", 0)) for d in c.get("m_drivers") or ()] for c in l}, "kids": [str(c["m_ChildRef"]) for c in t.get("m_Children") or () if c.get("m_ChildRef")], "class": str(t.get("_class")), "types": kinds(t)}


def kinds(t):
    """{(class, key): the kinds of its values}: a number where Valve writes a list or a text is read as nothing or as rubbish."""
    what = lambda v: "bool" if v is True or v is False else "int" if type(v) is int else "float" if type(v) is float else "text" if isinstance(v, str) else "none" if v is None else "{}" if isinstance(v, dict) else f"[{len(v)} {'text' if v and isinstance(v[0], str) else '{}' if v and isinstance(v[0], dict) else 'num'}]" if isinstance(v, list) and len(v) < 5 else "[..]"
    return {(str(o.get("_class") or ""), k, what(v)) for o in gems.nodes(t) for k, v in o.items()}


def material(b):
    d = gems.data(b)
    if d[1:4] == b"3VK": yield from named([gems.full(d)], b)


def events(b):
    t = gems.Tree(gems.data(b)).tree; yield from named([t], b)


def picture(b):
    s, z = next((s, z) for _, k, s, z in refit.blocks(b) if k == "DATA"); w, h, deep = struct.unpack_from("<3H", b, s + 20); form, mips = b[s + 26], b[s + 27]; size = {1: 8, 2: 16}.get(form); rest = len(b) - struct.unpack_from("<I", b)[0]
    if size and rest > 0 and deep == 1 and (want := sum((max(w >> i, 1) + 3) // 4 * ((max(h >> i, 1) + 3) // 4) * size for i in range(mips))) < rest and rest % want: yield "size of a picture", f"{w}x{h} form {form}, {mips} sizes: {rest}, {want} expected"


WAYS = {"vmdl_c": model, "vpcf_c": effect, "vmat_c": material, "vsndevts_c": events, "vtex_c": picture}


def look(job):
    """[(rule, what)] and the facts about one file for the rules between files."""
    pak, p = job; bad, facts = [], {}
    try:
        b = PAKS[pak].read(p)
        if len(b) < 32 or b"VKV\x03" in b[:600]: return p, bad, None      # Dota has a few empty files; the empty effect of Minify is in the oldest way of writing
        bad += frame(b); facts["asks"] = [n for _, n in gems.needs(b)]
        for r, w in WAYS.get(p.rpartition(".")[2], lambda b: ())(b):
            if r: bad.append((r, w))
            else: facts.update(w)
    except Exception as e: import traceback; bad.append(("unreadable", f"{e!r} {traceback.extract_tb(e.__traceback__)[-1].lineno}"))
    return p, list(dict.fromkeys(bad)), facts


def between(done, exists, facts_of, was=lambda p: ()):
    """The rules between files. exists(name): is it in the package or in the game? facts_of(name): of a file from either. was(path): what Valve's file of that name asks for: some are missing in the game itself."""
    for p, f in done.items():
        if not f: continue
        for n in f.get("asks", ()):
            if not exists(n + "_c") and ("/gem/" in n or p[:p.rfind("/")].find("/gem") < 0 and n not in was(p)): yield "asks for a file that is not there", p, n
        if "kids" in f:
            seen, wait = set(), [(p[:-2], (p[:-2],))]
            while wait:
                x, way = wait.pop(); k = facts_of(x + "_c")
                for c in (k or {}).get("kids", ()):
                    if low(c) in map(low, way): yield "effect inside itself", p, " > ".join((*way, c))
                    elif c not in seen: seen.add(c); wait.append((c, (*way, c)))
        if any(f"/{h[14:]}/" in p for h in skins.COPIES) and (new := [x for x, _ in f.get("carry", ()) if x not in was(p)]): yield "effect on a hero with hidden copies", p, new[0]
        for x, c in f.get("carry", ()):
            e = facts_of(x + "_c")
            if not e or "configs" not in e: continue
            if c not in e["configs"] and e["configs"]: yield "effect carried with settings that it does not have", p, f"{x} {c}"
            for spot, who, n in e["configs"].get(c, ()):
                if spot and who == "self" and spot not in f["spots"] and spot not in f["bones"]: yield "effect on a point that the model does not have", p, f"{x} {n}: {spot}"
        for n in f.get("borrow", ()):
            if low(n) == low(p[:-2]): yield "borrows from itself", p, n


def learned(results):
    """{(class, key): how often each kind of value} in Valve's own effects."""
    known = collections.defaultdict(collections.Counter)
    for _, _, f in results:
        for c, k, w in (f or {}).get("types", ()): known[c, k][w] += 1
    return known


def strange(k, w): return "{}" not in (w, *k) and sum(k.values()) > 20 and w not in k and (w[0] != "[" or not any(x[0] == "[" or x == "none" for x in k))


def verdict(pak, own, known):
    """[(rule, file, what)] of the files own = {path: what look() says} of one package."""
    game, index = PAKS[""], PAKS[pak].index
    @functools.lru_cache(None)
    def facts_of(n): return own[n][2] if n in own else look((pak, n))[2] if n in index else look(("", n))[2] if n in game else None
    for p, (_, bad, f) in own.items():
        odd = [t for t in (f or {}).get("types", ()) if strange(known[t[0], t[1]], t[2])]; _, sick, was_ = look(("", p)) if (bad or odd) and p in game else (0, (), None)      # what Valve's own file of that name has too is not ours
        yield from ((r, p, w) for r, w in bad if (r, w) not in sick)
        yield from (("another kind of value", p, f"{c}.{k}: {w}, Valve {dict(known[c, k].most_common(3))}") for c, k, w in odd if (c, k, w) not in (was_ or {}).get("types", ()))
    yield from between({p: v[2] for p, v in own.items()}, lambda n: n in index or n in game, facts_of, lambda p: [n for _, n in gems.needs(game.read(p))] if p in game else ())


def main():
    global PAKS
    a = sys.argv[1:]; began = time.time(); game = skins.Pak(skins.GAME + "/dota/pak01_dir.vpk"); PAKS = {"": game}; most = int(a[a.index("--valve") + 1]) if "--valve" in a else 0; rnd = random.Random(int(os.environ.get("SEED", 1)))
    pool = lambda jobs: ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("fork")).map(look, jobs, chunksize=8)
    learn = rnd.sample([p for p in game.index if p.endswith(".vpcf_c")], 1500)
    if most:
        of = {k: [p for p in game.index if p.endswith("." + k) and p.startswith(("models/", "particles/", "materials/", "soundevents/"))] for k in KINDS}; share = {"vmdl_c": .5, "vpcf_c": .35, "vmat_c": .08, "vtex_c": .06, "vsndevts_c": .01, "vsnap_c": 0}
        sets = [("", [p for k, w in share.items() for p in rnd.sample(of[k], min(len(of[k]), int(most * w)))])]
    else:
        paks = [x for x in a if not x.startswith("--")] or [skins.GAME + "/dota_dutch/pak65_dir.vpk", skins.GAME + "/dota_dutch/maps/dota.vpk"]; valve = {(e[4], e[2] + len(e[3])) for e in game.index.values()}; PAKS.update((x, skins.Pak(x)) for x in paks)
        sets = [(x, [p for p, e in PAKS[x].index.items() if p.rpartition(".")[2] in KINDS and (e[4], e[2] + len(e[3])) not in valve]) for x in paks]
    body = lambda pak, p: PAKS[pak].index[p][4]; found = collections.defaultdict(list); jobs = {}
    for pak, l in sets:
        for p in l: jobs.setdefault((p.rpartition(".")[2], body(pak, p)), []).append((pak, p))
    result = dict(zip(jobs, pool([v[0] for v in jobs.values()]))); known = learned(pool([("", p) for p in learn]))
    for pak, l in sets:
        for r, p, w in verdict(pak, {p: result[p.rpartition(".")[2], body(pak, p)] for p in l}, known): found[r].append((p, w))
    print(f"{sum(len(l) for _, l in sets)} files, {len(jobs)} different, {time.time() - began:.0f} s")
    for r, l in sorted(found.items(), key=lambda x: -len(x[1])):
        print(f"{len(l):6} {r}"); [print(f"         {p}: {w}"[:330]) for p, w in l[:: max(1, len(l) // 4)][:5]]
    if os.environ.get("LINT_OUT"): json.dump(found, open(os.environ["LINT_OUT"], "w"), indent=0, default=list)
    return bool(found)


if __name__ == "__main__": sys.exit(main())

#!/usr/bin/env python3
"""Stale-phrase blocklist + repetition + formality check for the Nicol scripts (owner t881u).

Usage: python3 phrase_check.py [episode.json ...]      (default: /workspace/nicol_arcs/arc*/nc*.json)
Exit code 1 = problems found. Rules come from stale_phrases.json next to this file."""
import json, re, sys, glob, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
# Engine copy (bayu-projek): rules live in drama_auto/stale_phrases.json (same file for every series).
_RULES = os.path.join(HERE, "drama_auto", "stale_phrases.json")
if not os.path.exists(_RULES):
    _RULES = os.path.join(HERE, "stale_phrases.json")
CFG = json.load(open(_RULES, encoding="utf-8"))
BANK = os.environ.get("DRAMA_OLD_BANK_INDEX", "/workspace/loki-v1/assets/voice_bank_index.json")
NEVER_CAST = ("niko",)   # duplicate of Nicol (Aoede, made by mistake) - never cast in any series


def norm(t):
    return re.sub(r"\s+", " ", t.lower()).strip()


def lines_of(ep):
    for si, sc in enumerate(ep.get("scenes") or []):
        for li, l in enumerate(sc.get("lines") or []):
            yield si, li, l


def check(paths, bank_texts=None):
    probs = []
    eps = [(p, json.load(open(p, encoding="utf-8"))) for p in paths]
    group_hits = defaultdict(list)      # group -> [(ep, arc, who, text)]
    seen_exact = defaultdict(list)
    bank_count = defaultdict(int)
    for p, ep in eps:
        eid = ep.get("id") or os.path.basename(p)
        arc = (ep.get("arc") or {}).get("id", "?")
        for si, sc in enumerate(ep.get("scenes") or []):
            bad = [c for c in (sc.get("cast") or []) if c in NEVER_CAST]
            if bad:
                probs.append(f"(cast) {eid} s{si}: never cast {bad} (use 'nicol')")
        for si, li, l in lines_of(ep):
            t = norm(l.get("text", "")); who = l.get("who")
            if who in NEVER_CAST:
                probs.append(f"(cast) {eid} s{si} l{li}: line by never-cast '{who}' (use 'nicol')")
            for g in CFG["groups"]:
                if any(pat in t for pat in g["patterns"]):
                    group_hits[g["id"]].append((eid, arc, who, l["text"]))
            seen_exact[(who, t)].append(eid)
            if bank_texts and (who, l.get("text", "").strip()) in bank_texts:
                bank_count[(eid, arc)] += 1
            if who == "nicol":
                bad = [w for w in CFG["formal_words"]["nicol"] if re.search(r"\b" + w + r"\b", t)]
                if bad:
                    probs.append(f"(formal) {eid} s{si} l{li} nicol uses {bad}: {l['text'][:70]}")
    for g in CFG["groups"]:
        hits = group_hits.get(g["id"], [])
        if len(hits) > g["max_total"]:
            probs.append(f"(stale) '{g['label']}' used {len(hits)}x (max {g['max_total']}): " + "; ".join(f"{h[0]}" for h in hits))
        per_arc = defaultdict(int)
        for h in hits: per_arc[h[1]] += 1
        for a, n in per_arc.items():
            if n > g["max_per_arc"] and len(hits) <= g["max_total"]:
                probs.append(f"(stale) '{g['label']}' used {n}x in arc {a} (max {g['max_per_arc']}/arc)")
            elif n > g["max_per_arc"] and g["max_per_arc"] < g["max_total"]:
                probs.append(f"(stale) '{g['label']}' used {n}x in arc {a} (max {g['max_per_arc']}/arc)")
    mx = CFG["exact_repeat"]["max_same_line_per_series"]
    for (who, t), eps_ in seen_exact.items():
        if len(set(eps_)) > mx:
            probs.append(f"(repeat) {who}: '{t[:60]}' appears in {sorted(set(eps_))}")
    arc_bank = defaultdict(int)
    for (eid, arc), n in bank_count.items():
        arc_bank[arc] += n
        if eid not in CFG.get("exempt_episodes_from_bank_cap", []) and n > CFG["bank_reuse"]["max_lines_per_episode"]:
            probs.append(f"(bank) {eid}: {n} lines copied verbatim from old voice bank (max {CFG['bank_reuse']['max_lines_per_episode']}/episode)")
    for arc, n in arc_bank.items():
        exempt = sum(v for (eid, a), v in bank_count.items() if a == arc and eid in CFG.get("exempt_episodes_from_bank_cap", []))
        if n - exempt > CFG["bank_reuse"]["max_lines_per_arc"]:
            probs.append(f"(bank) arc {arc}: {n - exempt} old-bank lines outside exempt episodes (max {CFG['bank_reuse']['max_lines_per_arc']}/arc)")
    return probs, dict(bank_count)


def load_bank():
    try:
        d = json.load(open(BANK))["entries"]
        return {(x["character"], x["text"].strip()) for x in d if x.get("series") == "Komplek Diamond"}
    except Exception:
        return set()


def gate(candidate: dict, series_eps: list, bank_texts=None) -> list:
    """Writer/producer gate: problems that the CANDIDATE script adds on top of the series' existing scripts
    (old repeats already on air never block a new script). series_eps = list of episode dicts (any order)."""
    import tempfile
    cid = candidate.get("id") or "candidate"
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for i, e in enumerate([x for x in series_eps if (x.get("id") or "") != cid]):
            pth = os.path.join(d, f"old{i:03d}.json"); json.dump(e, open(pth, "w", encoding="utf-8")); paths.append(pth)
        base, _ = check(paths, bank_texts)
        cp = os.path.join(d, "cand.json"); json.dump(dict(candidate, id=cid), open(cp, "w", encoding="utf-8"))
        both, _ = check(paths + [cp], bank_texts)
    base_set = set(base)
    return [p for p in both if p not in base_set and (cid in p or "(stale)" in p)]


if __name__ == "__main__":
    paths = sys.argv[1:] or sorted(glob.glob("/workspace/nicol_arcs/arc*/nc*.json"))
    probs, bc = check(paths, load_bank())
    print("old-bank verbatim lines per episode:", {k[0]: v for k, v in bc.items()})
    for p in probs: print("  -", p)
    print("phrase_check:", "FAIL" if probs else "PASS", f"({len(probs)} problems)")
    sys.exit(1 if probs else 0)

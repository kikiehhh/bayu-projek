"""Fail-closed, read-only admission for encrypted reserve Shorts. Run on the repo default branch."""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

POLICY = {
    "kikiehhh/bayu-projek": (19, "drama_yt.yml", "bayu_review_encrypted.yml", (9*60+17, 9*60+50)),
    "kikiehhh/nicolas-projek": (4, "Nicol_yt.yml", "nicol_review_encrypted.yml", (1*60+17, 2*60+15)),
}
TARGET = 10
MANUAL = 5
WORKFLOW = "drama_short_refill.yml"
ACTIVE = {"queued", "in_progress", "requested", "waiting", "pending"}
HEX256 = re.compile(r"[a-f0-9]{64}")
EPOCH = re.compile(r"[a-f0-9]{20}")

def validate_hash(value):
    return isinstance(value, str) and HEX256.fullmatch(value) and int(value, 16) != 0

def accepted(row):
    return (isinstance(row, dict) and row.get("state") == "accepted" and
            validate_hash(row.get("short_sha256")) and
            validate_hash(row.get("verified_receipt_sha256")))

def select(start, index):
    lane = [f"ep{i:02d}" for i in range(start, start + TARGET)]
    if not all(accepted(index.get(slot)) for slot in lane[:MANUAL]):
        return None, "initial five Short receipts not accepted"
    for slot in lane[MANUAL:]:
        row = index.get(slot, {})
        if accepted(row):
            continue
        if (not isinstance(row, dict) or row.get("state") != "approved_source" or
                not validate_hash(row.get("source_sha256"))):
            return None, "first missing Short has no current approved source or is held/awaiting review"
        return (slot, row["source_sha256"]), ""
    return None, "target of ten accepted Shorts reached"

def api(repo, path, **params):
    cmd = ["gh", "api", "--method", "GET", f"repos/{repo}/{path}"]
    for key, value in params.items():
        cmd += ["-f", f"{key}={value}"]
    return json.loads(subprocess.check_output(cmd, text=True, timeout=20))

def normal_active(repo, run_id, workflows, query):
    for workflow in workflows:
        rows = query(repo, f"actions/workflows/{workflow}/runs", per_page=100)
        if any(str(run["id"]) != run_id and run["status"] in ACTIVE
               for run in rows["workflow_runs"]):
            return True
    return False

def lease_used(repo, opaque, query):
    name = "reserve-lease-" + opaque
    data = query(repo, "actions/artifacts", name=name, per_page=100)
    return data["total_count"] > 0

def load_state(root, repo):
    state = json.loads((root / "drama_auto" / "short_refill.json").read_text())
    fields = {"version", "series", "enabled", "receipts", "lease", "age_recipient"}
    if (not isinstance(state, dict) or set(state) != fields or state["version"] != 1 or
            state["series"] != repo or type(state["enabled"]) is not bool or
            not isinstance(state["receipts"], dict) or not isinstance(state["lease"], dict) or
            set(state["lease"]) not in (set(), {"date_wita", "epoch"}) or
            not isinstance(state["age_recipient"], str)):
        raise RuntimeError("Invalid checked-in reserve state.")
    return state

def admit(env, now, root=Path("."), query=api):
    repo = env.get("GITHUB_REPOSITORY", "").lower()
    if repo not in POLICY or env.get("GITHUB_REF") != "refs/heads/main":
        return None, "not the configured repository default branch"
    state = load_state(root, repo)
    if not state["enabled"]:
        return None, "reserve refill disabled"
    start, normal, manual, safe = POLICY[repo]
    wita = now.astimezone(dt.timezone(dt.timedelta(hours=8)))
    minute = wita.hour * 60 + wita.minute
    if not safe[0] <= minute <= safe[1]:
        return None, "outside the protected background window"
    choice, why = select(start, state["receipts"])
    if not choice:
        return None, why
    slot, expected = choice
    source = root / "drama_auto" / "episodes" / f"{slot}.json"
    if not source.is_file() or source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        return None, "first approved source is missing or changed"
    ledger = json.loads((root / "drama_auto" / "published.json").read_text())
    if any(row["episode_id"] in (slot, f"short_{slot}") for row in ledger["videos"]):
        return None, "first slot has a publication record; reconcile without generating a duplicate"
    lease = state["lease"]
    epoch = lease.get("epoch", "")
    if lease.get("date_wita") != wita.date().isoformat():
        return None, "no receiver lease dated for the current WITA window"
    if not isinstance(epoch, str) or not EPOCH.fullmatch(epoch):
        return None, "missing opaque per-attempt lease"
    if not re.fullmatch(r"age1[0-9a-z]{58}", state["age_recipient"]):
        return None, "missing configured series public encryption recipient"
    if not env.get("GH_TOKEN"):
        return None, "authenticated Actions read access required"
    current = env["GITHUB_RUN_ID"]
    if normal_active(repo, current, (normal, manual, WORKFLOW), query):
        return None, "normal production or manual review active"
    opaque = hashlib.sha256((repo + ":" + epoch).encode()).hexdigest()[:32]
    if lease_used(repo, opaque, query):
        return None, "lease already claimed; receiver must reconcile before another attempt"
    return (*choice, opaque), ""

def main():
    selection, why = admit(os.environ, dt.datetime.now(dt.timezone.utc))
    if not selection:
        print("Reserve refill held: " + why + ".")
        return
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"episode={selection[0]}\nsource_sha256={selection[1]}\nlease={selection[2]}\n")
    print("One encrypted Short reserve admitted.")

if __name__ == "__main__":
    main()


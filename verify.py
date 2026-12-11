"""Apply manual verification verdicts to the ranked lead list.

Directories get things wrong: a business has its own site but doesn't link it, it is a
chain, it closed, or the phone is wrong. Before calling, someone (a person or an AI agent
with a browser) checks each lead and writes a verdict in data/verification.json:

  {"Business name": {"verdict": "real" | "discard",
                     "reason": "own_site_ok" | "chain" | "closed" | "wrong_phone" | "",
                     "pitch": "what to offer, in one sentence"}}

Usage:
  python3 verify.py pending [N]   # next N unverified leads, best score first (default 15)
  python3 verify.py apply         # writes data/call_list.csv with verified leads only
"""
import csv, json, pathlib, sys

DATA = pathlib.Path(__file__).resolve().parent / "data"
LEADS, VERDICTS, CALLS = DATA / "leads.csv", DATA / "verification.json", DATA / "call_list.csv"


def load():
    leads = list(csv.DictReader(open(LEADS, encoding="utf-8")))
    verdicts = json.loads(VERDICTS.read_text(encoding="utf-8")) if VERDICTS.exists() else {}
    return leads, verdicts


def pending(n=15):
    leads, verdicts = load()
    todo = [l for l in leads if l["name"] not in verdicts and int(l["lead_score"]) > 0]
    for l in todo[:n]:
        print(f"{l['lead_score']:>3}  {l['name']}  ({l['category']}, {l['city']})  {l['website'] or 'no website'}")


def apply():
    leads, verdicts = load()
    calls = []
    for l in leads:
        v = verdicts.get(l["name"])
        if v and v.get("verdict") == "real":
            calls.append(dict(l, pitch=v.get("pitch", "")))
    cols = ["lead_score", "name", "category", "city", "phone", "pitch", "reasons"]
    with open(CALLS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(calls)
    discarded = sum(1 for v in verdicts.values() if v.get("verdict") == "discard")
    print(f"{len(calls)} to call, {discarded} discarded -> {CALLS}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "pending":
        pending(int(sys.argv[2]) if len(sys.argv) > 2 else 15)
    elif cmd == "apply":
        apply()
    else:
        sys.exit(__doc__)

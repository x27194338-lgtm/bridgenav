"""Check experiment outputs: failed cases (with their error), outcome counts and the consistency
flags of the certificates / outer bounds. Exit status 1 if any case failed or any consistency
check was violated.
Usage: python scripts/check_results.py results/margins results/closedloop results/stlouis
"""
import json
import sys
from collections import Counter
from pathlib import Path


def load(d):
    recs = {}
    for f in sorted(Path(d).glob("results*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                prev = recs.get(r["id"])
                if prev is None or r.get("ok") or not prev.get("ok"):
                    recs[r["id"]] = r
    return list(recs.values())


def main(dirs):
    bad = 0
    for d in dirs:
        if not Path(d).exists():
            print(f"{d}: missing")
            continue
        rows = load(d)
        fails = [r for r in rows if not r.get("ok")]
        status, viol_b, viol_e = Counter(), 0, 0
        for r in rows:
            if not r.get("ok"):
                continue
            res = r["result"]
            st = (res.get("joint") or {}).get("status") or (res.get("plan") or {}).get("status")
            if st:
                status[st] += 1
            viol_b += bool(res.get("bound_violation"))
            viol_e += bool(res.get("envelope_violation"))
        print(f"{d}: {len(rows)} cases, {len(fails)} failed; plan outcomes {dict(status)}; "
              f"bound violations {viol_b}; envelope violations {viol_e}")
        for r in fails[:5]:
            print(f"  FAILED {r['id']} {r['case'].get('method', '')}: {r.get('error')}")
            print("  " + (r.get("trace") or "").strip().splitlines()[-1] if r.get("trace") else "")
        bad += len(fails) + viol_b + viol_e
    print("CHECK PASSED" if bad == 0 else f"CHECK FAILED ({bad} problems; failed cases are retried on re-run)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

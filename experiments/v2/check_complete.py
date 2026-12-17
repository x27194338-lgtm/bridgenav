"""Completeness check of the v2 experiment results (run before the aggregation; exit status 1 if incomplete).

For every experiment, the cases expected from its configuration (bridgenav.runner.expand, with the same
--cover / --set options as the run) are compared with <root>/<experiment>/results.jsonl (and shard
files). A case is complete if its last record is ok and holds n_mc runs, or if the navigator could not
plan (status "no plan": the aggregation counts every run of the case as a failure). Cases that are
missing or whose last record is an exception are listed (with the error). Nothing is excluded silently.

Usage:
  python experiments/v2/check_complete.py --root results/v2                  # full runs (scripts/run_v2.sh)
  python experiments/v2/check_complete.py --root results/v2/smoke --smoke    # smoke runs (scripts/smoke_v2.sh)
"""
import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav.runner import expand, covering_subset  # noqa: E402
from bridgenav.experiment import case_id  # noqa: E402

CONFIG_DIR = ROOT / "experiments" / "configs" / "v2"
EXPERIMENTS = {          # results folder -> configuration
    "rcp_diag": "rcp_diag.yaml",
    "rcp_bench": "rcp_bench.yaml",
    "rcp_bench_extra": "rcp_bench_extra.yaml",
    "rcp_robust": "rcp_robust.yaml",
    "rcp_site": "rcp_site.yaml",
    "rcp_site_swap": "rcp_site_swap.yaml",
    "rcp_semireal": "rcp_semireal.yaml",
}
INFO_EXPERIMENTS = {     # additions after the V2 analysis (scripts/run_v2_info.sh; checked with --set info)
    "rcp_info_bench": "rcp_info_bench.yaml",
    "rcp_info_robust": "rcp_info_robust.yaml",
    "rcp_sensor": "rcp_sensor.yaml",
    "rcp_prior": "rcp_prior.yaml",
    "rcp_envelope": "rcp_envelope.yaml",
    "rcp_envelope_width": "rcp_envelope_width.yaml",
    "rcp_reserve": "rcp_reserve.yaml",
    "rcp_info_semireal": "rcp_info_semireal.yaml",
}
FOLLOWUP_EXPERIMENTS = {  # follow-ups after the additions (scripts/run_v2_followup.sh; checked with --set followup)
    "rcp_semireal_mid": "rcp_semireal_mid.yaml",
    "rcp_mid_synth": "rcp_mid_synth.yaml",
    "rcp_hydro": "rcp_hydro.yaml",
}
SMOKE_SET = {"n_mc": 1, "iters": 3}          # overrides used by scripts/smoke_v2.sh
# extra smoke overrides of single experiments (as passed by the smoke of scripts/run_v2_followup.sh)
SMOKE_EXTRA = {"rcp_hydro": {"n_mc_rh": 1, "scenario": "down_040", "member": "m00"}}


def method_of(c):
    return c.get("method") or (c.get("nav") or {}).get("method")


def expected_runs(c):
    """Runs a complete case holds: n_mc, or n_mc_rh for the re-planning navigators where a config sets it."""
    if method_of(c) in ("RH-CE", "V1-RH") and c.get("n_mc_rh") is not None:
        return int(c["n_mc_rh"])
    return int(c.get("n_mc", 0))


def expected_cases(cfg_path, cover=False, overrides=None):
    cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    cases = expand(cfg)
    if cover:
        cases = covering_subset(cases, cfg.get("grid", {}) or {})
    for c in cases:
        c.update(overrides or {})
    return cases


def last_records(folder):
    recs = {}
    for f in sorted(Path(folder).glob("results*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            prev = recs.get(r.get("id"))
            if prev is None or r.get("ok") or not prev.get("ok"):     # an ok record is never replaced by a failure
                recs[r.get("id")] = r
    return recs


def check(root, name, cfg, cover=False, overrides=None):
    cases = expected_cases(cfg, cover, overrides)
    recs = last_records(Path(root) / name)
    out = dict(name=name, expected=len(cases), complete=0, no_plan=0, missing=[], failed=[], short=[])
    for c in cases:
        cid = case_id(c)
        r = recs.get(cid)
        if r is None:
            out["missing"].append(c)
            continue
        if not r.get("ok"):
            out["failed"].append(dict(case=c, error=str(r.get("error"))[:200]))
            continue
        res = r.get("result") or {}
        if res.get("status") == "no plan":
            out["no_plan"] += 1
            out["complete"] += 1
            continue
        n = len(res.get("runs") or [])
        if n != expected_runs(c):
            out["short"].append(dict(case=c, runs=n))
            continue
        out["complete"] += 1
    out["ok"] = out["complete"] == out["expected"]
    return out


def check_all(root, smoke=False, only=None, verbose=True, experiments=None):
    rep = []
    for name, cfg in (experiments or EXPERIMENTS).items():
        if only and name not in only:
            continue
        p = CONFIG_DIR / cfg
        if not p.exists():
            raise FileNotFoundError(p)              # a configured experiment without its config is an error
        r = check(root, name, p, cover=smoke, overrides=dict(SMOKE_SET, **SMOKE_EXTRA.get(name, {})) if smoke else None)
        rep.append(r)
        if verbose:
            print(f"{name:16s} expected {r['expected']:4d}  complete {r['complete']:4d} (no plan {r['no_plan']})  "
                  f"missing {len(r['missing'])}  failed {len(r['failed'])}  short {len(r['short'])}  "
                  f"{'OK' if r['ok'] else 'INCOMPLETE'}")
            keys = ('method', 'nav', 'vessel', 'D_L', 'Uc_U', 'survey', 'prior', 'truth', 'scenario', 'member', 'seed_base')
            for f in r["failed"][:5]:
                print("    failed:", json.dumps({k: f['case'].get(k) for k in keys if k in f['case']}, default=str), f["error"])
            for m in r["missing"][:3]:
                print("    missing:", json.dumps({k: m.get(k) for k in keys if k in m}, default=str))
            for s in r["short"][:3]:
                print("    short:", json.dumps({k: s['case'].get(k) for k in keys if k in s['case']}, default=str), "runs", s["runs"])
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--smoke", action="store_true", help="expect the smoke subset (--cover, n_mc=1, iters=3)")
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--set", default="v2", choices=("v2", "info", "followup"),
                    help="v2: the V2 suite; info: the additions; followup: the follow-ups (run_v2_followup.sh)")
    a = ap.parse_args()
    exps = {"v2": EXPERIMENTS, "info": INFO_EXPERIMENTS, "followup": FOLLOWUP_EXPERIMENTS}[a.set]
    rep = check_all(a.root, a.smoke, a.only, experiments=exps)
    ok = bool(rep) and all(r["ok"] for r in rep)
    print("COMPLETE" if ok else "INCOMPLETE: re-run scripts/run_v2.sh (it resumes and retries failed cases)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

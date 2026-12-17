"""Pilot: real survey errors with the mid-scale direction term in the planner's error model.

Runs a semireal-style config in two phases (RCP first, then the designs derived from its cached plan) and
compares every run with its V2 twin (same configuration and seed, V2 error model): failures, minimum clearance
and the model-predicted risk.

Usage:
  python experiments/v2/pilot_semireal_mid.py run    --config experiments/configs/v2/pilot_semireal_mid.yaml \
                                                     --out results/v2_local/semireal_mid --workers 5
  python experiments/v2/pilot_semireal_mid.py report --out results/v2_local/semireal_mid [--v2 results/v2]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

KEY = ["geom", "discharge", "prior", "truth", "direction", "n0"]


def run(a):
    import os
    from bridgenav import runner
    import run_rcp_semireal as rs
    os.environ["RCP_OUT"] = a.out
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    methods = list(cfg["grid"]["method"])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    phases = [[m for m in methods if m in ("RCP", "LQG", "V1", "POL0")], [m for m in methods if m not in ("RCP", "LQG", "V1", "POL0")]]
    for i, ms in enumerate(phases):
        if not ms:
            continue
        pc = dict(cfg, grid=dict(cfg["grid"], method=ms))
        p = out / f"phase{i}.yaml"
        p.write_text(yaml.safe_dump(pc, sort_keys=False))
        runner.main(rs.run_case, __doc__, argv=["--config", str(p), "--out", a.out, "--workers", str(a.workers)], cost=rs.cost)


def frame(path, tag):
    rows = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        if not r.get("ok", True):
            continue
        c = dict(r["case"])
        c.update(c.pop("cfg", None) or {})
        g = c.get("geom")
        c["geom"] = g.get("name") if isinstance(g, dict) else g
        res = r.get("result") or {}
        pred = ((res.get("plan") or {}).get("pred") or {})
        for run in res.get("runs", []):
            rows.append(dict({k: c.get(k) for k in KEY}, method=c["method"], model=tag, k=run[0], clr=run[1],
                             failure=run[9], p_pred=pred.get("p_contact"), q05_pred=pred.get("q05")))
    return pd.DataFrame(rows)


def report(a):
    mid = frame(Path(a.out) / "results.jsonl", "mid")
    v2 = pd.concat([frame(Path(a.v2) / e / "results.jsonl", "v2") for e in ("rcp_semireal", "rcp_info_semireal")],
                   ignore_index=True)
    v2["direction"] = v2["direction"].astype(int)
    mid["direction"] = mid["direction"].astype(int)
    keys = KEY + ["method", "k"]
    m = mid.merge(v2, on=keys, suffixes=("_mid", "_v2"))
    print(f"{len(mid)} pilot runs, {len(m)} paired with V2\n")
    g = m.groupby(KEY + ["method"]).agg(fail_v2=("failure_v2", "sum"), fail_mid=("failure_mid", "sum"),
                                        clr_v2=("clr_v2", "min"), clr_mid=("clr_mid", "min"),
                                        p_v2=("p_pred_v2", "first"), p_mid=("p_pred_mid", "first"))
    pd.set_option("display.width", 220)
    print(g.round(3).to_string())
    t = m.groupby("method").agg(runs=("k", "size"), fail_v2=("failure_v2", "sum"), fail_mid=("failure_mid", "sum"),
                                exp_v2=("p_pred_v2", lambda x: float(np.nansum(x))),
                                exp_mid=("p_pred_mid", lambda x: float(np.nansum(x))))
    t["v2_only"] = m.groupby("method").apply(lambda d: int(((d.failure_v2 == 1) & (d.failure_mid == 0)).sum()))
    t["mid_only"] = m.groupby("method").apply(lambda d: int(((d.failure_v2 == 0) & (d.failure_mid == 1)).sum()))
    print("\nTotals (expected = sum of the model-predicted contact probability over the runs):")
    print(t.round(2).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["run", "report"])
    ap.add_argument("--config", default="experiments/configs/v2/pilot_semireal_mid.yaml")
    ap.add_argument("--out", default="results/v2_local/semireal_mid")
    ap.add_argument("--v2", default="results/v2")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    run(a) if a.cmd == "run" else report(a)


if __name__ == "__main__":
    main()

"""Generic, resumable, parallel experiment runner (server-ready).

- Expands a YAML config {fixed: {...}, grid: {key: [values...]}, exclude: [...]} into cases
  (Cartesian product). Each case gets a stable id (hash of its parameters); results are appended as
  JSON lines to <out>/results.jsonl; finished ids are skipped on restart (resume).
- Parallel workers (multiprocessing, one fresh process per case to avoid memory build-up), static
  sharding (--shard i --nshards k) for job arrays, longest-expected-first scheduling.
- --cover: run a small subset of cases in which every value of every grid key occurs at least once
  (smoke test of a production config); --set key=value overrides parameters (e.g. n_mc=1).
- Provenance: run_info.json records the config, git commit, Python and package versions.
"""
from __future__ import annotations

import argparse
import itertools
import json
import multiprocessing as mp
import os
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

import yaml

from .experiment import case_id


def expand(cfg: dict):
    fixed = cfg.get("fixed", {}) or {}
    grid = cfg.get("grid", {}) or {}
    keys = list(grid.keys())
    cases = []
    for vals in itertools.product(*[grid[k] for k in keys]):
        c = dict(fixed)
        c.update(dict(zip(keys, vals)))
        for flt in cfg.get("exclude", []) or []:      # optional exclusions: list of partial dicts
            if all(c.get(k) == v for k, v in flt.items()):
                break
        else:
            cases.append(c)
    return cases


def covering_subset(cases, grid):
    """Greedy subset of `cases` in which every (key, value) of the grid occurs at least once."""
    need = {(k, json.dumps(v, sort_keys=True)) for k, vals in grid.items() for v in vals}
    chosen = []
    pool = list(cases)
    while need and pool:
        best, gain = None, -1
        for c in pool:
            g = sum((k, json.dumps(c.get(k), sort_keys=True)) in need for k in grid)
            if g > gain:
                best, gain = c, g
        if gain <= 0:
            break
        chosen.append(best)
        pool.remove(best)
        need -= {(k, json.dumps(best.get(k), sort_keys=True)) for k in grid}
    return chosen


def _parse_set(items):
    out = {}
    for it in items or []:
        k, v = it.split("=", 1)
        out[k.strip()] = yaml.safe_load(v)
    return out


def _done_ids(paths):
    ids = set()
    for path in paths:
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    rec = json.loads(line)
                    if rec.get("ok"):
                        ids.add(rec["id"])
                except Exception:  # noqa: BLE001
                    pass
    return ids


def _provenance():
    root = Path(__file__).absolute().parents[2]
    info = dict(python=sys.version.split()[0], platform=platform.platform(), host=platform.node())
    try:
        info["git_commit"] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                                            text=True, timeout=10).stdout.strip() or None
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        info["git_dirty"] = bool(dirty)
    except Exception:  # noqa: BLE001
        info["git_commit"] = None
    pk = {}
    for name in ("numpy", "scipy", "casadi", "shapely", "pyproj", "pyogrio", "pandas", "matplotlib", "yaml"):
        try:
            pk[name] = __import__(name).__version__
        except Exception:  # noqa: BLE001
            pk[name] = None
    info["packages"] = pk
    return info


def _worker(args):
    fn, case, out_file = args
    cid = case_id(case)
    t0 = time.time()
    try:
        res = fn(case)
        rec = dict(id=cid, case=case, ok=True, result=res, wall=time.time() - t0)
    except Exception as e:  # noqa: BLE001
        rec = dict(id=cid, case=case, ok=False, error=repr(e), trace=traceback.format_exc()[-3000:],
                   wall=time.time() - t0)
    with open(out_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return cid, rec["ok"], rec["wall"]


def main(fn, description: str, argv=None, cost=None):
    """cost: optional callable(case) -> expected relative cost (larger runs first)."""
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="run at most this many cases")
    ap.add_argument("--cover", action="store_true",
                    help="smoke test: subset covering every value of every grid key once")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="override a parameter in every case (YAML value), e.g. --set n_mc=1")
    ap.add_argument("--jit", action="store_true", help="compile NLPs with the system C compiler (experimental)")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    cases = expand(cfg)
    if a.cover:
        cases = covering_subset(cases, cfg.get("grid", {}) or {})
    over = _parse_set(a.set)
    if a.jit:
        over["jit"] = True
    for c in cases:
        c.update(over)
    cases = [c for i, c in enumerate(cases) if i % a.nshards == a.shard]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res_file = out / ("results.jsonl" if a.nshards == 1 else f"results_shard{a.shard}.jsonl")
    done = _done_ids([res_file])
    todo = [c for c in cases if case_id(c) not in done]
    if cost is not None:
        todo.sort(key=cost, reverse=True)
    if a.limit:
        todo = todo[: a.limit]
    info = dict(config=a.config, overrides=over, cover=a.cover, n_cases=len(cases), n_done=len(done),
                n_todo=len(todo), shard=a.shard, nshards=a.nshards, workers=a.workers, started=time.ctime())
    info.update(_provenance())
    (out / f"run_info_shard{a.shard}.json" if a.nshards > 1 else out / "run_info.json").write_text(
        json.dumps(info, indent=1))
    print(f"{len(cases)} cases in shard, {len(done)} done, {len(todo)} to run with {a.workers} workers", flush=True)
    t0 = time.time()
    n_fail = 0
    if todo:
        ctx = mp.get_context("spawn")
        with ctx.Pool(a.workers, maxtasksperchild=1) as pool:
            for i, (cid, ok, wall) in enumerate(pool.imap_unordered(_worker, [(fn, c, str(res_file)) for c in todo])):
                n_fail += not ok
                print(f"[{i + 1}/{len(todo)}] {cid} ok={ok} {wall:.1f}s  (elapsed {time.time() - t0:.0f}s)",
                      flush=True)
    print(f"finished {time.ctime()}: {len(todo) - n_fail} ok, {n_fail} failed (failed cases are retried on re-run)",
          flush=True)
    return n_fail

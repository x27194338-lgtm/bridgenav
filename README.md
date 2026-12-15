# bridgenav — certified passage planning through consecutive bridge openings

Kinodynamic passage planning for ships transiting consecutive, misaligned bridge openings in
non-uniform river currents, with an a-posteriori **feasibility certificate** (exact re-simulation)
and a kinematic **outer bound** (proofs of infeasibility). Benchmarks: a synthetic two-bridge
sweep and the St. Louis harbour (USACE Inland ENC geometry, USGS ADCP currents), with KVLCC2 (MMG)
and an inland motor vessel (Abkowitz). No GPU, no proprietary software.

## Quick start (Linux server)

```bash
git clone <repository-url> bridgenav && cd bridgenav
bash scripts/setup_env.sh      # ~5 min: .venv + pinned packages, bundled-data check, 10 tests
bash scripts/smoke.sh          # ~20-40 min: every config dimension once, tiny Monte Carlo; must pass
tmux new -s bridgenav          # or screen / nohup: the full suite runs for hours
bash scripts/run_all.sh        # full suite (900 + 288 + 96 cases), resumable, auto worker count
bash scripts/pack_results.sh   # -> results_<host>_<date>.tgz (raw results, logs, tables, figures)
```

- Requirements: Python >= 3.11 (validated with 3.12.10; choose with `PYTHON=python3.12 bash
  scripts/setup_env.sh`), ~2 GB RAM per worker, ~1 GB disk. Internet is needed only for `pip`;
  the input data are bundled (`data/README.md`). Without a suitable Python:
  `conda create -n bridgenav python=3.12 -y && conda activate bridgenav && PYTHON=python bash scripts/setup_env.sh`.
- Workers: `bash scripts/run_all.sh 48` sets the number; default = cores - 1, capped at one per
  2 GB of free memory. Single steps: `bash scripts/run_all.sh auto stlouis` (steps: `margins
  closedloop stlouis aggregate`).
- Interruptions: re-run the same command; finished cases are skipped, failed ones retried.
  Progress: `tail -f results/logs/*.log`. Final check: `results/logs/aggregate.log` ends with
  `CHECK PASSED` (no failed case, no certificate/bound inconsistency).
- Cost (single core of an i5-9400F): margins ~30-45 h, closed loop ~40-50 h, St. Louis ~30-45 h,
  i.e. ~100-140 core-hours (a server core is typically 1.5-2x faster); with 32 workers expect
  roughly 3-6 h wall time. Longest single case (St. Louis, full-horizon replanning, upbound) ~1-2 h;
  long cases are scheduled first.
- Clusters: every runner accepts `--shard i --nshards k` (e.g. a SLURM array); see
  `README_EXPERIMENTS.md`.

## Where to read more

| File | Content |
|---|---|
| `README_EXPERIMENTS.md` | experiment design, methods compared, outputs, interpretation, limitations |
| `notes/certificate_and_baselines_review.md` | certificate / outer-bound derivation, baseline audit |
| `notes/progress_report_2026-12-15.md`, `notes/research_log.md` | research question, history |
| `data/README.md` | bundled data, sources, licences |

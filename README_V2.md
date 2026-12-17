# v2: risk-calibrated passage planning through consecutive bridge openings

Branch `research/v2`. The v1 suite (tag `v1-server-run`, branch `main`) is unchanged. v2 contributes
**risk-calibrated passage planning (RCP)**: the passage is planned as a nominal trajectory TOGETHER
with the feedback policy that executes it (TV-LQR tracking plus an optimised causal feedback on the
current errors the vessel measures on its way), maximising the clearance kept with a prescribed
probability under a stochastic model of the current error. A closed-form, linearised closed-loop
risk model (src/bridgenav/stochlin.py) makes the problem a sequence of second-order cone programs
(src/bridgenav/policyopt.py, src/bridgenav/rcp.py). Method and evidence: notes/v2_method.md,
research record: notes/v2_research_log.md, manuscript: `paper/`.

| Step | Script / config | Purpose | Cases | Est. cost |
|---|---|---|---|---|
| rcp_diag | `experiments/v2/run_rcp_bench.py`, `rcp_diag.yaml` | why nominal plans fail: v1 plan under each current-error component, 100 runs each | 48 | ~2 core-h |
| rcp_bench | `experiments/v2/run_rcp_bench.py`, `rcp_bench.yaml` | 24 synthetic scenes (2 hulls x 3 spacings x 4 currents) x 8 methods, 100 paired Monte Carlo runs each | 768 | ~45 core-h |
| rcp_extra | same runner, `rcp_bench_extra.yaml` | risk level z = 1, 3 of RCP; full-look-ahead re-planning (v1) | 36 | ~10 core-h |
| rcp_robust | same runner, `rcp_robust.yaml` | truth differs from the planner's error model, sensor quality or rudder (9 truths) | 144 | ~8 core-h |
| rcp_site | `experiments/v2/run_rcp_site.py`, `rcp_site.yaml` | St. Louis, three measured surveys, statistical current error | 225 | ~25 core-h |
| rcp_swap | same runner, `rcp_site_swap.yaml` | St. Louis, REAL mismatch: plan with one survey, sail in another | 60 | ~7 core-h |
| rcp_figs | `fig_rcp_anatomy.py`, `fig_schematics.py`, `fig_site.py`, `fig_rcp_site.py` | illustration figures (one RCP plan, a few simulations; after rcp_swap) | - | minutes |
| rcp_aggregate | `experiments/v2/aggregate_rcp.py` | tables, figures, `rcp_macros.tex` | - | minutes |

Total about 100 core-hours (3-4 h with 32 workers; ~2 GB RAM per worker). Plans are computed once per
scene and method and shared by the workers through `<out>/plans/` (lock files; safe to resume).
Optional theory steps of the earlier v2 direction (`indices spacing crossflow lookahead site
aggregate`, ~70 core-h) are kept for the supporting analysis; they are not needed for the main
results.

## Running on the server

Use a **separate clone or worktree** for v2. Do not switch the branch of the checkout in which the v1
suite is running: its runner starts a new Python process per case, so those cases would import v2 code.

```bash
# next to the v1 checkout (same remote)
git -C bridgenav fetch origin
git -C bridgenav worktree add ../bridgenav-v2 research/v2     # or: git clone -b research/v2 <url> bridgenav-v2
cd ../bridgenav-v2
bash scripts/setup_env.sh        # same pinned environment as v1 (its own .venv)
bash scripts/smoke_v2.sh         # ~20-40 min; must end with "CHECK PASSED"
tmux new -s bridgenav-v2
bash scripts/run_v2.sh           # main (RCP) steps; resumable (re-run the same command after an interruption)
bash scripts/pack_results.sh     # results_<host>_<date>.tgz -> send it back
```

Run single steps with `bash scripts/run_v2.sh auto rcp_site` (main steps: rcp_diag rcp_bench rcp_extra rcp_robust
rcp_site rcp_swap rcp_figs rcp_aggregate; theory steps: indices spacing crossflow lookahead site aggregate) or
choose the worker count: `bash scripts/run_v2.sh 32`. `setup_env.sh` installs the two new
dependencies (cvxpy, clarabel) into the v2 environment.

Inputs: the 2016 USGS survey is bundled (data/usgs_stl_2016, checksums in data/bundled_manifest.json);
`scripts/v2_prepare_data.py` converts it to the 2020/2024 column layout (run automatically).

## Outputs
- `results/v2/<step>/results.jsonl` (one record per case), `run_info.json` (provenance),
  `results/v2/<step>/plans/` (cached plans and policies).
- `results/v2/rcp_summary/`: figures (PDF/PNG), tables (CSV/LaTeX), `rcp_report.json`, `rcp_macros.tex`.
- Theory steps: `results/v2/summary/` (`summary_v2.json`, `results_macros.tex`).
- Build the manuscript with the final numbers: `python scripts/build_paper.py --summary results/v2/summary`.

## Notes
- Strong opposing currents (U_c/U = -0.6) produce ferry-glide plans (ground speed near zero); they are
  valid but their certificates are weak; `min_ground_speed` is recorded per case and the analysis
  treats them separately.
- Bug fix relative to v1 (src/bridgenav/currents_path.py): projection of positions onto the path in
  the St. Louis current field could use a stale warm start; effect on v1 results measured to be
  negligible (< 2 cm on certificates), see notes/v2_research_log.md.

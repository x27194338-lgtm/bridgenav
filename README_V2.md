# v2 experiments: theory of consecutive bridge openings

Branch `research/v2`. The v1 suite (tag `v1-server-run`, branch `main`) is unchanged; v2 adds a
manoeuvring theory of consecutive openings (notes/v2_theory.md) and four experiments that test it.
The manuscript is in `paper/`.

| Step | Script / config | Tests | Cases | Est. cost |
|---|---|---|---|---|
| spacing | `experiments/v2/run_spacing.py`, `experiments/configs/v2/spacing.yaml` | asymmetry, crab decomposition, time-compression law | 924 | ~10 core-h |
| crossflow | same runner, `crossflow.yaml` | aligned spans with a cross-flow change | 128 | ~1.5 core-h |
| lookahead | `experiments/v2/run_lookahead.py`, `lookahead.yaml` | look-ahead of receding-horizon navigators | 112 | ~8 core-h |
| site | `experiments/v2/run_site.py`, `site.yaml` | St. Louis, three measured surveys | 168 | ~40 core-h |
| aggregate | `experiments/v2/aggregate_v2.py` | tables, figures, `results_macros.tex` | - | minutes |

Total about 60 core-hours (2-3 h with 32 workers; ~2 GB RAM per worker). Each IPOPT solve has a
wall-time limit (300 s, 600 s at St. Louis), so no case can stall a worker.

## Running on the server

Use a **separate clone or worktree** for v2. Do not switch the branch of the checkout in which the v1
suite is running: its runner starts a new Python process per case, so those cases would import v2 code.

```bash
# next to the v1 checkout (same remote)
git -C bridgenav fetch origin
git -C bridgenav worktree add ../bridgenav-v2 research/v2     # or: git clone -b research/v2 <url> bridgenav-v2
cd ../bridgenav-v2
bash scripts/setup_env.sh        # same pinned environment as v1 (its own .venv)
bash scripts/smoke_v2.sh         # ~15-30 min; must end with "CHECK PASSED"
tmux new -s bridgenav-v2
bash scripts/run_v2.sh           # all steps; resumable (re-run the same command after an interruption)
bash scripts/pack_results.sh     # results_<host>_<date>.tgz -> send it back
```

Run single steps with `bash scripts/run_v2.sh auto spacing` (steps: spacing crossflow lookahead site
aggregate) or choose the worker count: `bash scripts/run_v2.sh 32`.

Inputs: the 2016 USGS survey is bundled (data/usgs_stl_2016, checksums in data/bundled_manifest.json);
`scripts/v2_prepare_data.py` converts it to the 2020/2024 column layout (run automatically).

## Outputs
- `results/v2/<step>/results.jsonl` (one record per case), `run_info.json` (provenance).
- `results/v2/summary/`: figures (PDF/PNG), tables (CSV/LaTeX), `summary_v2.json`, `results_macros.tex`.
- Build the manuscript with the final numbers: `python scripts/build_paper.py --summary results/v2/summary`.

## Notes
- Strong opposing currents (U_c/U = -0.6) produce ferry-glide plans (ground speed near zero); they are
  valid but their certificates are weak; `min_ground_speed` is recorded per case and the analysis
  treats them separately.
- Bug fix relative to v1 (src/bridgenav/currents_path.py): projection of positions onto the path in
  the St. Louis current field could use a stale warm start; effect on v1 results measured to be
  negligible (< 2 cm on certificates), see notes/v2_research_log.md.

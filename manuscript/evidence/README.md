# Local evidence (compact copies)

Small CSV summaries of the local studies L1–L5 (`../experiments.md`, section B), kept in Git so that every
provisional number in `../findings.md` can be traced. Full outputs are not in Git (`results/v2_local/`).
Regenerate them with the scripts named in `../experiments.md`.

| file | study | content |
|---|---|---|
| `pilot_summary.csv` | L3, L4 | failures and 5 % clearance per scene, navigator and truth (100 paired runs each; V2 navigators from the server results `9ce131d`) |
| `info_summary.csv` | L1 | closed-form margins on RCP's plan (nominal and log bias) and prescient bounds, 5 GMS scenes |
| `envelope_D3.csv`, `envelope_D3_summary.csv` | L5 | model-predicted contact probability and margin against Uc/U; envelope crossings |
| `mechanism_decomp.csv` | L2 | variance decomposition of the binding clearance items by error component and design |
| `method_theory_gms.md` | A | allocation identity, margin budget (A, S, T), floor sweep and designer weightings on RCP's plans, 20 GMS scenes (`experiments/v2/method_theory.py`) |
| `method_theory_kvlcc2.md` | A | the same for the 12 tanker benchmark scenes, without the designer-weighting oracle (`--no-tune`) |
| `paper_tables.md` | paper | benchmark paired tests, RH-CE and V1-RH, measured-error failures per survey pair, contact locations and configuration-level tests against RCP (`experiments/v2/paper_tables.py`, from the server results) |
| `envelope_ci.md` | paper | operating envelope at 1 % and 5 % with Jeffreys-posterior intervals and P(RCP higher) (`experiments/v2/envelope_ci.py`, from `results/v2/info_summary/C_envelope.csv`) |
| `figure_data.md` | paper | numbers behind Figs. 1-3 (passage counts, dispersion at the bridges, St. Louis direction errors), from `experiments/v2/figdata.py` |

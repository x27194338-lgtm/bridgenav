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

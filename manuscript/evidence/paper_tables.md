## Benchmark, 23 feasible scenes, paired with RCP

| navigator | runs | failures | RCP failures | only navigator | only RCP | McNemar p | Holm p | scenes RCP q05 higher | lower | sign p |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 | 2300 | 193 | 5 | 191 | 3 | 9.7e-53 | 1.1e-51 | 22 | 1 | 5.7e-06 |
| ILOS | 2300 | 1173 | 5 | 1168 | 0 | 0 | 0 | 23 | 0 | 2.4e-07 |
| LQG | 2300 | 27 | 5 | 27 | 5 | 0.00011 | 0.00057 | 21 | 2 | 6.6e-05 |
| CC-LQG | 2300 | 18 | 5 | 18 | 5 | 0.011 | 0.042 | 19 | 3 | 0.00086 |
| HFB | 2300 | 37 | 5 | 37 | 5 | 4.4e-07 | 2.7e-06 | 18 | 4 | 0.0043 |
| FUS-RCP | 2300 | 5 | 5 | 1 | 1 | 1 | 1 | 5 | 17 | 0.017 |
| HIST-RCP | 2300 | 3 | 5 | 2 | 4 | 0.69 | 1 | 13 | 9 | 0.52 |
| POL | 2300 | 61 | 5 | 60 | 4 | 7.4e-14 | 5.2e-13 | 14 | 9 | 0.4 |
| POL0 | 2300 | 16 | 5 | 15 | 4 | 0.019 | 0.058 | 12 | 6 | 0.24 |
| RCP0 | 2300 | 152 | 5 | 150 | 3 | 1e-40 | 1e-39 | 21 | 2 | 6.6e-05 |
| CCP | 2300 | 152 | 5 | 150 | 3 | 1e-40 | 1e-39 | 22 | 1 | 5.7e-06 |
| V1-LQI | 2300 | 256 | 5 | 255 | 4 | 4e-70 | 4.8e-69 | 22 | 1 | 5.7e-06 |
| V1-STIFF | 2300 | 125 | 5 | 123 | 3 | 7.8e-33 | 6.3e-32 | 22 | 1 | 5.7e-06 |

RH-CE (7 feasible GMS scenes, 25 runs each): runs 175, failures 6, RCP 0, only RH-CE 6, only RCP 0, McNemar p 0.031; scenes RCP q05 higher 7, lower 0
V1-RH (same 7 scenes): runs 175, failures 17 (RH-CE 6)

## Real survey errors (V2 error model): failures per survey pair (no-plan cases count as failures of all their runs)

| navigator | 2016/2020 | 2016/2024 | 2020/2024 | total | runs | contacts at bridge 1 | at bridge 2 | location not recorded |
|---|---|---|---|---|---|---|---|---|
| V1 | 155 | 57 | 179 | 391 | 1920 | 76 | 110 | 41 |
| LQG | 49 | 16 | 36 | 101 | 1920 | 19 | 32 | 0 |
| CC-LQG | 14 | 53 | 40 | 107 | 1920 | 21 | 61 | 23 |
| HFB | 40 | 24 | 52 | 116 | 1920 | 2 | 68 | 0 |
| POL | 2 | 8 | 21 | 31 | 1920 | 1 | 10 | 0 |
| POL0 | 31 | 61 | 14 | 106 | 1920 | 11 | 63 | 22 |
| HIST-RCP | 26 | 30 | 44 | 100 | 1920 | 0 | 73 | 20 |
| FUS-RCP | 5 | 11 | 31 | 47 | 1920 | 19 | 19 | 9 |
| RCP | 2 | 12 | 8 | 22 | 1920 | 6 | 14 | 2 |

Configuration-level comparison with RCP (configurations with fewer failures for the navigator : for RCP; sign test; survey pairs)

| navigator | failures | RCP | configs nav fewer | configs RCP fewer | sign p | pairs nav fewer | pairs RCP fewer | rule met (RCP better) |
|---|---|---|---|---|---|---|---|---|
| V1 | 391 | 22 | 2 | 53 | 8.6e-14 | 0 | 3 | yes |
| LQG | 101 | 22 | 5 | 17 | 0.017 | 0 | 3 | yes |
| CC-LQG | 107 | 22 | 3 | 16 | 0.0044 | 0 | 3 | yes |
| HFB | 116 | 22 | 3 | 19 | 0.00086 | 0 | 3 | yes |
| POL | 31 | 22 | 6 | 5 | 1 | 1 | 1 | no |
| POL0 | 106 | 22 | 2 | 17 | 0.00073 | 0 | 3 | yes |
| HIST-RCP | 100 | 22 | 2 | 21 | 6.6e-05 | 0 | 3 | yes |
| FUS-RCP | 47 | 22 | 5 | 9 | 0.42 | 1 | 2 | no |

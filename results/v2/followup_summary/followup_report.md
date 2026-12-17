# Follow-ups after the V2 additions: report

## M1. Real survey errors with the mid-scale model (paired with V2)

13440 runs; 13440 paired with their V2 twin, 0 without one.

Configuration-level p values are descriptive: the 192 configurations come from three surveys. The survey-pair tables below show whether an effect holds in each of the three independent pairs.

Per navigator, V2 model vs mid-scale model (same runs):

| method | runs | fail_v2 | fail_mid | only_v2 | only_mid | cfg_better | cfg_worse | p_sign_descr | pairs_better | pairs_worse | obs_exp_v2 | obs_exp_mid | noplan_v2 | noplan_mid | q05_v2 | q05_mid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RCP | 1920 | 22 | 34 | 13 | 25 | 8 | 4 | 0.388 | 1 | 2 | 1.83 | 0.81 | 0 | 0 | 2.78 | 2.94 |
| FUS-RCP | 1920 | 47 | 58 | 22 | 33 | 6 | 7 | 1.000 | 2 | 1 | 22.73 | 2.38 | 0 | 0 | 2.55 | 2.56 |
| HIST-RCP | 1920 | 100 | 58 | 74 | 32 | 15 | 6 | 0.078 | 3 | 0 | 3.27 | 0.78 | 0 | 0 | 0.00 | 1.55 |
| LQG | 1920 | 101 | 82 | 58 | 39 | 11 | 10 | 1.000 | 2 | 1 | 1.91 | 0.91 | 20 | 20 | 0.43 | 0.50 |
| HFB | 1920 | 116 | 57 | 83 | 24 | 16 | 4 | 0.012 | 2 | 1 | 2.31 | 0.56 | 20 | 20 | 0.00 | 1.27 |
| POL | 1920 | 31 | 50 | 5 | 24 | 3 | 6 | 0.508 | 1 | 2 | 2.32 | 2.81 | 20 | 20 | 2.93 | 2.80 |
| CC-LQG | 1920 | 107 | 32 | 78 | 3 | 12 | 2 | 0.013 | 3 | 0 | 2.32 | 0.50 | 0 | 0 | 0.00 | 1.25 |


Failures by survey pair (the independent units of the real data):

| pair | method | fail_v2 | fail_mid |
|---|---|---|---|
| 2016/2020 | CC-LQG | 14 | 3 |
| 2016/2020 | FUS-RCP | 5 | 0 |
| 2016/2020 | HFB | 40 | 2 |
| 2016/2020 | HIST-RCP | 26 | 1 |
| 2016/2020 | LQG | 49 | 21 |
| 2016/2020 | POL | 2 | 1 |
| 2016/2020 | RCP | 2 | 0 |
| 2016/2024 | CC-LQG | 53 | 23 |
| 2016/2024 | FUS-RCP | 11 | 30 |
| 2016/2024 | HFB | 24 | 27 |
| 2016/2024 | HIST-RCP | 30 | 24 |
| 2016/2024 | LQG | 16 | 15 |
| 2016/2024 | POL | 8 | 21 |
| 2016/2024 | RCP | 12 | 25 |
| 2020/2024 | CC-LQG | 40 | 6 |
| 2020/2024 | FUS-RCP | 31 | 28 |
| 2020/2024 | HFB | 52 | 28 |
| 2020/2024 | HIST-RCP | 44 | 33 |
| 2020/2024 | LQG | 36 | 46 |
| 2020/2024 | POL | 21 | 28 |
| 2020/2024 | RCP | 8 | 9 |


Failures by geometry variant:

| geom | method | fail_v2 | fail_mid |
|---|---|---|---|
| real | CC-LQG | 105 | 27 |
| real | FUS-RCP | 47 | 58 |
| real | HFB | 90 | 53 |
| real | HIST-RCP | 93 | 57 |
| real | LQG | 71 | 58 |
| real | POL | 31 | 50 |
| real | RCP | 22 | 34 |
| tight | CC-LQG | 2 | 5 |
| tight | FUS-RCP | 0 | 0 |
| tight | HFB | 26 | 4 |
| tight | HIST-RCP | 7 | 1 |
| tight | LQG | 30 | 24 |
| tight | POL | 0 | 0 |
| tight | RCP | 0 | 0 |


Ranking under the mid-scale model (configuration-level sign tests, descriptive; survey pairs in which a has fewer / more failures than b):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign | clusters_a_better | clusters_a_worse |
|---|---|---|---|---|---|---|---|---|---|
| RCP vs LQG | 1920 | 34 | 82 | 192 | 14 | 5 | 0.064 | 2 | 1 |
| RCP vs HFB | 1920 | 34 | 57 | 192 | 10 | 3 | 0.092 | 3 | 0 |
| RCP vs CC-LQG | 1920 | 34 | 32 | 192 | 5 | 4 | 1.000 | 1 | 2 |
| RCP vs POL | 1920 | 34 | 50 | 192 | 7 | 4 | 0.549 | 2 | 1 |
| FUS-RCP vs RCP | 1920 | 58 | 34 | 192 | 0 | 7 | 0.016 | 0 | 2 |
| HIST-RCP vs RCP | 1920 | 58 | 34 | 192 | 3 | 10 | 0.092 | 1 | 2 |
| FUS-RCP vs LQG | 1920 | 58 | 82 | 192 | 14 | 9 | 0.405 | 2 | 1 |
| HIST-RCP vs HFB | 1920 | 58 | 57 | 192 | 7 | 7 | 1.000 | 2 | 1 |


Plans reused from V2's cache (expected 1 for LQG, HFB and POL, whose V1 plan is shared; 0 for the designs that depend on the error model):

| method | cases | share_cached |
|---|---|---|
| CC-LQG | 192 | 0.00 |
| FUS-RCP | 192 | 1.00 |
| HFB | 192 | 1.00 |
| HIST-RCP | 192 | 1.00 |
| LQG | 192 | 1.00 |
| POL | 192 | 1.00 |
| RCP | 192 | 0.00 |


## M2. Synthetic benchmark with a mid-scale direction error (GMS, D = 3L)

Truth / planner: nominal = V2 / V2; nominal@mid = V2 / mid-scale; dir_mid = mid-scale / V2; dir_mid@mid = mid-scale / mid-scale. Runs are independent (one seed each) and paired by current and seed. Pairs with the same truth share every random number; between truths (dir_mid vs nominal) the global and field parts are shared, but the extra mid-scale draws shift the sensor-noise sequence.

Failures (three currents pooled), 5 % clearance, observed / predicted failures:

| truth | method | n | fail | q05 | ci | obs_exp |
|---|---|---|---|---|---|---|
| dir_mid | FUS-RCP | 300 | 10 | 0.89 | [1.6, 6.0] | 6.56 |
| dir_mid | HFB | 300 | 54 | 0.00 | [13.8, 22.8] | 2.45 |
| dir_mid | HIST-RCP | 300 | 24 | 0.00 | [5.2, 11.7] | 3.53 |
| dir_mid | LQG | 300 | 52 | 0.00 | [13.2, 22.1] | 2.78 |
| dir_mid | RCP | 300 | 13 | 0.24 | [2.3, 7.3] | 6.67 |
| dir_mid@mid | FUS-RCP | 300 | 6 | 0.89 | [0.7, 4.3] | 1.03 |
| dir_mid@mid | HFB | 300 | 42 | 0.00 | [10.3, 18.4] | 1.16 |
| dir_mid@mid | HIST-RCP | 300 | 18 | 0.00 | [3.6, 9.3] | 0.80 |
| dir_mid@mid | LQG | 300 | 35 | 0.00 | [8.3, 15.9] | 1.08 |
| dir_mid@mid | RCP | 300 | 10 | 0.31 | [1.6, 6.0] | 1.37 |
| nominal | FUS-RCP | 300 | 0 | 2.40 | [0.0, 1.2] | 0.00 |
| nominal | HFB | 300 | 26 | 0.00 | [5.7, 12.4] | 1.18 |
| nominal | HIST-RCP | 300 | 1 | 1.68 | [0.0, 1.8] | 0.15 |
| nominal | LQG | 300 | 17 | 0.00 | [3.3, 8.9] | 0.91 |
| nominal | RCP | 300 | 0 | 1.96 | [0.0, 1.2] | 0.00 |
| nominal@mid | FUS-RCP | 300 | 2 | 1.20 | [0.1, 2.4] | 0.34 |
| nominal@mid | HFB | 300 | 32 | 0.00 | [7.4, 14.7] | 0.88 |
| nominal@mid | HIST-RCP | 300 | 16 | 0.00 | [3.1, 8.5] | 0.71 |
| nominal@mid | LQG | 300 | 29 | 0.00 | [6.6, 13.6] | 0.89 |
| nominal@mid | RCP | 300 | 7 | 0.65 | [0.9, 4.7] | 0.96 |


By current:

| truth | Uc_U | FUS-RCP | HFB | HIST-RCP | LQG | RCP |
|---|---|---|---|---|---|---|
| dir_mid | -0.30 | 0 | 14 | 0 | 1 | 0 |
| dir_mid | 0.40 | 0 | 0 | 0 | 2 | 0 |
| dir_mid | 0.80 | 10 | 40 | 24 | 49 | 13 |
| dir_mid@mid | -0.30 | 0 | 14 | 0 | 1 | 0 |
| dir_mid@mid | 0.40 | 0 | 0 | 0 | 1 | 0 |
| dir_mid@mid | 0.80 | 6 | 28 | 18 | 33 | 10 |
| nominal | -0.30 | 0 | 14 | 0 | 1 | 0 |
| nominal | 0.40 | 0 | 0 | 0 | 0 | 0 |
| nominal | 0.80 | 0 | 12 | 1 | 16 | 0 |
| nominal@mid | -0.30 | 0 | 14 | 0 | 1 | 0 |
| nominal@mid | 0.40 | 0 | 0 | 0 | 0 | 0 |
| nominal@mid | 0.80 | 2 | 18 | 16 | 28 | 7 |


Paired comparisons (exact McNemar; runs paired by current and seed):

| comparison | method | what | runs | fail_a | fail_b | a_only | b_only | p_mcnemar |
|---|---|---|---|---|---|---|---|---|
| dir_mid@mid vs dir_mid | FUS-RCP | right model under the mid-scale truth | 300 | 6 | 10 | 0 | 4 | 0.125 |
| dir_mid@mid vs dir_mid | HFB | right model under the mid-scale truth | 300 | 42 | 54 | 8 | 20 | 0.036 |
| dir_mid@mid vs dir_mid | HIST-RCP | right model under the mid-scale truth | 300 | 18 | 24 | 7 | 13 | 0.263 |
| dir_mid@mid vs dir_mid | LQG | right model under the mid-scale truth | 300 | 35 | 52 | 7 | 24 | 0.003 |
| dir_mid@mid vs dir_mid | RCP | right model under the mid-scale truth | 300 | 10 | 13 | 3 | 6 | 0.508 |
| nominal@mid vs nominal | FUS-RCP | cost of the mid-scale model if V2 was right | 300 | 2 | 0 | 2 | 0 | 0.500 |
| nominal@mid vs nominal | HFB | cost of the mid-scale model if V2 was right | 300 | 32 | 26 | 12 | 6 | 0.238 |
| nominal@mid vs nominal | HIST-RCP | cost of the mid-scale model if V2 was right | 300 | 16 | 1 | 16 | 1 | 2.7e-04 |
| nominal@mid vs nominal | LQG | cost of the mid-scale model if V2 was right | 300 | 29 | 17 | 20 | 8 | 0.036 |
| nominal@mid vs nominal | RCP | cost of the mid-scale model if V2 was right | 300 | 7 | 0 | 7 | 0 | 0.016 |
| dir_mid vs nominal | FUS-RCP | V2 designs facing the mid-scale truth | 300 | 10 | 0 | 10 | 0 | 0.002 |
| dir_mid vs nominal | HFB | V2 designs facing the mid-scale truth | 300 | 54 | 26 | 37 | 9 | 4.1e-05 |
| dir_mid vs nominal | HIST-RCP | V2 designs facing the mid-scale truth | 300 | 24 | 1 | 24 | 1 | 1.5e-06 |
| dir_mid vs nominal | LQG | V2 designs facing the mid-scale truth | 300 | 52 | 17 | 42 | 7 | 3.6e-07 |
| dir_mid vs nominal | RCP | V2 designs facing the mid-scale truth | 300 | 13 | 0 | 13 | 0 | 2.4e-04 |


Plans reused from V2's cache (expected 1 for dir_mid, whose planner is V2's):

| truth | method | cases | share_cached |
|---|---|---|---|
| dir_mid | FUS-RCP | 12 | 1.00 |
| dir_mid | HFB | 12 | 1.00 |
| dir_mid | HIST-RCP | 12 | 1.00 |
| dir_mid | LQG | 12 | 1.00 |
| dir_mid | RCP | 12 | 1.00 |
| dir_mid@mid | FUS-RCP | 12 | 1.00 |
| dir_mid@mid | HFB | 12 | 1.00 |
| dir_mid@mid | HIST-RCP | 12 | 1.00 |
| dir_mid@mid | LQG | 12 | 1.00 |
| dir_mid@mid | RCP | 12 | 1.00 |
| nominal@mid | FUS-RCP | 12 | 1.00 |
| nominal@mid | HFB | 12 | 1.00 |
| nominal@mid | HIST-RCP | 12 | 1.00 |
| nominal@mid | LQG | 12 | 1.00 |
| nominal@mid | RCP | 12 | 0.75 |


## H. Navigation in shallow-water flows (ANUGA ensembles)

Each scenario has one forecast (one V1 plan); members are independent draws, so the tests are conditional on the three forecasts. Leave-one-out models make the members' designs differ.

Error structure of each ensemble (pooled fit, members vs forecast):

| scenario | mean_speed | scale_sd | dir_global_deg | dir_mid_deg | ell_dir | ell_dir_over_local | dir_local_deg | lr_mid_vs_global | floor_deg | field_t | field_n | ell_s | ell_n | ell_cross | ell_cross_n |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| down_040 | 1.10 | 0.12 | 0.00 | 1.53 | 100.00 | 1.45 | 0.80 | 788.11 | 1.04 | 0.10 | 0.02 | 99.30 | 52.70 | 68.90 | 26.80 |
| down_050 | 1.36 | 0.10 | 0.00 | 2.27 | 125.00 | 2.00 | 1.00 | 1006.09 | 0.84 | 0.12 | 0.02 | 100.80 | 31.80 | 62.50 | 21.50 |
| up_030 | 0.83 | 0.16 | 0.00 | 1.70 | 100.00 | 1.37 | 0.93 | 770.96 | 1.39 | 0.10 | 0.02 | 103.40 | 46.30 | 72.80 | 28.30 |


Gates (plan section E):

- down_040: the mid-scale length is less than 3 x the local cross length: the fit cannot separate a mid-scale term from the short-range field (no H0 claim).
- down_050: the mid-scale length is less than 3 x the local cross length: the fit cannot separate a mid-scale term from the short-range field (no H0 claim).
- up_030: the mid-scale length is less than 3 x the local cross length: the fit cannot separate a mid-scale term from the short-range field (no H0 claim).

Failures, 5 % clearance and observed / predicted failures:

| scenario | navigator | n | fail | pct | ci | q05 | noplan | expected | obs_exp | runs_without_prediction |
|---|---|---|---|---|---|---|---|---|---|---|
| down_040 | CC-LQG | 120 | 0 | 0.00 | [0.0, 3.0] | 3.20 | 0 | 0.01 | 0.00 | 0 |
| down_040 | FUS-RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 5.82 | 0 | 0.00 | – | 0 |
| down_040 | FUS-RCP@v2 | 120 | 1 | 0.83 | [0.0, 4.6] | 2.35 | 0 | 0.00 | – | 0 |
| down_040 | HFB | 120 | 0 | 0.00 | [0.0, 3.0] | 3.11 | 0 | 0.00 | – | 0 |
| down_040 | HIST-RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 5.29 | 0 | 0.00 | – | 0 |
| down_040 | HIST-RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 5.13 | 0 | 0.00 | – | 0 |
| down_040 | LQG | 120 | 0 | 0.00 | [0.0, 3.0] | 1.63 | 0 | 0.03 | 0.00 | 0 |
| down_040 | POL | 120 | 0 | 0.00 | [0.0, 3.0] | 4.41 | 0 | 0.00 | – | 0 |
| down_040 | RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 5.76 | 0 | 0.00 | – | 0 |
| down_040 | RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 5.60 | 0 | 0.00 | – | 0 |
| down_040 | RH-CE | 48 | 0 | 0.00 | [0.0, 7.4] | 2.81 | 0 | 0.00 | – | 48 |
| down_040 | V1 | 120 | 0 | 0.00 | [0.0, 3.0] | 0.42 | 0 | 1.47 | 0.00 | 0 |
| down_050 | CC-LQG | 120 | 0 | 0.00 | [0.0, 3.0] | 4.08 | 0 | 0.86 | 0.00 | 0 |
| down_050 | FUS-RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 4.89 | 0 | 0.06 | 0.00 | 0 |
| down_050 | FUS-RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 4.62 | 0 | 0.00 | – | 0 |
| down_050 | HFB | 120 | 0 | 0.00 | [0.0, 3.0] | 4.48 | 0 | 4.84 | 0.00 | 0 |
| down_050 | HIST-RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 3.75 | 0 | 2.70 | 0.00 | 0 |
| down_050 | HIST-RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 4.22 | 0 | 0.52 | 0.00 | 0 |
| down_050 | LQG | 120 | 0 | 0.00 | [0.0, 3.0] | 3.98 | 0 | 5.08 | 0.00 | 0 |
| down_050 | POL | 120 | 0 | 0.00 | [0.0, 3.0] | 3.43 | 0 | 0.01 | 0.00 | 0 |
| down_050 | RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 4.84 | 0 | 0.03 | 0.00 | 0 |
| down_050 | RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 5.04 | 0 | 0.00 | – | 0 |
| down_050 | RH-CE | 48 | 0 | 0.00 | [0.0, 7.4] | 3.19 | 0 | 0.00 | – | 48 |
| down_050 | V1 | 120 | 0 | 0.00 | [0.0, 3.0] | 3.18 | 0 | 21.52 | 0.00 | 0 |
| up_030 | CC-LQG | 120 | 0 | 0.00 | [0.0, 3.0] | 8.90 | 0 | 0.00 | – | 0 |
| up_030 | FUS-RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 9.77 | 0 | 0.00 | – | 0 |
| up_030 | FUS-RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 9.57 | 0 | 0.00 | – | 0 |
| up_030 | HFB | 120 | 0 | 0.00 | [0.0, 3.0] | 10.62 | 0 | 0.00 | – | 0 |
| up_030 | HIST-RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 7.43 | 0 | 0.00 | – | 0 |
| up_030 | HIST-RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 7.89 | 0 | 0.00 | – | 0 |
| up_030 | LQG | 120 | 0 | 0.00 | [0.0, 3.0] | 8.07 | 0 | 0.00 | – | 0 |
| up_030 | POL | 120 | 0 | 0.00 | [0.0, 3.0] | 9.20 | 0 | 0.00 | – | 0 |
| up_030 | RCP | 120 | 0 | 0.00 | [0.0, 3.0] | 5.84 | 0 | 0.00 | – | 0 |
| up_030 | RCP@v2 | 120 | 0 | 0.00 | [0.0, 3.0] | 8.61 | 0 | 0.00 | – | 0 |
| up_030 | RH-CE | 48 | 0 | 0.00 | [0.0, 7.4] | 8.89 | 0 | 0.00 | – | 48 |
| up_030 | V1 | 120 | 0 | 0.00 | [0.0, 3.0] | 8.72 | 0 | 0.17 | 0.00 | 0 |


All scenarios pooled:

| navigator | n | fail | q05 |
|---|---|---|---|
| CC-LQG | 360 | 0 | 4.26 |
| FUS-RCP | 360 | 0 | 5.13 |
| FUS-RCP@v2 | 360 | 1 | 4.72 |
| HFB | 360 | 0 | 4.61 |
| HIST-RCP | 360 | 0 | 4.65 |
| HIST-RCP@v2 | 360 | 0 | 4.94 |
| LQG | 360 | 0 | 4.15 |
| POL | 360 | 0 | 3.82 |
| RCP | 360 | 0 | 5.16 |
| RCP@v2 | 360 | 0 | 5.29 |
| RH-CE | 144 | 0 | 3.35 |
| V1 | 360 | 0 | 0.82 |


Member-level sign tests, runs k < 4, so that RH-CE (4 runs per member) is included; pooled over the scenarios (36 independent members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs LQG | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs HFB | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs POL | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |


... scenario down_040 (12 members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs LQG | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs HFB | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs POL | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |


... scenario down_050 (12 members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs LQG | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs HFB | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs POL | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |


... scenario up_030 (12 members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs LQG | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs HFB | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs POL | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |


Member-level sign tests, all runs (RH-CE has only k < 4 and is left out); pooled over the scenarios (36 independent members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs LQG | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs HFB | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs POL | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 144 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 360 | 0 | 1 | 36 | 1 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 360 | 0 | 0 | 36 | 0 | 0 | 1.000 |


... scenario down_040 (12 members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs LQG | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs HFB | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs POL | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 120 | 0 | 1 | 12 | 1 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |


... scenario down_050 (12 members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs LQG | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs HFB | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs POL | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |


... scenario up_030 (12 members):

| comparison | runs | fail_a | fail_b | units | units_a_better | units_a_worse | p_sign |
|---|---|---|---|---|---|---|---|
| RCP vs V1 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs LQG | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs HFB | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs POL | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs CC-LQG | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RH-CE | 48 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs RCP | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs RCP | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| RCP vs RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| FUS-RCP vs FUS-RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |
| HIST-RCP vs HIST-RCP@v2 | 120 | 0 | 0 | 12 | 0 | 0 | 1.000 |


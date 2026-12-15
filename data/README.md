# Input data

Only the files the experiments read are bundled in this repository (about 6.6 MB); their SHA-256
checksums are in `bundled_manifest.json` and are verified by `python scripts/download_data.py`
(run automatically by `scripts/setup_env.sh`). Bundling guarantees that every run uses exactly the
same chart edition and survey files, without network access to the data providers.

| File | Source | Licence |
|---|---|---|
| `ienc/U37UM155/x/ENC_ROOT/U37UM155/U37UM155.000` (+ update `.001`, catalogue, README) | U.S. Army Corps of Engineers Inland Electronic Navigational Chart (S-57) cell U37UM155, Upper Mississippi River (St. Louis harbour), edition 102, update 1, issue date 2026-12-01; https://ienccloud.us | U.S. Government work, public domain |
| `usgs_stl_2024/.../site-34_MississippiRiver_I-55_2024-05_DA-velocity.csv` (+ FGDC metadata) | USGS data release: bathymetry and velocity at highway bridges, St. Louis, May 2024, doi:10.5066/P14QYF7K (site 34, I-55 / Poplar Street bridge) | U.S. Government work, public domain |
| `usgs_stl_2020/site34/site-34_MississippiRiver_I-55_2020-08_DA-velocity.csv` (+ FGDC metadata) | USGS data release, August 2020, doi:10.5066/P9F04JC5 (site 34) | U.S. Government work, public domain |

The chart is used as published, for research only; it is **not** to be used for navigation.

Full archives (bathymetry, the Vicksburg cell U37LM425 for a later second site) can be downloaded
with `python scripts/download_data.py --download` (needs internet access; the IENC service may by
then serve a newer chart edition, which the script reports).

"""v2 data preparation: the May 2016 USGS ADCP survey at the I-55 (Poplar Street) bridge.

The 2016 release (Huizinga 2017, doi:10.5066/F71C1VCC; ScienceBase item 5942f801e4b0764e6c65fed7)
stores the depth-averaged velocities with two extra leading columns (timestamp, file name) and
different header names than the 2020/2024 releases. This script writes the same values in the
2020/2024 column layout under the name the v1 site loader searches for (*DA-velocity.csv).
The original file is bundled; with --download it is fetched again from ScienceBase first.

Usage: python scripts/v2_prepare_data.py [--download]
"""
import argparse
import csv
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
D = ROOT / "data" / "usgs_stl_2016" / "site34"
ORIG = D / "site-34_MississippiRiver_I-55_DA-velocity_May2016.csv"
CONV = D / "site-34_MississippiRiver_I-55_2016-05_DA-velocity.csv"
URL = ("https://www.sciencebase.gov/catalog/file/get/5942f801e4b0764e6c65fed7"
       "?name=site-34_MississippiRiver_I-55_DA-velocity_2016-05.zip")
HDR = ["UTM Easting (WGS84), in meters", "UTM Northing (WGS84), in meters", "Distance, in meters",
       "EastDAV_cms_dpthrng_0_to_Infm", "NorthDAV_cms_dpthrng_0_to_Infm", "Velocity magnitude, in cm/s",
       "Velocity direction, in deg. from true north"]


def download():
    D.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(URL, timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if name.endswith(".csv") or name.endswith(".xml"):
                if "/" in name or ".." in name:
                    raise ValueError(f"unexpected member {name}")
                target = D / name
                if target.exists():
                    print(f"exists, not overwritten: {target.relative_to(ROOT)}")
                    continue
                target.write_bytes(z.read(name))
                print(f"wrote {target.relative_to(ROOT)}")


def convert():
    with open(ORIG, newline="") as f, open(CONV, "w", newline="") as g:
        r, w = csv.reader(f), csv.writer(g)
        h = next(r)
        if not (h[2].startswith("UTM_East") and h[8].startswith("Vel_dir")):
            raise ValueError(f"unexpected header {h}")
        w.writerow(HDR)
        n = 0
        for row in r:
            if row:
                w.writerow(row[2:9])
                n += 1
    print(f"wrote {CONV.relative_to(ROOT)} ({n} rows)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--download", action="store_true")
    a = ap.parse_args()
    if a.download or not ORIG.exists():
        download()
    convert()
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Verify (default) or download the public input data of this study.

Default (no network needed): verify the bundled input files against data/bundled_manifest.json
(SHA-256). This is what scripts/setup_env.sh runs; it exits with status 1 if a file is missing or
altered.

--download: fetch the full public archives into data/ (idempotent; needs internet access):
  - USACE Inland ENC (S-57) cells, https://ienccloud.us  (public domain)
      U37UM155: Upper Mississippi (St. Louis harbour bridges)       [bundled cell: edition 102, update 1]
      U37LM425: Lower Mississippi (Vicksburg I-20 / US-80 bridges)   [not used by the current experiments]
  - USGS bathymetry + depth-averaged ADCP velocity at St. Louis highway bridges (public domain)
      2024-05 release doi:10.5066/P14QYF7K (ScienceBase 69f22b7cb66b010e8bec5be4), site 34 (I-55)
      2020-08 release doi:10.5066/P9F04JC5 (ScienceBase 621d5511d34ee0c6b3891314), site 34 (I-55)
  The IENC service publishes new chart editions over time; downloaded files that differ from the
  bundled ones are reported but never overwrite them.
Usage:  python scripts/download_data.py [--download] [--root <repo_root>]
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

IENC = {
    "U37UM155": "https://ienccloud.us/ienc/products/files/u37/ienc_s57/U37UM155.zip",
    "U37LM425": "https://ienccloud.us/ienc/products/files/u37/ienc_s57/U37LM425.zip",
}
SB = "https://www.sciencebase.gov/catalog/item/{}?format=json"
USGS = [
    ("usgs_stl_2024", "69f22b7cb66b010e8bec5be4", "site-34_MississippiRiver_I-55_2024-05.zip", "site34"),
    ("usgs_stl_2020", "621d5511d34ee0c6b3891314", "site-34_MississippiRiver_I-55_2020-08.zip", "site34"),
]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify(root: Path) -> bool:
    man = json.loads((root / "data" / "bundled_manifest.json").read_text(encoding="utf-8"))
    ok = True
    for rel, meta in man.items():
        p = root / rel
        if not p.exists():
            print(f"MISSING  {rel}")
            ok = False
        elif sha256(p) != meta["sha256"]:
            print(f"ALTERED  {rel}  (sha256 differs from data/bundled_manifest.json)")
            ok = False
        else:
            print(f"ok       {rel}")
    return ok


def fetch(url, dest, tries=4):
    dest.parent.mkdir(parents=True, exist_ok=True)
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-data-client"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                f.write(r.read())
            if dest.stat().st_size > 1000:
                return
        except Exception as e:  # noqa: BLE001
            print(f"  retry {k + 1}: {e}")
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"download failed: {url}")


def _extract(z: Path, dest: Path, bundled: dict, root: Path):
    """Extract an archive without overwriting bundled files that differ (reported instead)."""
    with zipfile.ZipFile(z) as zf:
        for info in zf.infolist():
            target = dest / info.filename
            rel = target.relative_to(root).as_posix()
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            data = zf.read(info)
            if rel in bundled and hashlib.sha256(data).hexdigest() != bundled[rel]["sha256"]:
                print(f"  NOTE: {rel} in the downloaded archive differs from the bundled file "
                      f"(newer edition?); the bundled file is kept")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def download(root: Path):
    data = root / "data"
    bundled = json.loads((data / "bundled_manifest.json").read_text(encoding="utf-8"))
    manifest = {}
    for cell, url in IENC.items():
        z = data / "ienc" / cell / "raw" / f"{cell}.zip"
        if not z.exists():
            print("downloading", cell)
            fetch(url, z)
        _extract(z, data / "ienc" / cell / "x", bundled, root)
        manifest[z.relative_to(data).as_posix()] = sha256(z)
    for folder, item, fname, sub in USGS:
        z = data / folder / "raw" / fname
        if not z.exists():
            meta = json.loads(urllib.request.urlopen(SB.format(item), timeout=60).read())
            url = next(f["url"] for f in meta["files"] if f["name"] == fname)
            print("downloading", fname)
            fetch(url, z)
        _extract(z, data / folder / sub, bundled, root)
        manifest[z.relative_to(data).as_posix()] = sha256(z)
    (data / "MANIFEST.json").write_text(json.dumps(manifest, indent=1))
    print("done; checksums of the downloaded archives in data/MANIFEST.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).absolute().parents[1]))
    ap.add_argument("--download", action="store_true", help="download the full public archives")
    a = ap.parse_args()
    root = Path(a.root)
    if a.download:
        download(root)
    if not verify(root):
        print("Bundled input data missing or altered: re-clone the repository or run "
              "'git checkout -- data' (see data/README.md).")
        sys.exit(1)
    print("bundled input data verified")


if __name__ == "__main__":
    main()

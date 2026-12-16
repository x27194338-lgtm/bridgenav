"""Build the manuscript: copy generated figures and results_macros.tex from a v2 summary folder
into paper/, then compile with pdflatex + bibtex (MiKTeX/TeX Live).

Usage: python scripts/build_paper.py [--summary results/v2/summary] [--no-compile]
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
PAPER = ROOT / "paper"


def run(cmd):
    r = subprocess.run(cmd, cwd=PAPER, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", default="results/v2/summary")
    ap.add_argument("--no-compile", action="store_true")
    a = ap.parse_args()
    summ = ROOT / a.summary
    figs = PAPER / "figures"
    figs.mkdir(exist_ok=True)
    n = 0
    for f in summ.glob("*.pdf"):
        shutil.copy2(f, figs / f.name)
        n += 1
    mac = summ / "results_macros.tex"
    if mac.exists():
        shutil.copy2(mac, PAPER / "results_macros.tex")
    print(f"copied {n} figures and {'macros' if mac.exists() else 'NO macros'} from {summ}")
    if a.no_compile:
        return 0
    for ext in ("aux", "bbl", "blg", "out", "toc"):
        f = PAPER / f"main.{ext}"
        if f.exists():
            f.unlink()
    steps = [["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"], ["bibtex", "main"],
             ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
             ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"]]
    for cmd in steps:
        code, out = run(cmd)
        if code != 0 and cmd[0] == "pdflatex":
            print(out[-3000:])
            print(f"FAILED: {' '.join(cmd)}")
            return 1
    log = (PAPER / "main.log").read_text(encoding="utf-8", errors="replace")
    undef = sorted(set(re.findall(r"(?:Reference|Citation) `([^']+)' .*undefined", log)))
    pending = len(re.findall(r"Figure pending", (PAPER / "main.log").read_text(encoding="utf-8", errors="replace")))
    pages = re.findall(r"Output written on main\.pdf \((\d+) pages", log)
    print(f"main.pdf: {pages[-1] if pages else '?'} pages; undefined refs/cites: {undef or 'none'}")
    qq = re.findall(r"\\textbf\{\?\?\}", (PAPER / "results_macros.tex").read_text(encoding="utf-8")) if (PAPER / "results_macros.tex").exists() else []
    print(f"macros still missing: {len(qq)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

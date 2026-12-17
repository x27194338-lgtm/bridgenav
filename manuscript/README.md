# Manuscript workspace (Markdown)

The evolving paper and its evidence, kept in Markdown while the research moves; the LaTeX manuscript
(`paper/`) is the typeset version and is updated from here when the content settles.

| file | what it holds | how it changes |
|---|---|---|
| [paper.md](paper.md) | the paper itself: thesis, title, abstract, contributions, and each section as an argument with its evidence and open points | rewritten as findings settle |
| [findings.md](findings.md) | numbered findings (F1, F2, …): statement, evidence with numbers and sources, status, what would change it | appended and re-graded; never silently edited |
| [literature.md](literature.md) | the literature map: themes, verified references, how we position against each | grows with each search |
| [experiments.md](experiments.md) | registry: completed experiments, local studies, planned server experiments (on hold) with configs and cost | updated per experiment |

Status labels used throughout:
- **established**: full-scale evidence, statistically supported
- **provisional**: local or analytic evidence, awaiting full-scale confirmation
- **refuted**: contradicted by evidence (kept, with the evidence)
- **open**: question without evidence yet

Records that this workspace builds on (not duplicated here):
- `notes/v2_results_analysis.md`: full V2 results, analysed (commit `9ce131d`)
- `notes/v2_literature_reassessment.md`: positioning against Zuo 2026, REVISE, Wang 2025
- `notes/v2_research_log.md`: the chronological research log
- `notes/v2_review.md`: the critical review before the V2 runs

Rules: every number traces to a script and a results file; references are verified (DOI) before they are
cited; server experiments are on hold until the user starts them.

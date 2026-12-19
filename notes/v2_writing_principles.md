# Writing principles for the RCP rewrite (adapted from HKUSTDial/Supervisor-Skills, read 2026-12-19)

Sources read: handbook-en/03_Paper_Writing 3.1, 3.2, 3.3, 3.5; skills tech-paper-template (SKILL, thinking-template,
consistency-checks, paper-types), intro-drafter (SKILL, flowchart, contribution-patterns, running-example,
evidence-discipline, prose-delivery), paper-writer (SKILL, section-guidance, section-conventions,
verification-checklist), paper-polish (SKILL, ai-tone-guardrails, academic-phrasebank), pre-submission-reviewer
(SKILL, logic-and-structure, forbidden-patterns, section-guides, grammar-rules, latex-rules).

## Logic chain (tech-paper-template; every arrow must hold)
Background + running example -> limitations (<=3, "prior work X does not handle Y") -> problem essence, hard
constraints, key idea (one quotable sentence) -> challenges (<=3, arise from implementing the key idea; challenges of
the PROBLEM, not of the method) -> one method component per challenge -> 3-4 contributions, each mapped to a section.
Checks: limitations->key idea; key idea->challenges; challenges->modules (1:1); modules->contributions->evidence.
Paper type: Technique paper (new method, known problem) with a problem-characterisation element.

## Introduction (six paragraphs, no labels in the prose)
1 scenario + running example (real; failure-revealing); 2 limitations of existing approaches, condensed, fair;
3 problem essence + hard constraints + key idea; 4 challenges (<=3) and why naive extensions fail; 5 solution overview
mapped to challenges, with section references; 6 contributions (3-4, specific, section-mapped, no "extensive
experiments"). Results sentence with concrete numbers. Write own ideas; others' work belongs in Related Work.

## Running example
Same scene throughout (GMS, D = 3L, +0.8U, Fig 1): intro failure case -> problem/method walkthrough (Fig 4) ->
case study in results (Fig 7) -> discussion/conclusion closing reference.

## Sections
- Related work: 2-4 themes, each = line of work + representative works + one closing sentence on the specific
  limitation this paper addresses. No catalogue, no "many works have explored". Fair to prior work.
- Problem formulation: words first, then formal definition, then the example.
- Method: overview paragraph (framework, pipeline, components) mirroring the intro; then one subsection per component:
  purpose (which challenge), mechanism, running example, practical considerations. Strongest novelty first. Do not
  spend space on known techniques. Symbols defined once, never reused for two things.
- Experiments: purpose/questions first; datasets/scenes; metrics; baselines (no obvious one missing); past tense.
  Overall comparison first, then ablation (All, -A, -B), then analysis/case study. Describe, then interpret; state
  what each experiment shows and why. Results report observations; interpretation is bridged sparingly.
- Discussion: mechanism (why), connection to prior work, specific limits, implications. Hedging belongs here.
  Not a re-narration of Results.
- Conclusion: answers the introduction; contribution, decisive finding, boundary; no section-by-section recap; no new
  material; present perfect; 1-2 paragraphs + concrete next steps.
- Abstract: problem+significance; gap; challenge; method (key components); results with numbers; significance.
  No citations, no undefined acronyms, no superlatives; JMSE limit ~200 words. Written last.
- A finding appears in at most three sections.

## Paragraph and sentence discipline
Leading text for every section and subsection (goal, structure, link back). Every paragraph: topic sentence first,
one topic, 3-8 sentences, <= ~10 lines, closing sentence concludes or bridges; no two-sentence orphan paragraphs.
Every sentence has a purpose; consecutive sentences connect; every claim has evidence; every criticism has grounds.
One idea per sentence; split long sentences ("Specifically, ..."). Active voice where the agent matters.
Tense: method present; experiments past; prior work past/present; conclusion present perfect.
Overall-to-detail at every level. Self-contained: define every abbreviation and symbol at first use.

## Banned / suspect (AI tone, inflation)
No em-dashes ("---") in the body. Avoid: innovative, pioneering, novel (sparingly), superior, surpass, excel,
remarkable, unprecedented, breakthrough, notably, yet (connective), yielding, encompass, reveal, underscore, highlight
(as -ing tail), stems from, impede, rigid, leverage, pivotal, crucial, delve, intricate, landscape, testament,
paves the way, holistic, robust (unless statistical), seamless; "not only ... but also"; forced triads; shallow -ing
tails; synonym cycling; copula avoidance (serves as, stands as); "it is worth noting"; "in order to"; "due to the fact".
Logical punctuation outside quotes. Claim strength = evidence strength (show/demonstrate only for solid evidence;
suggest/indicate for open; may for speculation). No "first" without check; no "solves".

## Evidence discipline (binding)
No new numbers, mechanisms, scenarios, or citations beyond the existing manuscript and the project records. Numbers in
prose must come from the current (audited) manuscript text, tables, macros or the evidence notes. Prefer fewer numbers
in prose: the table carries the numbers, the sentence carries the finding.

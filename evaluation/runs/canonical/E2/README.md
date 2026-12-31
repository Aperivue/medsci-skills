# E2, first run of the LLM reviewer (June 2026): do not cite its detection count

**The count in this folder (11 of 27) does not show what a language model misses.** The files are kept unchanged as
the record of that run. Later repeat runs supersede it.

- **Cut-off answers.** The run allowed 1,500 output tokens per answer, and 22 of the 27 responses end mid-sentence.
- **Defects the reviewer could not see.** Seven of the 27 defects sit in code or bibliography files and are not visible in
  the manuscript text.

In October 2026 the 20 defects visible in the text were sent again, with a limit of 8,000 output tokens. Human raters labelled
all 20 as identified in both repeat runs. The reason the model gave matched the detector's own rule in 4 and 5 of
them.

The repeat runs, every response, the truncation check and the rating protocol are in the public evaluation record:
[10.5281/zenodo.23559017](https://doi.org/10.5281/zenodo.23559017) (`evidence_r1/E2/` and `evidence_r1/E3/`).

This affects `metrics.csv`, `ablation_by_family.csv` and `qc/`. The results of the deterministic detectors are in
[`../E1/`](../E1/) and do not depend on this run.

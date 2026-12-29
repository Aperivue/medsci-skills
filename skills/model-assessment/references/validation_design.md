# Validation-design reference (model-assessment, Part A)

Load-on-demand backbone for Phases 2–7 — the leakage taxonomy, the internal-vs-external
tier ladder, comparator design, run variance, test-set sizing, and the reporting map. Anchored
to **Kapoor & Narayanan** (*Patterns* 2023, leakage taxonomy), **Varoquaux & Cheplygina**
(*npj Digital Medicine* 2022, medical-imaging ML failure modes), **Metrics Reloaded**
(Maier-Hein & Reinke et al., *Nature Methods* 2024), **CLAIM 2024**, **TRIPOD+AI** (*BMJ* 2024),
and **STARD-AI** (*Nature Medicine* 2025). It explains *what to check and advise*; the patient-disjointness
verdict is proven by `scripts/check_split_leakage.py`, not by this prose.

## 1. The data-leakage taxonomy

Leakage = any information about a test case that could influence training. Organise the audit by
the three Kapoor-Narayanan (*Patterns* 2023) categories; the deterministic gate covers only the
first row.

| Category (Kapoor-Narayanan) | Imaging-specific leak | How it inflates the metric | How to catch |
|---|---|---|---|
| **No clean train/test separation** | **Patient-level overlap** — the same patient's images straddle train and test | Model memorises patient anatomy, not pathology | `check_split_leakage.py` → `PATIENT_OVERLAP` (set arithmetic on IDs) |
| ″ | **Near-duplicate / repeated-acquisition** — repeat scans, follow-ups, augmented copies, overlapping patches of one volume across splits | Test cases are not independent of training | Split on the **patient**, not the image/slice/series; dedup by patient before partitioning |
| ″ | **Preprocessing-before-split** — normalisation stats, intensity windowing, resampling, feature selection, ComBat harmonisation, or foundation-model embeddings fit on the **whole cohort** | Test statistics bleed into the training pipeline | Fit every transform on the **training fold only**; the test set is touched only at scoring time |
| ″ | **Temporal leakage** — a random split where future and past coexist, under a prognostic/surveillance claim | Model peeks at later-era data | Use a **temporal split** (train on earlier, test on later) when the claim is temporal |
| **Illegitimate features** | **Site / scanner / burned-in-label shortcut** — the model keys on acquisition site, vendor signature, a laterality token, or a body-part marker rather than the finding | Discrimination collapses off-site | Standalone confound check (shortcut-learning, Geirhos et al. *Nat Mach Intell* 2020; DeGrave et al. *Nat Mach Intell* 2021; Zech et al. *PLOS Med* 2018); subgroup-by-site slice |
| **Test set ≠ population of interest** | **Spectrum / selection bias** — test cases curated, enriched, or selected on an optional modality | Reported accuracy does not transfer to deployment | Confirm the test set reflects the intended-use population; see §2 / §6 |

The decisive question to ask of every preprocessing and selection step: **could any value used in
training have been computed only with knowledge of a test case?** If yes, it is leakage even when
the split table itself looks disjoint.

### Tuning-on-test (the test set must be touched once)
Architecture search, hyperparameter sweeps, early-stopping, **and operating-point / threshold
selection** that read the test set are all forms of the first category — the test set has become a
development set, and the headline metric is optimistic. Fix the threshold and select the model on
the **training/validation folds**, then evaluate the frozen model on the test set exactly once.
"Developed with external validation" where the single external set was also used for tuning is no
longer external validation (§2).

## 2. Internal vs genuine external validation

Classify the evidence honestly and let the tier cap the claim. Cross-validation and bootstrap are
development-time **optimism corrections** (apparent-performance debiasing), **not** external
validation — this is the long-standing TRIPOD / prediction-model distinction (Collins et al.,
TRIPOD 2015; TRIPOD+AI, *BMJ* 2024).

```
apparent (train=test, never sufficient)
  → internal random split
    → k-fold cross-validation / bootstrap   ← still internal (optimism correction)
      → temporal split (later era held out)
        → geographic / external (different site, scanner, vendor)
          → multi-site / prospective external      ← retrospective evidence ends here
            → silent / shadow deployment            ┐
              → prospective comparative (impact) RCT  ├ early clinical evaluation + use
                → live deployment + monitoring        ┘  (DECIDE-AI; see §2b)
```

- A **generalisability or deployment-readiness** claim needs at least a genuine external tier
  (different site/scanner/vendor), not an internal split.
- Single-centre external validation supports a narrower claim than multi-site; say which.
- Reusing the external set for any tuning demotes it back to internal — flag the contradiction.
- A **clinical-use, workflow-impact, or patient-outcome** claim needs the prospective tiers
  in §2b (silent trial → impact study), not retrospective external accuracy.

## 2b. Beyond retrospective external — prospective evaluation & deployment monitoring

Retrospective external validation establishes that accuracy transfers; it does **not**
establish that the model is safe and useful *in the clinical workflow*. That is a separate,
higher tier the lane previously stopped short of. Design it explicitly when the claim is
clinical use, not just discrimination:

- **Silent / shadow deployment.** The model runs on live prospective cases without acting on
  care; compare its outputs to the real-time reference and to clinician decisions. Catches
  prospective performance drop, input/workflow mismatch, and edge-case failures before any
  patient is affected. Pre-specify the prospective performance and calibration targets.
- **Prospective comparative (impact) study / RCT.** To claim a workflow or patient-outcome
  benefit, randomise or prospectively compare the AI-assisted pathway against standard care
  on a **clinical** endpoint (time-to-diagnosis, recall rate, downstream outcome), not just
  standalone accuracy. This is the top of the evidence hierarchy for clinical AI.
- **Post-deployment monitoring.** A deployed model is not a finished artifact: pre-specify a
  monitoring plan for **performance drift, dataset / population shift, and calibration
  drift** over time, with trigger thresholds for recalibration or withdrawal, and an audit of
  subgroup performance over time (equity does not hold automatically post-deployment).

**Reporting.** Early-stage live evaluation of decision-support AI is reported against
**DECIDE-AI** (Stage 1–2a, early clinical evaluation); full prospective trials against
**CONSORT-AI / SPIRIT-AI**. Route via `/check-reporting` (Phase 7). State which tier the
study reaches and scope the claim to it — a retrospective external study must not claim
deployment readiness, monitoring adequacy, or clinical-outcome benefit.

## 2c. The operating point at a new site

A model can keep its AUROC at a new hospital and still behave differently there. AUROC measures ranking; sensitivity,
specificity and the flag rate also depend on where the scores fall relative to the threshold, and a change of scanner,
reconstruction or processing software can move them. Two published cases:

- A commercial mammography AI at its prespecified threshold recalled 48.3% of women at a new UK site, and 13.0% with
  locally set thresholds. It needed one threshold per mammography software version, because an upgrade during the study
  had raised recall about threefold (de Vries et al., *Radiol Artif Intell* 2023, doi:10.1148/ryai.220146).
- Across mammography scanners and pathology sites, ROC-AUC held while sensitivity and specificity at a fixed threshold
  shifted (Roschewitz et al., *Nat Commun* 2023, doi:10.1038/s41467-023-42396-y).

Not every fall in sensitivity is a threshold problem. On the same 300 low-dose CT examinations, a nodule AI's
sensitivity for calling a scan positive for a noncalcified solid or part-solid nodule was 77.5% on a medium-soft kernel
and 31.5% on a sharp one, although it detected the reference nodules about as often (87.4% and 82.0%): the sharp kernel
mainly changed how it classified them (Mao et al., *Eur Radiol* 2026, doi:10.1007/s00330-025-11949-8). Moving a
threshold would not address that, so look at the errors before choosing a remedy.

**Plan and report it in this order.**

1. **The transported threshold first.** Fix the threshold on development data, write down its value and the rule that
   chose it, and apply it unchanged at every external site. This is the external validation result. A threshold chosen
   on the external cases, such as the Youden point of the external ROC curve, is exploratory (STARD-AI item 15c).
2. **Then, if useful, the locally set threshold, as a second result with its own name.** It answers another question:
   how the model performs after a site adjusts it. Set it on local cases that are **not** in the evaluation set, ideally
   an earlier consecutive period with evaluation on the later one. Report the rule (target sensitivity, specificity or
   flag rate), the number of cases and of positives used, their dates, and results both before and after.
3. **Say what was changed.** Moving the threshold, recalibrating the probabilities and updating the weights are three
   different interventions. After a weight update it is a new model, and it needs evaluation cases that neither the
   update nor any choice used. One example: at each of three centres, one time-ordered series was used to refine the
   model and a separate one to test it; hard cases from earlier test cohorts were also used, so those cohorts can no longer
   test the updated model (Zhou et al., *Nat Med* 2026, doi:10.1038/s41591-026-04656-4).

**A locally set threshold is itself an estimate.** If it is placed where 90% of the local positives are flagged, the
true sensitivity at that threshold still varies with the number of positives: the central 95% range is about 0.73-0.96
with 30 positives, 0.82-0.94 with 100 and 0.87-0.93 with 400 (order statistics of independent, continuous scores). An
interval computed on the evaluation set describes that one threshold; it does not include this variation. Methods that
align score distributions without labels exist, but the one in Roschewitz et al. assumes a similar prevalence at both
sites and does not repair ranking.

**Read the pattern before explaining it.**

| At the new site | Consistent with | Next step |
|---|---|---|
| AUROC similar, sensitivity and specificity moved in opposite directions | scores shifted relative to the threshold | score distributions by class, scanner and software version; then step 2 |
| AUROC lower | poorer ranking, or a harder or narrower case mix | severity and alternative diagnoses by site; a new threshold cannot restore ranking |
| AUROC and sensitivity / specificity similar, PPV different | a different prevalence | report PPV and NPV at the prevalence of intended use |

These are leads, not proof: case mix, the reference standard and sampling error can produce the same patterns.

**Report per site, not only pooled:** cases, positives and how cases were sampled; scanner, protocol and software
versions; cases with **no usable AI output**, with the reason; the threshold and its source; sensitivity, specificity
and flag rate with 95% CIs; AUROC; calibration when a probability is used. Describe how each site differs from the
development data (STARD-AI item 29).

**Cases with no output stay in the count.** Decide in advance how they count, matching what would happen in practice (for
example, read without AI), and report them by reference-standard result. Leaving them out is likely to bias the estimates.
A useful sensitivity analysis counts them once as positive and once as negative, an option the FDA describes for equivocal
results, noting that it may not suit every study (*Statistical Guidance on Reporting Results from Studies Evaluating
Diagnostic Tests*, 2007); it is applied here to missing output by analogy. STARD-AI asks for
indeterminate results in item 19 and missing results in item 20.

Code for the per-site table, and for predictive values at another prevalence, is in `/analyze-stats`
`diagnostic_accuracy.md`.

## 3. Comparator design

A standalone metric rarely answers the clinical question; decide what the model is measured
*against*, evaluated on the **same** test set. CLAIM 2024 and TRIPOD+AI both ask for comparison to
current practice / an existing model.

| Comparator | When | Hand-off |
|---|---|---|
| **Clinical / no-model baseline** | "does the model beat current standard of care?" | — |
| **Incremental value over an existing score** | model added on top of an established risk score / radiologist read | → `/analyze-stats` `incremental_value.md`: likelihood-ratio (or Wald) test of the new term in the development data; ΔC with a paired CI as the effect size (DeLong only for models frozen before a held-out evaluation, never as the test of nested models fitted on the same data); NRI only categorical, pre-specified, by events and non-events; net benefit preferred |
| **Reader comparison (standalone or AI-assisted)** | model vs / with radiologists | rubric, reader panel, inter-rater design → `/design-ai-benchmarking` |

Name whether the claim is **standalone** (model alone) or **assistive** (clinician + model); they
need different comparators and different reporting.

## 4. Test-set uncertainty vs multi-seed variance

Two different quantities, not interchangeable:

- **Test-set sampling uncertainty** — how far the test-set estimate could be from the model's true
  performance. It comes from resampling the test **patients** (patient-level bootstrap 95% CI) and
  is the headline uncertainty. A point estimate without it, presented as if exact, is a reporting
  defect.
- **Seed variance** — deep-model metrics move with the random seed (initialisation, data order,
  augmentation), and some GPU ops are non-deterministic even with cuDNN deterministic flags set
  (Varoquaux & Cheplygina, *npj Digit Med* 2022; Kapoor & Narayanan 2023). This is training-run
  variability and is usually smaller than the sampling uncertainty (Bouthillier et al.,
  *MLSys* 2021). Report it **separately**, as an SD over ≥ 5 runs, when the claim is about the
  training recipe or compares methods; three runs give a very imprecise SD (95% CI about 0.5-6 x
  the observed SD; with five runs about 0.6-2.9 x). Never present a seed SD as the CI of the headline: "AUROC 0.91 ± 0.01 (3 seeds)" understates an uncertainty that, with
  60 positive test cases, is about ±0.04. For a frozen vendor or open-weights model there is no
  retraining to vary; fix and report the inference seed and the determinism caveat.

## 4b. The configuration actually run

What a metric table does not show:

- **Departures from the reference configuration or the plan.** A tool's defaults vary by version
  and preset, so tie each result to the tool version and resolved configuration that produced it,
  and record where that departs from the plan. For cross-validation, report obtained versus
  planned out-of-fold predictions by unique case (and repeat); for an internal hold-out, report
  eligible versus evaluated cases.
- **A different inference configuration across cohorts.** When the same frozen system is
  evaluated on several held-out cohorts, use the same pre-specified inference configuration
  (test-time augmentation, ensemble, threshold, post-processing, resampling) across all of them;
  otherwise the change in
  performance also carries the configuration difference. Holding it fixed removes that one
  explanation; sampling variation, case mix and the reference procedure can still contribute.
  Retain out-of-fold predictions for the cross-validated estimate; if the external estimate uses
  a different fitted model or ensemble, the gap cannot be attributed solely to domain shift. A
  configuration difference found after the fact is recorded (when, why, which cohort, and as a
  deviation if it departs from the plan), and for the metrics that setting can affect the
  cohort's performance difference is reported as confounded with configuration.

## 5. Test-set sizing

Check **events per class in the test set**, not the cohort total. A metric computed on a sparse
positive set has a confidence interval spanning much of the usable range, so a headline AUROC /
sensitivity can be statistically uninformative even when the cohort is large.

- Size the test set for the **CI width** of the headline metric and for **per-subgroup** estimates
  you intend to report.
- **Calibration** in particular is data-hungry — prediction-model validation guidance uses a rule
  of thumb of roughly ≥ 100 events and ≥ 100 non-events before a reliability assessment is stable
  (treat as a rule of thumb, not a hard cutoff; confirm for the specific design).
- Hand the formal calculation (diagnostic-accuracy precision, AUC precision, agreement, calibration
  sample size) to `/calc-sample-size`.

Metric **selection** (Dice + boundary metric; AUROC + AUPRC under imbalance; FROC/mAP with the IoU
criterion) is owned by Part B (`references/metric_guide.md`, anchored to Metrics
Reloaded); Part A only checks that the chosen metric is task- and prevalence-correct.

## 6. Reporting-guideline fit

Map the study to its standard via `/check-reporting`, and **name the instrument you used** (with
CONSORT-AI or SPIRIT-AI, also the base CONSORT or SPIRIT), citing each at its actual maturity (published guideline vs protocol-stage), never
beyond it. The four standards below are cross-checked against the repository's `check-reporting`
verified checklists.

| Study framing | Primary standard (extension) | Base instrument | Risk of bias |
|---|---|---|---|
| Diagnostic / triage **imaging-AI** study (standalone or assistive) | **CLAIM 2024** update (Tejani et al., *Radiology: AI* 2024) | CLAIM 2020 (Mongan, Moy, Kahn, *Radiology: AI* 2020) | PROBAST+AI |
| **Prediction model** (diagnostic or prognostic; regression or ML) | **TRIPOD+AI** (Collins, Moons et al., *BMJ* 2024) | TRIPOD 2015 (Collins, Reitsma, Altman, Moons) | **PROBAST+AI** (Moons et al., *BMJ* 2025; replaces PROBAST-2019) on base PROBAST (Wolff et al., *Ann Intern Med* 2019) |
| **Diagnostic accuracy** study (index test vs reference standard; sens/spec) | **STARD-AI** (Sounderajah et al., *Nature Medicine* 2025) | STARD 2015 (Bossuyt et al., *BMJ* 2015) | QUADAS-2 / QUADAS-C |

Tie the partition, leakage controls, validation tier, comparator, run variance, and test-set sizing
above to the specific items these standards request (data partition, sample size, model evaluation,
comparison to current practice, reproducibility).

## Hand-offs
- Patient-disjointness proof → `scripts/check_split_leakage.py` (Phase 2, run first).
- Test-set / event sizing → `/calc-sample-size`.
- Reader-comparison rubric + inter-rater design → `/design-ai-benchmarking`.
- Per-case metric computation + reporting gate → Part B (Phases 8–9) → `/analyze-stats`.
- Item-by-item compliance → `/check-reporting`; Methods write-up → `/write-paper`; reviewer-side
  audit of the finished draft → `/self-review` (MD0–MD11 `model_development.md` probe).

## Verification notes (what each claim is grounded on)
- **Leakage taxonomy / three categories, reproducibility crisis** — Kapoor & Narayanan, "Leakage and
  the reproducibility crisis in machine-learning-based science," *Patterns* 2023. Imaging-specific
  failure modes (patient-level split, preprocessing-before-split) — Varoquaux & Cheplygina,
  *npj Digital Medicine* 2022. Both already cited in `check_split_leakage.py`.
- **Site/scanner/shortcut leakage** — shortcut learning, Geirhos et al., *Nature Machine
  Intelligence* 2020; radiographic shortcut example, DeGrave et al., *Nature Machine Intelligence*
  2021; cross-site generalisation failure, Zech et al., *PLOS Medicine* 2018. Used as named
  examples of the "illegitimate features" / spectrum-bias rows, not as numeric claims.
- **Internal vs external, optimism correction, CV ≠ external** — TRIPOD 2015 (Collins, Reitsma,
  Altman, Moons) and TRIPOD+AI (*BMJ* 2024). The tier ladder mirrors the skill's Phase 3.
- **Configuration actually run (§4b)** — a reporting and attribution argument, not a cited
  finding: a reported number describes the configuration that produced it, and holding the
  inference configuration fixed removes one explanation for a difference between cohorts without
  excluding others.
- **Operating point at a new site (§2c)** — the published examples are quoted from the abstracts or open full texts of the cited
  papers. The sensitivity ranges are computed, not cited: with *n* positives and the threshold at the *k*-th highest
  positive score, true sensitivity follows Beta(*k*, *n* − *k* + 1).
- **Metric selection deferral** — Metrics Reloaded (Maier-Hein & Reinke et al., *Nature Methods*
  2024); detail lives in Part B.
- **Reporting map** — CLAIM 2024 update (Tejani et al., *Radiology: AI* 2024) on base CLAIM 2020
  (Mongan, Moy, Kahn); TRIPOD+AI (*BMJ* 2024); STARD-AI (Sounderajah et al., *Nature Medicine*
  2025) on base STARD 2015 (Bossuyt et al., *BMJ* 2015); PROBAST+AI (Moons et al., *BMJ* 2025) on
  base PROBAST (Wolff et al., *Ann Intern Med* 2019). All four are cross-checked against this
  repository's `check-reporting` verified checklists (CLAIM 2024 = e240300; TRIPOD+AI = e078378;
  STARD-AI = DOI 10.1038/s41591-025-03953-8, PMID 40954311; PROBAST+AI = e082505).
- **Numbers deliberately not asserted**: outside §2c and §4, the only quantitative figure is the ~100 events/non-events
  calibration rule of thumb, flagged as a rule of thumb to confirm per design — no dataset names,
  thresholds, or performance numbers are invented here. The reporting-standard DOIs/PMIDs above are
  carried from the repository's verified `check-reporting` checklists; still re-confirm the exact
  identifier via `/search-lit` before quoting any of them in a manuscript, and mark any uncertain
  item `[VERIFY]`.
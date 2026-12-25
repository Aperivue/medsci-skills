#!/usr/bin/env bash
# Regression tests for references/templates/mrmc_analysis.R.
#
# Known answers come from the Van Dyke data shipped with MRMCaov (5 readers, 114 cases, 2 tests):
#   AUC          RJafroc 2.1.2 on its own copy of the data (dataset02, Wilcoxon FOM), OR and DBM alike
#   Sensitivity  MRMCaov User Guide (CRAN), binary_sens example with rating >= 3
# Everything needs R + MRMCaov, which the CI validate job does not install; without them the
# runtime checks are reported as SKIPPED and never counted as a pass.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$HERE/../references/templates/mrmc_analysis.R"
PASS=0; FAIL=0; SKIPPED=0
ok()  { echo "  PASS: $1"; PASS=$((PASS+1)); }
bad() { echo "  FAIL: $1"; FAIL=$((FAIL+1)); }
RUNTIME_CHECKS=31

if ! command -v Rscript >/dev/null 2>&1 || ! Rscript -e 'quit(status = !requireNamespace("MRMCaov", quietly = TRUE))' >/dev/null 2>&1; then
  echo "  SKIPPED $RUNTIME_CHECKS runtime checks: Rscript/MRMCaov missing"
  SKIPPED=$RUNTIME_CHECKS
else
  W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
  Rscript - "$W" >/dev/null 2>&1 <<'R'
w <- commandArgs(TRUE)[1]
save <- function(x, name) write.csv(x, file.path(w, paste0(name, ".csv")), row.names = FALSE)
suppressMessages(library(MRMCaov)); data(VanDyke)
vd <- with(VanDyke, data.frame(reader = paste0("R", reader), case, condition = ifelse(treatment == 1, "CINE", "SE"),
                               truth, rating, call = as.integer(rating >= 3)))
save(vd, "vd")
set.seed(1); save(vd[sample(nrow(vd)), ], "shuffled")
save(vd[-7, ], "gap"); save(rbind(vd, vd[1, ]), "dup")
x <- vd; x$rating[3] <- NA; save(x, "na")
x <- vd; x$patient <- as.integer(x$case) %/% 2; save(x, "patient")
x <- vd; x$truth[1] <- 1; save(x, "truth")
save(vd[vd$reader == "R1", ], "one")
x <- vd; x$call <- x$truth; save(x, "perfect")
# identical imperfect calls in both conditions: the difference has no variance
x <- vd; x$call <- as.integer(x$truth == 1 & as.integer(x$case) %% 4 != 0); save(x, "same")
# every reader gains exactly 6 of 40 diseased cases, on different cases; `near` adds one more for reader 3
eq <- expand.grid(case = 1:80, reader = 1:3, condition = c("no AI", "AI")); eq$truth <- as.integer(eq$case <= 40)
eq$call <- as.integer((eq$truth == 1 & (eq$case + 7 * eq$reader) %% 40 < 28) |
                      (eq$condition == "AI" & eq$truth == 1 & (eq$case + 7 * eq$reader) %% 40 %in% 28:33))
save(eq, "equal")
eq$call[eq$reader == 3 & eq$condition == "AI" & (eq$case + 21) %% 40 == 34 & eq$truth == 1] <- 1L; save(eq, "near")
set.seed(2)
tw <- expand.grid(case = 1:80, reader = 1:4, condition = c("A", "B")); tw$truth <- as.integer(tw$case <= 40)
tw$call <- as.integer(unlist(lapply(c(28, 29, 28, 29, 30, 33, 31, 32), function(k) c(sample(rep(1:0, c(k, 40 - k))), rbinom(40, 1, .2)))))
save(tw, "twins")
x <- vd; x$call <- NULL; x$rating[x$condition == "SE"] <- as.integer(x$case[x$condition == "SE"]) %% 2; save(x, "binary")
x <- vd; x$rating <- NULL; x$call <- 1 - x$call; save(x, "revcall")
x <- vd; names(x)[names(x) == "call"] <- "rating"; save(x, "twocols")
x <- vd; x$rating[x$reader == "R1"] <- -x$rating[x$reader == "R1"]; save(x, "reversed")
x <- vd; x$rating[x$condition == "SE"] <- as.integer(x$case[x$condition == "SE"]) %% 7; save(x, "standalone")
writeBin(c(as.raw(c(0xef, 0xbb, 0xbf)), readBin(file.path(w, "vd.csv"), "raw", 1e7)), file.path(w, "bom.csv"))
# three conditions, names that contain the package's own " - " separator, readers of unequal precision
set.seed(1)
t3 <- expand.grid(case = 1:60, reader = 1:4, condition = c("base - x", "AI", "AI - map"))
t3$truth <- as.integer(t3$case > 30)
t3$rating <- t3$truth * c(.5, 1, 2, 4)[t3$reader] + rnorm(nrow(t3))
save(t3, "three")
R
  run() { Rscript "$T" --input "$W/$1.csv" --output-dir "$W/$1" "${@:2}" >"$W/$1.log" 2>&1; }
  # expr NAME DIR R-expression using cmp / rd / cond (the output tables)
  expr_ok() {
    Rscript -e 'a <- commandArgs(TRUE); g <- function(f) read.csv(file.path(a[1], f), check.names = FALSE)
      cmp <- g("mrmc_comparisons.csv"); rd <- g("mrmc_readers.csv"); cond <- g("mrmc_conditions.csv")
      near <- function(x, y, tol = 1e-6) length(x) == length(y) && all(abs(x - y) < tol)
      quit(status = !isTRUE(eval(parse(text = a[2]))))' "$W/$2" "$3" >/dev/null 2>&1 && ok "$1" || bad "$1"
  }
  refuses() { # NAME DATA PATTERN
    if run "$2" --reference CINE; then bad "$1"; else grep -q -- "$3" "$W/$2.log" && ok "$1" || bad "$1"; fi
  }

  run vd --reference CINE --margin-sens 0.05 --margin-spec 0.05
  expr_ok "AUC difference, SE, df, CI and P equal RJafroc (OR and DBM)" vd \
    'near(unlist(cmp[cmp$metric == "AUC", 3:8]), c(0.043800322, -0.000358854, 0.087959499, 0.020748618, 15.259675, 0.051665686))'
  expr_ok "AUC reader averages and CIs equal RJafroc" vd \
    '{c1 <- cond[cond$metric == "AUC", ]; near(unlist(c1[match(c("CINE", "SE"), c1$condition), 3:5]), c(0.89703704, 0.94083736, 0.82522360, 0.89413783, 0.96885048, 0.98753689))}'
  expr_ok "Sensitivity difference, CI and P equal the MRMCaov User Guide" vd \
    'near(unlist(cmp[cmp$metric == "Sensitivity", 3:8]), c(0.09777778, 0.0175185, 0.1780371, 0.03780451, 15.71732, 0.02008822), 1e-5)'
  expr_ok "Per-reader AUC differences equal the MRMCaov User Guide" vd \
    'near(rd$diff_vs_reference[rd$metric == "AUC" & rd$condition == "SE"], c(0.02818035, 0.04653784, 0.01787440, 0.02624799, 0.10016103))'
  expr_ok "Non-inferiority: Se above the margin, Sp not shown, AUC has none" vd \
    'identical(cmp$non_inferior, c(NA, TRUE, FALSE))'
  run shuffled --reference SE
  expr_ok "Reversing the reference flips the sign; row order does not matter" shuffled \
    'near(cmp$difference, c(-0.043800322, -0.097777778, 0.014492754)) && near(cmp$p_value, c(0.051665686, 0.020088220, 0.670270098))'

  refuses "Refuses an absent read"                    gap     "Not fully crossed"
  refuses "Refuses a duplicated read"                 dup     "more than one row"
  refuses "Refuses a missing rating"                  na      "Missing values"
  refuses "Refuses several cases from one patient"    patient "contribute more than one case"
  refuses "Refuses a case with two truths"            truth   "differs between rows"
  refuses "Refuses a single reader"                   one     "Only one reader"
  run vd --reference Nope; grep -q "not in the condition column" "$W/vd.log" && ok "Refuses an unknown reference" || bad "Refuses an unknown reference"

  run perfect --reference CINE
  expr_ok "Perfect calls: no interval and no P value for the average or the difference" perfect \
    '{s <- cmp$metric != "AUC"; all(is.na(cmp$p_value[s]), is.na(cmp$ci_lower[s]), is.na(cond$ci_lower[cond$metric != "AUC"]))}'
  run same --reference CINE
  expr_ok "Identical calls in both conditions: no P = 1 and no zero-width interval" same \
    '{s <- cmp$metric == "Sensitivity"; is.na(cmp$p_value[s]) && is.na(cmp$ci_lower[s]) && abs(cmp$difference[s]) < 1e-9}'

  run equal --reference "no AI"
  expr_ok "Equal gains for every reader: no P value in the comparison or the components file" equal \
    '{v <- g("mrmc_variance_components.csv"); s <- cmp$metric == "Sensitivity"; is.na(cmp$p_value[s]) && near(cmp$difference[s], 0.15) && is.na(v$estimate[v$metric == "Sensitivity" & v$component == "global P"])}'
  run near --reference "no AI"
  grep -q "P = .*see CAUTION below" "$W/near.log" && grep -q "CAUTION, Sensitivity: the interval for the difference" "$W/near.log" \
    && ok "Warns when the interval is narrower than case sampling allows" || bad "Warns when the interval is narrower than case sampling allows"
  grep -q "CAUTION" "$W/perfect.log" "$W/shuffled.log" && bad "No caution on the published example" || ok "No caution on the published example"
  # MRMCaov User Guide, fixed-reader analysis of the same data: SE 0.01871748
  expr_ok "Case-only SE equals the published fixed-reader SE" shuffled 'near(cmp$se_cases_only[1], 0.01871748)'
  # The case-only SE of an average equals sd(per-case mean call) / sqrt(n), recomputed from the raw calls
  # (true while the covariance between readers is positive, as it is here).
  expr_ok "Condition averages carry the case-only SE" shuffled \
    '{raw <- read.csv(file.path(dirname(a[1]), "vd.csv")); m <- with(subset(raw, truth == 1 & condition == "CINE"), tapply(call, case, mean)); m <- m[!is.na(m)]
      near(cond$se_cases_only[cond$metric == "Sensitivity" & cond$condition == "CINE"], sqrt(var(m) / length(m)))}'
  # Four readers with nearly equal averages: the reader-average interval is narrower than case sampling allows
  run twins --reference A
  grep -q "CAUTION, Sensitivity: the reader-average interval for" "$W/twins.log" && ok "Warns when a condition average is too narrow" || bad "Warns when a condition average is too narrow"
  grep -q "CAUTION: in SE all readers gave the same call" "$W/same.log" && ! grep -q "gave the same" "$W/perfect.log" "$W/shuffled.log" \
    && ok "Flags identical calls from every reader, not perfect reading" || bad "Flags identical calls from every reader, not perfect reading"
  run binary --reference CINE
  grep -q "CAUTION: in SE all readers gave the same rating" "$W/binary.log" && ok "Flags a yes/no AI result given as a rating" || bad "Flags a yes/no AI result given as a rating"
  refuses "Refuses two columns with the same name" twocols "More than one column named rating"
  mkdir "$W/raw"; cp "$W/vd.csv" "$W/raw/mrmc_readers.csv"
  if ! Rscript "$T" --input "$W/raw/mrmc_readers.csv" --reference CINE --output-dir "$W/raw" >/dev/null 2>&1 \
     && cmp -s "$W/vd.csv" "$W/raw/mrmc_readers.csv"; then ok "Never deletes or overwrites the input file"
  else bad "Never deletes or overwrites the input file"; fi
  run revcall --reference CINE
  grep -q "CAUTION, sensitivity + specificity below 1" "$W/revcall.log" && ok "Flags calls coded the wrong way round" || bad "Flags calls coded the wrong way round"
  run reversed --reference CINE
  grep -q "CAUTION, AUC below 0.5 for reader R1:" "$W/reversed.log" && ok "Names a reader whose scale looks reversed" || bad "Names a reader whose scale looks reversed"
  refuses "Refuses a standalone score copied to every reader" standalone "every reader gave every case the same rating"
  cp "$W/gap.csv" "$W/keep.csv"; run bom --reference CINE; cp "$W/keep.csv" "$W/bom.csv"
  if [ -s "$W/bom/mrmc_table.md" ] && ! run bom --reference CINE --margin-auc 5 && [ ! -e "$W/bom/mrmc_table.md" ]; then
    ok "Reads a CSV with a byte-order mark; a refused rerun leaves no old results"
  else bad "Reads a CSV with a byte-order mark; a refused rerun leaves no old results"; fi

  run three --reference "base - x"
  expr_ok "Three conditions: both comparisons are against the reference, with Holm P" three \
    '{m <- tapply(rd$estimate, rd$condition, mean); near(cmp$difference, unname(m[c("AI", "AI - map")] - m[["base - x"]])) && near(cmp$p_holm, p.adjust(cmp$p_value, "holm"))}'
  # Each reader's half-width must equal a paired DeLong-type jackknife done here from the raw ratings
  # (MRMCaov 0.3.1 reader_test_diffs gives these standard errors to the wrong readers).
  cp "$W/three.csv" "$W/three/raw.csv"
  expr_ok "Three conditions: each reader keeps their own standard error" three \
    '{raw <- read.csv(file.path(a[1], "raw.csv")); auc <- function(d) {p <- d$rating[d$truth == 1]; q <- d$rating[d$truth == 0]; mean(outer(p, q, ">") + outer(p, q, "==") / 2)}
      half <- function(r, cnd) {f <- function(k) auc(raw[raw$reader == r & raw$condition == cnd & raw$case != k, ]) - auc(raw[raw$reader == r & raw$condition == "base - x" & raw$case != k, ])
        v <- sapply(1:60, f); qnorm(.975) * sqrt(59 / 60 * sum((v - mean(v))^2))}
      x <- rd[rd$condition != "base - x", ]; near((x$diff_ci_upper - x$diff_ci_lower) / 2, mapply(half, x$reader, x$condition))}'
  [ $((PASS + FAIL)) -eq "$RUNTIME_CHECKS" ] || bad "ran $((PASS + FAIL)) of $RUNTIME_CHECKS checks"
fi

echo "mrmc template: $PASS passed, $FAIL failed, $SKIPPED skipped"
[ "$FAIL" -eq 0 ]

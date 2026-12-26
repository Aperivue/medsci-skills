#!/usr/bin/env Rscript
# mrmc_analysis.R: multi-reader multi-case (MRMC) reader-study analysis
# =====================================================================
# Compares reading conditions (e.g. without AI vs with AI, or modality A vs B) in a FULLY CROSSED
# reader study: every reader reads every case once in every condition. Readers and cases are both
# random effects, so the results generalise to both populations.
#
# Method: Obuchowski-Rockette ANOVA with Hillis degrees of freedom and jackknife covariances
#   (equivalent to the updated Dorfman-Berbaum-Metz analysis), fitted by the MRMCaov package.
#   This script checks the design, sets the direction of every difference, and writes the tables.
# Metrics: empirical (trapezoidal) AUC when there is a `rating` column; sensitivity and specificity
#   when there is a `call` column. Each metric gets the same reader + case variance treatment.
#
# NOT covered (the script stops where the data show it): split-plot or partly crossed designs,
#   missing reads, several correlated lesions per patient, lesion localisation (FROC/LROC),
#   standalone AI against the readers' average, and fixed-reader analysis.
#   See references/table-standards/table-types/reader_study.md for what to use instead.
#
# Requires: MRMCaov (>= 0.3.0; GPL-3, installed separately, not bundled here)
# Install:  install.packages("MRMCaov")
#
# Input CSV, one row per reader x case x condition:
#   reader, case, condition
#   truth    1 = diseased, 0 = non-diseased (reference standard)
#   rating   numeric, HIGHER = MORE SUSPICIOUS (needed for AUC)
#   call     1 = reader called it positive, 0 = negative (needed for sensitivity/specificity)
#   patient  optional; the script stops if one patient contributes more than one case
#
# Usage:
#   Rscript mrmc_analysis.R --input reads.csv --reference "Without AI" --output-dir results
#   optional, prespecified non-inferiority margins (positive numbers, absolute difference):
#     --margin-auc 0.05  --margin-sens 0.05  --margin-spec 0.05
#
# Every difference is (condition - reference); positive = better than the reference.
# Output: mrmc_conditions.csv, mrmc_comparisons.csv, mrmc_readers.csv,
#         mrmc_variance_components.csv, mrmc_table.md

set.seed(42)  # nothing here is random; kept so that a rerun cannot differ

CONF_LEVEL <- 0.95

# -- arguments ---------------------------------------------------------------------------------

args <- commandArgs(trailingOnly = TRUE)
known <- c("--input", "--reference", "--output-dir", "--margin-auc", "--margin-sens", "--margin-spec")
if (length(args) %% 2 != 0 || !all(args[c(TRUE, FALSE)] %in% known)) {
  stop("Usage: Rscript mrmc_analysis.R --input reads.csv --reference \"<condition>\" ",
       "[--output-dir DIR] [--margin-auc X] [--margin-sens X] [--margin-spec X]", call. = FALSE)
}
arg <- function(flag, default = NULL) {
  i <- which(args[c(TRUE, FALSE)] == flag)
  if (length(i) == 0) default else args[2 * i[length(i)]]
}
margin_arg <- function(flag) {
  value <- arg(flag)
  if (is.null(value)) return(NA_real_)
  number <- suppressWarnings(as.numeric(value))
  if (is.na(number) || number <= 0 || number >= 1) {
    stop(flag, " must be a number between 0 and 1, e.g. 0.05", call. = FALSE)
  }
  number
}
input_file <- arg("--input")
reference <- arg("--reference")
output_dir <- arg("--output-dir", ".")
# Remove this script's own earlier output before the data checks, so that data refused below cannot
# leave old results looking like new ones. The input must never carry one of these names.
output_files <- c("mrmc_conditions.csv", "mrmc_comparisons.csv", "mrmc_readers.csv",
                  "mrmc_variance_components.csv", "mrmc_table.md")
if (!is.null(input_file) && tolower(basename(input_file)) %in% output_files) {
  stop("The input file has the name of an output file (", basename(input_file), "); rename it first", call. = FALSE)
}
unlink(file.path(output_dir, output_files), expand = FALSE)

margins <- c(AUC = margin_arg("--margin-auc"), Sensitivity = margin_arg("--margin-sens"),
             Specificity = margin_arg("--margin-spec"))
if (is.null(input_file) || is.null(reference)) {
  stop("--input and --reference are both required", call. = FALSE)
}
if (!file.exists(input_file)) stop("Input file not found: ", input_file, call. = FALSE)
if (!requireNamespace("MRMCaov", quietly = TRUE)) {
  stop("The MRMCaov package is needed: install.packages(\"MRMCaov\")", call. = FALSE)
}
suppressPackageStartupMessages(library(MRMCaov))

# -- data and design checks --------------------------------------------------------------------

input_lines <- readLines(input_file, warn = FALSE)
input_lines[1] <- sub("^\xef\xbb\xbf", "", input_lines[1], useBytes = TRUE)  # Excel "CSV UTF-8" byte-order mark
d <- read.csv(text = input_lines, colClasses = "character", check.names = FALSE,
              na.strings = c("", "NA"), strip.white = TRUE)
missing_cols <- setdiff(c("reader", "case", "condition", "truth"), names(d))
if (length(missing_cols)) stop("Missing column(s): ", paste(missing_cols, collapse = ", "), call. = FALSE)
repeated <- intersect(names(d)[duplicated(names(d))], c("reader", "case", "condition", "truth", "rating", "call", "patient"))
if (length(repeated)) stop("More than one column named ", paste(repeated, collapse = ", "), call. = FALSE)
has_rating <- "rating" %in% names(d)
has_call <- "call" %in% names(d)
if (!has_rating && !has_call) stop("Need a `rating` column (AUC), a `call` column (Se/Sp), or both", call. = FALSE)

used <- c("reader", "case", "condition", "truth", if (has_rating) "rating", if (has_call) "call")
n_missing <- colSums(is.na(d[used]))
if (any(n_missing > 0)) {
  stop("Missing values: ", paste0(names(n_missing), " ", n_missing)[n_missing > 0] |> paste(collapse = ", "),
       ". Nothing was dropped or imputed; settle the missing-read rule in the analysis plan first.", call. = FALSE)
}
as_binary <- function(x, name) {
  number <- suppressWarnings(as.numeric(x))
  if (anyNA(number) || !all(number %in% c(0, 1))) stop("`", name, "` must be coded 0/1", call. = FALSE)
  as.integer(number)
}
d$truth <- as_binary(d$truth, "truth")
if (has_call) d$call <- as_binary(d$call, "call")
if (has_rating) {
  d$rating <- suppressWarnings(as.numeric(d$rating))
  if (!all(is.finite(d$rating))) stop("`rating` must be numeric", call. = FALSE)
}

if (any(tapply(d$truth, d$case, function(x) length(unique(x))) > 1)) {
  stop("`truth` differs between rows of the same case", call. = FALSE)
}
readers <- sort(unique(d$reader))
cases <- unique(d$case)
conditions <- unique(d$condition)
if (!reference %in% conditions) {
  stop("--reference \"", reference, "\" is not in the condition column: ", paste(conditions, collapse = ", "),
       ". If the names look garbled, save the file as \"CSV UTF-8\" and run R in a UTF-8 locale", call. = FALSE)
}
if (length(conditions) < 2) stop("Only one condition; there is nothing to compare", call. = FALSE)
if (length(readers) < 2) stop("Only one reader; reader variability cannot be estimated. ",
                              "Use a paired single-reader comparison and do not generalise to readers", call. = FALSE)
n_pos <- length(unique(d$case[d$truth == 1]))
n_neg <- length(unique(d$case[d$truth == 0]))
if (n_pos < 2 || n_neg < 2) stop("Need at least 2 diseased and 2 non-diseased cases", call. = FALSE)

reads <- table(factor(d$reader, readers), factor(d$case, cases), factor(d$condition, conditions))
if (any(reads > 1)) {
  stop(sum(reads > 1), " reader-case-condition cells have more than one row. If rows are lesions, ",
       "localisation or clustered data are not covered here; if they are repeat reads, choose one by the protocol",
       call. = FALSE)
}
if (any(reads == 0)) {
  stop("Not fully crossed: ", sum(reads == 0), " of ", length(reads), " reader-case-condition reads are absent. ",
       "Split-plot, partly crossed and standalone-AI-vs-readers designs are not covered by this template",
       call. = FALSE)
}
if ("patient" %in% names(d)) {
  if (anyNA(d$patient)) stop("Missing values in `patient`", call. = FALSE)
  if (any(tapply(d$patient, d$case, function(x) length(unique(x))) > 1)) {
    stop("`patient` differs between rows of the same case", call. = FALSE)
  }
  per_patient <- tapply(d$case, d$patient, function(x) length(unique(x)))
  if (any(per_patient > 1)) {
    stop(sum(per_patient > 1), " patient(s) contribute more than one case. The jackknife treats cases as ",
         "independent, so the intervals would be too narrow; analyse one unit per patient", call. = FALSE)
  }
}

if (has_rating) for (cn in conditions) {
  one <- d[d$condition == cn, ]
  spread <- tapply(one$rating, one$case, function(x) max(x) - min(x))
  if (all(spread == 0) && length(unique(one$rating)) > 2) {
    stop("In \"", cn, "\" every reader gave every case the same rating, as when a standalone AI score is copied ",
         "to all readers. Standalone AI against readers is not covered by this template", call. = FALSE)
  }
}

# MRMCaov reports (earlier level - later level). Coding the reference last makes every
# difference it reports against the reference (condition - reference).
others <- setdiff(conditions, reference)
condition_order <- c(others, reference)
d$test_id <- factor(d$condition, condition_order, sprintf("t%03d", seq_along(condition_order)))
d$reader_id <- factor(d$reader, readers, sprintf("r%03d", seq_along(readers)))
d$case_id <- factor(d$case, cases, sprintf("c%06d", seq_along(cases)))
d$truth_f <- factor(d$truth, c(0, 1))
k <- length(condition_order)
# MRMCaov looks its arguments up by name from inside the package, so this name must be distinctive.
mrmc_reads <- d

# -- analysis ----------------------------------------------------------------------------------

TINY_SE <- 1e-8  # a standard error that is zero up to floating-point error: nothing to infer from
notes <- character()
note <- function(...) notes <<- unique(c(notes, paste0(...)))

wilson <- function(x, n) suppressWarnings(prop.test(x, n, conf.level = CONF_LEVEL, correct = FALSE))$conf.int

analyse <- function(metric) {
  fit <- switch(metric,
    AUC = mrmc(empirical_auc(truth_f, rating), test_id, reader_id, case_id, data = mrmc_reads, cov = "jackknife"),
    Sensitivity = mrmc(binary_sens(truth_f, call), test_id, reader_id, case_id, data = mrmc_reads, cov = "jackknife"),
    Specificity = mrmc(binary_spec(truth_f, call), test_id, reader_id, case_id, data = mrmc_reads, cov = "jackknife"))
  if (fit$design != 1) stop("MRMCaov did not recognise a factorial design", call. = FALSE)
  s <- summary(fit, conf.level = CONF_LEVEL)

  # reader x condition point estimates, and their covariance matrix in the same order
  est <- fit$data
  names(est)[1:3] <- c("estimate", "test", "reader")
  key <- paste(est$test, est$reader)
  covariance <- unclass(fit$cov)
  if (!identical(rownames(covariance), paste(est$test, est$reader, sep = "."))) {
    stop("Unexpected covariance order from MRMCaov", call. = FALSE)
  }
  at <- function(test, reader) match(paste(test, reader), key)
  tests <- levels(d$test_id)
  ref <- tests[k]

  means <- s$test_means[match(tests, rownames(s$test_means)), ]
  zero_se <- !is.finite(means$StdErr) | means$StdErr < TINY_SE
  # Standard error of each average from case sampling alone (that condition, readers held fixed)
  se_cases <- vapply(tests, function(t) {
    v <- covariance[est$test == t, est$test == t]
    sqrt((mean(diag(v)) + (nrow(v) - 1) * max(mean(v[row(v) != col(v)]), 0)) / nrow(v))
  }, 0)
  half_t <- function(se, df) qt((1 + CONF_LEVEL) / 2, df) * se
  half_cases <- function(se) qnorm((1 + CONF_LEVEL) / 2) * se
  narrow <- !zero_se & half_t(means$StdErr, means$df) < 0.9 * half_cases(se_cases)
  if (any(narrow)) {
    note("CAUTION, ", metric, ": the reader-average interval for ", paste(condition_order[narrow], collapse = ", "),
         " is narrower than case sampling alone would give, so it may be too narrow. This is not rare with few readers.")
  }
  cond <- data.frame(metric = metric, condition = condition_order, estimate = means$Estimate,
                     ci_lower = ifelse(zero_se, NA, means$CI[, 1]), ci_upper = ifelse(zero_se, NA, means$CI[, 2]),
                     se = means$StdErr, df = means$df, se_cases_only = se_cases, row.names = NULL)
  if (any(zero_se)) note(metric, ": the estimated standard error of the average is zero in ",
                         paste(condition_order[zero_se], collapse = ", "), ", so no interval is given.")
  if (any(!zero_se & (means$CI[, 1] <= 0 | means$CI[, 2] >= 1))) {
    note(metric, ": an interval reaches the 0-1 limit and was cut there; the t interval is approximate so near the limit.")
  }

  pairs <- s$test_diffs[match(paste(tests[-k], "-", ref), s$test_diffs$Comparison), ]
  own <- tapply(est$estimate, est$test, mean)
  if (anyNA(pairs$Estimate) || max(abs(pairs$Estimate - (own[tests[-k]] - own[[ref]]))) > 1e-8) {
    stop("Direction check failed: MRMCaov differences do not match condition - reference", call. = FALSE)
  }
  no_test <- !is.finite(pairs$StdErr) | pairs$StdErr < TINY_SE
  # Standard error from case sampling alone, readers held fixed. Allowing for readers should not make the
  # interval narrower than this gives; when it does, the readers' differences happened to agree more closely than chance predicts.
  vcomp <- setNames(s$vcov_comps$Estimate, rownames(s$vcov_comps))
  se_fixed <- sqrt(2 / length(readers) * (vcomp[["Error"]] - vcomp[["Cov1"]] +
                                          (length(readers) - 1) * max(vcomp[["Cov2"]] - vcomp[["Cov3"]], 0)))
  too_narrow <- !no_test & half_t(pairs$StdErr, pairs$df) < 0.9 * half_cases(se_fixed)
  if (any(too_narrow)) {
    note("CAUTION, ", metric, ": the interval for the difference (+/- ", sprintf("%.3f", min(half_t(pairs$StdErr, pairs$df))),
         ") is narrower than case sampling alone would give (+/- ", sprintf("%.3f", half_cases(se_fixed)),
         "). This is not rare with few readers, but the interval, P value and any non-inferiority verdict may be too optimistic; ask a statistician before relying on them.")
  }
  lower <- ifelse(no_test, NA, pairs$CI[, 1])
  p <- ifelse(no_test, NA, pairs$`p-value`)
  margin <- margins[[metric]]
  comp <- data.frame(metric = metric, comparison = paste(others, "minus", reference),
                     difference = pairs$Estimate, ci_lower = lower, ci_upper = ifelse(no_test, NA, pairs$CI[, 2]),
                     se = pairs$StdErr, df = pairs$df, p_value = p,
                     p_holm = if (k > 2) p.adjust(p, "holm") else NA_real_,
                     ni_margin = margin,
                     non_inferior = if (is.na(margin)) NA else lower > -margin,
                     se_cases_only = se_fixed, caution = too_narrow)
  if (any(no_test)) note(metric, ": the estimated standard error of the difference is zero, because the readers' differences are all equal. ",
                       "That is not evidence of a precise result, so no interval or P value is given.")

  # Per-reader rows. Differences use that reader's own paired jackknife variance for that pair of
  # conditions; MRMCaov 0.3.1 reader_test_diffs is not used because it assigns standard errors to the
  # wrong readers when there are three or more conditions.
  z <- qnorm((1 + CONF_LEVEL) / 2)
  rows <- list()
  for (r in levels(d$reader_id)) for (j in seq_len(k)) {
    i <- at(tests[j], r)
    e <- est$estimate[i]
    if (metric == "AUC") {
      se <- sqrt(covariance[i, i])
      ci <- if (se > TINY_SE) pmin(1, pmax(0, e + c(-1, 1) * z * se)) else c(NA, NA)
      if (!anyNA(ci) && ci[2] >= 1) note("AUC: a single-reader interval reaches 1 and was cut there; close to 1 it is approximate and can be far too narrow.")
      if (anyNA(ci)) note("AUC: a single-reader standard error is zero (perfect separation, or the same rating for every case), so that interval is left blank.")
    } else {
      n <- if (metric == "Sensitivity") n_pos else n_neg
      ci <- wilson(round(e * n), n)
    }
    diff <- diff_ci <- c(NA, NA)
    if (j < k) {
      m <- at(ref, r)
      diff <- e - est$estimate[m]
      v <- covariance[i, i] + covariance[m, m] - 2 * covariance[i, m]
      if (v > TINY_SE^2) diff_ci <- diff + c(-1, 1) * z * sqrt(v)
    }
    rows[[length(rows) + 1]] <- data.frame(
      metric = metric, reader = readers[match(r, levels(d$reader_id))], condition = condition_order[j],
      estimate = e, ci_lower = ci[1], ci_upper = ci[2],
      diff_vs_reference = diff[1], diff_ci_lower = diff_ci[1], diff_ci_upper = diff_ci[2])
  }
  vc <- s$vcov_comps
  comps <- data.frame(metric = metric, component = sub("test_id", "condition", sub("reader_id", "reader", rownames(vc))),
                      estimate = vc$Estimate, correlation = vc$Correlation)
  global <- unlist(s$test_equality[c("MS(T)", "MS(T:R)", "F", "df1", "df2", "p-value")])
  if (any(no_test)) global[c("F", "df2", "p-value")] <- NA
  comps <- rbind(comps, data.frame(metric = metric, component = c("MS(condition)", "MS(condition:reader)", "F", "df1", "df2", "global P"),
                                   estimate = global,
                                   correlation = NA), make.row.names = FALSE)
  list(conditions = cond, comparisons = comp, readers = do.call(rbind, rows), components = comps)
}

metrics <- c(if (has_rating) "AUC", if (has_call) c("Sensitivity", "Specificity"))
unused <- setdiff(names(margins)[!is.na(margins)], metrics)
if (length(unused)) stop("A margin was given for ", paste(unused, collapse = ", "),
                         " but the data have no column for it", call. = FALSE)
results <- lapply(metrics, analyse)
bind <- function(part) do.call(rbind, lapply(results, `[[`, part))
conditions_out <- bind("conditions")
comparisons_out <- bind("comparisons")
readers_out <- bind("readers")

below <- unique(readers_out$reader[readers_out$metric == "AUC" & readers_out$estimate < 0.5])
if (length(below)) {
  note("CAUTION, AUC below 0.5 for reader ", paste(below, collapse = ", "),
       ": check that a higher rating means more suspicious for every reader.")
}
for (v in c(if (has_rating) "rating", if (has_call) "call")) for (cn in conditions) {
  one <- d[d$condition == cn, ]
  if (all(tapply(one[[v]], one$case, function(x) length(unique(x))) == 1) && any(one[[v]] != one$truth)) {
    note("CAUTION: in ", cn, " all readers gave the same ", v, " on every case. If this is a standalone AI result copied to each reader, this analysis does not apply.")
  }
}
if (has_call) {
  se_rows <- readers_out[readers_out$metric == "Sensitivity", ]
  sp_rows <- readers_out[readers_out$metric == "Specificity", ]  # same reader x condition order
  worse <- unique(se_rows$reader[se_rows$estimate + sp_rows$estimate < 1])
  if (length(worse)) {
    note("CAUTION, sensitivity + specificity below 1 (worse than chance) for reader ", paste(worse, collapse = ", "),
         ": check that call and truth are both coded 1 = positive.")
  }
}
if (length(readers) < 5) note("Only ", length(readers), " readers: the claim about readers in general rests on a very small sample.")
if (k > 2) note("Holm-adjusted P values cover the ", k - 1, " comparisons with the reference within each metric, not across metrics. ",
                "Confidence intervals and non-inferiority verdicts are not adjusted for multiple comparisons.")
note("Each case is treated as an independent unit.",
     if (!"patient" %in% names(d)) " No patient column was given, so this was not checked.")

# -- output ------------------------------------------------------------------------------------

dir.create(output_dir, showWarnings = FALSE, recursive = TRUE)
save_csv <- function(x, name) write.csv(x, file.path(output_dir, name), row.names = FALSE, na = "")
save_csv(conditions_out, "mrmc_conditions.csv")
save_csv(comparisons_out, "mrmc_comparisons.csv")
save_csv(readers_out, "mrmc_readers.csv")
components_out <- bind("components")
if (any(components_out$estimate[components_out$component %in% c("reader", "condition:reader")] < 0)) {
  note("A negative variance component in mrmc_variance_components.csv is an estimate near zero; use 0 when planning a sample size.")
}
save_csv(components_out, "mrmc_variance_components.csv")

ci_text <- function(e, lo, hi, sign = FALSE) {
  f <- function(x) sprintf(if (sign) "%+.3f" else "%.3f", x)
  ifelse(is.na(e), "", ifelse(is.na(lo), paste0(f(e), " (not estimable)"), paste0(f(e), " (", f(lo), " to ", f(hi), ")")))
}
p_text <- function(p) ifelse(is.na(p), "P not estimable", ifelse(p < 0.001, "P < 0.001", sprintf("P = %.3f", p)))
md_row <- function(...) paste0("| ", paste(gsub("|", "\\|", c(...), fixed = TRUE), collapse = " | "), " |")

out <- c("# MRMC reader-study results", "",
         sprintf("%d readers, %d cases (%d diseased, %d non-diseased), %d conditions, fully crossed. Reference: %s.",
                 length(readers), length(cases), n_pos, n_neg, k, reference))
for (m in metrics) {
  rd <- readers_out[readers_out$metric == m, ]
  cn <- conditions_out[conditions_out$metric == m, ]
  cp <- comparisons_out[comparisons_out$metric == m, ]
  shown <- c(reference, others)
  body <- vapply(c(readers, NA), function(r) {
    if (is.na(r)) {
      a <- cn[match(shown, cn$condition), ]
      md_row("**Reader average**", ci_text(a$estimate, a$ci_lower, a$ci_upper),
             ci_text(cp$difference, cp$ci_lower, cp$ci_upper, TRUE))
    } else {
      a <- rd[rd$reader == r, ]
      a <- a[match(shown, a$condition), ]
      md_row(r, ci_text(a$estimate, a$ci_lower, a$ci_upper),
             ci_text(a$diff_vs_reference, a$diff_ci_lower, a$diff_ci_upper, TRUE)[-1])
    }
  }, "")
  out <- c(out, "", paste("##", m, "(95% CI)"), "",
           md_row("Reader", shown, paste(others, "minus", reference)),
           md_row(rep("---", 1 + k + k - 1)), body, "",
           sprintf("%s: %s%s%s%s", cp$comparison, p_text(cp$p_value),
                   if (k > 2) paste0(" (Holm ", p_text(cp$p_holm), ")") else "",
                   ifelse(is.na(cp$ni_margin), "",
                          sprintf("; margin -%g: %s", cp$ni_margin,
                                  ifelse(is.na(cp$non_inferior), "not assessable",
                                         ifelse(cp$non_inferior, "non-inferior (lower 95% limit above the margin)",
                                                "non-inferiority not shown")))),
                   ifelse(cp$caution, "; see CAUTION below", "")))
}
out <- c(out, "", "Reader-average rows: Obuchowski-Rockette analysis, random readers and random cases, Hillis degrees of freedom, jackknife covariances.",
         "Single-reader rows describe that reader only (cases random); they do not generalise to other readers.",
         "Single-reader intervals: Wilson for sensitivity and specificity; normal approximation with a jackknife standard error for AUC and for every difference.",
         paste("Note:", notes),
         sprintf("Software: %s, MRMCaov %s.", R.version.string, packageVersion("MRMCaov")))
writeLines(out, file.path(output_dir, "mrmc_table.md"))
cat(out, sep = "\n")

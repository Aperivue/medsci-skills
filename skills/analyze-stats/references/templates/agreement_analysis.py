"""
Template: Inter-rater Agreement Analysis
Calculates Cohen's/Fleiss' kappa, ICC, and Krippendorff's alpha with bootstrap CIs.
Generates Bland-Altman plots for continuous measurements.

Usage:
    Modify the CONFIGURATION section below, then run:
        python agreement_analysis.py

Input:  CSV with rows=items, columns=raters (or long format)
Output: agreement_table.csv, bland_altman.pdf/.png, summary text
"""

# === REPRODUCIBILITY HEADER ===
import sys
import os
import datetime
import numpy as np
import pandas as pd
import scipy
from scipy import stats

np.random.seed(42)
print(f"Date: {datetime.date.today()}")
print(f"Python: {sys.version}")
print(f"numpy: {np.__version__}, pandas: {pd.__version__}, scipy: {scipy.__version__}")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

STYLE_PATH = os.path.expanduser(
    "~/.claude/skills/analyze-stats/references/style/figure_style.mplstyle"
)
if os.path.exists(STYLE_PATH):
    plt.style.use(STYLE_PATH)

print()

# === CONFIGURATION (modify for your study) ===
INPUT_FILE = "data.csv"           # Path to input data
OUTPUT_DIR = "."                  # Output directory
RATER_COLS = []                   # Column names for each rater (wide format)
# REQUIRED: "categorical" (nominal), "ordinal", or "continuous". The measurement level
# is a property of the scale, not of the stored values: 1 = benign / 2 = malignant /
# 3 = indeterminate is nominal even though it is stored as integers, and weighted kappa
# or an ICC on it would be meaningless. There is deliberately no "auto".
DATA_TYPE = None
# Ordinal only: every category of the scale from lowest to highest, INCLUDING those nobody
# used, e.g. [1, 2, 3, 4, 5] or ["none", "mild", "moderate", "severe"]. The weights are
# distances on this scale. None = whole-number ratings only: every whole number between the
# lowest and the highest observed rating counts as a category.
ORDINAL_LEVELS = None
BOOTSTRAP_N = 1000                # Number of bootstrap iterations for CIs
ALPHA = 0.05                      # Significance level
# ==============================================


def load_data(filepath: str) -> pd.DataFrame:
    """Load CSV or Excel file."""
    if filepath.endswith((".xlsx", ".xls")):
        return pd.read_excel(filepath)
    return pd.read_csv(filepath)


def describe_values(df: pd.DataFrame, cols: list) -> str:
    """Summarise the stored rating values (to help the user set DATA_TYPE)."""
    combined = pd.concat([df[c] for c in cols], ignore_index=True).dropna()
    levels = sorted(combined.unique(), key=str)
    shown = ", ".join(map(str, levels[:12])) + (" ..." if len(levels) > 12 else "")
    return f"{len(levels)} distinct values: {shown}"


def interpret_kappa(kappa: float) -> str:
    """Interpret kappa using Landis & Koch (1977) guidelines."""
    if np.isnan(kappa):
        return ""    # undefined (only one category was used): no band
    if kappa < 0:
        return "poor"
    if kappa < 0.20:
        return "slight"
    if kappa < 0.40:
        return "fair"
    if kappa < 0.60:
        return "moderate"
    if kappa < 0.80:
        return "substantial"
    return "almost perfect"


def interpret_icc(icc: float) -> str:
    """Interpret ICC using Koo & Li (2016) bands, the set used in
    table-types/agreement.md: <0.50 poor, 0.50-0.75 moderate, 0.75-0.90 good,
    >0.90 excellent. Judge the band from the CI, not the point estimate alone."""
    if np.isnan(icc):
        return ""    # undefined (no variance in the ratings): no band
    if icc < 0.50:
        return "poor"
    if icc < 0.75:
        return "moderate"
    if icc < 0.90:
        return "good"
    return "excellent"


def cohens_kappa(r1: np.ndarray, r2: np.ndarray) -> float:
    """Cohen's kappa for 2 raters, categorical data."""
    from sklearn.metrics import cohen_kappa_score
    return cohen_kappa_score(r1, r2)


def cohens_weighted_kappa(r1: np.ndarray, r2: np.ndarray,
                          weights: str = "linear", levels: list = None) -> float:
    """Weighted Cohen's kappa for ordinal data.

    `levels` is the full ordered scale. Without it scikit-learn builds the weights from
    the ranks of the OBSERVED labels, so when nobody used category 4 a 3-versus-5
    disagreement counts as one step instead of two, and kappa comes out wrong.
    """
    from sklearn.metrics import cohen_kappa_score
    if levels is None:
        levels = ordinal_levels(np.concatenate([r1, r2]))
    rank = {lv: i for i, lv in enumerate(levels)}
    return cohen_kappa_score([rank[v] for v in r1], [rank[v] for v in r2],
                             weights=weights, labels=list(range(len(levels))))


def ordinal_levels(values, declared: list = None) -> list:
    """The full ordered scale: `declared` if given, else the whole numbers spanning the data."""
    observed = pd.Series(np.asarray(values, dtype=object)).dropna().unique().tolist()
    if declared:
        unknown = [v for v in observed if v not in declared]
        if unknown or len(set(declared)) != len(declared):
            raise ValueError(f"ORDINAL_LEVELS {declared} must list each category once and cover "
                             f"every rating; not covered: {unknown}")
        return list(declared)
    try:
        whole = all(float(v) == int(float(v)) for v in observed)
    except (TypeError, ValueError):
        whole = False
    if not whole or any(isinstance(v, str) for v in observed):
        raise ValueError("Set ORDINAL_LEVELS to the full scale from lowest to highest; the order "
                         f"and spacing cannot be read from these ratings: {observed[:12]}")
    return list(range(int(min(observed)), int(max(observed)) + 1))


def fleiss_kappa(rating_matrix: np.ndarray) -> float:
    """Fleiss' kappa for multiple raters, categorical data.

    Args:
        rating_matrix: n_items x n_categories matrix of category counts per item
    """
    n_items, n_categories = rating_matrix.shape
    n_raters = int(rating_matrix.sum(axis=1)[0])

    p_j = rating_matrix.sum(axis=0) / (n_items * n_raters)
    P_i = (rating_matrix**2).sum(axis=1) - n_raters
    P_i = P_i / (n_raters * (n_raters - 1))

    P_bar = P_i.mean()
    P_e = (p_j**2).sum()

    if P_e == 1:
        return np.nan    # only one category was used: 0/0, undefined, as for Cohen's kappa
    return (P_bar - P_e) / (1 - P_e)


def compute_icc(df: pd.DataFrame, cols: list,
                model: str = "two-way", type_: str = "agreement") -> float:
    """Compute Intraclass Correlation Coefficient.

    Args:
        model: "one-way", "two-way" (random), or "two-way-mixed"
        type_: "consistency" or "agreement" (only for two-way)
    Returns: ICC value
    """
    ratings = df[cols].values.astype(float)
    ratings = ratings - ratings.flat[0]    # an ICC ignores a common offset; identical ratings become exact zeros
    n_subjects, n_raters = ratings.shape

    grand_mean = ratings.mean()

    ss_total = np.sum((ratings - grand_mean) ** 2)
    row_means = ratings.mean(axis=1)
    col_means = ratings.mean(axis=0)

    ss_rows = n_raters * np.sum((row_means - grand_mean) ** 2)
    ss_cols = n_subjects * np.sum((col_means - grand_mean) ** 2)
    ss_error = ss_total - ss_rows - ss_cols
    # A component without variance can be left as rounding noise, and noise / noise looks like an
    # ICC. Set it to 0, so that an ICC with no variance behind it is 0/0 = NaN (undefined).
    noise = 1e-12 * ss_total
    ss_total, ss_rows, ss_cols, ss_error = (
        np.float64(0) if abs(ss) <= noise else ss for ss in (ss_total, ss_rows, ss_cols, ss_error))

    ms_rows = ss_rows / (n_subjects - 1)
    ms_cols = ss_cols / (n_raters - 1) if n_raters > 1 else 0
    ms_error = ss_error / ((n_subjects - 1) * (n_raters - 1)) if (n_subjects > 1 and n_raters > 1) else 0

    if model == "one-way":
        ms_within = (ss_total - ss_rows) / (n_subjects * (n_raters - 1))
        icc = (ms_rows - ms_within) / (ms_rows + (n_raters - 1) * ms_within)
    elif model in ("two-way", "two-way-mixed"):
        if type_ == "agreement":
            icc = (ms_rows - ms_error) / (
                ms_rows + (n_raters - 1) * ms_error +
                n_raters * (ms_cols - ms_error) / n_subjects
            )
        else:  # consistency
            icc = (ms_rows - ms_error) / (ms_rows + (n_raters - 1) * ms_error)
    else:
        raise ValueError(f"Unknown model: {model}")

    return icc


def ci_text(lo: float, hi: float, note: str = "") -> str:
    ci = "not estimable" if np.isnan(lo) or np.isnan(hi) else f"({lo:.3f}-{hi:.3f})"
    return f"{ci}; {note}" if note else ci


def resample_note(used: int, requested: int, alpha: float = 0.05, what: str = "") -> str:
    """Print how many bootstrap resamples gave a value; return a note for the table and the
    text, empty when all did.

    Resamples do not fail at random: they fail when they miss the rare category or the few
    events, so an interval from the rest can mislead. The mark appears above alpha / 2 because
    a percentile limit has only that share of the resamples beyond it: with more missing, the
    limit could lie anywhere. That cut-off follows from the arithmetic; it is not a published rule.
    """
    print(f"  Bootstrap{what}: {used} of {requested} resamples usable.")
    if used == requested:
        return ""
    if (requested - used) / requested > alpha / 2:
        print(f"  ⚠ {100 * (requested - used) / requested:.1f}% of the resamples gave no value. They "
              "are unlikely to be a random subset (rare category, few events), so the interval may "
              "mislead. Find out why they failed, and report the number with the interval.")
    return f"{used} of {requested} bootstrap resamples usable"


def bootstrap_ci(data: pd.DataFrame, cols: list, metric_func,
                 n_bootstrap: int = 1000, alpha: float = 0.05,
                 **kwargs) -> tuple:
    """Bootstrap confidence interval for any agreement metric: (low, high, note).

    `note` is empty when every resample gave a value; otherwise it says how many did, and
    belongs beside the interval. With fewer than half usable (our convention, not a published
    rule) no interval is given."""
    n = len(data)
    boot_values = []
    errors = {}

    for _ in range(n_bootstrap):
        idx = np.random.choice(n, size=n, replace=True)
        boot_data = data.iloc[idx]
        try:
            val = metric_func(boot_data, cols, **kwargs)
            if np.isfinite(val):
                boot_values.append(val)
        except Exception as e:
            errors[f"{type(e).__name__}: {e}"] = errors.get(f"{type(e).__name__}: {e}", 0) + 1

    note = resample_note(len(boot_values), n_bootstrap, alpha)
    for message, count in errors.items():
        print(f"    {count} resample(s) stopped with {message}")
    if len(boot_values) < max(10, n_bootstrap / 2):
        print("  ⚠ Too few usable resamples for a CI; reported as not estimable.")
        return (np.nan, np.nan, note)

    boot_values = np.array(boot_values)
    if np.ptp(boot_values) < 1e-9:
        # Perfect agreement in the sample: every resample repeats it. An interval of zero
        # width would claim certainty the sample does not give.
        print("  ⚠ Every bootstrap resample gives the same value, so the bootstrap cannot give "
              "a CI; reported as not estimable.")
        return (np.nan, np.nan, note)
    ci_lo = np.percentile(boot_values, 100 * alpha / 2)
    ci_hi = np.percentile(boot_values, 100 * (1 - alpha / 2))
    return (ci_lo, ci_hi, note)


def bland_altman_plot(r1: np.ndarray, r2: np.ndarray,
                      name1: str, name2: str, output_dir: str) -> dict:
    """Generate Bland-Altman plot for two continuous raters."""
    mean_vals = (r1 + r2) / 2
    diff_vals = r1 - r2
    mean_diff = diff_vals.mean()
    std_diff = diff_vals.std(ddof=1)

    loa_upper = mean_diff + 1.96 * std_diff
    loa_lower = mean_diff - 1.96 * std_diff

    fig, ax = plt.subplots(figsize=(3.5, 3.5))
    ax.scatter(mean_vals, diff_vals, s=15, alpha=0.6, color="#0072B2", edgecolors="none")
    ax.axhline(mean_diff, color="#D55E00", linewidth=1, label=f"Mean: {mean_diff:.2f}")
    ax.axhline(loa_upper, color="#D55E00", linewidth=0.8, linestyle="--",
               label=f"+1.96 SD: {loa_upper:.2f}")
    ax.axhline(loa_lower, color="#D55E00", linewidth=0.8, linestyle="--",
               label=f"-1.96 SD: {loa_lower:.2f}")
    ax.set_xlabel(f"Mean of {name1} and {name2}")
    ax.set_ylabel(f"Difference ({name1} - {name2})")
    ax.legend(fontsize=7, loc="upper right")

    fig.tight_layout()
    pdf_path = os.path.join(output_dir, "bland_altman.pdf")
    png_path = os.path.join(output_dir, "bland_altman.png")
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight")
    fig.savefig(png_path, format="png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {pdf_path}")
    print(f"Saved: {png_path}")

    return {
        "mean_diff": mean_diff,
        "sd_diff": std_diff,
        "loa_lower": loa_lower,
        "loa_upper": loa_upper,
    }


def _icc_for_bootstrap(data, cols, model="two-way", type_="agreement"):
    """Wrapper for ICC to use with bootstrap_ci."""
    return compute_icc(data, cols, model=model, type_=type_)


def rating_counts(data: pd.DataFrame, cols: list, categories: list) -> np.ndarray:
    """n_items x n_categories matrix of how many raters chose each category."""
    counts = np.zeros((len(data), len(categories)))
    for j, cat in enumerate(categories):
        counts[:, j] = (data[cols] == cat).sum(axis=1).values
    return counts


def _fleiss_for_bootstrap(data, cols, categories=()):
    """Wrapper for Fleiss' kappa to use with bootstrap_ci."""
    return fleiss_kappa(rating_counts(data, cols, list(categories)))


def _wkappa_for_bootstrap(data, cols, weights="linear", levels=None):
    """Wrapper for weighted kappa to use with bootstrap_ci."""
    r1, r2 = data[cols[0]].values, data[cols[1]].values
    mask = ~(pd.isna(r1) | pd.isna(r2))
    if mask.sum() < 2:
        return np.nan
    return cohens_weighted_kappa(r1[mask], r2[mask], weights=weights, levels=levels)


def _kappa_for_bootstrap_2raters(data, cols):
    """Wrapper for Cohen's kappa to use with bootstrap_ci."""
    r1 = data[cols[0]].values
    r2 = data[cols[1]].values
    mask = ~(pd.isna(r1) | pd.isna(r2))
    if mask.sum() < 2:
        return np.nan
    return cohens_kappa(r1[mask], r2[mask])


def analyze_categorical(df: pd.DataFrame, cols: list, output_dir: str) -> list:
    """Run agreement analysis for categorical data."""
    results = []
    n_raters = len(cols)
    n_items = len(df)

    if n_raters == 2:
        r1 = df[cols[0]].values
        r2 = df[cols[1]].values
        mask = ~(pd.isna(r1) | pd.isna(r2))
        r1_clean, r2_clean = r1[mask], r2[mask]

        kappa = cohens_kappa(r1_clean, r2_clean)
        ci_lo, ci_hi, note = bootstrap_ci(df, cols, _kappa_for_bootstrap_2raters,
                                           n_bootstrap=BOOTSTRAP_N, alpha=ALPHA)

        results.append({
            "Metric": "Cohen's kappa",
            "Value": f"{kappa:.3f}",
            "95% CI": ci_text(ci_lo, ci_hi, note),
            "Interpretation": interpret_kappa(kappa),
            "n_items": int(mask.sum()),
            "n_raters": 2,
        })

        pct_agree = np.mean(r1_clean == r2_clean)
        results.append({
            "Metric": "Percent agreement",
            "Value": f"{pct_agree:.3f}",
            "95% CI": "",
            "Interpretation": "",
            "n_items": int(mask.sum()),
            "n_raters": 2,
        })
    else:
        # Fleiss' formula assumes every item has the same number of ratings
        complete = df.dropna(subset=cols)
        if len(complete) < n_items:
            print(f"  Fleiss' kappa: {n_items - len(complete)} item(s) with a missing "
                  "rating excluded (complete cases).")
        categories = sorted(set(pd.concat([complete[c] for c in cols]).unique()), key=str)
        fk = fleiss_kappa(rating_counts(complete, cols, categories))
        ci_lo, ci_hi, note = bootstrap_ci(complete, cols, _fleiss_for_bootstrap,
                                          n_bootstrap=BOOTSTRAP_N, alpha=ALPHA,
                                          categories=tuple(categories))
        results.append({
            "Metric": "Fleiss' kappa",
            "Value": f"{fk:.3f}",
            "95% CI": ci_text(ci_lo, ci_hi, note),
            "Interpretation": interpret_kappa(fk),
            "n_items": len(complete),
            "n_raters": n_raters,
        })

    return results


def analyze_continuous(df: pd.DataFrame, cols: list, output_dir: str) -> list:
    """Run agreement analysis for continuous data."""
    results = []
    n_raters = len(cols)
    complete = df.dropna(subset=cols)   # the ANOVA ICC needs every rater on every item
    if len(complete) < len(df):
        print(f"  ICC: {len(df) - len(complete)} item(s) with a missing rating excluded.")

    labels = {"agreement": "ICC(A,1) two-way random, absolute agreement, single rater",
              "consistency": "ICC(C,1) two-way, consistency, single rater"}
    for type_ in ["agreement", "consistency"]:
        icc = compute_icc(complete, cols, model="two-way", type_=type_)
        ci_lo, ci_hi, note = bootstrap_ci(complete, cols, _icc_for_bootstrap,
                                           n_bootstrap=BOOTSTRAP_N, alpha=ALPHA,
                                           model="two-way", type_=type_)
        results.append({
            "Metric": labels[type_],
            "Value": f"{icc:.3f}",
            "95% CI": ci_text(ci_lo, ci_hi, note),
            "Interpretation": interpret_icc(icc),
            "Quality": type_,
            "n_items": len(complete),
            "n_raters": n_raters,
        })

    if n_raters == 2:
        r1 = df[cols[0]].values.astype(float)
        r2 = df[cols[1]].values.astype(float)
        mask = ~(np.isnan(r1) | np.isnan(r2))
        ba = bland_altman_plot(r1[mask], r2[mask], cols[0], cols[1], output_dir)
        n_ba = int(mask.sum())
        half = stats.t.ppf(1 - ALPHA / 2, n_ba - 1) * ba["sd_diff"] / np.sqrt(n_ba)
        if ba["sd_diff"] < 1e-12:    # identical differences: an interval would have no width
            half = np.nan
        results.append({
            "Metric": "Bland-Altman bias (mean difference)",
            "Value": f"{ba['mean_diff']:.3f}",
            "95% CI": ("not estimable; " if np.isnan(half) else
                       f"({ba['mean_diff'] - half:.3f} to {ba['mean_diff'] + half:.3f}); ") +
                      f"LoA {ba['loa_lower']:.3f} to {ba['loa_upper']:.3f}",
            "Interpretation": "",
            "n_items": n_ba,
            "n_raters": 2,
        })

    return results


def analyze_ordinal(df: pd.DataFrame, cols: list, output_dir: str) -> list:
    """Run agreement analysis for ordinal data (weighted kappa + ICC)."""
    results = []
    levels = ordinal_levels(pd.concat([df[c] for c in cols]), ORDINAL_LEVELS)
    print(f"  Ordinal scale, lowest to highest: {levels}")
    if not ORDINAL_LEVELS:
        unused = [lv for lv in levels if not (df[cols] == lv).any().any()]
        if unused:
            print(f"  ⚠ Nobody used {unused}; counted as categories of the scale. If the scale "
                  "does not have them, set ORDINAL_LEVELS.")

    if len(cols) == 2:
        r1 = df[cols[0]].values
        r2 = df[cols[1]].values
        mask = ~(pd.isna(r1) | pd.isna(r2))
        r1_clean, r2_clean = r1[mask], r2[mask]

        for weight in ["linear", "quadratic"]:
            wk = cohens_weighted_kappa(r1_clean, r2_clean, weights=weight, levels=levels)
            ci_lo, ci_hi, note = bootstrap_ci(df, cols, _wkappa_for_bootstrap,
                                              n_bootstrap=BOOTSTRAP_N, alpha=ALPHA,
                                              weights=weight, levels=levels)
            results.append({
                "Metric": f"Weighted kappa ({weight})",
                "Value": f"{wk:.3f}",
                "95% CI": ci_text(ci_lo, ci_hi, note),
                "Interpretation": interpret_kappa(wk),
                "n_items": int(mask.sum()),
                "n_raters": 2,
            })

    if any(isinstance(lv, str) for lv in levels):   # ICC on the ranks of a text scale
        df = df.assign(**{c: df[c].map({lv: i + 1 for i, lv in enumerate(levels)}) for c in cols})
        print("  ICC and Bland-Altman use the category ranks (1 = lowest).")
    results.extend(analyze_continuous(df, cols, output_dir))
    return results


def save_results(results: list, output_dir: str) -> None:
    """Save agreement metrics as CSV and print formatted output."""
    df = pd.DataFrame(results)
    csv_path = os.path.join(output_dir, "agreement_table.csv")
    df.to_csv(csv_path, index=False)
    print(f"\nSaved: {csv_path}")
    print("\n--- Agreement Analysis Results ---\n")
    print(df.to_string(index=False))


def print_results_text(results: list, data_type: str) -> None:
    """Print manuscript-ready text for Results section."""
    print("\n--- Results Text (copy-paste ready) ---\n")

    for r in results:
        metric = r["Metric"]
        value = r["Value"]
        ci = r.get("95% CI", "")
        interp = r.get("Interpretation", "")
        n_items = r.get("n_items", "")
        n_raters = r.get("n_raters", "")

        text = f"{metric} was {value}"
        if ci:
            text += f" (95% CI: {ci})"
        if interp:
            # a consistency ICC ignores systematic rater offsets: it is not agreement
            quality = "consistency" if r.get("Quality") == "consistency" else "agreement"
            text += f", a point estimate in the {interp} {quality} band"
        text += f" (n = {n_items} items, {n_raters} raters)."
        print(text)
    print()


# === MAIN ===
if __name__ == "__main__":
    print("=" * 60)
    print("Inter-rater Agreement Analysis")
    print("=" * 60)

    df = load_data(INPUT_FILE)
    print(f"\nLoaded: {INPUT_FILE} ({df.shape[0]} rows, {df.shape[1]} columns)")

    if not RATER_COLS:
        RATER_COLS = [c for c in df.columns if c.lower().startswith("rater")]
        if not RATER_COLS:
            RATER_COLS = list(df.columns)
        print(f"Using rater columns: {RATER_COLS}")

    if DATA_TYPE not in ("categorical", "ordinal", "continuous"):
        raise ValueError(
            "Set DATA_TYPE to 'categorical' (nominal), 'ordinal' or 'continuous' from the "
            f"rating scale's definition. Stored ratings: {describe_values(df, RATER_COLS)}.")
    print(f"Data type: {DATA_TYPE}")
    print(f"Items: {len(df)}, Raters: {len(RATER_COLS)}")

    for col in RATER_COLS:
        n_miss = df[col].isna().sum()
        if n_miss > 0:
            print(f"  Missing in {col}: {n_miss} ({100*n_miss/len(df):.1f}%)")

    if DATA_TYPE == "categorical":
        results = analyze_categorical(df, RATER_COLS, OUTPUT_DIR)
    elif DATA_TYPE == "ordinal":
        results = analyze_ordinal(df, RATER_COLS, OUTPUT_DIR)
    elif DATA_TYPE == "continuous":
        results = analyze_continuous(df, RATER_COLS, OUTPUT_DIR)
    else:
        raise ValueError(f"Unknown data type: {DATA_TYPE}")

    save_results(results, OUTPUT_DIR)
    print_results_text(results, DATA_TYPE)

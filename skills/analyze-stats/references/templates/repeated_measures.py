"""
Template: Repeated Measures / Mixed Models Analysis
Supports RM ANOVA, Linear Mixed Models (LMM), and GEE for longitudinal data.
Generates spaghetti plots, model summaries, and Time x Group interaction results.

Usage:
    Modify the CONFIGURATION section below, then run:
        python repeated_measures.py

Input:  CSV in wide or long format with repeated measurements
Output: model summary, spaghetti plot PDF/PNG, group mean trajectory plot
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

try:
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    print(f"statsmodels: {sm.__version__}")
except ImportError:
    print("Error: statsmodels not installed. Install with: pip install statsmodels")
    sys.exit(1)

try:
    import pingouin as pg
    print(f"pingouin: {pg.__version__}")
except ImportError:
    print("Warning: pingouin not installed. RM ANOVA unavailable. Install: pip install pingouin")
    pg = None

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

STYLE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "style", "figure_style.mplstyle")
if os.path.exists(STYLE_PATH):
    plt.style.use(STYLE_PATH)


# === CONFIGURATION ===
CONFIG = {
    # Data
    "data_path": "data.csv",
    "output_dir": ".",
    "data_format": "wide",  # "wide" or "long"

    # Variables (for wide format)
    "id_col": "subject_id",
    "group_col": "group",                # between-subject factor (optional, None if single group)
    "time_columns": ["t0", "t1", "t2", "t3"],  # column names for each time point
    # Actual time of each column (e.g. weeks [0, 2, 6, 12]). None = visit index
    # 0, 1, 2, ... which assumes equally spaced visits -- a slope is then "per visit".
    "time_values": None,
    "outcome_name": "score",             # name for the outcome in long format

    # Variables (for long format) -- used if data_format == "long"
    "time_col": "time",
    "outcome_col": "score",

    # Analysis method: "rm_anova", "lmm", "gee"
    "method": "lmm",

    # Time in the fixed effects: False = linear in time; True = one mean per visit
    # (categorical time), no linearity assumption -- preferred for a few fixed visits
    # (Fitzmaurice, Laird & Ware, Applied Longitudinal Analysis). This is not an MMRM: that
    # needs an unstructured within-subject covariance (R mmrm::mmrm or nlme::gls)
    "time_as_factor": False,

    # LMM options: "intercept_slope" or "intercept". A random intercept alone assumes every
    # subject changes at the same rate; when they do not, the time and time x group CIs are
    # too narrow (Schielzeth & Forstmeier 2009, doi:10.1093/beheco/arn145). With two visits
    # a slope variance cannot be separated from the residual, so the intercept model is used.
    "random_effects": "intercept_slope",

    # GEE options: "gaussian" (continuous), "binomial" (0/1), "poisson" (counts)
    "gee_family": "gaussian",

    # Covariates (optional, for LMM/GEE only)
    "covariates": [],
}


# === HELPER FUNCTIONS ===

def wide_to_long(df, id_col, group_col, time_columns, outcome_name, time_values=None):
    """Convert wide format to long format."""
    if group_col and group_col in df.columns:
        id_vars = [id_col, group_col]
    else:
        id_vars = [id_col]

    df_long = df.melt(
        id_vars=id_vars,
        value_vars=time_columns,
        var_name="time_label",
        value_name=outcome_name
    )

    # Numeric time: the actual times if given, else the visit index
    if time_values is None:
        print("⚠ time = visit index 0..k-1 (equal spacing assumed); set "
              "CONFIG['time_values'] to the actual times if visits are unequally spaced.")
        time_values = list(range(len(time_columns)))
    if len(time_values) != len(time_columns):
        raise ValueError("time_values must have one entry per time column")
    time_map = dict(zip(time_columns, time_values))
    df_long["time"] = df_long["time_label"].map(time_map)

    return df_long


def plot_spaghetti(df_long, id_col, time_col, outcome_col, group_col, output_dir):
    """Generate spaghetti plot showing individual trajectories."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Left: individual trajectories
    ax = axes[0]
    if group_col and group_col in df_long.columns:
        groups = df_long[group_col].unique()
        colors = plt.cm.tab10(np.linspace(0, 1, len(groups)))
        for grp, color in zip(groups, colors):
            grp_data = df_long[df_long[group_col] == grp]
            for subj_id in grp_data[id_col].unique():
                subj = grp_data[grp_data[id_col] == subj_id]
                ax.plot(subj[time_col], subj[outcome_col], alpha=0.2, color=color, linewidth=0.5)
            # Add group label
            ax.plot([], [], color=color, alpha=0.5, label=f"{grp}")
        ax.legend(title=group_col)
    else:
        for subj_id in df_long[id_col].unique():
            subj = df_long[df_long[id_col] == subj_id]
            ax.plot(subj[time_col], subj[outcome_col], alpha=0.15, color="steelblue", linewidth=0.5)

    ax.set_xlabel("Time")
    ax.set_ylabel(outcome_col)
    ax.set_title("Individual Trajectories")

    # Right: group means with error bars
    ax = axes[1]
    if group_col and group_col in df_long.columns:
        for grp, color in zip(groups, colors):
            grp_data = df_long[df_long[group_col] == grp]
            means = grp_data.groupby(time_col)[outcome_col].mean()
            sems = grp_data.groupby(time_col)[outcome_col].sem()
            ax.errorbar(means.index, means.values, yerr=1.96 * sems.values,
                        marker="o", capsize=4, label=f"{grp}", color=color)
        ax.legend(title=group_col)
    else:
        means = df_long.groupby(time_col)[outcome_col].mean()
        sems = df_long.groupby(time_col)[outcome_col].sem()
        ax.errorbar(means.index, means.values, yerr=1.96 * sems.values,
                    marker="o", capsize=4, color="steelblue")

    ax.set_xlabel("Time")
    ax.set_ylabel(f"{outcome_col} (mean ± 95% CI)")
    ax.set_title("Group Mean Trajectories")

    plt.tight_layout()
    for ext in ["pdf", "png"]:
        fig.savefig(os.path.join(output_dir, f"trajectories.{ext}"),
                    dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: trajectories.pdf/.png")


def run_rm_anova(df_long, id_col, time_col, outcome_col, group_col):
    """Run repeated measures ANOVA with Greenhouse-Geisser correction."""
    if pg is None:
        print("Error: pingouin package required for RM ANOVA. Install: pip install pingouin")
        return None

    print(f"\n{'='*60}")
    print("REPEATED MEASURES ANOVA")
    print(f"{'='*60}")

    # Missing data check
    n_subjects = df_long[id_col].nunique()
    n_timepoints = df_long[time_col].nunique()
    n_expected = n_subjects * n_timepoints
    n_actual = len(df_long.dropna(subset=[outcome_col]))
    n_missing = n_expected - n_actual
    if n_missing > 0:
        pct_missing = 100 * n_missing / n_expected
        print(f"⚠ Missing observations: {n_missing}/{n_expected} ({pct_missing:.1f}%)")
        if pct_missing > 5:
            print("⚠ > 5% missing. RM ANOVA uses complete cases only. Consider LMM instead.")
        # Drop incomplete subjects
        complete_subjects = df_long.groupby(id_col)[outcome_col].count()
        complete_ids = complete_subjects[complete_subjects == n_timepoints].index
        df_long = df_long[df_long[id_col].isin(complete_ids)]
        print(f"  Complete subjects: {len(complete_ids)}/{n_subjects}")

    if group_col and group_col in df_long.columns:
        # Mixed ANOVA (between + within)
        aov = pg.mixed_anova(
            data=df_long, dv=outcome_col, within=time_col,
            between=group_col, subject=id_col, correction=True
        )
    else:
        # One-way RM ANOVA
        aov = pg.rm_anova(
            data=df_long, dv=outcome_col, within=time_col,
            subject=id_col, correction=True
        )

    print(f"\nRM ANOVA Results:")
    print(aov.to_string())

    # Sphericity check (Mauchly's test) via pingouin
    spher = pg.sphericity(
        data=df_long, dv=outcome_col, within=time_col,
        subject=id_col
    )
    if isinstance(spher, tuple):
        spher_result, W, chi2, dof, pval = spher
    else:
        spher_result = spher
        pval = None

    print(f"\nMauchly's sphericity test: {'Passed' if spher_result else 'Violated'}")
    if pval is not None:
        print(f"  P = {pval:.3f}")
    if not spher_result:
        print("  → Greenhouse-Geisser correction applied (see eps column)")

    # Post-hoc pairwise comparisons (pingouin 0.6+ writes p_unc / p_corr for p-unc / p-corr)
    if group_col and group_col in df_long.columns:
        print(f"\n--- Post-hoc: Time within each group ---")
        for grp in df_long[group_col].unique():
            grp_data = df_long[df_long[group_col] == grp]
            pw = pg.pairwise_tests(
                data=grp_data, dv=outcome_col, within=time_col,
                subject=id_col, padjust="bonf"
            )
            print(f"\nGroup: {grp}")
            pw = pw.rename(columns={"p-unc": "p_unc", "p-corr": "p_corr"})
            shown = [c for c in ["Contrast", "A", "B", "T", "p_unc", "p_corr"] if c in pw.columns]
            print(pw[shown].to_string(index=False))

    return aov


def fixed_effects(time_col, group_col, covariates, columns, time_as_factor):
    """Fixed-effect terms: time (linear or categorical), group, time x group."""
    t = f"C({time_col})" if time_as_factor else time_col
    parts = [t]
    if group_col and group_col in columns:
        parts += [group_col, f"{t}:{group_col}"]
    return parts + list(covariates)


def gls_covariance(model, result):
    """Covariance of the fixed effects, (sum X' V^-1 X)^-1 at the estimated variance components.

    statsmodels takes its SEs from the inverse Hessian over ALL parameters. Near a zero variance
    that is unstable: the same fit can then print an SE several times too large or too small.
    """
    info = 0
    for x, z in zip(model.exog_li, model.exog_re_li):
        v = z @ np.asarray(result.cov_re) @ z.T + result.scale * np.eye(len(z))
        info = info + x.T @ np.linalg.solve(v, x)
    return np.linalg.inv(info)


def run_lmm(df_long, id_col, time_col, outcome_col, group_col, random_effects, covariates,
            time_as_factor=False):
    """Run Linear Mixed Model."""
    print(f"\n{'='*60}")
    print("LINEAR MIXED MODEL")
    print(f"{'='*60}")

    # A likelihood-based LMM uses every OBSERVED row, so a missed visit costs that row and
    # not the subject. mixedlm does not drop incomplete rows itself: it stops with an error.
    used = [id_col, time_col, outcome_col] + list(covariates)
    if group_col and group_col in df_long.columns:
        used.append(group_col)
    n_rows, n_subj = len(df_long), df_long[id_col].nunique()
    n_no_outcome = int(df_long[outcome_col].isna().sum())
    df_long = df_long.dropna(subset=used)
    n_dropped = n_rows - len(df_long)
    if n_dropped:
        print(f"Rows used: {len(df_long)}/{n_rows}; subjects: {df_long[id_col].nunique()}/{n_subj}. "
              f"Left out: {n_no_outcome} with no outcome, {n_dropped - n_no_outcome} with an "
              "outcome but no ID, time, group or covariate value.")
        print("  Missing outcomes are handled under MAR; rows lost to a missing group or "
              "covariate are a complete-case loss (see analysis_guides/missing_data.md).")

    # Build formula
    fixed_parts = fixed_effects(time_col, group_col, covariates, df_long.columns,
                                time_as_factor)

    formula = f"{outcome_col} ~ " + " + ".join(fixed_parts)
    print(f"Formula: {formula}")

    # Random effects
    if random_effects == "intercept_slope" and not pd.api.types.is_numeric_dtype(df_long[time_col]):
        print(f"⚠ {time_col} holds labels, not numbers, so a random slope over time cannot be "
              "fitted; using a random intercept. Give the visit times as numbers to fit it.")
        random_effects = "intercept"
    elif random_effects == "intercept_slope" and df_long[time_col].nunique() < 3:
        print("Two visits: a random slope cannot be separated from the residual; "
              "using a random intercept.")
        random_effects = "intercept"
    if random_effects == "intercept_slope":
        # The random slope runs over time rescaled to 0-1. That is the same model, but with raw
        # days or months the optimizer can stop at a wrong solution, report convergence, and give
        # SEs many times too large. Fixed effects stay in the original time unit.
        t_min, t_max = df_long[time_col].min(), df_long[time_col].max()
        df_long = df_long.assign(time_0to1=(df_long[time_col] - t_min) / (t_max - t_min))
        re_formula = "~time_0to1"
        print(f"Random effects: intercept + slope (slope variance per {t_max - t_min:g} units of "
              f"{time_col}, the whole follow-up)")
    else:
        re_formula = "~1"
        print(f"Random effects: intercept only")
        if df_long[time_col].nunique() >= 3:
            print("⚠ This assumes every subject changes at the same rate. If they do not, the "
                  "time and time x group CIs are too narrow and P values too small.")

    # Fit model
    try:
        model = smf.mixedlm(formula, data=df_long, groups=df_long[id_col],
                             re_formula=re_formula)
        # Near a zero variance the gradient optimizers can stop early and still report success.
        # Fit with each one (powell needs no gradient) and keep the highest converged likelihood.
        # One of them can stop with "Singular matrix" where another fits, above all with two visits.
        fits, errors = [], []
        for m in ("bfgs", "lbfgs", "cg", "powell"):
            try:
                fit = model.fit(reml=True, method=m)
            except (np.linalg.LinAlgError, ValueError) as e:
                errors.append(f"{m}: {e}")
                continue
            if fit.converged and np.isfinite(fit.llf):
                fits.append(fit)
        if not fits:
            raise RuntimeError("the model did not converge" +
                               (f" ({'; '.join(errors)})" if errors else ""))
        result = max(fits, key=lambda f: f.llf)
        print(f"\nObservations: {model.nobs}; subjects: {model.n_groups}; method: REML")

        fe = result.fe_params
        se = np.sqrt(np.diag(gls_covariance(model, result)))
        z = stats.norm.ppf(0.975)
        fe_table = pd.DataFrame({
            "Variable": fe.index, "Coefficient": fe.values, "SE": se,
            "CI_lower": fe.values - z * se, "CI_upper": fe.values + z * se,
            "P_value": 2 * stats.norm.sf(np.abs(fe.values / se)),
        })

        # Extract key results
        print(f"\n--- Fixed Effects ---")
        for r in fe_table.itertuples():
            p = "P < 0.001" if r.P_value < 0.001 else f"P = {r.P_value:.3f}"
            print(f"  {r.Variable}: β = {r.Coefficient:.3f} (95% CI: {r.CI_lower:.3f} to "
                  f"{r.CI_upper:.3f}), {p}")

        # Random effects variance
        print(f"\n--- Random Effects ---")
        print(f"  Between-subject variance at the first visit: {result.cov_re.iloc[0, 0]:.4f}")
        print(f"  Residual variance: {result.scale:.4f}")
        print(f"  ICC at the first visit (approx): {result.cov_re.iloc[0, 0] / (result.cov_re.iloc[0, 0] + result.scale):.3f}")

        # Model fit
        print(f"\nREML log-likelihood: {result.llf:.1f}")

        return result, fe_table

    except Exception as e:
        if random_effects == "intercept_slope":
            print(f"⚠ Model with random slope failed: {e}")
            print("  Falling back to random intercept only. Check the result against GEE "
                  '(method = "gee"), whose robust SE does not need this assumption, and report '
                  "the simplification.")
            return run_lmm(df_long, id_col, time_col, outcome_col,
                           group_col, "intercept", covariates, time_as_factor)
        else:
            print(f"Error: LMM failed: {e}")
            return None, None


def run_gee(df_long, id_col, time_col, outcome_col, group_col, covariates,
            family="gaussian", time_as_factor=False):
    """Run Generalized Estimating Equations."""
    from statsmodels.genmod.generalized_estimating_equations import GEE
    from statsmodels.genmod.cov_struct import Exchangeable

    print(f"\n{'='*60}")
    print("GEE (Generalized Estimating Equations)")
    print(f"{'='*60}")

    # Build formula
    fixed_parts = fixed_effects(time_col, group_col, covariates, df_long.columns,
                                time_as_factor)

    formula = f"{outcome_col} ~ " + " + ".join(fixed_parts)
    print(f"Formula: {formula}")
    families = {"gaussian": sm.families.Gaussian(), "binomial": sm.families.Binomial(),
                "poisson": sm.families.Poisson()}
    if family not in families:
        raise ValueError(f"gee_family must be one of {list(families)}")
    print(f"Family: {family}" + ("  (coefficients are log-odds; exponentiate for ORs)"
                                 if family == "binomial" else
                                 "  (coefficients are log rate ratios)" if family == "poisson"
                                 else ""))

    # Sort by id and time for proper correlation structure
    df_sorted = df_long.sort_values([id_col, time_col]).reset_index(drop=True)

    # Check cluster size
    n_clusters = df_sorted[id_col].nunique()
    print(f"Number of clusters (subjects): {n_clusters}")
    if n_clusters < 30:
        print("⚠ WARNING: GEE requires >= 30-40 clusters for reliable sandwich SE.")

    # Fit with exchangeable correlation
    try:
        model = GEE.from_formula(
            formula, groups=id_col, data=df_sorted,
            cov_struct=Exchangeable(), family=families[family]
        )
        result = model.fit()
        print(f"\n{result.summary()}")

        print(f"\n--- Population-averaged Effects ---")
        for name in result.params.index:
            coef = result.params[name]
            ci = result.conf_int().loc[name]
            p = result.pvalues[name]
            print(f"  {name}: β = {coef:.3f} (95% CI: {ci[0]:.3f} to {ci[1]:.3f}), P = {p:.3f}")

        return result

    except Exception as e:
        print(f"Error: GEE failed: {e}")
        return None


# === MAIN ANALYSIS ===

def main():
    config = CONFIG
    output_dir = config["output_dir"]

    # Load data
    df = pd.read_csv(config["data_path"])
    print(f"Data loaded: {df.shape[0]} rows x {df.shape[1]} columns")

    id_col = config["id_col"]
    group_col = config.get("group_col")
    outcome_col = config.get("outcome_col", config.get("outcome_name", "score"))
    time_col = config.get("time_col", "time")

    # Convert to long format if needed
    if config["data_format"] == "wide":
        print("Converting wide → long format...")
        df_long = wide_to_long(
            df, id_col, group_col,
            config["time_columns"], config["outcome_name"],
            config.get("time_values")
        )
        outcome_col = config["outcome_name"]
        time_col = "time"
        print(f"Long format: {df_long.shape[0]} rows")
    else:
        df_long = df.copy()

    # Summary
    n_subjects = df_long[id_col].nunique()
    n_timepoints = df_long[time_col].nunique()
    print(f"\nSubjects: {n_subjects}")
    print(f"Time points: {n_timepoints}")
    if group_col and group_col in df_long.columns:
        print(f"Groups: {df_long[group_col].value_counts().to_dict()}")

    # Missing data report
    n_expected = n_subjects * n_timepoints
    n_observed = df_long[outcome_col].notna().sum()
    n_missing = n_expected - n_observed
    print(f"Observations: {n_observed}/{n_expected} ({100*n_missing/n_expected:.1f}% missing)")

    # Descriptive statistics per time point
    print(f"\n--- Descriptive Statistics by Time ---")
    desc = df_long.groupby(time_col)[outcome_col].agg(["count", "mean", "std"])
    print(desc.to_string())

    if group_col and group_col in df_long.columns:
        print(f"\n--- By Group and Time ---")
        desc_grp = df_long.groupby([group_col, time_col])[outcome_col].agg(["count", "mean", "std"])
        print(desc_grp.to_string())

    # Spaghetti plot
    plot_spaghetti(df_long, id_col, time_col, outcome_col, group_col, output_dir)

    # Run analysis
    method = config["method"]
    if method == "rm_anova":
        result = run_rm_anova(df_long, id_col, time_col, outcome_col, group_col)
    elif method == "lmm":
        result, fe_table = run_lmm(
            df_long, id_col, time_col, outcome_col, group_col,
            config["random_effects"], config.get("covariates", []),
            config.get("time_as_factor", False)
        )
        if fe_table is None:
            sys.exit(1)
        fe_table.to_csv(os.path.join(output_dir, "lmm_results.csv"), index=False)
        print(f"Saved: lmm_results.csv")
    elif method == "gee":
        result = run_gee(
            df_long, id_col, time_col, outcome_col, group_col,
            config.get("covariates", []), config.get("gee_family", "gaussian"),
            config.get("time_as_factor", False)
        )
    else:
        print(f"Error: Unknown method '{method}'")
        sys.exit(1)

    print(f"\n{'='*60}")
    print("Repeated measures analysis complete.")


if __name__ == "__main__":
    main()

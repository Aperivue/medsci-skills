"""
Template: Multiverse (specification-curve) analysis
Runs the defensible alternative analyses of ONE question and shows how far the estimate moves
and which choice moves it. Read references/analysis_guides/multiverse.md first.

Usage:
    python multiverse_analysis.py demo --kind cohort --out demo      # SYNTHETIC data + example config
    python multiverse_analysis.py plan --config multiverse.json      # list every analysis; no results
    python multiverse_analysis.py run  --config multiverse.json      # run them all

`plan` writes multiverse_plan.json beside the config, before any result exists. `run` needs that
file and reports every difference between it and the config.

Config (JSON; `demo` writes a complete example):
    question, status, weakens_if     text; status as in analysis_plan.md section 4
    data                             CSV, one row per independent unit (or give `cluster`)
    scale                            "difference" (no effect = 0) or "ratio" (no effect = 1)
    decision_value, decision_source  size that would change practice and where it comes from, or null
    fit                              "risk_difference", "auc_difference" or "my_file.py:my_function"
    base                             settings shared by every analysis
    choices                          [{name, changes_target: "no" | "yes" | "unsure", why,
                                       options: {label: {setting: value}}}]
    primary                          {choice name: option label}
    skip                             [{when: {choice name: option label}, reason}]   (optional)
    Lists (covariates) are joined across base and options, `filter` conditions are combined with
    "and", and any other setting may be given only once.

A custom fit is a function fit(df, **settings) that returns a dict with estimate, ci_lower, ci_upper
and n (optional: events, detail, rows = a fingerprint of the rows used) and raises an exception when the analysis cannot be estimated. If it draws random numbers, it must
set its own seed, the same in every analysis.

Output (output_dir, default "multiverse_output"): multiverse_results.csv (every planned analysis,
failed ones included), multiverse_summary.md, one figure per target number (PDF, PNG).
"""

import argparse
import datetime
import hashlib
import importlib.util
import inspect
import itertools
import json
import os
import re
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import stats

SEED = 42
STATUSES = ("pre-specified", "decided now, before results", "decided after results were seen",
            "timing unknown", "reanalysis of published data")
Z = stats.norm.ppf(0.975)
MISSING = ["", "NA", "N/A", "n/a", "#N/A", "<NA>", "NaN", "nan", "-NaN", "-nan", "NULL", "null"]
RESULT_COLUMNS = ["estimate", "ci_lower", "ci_upper", "n", "events", "rows", "detail"]


class ConfigError(Exception):
    pass


# === BUNDLED ANALYSES ===

def _interval(estimate, influence, cluster):
    """95% CI from influence values. With clusters: summed within cluster, t with clusters - 1 df."""
    factor, critical = 1.0, Z
    if cluster is not None:
        influence = pd.Series(influence).groupby(np.asarray(cluster)).sum().to_numpy()
        k = len(influence)
        if k < 2:
            raise ValueError("fewer than 2 clusters")
        factor, critical = np.sqrt(k / (k - 1)), stats.t.ppf(0.975, k - 1)
        if k < 40:
            warnings.warn(f"only {k} clusters: the interval may be too narrow")
    half = critical * factor * float(np.sqrt(np.sum(influence ** 2)))
    return {"estimate": estimate, "ci_lower": estimate - half, "ci_upper": estimate + half}


def _binary(values, name):
    values = values.astype(float).to_numpy()
    if not np.isin(values, (0, 1)).all():
        raise ValueError(f"{name} must be coded 0/1")
    if values.min() == values.max():
        raise ValueError(f"{name} has only one value in this sample")
    return values


def _fingerprint(labels):
    """Short code for a set of rows: two analyses with the same code used the same rows."""
    return hashlib.sha256(",".join(map(str, sorted(labels))).encode()).hexdigest()[:10]


def _logistic(y, X, what):
    """Unpenalised logistic fit. Raises where the software would return a number that means nothing."""
    import statsmodels.api as sm
    if np.linalg.matrix_rank(X) < X.shape[1]:
        raise ValueError(f"{what}: collinear covariates")
    fit = sm.GLM(y, X, family=sm.families.Binomial()).fit()
    p = np.asarray(fit.fittedvalues)
    if p.min() < 1e-8 or p.max() > 1 - 1e-8:
        raise ValueError(f"{what}: fitted probability of 0 or 1 (separation: a covariate group is all or none)")
    if not fit.converged:
        raise ValueError(f"{what}: did not converge")
    bread = np.linalg.inv((X * (p * (1 - p))[:, None]).T @ X)
    return np.asarray(fit.params), p, (X * (y - p)[:, None]) @ bread


def risk_difference(df, *, outcome, treatment, covariates, method, target, truncate=None, cluster=None):
    """Adjusted risk difference, treated minus untreated.

    method  "standardise": logistic outcome model, risks averaged with everyone treated and untreated
            "weight": inverse-probability weighting on a logistic propensity score
    target  "all" (everyone in the sample) or "treated" (patients like the treated ones)
    covariates  patsy terms, for example "age", "C(stage)", "bs(age, df=4)"
    truncate    percentile at which weights are capped, for example 99 (weight only). A cap leaves some
                confounding in place, more so the lower it is and the stronger the confounding

    The SE uses influence functions, so it includes the estimation of the model or propensity score.
    The cap is treated as fixed. In simulations with caps from the 80th to the 99th percentile the SE
    was still within 1% of the true one; what a cap adds is bias, which no interval shows.
    A risk difference is used, not an odds ratio: an OR changes with the covariates in the model
    even without confounding, so ORs from different covariate sets are not the same target number.
    """
    import patsy
    if method not in ("standardise", "weight") or target not in ("all", "treated"):
        raise ConfigError(f"unknown method or target: {method}, {target}")
    if truncate is not None and method != "weight":
        raise ConfigError("truncate applies to method 'weight' only")
    if truncate is not None and not 50 <= truncate <= 100:
        raise ConfigError(f"truncate is a percentile, for example 99, not {truncate}")
    df = df.dropna(subset=[outcome, treatment] + ([cluster] if cluster else []))
    labels, df = df.index.to_numpy(), df.reset_index(drop=True)
    X = patsy.dmatrix(" + ".join(["1"] + list(covariates)), df, return_type="dataframe")
    df, labels = df.loc[X.index], labels[X.index]
    X = X.to_numpy()
    y, t = _binary(df[outcome], outcome), _binary(df[treatment], treatment)
    for arm, name in ((1, "treated"), (0, "untreated")):
        if y[t == arm].min() == y[t == arm].max():  # the interval would ignore this arm
            raise ValueError(f"{'nobody' if y[t == arm].max() == 0 else 'everybody'} in the {name} group had the outcome")
    n = len(y)
    detail = ""
    if method == "standardise":
        a = np.ones(n) if target == "all" else t
        XT = np.column_stack([X, t])
        beta, _, b_influence = _logistic(y, XT, "outcome model")
        X1, X0 = np.column_stack([X, np.ones(n)]), np.column_stack([X, np.zeros(n)])
        p1, p0 = (1 / (1 + np.exp(-(M @ beta))) for M in (X1, X0))
        estimate = np.sum(a * (p1 - p0)) / a.sum()
        gradient = (a * p1 * (1 - p1)) @ X1 / a.sum() - (a * p0 * (1 - p0)) @ X0 / a.sum()
        influence = a * (p1 - p0 - estimate) / a.sum() + b_influence @ gradient
    else:
        _, e, b_influence = _logistic(t, X, "propensity model")
        odds = e / (1 - e)
        if target == "all":
            w, dw = np.where(t == 1, 1 / e, 1 / (1 - e)), np.where(t == 1, -1 / odds, odds)
        else:
            w, dw = np.where(t == 1, 1.0, odds), np.where(t == 1, 0.0, odds)
        if truncate is not None:
            cap = np.percentile(w, truncate)
            dw = np.where(w > cap, 0.0, dw)
            w = np.minimum(w, cap)
        estimate, influence, ess = 0.0, np.zeros(n), []
        for arm, sign in ((t, 1), (1 - t, -1)):
            total = np.sum(arm * w)
            mean = np.sum(arm * w * y) / total
            residual = arm * (y - mean)
            estimate += sign * mean
            influence += sign * (w * residual + b_influence @ ((dw * residual) @ X)) / total
            ess.append(total ** 2 / np.sum(arm * w ** 2))
        detail = f"effective n {ess[0]:.0f} treated, {ess[1]:.0f} untreated; largest weight {w.max():.1f}"
    return {**_interval(estimate, influence, df[cluster] if cluster else None), "n": n, "events": int(y.sum()),
            "detail": detail, "rows": _fingerprint(labels)}


def auc_difference(df, *, outcome, score, comparator, unreadable="exclude", cluster=None):
    """Paired difference in AUC, score minus comparator, on the same rows (DeLong).

    Higher values of both must mean more suspicious; reverse a marker that runs the other way.

    unreadable  "exclude" rows where either score is missing, or "lowest": count them as the least
                suspicious result. The two answer different questions (analysis_plan.md section 1).
                "lowest" costs the score unreadable patients with the outcome but credits it for
                those without, so it is not a worst case.
    With `cluster`, the variance is summed within patients.
    """
    if unreadable not in ("exclude", "lowest"):
        raise ConfigError(f"unknown value for unreadable: {unreadable}")
    df = df.dropna(subset=[outcome] + ([cluster] if cluster else []))
    labels, df = df.index.to_numpy(), df.reset_index(drop=True)
    pair = df[[score, comparator]].astype(float)
    n_unreadable = int(pair.isna().any(axis=1).sum())
    if unreadable == "exclude":
        pair = pair.dropna()
    else:
        pair = pair.fillna(pair.min() - 1)
    df, labels = df.loc[pair.index], labels[pair.index]
    y = _binary(df[outcome], outcome)
    pos, neg = y == 1, y == 0
    m, k = pos.sum(), neg.sum()
    if min(m, k) < 2:
        raise ValueError("fewer than 2 rows with or without the outcome")
    estimate, influence = 0.0, np.zeros(len(y))
    for column, sign in ((score, 1), (comparator, -1)):
        s = pair[column].to_numpy()
        ranks = stats.rankdata(s)
        placement = np.empty(len(s))
        placement[pos] = (ranks[pos] - stats.rankdata(s[pos])) / k
        placement[neg] = 1 - (ranks[neg] - stats.rankdata(s[neg])) / m
        auc = placement[pos].mean()
        if auc in (0, 1):
            warnings.warn(f"AUC of {column} is {auc:.0f}: its uncertainty is missing from the interval")
        estimate += sign * auc
        influence[pos] += sign * (placement[pos] - auc) / np.sqrt(m * (m - 1))
        influence[neg] += sign * (placement[neg] - auc) / np.sqrt(k * (k - 1))
    handled = "excluded" if unreadable == "exclude" else "scored lowest"
    return {**_interval(estimate, influence, df[cluster] if cluster else None), "n": len(y), "events": int(m), "detail": f"{n_unreadable} unreadable {handled}",
            "rows": _fingerprint(labels)}


FITS = {"risk_difference": risk_difference, "auc_difference": auc_difference}


# === CONFIG AND GRID ===

def load_fit(name, folder):
    if name in FITS:
        return FITS[name]
    path, _, function = name.partition(":")
    path = os.path.join(folder, path)
    if not function or not os.path.exists(path):
        raise ConfigError(f"fit must be one of {sorted(FITS)} or 'file.py:function', got {name!r}")
    spec = importlib.util.spec_from_file_location("multiverse_custom_fit", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, function)


def merge(base, parts):
    """Combine the settings of the base and the chosen options (rules in the module docstring)."""
    out = {}
    for part in [base] + parts:
        for key, value in part.items():
            if key == "filter":
                out["filter"] = f"({out['filter']}) and ({value})" if "filter" in out else value
            elif isinstance(value, list) and isinstance(out.get(key, []), list):
                out[key] = out.get(key, []) + value
            elif key in out:
                raise ConfigError(f"setting {key!r} is given twice in one analysis")
            else:
                out[key] = value
    return out


def matches(spec, when):
    return all(spec[name] == option for name, option in when.items())


def build_grid(config, fit):
    """Check the config and return [(spec, settings)], where spec maps choice name -> option label."""
    for key in ("question", "status", "weakens_if", "data", "scale", "fit", "choices", "primary"):
        if not config.get(key):
            raise ConfigError(f"config needs {key!r}")
    for key in ("question", "weakens_if", "status"):
        if "TODO" in config[key]:
            raise ConfigError(f"{key!r} is still a placeholder")
    if not config["status"].startswith(STATUSES):
        raise ConfigError(f"status must start with one of: {'; '.join(STATUSES)}")
    if config["scale"] not in ("difference", "ratio"):
        raise ConfigError("scale must be 'difference' or 'ratio'")
    value = config.get("decision_value")
    if value is not None:
        if not config.get("decision_source"):
            raise ConfigError("decision_value needs a decision_source; without one, set it to null")
        if value == no_effect(config) or (config["scale"] == "ratio" and value <= 0):
            raise ConfigError("decision_value must be a possible effect other than no effect")
    choices = config["choices"]
    names = [c["name"] for c in choices]
    if len(set(names)) != len(names):
        raise ConfigError("two choices have the same name")
    reserved = {"primary", "status", *RESULT_COLUMNS} & set(names)
    if reserved:
        raise ConfigError(f"choice name is reserved for a result column: {', '.join(sorted(reserved))}")
    for c in choices:
        if c.get("changes_target") not in ("no", "yes", "unsure"):
            raise ConfigError(f"{c['name']}: changes_target must be 'no', 'yes' or 'unsure'")
        if not c.get("why") or "TODO" in c["why"]:
            raise ConfigError(f"{c['name']}: say in 'why' what makes every option defensible")
        if len(c["options"]) < 2:
            raise ConfigError(f"{c['name']}: a choice needs at least two options")
    if set(config["primary"]) != set(names):
        raise ConfigError("primary must name one option for every choice")
    skip = config.get("skip", [])
    for when in [config["primary"]] + [s["when"] for s in skip]:
        for name, option in when.items():
            if name not in names or option not in choices[names.index(name)]["options"]:
                raise ConfigError(f"unknown choice or option: {name} = {option}")
    if any(not s.get("reason") for s in skip):
        raise ConfigError("every skip needs a reason")

    grid, seen = [], {}
    for combo in itertools.product(*(c["options"] for c in choices)):
        spec = dict(zip(names, combo))
        if any(matches(spec, s["when"]) for s in skip):
            continue
        settings = merge(config.get("base", {}), [c["options"][o] for c, o in zip(choices, combo)])
        key = json.dumps({k: sorted(v, key=str) if isinstance(v, list) else v for k, v in settings.items()}, sort_keys=True)
        if key in seen:
            raise ConfigError(f"{describe(spec)} and {describe(seen[key])} are the same analysis")
        seen[key] = spec
        try:
            inspect.signature(fit).bind(None, **{k: v for k, v in settings.items() if k != "filter"})
        except TypeError as error:
            raise ConfigError(f"{describe(spec)}: {error}") from None
        grid.append((spec, settings))
    if not any(spec == config["primary"] for spec, _ in grid):
        raise ConfigError("the primary analysis is skipped")
    return grid


def describe(spec):
    return "; ".join(f"{name} = {option}" for name, option in spec.items())


def no_effect(config):
    return 0.0 if config["scale"] == "difference" else 1.0


def split_choices(config):
    target = [c["name"] for c in config["choices"] if c["changes_target"] != "no"]
    return target, [c["name"] for c in config["choices"] if c["changes_target"] == "no"]


def targets_in(config, specs):
    """The distinct target numbers, the primary one first: [{choice: option}] over the target choices."""
    names, _ = split_choices(config)
    out = [{n: config["primary"][n] for n in names}]
    for spec in specs:
        target = {n: spec[n] for n in names}
        if target not in out:
            out.append(target)
    return out


# === PLAN ===

def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def plan_changes(planned, config):
    """What differs between the saved plan and the config now, in words."""
    out = []
    old = {c["name"]: c for c in planned["choices"]}
    new = {c["name"]: c for c in config["choices"]}
    out += [f"choice removed: {n}" for n in old if n not in new]
    out += [f"choice added: {n}" for n in new if n not in old]
    for n in [n for n in new if n in old]:
        a, b = old[n]["options"], new[n]["options"]
        out += [f"{n}: option removed: {o}" for o in a if o not in b]
        out += [f"{n}: option added: {o}" for o in b if o not in a]
        out += [f"{n}: option redefined: {o}" for o in b if o in a and a[o] != b[o]]
        out += [f"{n}: {key} changed; it was: {old[n][key]}" for key in ("changes_target", "why") if old[n][key] != new[n][key]]
    for key in sorted((set(planned) | set(config)) - {"choices", "output_dir"}):
        if planned.get(key) != config.get(key):
            out.append(f"{key} changed; it was: {json.dumps(planned.get(key), ensure_ascii=False)}")
    return out


def fit_hash(config, folder):
    """Hash of a custom fit file; None for a bundled analysis."""
    return None if config["fit"] in FITS else file_hash(os.path.join(folder, config["fit"].partition(":")[0]))


def print_plan(config, grid):
    specs = [spec for spec, _ in grid]
    total = int(np.prod([len(c["options"]) for c in config["choices"]]))
    targets = targets_in(config, specs)
    print(f"{len(grid)} analyses ({total - len(grid)} combinations skipped by the plan), "
          f"{len(targets)} target number(s)")
    for i, target in enumerate(targets, 1):
        k = sum(matches(s, target) for s in specs)
        print(f"  Target {i}{' (primary)' if i == 1 else ''}: {describe(target) or 'single'}: {k} analyses")
    for c in config["choices"]:
        print(f"  {c['name']} (changes the target: {c['changes_target']}): {' | '.join(c['options'])}")
    print(f"  Primary: {describe(config['primary'])}")
    print(f"  Would weaken the claim: {config['weakens_if']}")


def check_columns(config, grid, data):
    """Find misspelled columns, terms and filters before the run. Uses no outcome by treatment."""
    import patsy
    for spec, settings in grid:
        try:
            df = data.query(settings["filter"]) if "filter" in settings else data
            if config["fit"] not in FITS:
                continue
            for key in ("outcome", "treatment", "score", "comparator", "cluster"):
                if settings.get(key) is not None and settings[key] not in data.columns:
                    raise ValueError(f"no column {settings[key]!r}")
            for term in settings.get("covariates", []):
                patsy.dmatrix(term, df)
        except Exception as error:
            raise ConfigError(f"{describe(spec)}: {' '.join(str(error).split())}") from None


def command_plan(config, grid, folder, data_path):
    path = os.path.join(folder, "multiverse_plan.json")
    if os.path.exists(path):
        raise ConfigError(f"{path} exists. Keep it: `run` lists what changed since. Remove it yourself "
                          "only if no result has been seen.")
    check_columns(config, grid, read_data(data_path))
    print_plan(config, grid)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"written": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                   "data_sha256": file_hash(data_path), "fit_sha256": fit_hash(config, folder), "config": config}, f, indent=2, ensure_ascii=False)
    print(f"Plan saved: {path}. No analysis was run.")


# === RUN ===

def read_data(path):
    """read_csv, except that a category called "None" is kept: pandas would read it as missing."""
    data = pd.read_csv(path, keep_default_na=False, na_values=MISSING)
    for name in data.columns:
        if not pd.api.types.is_numeric_dtype(data[name]):
            rest = data[name].where(data[name] != "None")
            if (rest.isna() & data[name].notna()).any() and pd.to_numeric(rest, errors="coerce").notna().sum() == rest.notna().sum():
                data[name] = pd.to_numeric(rest)  # numbers with "None" for missing
    return data


def run_one(fit, data, settings):
    settings = dict(settings)
    condition = settings.pop("filter", None)
    df = data.query(condition) if condition else data
    if df.empty:
        raise ValueError("no rows left after the filter")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = fit(df.copy(), **settings)
    absent = [k for k in ("estimate", "ci_lower", "ci_upper", "n") if result.get(k) is None]
    if absent:
        raise ConfigError(f"the fit function must return {', '.join(absent)}")
    values = [float(result[k]) for k in ("estimate", "ci_lower", "ci_upper")]
    if not np.isfinite(values).all():
        raise ValueError("estimate or interval is not a finite number")
    if not values[1] <= values[0] <= values[2]:
        raise ValueError("the estimate lies outside its interval")
    if values[2] - values[1] < 1e-12:
        raise ValueError("the interval has no width")
    row = {k: result.get(k, "") for k in RESULT_COLUMNS}
    row.update(zip(("estimate", "ci_lower", "ci_upper"), values))
    notes = [str(row["detail"])] if row["detail"] else []
    notes += sorted({f"warning: {str(w.message).strip()}".split("\n")[0] for w in caught
                     if not issubclass(w.category, (FutureWarning, DeprecationWarning, PendingDeprecationWarning))})
    row["detail"] = "; ".join(notes)
    return row


def run_grid(config, grid, fit, data):
    rows = []
    for spec, settings in grid:
        np.random.seed(SEED)
        row = {**spec, "primary": spec == config["primary"], "status": "estimated"}
        try:
            row.update(run_one(fit, data, settings))
            if config["scale"] == "ratio" and row["ci_lower"] <= 0:
                raise ValueError("a ratio must have an interval above 0")
        except ConfigError:
            raise
        except Exception as error:  # a failed analysis is a result: keep it, with the reason
            row.update({k: np.nan for k in RESULT_COLUMNS})
            row.update(status="failed", detail=" ".join(f"{type(error).__name__}: {error}".split()))
        rows.append(row)
    return pd.DataFrame(rows, columns=list(config["primary"]) + ["primary", "status"] + RESULT_COLUMNS)


# === SUMMARY ===

def spread(values, ratio):
    values = np.asarray(values, dtype=float)
    return values.max() / values.min() if ratio else values.max() - values.min()


def drivers(table, how, ratio):
    """For each choice: how far the estimate moves when only that choice changes, everything else fixed."""
    ok = table[table["status"] == "estimated"]
    out, planned = [], {}
    for name in how:
        rest = [h for h in how if h != name]
        planned[name] = int((table.groupby(rest).size() > 1).sum()) if rest else 1
        groups = [g["estimate"] for _, g in ok.groupby(rest)] if rest else [ok["estimate"]]
        complete = sum(g["status"].eq("estimated").all() for _, g in table.groupby(rest) if len(g) > 1) if rest else int(len(ok) == len(table))
        moves = [spread(g, ratio) for g in groups if len(g) > 1]
        out.append({"Choice": name, "Typical move": np.median(moves) if moves else np.nan,
                    "Largest move": max(moves) if moves else np.nan,
                    "Comparisons": f"{planned[name]} planned; {complete} complete, {len(moves) - complete} missing an option, "
                                   f"{planned[name] - len(moves)} impossible"})
    return sorted(out, key=lambda d: -np.nan_to_num(d["Largest move"], nan=-1))


def set_digits(results):
    """Three decimals, or more when the intervals are so narrow that three would hide the result."""
    width = (results["ci_upper"] - results["ci_lower"]).min()
    fmt.digits = 3 if pd.isna(width) else max(3, int(np.ceil(-np.log10(width))) + 1)


def fmt(x):
    return "not estimable" if pd.isna(x) else f"{x:.{fmt.digits}f}"


fmt.digits = 3


def fmt_ci(row):
    return f"{fmt(row['estimate'])} (95% CI {fmt(row['ci_lower'])} to {fmt(row['ci_upper'])})"


def markdown(rows):
    if not rows:
        return ""
    cell = lambda v: str(v).replace("|", "\\|")
    head = list(rows[0])
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(cell(r[h]) for h in head) + " |" for r in rows])


def side(row, line):
    """Where the whole interval lies relative to a value."""
    return "above" if row["ci_lower"] > line else "below" if row["ci_upper"] < line else "includes"


def summarise_target(config, table, reference, how, total):
    """Report text for one target number. `reference` is the primary's method applied to this target."""
    ratio, null, value = config["scale"] == "ratio", no_effect(config), config.get("decision_value")
    ok = table[table["status"] == "estimated"]
    failed = table[table["status"] == "failed"]
    out = [f"{len(table)} planned, {len(ok)} estimated, **{len(failed)} failed**."]
    ref = table[[matches(r, reference) for r in table.to_dict("records")]]
    ref = ref.iloc[0] if len(ref) else None
    if ref is not None:
        text = "failed: " + ref["detail"] if ref["status"] == "failed" else fmt_ci(ref) + f", n = {ref['n']:.0f} of {total} rows in the data file"
        out.append(f"Primary method: {text}.")
    if len(ok) > 1:
        lo, hi = ok.loc[ok["estimate"].idxmin()], ok.loc[ok["estimate"].idxmax()]
        out.append(f"Smallest estimate {fmt_ci(lo)}: {describe({h: lo[h] for h in how})}.\n\n"
                   f"Largest estimate {fmt_ci(hi)}: {describe({h: hi[h] for h in how})}.")
        n = ok["n"].astype(float)
        if n.min() != n.max() or ok["rows"].nunique() > 1:
            out.append(f"The analyses do not all use the same patients (n from {n.min():.0f} to {n.max():.0f}), so part "
                       "of a difference can come from who was included.")
    if ref is not None and ref["status"] == "estimated" and len(ok) > 1:
        higher = int((ok["estimate"] > ref["estimate"]).sum())
        lower = int((ok["estimate"] < ref["estimate"]).sum())
        out.append(f"Other estimates smaller than the primary method's: {lower}; larger: {higher}. "
                   f"Distance from smallest to largest: {fmt(spread(ok['estimate'], ratio))}"
                   f"{' (ratio)' if ratio else ''}; width of the primary method's interval: "
                   f"{fmt(spread([ref['ci_lower'], ref['ci_upper']], ratio))}.")

        def differing(label, test):
            hits = [r for r in ok.to_dict("records") if test(r)]
            shown = "".join(f"\n  - {describe({h: r[h] for h in how})}: {fmt_ci(r)}" for r in hits[:8])
            more = f"\n  - and {len(hits) - 8} more (see the CSV)" if len(hits) > 8 else ""
            return f"- {label}: **{len(hits)}**{shown}{more}"

        read = [differing("Estimate on the other side of no effect",
                          lambda r: (r["estimate"] > null) != (ref["estimate"] > null))]
        if value is not None:
            reaches = lambda r: (r["estimate"] >= value) if value > null else (r["estimate"] <= value)
            read.append(differing(f"Estimate on the other side of the size that matters ({value:g})",
                                  lambda r: reaches(r) != reaches(ref)))
            read.append(differing(f"Interval sits differently against that size (primary method's: {side(ref, value)})",
                                  lambda r: side(r, value) != side(ref, value)))
        read.append(differing(f"Interval sits differently against no effect (primary method's: {side(ref, null)})",
                              lambda r: side(r, null) != side(ref, null)))
        out.append("Analyses that read differently from the primary method. A wider interval that reaches a line is less "
                   "precise, not contradictory; look at the estimate.\n\n" + "\n".join(read))
        single = []
        for r in table.to_dict("records"):
            changed = [h for h in how if r[h] != ref[h]]
            if len(changed) == 1:
                single.append({"Only change": f"{changed[0]}: {r[changed[0]]}",
                               "Estimate (95% CI)": fmt_ci(r) if r["status"] == "estimated" else "failed",
                               "n": f"{r['n']:.0f}" if r["status"] == "estimated" else ""})
        if single:
            out.append("One choice changed at a time:\n\n" + markdown(single))
    if len(ok) > 1 and how:
        rows = [{**d, "Typical move": fmt(d["Typical move"]), "Largest move": fmt(d["Largest move"])}
                for d in drivers(table, how, ratio)]
        out.append(f"Which choice moves the estimate, over the whole grid{' (moves are ratios; 1 = none)' if ratio else ''}. "
                   "A move is the distance between the smallest and largest estimate when only that choice changes:\n\n"
                   + markdown(rows))
    warned = ok[ok["detail"].str.contains("warning: ")]
    if len(warned):
        out.append(f"**{len(warned)} estimated with a warning.** Check these before using their numbers; a model that did not "
                   "converge has no result:\n\n" + markdown([{**{h: r[h] for h in how}, "Warning": r["detail"]}
                                                            for r in warned.to_dict("records")]))
    if len(failed):
        out.append("Failed analyses. A reason that lies in the data, such as a group in which nobody was treated or "
                   "nobody had the outcome, also concerns analyses that did not fail: an outcome model, for example, extrapolates "
                   "to untreated groups without saying so.\n\n" + markdown([{**{h: r[h] for h in how}, "Reason": r["detail"]}
                                                      for r in failed.to_dict("records")]))
    return "\n\n".join(out)


def duplicates(results):
    ok = results[results["status"] == "estimated"]
    same = ok[["estimate", "ci_lower", "ci_upper"]].map(lambda v: f"{v:.10g}")
    return int(same.duplicated(keep=False).sum())


def write_summary(config, grid, results, plan, changes, path, synthetic, total):
    targets = targets_in(config, [spec for spec, _ in grid])
    _, how = split_choices(config)
    failed = int((results["status"] == "failed").sum())
    value = config.get("decision_value")
    late = config["status"].startswith(("decided after", "timing unknown"))
    planned_rule, rule = plan["config"]["weakens_if"], config["weakens_if"]
    lines = [f"# Multiverse analysis{' (SYNTHETIC data)' if synthetic else ''}", f"**Question.** {config['question']}",
             f"**Status.** {config['status']}. Plan file written {plan['written']}."
             + (" Results were or may have been known when the list was made, so report this analysis as exploratory." if late else ""),
             "**Changes since the plan file.** " + ("None." if not changes else "\n" + "\n".join(f"- {c}" for c in changes)),
             f"**Would weaken the claim (from the plan file).** {planned_rule}"
             + ("" if rule == planned_rule else f"\n\n**Rule changed after the plan file, now:** {rule}"),
             "**Size that would change the decision.** " +
             (f"{value:g} ({config['decision_source']})" if value is not None else "None stated."),
             f"**Analyses.** {len(results)} planned, {len(results) - failed} estimated, {failed} failed."]
    for s in config.get("skip", []):
        lines.append(f"Left out by the plan: {describe(s['when'])}. Reason: {s['reason']}")
    if duplicates(results):
        lines.append(f"**Check.** {duplicates(results)} analyses share an identical estimate and interval. One of their "
                     "choices may have no effect on the calculation, which counts the same analysis more than once.")
    if len(targets) > 1:
        lines.append("Each target number below answers a different question. Do not average or compare across them as if "
                     "they were repeated answers to one question.")
    for i, target in enumerate(targets, 1):
        table = results[[matches(r, target) for r in results.to_dict("records")]]
        title = f"## Target {i}{' (primary)' if i == 1 else ''}" + (f": {describe(target)}" if target else "")
        lines += [title, summarise_target(config, table, {**config["primary"], **target}, how, total)]
    lines += ["## Reading this", "- The number of analyses that agree is not a probability. The grid is a list of choices, "
              "not a sample, and all of it uses the same patients.\n- Nothing here is a hypothesis test over the grid.\n"
              "- A bias shared by every analysis, such as an unmeasured confounder, does not show.\n"
              "- The primary analysis stays primary, whichever analysis looks best."]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(lines) + "\n")


# === FIGURE ===

def draw_target(config, table, title, limits, path, synthetic):
    """Estimates in order of size, with the choices behind each one marked underneath."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    style = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "style", "figure_style.mplstyle")
    if os.path.exists(style):
        plt.style.use(style)
    blue, orange, grey = "#0072B2", "#D55E00", "#666666"
    _, how = split_choices(config)
    ok = table[table["status"] == "estimated"].sort_values("estimate", kind="stable")
    ordered = pd.concat([ok, table[table["status"] == "failed"]])
    rows = [(name, option) for name in how for option in table[name].unique()]
    width = min(max(5.0, 2.6 + 0.16 * len(ordered)), 14)
    fig, (top, grid) = plt.subplots(2, 1, sharex=True, figsize=(width, 3.0 + 0.2 * len(rows) + 0.25 * len(how)),
                                    height_ratios=[2.6, max(0.2 * len(rows) + 0.25 * len(how), 0.4)], layout="constrained")
    top.axhline(no_effect(config), color=grey, lw=0.9)
    note = ["Solid line: no effect"]
    if config.get("decision_value") is not None:
        top.axhline(config["decision_value"], color=grey, lw=0.9, ls="--")
        note.append(f"dashed line: size that matters ({config['decision_value']:g})")
    size = 5 if len(ordered) <= 60 else 2.5
    y_of, y, ticks, labels = {}, 0.0, [], []
    for name in how:
        grid.text(0, y, name, transform=grid.get_yaxis_transform(), fontweight="bold", fontsize=8, va="center")
        for option in [o for n, o in rows if n == name]:
            y += 1
            y_of[name, option] = y
            ticks.append(y)
            labels.append(option)
        y += 1.3
    for x, r in enumerate(ordered.to_dict("records")):
        failed, colour = r["status"] == "failed", orange if r["primary"] else blue
        if failed:
            top.plot(x, 0.04, marker="x", color=orange if r["primary"] else grey, ms=size,
                     transform=top.get_xaxis_transform(), clip_on=False)
            colour = orange if r["primary"] else grey
        else:
            top.plot([x, x], [r["ci_lower"], r["ci_upper"]], color=colour, lw=1.2, alpha=1 if r["primary"] else 0.45)
            top.plot(x, r["estimate"], marker="D" if r["primary"] else "o", color=colour, ms=size + r["primary"], ls="")
        for name in how:
            grid.plot(x, y_of[name, r[name]], marker="x" if failed else "s", color=colour, ms=size * 0.8, ls="")
    if len(ok) < len(ordered):
        for ax in (top, grid):
            ax.axvspan(len(ok) - 0.5, len(ordered) - 0.5, color="#eeeeee", lw=0, zorder=0)
        note.append(f"grey area, x: failed ({len(ordered) - len(ok)})")
    if table["primary"].any():
        note.append("orange: primary analysis")
    if config["scale"] == "ratio":
        top.set_yscale("log")
    top.set_ylim(*limits)
    top.set_xlim(-0.8, len(ordered) - 0.2)
    top.set_ylabel(config.get("estimate_label", "Estimate") + "\n(95% CI)")
    top.set_title(("SYNTHETIC data. " if synthetic else "") + title, loc="left", fontsize=9)
    top.grid(axis="x", visible=False)
    top.tick_params(bottom=False)
    grid.set_yticks(ticks, labels)
    grid.set_ylim(max(y - 0.6, 1), -0.7)
    grid.grid(visible=False)
    grid.spines[["left", "bottom"]].set_visible(False)
    grid.tick_params(length=0, labelbottom=False)
    grid.set_xlabel("; ".join(note) + ".", fontsize=7, wrap=True)
    for ext in ("pdf", "png"):
        fig.savefig(f"{path}.{ext}", dpi=300)
    plt.close(fig)


def draw(config, grid, results, out, synthetic):
    ok = results[results["status"] == "estimated"]
    if ok.empty:
        return
    lines = [v for v in (no_effect(config), config.get("decision_value")) if v is not None]
    low, high = min([ok["ci_lower"].min()] + lines), max([ok["ci_upper"].max()] + lines)
    if config["scale"] == "ratio":
        limits = low / (high / low) ** 0.12, high * (high / low) ** 0.05
    else:
        limits = low - 0.12 * (high - low), high + 0.05 * (high - low)
    for i, target in enumerate(targets_in(config, [spec for spec, _ in grid]), 1):
        table = results[[matches(r, target) for r in results.to_dict("records")]]
        title = f"Target {i}{' (primary)' if i == 1 else ''}" + "".join(f"\n{n}: {o}" for n, o in target.items())
        draw_target(config, table, title, limits, os.path.join(out, f"multiverse_target{i}"), synthetic)


def command_run(config, grid, fit, folder, data_path):
    path = os.path.join(folder, "multiverse_plan.json")
    if not os.path.exists(path):
        raise ConfigError("no multiverse_plan.json: run `plan` first, so that the list of analyses exists before the results")
    with open(path, encoding="utf-8") as f:
        plan = json.load(f)
    changes = plan_changes(plan["config"], config)
    if plan["data_sha256"] != file_hash(data_path):
        changes.append("the data file changed")
    if plan["fit_sha256"] != fit_hash(config, folder):
        changes.append("the code of the fit function changed")
    synthetic = "SYNTHETIC" in os.path.basename(data_path)
    out = os.path.join(folder, config.get("output_dir", "multiverse_output"))
    os.makedirs(out, exist_ok=True)
    print(f"Date: {datetime.date.today()}; Python {sys.version.split()[0]}; numpy {np.__version__}; "
          f"pandas {pd.__version__}; seed {SEED}")
    data = read_data(data_path)
    results = run_grid(config, grid, fit, data)
    for name in os.listdir(out):  # figures of an earlier run with more targets
        if re.fullmatch(r"multiverse_target\d+\.(pdf|png)", name):
            os.remove(os.path.join(out, name))
    set_digits(results)
    results.to_csv(os.path.join(out, "multiverse_results.csv"), index=False)
    summary = os.path.join(out, "multiverse_summary.md")
    write_summary(config, grid, results, plan, changes, summary, synthetic, len(data))
    draw(config, grid, results, out, synthetic)
    with open(summary, encoding="utf-8") as f:
        print(f.read())
    print(f"Saved in {out}")
    if results.loc[results["primary"], "status"].iloc[0] == "failed":
        print("The PRIMARY analysis failed. Do not replace it with an alternative that worked: go back to the plan.")
        return 1
    return 0


# === SYNTHETIC EXAMPLES ===

def demo_cohort(rng):
    n = 3000
    age = rng.normal(66, 11, n).round()
    egfr = np.clip(rng.normal(78 - 0.5 * (age - 66), 18, n), 12, 130).round()
    diabetes = rng.binomial(1, 0.25, n)
    heart_failure = rng.binomial(1, 1 / (1 + np.exp(2.6 - 0.04 * (age - 66))))
    myeloma = rng.binomial(1, 0.006, n)
    contrast = rng.binomial(1, 1 / (1 + np.exp(-(0.4 + 0.035 * (egfr - 75) - 0.6 * heart_failure)))) * (1 - myeloma)
    risk = 1 / (1 + np.exp(2.9 + 0.035 * (egfr - 75) - 0.9 * heart_failure - 0.4 * diabetes - 0.1 * contrast))
    strict = rng.binomial(1, risk)
    df = pd.DataFrame({"contrast": contrast, "aki_strict": strict,
                       "aki_loose": np.maximum(strict, rng.binomial(1, 0.05 + 0.03 * contrast)), "age": age, "egfr": egfr,
                       "egfr_stage": pd.cut(egfr, [0, 30, 45, 60, 90, 200], labels=["<30", "30-44", "45-59", "60-89", ">=90"]),
                       "diabetes": diabetes, "heart_failure": heart_failure, "myeloma": myeloma,
                       "comorbidity_score": diabetes + heart_failure + 2 * myeloma + rng.binomial(2, 0.3, n)})
    config = {
        "question": "How much does intravenous contrast change the risk of acute kidney injury (AKI) after emergency CT?",
        "status": "decided now, before results (synthetic example)",
        "weakens_if": "Claim: contrast does not raise the risk by 3 percentage points or more. Weakened if any analysis of the "
                      "primary target has an estimate of 0.03 or more, or if one choice alone moves the estimate by 0.03.",
        "scale": "difference", "estimate_label": "Risk difference, contrast minus none",
        "decision_value": 0.03, "decision_source": "invented for this example",
        "fit": "risk_difference", "base": {"treatment": "contrast", "covariates": ["age"]},
        "choices": [
            {"name": "AKI definition", "changes_target": "yes", "why": "Both creatinine rules are in published use.",
             "options": {"strict": {"outcome": "aki_strict"}, "loose": {"outcome": "aki_loose"}}},
            {"name": "Patients the number applies to", "changes_target": "yes",
             "why": "Everyone scanned, or only patients like those who received contrast.",
             "options": {"all scanned": {"target": "all"}, "contrast recipients": {"target": "treated"}}},
            {"name": "Kidney function", "changes_target": "no", "why": "Same measurement, entered as a line or as stages.",
             "options": {"eGFR, linear": {"covariates": ["egfr"]}, "eGFR, stages": {"covariates": ["C(egfr_stage)"]}}},
            {"name": "Comorbidity", "changes_target": "no", "why": "Same conditions, as a score or one by one.",
             "options": {"score": {"covariates": ["comorbidity_score"]},
                         "separate diagnoses": {"covariates": ["diabetes", "heart_failure", "myeloma"]}}},
            {"name": "Adjustment", "changes_target": "no", "why": "All aim at the same risk difference with the same confounders; the cap accepts a little bias for precision.",
             "options": {"outcome model": {"method": "standardise"}, "weighting": {"method": "weight"},
                         "weighting, capped at 99th percentile": {"method": "weight", "truncate": 99}}}],
        "primary": {"AKI definition": "strict", "Patients the number applies to": "all scanned", "Kidney function": "eGFR, linear",
                    "Comorbidity": "score", "Adjustment": "weighting"}}
    return df, config


def demo_imaging(rng):
    n = 700
    cancer = rng.binomial(1, 0.3, n)
    size = np.exp(rng.normal(2.1 + 0.35 * cancer, 0.35))
    signal = 1.9 * cancer + 0.5 * (np.log(size) - 2.2) + rng.normal(0, 1, n)
    noise = lambda sd: rng.normal(0, sd, n)
    unreadable = rng.random(n) < 0.04 + 0.05 * cancer
    indeterminate = rng.random(n) < 0.05
    df = pd.DataFrame({"cancer_confirmed": np.where(indeterminate, np.nan, cancer),
                       "cancer_or_indeterminate": np.where(indeterminate, 1, cancer),
                       "ai_sharp": np.where(unreadable, np.nan, signal + noise(0.35)).round(3),
                       "ai_soft": np.where(unreadable, np.nan, signal + noise(0.45)).round(3),
                       "diameter_reader1": (size * np.exp(noise(0.08))).round(1),
                       "diameter_reader2": (size * np.exp(noise(0.12))).round(1)})
    df["diameter_mean"] = df[["diameter_reader1", "diameter_reader2"]].mean(axis=1).round(2)
    config = {
        "question": "How much higher is the AUC of a frozen AI score than that of nodule diameter for lung cancer?",
        "status": "decided now, before results (synthetic example)",
        "weakens_if": "Claim: the AI score is better than diameter. Weakened if any analysis of the primary target has a "
                      "difference below 0.05, or if the choice of reader moves the difference by more than 0.03.",
        "scale": "difference", "estimate_label": "AUC difference, AI minus diameter",
        "decision_value": 0.05, "decision_source": "invented for this example",
        "fit": "auc_difference", "base": {},
        "choices": [
            {"name": "Unreadable scans", "changes_target": "yes",
             "why": "Accuracy when the AI returns a score, or accuracy in every patient sent for it.",
             "options": {"scored lowest": {"unreadable": "lowest"}, "excluded": {"unreadable": "exclude"}}},
            {"name": "Indeterminate reference", "changes_target": "unsure",
             "why": "Neither rule is known to be right; treating them as cancer may change what is being detected.",
             "options": {"excluded": {"outcome": "cancer_confirmed"}, "counted as cancer": {"outcome": "cancer_or_indeterminate"}}},
            {"name": "Reconstruction read by the AI", "changes_target": "no", "why": "The AI is cleared for both kernels.",
             "options": {"sharp kernel": {"score": "ai_sharp"}, "soft kernel": {"score": "ai_soft"}}},
            {"name": "Diameter", "changes_target": "no", "why": "Two readers measured every nodule; neither is the reference.",
             "options": {"mean of two readers": {"comparator": "diameter_mean"}, "reader 1": {"comparator": "diameter_reader1"},
                         "reader 2": {"comparator": "diameter_reader2"}}}],
        "primary": {"Unreadable scans": "scored lowest", "Indeterminate reference": "excluded",
                    "Reconstruction read by the AI": "sharp kernel", "Diameter": "mean of two readers"}}
    return df, config


def command_demo(kind, out):
    df, config = {"cohort": demo_cohort, "imaging": demo_imaging}[kind](np.random.default_rng(SEED))
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "multiverse.json")
    if os.path.exists(path):
        raise ConfigError(f"{path} exists")
    config = {"data": f"{kind}_SYNTHETIC.csv", **config}
    df.to_csv(os.path.join(out, config["data"]), index=False)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    print(f"SYNTHETIC data and config written to {out}. Next: plan --config {path}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Multiverse (specification-curve) analysis")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "run"):
        commands.add_parser(name).add_argument("--config", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("--kind", choices=["cohort", "imaging"], default="cohort")
    demo.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            command_demo(args.kind, args.out)
            return 0
        with open(args.config, encoding="utf-8") as f:
            config = json.load(f)
        folder = os.path.dirname(os.path.abspath(args.config))
        fit = load_fit(config.get("fit", ""), folder)
        grid = build_grid(config, fit)
        data_path = os.path.join(folder, config["data"])
        if args.command == "plan":
            command_plan(config, grid, folder, data_path)
            return 0
        return command_run(config, grid, fit, folder, data_path)
    except (ConfigError, OSError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

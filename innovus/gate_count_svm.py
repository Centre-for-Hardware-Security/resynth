# Gate-count SVM baseline for the post-layout experiment (based on tool/model_baseline.py).
#
# Features: the number of instances of each of the 171 predefined ASAP7 cell types in a netlist (cell name without the
# _ASAP7_75t_* suffix, as in the HDC encoding), standardized with a StandardScaler fit on the training netlists.
# --features fractions divides each netlist's counts by its total number of (171-type) cells, so the features are
# the share of each cell type and no longer depend on design size.
# Classifier: sklearn SVC with --kernel rbf (as in model_baseline.py) or linear.
# Cell types outside the predefined list (Innovus used CKINVDCx10, HB3xp67, HB4xp67) are not features, as in the
# original baseline; how many such cells each test netlist has is printed.
#
# Runs:
#   - 5-fold design-grouped cross validation on Resynth (same folds as the HDC runs in load_and_classify.py)
#   - post-layout Cases 1-3 (train on Resynth, test on innovus/blinded_netlists), with the pre-layout check
#
# Gate counts are cached in --count-dir (gate_counts/{resynth,test}_gate_counts.npy + _files.json).
# Differences from model_baseline.py: blinded netlists (same cell types), netlists in sorted filename order,
# and the scaler is fit on the training data only (model_baseline.py fit it on all netlists before splitting).

import argparse
import gzip
import json
import os
import re
import sys
from collections import Counter
from multiprocessing import Pool

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import convert_netlist_updated as base  # instance regex and the predefined gate list

GATE_TYPES = [g.split("_")[0] for g in base.DEFAULT_ASAP7_GATE_TYPES if g not in ("input", "output")]
TOOLS = ["toolA", "toolB", "toolC"]
NAME_REGEX = re.compile(r"(.*)\.(tool\w+)\.(old|new)\.(fast|slow)\.obfuscated\.v\.gz")


def parse_filename(fname):
    m = NAME_REGEX.match(fname)
    return None if m is None else {"design": m[1], "tool": m[2], "age": m[3], "speed": m[4]}


def netlist_key(fname):
    l = parse_filename(fname)
    return (l["design"], l["tool"], l["age"], l["speed"])


def count_gates(path):
    with gzip.open(path, "rt") as f:
        content = f.read()
    counts = Counter()
    for match in base.instance_regex.finditer(content):
        gate_type = match.group(1)
        if gate_type != "module":
            counts[gate_type.split("_")[0]] += 1
    known = [counts.get(g, 0) for g in GATE_TYPES]
    other = {g: n for g, n in counts.items() if g not in set(GATE_TYPES)}
    return known, other


def load_counts(folder, count_dir, name, workers):
    files = sorted(f for f in os.listdir(folder) if parse_filename(f))
    npy, js = os.path.join(count_dir, f"{name}_gate_counts.npy"), os.path.join(count_dir, f"{name}_files.json")
    if os.path.isfile(npy) and os.path.isfile(js):
        with open(js) as f:
            cached = json.load(f)
        if cached["files"] == files and cached["gate_types"] == GATE_TYPES:
            print(f"Loaded cached gate counts from {npy}")
            return np.load(npy), files, cached["other_types"]
    print(f"Counting gates in {len(files)} netlists from {folder}...", flush=True)
    with Pool(workers) as pool:
        results = pool.map(count_gates, [os.path.join(folder, f) for f in files])
    X = np.array([r[0] for r in results], dtype=float)
    other = {f: r[1] for f, r in zip(files, results) if r[1]}
    os.makedirs(count_dir, exist_ok=True)
    np.save(npy, X)
    with open(js, "w") as f:
        json.dump({"files": files, "gate_types": GATE_TYPES, "other_types": other}, f, indent=4)
    return X, files, other


def fit_predict(X_train, y_train, X_test, kernel):
    scaler = StandardScaler().fit(X_train)
    clf = SVC(kernel=kernel).fit(scaler.transform(X_train), y_train)
    return clf.predict(scaler.transform(X_test))


def cross_validate(X, y, files, kernel):
    # Same design ids as load_and_classify.py (numbered by first appearance in sorted filename order, from 1)
    ids, design_ids = {}, []
    for f in files:
        d = parse_filename(f)["design"]
        ids.setdefault(d, len(ids) + 1)
        design_ids.append(ids[d])
    preds, truth, fold_acc = [], [], []
    for train, test in GroupKFold(n_splits=5).split(X, y, design_ids):
        p = fit_predict(X[train], y[train], X[test], kernel)
        fold_acc.append(accuracy_score(y[test], p))
        preds.extend(p)
        truth.extend(y[test])
    acc = accuracy_score(truth, preds)
    print(f"\n=== 5-FOLD DESIGN-GROUPED CROSS VALIDATION ({kernel}) ===")
    print(f"Overall accuracy: {acc:.4f} ({sum(t == p for t, p in zip(truth, preds))}/{len(truth)})")
    print("Per fold: " + " / ".join(f"{a * 100:.0f}" for a in fold_acc))
    print(classification_report(truth, preds, zero_division=0))
    print("Confusion matrix (rows = true, columns = predicted; toolA, toolB, toolC):")
    print(confusion_matrix(truth, preds, labels=TOOLS))


def postlayout_case(X, y, files, X_test, test_files, case, kernel):
    keys = [netlist_key(f) for f in files]
    test_keys = {netlist_key(f) for f in test_files}
    test_designs = {k[0] for k in test_keys}
    if case == 3:
        exclude = np.array([k[0] in test_designs for k in keys])
        label = f"Case 3: train = Resynth minus every netlist of the {len(test_designs)} test designs"
    elif case == 1:
        exclude = np.array([k in test_keys for k in keys])
        label = "Case 1: train = Resynth minus the test netlists"
    else:
        exclude = np.zeros(len(keys), dtype=bool)
        label = "Case 2: train = all Resynth netlists"
    train = ~exclude
    y_test = np.array([parse_filename(f)["tool"] for f in test_files])

    post = fit_predict(X[train], y[train], X_test, kernel)
    key_to_row = {k: i for i, k in enumerate(keys)}
    pre_rows = [key_to_row[netlist_key(f)] for f in test_files]
    pre = fit_predict(X[train], y[train], X[pre_rows], kernel)

    print(f"\n=== POST-LAYOUT TOOL CLASSIFICATION (gate-count SVM, {kernel}) ===")
    print(label)
    print(f"Training netlists: {train.sum()} of {len(keys)} (excluded {exclude.sum()})")
    print(f"\n{'netlist':50s} {'true':6s} {'post-layout':12s} {'pre-layout':10s}")
    for f, t, p, pp in zip(test_files, y_test, post, pre):
        print(f"{f:50s} {t:6s} {p:12s} {pp:10s}")
    print(f"\nPost-layout accuracy: {accuracy_score(y_test, post):.4f}")
    print(f"Post-layout macro F1: {f1_score(y_test, post, average='macro', zero_division=0):.4f}")
    print("Confusion matrix (rows = true, columns = predicted; toolA, toolB, toolC):")
    print(confusion_matrix(y_test, post, labels=TOOLS))
    print(f"Pre-layout accuracy on the same netlists: {accuracy_score(y_test, pre):.4f}")


def main():
    parser = argparse.ArgumentParser(description="Gate-count SVM baseline: cross validation on Resynth and post-layout Cases 1-3.")
    parser.add_argument("--kernel", choices=["rbf", "linear"], default="rbf")
    parser.add_argument("--features", choices=["counts", "fractions"], default="counts",
                        help="counts: raw counts per cell type (as in model_baseline.py); fractions: counts / total cells")
    parser.add_argument("--netlist-dir", default="../blinded_netlists", help="Resynth netlists")
    parser.add_argument("--test-dir", default="blinded_netlists", help="Post-layout test netlists")
    parser.add_argument("--count-dir", default="gate_counts", help="Folder for the cached gate counts")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    X, files, _ = load_counts(args.netlist_dir, args.count_dir, "resynth", args.workers)
    X_test, test_files, test_other = load_counts(args.test_dir, args.count_dir, "test", args.workers)
    y = np.array([parse_filename(f)["tool"] for f in files])
    if args.features == "fractions":
        X = X / X.sum(axis=1, keepdims=True)
        X_test = X_test / X_test.sum(axis=1, keepdims=True)
    print(f"Features: {args.features}")
    print(f"Resynth netlists: {len(files)}   test netlists: {len(test_files)}   features: {len(GATE_TYPES)} cell types")
    if test_other:
        total = sum(sum(v.values()) for v in test_other.values())
        print(f"Test-netlist cells outside the 171 types (not used as features): {total} cells, "
              f"types {sorted({t for v in test_other.values() for t in v})}")

    cross_validate(X, y, files, args.kernel)
    for case in (1, 2, 3):
        postlayout_case(X, y, files, X_test, test_files, case, args.kernel)


if __name__ == "__main__":
    main()

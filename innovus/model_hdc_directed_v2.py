# HDC netlist encodings, version 2: directed message-passing encodings with bipolar hypervectors.
#
# Netlists are parsed once (same parser as ../tool/model_fixedDFS_directed.py) into a cache of directed graphs
# (graph_cache/<set>/<netlist>.npz: node types and driver -> load edges). Encodings are then computed from the
# cache with sparse matrix products, in column blocks so even ~1M-gate netlists fit in memory.
#
# Encoding (per direction: "in" = fan-in, towards primary inputs; "out" = fan-out, towards primary outputs):
#   T(g)      item hypervector of gate g's type (bipolar +-1 by default; "uniform" = the original [0,1) vectors).
#             Every type's vector is generated from a hash of its name, so new cell types need no fixed list.
#   H_0(g)  = T(g)
#   C_k(g)  = aggregate over g's neighbours c in this direction of H_{k-1}(c)
#             agg = sum (every path counts), mean (each fan-in normalized), or sign (majority, keeps +-1)
#   H_k(g)  = combine(T(g), rho(C_k(g))), where rho is a fixed permutation (rotation within groups of 32 columns),
#             so a gate d levels below the root is permuted d times, like the rotation by path position in the
#             original encoding. (order = "key" binds a random level key instead; that is order-blind because
#             binding is commutative, and is kept only for comparison.)
#             combine = bind:   T(g) * rho(C_k(g))                          (root and inputs form one unit)
#                       bundle: alpha * T(g) + rho(C_k(g))                  (root weighted against its inputs)
#   netlist_dir = sum over k = k_min..K of gamma^k * sum over gates g of H_k(g)   (gamma < 1 emphasizes the gate
#             and its nearest fan-in, gamma > 1 the deeper cone)
#   netlist HV = concatenation of the directions' vectors, each L2-normalized (dim/2 per direction when both).
#
# With bind + sum this is a bipolar version of the original path encoding that counts every path through the
# gate (and includes the gate itself); with mean/sign it encodes the fan-in cone level by level as nested sets.
#
# Usage:
#   python model_hdc_directed_v2.py --build-cache                      # parse all netlists once
#   python model_hdc_directed_v2.py --config '{"levels": 3, ...}' --tag NAME   # encode + evaluate one variant
#   python model_hdc_directed_v2.py --check-legacy                     # evaluate saved set 60 with this harness
# Each variant is saved as hypervectors/v2_<tag>_{hypervector,test_hypervector}.npy (+ _files/_meta json) and a
# result line is appended to logs/hdc_v2_results.tsv.

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import scipy.sparse as sp
from sklearn.model_selection import GroupKFold

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ENCODER = os.path.join(SCRIPT_DIR, "..", "tool", "model_fixedDFS_directed.py")
RESYNTH_DIR = os.path.join(SCRIPT_DIR, "..", "blinded_netlists")
TEST_DIR = os.path.join(SCRIPT_DIR, "blinded_netlists")
CACHE_DIR = os.path.join(SCRIPT_DIR, "graph_cache")
HV_DIR = os.path.join(SCRIPT_DIR, "hypervectors")
RESULTS = os.path.join(SCRIPT_DIR, "logs", "hdc_v2_results.tsv")
TOOLS = ["toolA", "toolB", "toolC"]

DEFAULTS = {"dim": 2048, "vectors": "bipolar", "levels": 3, "agg": "sum", "combine": "bind", "alpha": 1.0,
            "gamma": 1.0, "k_min": 0, "dirs": "both", "seed": 5, "center": False, "order": "permute",
            "contract": [], "tie_as_input": False}


# ---------------------------------------------------------------------------------------------------------------
# graph cache
# ---------------------------------------------------------------------------------------------------------------

def load_original_encoder():
    spec = importlib.util.spec_from_file_location("hdc_encoder", ENCODER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def netlist_files(folder):
    enc = load_original_encoder()
    return sorted(f for f in os.listdir(folder) if enc.parse_filename(f))


def cache_one(args):
    src_path, dst_path = args
    enc = load_original_encoder()
    left_graph, right_graph, gate_nodes = enc.parse_verilog_with_regex(src_path)
    n = len(gate_nodes)
    assert sorted(gate_nodes) == list(range(n))
    names, types = np.unique([gate_nodes[i] for i in range(n)], return_inverse=True)
    drivers, loads = [], []
    for load, nbrs in left_graph.items():   # left_graph[load][driver]: fan-in edges
        for driver in nbrs:
            drivers.append(driver)
            loads.append(load)
    np.savez_compressed(dst_path, names=names, types=types.astype(np.int32),
                        drivers=np.array(drivers, dtype=np.int32), loads=np.array(loads, dtype=np.int32))
    return os.path.basename(src_path), n, len(drivers)


def build_cache(workers):
    for name, folder in (("resynth", RESYNTH_DIR), ("test", TEST_DIR)):
        out = os.path.join(CACHE_DIR, name)
        os.makedirs(out, exist_ok=True)
        jobs = [(os.path.join(folder, f), os.path.join(out, f.replace(".v.gz", ".npz"))) for f in netlist_files(folder)]
        jobs = [j for j in jobs if not os.path.isfile(j[1])]
        print(f"Caching {len(jobs)} {name} netlists...", flush=True)
        with Pool(workers) as pool:
            for i, (f, n, e) in enumerate(pool.imap_unordered(cache_one, jobs)):
                if (i + 1) % 50 == 0 or i + 1 == len(jobs):
                    print(f"  [{i+1}/{len(jobs)}] {f}: {n} nodes, {e} edges", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# encoding
# ---------------------------------------------------------------------------------------------------------------

def hashed_vector(key, length, kind):
    seed = int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8).digest(), "little")
    rng = np.random.default_rng(seed)
    if kind == "uniform":
        return rng.random(length).astype(np.float32)
    return (rng.integers(0, 2, length, dtype=np.int8) * 2 - 1).astype(np.float32)


def aggregate(A, H, agg, deg):
    C = A @ H
    if agg == "mean":
        C /= np.maximum(deg, 1)[:, None]
    elif agg == "sign":
        C = np.sign(C)
    return C


PERM_GROUP = 32


def permute(C):
    # Fixed permutation rho: rotate by one position within each group of PERM_GROUP columns. Equivalent to the
    # original encoding's rotation for marking path positions, but column blocks aligned to the groups stay
    # independent.
    n, b = C.shape
    return np.roll(C.reshape(n, b // PERM_GROUP, PERM_GROUP), 1, axis=2).reshape(n, b)


def encode_direction(T_names, types, A, cfg, length, direction):
    n = len(types)
    deg = np.asarray(A.sum(axis=1)).ravel().astype(np.float32)
    weights = [cfg["gamma"] ** k if k >= cfg["k_min"] else 0.0 for k in range(cfg["levels"] + 1)]
    item = np.stack([hashed_vector(f"{cfg['seed']}:type:{t}", length, cfg["vectors"]) for t in T_names])
    keys = [hashed_vector(f"{cfg['seed']}:key:{direction}:{k}", length, "bipolar") for k in range(cfg["levels"] + 1)]
    out = np.zeros(length, dtype=np.float64)
    G = PERM_GROUP
    assert length % G == 0, f"vector length {length} must be a multiple of {G}"
    block = int(max(G, min(length, 4e7 // max(n, 1))) // G * G)
    for start in range(0, length, block):
        cols = slice(start, min(start + block, length))
        T = item[:, cols][types]
        H = T.copy()
        if weights[0]:
            out[cols] += weights[0] * H.sum(axis=0)
        for k in range(1, cfg["levels"] + 1):
            C = aggregate(A, H, cfg["agg"], deg)
            if cfg["order"] == "permute":
                C = permute(C)            # inputs d levels below the root end up permuted d times
            else:
                C = C * keys[k][cols]     # "key": order-blind (binding is commutative); kept for comparison
            if cfg["combine"] == "bind":
                H = T * C
            else:
                H = cfg["alpha"] * T + C
            if weights[k]:
                out[cols] += weights[k] * H.sum(axis=0)
    return out


def normalize_graph(names, types, drivers, loads, contract, tie_as_input):
    # Layout-invariant normalization (applied to every netlist, training and test alike):
    #   - cells whose name starts with a prefix in `contract` (e.g. BUF, HB) are treated as wires: they are removed
    #     and each of their loads is connected to the cell that ultimately drives the buffer chain;
    #   - tie cells (TIEHI/TIELO) become "input" nodes (constants).
    names = [str(x) for x in names]
    if tie_as_input:
        if "input" not in names:
            names.append("input")
        inp = names.index("input")
        types = np.array([inp if names[t].startswith("TIE") else t for t in types], dtype=np.int32)
    if not contract:
        return np.array(names), types, drivers, loads
    removed_type = np.array([any(nm.startswith(p) for p in contract) for nm in names])
    removed = removed_type[types]
    n = len(types)
    single_driver = np.full(n, -1, dtype=np.int64)
    single_driver[loads[removed[loads]]] = drivers[removed[loads]]  # a buffer has one input
    def resolve(u):
        seen = 0
        while removed[u] and single_driver[u] >= 0 and seen < n:
            u = single_driver[u]
            seen += 1
        return u
    resolved = {u: resolve(u) for u in np.unique(drivers[removed[drivers]])}
    keep_edge = ~removed[loads]
    new_drivers = np.array([resolved.get(u, u) if removed[u] else u for u in drivers[keep_edge]], dtype=np.int64)
    new_loads = loads[keep_edge]
    ok = ~removed[new_drivers]          # drop edges from undriven buffer chains
    new_drivers, new_loads = new_drivers[ok], new_loads[ok]
    index = np.cumsum(~removed) - 1     # reindex the remaining nodes
    return np.array(names), types[~removed], index[new_drivers].astype(np.int32), index[new_loads].astype(np.int32)


def encode_netlist(args):
    path, cfg = args
    g = np.load(path, allow_pickle=False)
    names, types, drivers, loads = normalize_graph(g["names"], g["types"], g["drivers"], g["loads"],
                                                   cfg["contract"], cfg["tie_as_input"])
    n = len(types)
    # A_in[load, driver] = 1 (fan-in); A_out = A_in^T (fan-out)
    A_in = sp.csr_matrix((np.ones(len(drivers), dtype=np.float32), (loads, drivers)), shape=(n, n))
    A_in.data[:] = 1.0  # duplicate edges count once
    dirs = ["in", "out"] if cfg["dirs"] == "both" else [cfg["dirs"]]
    length = cfg["dim"] // len(dirs)
    parts = []
    for d in dirs:
        A = A_in if d == "in" else A_in.T.tocsr()
        v = encode_direction(names, types, A, cfg, length, d)
        nrm = np.linalg.norm(v)
        parts.append(v / nrm if nrm > 0 else v)
    return np.concatenate(parts).astype(np.float32)


def encode_set(name, cfg, workers):
    folder = os.path.join(CACHE_DIR, name)
    files = sorted(f for f in os.listdir(folder) if f.endswith(".npz"))
    with Pool(workers) as pool:
        X = pool.map(encode_netlist, [(os.path.join(folder, f), cfg) for f in files], chunksize=1)
    return np.array(X), [f.replace(".npz", ".v.gz") for f in files]


# ---------------------------------------------------------------------------------------------------------------
# evaluation (same classifier, folds and cases as load_and_classify.py)
# ---------------------------------------------------------------------------------------------------------------

def parse_name(f):
    design, tool, age, speed = f.split(".")[:4]
    return design, tool, age, speed


def centroid_classifier(X_train, y_train, X_test, center=False):
    # Same as hd_xor_classifier: cosine similarity to the sum of each class's training vectors
    if center:
        mu = X_train.mean(axis=0)
        X_train, X_test = X_train - mu, X_test - mu
    protos = np.stack([X_train[y_train == t].sum(axis=0) for t in TOOLS])
    protos /= np.linalg.norm(protos, axis=1, keepdims=True)
    Xn = X_test / np.maximum(np.linalg.norm(X_test, axis=1, keepdims=True), 1e-12)
    return np.array(TOOLS)[np.argmax(Xn @ protos.T, axis=1)]


def evaluate(X, files, Xt, tfiles, center=False, clf=None):
    if clf is None:
        clf = lambda a, b, c: centroid_classifier(a, b, c, center)
    X = np.where(np.isfinite(X), X, 0.01)
    y = np.array([parse_name(f)[1] for f in files])
    yt = np.array([parse_name(f)[1] for f in tfiles])
    ids, groups = {}, []
    for f in files:
        ids.setdefault(parse_name(f)[0], len(ids) + 1)
        groups.append(ids[parse_name(f)[0]])
    pred = np.empty(len(y), dtype=object)
    for tr, te in GroupKFold(n_splits=5).split(X, y, groups):
        pred[te] = clf(X[tr], y[tr], X[te])
    res = {"cv": float(np.mean(pred == y))}
    keys = [parse_name(f) for f in files]
    tkeys = [parse_name(f) for f in tfiles]
    tdesigns = {k[0] for k in tkeys}
    rows = [keys.index(k) for k in tkeys]
    errors = {}
    for case in (1, 2, 3):
        if case == 1:
            train = np.array([k not in tkeys for k in keys])
        elif case == 2:
            train = np.ones(len(keys), dtype=bool)
        else:
            train = np.array([k[0] not in tdesigns for k in keys])
        post = clf(X[train], y[train], Xt)
        pre = clf(X[train], y[train], X[rows])
        res[f"case{case}"] = float(np.mean(post == yt))
        res[f"pre{case}"] = float(np.mean(pre == yt))
        errors[case] = [f"{tkeys[i][0]}.{yt[i]}->{post[i]}" for i in range(len(yt)) if post[i] != yt[i]]
    return res, errors


def log_result(tag, cfg, res, errors):
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    new = not os.path.isfile(RESULTS)
    with open(RESULTS, "a") as f:
        if new:
            f.write("tag\tcv\tcase1\tcase2\tcase3\tpre1\tpre2\tpre3\tcase3_errors\tconfig\n")
        f.write(f"{tag}\t{res['cv']:.4f}\t{res['case1']:.2f}\t{res['case2']:.2f}\t{res['case3']:.2f}\t"
                f"{res['pre1']:.2f}\t{res['pre2']:.2f}\t{res['pre3']:.2f}\t{' '.join(errors[3])}\t{json.dumps(cfg)}\n")


def summary(tag, res, errors):
    return (f"{tag}: CV {res['cv']*100:.1f}% | post-layout C1 {res['case1']*100:.0f}% C2 {res['case2']*100:.0f}% "
            f"C3 {res['case3']*100:.0f}% | pre C1 {res['pre1']*100:.0f}% C2 {res['pre2']*100:.0f}% "
            f"C3 {res['pre3']*100:.0f}% | C3 errors: {', '.join(errors[3]) or 'none'}")


def main():
    parser = argparse.ArgumentParser(description="Version-2 HDC netlist encodings (directed message passing).")
    parser.add_argument("--build-cache", action="store_true", help="Parse all netlists into graph_cache/")
    parser.add_argument("--check-legacy", action="store_true", help="Evaluate the saved set-60 hypervectors with this harness")
    parser.add_argument("--config", default="{}", help="JSON with settings that differ from DEFAULTS")
    parser.add_argument("--tag", default="", help="Name of this variant (files: hypervectors/v2_<tag>_*)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--no-save", action="store_true", help="Don't save the hypervectors")
    args = parser.parse_args()

    if args.build_cache:
        build_cache(args.workers)
        return
    if args.check_legacy:
        F = netlist_files(RESYNTH_DIR)
        TF = json.load(open(os.path.join(HV_DIR, "test_meta.json")))["files"]
        X = np.load(os.path.join(SCRIPT_DIR, "..", "tool", "hypervectors", "60_hypervector.npy"))
        Xt = np.load(os.path.join(HV_DIR, "test_hypervector.npy"))
        res, errors = evaluate(X, F, Xt, TF)
        print(summary("legacy set 60", res, errors))
        return

    cfg = dict(DEFAULTS, **json.loads(args.config))
    tag = args.tag or "_".join(f"{k}{v}" for k, v in sorted(json.loads(args.config).items())) or "default"
    start = time.time()
    X, files = encode_set("resynth", cfg, args.workers)
    Xt, tfiles = encode_set("test", cfg, args.workers)
    res, errors = evaluate(X, files, Xt, tfiles, cfg["center"])
    print(summary(tag, res, errors) + f" | {time.time() - start:.0f}s", flush=True)
    log_result(tag, cfg, res, errors)
    if not args.no_save:
        out = lambda s: os.path.join(HV_DIR, f"v2_{tag}_{s}")
        np.save(out("hypervector.npy"), X)
        np.save(out("test_hypervector.npy"), Xt)
        y = [parse_name(f) for f in files]
        np.save(out("tool.npy"), np.array([k[1] for k in y]))
        np.save(out("age.npy"), np.array([k[2] for k in y]))
        np.save(out("speed.npy"), np.array([k[3] for k in y]))
        json.dump(files, open(out("files.json"), "w"), indent=1)
        json.dump(tfiles, open(out("test_files.json"), "w"), indent=1)
        json.dump(cfg, open(out("meta.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

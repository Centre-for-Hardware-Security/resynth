# The four original HDC encodings (../tool/model_fixedDFS_{star,ring,path,directed}.py) with three optional changes:
#
#   --vectors bipolar    +-1 gate-type hypervectors instead of np.random.rand (uniform [0, 1))
#   --count pow0.25      every distinct path / ring / n-gram weighted by count^0.25 (also sqrt, log, binary, powP)
#                        instead of its raw count; "raw" reproduces the original bundling (sum of all paths)
#   --visited none       star / directed: no visited set (every path is followed; same stopping rules)
#   --include-root       star / directed: every path starts with the root's own gate type
#   --lengths all        star / directed: every prefix of each DFS path (1 .. depth gates beyond the root) is kept,
#                        not only the full-length paths; path: all k-grams, k = 1 .. n; the bundle of each length
#                        is L2-normalized before the lengths are added. Ring already keeps every level (not applicable).
#                        "full" = original behaviour.
#
# Everything else is the original: each script's own netlist parser (imported from ../tool), and the original
# searches -- the DFS with one visited set per root (star: undirected graph; directed: fan-in and fan-out graphs,
# concatenated halves), the ring BFS levels, and the path DFS from every primary input to the primary outputs
# (imported). Gate types are hashed to their hypervectors (same vector for the same type in every netlist).
#
# Differences from the original scripts that are always on:
#   - path: each distinct n-gram gets its own hypervector. The original memo key "".join(io_path[i:i+depth-1]) uses
#     only the first n-1 gates, so n-grams sharing those reuse the first one's hypervector; and its loop
#     range(len(io_path) - depth) skips the last n-gram of every path. Both are fixed here.
#   - star / directed with --lengths full: a root with no neighbours contributes nothing (the original adds the
#     empty path's all-ones product).
#   - Final normalization: L2 (directed: each half L2-normalized before concatenation) instead of division by max.
#
# Outputs: hypervectors/<name>_{hypervector,tool,age,speed,test_hypervector}.npy, _files.json, _test_files.json,
# _meta.json (loadable with load_and_classify.py --load-hv NAME --hv-dir hypervectors --test-hv-name NAME), and a
# result line in logs/hdc_tool_damped_results.tsv (one-shot centroid classifier, 5-fold CV + Cases 1-3).
#
# Usage:
#   python model_fixedDFS_damped.py --encoding star --depth 3 --vectors bipolar --count pow0.25 --lengths all

import argparse
import importlib.util
import json
import os
import sys
import time
from collections import Counter, deque
from multiprocessing import Pool

import numpy as np

_argv, sys.argv = sys.argv, sys.argv[:1]
import model_hdc_directed_v2 as v2
sys.argv = _argv

TOOL_DIR = os.path.join(v2.SCRIPT_DIR, "..", "tool")


# Weight of a path that occurs c times (count dampening)
def count_weight(c, mode):
    c = c.astype(np.float64)
    if mode.startswith("pow"):      # e.g. "pow0.25": count ** 0.25 (raw = pow1, sqrt = pow0.5, binary = pow0)
        return c ** float(mode[3:])
    return {"raw": c, "sqrt": np.sqrt(c), "log": np.log1p(c), "binary": np.ones_like(c)}[mode]

CFG = {}
MODULE = None


def load_module(encoding):
    path = os.path.join(TOOL_DIR, f"model_fixedDFS_{encoding}.py")
    spec = importlib.util.spec_from_file_location(f"orig_{encoding}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def init_worker(cfg):
    global CFG, MODULE
    CFG = cfg
    MODULE = load_module(cfg["encoding"])
    sys.setrecursionlimit(10000)


# ---------------------------------------------------------------------------------------------------------------
# symbol extraction (ports of the original searches; symbols are tuples of gate-type strings)
# ---------------------------------------------------------------------------------------------------------------

def dfs_symbols(graph, gate_nodes, depth, all_lengths, shared_visited=True, include_root=False):
    # Port of star_encode + DFS_recursion: one shared visited set per root. Returns {length: Counter(path tuple)}.
    # shared_visited=False: no visited set, every path (walk) from the root is followed (same stopping rules).
    # include_root=True: every path starts with the root's own gate type (and the root alone is a length-1 path).
    bags = {}
    io = ("input", "output")

    for root in graph.keys():
        prefix = (gate_nodes[root],) if include_root else ()

        def emit(path):
            if path:
                full = prefix + path
                bags.setdefault(len(full), Counter())[full] += 1

        if include_root and all_lengths:
            bags.setdefault(1, Counter())[prefix] += 1
        visited = {root}

        def rec(curr, in_depth, path):
            new_depth = in_depth - 1
            if new_depth == 0 or curr not in graph or (new_depth < depth and gate_nodes[curr] in io):
                if not all_lengths:
                    emit(path)
                return
            passed = False
            for nb in graph[curr].keys():
                if shared_visited:
                    if nb in visited:
                        continue
                    visited.add(nb)
                new_path = path + (gate_nodes[nb],)
                passed = True
                if all_lengths:
                    emit(new_path)
                rec(nb, new_depth, new_path)
            if not passed and not all_lengths:
                emit(path)

        rec(root, depth + 1, ())
    return bags


def ring_symbols(graph, gate_nodes, depth):
    # Port of ring_encode: BFS levels around every root. Returns {level k: Counter((sorted gate types at level k))}.
    bags = {}
    io = ("input", "output")
    for root in graph.keys():
        visited = {root}
        bfs = deque([root])
        old = 1
        for k in range(depth + 1):
            ring = []
            new = 0
            for _ in range(old):
                curr = bfs.popleft()
                if curr not in graph or (k < depth and gate_nodes[curr] in io):
                    continue
                ring.append(gate_nodes[curr])
                if k < depth:
                    for nb in graph[curr].keys():
                        if nb in visited:
                            continue
                        visited.add(nb)
                        bfs.append(nb)
                        new += 1
            old = new
            if ring:
                bags.setdefault(k, Counter())[tuple(sorted(ring))] += 1
    return bags


def path_symbols(graph, gate_nodes, primary_inputs, primary_outputs, n, all_lengths):
    # Original path DFS (imported) from every primary input; then n-grams along every input-output path.
    io_paths = {}
    for pi in primary_inputs:
        MODULE.DFS_recursion(graph, pi, 0, [gate_nodes[pi]], {pi: "visited"}, io_paths, gate_nodes, pi,
                             primary_outputs)
    bags = {}
    for p in io_paths.values():
        for k in (range(1, n + 1) if all_lengths else [n]):
            for i in range(len(p) - k + 1):
                bags.setdefault(k, Counter())[tuple(p[i:i + k])] += 1
    return bags


# ---------------------------------------------------------------------------------------------------------------
# hypervectors
# ---------------------------------------------------------------------------------------------------------------

def item(t, length):
    return v2.hashed_vector(f"{CFG['seed']}:type:{t}", length, CFG["vectors"])


def bag_vector(bags, length, ring):
    # sum over lengths of (optionally L2-normalized) sum_s f(count_s) * HV(s)
    out = np.zeros(length)
    for k in sorted(bags):
        syms = list(bags[k].keys())
        w = count_weight(np.array([bags[k][s] for s in syms]), CFG["count"])
        types = sorted({t for s in syms for t in s})
        index = {t: i for i, t in enumerate(types)}
        T = np.stack([item(t, length) for t in types]).astype(np.float64)
        if ring:
            # ring HV = sum of its gates' vectors rotated by (level + 1), as in ring_encode; linear in type counts
            a = np.zeros(len(types))
            for s, ws in zip(syms, w):
                for t in s:
                    a[index[t]] += ws
            v = np.roll(a @ T, k + 1)
        else:
            # path HV = prod_i roll(T(type_i), i), as precomputed_permutes[type][i] in the original
            S = np.array([[index[t] for t in s] for s in syms])
            v = np.zeros(length)
            chunk = max(1, int(5e6 // length))
            for c in range(0, len(syms), chunk):
                H = np.ones((min(chunk, len(syms) - c), length))
                for i in range(S.shape[1]):
                    H *= np.roll(T[S[c:c + chunk, i]], i, axis=1)
                v += w[c:c + chunk] @ H
        if CFG["lengths"] == "all" and len(bags) > 1:
            v /= max(np.linalg.norm(v), 1e-12)
        out += v
    return out


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


def encode_one(path):
    enc, depth, dim = CFG["encoding"], CFG["depth"], CFG["dim"]
    info = MODULE.parse_verilog_with_regex(path)
    if info is None:
        return np.zeros(dim)
    all_lengths = CFG["lengths"] == "all"
    if enc == "directed":
        left, right, gate_nodes = info
        half = dim // 2
        return np.concatenate([unit(bag_vector(dfs_symbols(g, gate_nodes, depth, all_lengths, CFG["visited"] == "shared",
                                                           CFG["include_root"]), half, False))
                               for g in (left, right)])
    if enc == "star":
        graph, gate_nodes = info
        return unit(bag_vector(dfs_symbols(graph, gate_nodes, depth, all_lengths, CFG["visited"] == "shared",
                                           CFG["include_root"]), dim, False))
    if enc == "ring":
        graph, gate_nodes = info
        return unit(bag_vector(ring_symbols(graph, gate_nodes, depth), dim, True))
    graph, gate_nodes, primary_inputs, primary_outputs = info
    return unit(bag_vector(path_symbols(graph, gate_nodes, primary_inputs, primary_outputs, depth, all_lengths),
                           dim, False))


def encode_folder(folder, cfg, workers):
    files = v2.netlist_files(folder)
    paths = [os.path.join(folder, f) for f in files]
    order = sorted(range(len(paths)), key=lambda i: -os.path.getsize(paths[i]))
    with Pool(workers, initializer=init_worker, initargs=(cfg,)) as pool:
        out = pool.map(encode_one, [paths[i] for i in order], chunksize=1)
    X = np.empty((len(files), cfg["dim"]), dtype=np.float32)
    for i, x in zip(order, out):
        X[i] = x
    return X, files


def main():
    parser = argparse.ArgumentParser(description="Original star/ring/path/directed HDC encodings with dampening.")
    parser.add_argument("--encoding", choices=["star", "ring", "path", "directed"], required=True)
    parser.add_argument("--depth", type=int, default=3, help="DFS depth / ring levels / n-gram size n")
    parser.add_argument("--dim", type=int, default=2048)
    parser.add_argument("--vectors", choices=["uniform", "bipolar"], default="bipolar")
    parser.add_argument("--count", default="pow0.25", help="raw, sqrt, log, binary or powP")
    parser.add_argument("--lengths", choices=["full", "all"], default="all")
    parser.add_argument("--visited", choices=["shared", "none"], default="shared",
                        help="star/directed: shared = original visited set per root; none = follow every path")
    parser.add_argument("--include-root", action="store_true", help="star/directed: start every path with the root gate")
    parser.add_argument("--seed", type=int, default=5)
    parser.add_argument("--name", default="", help="Output name (default derived from the settings)")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()

    cfg = {k: getattr(args, k) for k in ("encoding", "depth", "dim", "vectors", "count", "lengths", "seed", "visited",
                                         "include_root")}
    name = args.name or (f"{args.encoding}_d{args.depth}_{args.vectors}_{args.count}_{args.lengths}"
                         f"{'_novisited' if args.visited == 'none' else ''}{'_root' if args.include_root else ''}")
    start = time.time()
    X, files = encode_folder(v2.RESYNTH_DIR, cfg, args.workers)
    Xt, tfiles = encode_folder(v2.TEST_DIR, cfg, args.workers)
    res, errors = v2.evaluate(X, files, Xt, tfiles)
    print(v2.summary(name, res, errors) + f" | {time.time() - start:.0f}s", flush=True)
    v2.RESULTS = os.path.join(v2.SCRIPT_DIR, "logs", "hdc_tool_damped_results.tsv")
    v2.log_result(name, cfg, res, errors)
    if not args.no_save:
        out = lambda s: os.path.join(v2.HV_DIR, f"{name}_{s}")
        np.save(out("hypervector.npy"), X)
        np.save(out("test_hypervector.npy"), Xt)
        keys = [v2.parse_name(f) for f in files]
        np.save(out("tool.npy"), np.array([k[1] for k in keys]))
        np.save(out("age.npy"), np.array([k[2] for k in keys]))
        np.save(out("speed.npy"), np.array([k[3] for k in keys]))
        json.dump(files, open(out("files.json"), "w"), indent=1)
        json.dump(tfiles, open(out("test_files.json"), "w"), indent=1)
        json.dump(cfg, open(out("meta.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

# Encode the Resynth and post-layout netlists with the ORIGINAL CircuitHD-style encoders, unmodified, in parallel:
#   star: ../tool/model_fixedDFS_star.py, path: ../tool/model_fixedDFS_path.py (both unchanged since commit b4341cd,
#   which saved hypervector sets 57 path / 58 ring / 59 star), ring: original_encoders/model_fixedDFS_ring_b4341cd.py
#   (git show b4341cd:tool/model_fixedDFS_ring.py). The ring script was edited afterwards (f955308: gate-type key and
#   permutation index i -> i+1) in a way that raises IndexError when all depth+1 rings are non-empty, so set 58 can
#   only have come from the b4341cd version.
#
# Each encoder module is imported as is and its globals are set the way its own main() sets them when it saves
# hypervectors (--save-hypervectors): DIM, depth, GATE_TYPES = DEFAULT_ASAP7_GATE_TYPES, np.random.seed(rnd_seed),
# IM (one np.random.rand(DIM) vector per predefined gate type, in list order) and precomputed_permutes (each script's
# own permutation formula). Then its encode_netlist() is called on every netlist.
#
# Gate types in the netlists that the predefined list doesn't cover get new random vectors drawn AFTER all the
# predefined ones (sorted by name), so every predefined vector is unchanged (same approach as load_and_classify.py).
# Note: the path and (b4341cd) ring encoders key gate types on the full cell name (e.g. INVx1_ASAP7_75t_L), so the
# SLVT cells (*_ASAP7_75t_SL) that Innovus inserts are new, unseen types for them; star strips the suffix.
# --merge-vt maps *_SL to the *_L vector for path / ring instead (a modification; off by default).
#
# Rows follow sorted filename order (what load_and_classify.py expects). Outputs, loadable with
#   python load_and_classify.py --load-hv NAME --hv-dir hypervectors --test-hv-name NAME [...]
# hypervectors/NAME_{hypervector,tool,age,speed,test_hypervector}.npy, NAME_files.json, NAME_test_files.json, NAME_meta.json
#
# Usage:
#   python -u encode_original_hdc.py --encoding star --depth 3 --name orig_star_d3_reblind --workers 12

import argparse
import importlib.util
import json
import os
import sys
import time
import multiprocessing as mp

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.join(SCRIPT_DIR, "..", "tool")
RESYNTH_DIR = os.path.join(SCRIPT_DIR, "..", "blinded_netlists")
TEST_DIR = os.path.join(SCRIPT_DIR, "blinded_netlists")
HV_DIR = os.path.join(SCRIPT_DIR, "hypervectors")

ENC = None


def load_module(encoding, streaming=False):
    if encoding == "star" and streaming:     # bit-identical output, one gate's paths in memory at a time
        path = os.path.join(SCRIPT_DIR, "original_encoders", "model_fixedDFS_star_streaming.py")
    elif encoding == "ring":
        path = os.path.join(SCRIPT_DIR, "original_encoders", "model_fixedDFS_ring_b4341cd.py")
    else:
        path = os.path.join(TOOL_DIR, f"model_fixedDFS_{encoding}.py")
    spec = importlib.util.spec_from_file_location(f"orig_{encoding}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def type_key(encoding, cell):
    # star parser stores gate_type.split("_")[0]; path and b4341cd ring store the full cell name
    return cell.split("_")[0] if encoding == "star" else cell


def setup_encoder(encoding, depth, dim, extra_types, merge_vt, streaming=False):
    enc = load_module(encoding, streaming)
    enc.DIM = dim
    enc.halfDIM = int(dim / 2)
    enc.depth = depth
    enc.GATE_TYPES = enc.DEFAULT_ASAP7_GATE_TYPES
    np.random.seed(enc.rnd_seed)
    enc.IM = {type_key(encoding, gate): np.random.rand(dim,) for gate in enc.GATE_TYPES}
    for t in extra_types:                      # unseen types: drawn after the predefined ones
        if t not in enc.IM:
            enc.IM[t] = np.random.rand(dim,)
    enc.precomputed_permutes.clear()
    for gate_type in enc.IM.keys():
        if encoding == "star":                 # range(depth): IM, roll 1, ..., roll depth-1
            enc.precomputed_permutes[gate_type] = [enc.IM[gate_type] if i == 0 else np.roll(enc.IM[gate_type], i)
                                                   for i in range(depth)]
        else:                                  # path and b4341cd ring, range(depth+1): IM, roll 1, ..., roll depth
            enc.precomputed_permutes[gate_type] = [enc.IM[gate_type] if i == 0 else np.roll(enc.IM[gate_type], i)
                                                   for i in range(depth + 1)]
    if encoding in ("path", "ring") and merge_vt:
        for gate_type in list(enc.precomputed_permutes):
            if gate_type.endswith("_ASAP7_75t_L"):
                enc.precomputed_permutes[gate_type[:-1] + "SL"] = enc.precomputed_permutes[gate_type]
    return enc


def init_worker(encoding, depth, dim, extra_types, merge_vt, streaming=False):
    global ENC
    sys.setrecursionlimit(100000)
    ENC = setup_encoder(encoding, depth, dim, extra_types, merge_vt, streaming)


def encode_one(path):
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):    # the encoders print per-netlist debug output
        return np.asarray(ENC.encode_netlist(path), dtype=np.float64)


def cell_types(enc_module, encoding, path):
    import gzip, re
    with gzip.open(path, "rt") as f:
        text = f.read()
    return {type_key(encoding, c) for c in re.findall(r"^\s*([A-Za-z0-9]+_ASAP7_75t_[A-Z]+)\s", text, re.M)}


def netlist_files(folder, parse_filename):
    return sorted(f for f in os.listdir(folder) if f.endswith(".v.gz") and parse_filename(f))


# Peak memory per MB of gzipped netlist, measured on aes_256 (200k cells): ring keeps one DIM-long int vector per gate
GB_PER_MB = {"ring": 1.25, "star": 1.15, "path": 0.35}
# Streaming star keeps one gate's paths at a time: the memo cache (up to max_memos path vectors, ~1.6 GB) dominates.
# Measured peaks: 0.15-0.4 GB on small netlists, 1.53 GB riscv_ss_32 (1.26 MB), ~1.4 GB or1200 (15 MB)
STAR_STREAMING_GB = (0.12, 1.0)    # (per MB of gzipped netlist, base)


def encode_child(path, conn, cap_gb=None):
    if cap_gb:                                 # hard cap: going over raises MemoryError instead of swapping
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (int(cap_gb * 2**30),) * 2)
    try:
        conn.send(("ok", encode_one(path)))
    except MemoryError:                        # over --max-gb-per-netlist: handled like a process that died
        conn.send(("memory", None))
    except BaseException as e:
        conn.send(("error", repr(e)))
    conn.close()


# Encode the netlists in parallel, largest first, keeping the summed memory estimate of the running jobs under
# --mem-budget-gb. Every netlist gets its own forked process so its memory is given back. A process that dies
# without returning a result (e.g. killed by the kernel OOM killer; the estimate is only a rough guide) is retried
# once on its own, with nothing else running (multiprocessing.Pool would instead wait forever for the lost task).
# If it dies again: with fallback=None the run stops with an error; otherwise its row is fallback[i] (an old
# hypervector set in the same file order, or NaN) and its file name is returned in the list of substituted rows.
def encode_folder(folder, files, args, extra_types, fallback=None):
    if ENC is None:                            # set up once in the parent; forked children inherit it
        init_worker(args.encoding, args.depth, args.dim, extra_types, args.merge_vt, args.streaming)
    ctx = mp.get_context("fork")
    paths = [os.path.join(folder, f) for f in files]
    per_mb, base_gb = STAR_STREAMING_GB if (args.encoding == "star" and args.streaming) else (GB_PER_MB[args.encoding], 0.3)
    est = [os.path.getsize(p) / 1e6 * per_mb + base_gb for p in paths]
    pending = sorted(range(len(paths)), key=lambda i: -est[i])
    X = [None] * len(paths)
    running, retried, used, done, substituted = {}, set(), 0.0, 0, []
    while pending or running:
        k = 0
        while k < len(pending) and len(running) < args.workers:
            i = pending[k]
            if i in retried and running:       # a retry waits until it can run alone
                break
            if not running or (i not in retried and used + est[i] <= args.mem_budget_gb):
                recv_conn, send_conn = ctx.Pipe(duplex=False)
                proc = ctx.Process(target=encode_child, args=(paths[i], send_conn, args.max_gb_per_netlist))
                proc.start()
                send_conn.close()
                running[i] = (proc, recv_conn)
                used += est[i]
                pending.pop(k)
            else:
                k += 1
        time.sleep(0.5)
        for i, (proc, conn) in list(running.items()):
            if not conn.poll():                # no result yet and the pipe is still open: still running
                continue
            try:
                result = conn.recv()
            except EOFError:                   # pipe closed without a result: the process died
                result = None
            proc.join()
            if result is not None and result[0] == "memory":
                result = None
            if result is not None:
                status, value = result
                if status != "ok":
                    raise RuntimeError(f"encoding {paths[i]} failed: {value}")
                X[i] = value
                done += 1
                if done % 50 == 0 or done == len(paths):
                    print(f"  {done}/{len(paths)} encoded ({time.time() - START:.0f}s)", flush=True)
            else:
                if i in retried and fallback is not None:
                    print(f"  WARNING: {os.path.basename(paths[i])} failed again running alone; its row is taken from "
                          f"the fallback instead", flush=True)
                    X[i] = np.asarray(fallback[i], dtype=np.float64)
                    substituted.append(files[i])
                    done += 1
                elif i in retried:
                    raise RuntimeError(f"encoding {paths[i]} died twice (exit code {proc.exitcode}), "
                                       f"the second time running alone")
                else:
                    print(f"  WARNING: {os.path.basename(paths[i])} ran out of memory or its process died (exit code "
                          f"{proc.exitcode}); retrying it on its own", flush=True)
                    retried.add(i)
                    pending.insert(0, i)
            conn.close()
            del running[i]
            used -= est[i]
    return np.array(X), substituted


def main():
    global START
    parser = argparse.ArgumentParser(description="Encode netlists with the unmodified ../tool star/ring/path encoders.")
    parser.add_argument("--encoding", choices=["star", "ring", "path"], required=True)
    parser.add_argument("--depth", type=int, required=True, help="star: DFS depth; ring: levels; path: n-gram size n")
    parser.add_argument("--dim", type=int, default=2048)
    parser.add_argument("--name", required=True, help="Output name in hypervectors/")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--mem-budget-gb", type=float, default=16.0,
                        help="Upper bound on the summed memory estimate of the netlists being encoded at once")
    parser.add_argument("--merge-vt", action="store_true",
                        help="path / ring: give *_ASAP7_75t_SL cells the vector of the *_L cell (modification)")
    parser.add_argument("--max-gb-per-netlist", type=float, default=None,
                        help="Hard address-space cap per encoding process (RLIMIT_AS); a netlist over it fails with "
                             "MemoryError instead of pushing the machine into swap")
    parser.add_argument("--streaming", action="store_true",
                        help="star: use original_encoders/model_fixedDFS_star_streaming.py (same output, much less memory)")
    parser.add_argument("--test-only", action="store_true", help="Only encode the post-layout netlists")
    parser.add_argument("--fallback-hv", default=None,
                        help="Old Resynth hypervector set (.npy, rows in sorted filename order): a Resynth netlist whose "
                             "process dies twice gets its row from here (recorded in _meta.json); a post-layout one "
                             "gets a NaN row. Without it such a netlist stops the run")
    args = parser.parse_args()
    START = time.time()

    base = load_module(args.encoding, args.streaming)
    known = {type_key(args.encoding, g) for g in base.DEFAULT_ASAP7_GATE_TYPES}
    resynth_files = netlist_files(RESYNTH_DIR, base.parse_filename)
    test_files = netlist_files(TEST_DIR, base.parse_filename)

    # Cell types not in the predefined list (Resynth netlists first, then the post-layout ones)
    seen = set()
    for folder, files in ((RESYNTH_DIR, resynth_files), (TEST_DIR, test_files)):
        for f in files:
            seen |= cell_types(base, args.encoding, os.path.join(folder, f))
    extra = sorted(seen - known)
    if args.encoding in ("path", "ring") and args.merge_vt:
        extra = [t for t in extra if not (t.endswith("_SL") and t[:-2] + "L" in known)]
    print(f"{args.encoding} depth {args.depth}: {len(resynth_files)} Resynth + {len(test_files)} post-layout netlists; "
          f"{len(extra)} cell types outside the predefined list: {extra[:12]}{' ...' if len(extra) > 12 else ''}", flush=True)

    out = lambda s: os.path.join(HV_DIR, f"{args.name}_{s}")
    substituted = {"resynth": [], "post_layout": []}
    if not args.test_only:
        fallback = None
        if args.fallback_hv:
            fallback = np.load(args.fallback_hv)
            assert fallback.shape == (len(resynth_files), args.dim), fallback.shape
        X, substituted["resynth"] = encode_folder(RESYNTH_DIR, resynth_files, args, extra, fallback)
        labels = [base.parse_filename(f) for f in resynth_files]
        np.save(out("hypervector.npy"), X)
        np.save(out("tool.npy"), np.array([l["tool"] for l in labels]))
        np.save(out("age.npy"), np.array([l["age"] for l in labels]))
        np.save(out("speed.npy"), np.array([l["speed"] for l in labels]))
        json.dump(resynth_files, open(out("files.json"), "w"), indent=1)
        print(f"Saved the Resynth hypervectors ({time.time() - START:.0f}s)", flush=True)
    nan_rows = np.full((len(test_files), args.dim), np.nan) if args.fallback_hv else None
    Xt, substituted["post_layout"] = encode_folder(TEST_DIR, test_files, args, extra, nan_rows)
    np.save(out("test_hypervector.npy"), Xt)
    json.dump(test_files, open(out("test_files.json"), "w"), indent=1)
    json.dump({"encoding": args.encoding, "depth": args.depth, "dim": args.dim, "extra_types": extra,
               "merge_vt": args.merge_vt, "encoder": os.path.relpath(base.__file__, SCRIPT_DIR),
               "fallback_hv": args.fallback_hv, "substituted_rows": substituted},
              open(out("meta.json"), "w"), indent=1)
    print(f"Saved {out('*')} in {time.time() - START:.0f}s", flush=True)


if __name__ == "__main__":
    main()

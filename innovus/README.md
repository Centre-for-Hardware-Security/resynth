# Post-Layout Experiments and Replication

This folder holds the scripts for the post-layout experiment, plus the replication commands for the paper's models:
the gate-count SVM, the GNN (23 gate types), the bidirectional HDC encoding with two changes, and the original
star / ring / path HDC baselines.

Run every command from this folder (`innovus/`). Set up the environment first, from the repository root:

```bash
pip install -r requirements.txt      # tested with Python 3.8, CPU only
```

## Data

| Path | Contents |
|------|----------|
| `../blinded_netlists/` | The 948 Resynth netlists (training data; cross-validation) |
| `blinded_netlists/` | The 20 post-layout test netlists: 10 designs x toolA/toolB, `new.fast`, after place and route |
| `hypervectors/` | Saved HDC hypervectors for the four HDC models below (Resynth + post-layout rows) |
| `gate_counts/` | Cached cell-type counts for the SVM (rebuilt automatically if deleted) |

## Evaluation settings

* **5-fold CV**: design-grouped 5-fold cross-validation on the 948 Resynth netlists (all netlists of a design are in the same fold). Every model uses the same folds.
* **Case 1**: train on Resynth minus the 20 pre-layout versions of the test netlists, then test on the 20 post-layout netlists.
* **Case 2**: train on all 948 Resynth netlists.
* **Case 3**: train on Resynth minus every netlist of the 10 test designs (854 netlists).

For each case, the scripts also report the accuracy on the pre-layout versions of the same 20 netlists, as a reference.

## HDC models from the saved hypervectors

`load_and_classify.py` classifies a saved hypervector set. Replace `NAME` with one of the sets below.

```bash
NAME=directed_d3_bipolar_pow0.25_full_reblind
python load_and_classify.py --hv-dir hypervectors --load-hv $NAME --test-dir "" --kfold                                                   # 5-fold CV
python load_and_classify.py --hv-dir hypervectors --load-hv $NAME --test-hv-dir hypervectors --test-hv-name $NAME --exclude-selected-netlists   # Case 1
python load_and_classify.py --hv-dir hypervectors --load-hv $NAME --test-hv-dir hypervectors --test-hv-name $NAME                              # Case 2
python load_and_classify.py --hv-dir hypervectors --load-hv $NAME --test-hv-dir hypervectors --test-hv-name $NAME --exclude-whole-designs       # Case 3
```

| Set (`NAME`) | Model |
|--------------|-------|
| `directed_d3_bipolar_pow0.25_full_reblind` | Bidirectional encoding, dampened, depth 3 |
| `orig_star_d3_reblind` | Star baseline, depth 3 (unmodified `../tool/model_fixedDFS_star.py`) |
| `orig_ring_d3_reblind` | Ring baseline, depth 3 (`original_encoders/model_fixedDFS_ring_b4341cd.py`) |
| `orig_path_d2_reblind` | Path baseline, n = 2 (unmodified `../tool/model_fixedDFS_path.py`) |

## Re-encoding the hypervectors (optional)

These commands recreate the saved sets above. The saved sets are bit-identical to what the commands produce. Each command encodes both the Resynth and the post-layout netlists, then writes `hypervectors/<name>_*`.

```bash
# Bidirectional encoding (also prints its 5-fold CV and Case 1-3 results)
python -u model_fixedDFS_damped.py --encoding directed --depth 3 --vectors bipolar --count pow0.25 --lengths full --name directed_d3_bipolar_pow0.25_full_reblind

# Original baselines, using the unmodified encoders
python -u encode_original_hdc.py --encoding star --depth 3 --name orig_star_d3_reblind --streaming
python -u encode_original_hdc.py --encoding ring --depth 3 --name orig_ring_d3_reblind
python -u encode_original_hdc.py --encoding path --depth 2 --name orig_path_d2_reblind
```

* `--streaming` makes the star encoder use `original_encoders/model_fixedDFS_star_streaming.py`. Its output is identical to `../tool/model_fixedDFS_star.py`, but it keeps only one gate's paths in memory at a time. Without it, the largest netlists (`or1200_hp`) need about 30 GB of RAM; with it, about 2 GB.
* Use `--workers` and `--mem-budget-gb` to limit parallelism and memory on smaller machines.

## Gate-count SVM

```bash
python gate_count_svm.py        # prints 5-fold CV and Cases 1-3 (RBF kernel, standardized cell-type counts)
```

## GNN (23 gate types)

First convert the netlists to graph datasets, then train. Training is not seeded, so results vary slightly from run
to run. Converting and training on the full Resynth dataset needs about 22 GB of RAM.

```bash
python -u convert_netlist_updated.py --netlist_dir ../blinded_netlists --output_dir graph_data/resynth
python -u convert_netlist_updated.py --netlist_dir blinded_netlists    --output_dir graph_data/test

G="--data_root graph_data/resynth --test_root graph_data/test --model_dir gnn_models"
python -u train_model_updated.py $G --exclude-selected-netlists     # Case 1
python -u train_model_updated.py $G                                 # Case 2
python -u train_model_updated.py $G --exclude-whole-designs         # Case 3
python -u train_model_kfold.py --data_root graph_data/resynth --model_dir gnn_models   # 5-fold CV
```
## Case 1 and 3 Results

The paper reports 18 test netlists, with sha3_fast excluded because it is the same design as keccak. Those numbers
come from the per-netlist predictions the scripts print, with the two sha3_fast netlists left out: SVM 50% / 50%,
GNN 72% / 67%, and bidirectional with two changes 100% / 100% (Case 1 / Case 3).

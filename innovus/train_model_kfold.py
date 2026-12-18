# 5-fold design-grouped cross validation for the standard GNN 
#
# The model, training loop and hyperparameters are the ones in train_model_updated.py / ../tool/train_model_updated.py
# (GNNClassifier, hidden 64, Adam lr 0.005, batch 32, 100 epochs), imported unchanged. The only difference from
# ../tool/train_model_updated.py's CV is the fold assignment: that script numbers designs in os.listdir order, which
# doesn't match the graph order of the dataset (graphs are grouped by sorted design name), so its groups don't line
# up with the graphs.
#
# Input: a dataset made by convert_netlist_updated.py (sorted graph order, recorded in processed/files.json), e.g.
#   python -u convert_netlist_updated.py --netlist_dir ../blinded_netlists --output_dir graph_data_reblind/resynth
#   python -u train_model_kfold.py --data_root graph_data_reblind/resynth --model_dir gnn_models_reblind

import argparse
import json
import os
import random

import numpy as np
import torch
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold
from torch_geometric.loader import DataLoader

import train_model_updated as base  # NetlistDataset, GNNClassifier, train(), predict(), label checks


def main():
    parser = argparse.ArgumentParser(description="Standard GNN, 5-fold design-grouped CV (HDC folds).")
    parser.add_argument("--data_root", required=True, help="Dataset root with processed/{data.pt,vocab.json,labels_map.json,files.json}")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--model_dir", default="gnn_models_reblind")
    parser.add_argument("--name", default="gnn_kfold")
    args = parser.parse_args()

    rnd_seed = 42
    dataset = base.NetlistDataset(root=args.data_root)
    with open(os.path.join(args.data_root, "processed", "files.json")) as f:
        files = json.load(f)
    if files != sorted(files):
        raise ValueError("files.json is not in sorted filename order")
    base.check_labels(files, dataset, dataset.labels_map, "Resynth dataset")
    print(f"Graphs: {len(dataset)}   Features: {dataset.num_features}   Labels map: {dataset.labels_map}", flush=True)

    design_of = [base.netlist_key(f)[0] for f in files]
    ids = {}
    groups = np.array([ids.setdefault(d, len(ids) + 1) for d in design_of])
    y_all = np.array(base.graph_labels(dataset))
    preds = np.full(len(dataset), -1)
    fold_accs, fold_f1s = [], []
    os.makedirs(args.model_dir, exist_ok=True)

    for fold, (tr, te) in enumerate(GroupKFold(n_splits=5).split(np.zeros(len(y_all)), y_all, groups), 1):
        random.seed(rnd_seed)
        np.random.seed(rnd_seed)
        torch.manual_seed(rnd_seed)
        model = base.GNNClassifier(num_node_features=dataset.num_features, hidden_channels=64,
                                   num_classes=dataset.num_classes)
        loader = DataLoader(dataset[tr], batch_size=32, shuffle=True)
        optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
        criterion = torch.nn.CrossEntropyLoss()
        print(f"\nFold {fold}: train {len(tr)} graphs, test {len(te)} graphs", flush=True)
        for epoch in range(1, args.epochs + 1):
            loss = base.train(model, loader, optimizer, criterion, None)
            if epoch % 10 == 0:
                print(f"  Epoch {epoch:03d}: Avg. Training Loss: {loss:.4f}", flush=True)
        torch.save(model.state_dict(), os.path.join(args.model_dir, f"{args.name}_model_{fold}.pt"))
        fold_pred = np.array([-1 if p is None else p for p in base.predict(model, dataset[te])])
        preds[te] = fold_pred
        acc = float(np.mean(fold_pred == y_all[te]))
        fold_accs.append(acc)
        fold_f1s.append(f1_score(y_all[te], fold_pred, average="macro", labels=[0, 1, 2], zero_division=0))
        print(f"Fold {fold} accuracy: {acc:.4f}  macro F1: {fold_f1s[-1]:.4f}  "
              f"({int(np.sum(fold_pred == -1))} graphs without edges counted wrong)", flush=True)
        print(confusion_matrix(y_all[te], fold_pred, labels=[0, 1, 2]), flush=True)

    print(f"\n5-fold design-grouped CV accuracy: {np.mean(preds == y_all):.4f}  "
          f"(per fold: {' '.join(f'{a:.3f}' for a in fold_accs)}; mean of folds {np.mean(fold_accs):.4f})")
    print(f"Macro F1 (all folds): {f1_score(y_all, preds, average='macro', labels=[0, 1, 2], zero_division=0):.4f}")
    print("Confusion matrix summed over folds (rows = true, columns = predicted; tool A, B, C):")
    print(confusion_matrix(y_all, preds, labels=[0, 1, 2]))
    id_to_tool = {v: k for k, v in dataset.labels_map.items()}
    with open(os.path.join(args.model_dir, f"{args.name}_predictions.json"), "w") as f:
        json.dump({"files": files, "true": [id_to_tool[int(t)] for t in y_all],
                   "pred": [id_to_tool.get(int(p), "skipped") for p in preds], "fold_accuracy": fold_accs}, f, indent=1)


if __name__ == "__main__":
    main()

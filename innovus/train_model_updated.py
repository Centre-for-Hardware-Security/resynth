import os
import json
import torch
import torch.nn.functional as F
from torch_geometric.data import InMemoryDataset
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv, global_mean_pool
import argparse
import random
from sklearn.model_selection import GroupShuffleSplit
import numpy as np
import re
from sklearn.metrics.cluster import adjusted_rand_score
from sklearn.metrics import accuracy_score
from sklearn.metrics import f1_score
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
from sklearn.model_selection import GroupKFold
import matplotlib.pyplot as plt

# Parse filename to extract design, tool, age, and speed
def parse_filename(fname):
    match = re.match(r"(.*)\.(tool\w+)\.(old|new)\.(fast|slow)\.obfuscated\.v\.gz", fname)
    # match = re.match(r"(.*)\.(tool\w+)\.(old|new)\.(fast|slow)\.v\.gz", fname)
    if match:
        return {
            "design": match.group(1),
            "tool": match.group(2),
            "age": match.group(3),
            "speed": match.group(4)
        }
    return None

# Organize the reduced features into lists based on their predicted label
def organize_by_labels(y_pred, y_test, X_test_reduced, class_names, dont_match):
    pred_points_list = []
    actual_points_list = []
    labels = {}
    for actual_value in y_test:
        if actual_value not in labels:
            labels[actual_value] = 1
        else:
            labels[actual_value] = labels[actual_value] + 1
    for label in class_names:
        pred_points_list.append([]) 
        actual_points_list.append([])
    
    for i, coord in enumerate(X_test_reduced):
        if dont_match == True:
            pred_points_list[y_pred[i]].append(coord)
        else:
            for j, label in enumerate(class_names):
                if (y_pred[i] == label):
                    pred_points_list[j].append(list(coord))
                if (y_test[i] == label):
                    actual_points_list[j].append(list(coord))

    # Convert into a np array for plotting and readability
    pred_points_array = []
    actual_points_array = []
    for i, label in enumerate(class_names):
        pred_points_array.append(np.array(pred_points_list[i]))
        actual_points_array.append(np.array(actual_points_list[i]))

    return pred_points_array, actual_points_array

# ==============================================================================
#  STEP 1: CUSTOM PYTORCH GEOMETRIC DATASET
# ==============================================================================

class NetlistDataset(InMemoryDataset):
    """
    A PyTorch Geometric dataset that loads the pre-processed netlist data.
    It expects the 'processed' directory to already exist.
    """
    def __init__(self, root, transform=None, pre_transform=None):
        super().__init__(root, transform, pre_transform)
        # Load the processed data and metadata
        # PyTorch >= 2.6 only unpickles plain tensors by default, which data.pt is not; older versions don't take the argument.
        # mmap=True (PyTorch >= 2.1): the graph tensors stay file-backed (read-only use; batches are copies), so the
        # ~3.6 GB dataset is page cache the kernel can drop and re-read instead of memory that has to go to swap.
        # Same values either way.
        try:
            self.data, self.slices = torch.load(self.processed_paths[0], weights_only=False, mmap=True)
        except (TypeError, RuntimeError):
            try:
                self.data, self.slices = torch.load(self.processed_paths[0], weights_only=False)
            except TypeError:
                self.data, self.slices = torch.load(self.processed_paths[0])
        self.vocab = self._load_json(self.processed_paths[1])
        self.labels_map = self._load_json(self.processed_paths[2])

    @property
    def raw_file_names(self):
        # We don't need raw files since we are loading pre-processed data
        return []

    @property
    def processed_file_names(self):
        # Points to the files created by convert_netlists.py
        return ['data.pt', 'vocab.json', 'labels_map.json']

    def download(self):
        # This dataset assumes the data is already processed, so no download is needed.
        pass

    def process(self):
        # This is intentionally left blank. The data should be pre-processed
        # by running the convert_netlists.py script first.
        print("Processed data not found. Please run convert_netlists.py first.")

    def _load_json(self, path):
        with open(path, 'r') as f:
            return json.load(f)

# ==============================================================================
#  STEP 2: GNN MODEL DEFINITION (OPTIMIZED FOR SPEED)
# ==============================================================================

class GNNClassifier(torch.nn.Module):
    def __init__(self, num_node_features, hidden_channels, num_classes):
        super(GNNClassifier, self).__init__()
        torch.manual_seed(12345)
        # A simpler and faster 2-layer GCN model
        self.conv1 = GCNConv(num_node_features, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.lin = torch.nn.Linear(hidden_channels, num_classes)

    def forward(self, x, edge_index, batch):
        x = self.conv1(x, edge_index).relu()
        x = self.conv2(x, edge_index).relu()
        embedding = global_mean_pool(x, batch) # Aggregate node features
        # x = global_mean_pool(x, batch) # Aggregate node features
        x = F.dropout(embedding, p=0.5, training=self.training)
        # x = F.dropout(x, p=0.5, training=self.training)
        x = self.lin(x)
        return x, embedding # Return both the final value and initial embedding (for later dimensionality reduction)

# ==============================================================================
#  STEP 3: TRAINING AND EVALUATION LOOPS
# ==============================================================================

def train(model, loader, optimizer, criterion, loader_test):
    model.train()
    total_loss = 0
    graphs_processed = 0
    correct = 0
    for data in loader:
        # Skip graphs that have no edges, as they cause errors in GCN layers.
        if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
            continue
        optimizer.zero_grad()
        # Compute loss from model output
        output = model(data.x, data.edge_index.long(), data.batch)
        out = output[0]
        loss = criterion(out, data.y.long())
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * data.num_graphs
        graphs_processed += data.num_graphs

        # pred = out.argmax(dim=1)
        # correct += int((pred == data.y).sum())

    # for data in loader_test:
    #     # Skip graphs that have no edges for evaluation as well.
    #     if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
    #         continue

    #     out2 = model(data.x, data.edge_index.long(), data.batch)
    #     pred = out2.argmax(dim=1)
    #     correct += int((pred == data.y).sum())

    # acc = correct / graphs_processed
    # print(acc)
    return total_loss / graphs_processed if graphs_processed > 0 else 0

def test(model, loader):
    model.eval()
    correct = 0
    total_graphs_processed = 0
    for data in loader:
        # Skip graphs that have no edges for evaluation as well.
        if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
            continue

        output = model(data.x, data.edge_index.long(), data.batch)
        out = output[0]
        
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())

        total_graphs_processed += data.num_graphs

    if total_graphs_processed == 0:
        return 0.0 # Avoid division by zero if all graphs in the loader were empty

    return correct / total_graphs_processed

# Collect the GNN embeddings for all data points, using a pre-trained model (used in dimensionality reduction)
def collect_embeddings(model, train_loader, test_loader):
    train_embeds = []
    test_embeds = []
    y_preds = []
    y_truth = []
    y_test = []
    model.eval()
    correct = 0
    total_graphs_processed = 0

    # Collect embeddings for train dataset
    for data in train_loader:
        # Skip graphs that have no edges for evaluation as well.
        if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
            continue

        output = model(data.x, data.edge_index.long(), data.batch)
        out = output[0]

        train_embeds.append(output[1].cpu())
        y_truth.extend(data.y.cpu())

    # Collect embeddings for test dataset
    for data in test_loader:
        # Skip graphs that have no edges for evaluation as well.
        if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
            continue

        output = model(data.x, data.edge_index.long(), data.batch)
        out = output[0]
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())

        test_embeds.append(output[1].cpu())        
        y_preds.extend(pred.cpu())
        y_test.extend(data.y.cpu())

        total_graphs_processed += data.num_graphs

    train_embeds = torch.cat(train_embeds, dim=0).detach().numpy()
    test_embeds = torch.cat(test_embeds, dim=0).detach().numpy()
    y_preds = np.array(y_preds) # torch.cat(y_preds, dim=0).detach().numpy()
    y_test = np.array(y_test) # torch.cat(y_test, dim=0).detach().numpy()

    return correct / total_graphs_processed, test_embeds, y_preds, y_test, train_embeds, y_truth

# ==============================================================================
#  STEP 4: POST-LAYOUT EXPERIMENT
# ==============================================================================
# Copy of tool/train_model_updated.py for the post-layout experiment (run from the innovus folder).
# Trains one GNN on the Resynth graphs (tool/data) and tests it on the post-layout graphs (graph_data):
#   Case 1 (--exclude-selected-netlists): train on Resynth minus the netlists in the test set -> gnn_models/excluded_model.pt
#   Case 2 (default): train on all Resynth netlists                                          -> gnn_models/included_model.pt
# With --load-model, the saved model is loaded instead of trained.

from collections import defaultdict

# Netlist filename of each graph in the Resynth dataset.
# convert_netlist_updated.py grouped the files by design (sorted design names) and the netlist folder listed each
# design's files in sorted order when the dataset was built, so this rebuilds that order. The tool label of every
# graph is checked against its filename before any graph is excluded.
def resynth_graph_order(netlist_dir):
    files = [f for f in os.listdir(netlist_dir) if f.endswith('.v.gz')]
    designs = defaultdict(list)
    for f in files:
        designs[f.split('.')[0]].append(f)
    return [f for design in sorted(designs) for f in sorted(designs[design])]

# Labels of all graphs in an InMemoryDataset, in dataset order
def graph_labels(dataset):
    data = dataset._data if getattr(dataset, '_data', None) is not None else dataset.data
    return data.y.view(-1).tolist()

def check_labels(files, dataset, labels_map, description):
    if len(files) != len(dataset):
        raise ValueError(f"{description}: {len(files)} netlist files but {len(dataset)} graphs")
    expected = [labels_map[parse_filename(f)["tool"].lower()] for f in files]
    mismatches = [i for i, (e, y) in enumerate(zip(expected, graph_labels(dataset))) if e != y]
    if mismatches:
        raise ValueError(f"{description}: {len(mismatches)} graph labels don't match their filenames "
                         f"(first: graph {mismatches[0]}, {files[mismatches[0]]}); can't map graphs to netlists safely")

def netlist_key(fname):
    label = parse_filename(fname)
    return None if label is None else (label["design"], label["tool"], label["age"], label["speed"])

# Predict one graph at a time so every prediction can be matched to its netlist (None = graph had no edges)
def predict(model, dataset):
    model.eval()
    preds = []
    with torch.no_grad():
        for data in DataLoader(dataset, batch_size=1, shuffle=False):
            if data.edge_index.size(1) == 0:
                preds.append(None)
                continue
            out = model(data.x, data.edge_index.long(), data.batch)[0]
            preds.append(int(out.argmax(dim=1)[0]))
    return preds

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Train a GNN on Resynth netlists and test it on post-layout netlists.")
    parser.add_argument("--data_root", default="../tool/data", help="Root of the Resynth graph dataset (containing the 'processed' folder).")
    parser.add_argument("--test_root", default="graph_data", help="Root of the post-layout graph dataset made by convert_netlist_updated.py.")
    parser.add_argument("--netlist_dir", default="../blinded_netlists", help="Blinded Resynth netlists that the --data_root dataset was built from.")
    parser.add_argument("--exclude-selected-netlists", action="store_true",
                        help="Case 1: leave the Resynth netlists that are in the test set out of training. Off = Case 2 (train on all Resynth netlists).")
    parser.add_argument("--exclude-whole-designs", action="store_true",
                        help="Case 3: leave out every Resynth netlist of the test designs (all tools/ages/speeds). Saved as excluded_designs_model.pt.")
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs.")
    parser.add_argument("--model_dir", default="gnn_models", help="Folder where the trained models are saved.")
    parser.add_argument("--load-model", action="store_true", help="Load the saved model for this case instead of training it.")
    args = parser.parse_args()

    rnd_seed = 42
    random.seed(rnd_seed)
    np.random.seed(rnd_seed)

    # --- 1. Load both datasets and make sure they were built the same way ---
    for root in (args.data_root, args.test_root):
        if not os.path.exists(os.path.join(root, 'processed')):
            print(f"ERROR: Processed data not found in '{os.path.join(root, 'processed')}'")
            print("Run convert_netlist_updated.py first.")
            exit()

    dataset = NetlistDataset(root=args.data_root)
    test_dataset = NetlistDataset(root=args.test_root)
    if dataset.vocab != test_dataset.vocab or dataset.labels_map != test_dataset.labels_map:
        raise ValueError("The test dataset's vocab.json/labels_map.json differ from the training dataset's")

    resynth_files = resynth_graph_order(args.netlist_dir)
    check_labels(resynth_files, dataset, dataset.labels_map, "Resynth dataset")
    with open(os.path.join(args.test_root, 'processed', 'files.json')) as f:
        test_files = json.load(f)
    check_labels(test_files, test_dataset, test_dataset.labels_map, "Post-layout dataset")

    print(f"\nResynth graphs: {len(dataset)}   Post-layout graphs: {len(test_dataset)}")
    print(f"Features (vocabulary size): {dataset.num_features}   Labels map: {dataset.labels_map}")

    # --- 2. Pick the training graphs for this case ---
    resynth_keys = [netlist_key(f) for f in resynth_files]
    test_keys = {netlist_key(f) for f in test_files}
    test_designs = {key[0] for key in test_keys}
    missing = test_keys - set(resynth_keys)
    if missing:
        print(f"WARNING: {len(missing)} test netlists have no pre-layout counterpart in {args.netlist_dir}: {sorted(missing)}")

    if args.exclude_whole_designs:
        exclude = [key[0] in test_designs for key in resynth_keys]
        model_name = "excluded_designs_model"
        case = f"Case 3: train = Resynth minus every netlist of the {len(test_designs)} test designs"
    elif args.exclude_selected_netlists:
        exclude = [key in test_keys for key in resynth_keys]
        model_name = "excluded_model"
        case = "Case 1: train = Resynth minus the test netlists"
    else:
        exclude = [False] * len(resynth_keys)
        model_name = "included_model"
        case = "Case 2: train = all Resynth netlists"
    train_index = np.array([i for i, ex in enumerate(exclude) if not ex])
    model_path = os.path.join(args.model_dir, f"{model_name}.pt")

    print(f"\n{case}")
    print(f"Training graphs: {len(train_index)} of {len(dataset)} (excluded {sum(exclude)})")

    # --- 3. Train (or load) the model ---
    model = GNNClassifier(
        num_node_features=dataset.num_features,
        hidden_channels=64,
        num_classes=dataset.num_classes
    )

    if args.load_model:
        model.load_state_dict(torch.load(model_path))
        print(f"Loaded model from '{model_path}'")
    else:
        train_loader = DataLoader(dataset[train_index], batch_size=32, shuffle=True)
        optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
        criterion = torch.nn.CrossEntropyLoss()

        print("\nStarting training...")
        for epoch in range(1, args.epochs + 1):
            loss = train(model, train_loader, optimizer, criterion, None)
            print(f"Epoch {epoch:03d}: Avg. Training Loss: {loss:.4f}")
        print("\nTraining complete.")

        os.makedirs(args.model_dir, exist_ok=True)
        torch.save(model.state_dict(), model_path)
        with open(os.path.join(args.model_dir, f"{model_name}_train_files.json"), 'w') as f:
            json.dump({"case": case, "epochs": args.epochs, "train_files": [resynth_files[i] for i in train_index]}, f, indent=4)
        print(f"Model saved to '{model_path}'")

    # --- 4. Evaluate on the post-layout netlists and on their pre-layout versions ---
    id_to_tool = {v: k for k, v in dataset.labels_map.items()}
    y_true = [labels for labels in graph_labels(test_dataset)]
    post_preds = predict(model, test_dataset)

    # Pre-layout versions of the same netlists (in Case 2 these are part of the training data)
    key_to_index = {key: i for i, key in enumerate(resynth_keys)}
    pre_index = [key_to_index.get(netlist_key(f)) for f in test_files]
    found = [i for i in pre_index if i is not None]
    pre_found = iter(predict(model, dataset[np.array(found)])) if found else iter([])
    pre_preds = [next(pre_found) if i is not None else None for i in pre_index]

    print(f"\n{'netlist':50s} {'true':6s} {'post-layout':12s} {'pre-layout':10s}")
    for f, t, p, pp in zip(test_files, y_true, post_preds, pre_preds):
        print(f"{f:50s} {id_to_tool[t]:6s} {id_to_tool.get(p, 'skipped'):12s} {id_to_tool.get(pp, '-'):10s}")

    scored = [(t, p) for t, p in zip(y_true, post_preds) if p is not None]
    if len(scored) < len(y_true):
        print(f"\nWARNING: {len(y_true) - len(scored)} post-layout graphs had no edges and were skipped")
    if scored:
        st, sp = zip(*scored)
        print(f"\nPost-layout accuracy: {accuracy_score(st, sp):.4f}")
        print(f"Post-layout macro F1: {f1_score(st, sp, average='macro', zero_division=0):.4f}")
        print("Confusion matrix (rows = true, columns = predicted; tool A, B, C):")
        print(confusion_matrix(st, sp, labels=[0, 1, 2]))
    pre_scored = [(t, p) for t, p in zip(y_true, pre_preds) if p is not None]
    if pre_scored:
        pt, pp = zip(*pre_scored)
        print(f"\nPre-layout accuracy on the same netlists: {accuracy_score(pt, pp):.4f}")

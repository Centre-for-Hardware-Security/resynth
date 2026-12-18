import os
import json
import torch
import torch.nn.functional as F
from torch_geometric.data import InMemoryDataset
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv, global_mean_pool
import argparse
import random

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
        self.data, self.slices = torch.load(self.processed_paths[0], weights_only=False)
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
        x = global_mean_pool(x, batch) # Aggregate node features
        x = F.dropout(x, p=0.5, training=self.training)
        x = self.lin(x)
        return x

# ==============================================================================
#  STEP 3: TRAINING AND EVALUATION LOOPS
# ==============================================================================

def train(model, loader, optimizer, criterion):
    model.train()
    total_loss = 0
    graphs_processed = 0
    for data in loader:
        # Skip graphs that have no edges, as they cause errors in GCN layers.
        if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
            continue
        optimizer.zero_grad()
        out = model(data.x, data.edge_index, data.batch)
        loss = criterion(out, data.y)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * data.num_graphs
        graphs_processed += data.num_graphs

    return total_loss / graphs_processed if graphs_processed > 0 else 0

def test(model, loader):
    model.eval()
    correct = 0
    total_graphs_processed = 0
    for data in loader:
        # Skip graphs that have no edges for evaluation as well.
        if hasattr(data, 'edge_index') and data.edge_index.size(1) == 0:
            continue

        out = model(data.x, data.edge_index, data.batch)
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())
        total_graphs_processed += data.num_graphs

    if total_graphs_processed == 0:
        return 0.0 # Avoid division by zero if all graphs in the loader were empty

    return correct / total_graphs_processed

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Train a GNN for netlist classification.")
    parser.add_argument("--data_root", default="./data", help="Root directory for the dataset (containing the 'processed' folder).")
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs.")
    args = parser.parse_args()

    # --- 1. Load the pre-processed dataset ---
    if not os.path.exists(os.path.join(args.data_root, 'processed')):
        print(f"ERROR: Processed data not found in '{os.path.join(args.data_root, 'processed')}'")
        print("Please run the convert_netlists.py script first.")
        exit()

    dataset = NetlistDataset(root=args.data_root)

    print("\nDataset loaded successfully.")
    print(f"  - Number of graphs: {len(dataset)}")
    print(f"  - Number of features (vocabulary size): {dataset.num_features}")
    print(f"  - Number of classes (synthesis tools): {dataset.num_classes}")
    print(f"  - Labels map: {dataset.labels_map}")

    # --- 2. Create data loaders with an 80/20 split ---
    dataset = dataset.shuffle()
    train_size = int(0.8 * len(dataset))
    train_dataset = dataset[:train_size]
    test_dataset = dataset[train_size:]

    print(f"\nSplitting data: {len(train_dataset)} training graphs, {len(test_dataset)} testing graphs.")

    train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
    test_loader = DataLoader(test_dataset, batch_size=32)

    # --- 3. Initialize and Train Model ---
    model = GNNClassifier(
        num_node_features=dataset.num_features,
        hidden_channels=64, # A good default size
        num_classes=dataset.num_classes
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
    criterion = torch.nn.CrossEntropyLoss()

    print("\nStarting training...")
    for epoch in range(1, args.epochs + 1):
        loss = train(model, train_loader, optimizer, criterion)
        print(f"Epoch {epoch:03d}: Avg. Training Loss: {loss:.4f}")

    print("\nTraining complete.")

    # --- 4. Save the Final Model ---
    save_dir = './saved_model'
    os.makedirs(save_dir, exist_ok=True)
    torch.save(model.state_dict(), os.path.join(save_dir, 'final_model.pt'))
    print(f"Final model saved to '{save_dir}/final_model.pt'")

    # --- 5. Final Evaluation on Test Set ---
    test_acc = test(model, test_loader)
    print(f"\nFinal Test Accuracy: {test_acc:.4f}")


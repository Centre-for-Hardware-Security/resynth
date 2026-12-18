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
        self.data, self.slices = torch.load(self.processed_paths[0]) #, weights_only=False)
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

# conda create -n pyg38 python=3.8 -y

# source miniconda3/etc/profile.d/conda.sh 
# conda activate pyg38
# conda deactivate
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Train a GNN for netlist classification.")
    parser.add_argument("--data_root", default="./data", help="Root directory for the dataset (containing the 'processed' folder).")
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs.")
    parser.add_argument("--load-dir", default = "-1", help = "Load and plot model data from this directory")
    parser.add_argument("--plot-tsne", action = "store_true", help = "Plot model data")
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
    # Create ids for ensuring that data for the same designs are grouped together during the train-test split
    NETLIST_DIR = "../blinded_netlists"
    netlist_files = [f for f in os.listdir(NETLIST_DIR) if f.endswith(".v.gz")]
    design_ids = []
    designs_so_far = {}
    id_to_netlist = {}
    design_counter = 0
    old_design_name = ""
    new_design_name = ""
    rnd_seed = 42 # 10 or 42
    
    # Loop over netlists and update the id when a new design name appears, while ensuring that netlists of the same design get the same number ID
    for fname in netlist_files:
        path = os.path.join(NETLIST_DIR, fname)

        label = parse_filename(fname)
        design_name = label["design"]
        tool = label["tool"]

        if design_name not in designs_so_far:
            id_to_netlist[design_counter] = design_name
            design_counter = design_counter + 1
            designs_so_far[design_name] = design_counter
        
        design_ids.append(designs_so_far[design_name])
        
    # Train test split that ensures netlists from the same designs are all grouped in the train set or the test set 
    design_ids = np.array(design_ids)
    netlist_files = np.array(netlist_files)

    # gss = GroupShuffleSplit(n_splits= 5, random_state=rnd_seed, test_size=None, train_size=0.8)
    gkf = GroupKFold(n_splits=5)

    fold_accs = []
    fold_conf_mats = []
    class_names = ["Tool A", "Tool B", "Tool C"]
    label_ids = [0, 1, 2]
    all_y_true = []
    all_y_pred = []
    fold_f1s = []
    fold_f1_ws = []

    # Taken from the documentation (the for loop is redundant because we only specified one split)
    # gss.split
    selected_k = 1
    for i, (train_index, test_index) in enumerate(gkf.split(np.array(range(len(dataset))), np.array(range(len(dataset))), design_ids)):
        train_index = np.array(train_index)
        test_index = np.array(test_index)

        train_dataset = dataset[train_index]
        test_dataset = dataset[test_index]
        results_ids = design_ids[test_index]
        netlists_filtered = netlist_files[test_index]

        print(f"\nSplitting data: {len(train_dataset)} training graphs, {len(test_dataset)} testing graphs.")

                
        train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
        test_loader = DataLoader(test_dataset, batch_size=32)

        # --- 3. Initialize and Train Model ---
        model = GNNClassifier(
            num_node_features=dataset.num_features,
            hidden_channels=64, 
            num_classes=dataset.num_classes
        )

        # Either train a new model
        if (args.load_dir == "-1"):        
            optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
            criterion = torch.nn.CrossEntropyLoss()

            print("\nStarting training...")
            for epoch in range(1, args.epochs + 1):
                loss = train(model, train_loader, optimizer, criterion, test_loader)
                print(f"Epoch {epoch:03d}: Avg. Training Loss: {loss:.4f}")

            print("\nTraining complete.")

            # --- 4. Save the Final Model ---
            save_dir = './saved_model_kfoldg'
            os.makedirs(save_dir, exist_ok=True)
            save_filename = f"model_{i}.pt"
            torch.save(model.state_dict(), os.path.join(save_dir, save_filename))
            # torch.save(model.state_dict(), os.path.join(save_dir, 'final_model.pt'))
            print(f"Final model saved to '{save_dir}/final_model.pt'")
        # Or load the model from file
        else:
            model.load_state_dict(torch.load(f"{args.load_dir}/model_{i}.pt"))
            # model.load_state_dict(torch.load(f"{args.load_dir}/final_model.pt"))

        # --- 5. Final Evaluation on Test Set ---
        test_out = collect_embeddings(model, train_loader, test_loader)
        test_acc = test_out[0]
        test_embeds = test_out[1]  
        y_preds = test_out[2]
        y_true = test_out[3]  
        train_embeds = test_out[4]  
        y_train = test_out[5]

        if (i == selected_k):
            test_embeds_tsne = test_embeds.copy()
            train_embeds_tsne = train_embeds.copy()
            y_true_tsne = y_true.copy()
            y_train_tsne = np.array(y_train)
            y_preds_tsne = y_preds.copy()

        print(f"\nFold {i} Test Accuracy: {test_acc:.4f}")
        
        fold_f1 = f1_score(y_true, y_preds, average="macro", zero_division=0)
        fold_f1s.append(fold_f1)
        fold_f1_w = f1_score(y_true, y_preds, average="weighted", zero_division=0)
        fold_f1_ws.append(fold_f1_w)

        print(f"Fold {i} Macro F1 Score: {fold_f1:.4f}")

        # Store fold accuracy
        fold_accs.append(test_acc)
        all_y_true.extend(y_true)
        all_y_pred.extend(y_preds)
        print(len(y_preds))
        print(len(all_y_true))
        print(len(all_y_pred))

        # Confusion matrix for this fold
        cm = confusion_matrix(y_true, y_preds, labels=label_ids)
        fold_conf_mats.append(cm)

        print(f"\nConfusion Matrix for Fold {i}:")
        print(cm)

    # ===============================
    # Cross-fold statistics
    # ===============================

    fold_accs = np.array(fold_accs)

    print("\n" + "="*50)
    print("Cross-Fold Accuracy Statistics")
    print("="*50)
    print(f"Fold accuracies: {fold_accs}")
    print(f"Mean accuracy: {np.mean(fold_accs):.4f}")
    print(f"Variance: {np.var(fold_accs):.6f}")
    print(f"Standard deviation: {np.std(fold_accs):.6f}")

    fold_f1s = np.array(fold_f1s)

    print("\n" + "="*50)
    print("Cross-Fold F1 Statistics")
    print("="*50)
    print(f"Fold F1 scores: {fold_f1s}")
    print(f"Average Macro F1: {np.mean(fold_f1s):.4f}")
    print(f"F1 Variance: {np.var(fold_f1s):.6f}")
    print(f"F1 Std Dev: {np.std(fold_f1s):.6f}")

    fold_f1_ws = np.array(fold_f1_ws)

    print("\n" + "="*50)
    print("Cross-Fold F1 Statistics")
    print("="*50)
    print(f"Fold F1 scores: {fold_f1_ws}")
    print(f"Average Weighted F1: {np.mean(fold_f1_ws):.4f}")
    print(f"F1 Variance: {np.var(fold_f1_ws):.6f}")
    print(f"F1 Std Dev: {np.std(fold_f1_ws):.6f}")

    labelsize = 16 # 18
    cellsize = 32 # 32
    titlesize = 18 # 20

    # Average confusion matrix across folds
    # avg_cm = np.mean(np.array(fold_conf_mats), axis=0)
    avg_cm = np.sum(np.array(fold_conf_mats), axis=0)

    print("\nAverage Confusion Matrix Across Folds:")
    print(avg_cm)

    # Save average confusion matrix to PDF
    disp = ConfusionMatrixDisplay(
        confusion_matrix=avg_cm,
        display_labels=class_names
    )

    fig, ax = plt.subplots(figsize=(6, 6))
    disp.plot(ax=ax, cmap="Blues", values_format="d")

    # Axis label font sizes
    ax.set_xlabel("Predicted label", fontsize=labelsize)
    ax.set_ylabel("True label", fontsize=labelsize)

    # Tick label font sizes
    ax.tick_params(axis='both', labelsize=labelsize)

    # Numbers inside squares
    for text in disp.text_.ravel():
        text.set_fontsize(cellsize)

    plt.title("Confusion Matrix Across Folds", fontsize=titlesize)
    plt.tight_layout()
    plt.savefig("gnn_confusion_matrix.pdf", format="pdf", bbox_inches="tight")
    plt.close()

    all_y_true = np.array(all_y_true)
    all_y_pred = np.array(all_y_pred)

    class_names = ["Tool A", "Tool B", "Tool C"]
    label_ids = [0, 1, 2]

    for label_id, tool_name in zip(label_ids, class_names):
        y_true_binary = (all_y_true == label_id).astype(int)
        y_pred_binary = (all_y_pred == label_id).astype(int)

        cm = confusion_matrix(y_true_binary, y_pred_binary, labels=[0, 1])

        disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=[f"Not {tool_name}", tool_name])

        fig, ax = plt.subplots(figsize=(6, 6))
        disp.plot(ax=ax, values_format="d", cmap="Blues")

        # Axis label font sizes
        ax.set_xlabel("Predicted label", fontsize=labelsize)
        ax.set_ylabel("True label", fontsize=labelsize)

        # Tick label font sizes
        ax.tick_params(axis='both', labelsize=labelsize)

        # Numbers inside squares
        for text in disp.text_.ravel():
            text.set_fontsize(cellsize)

        # plt.title(f"One-vs-Rest Confusion Matrix: {tool_name}", fontsize=titlesize)
        plt.title(f"{tool_name}", fontsize=titlesize)
        plt.tight_layout()

        filename = f"confusion_matrix_{tool_name.replace(' ', '_')}.pdf"
        plt.savefig(filename, format="pdf", bbox_inches="tight")
        plt.close()

    if (args.plot_tsne):
    # # If we're loading the model, plot PCA and t-SNE of the embeddings  
    # if (args.load_dir != "-1"):
        from sklearn.decomposition import PCA
        from sklearn.manifold import TSNE
        import matplotlib.pyplot as plt
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        from sklearn.cluster import KMeans

        # Plot settings
        label_fontsize = 26 # 36
        tick_fontsize = 26
        colors = ["red", "green", "blue"]
        plt.rcParams['font.family'] = 'DeJavu Serif'
        plt.rcParams['font.serif'] = ['Times New Roman']
        font_setting = 'normal'

        # Linear Discriminant Analysis (LDA) reduction
        lda = LinearDiscriminantAnalysis()
        X_train_lda = lda.fit_transform(train_embeds, y_train)
        X_test_lda = lda.transform(test_embeds)
        lda_pred_init = lda.predict(test_embeds)
        lda_preds, lda_points = organize_by_labels(lda_pred_init, y_true, X_test_lda, [0,1,2], False)

        # # Plot PCA reduction
        # pca = PCA(n_components=2)
        # embs_pca = pca.fit_transform(test_embeds)
        # pca_pred_points, pca_truth_points = organize_by_labels(y_preds, y_true, embs_pca, [0,1,2], False)        

        print(f"LDA Accuracy: {accuracy_score(y_true, lda_pred_init)}")
        plt.figure(figsize=(10, 8))
        for i, class_graph in enumerate(lda_points):
            plt.scatter(class_graph[:,0], class_graph[:,1], s = 300, facecolors ='none', edgecolors = colors[i], linewidths = 2)
        for i, class_graph in enumerate(lda_preds): 
                plt.scatter(class_graph[:,0], class_graph[:,1], s = 160, marker = "x", c = colors[i], linewidths = 2)
        plt.xlabel("LDA Component 1", fontsize = label_fontsize, fontweight=font_setting)
        plt.ylabel("LDA Component 2", fontsize = label_fontsize, fontweight=font_setting)
        plt.xticks(fontsize = tick_fontsize, fontweight=font_setting)
        plt.yticks(fontsize = tick_fontsize, fontweight=font_setting)
        legend_labels = ["Tool A", "Tool B", "Tool C"]
        plt.legend(legend_labels, prop={'weight': font_setting, 'size': tick_fontsize}, loc='lower right') #, bbox_to_anchor=(1.02, 1), borderaxespad=0)
        plt.tight_layout()

        # t-SNE reduction
        tsne = TSNE(
            n_components=2,
            perplexity=30,
            n_iter=1000,
            init='pca',
            random_state=rnd_seed
        )
        test_tsne = tsne.fit_transform(test_embeds_tsne)
        train_tsne = tsne.fit_transform(train_embeds_tsne)   

        # Clustering
        kmeans = KMeans(n_clusters=3).fit(train_tsne)
        km_preds = kmeans.predict(test_tsne)

        tsne_pred_points, tsne_truth_points = organize_by_labels(km_preds, y_true_tsne, np.array(test_tsne), [0,1,2], False)

        print(accuracy_score(y_true_tsne, km_preds))
        # tsne_pred_points, tsne_truth_points = organize_by_labels(km_preds, y_true, np.array(test_tsne), [0,1,2], False)

        # print(accuracy_score(y_true, km_preds))

        # Plot t-SNE reduction
        from matplotlib.ticker import MultipleLocator
        plt.figure(figsize=(5,5))
        # plt.figure(figsize=(8, 10))
        for i, class_graph in enumerate(tsne_truth_points):
            plt.scatter(class_graph[:,0], class_graph[:,1], s = 150, facecolors ='none', edgecolors = colors[i], linewidths = 2)
        for i, class_graph in enumerate(tsne_pred_points): 
                plt.scatter(class_graph[:,0], class_graph[:,1], s = 160, marker = "x", c = colors[i], linewidths = 2)
        plt.xlabel("t-SNE Component 1", fontsize = label_fontsize, fontweight=font_setting)
        plt.ylabel("t-SNE Component 2", fontsize = label_fontsize, fontweight=font_setting)
        plt.xticks(fontsize = tick_fontsize, fontweight=font_setting)
        plt.yticks(fontsize = tick_fontsize, fontweight=font_setting)
        legend_labels = ["Tool A", "Tool B", "Tool C"]
        # plt.legend(legend_labels, prop={'weight': font_setting, 'size': tick_fontsize}, loc='lower right') #, bbox_to_anchor=(1.02, 1), borderaxespad=0)
        plt.tight_layout()
        plt.savefig("GNN_tSNE_preds.pdf", format="pdf", bbox_inches='tight')      

        plt.figure(figsize=(5,5))
        # plt.figure(figsize=(8, 10))
        # for i, class_graph in enumerate(tsne_pred_points):
        #     plt.scatter(class_graph[:,0], class_graph[:,1], s = 300, facecolors ='none', edgecolors = colors[i], linewidths = 2)
        for i, class_graph in enumerate(tsne_truth_points):
            plt.scatter(class_graph[:,0], class_graph[:,1], s = 150, facecolors ='none', edgecolors = colors[i], linewidths = 2) # s = 300
        plt.gca().xaxis.set_major_locator(MultipleLocator(10))
        plt.xlabel("t-SNE Component 1", fontsize = label_fontsize, fontweight=font_setting)
        plt.ylabel("t-SNE Component 2", fontsize = label_fontsize, fontweight=font_setting)
        plt.xticks(fontsize = tick_fontsize, fontweight=font_setting)
        plt.yticks(fontsize = tick_fontsize, fontweight=font_setting)
        legend_labels = ["Tool A", "Tool B", "Tool C"]
        # plt.legend(legend_labels, prop={'weight': font_setting, 'size': tick_fontsize}, loc='lower right') #, bbox_to_anchor=(1.02, 1), borderaxespad=0)
        plt.tight_layout()
        plt.savefig("GNN_tSNE_nopreds.pdf", format="pdf", bbox_inches='tight')      
        plt.show()


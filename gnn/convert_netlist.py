import os
import json
import torch
from torch_geometric.data import InMemoryDataset, Data
from collections import OrderedDict, defaultdict
import argparse
import tempfile
import re
import shutil
import subprocess
import sys
from multiprocessing import Pool, cpu_count

# ==============================================================================
#  STEP 1: HELPER FUNCTIONS (NEW REGEX-BASED APPROACH)
# ==============================================================================

def parse_verilog_with_regex(filepath):
    """
    Parses a Verilog file using regular expressions to find gate instances.
    This is a faster and more robust alternative to a full AST parser for netlists.
    """
    basename = os.path.basename(filepath)
    gate_nodes = OrderedDict()
    net_nodes = OrderedDict()
    edges = []

    # Regex to capture: 1. Gate Type, 2. Gate Name, 3. Port Connections
    instance_regex = re.compile(r'^\s*([a-zA-Z0-9_]+)\s+([a-zA-Z0-9_\[\]]+)\s*\((.*?)\);', re.MULTILINE | re.DOTALL)
    # Regex to capture individual port connections from the connection string
    port_regex = re.compile(r'\.(\w+)\((.*?)\)')

    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read().replace('\x00', '') # Read and clean null bytes

        for match in instance_regex.finditer(content):
            gate_type, gate_name, port_connections = match.groups()

            # Skip module definitions like 'module avr_core(...);'
            if gate_type == 'module':
                continue

            if gate_name not in gate_nodes:
                gate_nodes[gate_name] = {'type': gate_type}

            for port_match in port_regex.finditer(port_connections):
                port_name, net_name = port_match.groups()
                net_name = net_name.strip()

                if net_name not in net_nodes:
                    net_nodes[net_name] = {'type': 'net'}
                edges.append((gate_name, net_name))

        if not gate_nodes:
            print(f"  - Warning: No gate instances found in {basename}. Skipping file.")
            return None

        return {
            "filepath": filepath,
            "graph_data": {
                "gate_nodes": gate_nodes,
                "net_nodes": net_nodes,
                "edges": edges
            }
        }
    except Exception as e:
        print(f"  - Failed to process {basename} (error): {e}")
        return None

def get_tool_from_filename(filename):
    """Extracts the tool name from a filename."""
    match = re.search(r'\.(tool[A-Za-z0-9]+)\.', filename, re.IGNORECASE)
    if match:
        return match.group(1).lower()
    return None

def get_design_from_filename(filename):
    """Extracts the base design name from a filename."""
    return filename.split('.')[0]

# ==============================================================================
#  STEP 2: MAIN DATA PREPARATION LOGIC
# ==============================================================================

def prepare_dataset(netlist_dir, output_dir, num_designs):
    all_files = [os.path.join(netlist_dir, f) for f in os.listdir(netlist_dir) if f.endswith('.v')]

    designs = defaultdict(list)
    for f_path in all_files:
        design_name = get_design_from_filename(os.path.basename(f_path))
        if design_name:
            designs[design_name].append(f_path)

    all_design_names = sorted(designs.keys())

    print(f"Found {len(all_design_names)} unique designs in the netlist directory.")

    if num_designs > 0:
        if num_designs > len(all_design_names):
            print(f"  - Warning: Requested {num_designs} designs, but only {len(all_design_names)} are available. Using all.")
            num_designs = len(all_design_names)
        selected_design_names = all_design_names[:num_designs]
        print(f"  - Deterministically selecting the first {num_designs} designs.")
    else:
        selected_design_names = all_design_names
        print(f"  - Selecting all {len(all_design_names)} available designs.")

    selected_files = []
    for name in selected_design_names:
        selected_files.extend(designs[name])

    if not selected_files:
        print("Error: No netlist files were selected for processing.")
        return

    num_cores = cpu_count()
    print(f"\nParsing {len(selected_files)} files using {num_cores} CPU cores...")

    with Pool(processes=num_cores) as pool:
        results = pool.map(parse_verilog_with_regex, selected_files)

    successful_results = [res for res in results if res is not None]

    all_gate_types = set()
    for res in successful_results:
        for gate in res["graph_data"]["gate_nodes"].values():
            all_gate_types.add(gate['type'])

    vocab_map = {gate_type: i + 1 for i, gate_type in enumerate(sorted(list(all_gate_types)))}
    vocab_map['net'] = 0
    print(f"\nVocabulary built with {len(vocab_map)} unique types from {len(successful_results)} successfully parsed files.")

    if not successful_results:
        print("\nERROR: No files were successfully parsed. Cannot create a dataset.")
        return

    print("Creating final graph data objects with features...")
    data_list = []
    labels_map = {'toola': 0, 'toolb': 1}

    for item in successful_results:
        raw_graph = item["graph_data"]
        label_name = get_tool_from_filename(os.path.basename(item["filepath"]))

        gate_nodes, net_nodes, edges = raw_graph["gate_nodes"], raw_graph["net_nodes"], raw_graph["edges"]
        all_nodes = list(gate_nodes.keys()) + list(net_nodes.keys())
        node_to_id = {name: i for i, name in enumerate(all_nodes)}

        x = torch.zeros((len(all_nodes), len(vocab_map)), dtype=torch.float)
        for i, node_name in enumerate(all_nodes):
            node_type = gate_nodes.get(node_name, net_nodes.get(node_name))['type']
            if node_type in vocab_map:
                x[i, vocab_map[node_type]] = 1.0

        edge_index_list = []
        for src_name, dst_name in edges:
            src_id, dst_id = node_to_id.get(src_name), node_to_id.get(dst_name)
            if src_id is not None and dst_id is not None:
                edge_index_list.extend([[src_id, dst_id], [dst_id, src_id]])

        data = Data(x=x, edge_index=torch.tensor(edge_index_list, dtype=torch.long).t().contiguous())
        data.y = torch.tensor([labels_map[label_name]], dtype=torch.long)
        data_list.append(data)

    processed_path = os.path.join(output_dir, 'processed')
    os.makedirs(processed_path, exist_ok=True)

    data, slices = InMemoryDataset.collate(data_list)
    torch.save((data, slices), os.path.join(processed_path, 'data.pt'))

    with open(os.path.join(processed_path, 'vocab.json'), 'w') as f:
        json.dump(vocab_map, f, indent=4)

    with open(os.path.join(processed_path, 'labels_map.json'), 'w') as f:
        json.dump(labels_map, f, indent=4)

    print("\n" + "="*50)
    print("           DATA PREPARATION SUMMARY")
    print("="*50)
    print(f"Total files selected for processing: {len(selected_files)}")
    print(f"Successfully converted to graphs: {len(data_list)}")
    print(f"Failed to parse: {len(selected_files) - len(data_list)}")
    print(f"Processed data saved in: {processed_path}")
    print("="*50)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert a directory of unzipped Verilog netlists to graph data for GNNs.")
    parser.add_argument("--netlist_dir", default="./netlists",
                        help="Path to the directory containing .v files.")
    parser.add_argument("--output_dir", default="./data",
                        help="Directory where the 'processed' folder will be created.")
    parser.add_argument("--num_designs", type=int, default=0,
                        help="Number of unique designs to process. Set to 0 to process all.")

    args = parser.parse_args()

    prepare_dataset(args.netlist_dir, args.output_dir, args.num_designs)


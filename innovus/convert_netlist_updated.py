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
import gzip
import time

# Predefined list of ASAP7 gate types
DEFAULT_ASAP7_GATE_TYPES = [
    'A2O1A1Ixp33_ASAP7_75t_L', 'A2O1A1O1Ixp25_ASAP7_75t_L', 'AND2x2_ASAP7_75t_L', 'AND2x4_ASAP7_75t_L',
    'AND2x6_ASAP7_75t_L', 'AND3x1_ASAP7_75t_L', 'AND3x2_ASAP7_75t_L', 'AND3x4_ASAP7_75t_L',
    'AND4x1_ASAP7_75t_L', 'AND4x2_ASAP7_75t_L', 'AND5x1_ASAP7_75t_L', 'AND5x2_ASAP7_75t_L',
    'AO211x2_ASAP7_75t_L', 'AO21x1_ASAP7_75t_L', 'AO21x2_ASAP7_75t_L', 'AO221x1_ASAP7_75t_L',
    'AO221x2_ASAP7_75t_L', 'AO222x2_ASAP7_75t_L', 'AO22x1_ASAP7_75t_L', 'AO22x2_ASAP7_75t_L',
    'AO31x2_ASAP7_75t_L', 'AO322x2_ASAP7_75t_L', 'AO32x1_ASAP7_75t_L', 'AO32x2_ASAP7_75t_L',
    'AO331x1_ASAP7_75t_L', 'AO332x1_ASAP7_75t_L', 'AO332x2_ASAP7_75t_L', 'AO333x1_ASAP7_75t_L',
    'AO33x2_ASAP7_75t_L', 'AOI211x1_ASAP7_75t_L', 'AOI211xp5_ASAP7_75t_L', 'AOI21x1_ASAP7_75t_L',
    'AOI21xp33_ASAP7_75t_L', 'AOI21xp5_ASAP7_75t_L', 'AOI221x1_ASAP7_75t_L', 'AOI221xp5_ASAP7_75t_L',
    'AOI222xp33_ASAP7_75t_L', 'AOI22x1_ASAP7_75t_L', 'AOI22xp33_ASAP7_75t_L', 'AOI22xp5_ASAP7_75t_L',
    'AOI311xp33_ASAP7_75t_L', 'AOI31xp33_ASAP7_75t_L', 'AOI31xp67_ASAP7_75t_L', 'AOI321xp33_ASAP7_75t_L',
    'AOI322xp5_ASAP7_75t_L', 'AOI32xp33_ASAP7_75t_L', 'AOI331xp33_ASAP7_75t_L', 'AOI332xp33_ASAP7_75t_L',
    'AOI333xp33_ASAP7_75t_L', 'AOI33xp33_ASAP7_75t_L', 'BUFx10_ASAP7_75t_L', 'BUFx12_ASAP7_75t_L',
    'BUFx12f_ASAP7_75t_L', 'BUFx16f_ASAP7_75t_L', 'BUFx24_ASAP7_75t_L', 'BUFx2_ASAP7_75t_L',
    'BUFx3_ASAP7_75t_L', 'BUFx4_ASAP7_75t_L', 'BUFx4f_ASAP7_75t_L', 'BUFx5_ASAP7_75t_L',
    'BUFx6f_ASAP7_75t_L', 'BUFx8_ASAP7_75t_L', 'CKINVDCx14_ASAP7_75t_L', 'CKINVDCx16_ASAP7_75t_L',
    'CKINVDCx20_ASAP7_75t_L', 'CKINVDCx5p33_ASAP7_75t_L', 'CKINVDCx8_ASAP7_75t_L', 'CKINVDCx9p33_ASAP7_75t_L',
    'DFFASRHQNx1_ASAP7_75t_L', 'DFFHQNx1_ASAP7_75t_L', 'DFFHQNx2_ASAP7_75t_L', 'DFFHQNx3_ASAP7_75t_L',
    'DFFHQx4_ASAP7_75t_L', 'DHLx1_ASAP7_75t_L', 'DLLx1_ASAP7_75t_L', 'FAx1_ASAP7_75t_L',
    'HAxp5_ASAP7_75t_L', 'HB1xp67_ASAP7_75t_L', 'HB2xp67_ASAP7_75t_L', 'INVx11_ASAP7_75t_L',
    'INVx13_ASAP7_75t_L', 'INVx1_ASAP7_75t_L', 'INVx2_ASAP7_75t_L', 'INVx3_ASAP7_75t_L',
    'INVx4_ASAP7_75t_L', 'INVx5_ASAP7_75t_L', 'INVx6_ASAP7_75t_L', 'INVx8_ASAP7_75t_L',
    'INVxp33_ASAP7_75t_L', 'INVxp67_ASAP7_75t_L', 'MAJIxp5_ASAP7_75t_L', 'MAJx2_ASAP7_75t_L',
    'MAJx3_ASAP7_75t_L', 'NAND2x1_ASAP7_75t_L', 'NAND2x1p5_ASAP7_75t_L', 'NAND2x2_ASAP7_75t_L',
    'NAND2xp33_ASAP7_75t_L', 'NAND2xp5_ASAP7_75t_L', 'NAND2xp67_ASAP7_75t_L', 'NAND3x1_ASAP7_75t_L',
    'NAND3x2_ASAP7_75t_L', 'NAND3xp33_ASAP7_75t_L', 'NAND4xp25_ASAP7_75t_L', 'NAND4xp75_ASAP7_75t_L',
    'NAND5xp2_ASAP7_75t_L', 'NOR2x1_ASAP7_75t_L', 'NOR2x1p5_ASAP7_75t_L', 'NOR2x2_ASAP7_75t_L',
    'NOR2xp33_ASAP7_75t_L', 'NOR2xp67_ASAP7_75t_L', 'NOR3x1_ASAP7_75t_L', 'NOR3x2_ASAP7_75t_L',
    'NOR3xp33_ASAP7_75t_L', 'NOR4xp25_ASAP7_75t_L', 'NOR4xp75_ASAP7_75t_L', 'NOR5xp2_ASAP7_75t_L',
    'O2A1O1Ixp33_ASAP7_75t_L', 'O2A1O1Ixp5_ASAP7_75t_L', 'OA211x2_ASAP7_75t_L', 'OA21x2_ASAP7_75t_L',
    'OA221x2_ASAP7_75t_L', 'OA222x2_ASAP7_75t_L', 'OA22x2_ASAP7_75t_L', 'OA31x2_ASAP7_75t_L',
    'OA331x1_ASAP7_75t_L', 'OA331x2_ASAP7_75t_L', 'OA332x1_ASAP7_75t_L', 'OA333x1_ASAP7_75t_L',
    'OA33x2_ASAP7_75t_L', 'OAI211xp5_ASAP7_75t_L', 'OAI21x1_ASAP7_75t_L', 'OAI21xp33_ASAP7_75t_L',
    'OAI21xp5_ASAP7_75t_L', 'OAI221xp5_ASAP7_75t_L', 'OAI222xp33_ASAP7_75t_L', 'OAI22x1_ASAP7_75t_L',
    'OAI22xp33_ASAP7_75t_L', 'OAI22xp5_ASAP7_75t_L', 'OAI311xp33_ASAP7_75t_L', 'OAI31xp33_ASAP7_75t_L',
    'OAI31xp67_ASAP7_75t_L', 'OAI321xp33_ASAP7_75t_L', 'OAI322xp33_ASAP7_75t_L', 'OAI32xp33_ASAP7_75t_L',
    'OAI331xp33_ASAP7_75t_L', 'OAI332xp33_ASAP7_75t_L', 'OAI333xp33_ASAP7_75t_L', 'OAI33xp33_ASAP7_75t_L',
    'OR2x2_ASAP7_75t_L', 'OR2x4_ASAP7_75t_L', 'OR2x6_ASAP7_75t_L', 'OR3x1_ASAP7_75t_L',
    'OR3x2_ASAP7_75t_L', 'OR3x4_ASAP7_75t_L', 'OR4x1_ASAP7_75t_L', 'OR4x2_ASAP7_75t_L',
    'OR5x1_ASAP7_75t_L', 'OR5x2_ASAP7_75t_L', 'SDFHx1_ASAP7_75t_L', 'SDFHx2_ASAP7_75t_L',
    'SDFHx3_ASAP7_75t_L', 'SDFHx4_ASAP7_75t_L', 'TBUFx2_ASAP7_75t_L', 'TIEHIx1_ASAP7_75t_L',
    'TIELOx1_ASAP7_75t_L', 'XNOR2x1_ASAP7_75t_L', 'XNOR2x2_ASAP7_75t_L', 'XNOR2xp5_ASAP7_75t_L',
    'XOR2x1_ASAP7_75t_L', 'XOR2x2_ASAP7_75t_L', 'XOR2xp5_ASAP7_75t_L', 'input', 'output'
]

# Common Verilog keywords to ignore during gate extraction
VERILOG_KEYWORDS = {
    'module', 'input', 'output', 'wire', 'reg', 'assign', 'always', 'endmodule', 'initial',
    'integer', 'parameter', 'localparam', 'specify', 'endspecify', 'defparam', 'generate',
    'endgenerate', 'for', 'if', 'else', 'case', 'endcase', 'function', 'endfunction',
    'task', 'endtask', 'fork', 'join', 'begin', 'end', 'posedge', 'negedge', 'inout',
    'tri', 'supply0', 'supply1', 'pull0', 'pull1', 'nmos', 'pmos', 'cmos', 'rnmos', 'rpmos',
    'rcmos', 'tranif0', 'tranif1', 'rtranif0', 'rtranif1', 'tran', 'rtran', 'bufif0',
    'bufif1', 'notif0', 'notif1', 'and', 'nand', 'or', 'nor', 'xor', 'xnor', 'buf', 'not',
    'wait', 'fork', 'join', 'disable', 'event', 'force', 'release', 'repeat', 'forever',
    'automatic', 'macromodule', 'primitive', 'endprimitive', 'scalared', 'signed', 'triand',
    'trior', 'trireg', 'tri0', 'tri1', 'vectored', 'wor', 'wand', 'highz0', 'highz1',
    'table', 'endtable', 'defparam', 'strength', 'small', 'medium', 'large'
}

# For extract_gates (strict hierarchy check mode)
STRICT_INSTANTIATION_PATTERN = re.compile(r"""
    ([A-Za-z_][\w]*)       #  Group 1: Module/Gate Type
    \s+                    #  Whitespace
    (                      #  Group 2: Instance Name (can be regular or escaped)
        [A-Za-z_][\w]*     #  Regular identifier
        |                  #  OR
        \\                 #  Starts with a backslash (for escaped identifiers)
        [^\s]+             #  Any character that is NOT whitespace
        \s*                #  Followed by optional whitespace (escaped identifiers end with whitespace)
    )
    \s*\(                  #  Optional whitespace followed by an opening parenthesis
    """, re.VERBOSE)

# For extract_gates (fast mode, no strict hierarchy check)
FAST_GATE_IDENTIFIER_PATTERN = re.compile(r'^\s*([A-Za-z_][\w]*)')

# Replaced the regexes with more accurate ones from blind_netlist.py

# Regex to capture: 1. Gate Type, 2. Gate Name, 3. Port Connections
# Can capture instances that have brackets at the end (aka flip flops and wires)
instance_regex = re.compile(r"""
    (?P<type>[A-Za-z_]\w*)           # 1: module/gate type
    \s+
    (?P<inst>                        # 2: instance name (base only)
        [^(\s]+
    )
    (?:\s*\[(?:\d+(?::\d+)?)\][0-9]*\s*)*  #    ignore any [N] or [M:N] indices after inst
    \s*\(
    (?P<ports>                       # 3: entire port-connections block
        (?:[^()]|\([^()]*\))*        #    any non-paren OR a balanced (...) with no nesting
    )
    \)
""", re.VERBOSE)
# Regex to capture individual port connections from the connection string
port_regex = re.compile(r'\.(\w+)\s*\((?![^)]*\')(.*?)\s*\)', re.DOTALL)

output_ports = {"Y":"", "Q":"", "QN":"", "GCLK":"", "CON":"", "SN":"", "L":""}

# ==============================================================================
#  STEP 1: HELPER FUNCTIONS (NEW REGEX-BASED APPROACH)
# ==============================================================================

# Add to a dictionary where all the values are lists too. First check if the list already exists (create it if not) and then append to it
def add_to_dict_list(dict_of_lists, key, value):
    if key not in dict_of_lists:
        dict_of_lists[key] = []
    dict_of_lists[key].append(value)

# Similar method to before, add to a dictionary of dictionaries. First check if the list already exists (create it if not) and then append to it
def add_to_dict_dict(dict_of_dicts, key, outer_value, inner_value):
    if key not in dict_of_dicts:
        dict_of_dicts[key] = {}
    dict_of_dicts[key][outer_value] = inner_value

# Convert netlists into graph object
def parse_verilog_with_regex(filepath):
    """
    Parses a Verilog file using regular expressions to find gate instances.
    This is a faster and more robust alternative to a full AST parser for netlists.
    """
    basename = os.path.basename(filepath)
    gate_nodes = OrderedDict()
    net_nodes = OrderedDict()
    circuit_graph = {}
    net_output_gates = {}
    net_input_gates = {}

    try:
        with gzip.open(filepath, 'rt') as f:
            content = f.read()

        for match in instance_regex.finditer(content):
            gate_type, gate_name, port_connections = match.groups()

            # Skip module definitions like 'module avr_core(...);'
            if gate_type == 'module':
                continue

            if gate_name not in gate_nodes:
                gate_nodes[gate_name] = gate_type[0:2] #{'type': gate_type}

            counter = 0
            # net_input_gates associates a net with the gate that is the input for it. It can technically hold a list although there should only be one gate
            # net_output_gates associates a net with all gates that it outputs to.
            # We use this loop to collect these relationships, which will eventually be useful in forming the circuit graph
            port_matches = port_regex.findall(port_connections)
            for port_match in port_matches:
                port_name = port_match[0]
                net_name = port_match[1]
                # Process net name by removing line breaks and spaces (that could be between the name and the bracket indices)
                net_name = "".join(net_name.strip().replace(" ", "").splitlines())

                if net_name not in net_nodes:
                    net_nodes[net_name] = "ne" # "net" # {'type': 'net'}

                # The last port is always the output 
                if (port_name in output_ports): 
                    add_to_dict_list(net_input_gates, net_name, gate_name)
                else:
                    add_to_dict_list(net_output_gates, net_name, gate_name)

                counter = counter + 1
        if not gate_nodes:
            print(f"  - Warning: No gate instances found in {basename}. Skipping file.")
            return None

        # Build up the circuit graph by examining each net and connecting the gates that the net has input-output relationshiops with. 
        # First handle some edge cases though
        for net in net_nodes:
            # Special edge case to handle primary inputs and outputs
            # We treat them as "gates" so they can be added correctly to the circuit graph
            if (net not in net_input_gates):
                add_to_dict_list(net_input_gates, net, net)
                gate_nodes[net] = "in" #"input" #{'type': "input"}
            if (net not in net_output_gates):
                add_to_dict_list(net_output_gates, net, net)
                gate_nodes[net] = "ou" #"output" #{'type': "output"}
            in_gates = net_input_gates[net]
            out_gates = net_output_gates[net]

            # Make sure a pair of edges exists from two connected nodes because it's an undirected graph
            for in_gate in in_gates:
                for out_gate in out_gates:
                    add_to_dict_dict(circuit_graph, in_gate, out_gate, "") # gate_nodes[out_gate]['type'])
                    add_to_dict_dict(circuit_graph, out_gate, in_gate, "") # gate_nodes[in_gate]['type'])

        return circuit_graph, gate_nodes, filepath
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
    # Sorted so the graph order is deterministic (os.listdir order is arbitrary); files.json records it
    all_files = sorted(os.path.join(netlist_dir, f) for f in os.listdir(netlist_dir) if f.endswith('.v.gz'))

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

    print(f"\nParsing and converting {len(selected_files)} files one at a time...")

    # Create one hot encodings for all gate types
    all_gate_types = {}
    for item in DEFAULT_ASAP7_GATE_TYPES:
        if item[0:2] not in all_gate_types:
            all_gate_types[item[0:2]] = item[0:2]

    vocab_map = {gate_type: i + 1 for i, gate_type in enumerate(all_gate_types)} #(DEFAULT_ASAP7_GATE_TYPES)}#sorted(list(all_gate_types)))}
    vocab_map['ne'] = 0 # vocab_map['net'] = 0
    print(f"\nVocabulary built with {len(vocab_map)} unique types.")

    print("Creating final graph data objects with features...")
    data_list = []
    converted_files = []
    labels_map = {'toola': 0, 'toolb': 1, 'toolc': 2}

    # Parse each netlist into an undirected graph and convert it into a pytorch graph object right away, so only one
    # netlist's parsed dictionaries are in memory at a time (the original parsed all of them first). Same order and
    # same code per netlist, so the output is identical.
    counter = 0
    for file in selected_files:
        item = parse_verilog_with_regex(file)
        if item is None:
            continue
        start_time = time.time()

        label_name = get_tool_from_filename(os.path.basename(item[2])) #get_tool_from_filename(os.path.basename(item["filepath"]))

        graph_nodes = item[0]
        gate_nodes = item[1]
        all_nodes = list(gate_nodes.keys()) #+ list(net_nodes.keys())
        node_to_id = {name: i for i, name in enumerate(all_nodes)}

        x = torch.zeros((len(all_nodes), len(vocab_map)), dtype=torch.float)
        edge_index_list = []
        # Create tensors for gates and add to a list of edges 
        for i, node_name in enumerate(all_nodes):
            node_type = gate_nodes[node_name] #gate_nodes.get(node_name, net_nodes.get(node_name))
            x[i, vocab_map[node_type]] = 1.0

            neighbors = graph_nodes[node_name]
            for dst_name in neighbors:
                src_id, dst_id = node_to_id.get(node_name), node_to_id.get(dst_name)
                edge_index_list.extend([[src_id, dst_id]]) # , [dst_id, src_id]])

        # Create pytorch graph object 
        data = Data(x=x, edge_index=torch.tensor(edge_index_list, dtype=torch.int).t().contiguous())
        data.y = torch.tensor([labels_map[label_name]], dtype=torch.int)
        data_list.append(data)
        converted_files.append(os.path.basename(item[2]))

        counter = counter + 1
        print(f"{counter}/{len(selected_files)}: Completed {item[2]}")

        fin_time = time.time() - start_time
        print(f"Finished in {fin_time}")
        del item, graph_nodes, gate_nodes, all_nodes, node_to_id, edge_index_list

    if not data_list:
        print("\nERROR: No files were successfully parsed. Cannot create a dataset.")
        return

    processed_path = os.path.join(output_dir, 'processed')
    os.makedirs(processed_path, exist_ok=True)

    # Write graph data into file
    data, slices = InMemoryDataset.collate(data_list)
    torch.save((data, slices), os.path.join(processed_path, 'data.pt'))

    with open(os.path.join(processed_path, 'vocab.json'), 'w') as f:
        json.dump(vocab_map, f, indent=4)

    with open(os.path.join(processed_path, 'labels_map.json'), 'w') as f:
        json.dump(labels_map, f, indent=4)

    # Netlist filename of each graph, in dataset order (train_model_updated.py uses it to name the predictions)
    with open(os.path.join(processed_path, 'files.json'), 'w') as f:
        json.dump(converted_files, f, indent=4)

    print("\n" + "="*50)
    print("           DATA PREPARATION SUMMARY")
    print("="*50)
    print(f"Total files selected for processing: {len(selected_files)}")
    print(f"Successfully converted to graphs: {len(data_list)}")
    print(f"Failed to parse: {len(selected_files) - len(data_list)}")
    print(f"Processed data saved in: {processed_path}")
    print("="*50)

# Copy of tool/convert_netlist_updated.py for the post-layout experiment (run from the innovus folder).
# Converts the blinded post-layout netlists into graphs with the same features, vocabulary and labels as the
# Resynth dataset in tool/data, and saves them in graph_data/processed (plus files.json with the graph order).
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert a directory of gzipped Verilog netlists to graph data for GNNs.")
    parser.add_argument("--netlist_dir", default="blinded_netlists",
                        help="Path to the directory containing the .v.gz netlists.")
    parser.add_argument("--output_dir", default="graph_data",
                        help="Directory where the 'processed' folder will be created.")
    parser.add_argument("--num_designs", type=int, default=0,
                        help="Number of unique designs to process. Set to 0 to process all.")

    args = parser.parse_args()

    prepare_dataset(args.netlist_dir, args.output_dir, args.num_designs)
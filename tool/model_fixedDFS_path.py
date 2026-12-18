import os
import gzip
import re
import time
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
import argparse # Import argparse for command-line arguments
from numpy.linalg import norm
from collections import OrderedDict, defaultdict
from sklearn.model_selection import GroupShuffleSplit
import random
from imblearn.over_sampling import SMOTE
from imblearn.over_sampling import ADASYN
from imblearn.over_sampling import BorderlineSMOTE
from imblearn.combine import SMOTEENN
from imblearn.combine import SMOTETomek
from sklearn.model_selection import GroupKFold
from collections import deque

# ---- Config ----
NETLIST_DIR = "../blinded_netlists"
DIM = 2048 # 10000  # hypervector size
HV_DIR = "hypervectors"   
rnd_seed = 5 #42
neighbor_limit = 20
search_limit = 100

precomputed_permutes = {}
max_memos = 100000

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

# ---- Regex patterns ----
MASTER_GATE_PATTERN = re.compile(r'([A-Za-z_][\w]*)\s+\S+\s*\(')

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

pio_regex = re.compile(
    r'^\s*(?P<dir>input|output)\s*'
    r'(?:\[\s*(?P<msb>\d+)\s*:\s*(?P<lsb>\d+)\s*\]\s*)?'
    r'(?P<names>[^;]+?)\s*;',
    re.MULTILINE
)

name_re = re.compile(r'(?P<name>\\?[A-Za-z_][\w$]*)')

# Extract all gate types (only used if not using predefined)
def extract_all_asap7_gates(directory):
    gate_types = set()
    print("Scanning netlists to extract master gate types...")
    start_time = time.time()
    for filename in os.listdir(directory):
        if not filename.endswith('.v.gz'):
            continue
        filepath = os.path.join(directory, filename)
        try:
            with gzip.open(filepath, 'rt') as f:
                for line in f:
                    match = MASTER_GATE_PATTERN.search(line)
                    if match:
                        gate_type = match.group(1)
                        if gate_type.endswith('_ASAP7_75t_L'):
                            gate_types.add(gate_type)
        except Exception as e:
            print(f"Warning: Could not read {filepath} to extract gates: {e}")
            continue
    end_time = time.time()
    print(f"Finished scanning in {end_time - start_time:.2f} seconds.")
    return sorted(list(gate_types)) # Return sorted list for consistent comparison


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

# Extract gates from netlist
def extract_gates(path, check_hierarchy_strict=False):
    gates = []

    with gzip.open(path, "rt") as f:
        # Read entire content if strict checking is needed, otherwise line-by-line
        content = f.read()

        if check_hierarchy_strict:
            # Strict mode: Use complex regex to identify full instantiations
            for match in STRICT_INSTANTIATION_PATTERN.finditer(content):
                gate_type = match.group(1)

                if gate_type in VERILOG_KEYWORDS:
                    continue

                if gate_type in IM:
                    gates.append(gate_type)
                else:
                    raise ValueError(f"Hierarchical design: non-ASAP7 module '{gate_type}' found in {path}. "
                                     f"Full match: '{match.group(0)}'")
        else:
            # Fast mode: Iterate line by line, check first word for ASAP7 suffix
            # We use content.splitlines() as content was already read for consistency.
            for line in content.splitlines():
                match = FAST_GATE_IDENTIFIER_PATTERN.match(line)
                if match:
                    gate_candidate = match.group(1)
                    if gate_candidate in VERILOG_KEYWORDS:
                        continue
                    if gate_candidate in IM:
                        gates.append(gate_candidate)
    return gates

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

# Convert the netlist to an undirected graph representing the IC, where the final output is a "dictionary of dictionaries" storing info about each gate and its connections
# Modified version of the method from convert_netlist.py.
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
    primary_inputs = []
    primary_outputs = {}

    map_string_to_int = {}
    gate_id = 0

    try:
        with gzip.open(filepath, 'rt') as f:
            content = f.read()

        for match in pio_regex.finditer(content):
            # group 1 / index 0: "input" or "output"
            direction = match.group(1)  # or match.group('dir') if you kept named groups

            # group 2 / index 1: msb (max array size, the number before the colon), or None
            msb_str = match.group(2)    # or match.group('msb')

            # where the comma-separated names live:
            # if you used the earlier regex exactly, the names blob is group 4 (dir, msb, lsb, names)
            # If yours differs, keep this aligned with your pio_regex.
            names_blob = match.group(4)  # or match.group('names')

            # extract all net names from the blob
            base_names = name_re.findall(names_blob)

            expanded = []
            if msb_str is not None:
                msb = int(msb_str)
                # create name[i] for i=0..msb
                for n in base_names:
                    expanded.extend([f"{n}[{i}]" for i in range(msb + 1)])
            else:
                expanded = base_names

            # push into the right list
            if direction == "input":
                for net_name in expanded:
                    primary_inputs.append(gate_id)
                    map_string_to_int[net_name] = gate_id
                    gate_nodes[gate_id] = "input"
                    gate_id = gate_id + 1
                # primary_inputs.extend(expanded)
            else:  # "output"
                for net_name in expanded:
                    # primary_outputs[net_name] = "output"
                    primary_outputs[gate_id] = "output"
                    map_string_to_int[net_name] = gate_id
                    gate_nodes[gate_id] = "output"
                    gate_id = gate_id + 1

        for match in instance_regex.finditer(content):
            gate_type, gate_name, port_connections = match.groups()

            # Skip module definitions like 'module avr_core(...);'
            if gate_type == 'module':
                continue

            if gate_name not in gate_nodes:
                # gate_nodes[gate_name] = gate_type
                map_string_to_int[gate_name] = gate_id
                gate_nodes[gate_id] = gate_type
                gate_id = gate_id + 1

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
                    net_nodes[net_name] = "net" # {'type': 'net'}

                # The last port is always the output  
                if (port_name in output_ports): # counter == len(port_matches) - 1:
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
                if (net not in map_string_to_int):
                    # gate_nodes[map_string_to_int[net]] = "input" #{'type': "input"}
                    map_string_to_int[net] = gate_id
                    gate_nodes[gate_id] = "input"
                    gate_id = gate_id + 1
            if (net not in net_output_gates): # or net in primary_outputs):
                add_to_dict_list(net_output_gates, net, net)
                if (net not in map_string_to_int):
                    map_string_to_int[net] = gate_id
                    gate_nodes[gate_id] = "output"
                    gate_id = gate_id + 1
                circuit_graph[map_string_to_int[net]] = {}
                    # circuit_graph[net] = {}
                    # gate_nodes[net] = "output" #{'type': "output"}

            in_gates = net_input_gates[net]
            out_gates = net_output_gates[net]

            # Make sure a pair of edges exists from two connected nodes because it's an undirected graph
            for in_gate in in_gates:
                for out_gate in out_gates:
                    add_to_dict_dict(circuit_graph, map_string_to_int[in_gate], map_string_to_int[out_gate], "") # gate_nodes[out_gate]['type'])
                    # add_to_dict_dict(circuit_graph, out_gate, in_gate, "") # gate_nodes[in_gate]['type'])

        return circuit_graph, gate_nodes, primary_inputs, primary_outputs
    except Exception as e:
        print(f"  - Failed to process {basename} (error): {e}")
        return None

# Encode netlist into hypervector
def encode_netlist(filepath):
    circuit_info = parse_verilog_with_regex(filepath)
    circuit_graph = circuit_info[0]
    gate_nodes = circuit_info[1]
    primary_inputs = circuit_info[2]
    primary_outputs = circuit_info[3]
    print(len(circuit_graph.items()))
    circuit_hv = path_encode(circuit_graph, gate_nodes, primary_inputs, primary_outputs)      
  

    # Binarize the hypervector by comparing to the median of accumulated values
    return circuit_hv # circuit_hv > np.median(circuit_hv)).astype(int) #(len(gate_nodes.items())) // 2).astype(int) # if gate_list else np.zeros(DIM, dtype=int)

# HD classification method
def hd_xor_classifier(X_train, y_train, X_test):
    """
    XOR-based classifier using hyperdimensional computing principles
    """
    # Create class prototypes by bundling training samples
    class_vectors = {}
    class_counts = {}
    
    # Build prototype vectors for each class
    # Using the bundle operation, which, as the paper described, can be done through simple component-wise addition
    for vec, label in zip(X_train, y_train):
        if label not in class_vectors:
            class_vectors[label] = np.zeros(DIM) #, dtype=int)
            class_counts[label] = 0
        class_vectors[label] += vec
        class_counts[label] += 1

    print(class_vectors)
    print(class_counts)
    # Binarize prototypes using majority voting
    prototypes = {}
    for label, vector in class_vectors.items():
        threshold = class_counts[label] // 2
        prototypes[label] = vector / vector.max() # (vector - vector.min()) / (vector.max() - vector.min()) 

    print(prototypes)
    # Classify test samples using cosine similarity
    y_pred = []
    for test_vec in X_test:
        max_sim = float('-inf')
        # min_distance = float('inf')
        best_label = None
        
        # Find prototype with greatest cosine similarity
        for label, proto in prototypes.items():
            cos_sim = np.dot(test_vec, proto) / (norm(test_vec) * norm(proto))
            # XOR + popcount = Hamming distance
            #distance = np.sum(test_vec != proto)
            
            if cos_sim > max_sim:
                max_sim = cos_sim
                best_label = label
        
        y_pred.append(best_label)
    
    return np.array(y_pred)

# Use the method described in CircuitHD to traverse the undirected circuit graph with depth first search and encode the netlist as hypervectors
def path_encode(circuit_graph, gate_nodes, primary_inputs, primary_outputs):
    gate_neighborhoods = {}
    
    # Perform a small depth first search on every gate, to collect information about its gate neighborhood 
    for PI in primary_inputs:
        visited = {}
        visited[PI] = "visited" 
        # path = [PI]
        path = [gate_nodes[PI]]

        DFS_recursion(circuit_graph, PI, 0, path, visited, gate_neighborhoods, gate_nodes, PI, primary_outputs)
    
    # print(len(gate_neighborhoods))
    # for p in gate_neighborhoods.values():
    #     print(p)

    # Encode all gate neighborhoods as hypervectors
    gate_hvs = []
    all_path_hvs = []
    path_hv_ids = {}
    for io_path in gate_neighborhoods.values():
        path_hvs = []

        for i in range(len(io_path) - depth):
            # To form a path hypervector, bind all the permuted vectors 
            product_hv = np.ones(DIM, dtype=int)

            # Treat depth as the n-gram length

            path_str = "".join(io_path[i:i+depth-1])
            if path_str in path_hv_ids:
                known_hv = all_path_hvs[path_hv_ids[path_str]]
                path_hvs.append(known_hv)
                # sum_hv = np.add(sum_hv, known_hv)
            else:
                for n in range(depth):
                    # Encode the gate as a hypervector depending on its gate type
                    gate_name = io_path[i+n]
                    # gate_type = gate_nodes[gate_name] # ["type"]
                    # gate_hv = IM[gate_type]    


                    # gate_hv = IM[gate_name]
                    # # Permute 
                    # if (n > 0):
                    #     gate_hv = np.roll(gate_hv, n)

                    gate_hv = precomputed_permutes[gate_name][n]

                    # Bind gate hypervectors to form a path hypervector
                    product_hv = np.multiply(product_hv, gate_hv)

                    # Prevent memory overload
                    if (len(all_path_hvs) < max_memos):
                        all_path_hvs.append(product_hv)
                        path_hv_ids[path_str] = len(all_path_hvs) - 1     
                
                path_hvs.append(product_hv)

        # Bundle n-gram hypervectors to form a path hypervector 
        sum_hv = np.zeros(DIM, dtype=int)
        for hv in path_hvs:        
            sum_hv = np.add(sum_hv, hv)
        
        # sum_hv = sum_hv / sum_hv.max()
        gate_hvs.append(sum_hv)

    # Bundle path hypervectors to form the circuit hypervector
    circuit_hv = np.zeros(DIM, dtype=int)
    for hv in gate_hvs:
        circuit_hv = np.add(circuit_hv, hv)

    try:
        return circuit_hv / circuit_hv.max() # (circuit_hv - circuit_hv.min()) / (circuit_hv.max() - circuit_hv.min())
    except:
        return np.zeros(DIM, dtype=int)

# Recursive implementation of depth first search     
def DFS_recursion(graph, curr_node, distance, path, visited, io_paths, gate_nodes, PI, primary_outputs):       
    new_distance = distance + 1

    # Halt if reached a primary input or non-existent node (this latter case probably shouldn't happen)
    # There's also a recursion overflow check at the beginning, if I don't put it here Python will trigger its
    # own max recursion depth exception. It's not because of feedback though (the visited var accounts for that),
    # but some netlists are so large that you can search for hundreds upon hundreds of gates and not reach the
    # primary output 
    if (new_distance > search_limit or not curr_node in graph or (new_distance > 1 and gate_nodes[curr_node] == "input")):    
        return

    # Update path if reached a primary output
    if (curr_node in primary_outputs):
        pair_id = PI + curr_node * 1000000
        if (not pair_id in io_paths.keys() or new_distance < len(io_paths[pair_id])):
            io_paths[pair_id] = path.copy()
        return

    neighbors = graph[curr_node].keys()

    # Explore neighbors in DFS
    for neighbor in neighbors:
        if neighbor in visited: # or len(graph[neighbor].keys()) > neighbor_limit:
            continue
        else:
            visited[neighbor] = "visited"
            # Create a new reference after the first neighbor so further nodes aren't added to the original path's reference 
            new_path = path.copy() # if first_neighbor_passed == True else path 
            # new_path.append(neighbor)
            new_path.append(gate_nodes[neighbor])
            DFS_recursion(graph, neighbor, new_distance, new_path, visited, io_paths, gate_nodes, PI, primary_outputs)
    # If we skip all neighbors, just end this current path
    return

# Deprecated, use load_and_classify.py 
# Modified training and evaluation function
def train_and_evaluate(X_in, y_in, label_name, design_ids, id_to_design_name, netlist_files, oversample_model, kfold):
    design_ids = np.array(design_ids)
    netlist_files = np.array(netlist_files)

    print(f"\n=== CLASSIFICATION: {label_name.upper()} ===")
    if len(np.unique(y_in)) < 2:
        print(f"  ✗ Cannot train {label_name} with only one class or no data.")
        return

    if len(X_in) < 2:
        print(f"  ✗ Not enough samples to perform train/test split for {label_name}.")
        return

    if len(X_in) != len(y_in):
        print(f"  ✗ Mismatch in number of samples for {label_name}: X_in has {len(X_in)} and y_in has {len(y_in)}.")
        return

    if (kfold == True):
        gkf = GroupKFold(n_splits=5)

        for i, (train_index, test_index) in enumerate(gkf.split(X_in, y_in, design_ids)):
            train_index = np.array(train_index)
            test_index = np.array(test_index)
            X_train = X_in[train_index,:]
            y_train = y_in[train_index]
            X_test = X_in[test_index,:]
            y_test = y_in[test_index]
            results_ids = design_ids[test_index]
            netlists_filtered = netlist_files[test_index]

            y_pred = hd_xor_classifier(X_train, y_train, X_test)
            print(classification_report(y_test, y_pred, zero_division=0))
            print("\nMisclassification Results:")
            for i, pred in enumerate(y_pred):
                if (not pred == y_test[i]):
                    print(f"{i} {pred} {y_test[i]} {netlists_filtered[i]}")
    else:
        # Train test split
        try:
            gss = GroupShuffleSplit(n_splits= 1, random_state=rnd_seed, test_size=None, train_size=0.8)

            # Taken from the documentation (the for loop is redundant because we only specified one split)
            for i, (train_index, test_index) in enumerate(gss.split(X_in, y_in, design_ids)):
                train_index = np.array(train_index)
                test_index = np.array(test_index)
                X_train = X_in[train_index,:]
                y_train = y_in[train_index]
                X_test = X_in[test_index,:]
                y_test = y_in[test_index]
                results_ids = design_ids[test_index]
                netlists_filtered = netlist_files[test_index]

            if (not oversample_model == "-1"):
                if (oversample_model == "SMOTE"):
                    smote = SMOTE(sampling_strategy='minority')
                    X_train, y_train = smote.fit_resample(X_train, y_train)
                elif(oversample_model == "ADASYN"):
                    adasyn = ADASYN(sampling_strategy='minority')
                    X_train, y_train = adasyn.fit_resample(X_train, y_train)
                elif(oversample_model == "SMOTEENN"):
                    smote_enn = SMOTEENN()
                    X_train, y_train = smote_enn.fit_resample(X_train, y_train)
                elif(oversample_model == "SMOTETomek"):
                    smt = SMOTETomek(sampling_strategy='auto')
                    X_train, y_train = smt.fit_resample(X_train, y_train)
                elif(oversample_model == "BorderlineSMOTE"):
                    blsmote = BorderlineSMOTE(sampling_strategy='minority', kind='borderline-1')
                    X_train, y_train = blsmote.fit_resample(X_train, y_train)

        except ValueError as e:
            print(f"  ✗ Error during train/test split for {label_name}: {e}")
            return

        # Source links for methods of oversampling:
        # https://www.geeksforgeeks.org/machine-learning/how-to-handle-imbalanced-classes-in-machine-learning/
        # https://www.geeksforgeeks.org/machine-learning/smote-for-imbalanced-classification-with-python/#adasyn-adaptive-synthetic-sampling-approach

        # XOR-based classification instead of logistic regression
        y_pred = hd_xor_classifier(X_train, y_train, X_test)
        print(classification_report(y_test, y_pred, zero_division=0))

        print("\nMisclassification Results:")
        for i, pred in enumerate(y_pred):
            if (not pred == y_test[i]):
                print(f"{i} {pred} {y_test[i]} {netlists_filtered[i]}")

def main():
    parser = argparse.ArgumentParser(description="Encode netlists as hypervectors and classify synthesis tools.")
    parser.add_argument(
        "--extract-all-gates",
        action="store_true",
        help="Scan all netlists to extract master gate types. By default, a predefined list is used."
    )
    parser.add_argument(
        "--check-for-hierarchy",
        action="store_true",
        help="Enable strict hierarchy checking during gate extraction. By default, a faster, less strict method is used."
    )
    parser.add_argument(
        "--save-hypervectors",
        action="store_true",
        help="Write the created hypervectors into a file"
    )
    parser.add_argument(
        "--load-model",
        default = "-1",
        help = "Load a pre-trained model from the specified file"
    )
    # Deprecated, use load_and_classify.py 
    parser.add_argument(
        "--load-hypervectors",
        default = "-1",
        help = "Load pre-constructed hypervectors from the specified file"
    )
    parser.add_argument(
        "--confounding",
        action = "store_true",
        help = "Toggle on confounding variable tests (filtered classifications with a variety of conditions)"
    )
    parser.add_argument(
        "--oversample",
        action = "store_true",
        help = "Toggle on tests in which synthetic data is created to balance out the  Tool C class"
    )
    parser.add_argument(
        "--dim",
        default = 2048,
        help = "Hypervector length"
    )
    parser.add_argument(
        "--kfold",
        action = "store_true",
        help = "Toggle on k-fold cross validation (with k = 5) for the tool classification only"
    )
    parser.add_argument(
        "--depth",
        default = 2,
        help = "Set the DFS depth during hypervector encoding"
    )
    args = parser.parse_args()

    oversample_model = "-1"

    global GATE_TYPES, IM, DIM, halfDIM, depth

    depth = int(args.depth)
    do_kfold = args.kfold
    DIM = int(args.dim)
    halfDIM = int(DIM / 2)
    print(f"Reading {NETLIST_DIR} using hypervector dimension {DIM} with depth {depth}")

    # Step 1: Get list of gates
    # Determine GATE_TYPES based on --extract-all-gates
    if args.extract_all_gates:
        scanned_gates = extract_all_asap7_gates(NETLIST_DIR)
        GATE_TYPES = scanned_gates # Assign the newly scanned gates

        print("\n--- Gate List Comparison ---")
        scanned_set = set(scanned_gates)

        only_in_scanned = sorted(list(scanned_set - default_set))
        only_in_default = sorted(list(default_set - scanned_set))

        if not only_in_scanned and not only_in_default:
            print("✓ The scanned gate list is identical to the predefined list.")
        else:
            if only_in_scanned:
                print(f"✗ Gates found in netlists but NOT in the predefined list ({len(only_in_scanned)} new gates):")
                for gate in only_in_scanned:
                    print(f"  - {gate}")
            if only_in_default:
                print(f"✗ Gates in the predefined list but NOT found in netlists ({len(only_in_default)} missing gates):")
                for gate in only_in_default:
                    print(f"  - {gate}")
        print("----------------------------")

        print("Using the newly scanned master gate types:")
    else:
        GATE_TYPES = DEFAULT_ASAP7_GATE_TYPES
        print("Using predefined master gate types.")

    # Step 2: Random hypervectors per gate
    np.random.seed(rnd_seed)
    if (args.save_hypervectors):
        IM = {gate: np.random.rand(DIM,) for gate in GATE_TYPES}

        for gate_type in IM.keys():
            for i in range(depth+1):
                if (i == 0):
                    precomputed_permutes[gate_type] = []
                    precomputed_permutes[gate_type].append(IM[gate_type])
                else:
                    precomputed_permutes[gate_type].append(np.roll(IM[gate_type], i))
        print(f"Generated {len(IM)} hypervectors for gate types.")
            

    # Step 3: Load and encode netlists
    X = []
    y_tool, y_age, y_speed = [], [], []
    # Load netlist hypervectors from file 
    load_hypervectors = args.load_hypervectors
    if (not load_hypervectors == "-1"):
        X = np.load(f"{HV_DIR}/{load_hypervectors}_hypervector.npy")
        y_tool = np.load(f"{HV_DIR}/{load_hypervectors}_tool.npy")
        y_age = np.load(f"{HV_DIR}/{load_hypervectors}_age.npy")
        y_speed = np.load(f"{HV_DIR}/{load_hypervectors}_speed.npy")
    # Or load netlists from file and then encode them in this script
    else:
        print("\nLoading and encoding netlists...")
        netlist_files = [f for f in sorted(os.listdir(NETLIST_DIR)) if f.endswith(".v.gz")]

        # Loop over the netlist 
        for i, fname in enumerate(netlist_files):
            label = parse_filename(fname)
            if not label:
                print(f"Skipping {fname}: filename does not match expected pattern.")
                continue
            path = os.path.join(NETLIST_DIR, fname)
            print(f"[{i+1}/{len(netlist_files)}] Processing {fname}")
            try:
                vec = encode_netlist(path)
                X.append(vec)
                y_tool.append(label["tool"])
                y_age.append(label["age"])
                y_speed.append(label["speed"])
            except Exception as e:
                X.append(np.zeros(DIM))
                y_tool.append(label["tool"])
                y_age.append(label["age"])
                y_speed.append(label["speed"])
                print(f"  ✗ Failed to process {fname}: {e}")

        X = np.array(X)
        y_tool = np.array(y_tool)
        y_age = np.array(y_age)
        y_speed = np.array(y_speed)

        # Store the hypervectors into a file for later quick usage (if the user allows it)
        if (args.save_hypervectors):
            # Find the largest run number so far in the directory and compute the new one (used for ordering the different hypervector files)
            hv_files = [f for f in os.listdir(HV_DIR) if f.endswith(".npy")]
            last_run_filename = hv_files[len(hv_files) - 1]
            last_run_groups = last_run_filename.split("_")            
            last_run_num = last_run_groups[0]
            curr_run_num = int(last_run_num) + 1
            
            # Setup the filenames that the data will be saved into 
            hvs_filename = f"{HV_DIR}/{curr_run_num}_hypervector.npy"
            tool_filename = f"{HV_DIR}/{curr_run_num}_tool.npy"
            age_filename = f"{HV_DIR}/{curr_run_num}_age.npy"
            speed_filename = f"{HV_DIR}/{curr_run_num}_speed.npy"
            
            # Save them into .npy files. Have to convert the lists into np.array so we can save the "list of lists" properly 
            np.save(hvs_filename, np.array(X))
            np.save(tool_filename, np.array(y_tool))
            np.save(age_filename, np.array(y_age))
            np.save(speed_filename, np.array(y_speed))

            print(f"Saved to {hvs_filename}, {tool_filename}, {age_filename}, and {speed_filename}")

        print(f"\n✓ Processed {len(X)} netlists.\n")

    # Step 4: Train and evaluate model
    # Deprecated, use load_and_classify.py 
    if len(X) > 0:
        files_with_dir = []
        netlist_to_id = {}

        # Devise ids for ensuring that data for the same designs are grouped together during the train-test split
        netlist_files = [f for f in sorted(os.listdir(NETLIST_DIR)) if f.endswith(".v.gz")]
        design_ids = []
        id_to_netlist = {}
        design_counter = 0
        old_design_name = ""
        new_design_name = ""
        
        for fname in netlist_files:
            path = os.path.join(NETLIST_DIR, fname)
            files_with_dir.append(path)

            label = parse_filename(fname)
            design_name = label["design"]
            tool = label["tool"]
            if (old_design_name == ""):
                old_design_name = design_name

            new_design_name = design_name
            design_ids.append(design_counter)
            if (not new_design_name == old_design_name):
                old_design_name = new_design_name
                id_to_netlist[design_counter] = design_name
                design_counter = design_counter + 1                                 

        train_and_evaluate(X, y_tool, "tool (all)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold)
        train_and_evaluate(X, y_age, "age", design_ids, id_to_netlist, netlist_files, oversample_model, False)
        train_and_evaluate(X, y_speed, "speed", design_ids, id_to_netlist, netlist_files, oversample_model, False)

        # Filter helpers
        if (args.confounding):
            def filter_and_classify(description, filter_fn):
                indices = [i for i in range(len(y_tool)) if filter_fn(i)]
                if not indices:
                    print(f"\n=== CLASSIFICATION: tool ({description}) ===")
                    print("  ✗ No data for this filter.")
                    return
                X_sub = X[indices]
                y_sub = np.array([y_tool[i] for i in indices])
                design_ids_sub = np.array([design_ids[i] for i in indices])
                netlist_files_sub = np.array([netlist_files[i] for i in indices])
                train_and_evaluate(X_sub, y_sub, f"tool ({description})", design_ids_sub, id_to_netlist, netlist_files_sub, oversample_model, False)

            # Confounding variable tests
            filter_and_classify("age = old", lambda i: y_age[i] == "old")
            filter_and_classify("age = new", lambda i: y_age[i] == "new")
            filter_and_classify("speed = fast", lambda i: y_speed[i] == "fast")
            filter_and_classify("speed = slow", lambda i: y_speed[i] == "slow")
            filter_and_classify("age = old ∧ speed = fast", lambda i: y_age[i] == "old" and y_speed[i] == "fast")
            filter_and_classify("age = new ∧ speed = fast", lambda i: y_age[i] == "new" and y_speed[i] == "fast")
            filter_and_classify("age = old ∧ speed = slow", lambda i: y_age[i] == "old" and y_speed[i] == "slow")
            filter_and_classify("age = new ∧ speed = slow", lambda i: y_age[i] == "new" and y_speed[i] == "slow")

            # Tool classification for the selected number of biggest designs
            sorted_list = sorted(files_with_dir, key=os.path.getsize, reverse=True)
            design_count = 0
            old_design = ""
            new_design = ""
            biggest_designs = {}
            num_biggest_designs = 50
            i = 0
            dir_index = len(NETLIST_DIR)
            while design_count < num_biggest_designs:
                label = parse_filename(sorted_list[i])

                design_name = label["design"]
                if (old_design == ""):
                    old_design = design_name
                new_design = design_name
                reduced_filename = sorted_list[i][dir_index+1:]
                biggest_designs[reduced_filename] = ""
                if (not old_design == new_design):
                    old_design = new_design
                    design_count = design_count + 1
                i = i + 1
                
            # print(biggest_designs.items())
            filter_and_classify(f"{num_biggest_designs} biggest designs (tool)", lambda i: netlist_files[i] in biggest_designs)

            def filter_and_classify_age(description, filter_fn):
                indices = [i for i in range(len(y_tool)) if filter_fn(i)]
                if not indices:
                    print(f"\n=== CLASSIFICATION: tool ({description}) ===")
                    print("  ✗ No data for this filter.")
                    return
                X_sub = X[indices]
                y_sub = np.array([y_age[i] for i in indices])
                design_ids_sub = np.array([design_ids[i] for i in indices])
                netlist_files_sub = np.array([netlist_files[i] for i in indices])
                train_and_evaluate(X_sub, y_sub, f"tool ({description})", design_ids_sub, id_to_netlist, netlist_files_sub, oversample_model, False)

            filter_and_classify_age(f"{num_biggest_designs} biggest designs (age)", lambda i: netlist_files[i] in biggest_designs)

        # Create synthetic data
        if (args.oversample):
            oversample_model = "SMOTE"
            train_and_evaluate(X, y_tool, "tool (all) (SMOTE)", design_ids, id_to_netlist, netlist_files, oversample_model, False)
            oversample_model = "ADASYN"
            train_and_evaluate(X, y_tool, "tool (all) (ADASYN)", design_ids, id_to_netlist, netlist_files, oversample_model, False)
            oversample_model = "SMOTEENN"
            train_and_evaluate(X, y_tool, "tool (all) (SMOTEENN)", design_ids, id_to_netlist, netlist_files, oversample_model, False)
            oversample_model = "SMOTETomek"
            train_and_evaluate(X, y_tool, "tool (all) (SMOTETomek)", design_ids, id_to_netlist, netlist_files, oversample_model, False)
            oversample_model = "BorderlineSMOTE"
            train_and_evaluate(X, y_tool, "tool (all) (BorderlineSMOTE)", design_ids, id_to_netlist, netlist_files, oversample_model, False)


    else:
        print("No data was successfully processed. Halting before training.")

if __name__ == "__main__":
    main()


# Would have liked to use a switch-case but the virtual environment I created was in an out of date version
                # match oversample_model:
                #     case "SMOTE":
                #         smote = SMOTE(sampling_strategy='minority')
                #         X_train, y_train = smote.fit_resample(X_train, y_train)
                #     case "ADASYN":
                #         adasyn = ADASYN(sampling_strategy='minority')
                #         X_train, y_train = adasyn.fit_resample(X_train, y_train)
                #     case "SMOTEENN":
                #         smote_enn = SMOTEENN()
                #         X_train, y_train = smote_enn.fit_resample(X_train, y_train)
                #     case "SMOTETomek":
                #         smt = SMOTETomek(sampling_strategy='auto')
                #         X_train, y_train = smt.fit_resample(X_train, y_train)
                #     case "BorderlineSMOTE":
                #         blsmote = BorderlineSMOTE(sampling_strategy='minority', kind='borderline-1')
                #         X_train, y_train = blsmote.fit_resample(X_train, y_train)
                #     case _:
                #         print("No oversample model selected")
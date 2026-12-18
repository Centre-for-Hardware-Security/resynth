import os
import gzip
import re
import time
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
from sklearn.svm import SVC
import argparse 
from sklearn.model_selection import GroupKFold
from sklearn.svm import LinearSVC
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt

# ---- Config ----
NETLIST_DIR = "../netlists"
GC_DIR = "gate_counts"
DIM = 10000  # hypervector size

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


# Load gate types from cell_areas.txt generated by get_cell_info.py
def load_gates_from_file(filepath):
    """
    Parses a file with the format 'cell_name:area:type' to get a list of cell names.
    """
    gate_types = []
    print(f"Attempting to load gate types from '{filepath}'...")
    try:
        with open(filepath, 'r') as f:
            for line in f:
                # Skip comments and empty lines
                if line.startswith('#') or not line.strip():
                    continue

                # Assumes format "cell_name:area:type"
                parts = line.split(':')
                if len(parts) >= 1:
                    gate_name = parts[0].strip()
                    if gate_name:
                        gate_types.append(gate_name)
    except FileNotFoundError:
        print(f"Error: Gate file not found at '{filepath}'.")
        return None
    except Exception as e:
        print(f"Error reading gate file: {e}")
        return None
    
    return sorted(gate_types)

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
    match = re.match(r"(.*)\.(tool\w+)\.(old|new)\.(fast|slow)\.v\.gz", fname)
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
    gates = {}
    for gate_type in DEFAULT_ASAP7_GATE_TYPES:
        gates[gate_type] = 0
    # gates = []

    with gzip.open(path, "rt") as f:
        # Read entire content if strict checking is needed, otherwise line-by-line
        content = f.read()

        for match in instance_regex.finditer(content):
            gate_type, gate_name, port_connections = match.groups()

            if gate_type == 'module':
                continue
            
            gates[gate_type] = gates[gate_type] + 1

    feature_vec = [gates[g] for g in DEFAULT_ASAP7_GATE_TYPES]
    return feature_vec

# Encode netlist into hypervector
def encode_netlist(gate_list):
    hv = np.zeros(DIM, dtype=int)
    for gate in gate_list:
        if gate in IM:
            hv += IM[gate]
        else:
            # This warning should ideally not trigger if IM is properly populated
            # based on either predefined or scanned gates, and extract_gates works as expected.
            print(f"Warning: Gate type '{gate}' not found in IM. Skipping.")
    # Binarize the hypervector by comparing to the median of accumulated values
    return (hv > (len(gate_list) // 2)).astype(int) if gate_list else np.zeros(DIM, dtype=int)


# Training and evaluation (80% of netlists used for training, 20% used for evaluation)
def train_and_evaluate(X_in, y_in, label_name, design_ids, netlist_files):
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

    # try:
    #     X_train, X_test, y_train, y_test = train_test_split(X_in, y_in, test_size=0.2, random_state=42, stratify=y_in)
    # except ValueError as e:
    #     print(f"  ✗ Error during train/test split for {label_name} (likely due to too few samples per class for stratification): {e}")
    #     return

    design_ids = np.array(design_ids)
    netlist_files = np.array(netlist_files)

    # 5 fold cross validation
    gkf = GroupKFold(n_splits=5)

    total_pred = []
    total_test = []
    total_filtered = []

    # Normalize data
    scaler = StandardScaler()
    X_in = scaler.fit_transform(X_in)

    # Organize correct/incorrect netlists and store their characteristics
    corrects = []
    incorrects = []
    c_toolages = []
    i_toolages = []
    c_gatecounts = []
    i_gatecounts = []

    total_pred = []
    total_test = []
    for i, (train_index, test_index) in enumerate(gkf.split(X_in, y_in, design_ids)):
        # Do train-test split for this specific fold's settings
        train_index = np.array(train_index)
        test_index = np.array(test_index)
        X_train = X_in[train_index,:]
        y_train = y_in[train_index]
        X_test = X_in[test_index,:]
        y_test = y_in[test_index]
        results_ids = design_ids[test_index]
        netlists_filtered = netlist_files[test_index]

        svm_classifier = SVC(kernel='rbf')
        svm_classifier.fit(X_train, y_train)
        y_pred = svm_classifier.predict(X_test)
        print(classification_report(y_test, y_pred, zero_division=0))

        total_pred.extend(y_pred)
        total_test.extend(y_test)

    label_ids = ["toolA", "toolB", "toolC"]
    class_names = ["A", "B", "C"]
    # class_names = ["Tool A", "Tool B", "Tool C"]
    plt.rcParams['font.family'] = 'DeJavu Serif'
    plt.rcParams['font.serif'] = ['Times New Roman']
    avg_cm = confusion_matrix(total_test, total_pred, labels=label_ids)

    labelsize = 32 # 16 # 18
    cellsize = 32 # 32
    titlesize = 18 # 20

    print("\nAverage Confusion Matrix Across Folds:")
    print(avg_cm)

    # Save average confusion matrix to PDF
    disp = ConfusionMatrixDisplay(
        confusion_matrix=avg_cm,
        display_labels=class_names
    )

    fig, ax = plt.subplots(figsize=(6, 6))
    disp.plot(ax=ax, cmap="Blues", values_format="d", colorbar = False)

    # Axis label font sizes
    ax.set_xlabel("Predicted Tool", fontsize=labelsize)
    ax.set_ylabel("True Tool", fontsize=labelsize)

    # Tick label font sizes
    ax.tick_params(axis='both', labelsize=labelsize)

    # Numbers inside squares
    for text in disp.text_.ravel():
        text.set_fontsize(cellsize)

    plt.title("Confusion Matrix Across Folds", fontsize=titlesize)
    plt.tight_layout()
    plt.savefig("baseline_confusion_matrix.pdf", format="pdf", bbox_inches="tight")
    plt.close()     

def main():
    parser = argparse.ArgumentParser(description="Encode netlists as hypervectors and classify synthesis tools.")
    parser.add_argument(
        "--extract-all-gates",
        action="store_true",
        help="Scan all netlists to extract master gate types. By default, gates are loaded from a file."
    )
    parser.add_argument(
        "--check-for-hierarchy",
        action="store_true",
        help="Enable strict hierarchy checking during gate extraction. By default, a faster, less strict method is used."
    )
    parser.add_argument(
        "--save-data",
        action="store_true",
        help="Write the gate count data into a file"
    )
    parser.add_argument(
        "--load-data",
        default="-1",
        help = "Load pre-computed data from the specified file"
    )
    args = parser.parse_args()

    global GATE_TYPES, IM
    
    GATE_FILE_PATH = "../tool/cell_areas.txt"
    
    # Load the primary gate list from the file. This is now the default
    file_gates = load_gates_from_file(GATE_FILE_PATH)
    if not file_gates:
        print("Halting script because the primary gate list could not be loaded.")
        return

    # If the user wants to scan, we'll use the scanned list and compare it to the file list
    if args.extract_all_gates:
        GATE_TYPES = extract_all_asap7_gates(NETLIST_DIR)
        
        print("\n--- Gate List Comparison ---")
        file_set = set(file_gates)
        scanned_set = set(GATE_TYPES)

        only_in_scanned = sorted(list(scanned_set - file_set))
        only_in_file = sorted(list(file_set - scanned_set))

        if not only_in_scanned and not only_in_file:
            print("✓ The scanned gate list is identical to the list from the file.")
        else:
            if only_in_scanned:
                print(f"✗ Gates found in netlists but NOT in the file list ({len(only_in_scanned)} new gates):")
                for gate in only_in_scanned:
                    print(f"  - {gate}")
            if only_in_file:
                print(f"✗ Gates in the file list but NOT found in netlists ({len(only_in_file)} missing gates):")
                for gate in only_in_file:
                    print(f"  - {gate}")
        print("----------------------------\n")
        print("Using the newly scanned master gate types.")
        
    else:
        # Default behavior: use the gates loaded from the file.
        GATE_TYPES = file_gates
        print(f"✓ Successfully loaded {len(GATE_TYPES)} gate types. Using these as master gate types.")

    # Step 2: Random hypervectors per gate
    IM = {gate: np.random.choice([0, 1], size=(DIM,), replace=True) for gate in GATE_TYPES}
    print(f"Generated {len(IM)} hypervectors for gate types.")

    # Step 3: Load and encode netlists
    X = []
    y_tool, y_age, y_speed = [], [], []

    # Load netlist features from data 
    if (args.load_data != "-1"):
        X = np.load(f"{GC_DIR}/gate_counts.npy")
        y_tool = np.load(f"{GC_DIR}/tool.npy")
        y_age = np.load(f"{GC_DIR}/age.npy")
        y_speed = np.load(f"{GC_DIR}/speed.npy")
    # Or load netlists from file and then extract features in this script
    else:
        print("\nLoading and encoding netlists...")
        netlist_files = [f for f in os.listdir(NETLIST_DIR) if f.endswith(".v.gz")]

        for i, fname in enumerate(netlist_files):
            label = parse_filename(fname)
            if not label:
                print(f"Skipping {fname}: filename does not match expected pattern.")
                continue
            path = os.path.join(NETLIST_DIR, fname)
            print(f"[{i+1}/{len(netlist_files)}] Processing {fname}")
            try:
                # Pass the hierarchy check flag to extract_gates
                gates = extract_gates(path, check_hierarchy_strict=args.check_for_hierarchy)
                print(gates)
                if gates:
                    # vec = encode_netlist(gates)
                    # X.append(vec)
                    X.append(gates)
                    y_tool.append(label["tool"])
                    y_age.append(label["age"])
                    y_speed.append(label["speed"])
                else:
                    print(f"  ✗ No ASAP7 gates found in {fname}.")
            except Exception as e:
                print(f"  ✗ Failed to process {fname}: {e}")

        X = np.array(X)

        if (args.save_data):
            # Setup the filenames that the data will be saved into 
            gcs_filename = f"{GC_DIR}/gate_counts.npy"
            tool_filename = f"{GC_DIR}/tool.npy"
            age_filename = f"{GC_DIR}/age.npy"
            speed_filename = f"{GC_DIR}/speed.npy"
            
            # Save them into .npy files. Have to convert the lists into np.array so we can save the "list of lists" properly 
            np.save(gcs_filename, np.array(X))
            np.save(tool_filename, np.array(y_tool))
            np.save(age_filename, np.array(y_age))
            np.save(speed_filename, np.array(y_speed))

        print(f"\n✓ Processed {len(X)} netlists.\n")

    # Step 4: Train and evaluate model
    if len(X) > 0:
        files_with_dir = []
        netlist_to_id = {}

        # Devise ids for ensuring that data for the same designs are grouped together during the train-test split
        netlist_files = [f for f in os.listdir(NETLIST_DIR) if f.endswith(".v.gz")]

        print(len(netlist_files))
        print(np.shape(X))
        print(np.shape(y_tool))

        design_ids = []
        id_to_netlist = {}
        designs_so_far = {}
        design_counter = 0
        old_design_name = ""
        new_design_name = ""
        
        # Loop over netlists and update the id when a new design name appears, while ensuring that netlists of the same design get the same number ID
        for fname in netlist_files:
            path = os.path.join(NETLIST_DIR, fname)
            files_with_dir.append(path)

            label = parse_filename(fname)
            design_name = label["design"]
            tool = label["tool"]

            if design_name not in designs_so_far:
                id_to_netlist[design_counter] = design_name
                design_counter = design_counter + 1
                designs_so_far[design_name] = design_counter
            
            design_ids.append(designs_so_far[design_name])

        train_and_evaluate(X, y_tool, "tool (all)", design_ids, netlist_files)
        # train_and_evaluate(X, y_age, "age")
        # train_and_evaluate(X, y_speed, "speed")

        # # Filter helpers
        # def filter_and_classify(description, filter_fn):
        #     indices = [i for i in range(len(y_tool)) if filter_fn(i)]
        #     if not indices:
        #         print(f"\n=== CLASSIFICATION: tool ({description}) ===")
        #         print("  ✗ No data for this filter.")
        #         return
        #     X_sub = X[indices]
        #     y_sub = [y_tool[i] for i in indices]
        #     train_and_evaluate(X_sub, y_sub, f"tool ({description})")

        # # Confounding variable tests
        # filter_and_classify("age = old", lambda i: y_age[i] == "old")
        # filter_and_classify("age = new", lambda i: y_age[i] == "new")
        # filter_and_classify("speed = fast", lambda i: y_speed[i] == "fast")
        # filter_and_classify("speed = slow", lambda i: y_speed[i] == "slow")
        # filter_and_classify("age = old ∧ speed = fast", lambda i: y_age[i] == "old" and y_speed[i] == "fast")
        # filter_and_classify("age = new ∧ speed = fast", lambda i: y_age[i] == "new" and y_speed[i] == "fast")
        # filter_and_classify("age = old ∧ speed = slow", lambda i: y_age[i] == "old" and y_speed[i] == "slow")
        # filter_and_classify("age = new ∧ speed = slow", lambda i: y_age[i] == "new" and y_speed[i] == "slow")
    else:
        print("No data was successfully processed. Halting before training.")

if __name__ == "__main__":
    main()
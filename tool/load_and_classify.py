import os
import gzip
import re
import time
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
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
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import matplotlib.ticker as mticker
import statistics

# ---- Config ----
NETLIST_DIR = "../blinded_netlists"
DIM = 2048 # 10000  # hypervector size
depth = 4 # 6 # Neighborhood size in DFS
HV_DIR = "hypervectors"   
rnd_seed = 42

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
    'table', 'endtable', 'defparam', 'strength', 'small', 'medium', 'large' }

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

# Taken from generate_stats.py, used to plot the 3D scatter
def parse_netlist(filepath):
    gate_count = 0    
    instance_pattern = re.compile(r"^\s*(\w+)(?=\s|$)")

    with gzip.open(filepath, 'rt', errors='ignore') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(('//', 'module', 'endmodule', 'input', 'output', 'wire')):
                continue

            match = instance_pattern.match(line)
            if match:
                cell_type = match.group(1)
                cell_type = cell_type.strip()
                
                if cell_type in DEFAULT_ASAP7_GATE_TYPES:
                    gate_count += 1
    return gate_count

# Modified versions of function from compare_stats.py
# Parse the gate count from the netlist stats txt file
def process_line(line):    
    components = line.strip().split("|")
    components = components[1:len(components) - 1]
    
    for component in components:
        component = component.strip()
    
    if (len(components) < 7):
        return None

    design, tool, age, speed, gates, flops, area = components
    return {
            "design": design,
            "tool": tool,
            "age": age,
            "speed": speed,
            "gates": gates,
            "flops": flops 
        }

# New XOR-based classification function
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
        prototypes[label] = vector / vector.max() 

    print(prototypes)
    # Classify test samples using XOR (Hamming distance)
    y_pred = []
    for test_vec in X_test:
        max_sim = float('-inf')
        # min_distance = float('inf')
        best_label = None
        
        # Find prototype with greatest cosine similarity
        # for proto, label in zip(X_train, y_train):
        for label, proto in prototypes.items():
            cos_sim = np.dot(test_vec, proto) / (norm(test_vec) * norm(proto))
            
            if cos_sim > max_sim:
                max_sim = cos_sim
                best_label = label       
        
        y_pred.append(best_label)
    
    return np.array(y_pred)

# Print classification report and list of misclassifications 
def classify_report(y_test, y_pred, netlists_filtered):
    print(classification_report(y_test, y_pred, zero_division=0))
    print("\nMisclassification Results:")
    for j, pred in enumerate(y_pred):
        missed_netlists = []
        if (not pred == y_test[j]):
            print(f"{j} {pred} {y_test[j]} {netlists_filtered[j]}")
            # print(f"{i} {pred} {y_test[i]} {id_to_design_name[results_ids[i]]}")

# Modified training and evaluation function
def train_and_evaluate(X_in, y_in, X_in2, y_in2, label_name, design_ids, id_to_design_name, netlist_files, oversample_model, kfold, avg_kfold):
    design_ids = np.array(design_ids)
    netlist_files = np.array(netlist_files)
    


    mask = np.isnan(X_in).all(axis=1)
    X_in[mask] = 0.01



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

    # When a pair of X and y are specified, that means we should train with one set and then test on the other set 
    if (X_in2 is not None and y_in2 is not None):
        X_train = X_in
        y_train = y_in
        X_test = X_in2
        y_test = y_in2

        # Train model and classify test data on it
        y_pred = hd_xor_classifier(X_train, y_train, X_test)
        classify_report(y_test, y_pred, netlist_files)

    # Otherwise, do 5 fold cross validation if it's enabled
    elif (kfold == True):
        gkf = GroupKFold(n_splits=5)

        total_pred = []
        total_test = []
        total_filtered = []


        # Organize correct/incorrect netlists and store their characteristics
        corrects = []
        incorrects = []
        c_toolages = []
        i_toolages = []
        c_gatecounts = []
        i_gatecounts = []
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

            # Train model and classify test data on it 
            y_pred = hd_xor_classifier(X_train, y_train, X_test)
            
            total_pred.extend(y_pred)
            total_test.extend(y_test)
            total_filtered.extend(netlists_filtered)
            
            if (avg_kfold == False):
                classify_report(y_test, y_pred, netlists_filtered)
            # # Average the results by just appending results of each fold into a mega list
            # else:
            #     total_pred.extend(y_pred)
            #     total_test.extend(y_test)
            #     total_filtered.extend(netlists_filtered)
                
            # One-time use code for generating the 3D scatter plot of misclassifications
            # Pick inaccurate fold for both star and bidirectional encoding (87% F1 score)
            # bidirectional: i == 0
            # star: i == 1

            # Read the netlist stats file and get gate counts from there so we don't have to manually recount them from file
            stats_lines = open(f"{NETLIST_DIR}//README.md").readlines()
            map_design_to_gate_count = {}

            line_counter = 0
            started_reading_table = False
            for k, line in enumerate(stats_lines):
                # Skip all lines until we reach the beginning of the table
                if not line[0] == "|":
                    continue
                # Skip the header of the table 
                elif started_reading_table == False:
                    started_reading_table = True
                    continue

                read_line = process_line(line)
                if read_line:
                    map_design_to_gate_count[f"{read_line['design'].strip()}{read_line['tool'].strip()}{read_line['age'].strip()}"] = read_line["gates"].strip()
 
            # if i == -1:
            # if i == 1: 
            if i > -1:
                map_toolage_to_id = {
                    "toolAold":1.0,
                    "toolAnew":2.0,
                    "toolBold":3.0,
                    "toolBnew":4.0,
                    "toolCnew":5.0 }

                # Sort netlist predictions into correct/incorrect and store associated netlist characteristics
                for j, pred in enumerate(y_pred):
                    # Translate classification correctness as well as tool-age combination into axis numbers
                    label = parse_filename(netlists_filtered[j])
                    design = label["design"]
                    age = label["age"]
                    tool = label["tool"]
                    toolage = f"{tool}{age}"
                    toolage_num = map_toolage_to_id[toolage]

                    # Save gate count
                    gate_count = map_design_to_gate_count[f"{design}{toolage}"]

                    # Introduce jitter value so the points are more clearly seen                    
                    jitter_value = (random.random() - 0.5) * 0.1
                    jitter_value2 = (random.random() - 0.5) * 0.3
                    if not pred == y_test[j]:
                        incorrects.append(1.0 + jitter_value)
                        i_toolages.append(toolage_num + jitter_value2) # (random.random() - 0.5) * 1
                        i_gatecounts.append(float(gate_count))
                    else:
                        corrects.append(0.0 + jitter_value)
                        c_toolages.append(toolage_num + jitter_value2)
                        c_gatecounts.append(float(gate_count))

            if i == 4:
                # Make the 3D scatter plot
                label_fontsize = 25 # 20
                tick_fontsize = 25 # 12

                plt.rcParams['font.family'] = 'DeJavu Serif' #'DeJavu Serif'
                plt.rcParams['font.serif'] = ['Times New Roman']
                plt.rcParams['mathtext.fontset'] = 'stix'
                fig = plt.figure(constrained_layout=True, figsize=(10, 9)) # 9, 8
                ax = fig.add_subplot(111, projection='3d')                

                # ax.set_zscale('log')

                ax.scatter3D(i_toolages, incorrects, np.log10(i_gatecounts), color='red', marker='o')
                ax.scatter3D(c_toolages, corrects, np.log10(c_gatecounts), color='blue', marker='o')

                ax.set_xticks([1, 2, 3, 4, 5])
                ax.set_xticklabels(["A Old", "A New", "B Old", "B New", "C New"])
                # ax.set_xticklabels(["Tool A Old", "Tool A New", "Tool B Old", "Tool B New", "Tool C New"]) #, fontsize=tick_fontsize) #, fontweight='bold')
                ax.set_xlim(0.5, 6)
                ax.set_yticks([0, 1])
                ax.set_yticklabels(["Correct", "Incorrect"]) #, fontsize=tick_fontsize) #, fontweight='bold')
                ax.set_zlim(0.5,6)
                ax.tick_params(axis='x', which='major', labelsize=tick_fontsize, pad=6)
                ax.tick_params(axis='y', which='major', labelsize=tick_fontsize, pad=6)
                ax.tick_params(axis='z', which='major', labelsize=tick_fontsize, pad=8)

                ax.set_xlabel("Tool and Age", fontsize=label_fontsize, labelpad=38)
                ax.set_ylabel("Prediction", fontsize=label_fontsize, labelpad=38) # Prediction Outcome
                ax.set_zlabel("Gate Count", fontsize=label_fontsize, labelpad=15)
                # ax.tick_params(axis='both', which='major', labelsize=tick_fontsize)

                # ax.set_xlabel("Tool and Age", fontsize = label_fontsize, labelpad = 20) #, fontweight = 'bold')
                # ax.set_ylabel("Prediction Outcome", fontsize = label_fontsize, labelpad = 12) #, fontweight = 'bold')
                # ax.set_zlabel("Gate Count", fontsize = label_fontsize) #, fontweight = 'bold')

                # Logarithmic labeling from https://stackoverflow.com/questions/3909794/plotting-mplot3d-axes3d-xyz-surface-plot-with-log-scale
                # My axis should display 10⁻¹ but you can switch to e-notation 1.00e+01
                def log_tick_formatter(val, pos=None):
                    return f"$10^{{{int(val)}}}$"  # remove int() if you don't use MaxNLocator
                    # return f"{10**val:.2e}"      # e-Notation
                ax.zaxis.set_major_formatter(mticker.FuncFormatter(log_tick_formatter))
                ax.zaxis.set_major_locator(mticker.MaxNLocator(integer=True))
                
                legend_labels = ["Tool A", "Tool B", "Tool C"]
                # plt.legend(legend_labels, prop={'weight': 'bold', 'size': tick_fontsize}, loc='lower right') #, bbox_to_anchor=(1.02, 1), borderaxespad=0)

                ymin, ymax = ax.get_ylim3d()
                zmin, zmax = ax.get_zlim3d()

                # Use existing ticks so the fake grid matches the real one
                xticks = ax.get_xticks()
                zticks = ax.get_zticks()

                # Horizontal "rings" at each z tick (parallel to y-axis)
                for p, z in enumerate(zticks):
                    if p == 0: 
                        continue
                    ax.plot(
                        [0.5, 6],   # x fixed at the front plane
                        [1, 1],       # span y
                        [z,      z],          # fixed z
                        linestyle='--',
                        linewidth=0.7,
                        color='0.4',
                        zorder=0,
                    )

                # Vertical lines for each y tick (parallel to z-axis)
                for x in xticks:
                    ax.plot(
                        [x, x],   # x fixed at front plane
                        [1, 1],          # fixed y
                        [zmin,   zmax],       # span z
                        linestyle='--',
                        linewidth=0.7,
                        color='0.4',
                        zorder=0,
                    )
                
                # Final touches
                ax.view_init(azim=45)
                # ax.view_init(elev=30, azim=45)  # Set isometric view
                ax.set_proj_type('ortho')
                ax.grid(True)
                # plt.tight_layout() 
                plt.savefig("3DScatter.pdf", format="pdf", bbox_inches='tight')      
                # plt.show()

                # print(sum(i_gatecounts) / len(i_gatecounts))
                # print(statistics.median(i_gatecounts))
                smallgatecounts = [value for value in i_gatecounts if value <= 1000]
                # print(smallgatecounts)
                print(len(smallgatecounts))
                print(len(i_gatecounts))

                all_gatecounts = []
                all_gatecounts.extend(i_gatecounts)
                all_gatecounts.extend(c_gatecounts)
                smallgatecounts = [value for value in all_gatecounts if value <= 1000]
                # print(smallgatecounts)
                print(len(smallgatecounts))
                print(len(all_gatecounts))

        
        if (avg_kfold == True):
            classify_report(total_test, total_pred, total_filtered)
        # Show confusion matrix for tool classification
        else:
            label_ids = ["toolA", "toolB", "toolC"]
            class_names = ["A", "B", "C"]
            # class_names = ["Tool A", "Tool B", "Tool C"]
            # plt.rcParams['font.family'] = 'DeJavu Serif'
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
            plt.savefig("hdc_confusion_matrix.pdf", format="pdf", bbox_inches="tight")
            plt.close()
            

    # Final option:
    # Train test split that groups netlists of the same design in either train or test, ensuring that they aren't divided between the two 
    else:        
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

            # Create synthetic data if enabled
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

                # Source links for methods of oversampling:
                # https://www.geeksforgeeks.org/machine-learning/how-to-handle-imbalanced-classes-in-machine-learning/
                # https://www.geeksforgeeks.org/machine-learning/smote-for-imbalanced-classification-with-python/#adasyn-adaptive-synthetic-sampling-approach

            # XOR-based classification instead of logistic regression
            y_pred = hd_xor_classifier(X_train, y_train, X_test)
            classify_report(y_test, y_pred, netlists_filtered)

        except ValueError as e:
            print(f"  ✗ Error during train/test split for {label_name}: {e}")
            return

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
        "--load-hv",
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
        "--test-dir",
        default = "",
        help = ""
    )
    args = parser.parse_args()

    oversample_model = "-1"

    global GATE_TYPES, IM, DIM

    do_kfold = args.kfold
    DIM = int(args.dim)

    print(f"Reading {NETLIST_DIR} using hypervector dimension {DIM}") # with depth {depth}")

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
    # Don't binarize the IM
    np.random.seed(rnd_seed)

    # Step 3: Load and encode netlists
    X = []
    y_tool, y_age, y_speed = [], [], []
    # Load netlist hypervectors from file 
    load_hypervectors = args.load_hv
    if (not load_hypervectors == "-1"):
        X = np.load(f"{HV_DIR}/{load_hypervectors}_hypervector.npy")
        y_tool = np.load(f"{HV_DIR}/{load_hypervectors}_tool.npy")
        y_age = np.load(f"{HV_DIR}/{load_hypervectors}_age.npy")
        y_speed = np.load(f"{HV_DIR}/{load_hypervectors}_speed.npy")
    # Or load netlists from file and then encode them in this script
    else:
        raise ValueError("The hypervector number must be specified so the program knows which dataset to load.")

    # Step 4: Train and evaluate model
    if len(X) > 0:
        files_with_dir = []
        netlist_to_id = {}

        # Devise ids for ensuring that data for the same designs are grouped together during the train-test split
        netlist_files = [f for f in sorted(os.listdir(NETLIST_DIR)) if f.endswith(".v.gz")]

        # netlist_files = netlist_files[:866]
        # X = X[:866,]
        # y_tool = y_tool[:866]
        # y_age = y_age[:866]
        # y_speed = y_speed[:866]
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

        # Fundamental classification tasks
        train_and_evaluate(X, y_tool, None, None, "tool (all)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, False)
        do_kfold = False
        train_and_evaluate(X, y_age, None, None, "age", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)
        train_and_evaluate(X, y_speed, None, None, "speed", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)

        # Extra classification that tests out different filtering conditions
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
                train_and_evaluate(X_sub, y_sub, None, None, f"tool ({description})", design_ids_sub, id_to_netlist, netlist_files_sub, oversample_model, do_kfold, True)

            # Confounding variable tests
            filter_and_classify("age = old", lambda i: y_age[i] == "old" and not y_tool[i] == "toolC")
            filter_and_classify("age = new", lambda i: y_age[i] == "new" and not y_tool[i] == "toolC")
            filter_and_classify("speed = fast", lambda i: y_speed[i] == "fast")
            filter_and_classify("speed = slow", lambda i: y_speed[i] == "slow")
            filter_and_classify("age = old ∧ speed = fast", lambda i: y_age[i] == "old" and y_speed[i] == "fast" and not y_tool[i] == "toolC")
            filter_and_classify("age = new ∧ speed = fast", lambda i: y_age[i] == "new" and y_speed[i] == "fast" and not y_tool[i] == "toolC")
            filter_and_classify("age = old ∧ speed = slow", lambda i: y_age[i] == "old" and y_speed[i] == "slow" and not y_tool[i] == "toolC")
            filter_and_classify("age = new ∧ speed = slow", lambda i: y_age[i] == "new" and y_speed[i] == "slow" and not y_tool[i] == "toolC")

            # # Tool classification for the selected number of biggest designs
            # sorted_list = sorted(files_with_dir, key=os.path.getsize, reverse=True)
            # design_count = 0
            # old_design = ""
            # new_design = ""
            # biggest_designs = {}
            # num_biggest_designs = 50
            # i = 0
            # dir_index = len(NETLIST_DIR)
            # while design_count < num_biggest_designs:
            #     label = parse_filename(sorted_list[i])

            #     design_name = label["design"]
            #     if (old_design == ""):
            #         old_design = design_name
            #     new_design = design_name
            #     reduced_filename = sorted_list[i][dir_index+1:]
            #     biggest_designs[reduced_filename] = ""
            #     if (not old_design == new_design):
            #         old_design = new_design
            #         design_count = design_count + 1
            #     i = i + 1
                
            # # print(biggest_designs.items())
            # filter_and_classify(f"{num_biggest_designs} biggest designs (tool)", lambda i: netlist_files[i] in biggest_designs)

            # def filter_and_classify_age(description, filter_fn):
            #     indices = [i for i in range(len(y_tool)) if filter_fn(i)]
            #     if not indices:
            #         print(f"\n=== CLASSIFICATION: tool ({description}) ===")
            #         print("  ✗ No data for this filter.")
            #         return
            #     X_sub = X[indices]
            #     y_sub = np.array([y_age[i] for i in indices])
            #     design_ids_sub = np.array([design_ids[i] for i in indices])
            #     netlist_files_sub = np.array([netlist_files[i] for i in indices])
            #     train_and_evaluate(X_sub, y_sub, None, None, f"tool ({description})", design_ids_sub, id_to_netlist, netlist_files_sub, oversample_model, do_kfold, True)

            # filter_and_classify_age(f"{num_biggest_designs} biggest designs (age)", lambda i: netlist_files[i] in biggest_designs)

        # Classificatiom with synthetic data generation methods
        if (args.oversample):
            oversample_model = "SMOTE"
            train_and_evaluate(X, y_tool, None, None, "tool (all) (SMOTE)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)
            oversample_model = "ADASYN"
            train_and_evaluate(X, y_tool, None, None, "tool (all) (ADASYN)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)
            oversample_model = "SMOTEENN"
            train_and_evaluate(X, y_tool, None, None, "tool (all) (SMOTEENN)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)
            oversample_model = "SMOTETomek"
            train_and_evaluate(X, y_tool, None, None, "tool (all) (SMOTETomek)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)
            oversample_model = "BorderlineSMOTE"
            train_and_evaluate(X, y_tool, None, None, "tool (all) (BorderlineSMOTE)", design_ids, id_to_netlist, netlist_files, oversample_model, do_kfold, True)

        # Ablation classification with different tool ages and speeds
        def filter_and_classify_two_groups(description, filter_fn1, filter_fn2):
            indices1 = [i for i in range(len(y_tool)) if filter_fn1(i)]
            indices2 = [i for i in range(len(y_tool)) if filter_fn2(i)]
            
            X_sub1 = X[indices1]
            y_sub1 = np.array([y_tool[i] for i in indices1])
            X_sub2 = X[indices2]
            y_sub2 = np.array([y_tool[i] for i in indices2])

            design_ids_sub1 = np.array([design_ids[i] for i in indices1])
            netlist_files_sub1 = np.array([netlist_files[i] for i in indices1])
            design_ids_sub2 = np.array([design_ids[i] for i in indices2])
            netlist_files_sub2 = np.array([netlist_files[i] for i in indices2])

            design_ids_sub = []
            design_ids_sub.extend(design_ids_sub1)
            design_ids_sub.extend(design_ids_sub2)
            netlist_files_sub = []
            netlist_files_sub.extend(netlist_files_sub1)
            netlist_files_sub.extend(netlist_files_sub2)

            train_and_evaluate(X_sub1, y_sub1, X_sub2, y_sub2, f"tool ({description})", design_ids_sub, id_to_netlist, netlist_files_sub2, oversample_model, do_kfold, True)

        filter_and_classify_two_groups("Train = Old, Test = New", lambda i: y_age[i] == "old" and not y_tool[i] == "toolC", lambda i: y_age[i] == "new" and not y_tool[i] == "toolC")
        filter_and_classify_two_groups("Train = New, Test = Old", lambda i: y_age[i] == "new" and not y_tool[i] == "toolC", lambda i: y_age[i] == "old" and not y_tool[i] == "toolC")
        filter_and_classify_two_groups("Train = Slow, Test = Fast", lambda i: y_speed[i] == "slow", lambda i: y_speed[i] == "fast")
        filter_and_classify_two_groups("Train = Fast, Test = Slow", lambda i: y_speed[i] == "fast", lambda i: y_speed[i] == "slow")

    else:
        print("No data was successfully processed. Halting before training.")

if __name__ == "__main__":
    main()
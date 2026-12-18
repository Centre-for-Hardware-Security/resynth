import os
import gzip
import re
import time
import numpy as np
import argparse 
import random
from fsed.fsed import Fsed

# https://stackoverflow.com/questions/6116978/how-to-replace-multiple-substrings-of-a-string
# https://stackoverflow.com/questions/15175142/how-can-i-do-multiple-substitutions-using-regex

# Ensure that found net names do not overlap with the Verilog keywords 
verilog_keywords = ['wire', 'reg', 'input', 'output', 'module']
verilog_keyword_max_len = 6 # Longest keyword is 6 characters long

# Deprecated regex for getting the instance name from an entire string (that had brackets, numbers, and slashes)
instance_regex = re.compile(r'[A-Za-z_]\w*')

# Regex to capture: 1. Gate Type, 2. Gate Name, 3. Port Connections
# (From convert_netlist.py)
gnn_pattern = re.compile(r'^\s*([a-zA-Z0-9_]+)\s+([a-zA-Z0-9_\[\]]+)\s*\((.*?)\);', re.MULTILINE | re.DOTALL)

# Can capture instances that have brackets at the end (aka flip flops and wires)
netlist_regex = re.compile(r"""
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

# Regex to capture possible text that appears after the bracket indices of an instance/gate name
instance_regex = re.compile(r"""
    ^(?P<before>[^\[]+)                 # everything up to the first '['
    (?P<indices>(?:\[\d+(?::\d+)?\])+)? # one or more [N] or [M:N] blocks (optional)
    (?P<after>.*)$    
    """, re.VERBOSE)

# Regex to capture individual port connections from the connection string
port_regex = re.compile(r'\.(\w+)\s*\((?![^)]*\')(.*?)(?:\s*\[\d+\]\s*)*\)', re.DOTALL)

# Regex to capture the parentheses block in a module declaration
module_port_regex = re.compile(r"module\s+\w+\s*(\([^;]*\))", re.S)

netlist_filepath = "../netlists"
save_filepath = "../blinded_netlists"
# save_filepath = "results"

is_debug_on = False

# https://stackoverflow.com/questions/18645654/fast-multiple-search-and-replace-in-python

"""Extracts the base design name from a filename."""
# (From convert_netlist.py)
def get_design_from_filename(filename):
    return filename.split('.')[0]

# Only print the specified message if debug mode is on 
def debug_print(debug_var, message):
    if (debug_var):
        print(message)

# Parse filename to extract design, tool, age, and speed. Modified original parse_filename function to return all of those elements combined
# (From model.py)
def get_base_filename(fname, combine_groups):
    match = re.match(r"(.*)\.(tool\w+)\.(old|new)\.(fast|slow)", fname)
    if match:
        if combine_groups:
            return f"{match.group(1)}.{match.group(2)}.{match.group(3)}.{match.group(4)}"
        else:
            return {
            "design": match.group(1),
            "tool": match.group(2),
            "age": match.group(3),
            "speed": match.group(4)
            }
    else:
        return None

# Script taken from the a Stack Overflow answer I found: 
# https://gist.github.com/bgusach/a967e0587d6e01e889fd1d776c5f3729
# Replace specified strings from a dictionary, in a single pass 
"""
    Given a string and a replacement map, it returns the replaced string.
    :param str string: string to execute replacements on
    :param dict replacements: replacement dictionary {value to find: value to replace}
    :param bool ignore_case: whether the match should be case insensitive
    :rtype: str
    """
def multireplace(string, replacements, ignore_case=False):    
    if not replacements:
        # Edge case that'd produce a funny regex and cause a KeyError
        return string
    
    # If case insensitive, we need to normalize the old string so that later a replacement
    # can be found. For instance with {"HEY": "lol"} we should match and find a replacement for "hey",
    # "HEY", "hEy", etc.
    if ignore_case:
        def normalize_old(s):
            return s.lower()

        re_mode = re.IGNORECASE

    else:
        def normalize_old(s):
            return s

        re_mode = 0

    replacements = {normalize_old(key): val for key, val in replacements.items()}
    
    # Place longer ones first to keep shorter substrings from matching where the longer ones should take place
    # For instance given the replacements {'ab': 'AB', 'abc': 'ABC'} against the string 'hey abc', it should produce
    # 'hey ABC' and not 'hey ABc'
    rep_sorted = sorted(replacements, key=len, reverse=True)
    rep_escaped = map(re.escape, rep_sorted)
    
    # Create a big OR regex that matches any of the substrings to replace
    pattern = re.compile("|".join(rep_escaped), re_mode)
    
    # For each match, look up the new string in the replacements, being the key the normalized old string
    return pattern.sub(lambda match: replacements[normalize_old(match.group(0))], string)

# ---------------------------------------------------------------------------------------------------------------
# Second blinding pass: blind every identifier that the first (Fsed) pass left unblinded
#
# The first pass only learns names from gate instances and their .PIN(net) connections, and its substring
# replacement has no left word boundary. That leaves behind (a) nets that only appear in wire/tri declarations,
# assign statements or the module port list (e.g. unused wires, ports driven by an assign), (b) partially
# replaced names such as "Fnet10010952" (from "FS") or "\gate10018271[0]/U4", and (c) a few escaped names that
# span lines. This pass tokenizes the netlist (escaped identifiers, constants, .PIN names, comments) and renames
# whole tokens only, so already blinded names (gateNNNNNNNN / netNNNNNNNN), cell types, pin names, keywords,
# the module name, comments and all whitespace/formatting are left exactly as they were.
# ---------------------------------------------------------------------------------------------------------------
verilog_statement_keywords = {"module", "endmodule", "input", "output", "inout", "wire", "tri", "wand", "wor",
                              "reg", "assign", "supply0", "supply1", "signed"}

blind_token_regex = re.compile(r"""
      (?P<comment>//[^\n]*|/\*.*?\*/)                          # comments are copied unchanged
    | (?P<escaped>\\\S+)                                       # escaped identifier (ends at whitespace)
    | (?P<const>(?:\d+)?'[sS]?[bBoOdDhH][0-9a-fA-FxXzZ_?]+)    # sized/unsized constants such as 1'b0
    | (?P<pin>\.[A-Za-z_][\w$]*)                               # .PIN names of cell ports
    | (?P<ident>[A-Za-z_][\w$]*)                               # simple identifier
    | (?P<number>\d+)                                          # bit indices, widths
    | (?P<semi>;)
""", re.VERBOSE | re.DOTALL)

# Names produced by the first pass (ids start at first_blinded_id = 10000000, so they have 8+ digits)
already_blinded_regex = re.compile(r"^\\?(?:gate|net)\d{8,}(?:\[\d+(?::\d+)?\])*$")
blinded_id_regex = re.compile(r"(?:gate|net)(\d{8,})")
# Escaped identifier split into base name, bit indices and anything after the indices
escaped_parts_regex = re.compile(r"^(?P<base>\\[^\[]+)(?P<indices>(?:\[\d+(?::\d+)?\])*)(?P<after>.*)$", re.S)

def blind_remaining_names(text, known_names=None):
    """Return (blinded_text, number_of_renamed_names). Renames whole identifier tokens only.

    known_names: optional first-pass dictionary (gate_names from build_first_pass_names, original -> blinded).
    A leftover name that the first pass had already assigned a blinded name to (but Fsed missed some of its
    occurrences) gets that same name, so the net is not split into two names. Other leftovers get new ids.
    """
    known_names = known_names or {}
    ids = [int(x) for x in blinded_id_regex.findall(text)]
    next_id = (max(ids) + 1) if ids else 10000000
    mapping = {}   # original token (or escaped base name) -> blinded name
    out = []
    pos = 0
    at_statement_start = True   # next identifier is a keyword or a cell type
    expect_instance = False     # next identifier is an instance name (follows the cell type)
    expect_module_name = False  # next identifier is the module name (kept, as in the first pass)

    def new_name(key, is_gate, alt_key=None):
        nonlocal next_id
        if key not in mapping:
            known = known_names.get(key)
            if known is None and alt_key is not None:
                known = known_names.get(alt_key)
            if known is not None:
                mapping[key] = known.lstrip("\\")
            else:
                mapping[key] = f"{'gate' if is_gate else 'net'}{next_id}"
                next_id += 1
        return mapping[key]

    for m in blind_token_regex.finditer(text):
        kind = m.lastgroup
        tok = m.group(0)
        out.append(text[pos:m.start()])
        pos = m.end()

        if kind == "semi":
            at_statement_start, expect_instance, expect_module_name = True, False, False
        elif kind in ("ident", "escaped"):
            if at_statement_start:
                # statement head: keyword or cell type (kept); a cell type is followed by the instance name
                at_statement_start = False
                expect_module_name = (tok == "module")
                expect_instance = tok not in verilog_statement_keywords
                if tok == "endmodule":
                    at_statement_start = True
            elif expect_module_name:
                expect_module_name = False
            else:
                is_gate = expect_instance
                expect_instance = False
                if kind == "ident":
                    if tok not in verilog_statement_keywords and not already_blinded_regex.match(tok):
                        tok = new_name(tok, is_gate)
                elif not already_blinded_regex.match(tok):
                    parts = escaped_parts_regex.match(tok)
                    if parts and not parts.group("after"):
                        # \name[3] -> \netN[3]: keep the bit index, like the first pass does
                        tok = "\\" + new_name(parts.group("base"), is_gate) + parts.group("indices")
                        # (the first pass keys nets on the base name \name, without the bit index)
                    else:
                        # text after the indices (e.g. \gate10018271[0]/U4): rename the whole token
                        tok = "\\" + new_name(tok, is_gate)
        out.append(tok)
    out.append(text[pos:])
    return "".join(out), len(mapping)

# Apply the second pass to one blinded netlist (gzip or plain), writing to output_path
def blind_remaining_names_in_file(input_path, output_path, known_names=None):
    opener = gzip.open if input_path.endswith(".gz") else open
    with opener(input_path, "rt") as f:
        text = f.read()
    new_text, n_new = blind_remaining_names(text, known_names)
    opener = gzip.open if output_path.endswith(".gz") else open
    with opener(output_path, "wt") as f:
        f.write(new_text)
    return n_new

# First blinding pass, name discovery: give every gate instance name and every net that appears in a
# .PIN(net) connection a blinded name. Returns gate_names (original -> blinded), replace_gates (the
# context-string replacements used by Fsed) and the number of statements matched.
# (Moved unchanged out of blind_netlist() so the second pass can reuse gate_names.)
def build_first_pass_names(read_content, first_blinded_id = 10000000):
    replace_gates = {}
    gate_names = {}
    gate_counter = 0
    line_count = 0
    # Get all of the pertinent gate information (logical function, name given by synthesis tool, names that are in the ports)
    # (Regex match processing code from convert_netlist.py)
    for match in netlist_regex.finditer(read_content):
        gate_type, gate_name, port_connections = match.groups()  

        # Skip module definitions like 'module avr_core(...);' (from convert_netlist.py)
        if gate_type == 'module':
            continue

        # If there's still text or numbers that appear after the bracket indices, handle them and make sure they are replaced by the random number we generated
        for instance_match in instance_regex.finditer(gate_name):
            instance_name, bracket_indices, post_bracket = instance_match.groups()
            key_name = "initialstring"
            value_name = "initialstring"

            if (gate_name not in gate_names):
                if (post_bracket):              
                    key_name = f"{instance_name}{bracket_indices}{post_bracket}"
                # Otherwise, simply replace the gate name 
                else:
                    key_name = f"{instance_name}"
                value_name =  f"gate{first_blinded_id + gate_counter}"

                if (instance_name[0] == "\\"):
                    value_name = f"\\{value_name}"

                gate_names[gate_name] = value_name
                replace_gates[f" {key_name} "] = f" {value_name} "
                replace_gates[f" {key_name}("] = f" {value_name}("
                replace_gates[f" {key_name}["] = f" {value_name}["

                gate_counter = gate_counter + 1


        # Add any unseen wires to the dictionary 
        for port_match in port_regex.finditer(port_connections):
            port_name, net_name = port_match.groups()   

            net_name = net_name.strip()
            if (net_name not in gate_names):
                value_name = f"net{first_blinded_id + gate_counter}"
                gate_names[net_name] = value_name             

                if (net_name[0] == "\\"):
                    value_name = f"\\{value_name}"

                replace_gates[f" {net_name} "] = f" {value_name} "
                replace_gates[f"{net_name})"] = f"{value_name})"
                replace_gates[f"{net_name} )"] = f"{value_name} )"
                replace_gates[f"{net_name}["] = f"{value_name}["
                replace_gates[f"{net_name},"] = f"{value_name},"
                replace_gates[f"{net_name} ,"] = f"{value_name} ,"
                replace_gates[f"{net_name};"] = f"{value_name};"
                replace_gates[f"({net_name} "] = f"({value_name} "
                    
                gate_counter = gate_counter + 1

        line_count = line_count + 1
    debug_print(is_debug_on, "Finished finding matches")
    return gate_names, replace_gates, line_count

# Rewrite the netlists to remove traces of synthesis tool
# netlist_directory - Folder that is searched for the netlists
# netlist_filename - If specified, script only runs on the specified file (not on any of the other files in the folder)
# blind_registers - If false, script ignores register and wire names (anything with arrays, really) 
def blind_netlist(netlist_directory, netlist_filename, blind_registers, create_wrapper, write_gzip):
    # If an individual filename is not specified, get all the files from directory param. Otherwise, ensure we only use that specified filename  
    if (netlist_filename == "-1"):
        # Get all files from netlist directory 
        # (From model.py)
        netlist_files = [f for f in os.listdir(netlist_directory) if f.endswith(".v.gz")]
    else:
        netlist_files = [ netlist_filename ]
        netlist_directory = ""
    # netlist_regex = STRICT_INSTANTIATION_PATTERN if blind_registers else gnn_pattern

    # Blinded names are numbered from this value upward (gate10000000, net10000001, ...)
    first_blinded_id = 10000000
                
    for file_name in netlist_files: # (Loop code from model.py)
        match_time_1 = time.time() 

        # Allocate space beforehand. 
        newLine = ""
        newLines = []

        # Store the blinded gate name for each corresponding gate instance
        replace_gates = {} # String cases 
        gate_names = {} # "True" gate names that we keep for reference 

        # Used to mark each blinded name 
        gate_counter = 0

        # Count the number of netlist lines that the tool found and blinded 
        line_count = 0
        
        # Create a dictionary where every possible gate name is related to an blinded name
        # Using this dictionary as a guide, replace every instance of a gate name with its blinded version 
        filepath = os.path.join(netlist_directory, file_name)

        # Extract parameters and create new filename   
        design_name = get_base_filename(os.path.basename(file_name), True)
        new_filename = f"{design_name}.obfuscated.v"
        new_filepath = f"{save_filepath}/{new_filename}" 
        if (write_gzip == True):
            new_filepath = f"{new_filepath}.gz"

        if os.path.exists(new_filepath):
            print(f"Skipping {new_filepath} because it already exists")
            continue

        with gzip.open(filepath, "rt") as f: # (Gzip code from model.py)            
            # Open and read the file into a String
            read_content = f.read()

            debug_print(is_debug_on, "Read file into string")

            debug_print(is_debug_on, "Finished sampling random array")

            gate_names, replace_gates, line_count = build_first_pass_names(read_content, first_blinded_id)

            # Go back to the beginning, to reread the netlist
            f.seek(0)

            primary_inputs_and_outputs = []
            module_def = []
            module_def_searching = True
            prev_first_word = ""
            # Search the first few lines and collect the inputs' and outputs' variable names
            for line in f:
                stripped_line = line.strip()
                # Skip blank lines 
                if (stripped_line == ""):
                    continue

                last_char = stripped_line[len(stripped_line) - 1]
                first_word = stripped_line[0:verilog_keyword_max_len - 3]
                first_word = first_word.strip()

                if (first_word == "inp" or first_word == "out" or first_word == "wir"):
                    prev_first_word = first_word

                # The module definition could be over multiple lines so keep searching until we hit the first line ending mark 
                if (module_def_searching):
                    module_def.append(line)
                    if (last_char == ';'):
                        module_def_searching = False
                    continue
                # Skip wires
                elif (first_word == "wir"):
                    continue
                # Stop reading when we encounter a gate (use all uppercase as the heuristic for now, since the netlists are using ASAP7)
                elif (first_word.isupper()):
                    break
                # Once the module definition has been stored, append the full sets of variable names for any inputs and outputs 
                elif (not prev_first_word == "wir"): # (first_word == "inp" or first_word == "out"):
                        primary_inputs_and_outputs.append(line)
                
                
        # Replace gate names with blinded version and write to file 
        design_name = ""
        with gzip.open(filepath, "rb") as f: # (Gzip code from model.py)  
            print(f"Line count: {line_count}")

            # Print duration of the first stage
            match_time_2 = time.time() - match_time_1
            debug_print(is_debug_on, f"Finished building database in {match_time_2} seconds")
            write_time_1 = time.time()

            # Call Fsed tool to find and replace gates with blinded names 
            ahcor_algo = Fsed()
            ahcor_algo.replace_gates(new_filepath, f, replace_gates, gate_names, 3, False, False, True, write_gzip)

            # Print duration of the second stage
            write_time = time.time() - write_time_1
            print(is_debug_on, f"Finished writing matches in {write_time} seconds")

        # Second pass: blind the names the first pass missed (see blind_remaining_names)
        n_new = blind_remaining_names_in_file(new_filepath, new_filepath, gate_names)
        print(f"Second pass blinded {n_new} remaining names")
        print(f"File written to {new_filepath}")

        if (create_wrapper == True):
            # Come up with the filename for the wrapper 
            design_module_name = get_base_filename(os.path.basename(file_name), False)["design"]
            wrapper_filename = f"wrapper_{design_name}.v"
            wrapper_filepath = f"{save_filepath}/{wrapper_filename}" 

            # Create the wrapper file
            with open(wrapper_filepath, 'w', encoding='utf-8') as f:
                f.write(f"module wrapper_{design_module_name}(")

                i = 0
                # Convert all of the input and output variable names into the module declaration for the wrapper
                for line in primary_inputs_and_outputs:
                    line = line.strip()
                    last_char = line[len(line) - 1]
                    # Replace semicolons with commas, as we're creating a list of the ports for the declaration
                    if (last_char == ';'):
                        replacement_char = ',' if (i < len(primary_inputs_and_outputs) - 1) else ' ' 
                        line = f"{line[0:len(line) - 1]}{replacement_char}\n"
                    f.write(line)
                    i = i + 1
                
                f.write(");")

                # Create the instance of the blinded module 
                module_str = "".join(module_def)
                module_str = module_str.strip()
                module_str_ports = module_port_regex.findall(module_str)
                f.write(f"\n{design_module_name} UUT {module_str_ports[0]};")

                f.write("\nendmodule")
        
            print(f"Wrapper file written to {wrapper_filepath}")

# Collect user arguments on command line and edit tool parameters 
def main():
    parser = argparse.ArgumentParser(description = "Blind the netlists by replacing all gate types with uniform names")

    parser.add_argument("--folderpath", default = f"{netlist_filepath}", help = "Load target netlists from this folder")

    parser.add_argument("--filename", default = "-1", help = "Specify this arg when you want to blind only one specific netlist")
    
    parser.add_argument("--blindregisters", default = "True", help = "Blind all registers or wires along with the gates")

    parser.add_argument("--wrapper", default = False, help = "Create a wrapper file that contains only the port connections and an instance of the blinded netlist")

    parser.add_argument("--gzip", default = True, help = "Save the blinded netlists into compressed gzip files")

    parser.add_argument("--output-folder", default = "../blinded_netlists", help = "Folder where the blinded netlists are written (created if missing)")

    parser.add_argument("--blind-remaining-only", action = "store_true", help = "Only run the second blinding pass on netlists that are already blinded (every .v/.v.gz in --folderpath, or --filename), writing the results to --output-folder")

    parser.add_argument("--original-folder", default = None, help = "With --blind-remaining-only: folder of the original (unblinded) netlists, <name>.v.gz for <name>.obfuscated.v.gz. Lets the second pass reuse the first-pass names, which repairs nets whose occurrences were only partly renamed")

    args = parser.parse_args()

    start_time = time.time()
    if args.blind_remaining_only:
        os.makedirs(args.output_folder, exist_ok=True)
        if args.filename != "-1":
            files = [args.filename]
        else:
            files = sorted(os.path.join(args.folderpath, f) for f in os.listdir(args.folderpath) if f.endswith((".v", ".v.gz")))
        for path in files:
            out_path = os.path.join(args.output_folder, os.path.basename(path))
            if os.path.abspath(out_path) == os.path.abspath(path):
                raise SystemExit("--output-folder must differ from the input folder")
            known_names = None
            if args.original_folder:
                original_path = os.path.join(args.original_folder, os.path.basename(path).replace(".obfuscated", ""))
                with gzip.open(original_path, "rt") as f:
                    known_names = build_first_pass_names(f.read())[0]
            n_new = blind_remaining_names_in_file(path, out_path, known_names)
            print(f"{os.path.basename(path)}: blinded {n_new} remaining names")
        print(f"Finished in {time.time() - start_time} seconds")
        return

    # blind_netlist() reads the module-level save_filepath, so declare it global; otherwise this assignment
    # would only create a local variable and the output would still go to ../blinded_netlists
    global save_filepath
    save_filepath = args.output_folder
    os.makedirs(save_filepath, exist_ok=True)
    blind_netlist(args.folderpath, args.filename, args.blindregisters, args.wrapper, args.gzip)
    elapsed_time = time.time() - start_time
    print(f"Finished in {elapsed_time} seconds")

if __name__ == "__main__":
    main()

# python blind_gates.py --filename [insert here]
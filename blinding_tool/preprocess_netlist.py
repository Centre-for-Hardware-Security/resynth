import os
import gzip
import re
import time
import numpy as np
import argparse 
import random
from fsed.fsed import Fsed

tool_regex = re.compile("tool[A-Z]")
netlist_filepath = "test_netlists"

# Parse filename to extract design, tool, age, and speed. Modified original parse_filename function to return all of those elements combined
# (From model.py)
def get_base_tool_name(fname):
    #match = re.match(r"(.*)\.(tool\w+)\.(old|new)\.(fast|slow)", fname)
    return tool_regex.findall(fname)
    # if match:
    #     return match
    #     if combine_groups:
    #         return f"{match.group(1)}_{match.group(2)}_{match.group(3)}_{match.group(4)}"
    #     else:
    #         return {
    #         "design": match.group(1),
    #         "tool": match.group(2),
    #         "age": match.group(3),
    #         "speed": match.group(4)
    #         }
    # else:
    #     return None

# Replace all instances of *Logic0* or *Logic1* in the specified netlist or all netlists in the specified folder
def preprocess_netlist(netlist_directory, netlist_filename, slash):
    if (netlist_filename == "-1"):
        # Get all files from netlist directory 
        # (From model.py)
        netlist_files = [f for f in os.listdir(netlist_directory) if f.endswith(".v")]
    else:
        netlist_files = [ netlist_filename ]
        netlist_directory = ""

    for file_name in netlist_files:
        tool_name = get_base_tool_name(file_name)
        # Only tool B netlists have this issue 
        if (tool_name == None or not tool_name[0] == "toolB"):
            continue

        filepath = os.path.join(netlist_directory, file_name)

        # To replace words in just one file, we have to read it all into one string 
        with open(filepath, 'r') as f:
            file_str = f.read()

        if (slash):
            write_str = file_str.replace("\\*Logic1*", "1\'b1")
            write_str = write_str.replace("/*Logic1*", "1\'b1")
            write_str = write_str.replace("\\*Logic0*", "1\'b0")  
            write_str = write_str.replace("/*Logic0*", "1\'b0")  
        else:
            write_str = file_str.replace("*Logic1*", "1\'b1")
            write_str = write_str.replace("*Logic0*", "1\'b0")  

        # And then write back into the file again 
        with open(filepath, 'w') as f:             
            f.write(write_str) 

        print(f"Rewrote {filepath}")

# Collect user arguments on command line and edit tool parameters 
def main():
    parser = argparse.ArgumentParser(description = "Preprocess the netlist by replacing all synthesis idiosyncrasies (Logic0 or Logic1 between asterisks) with a LEC-readable form")

    parser.add_argument("--foldername", default = f"{netlist_filepath}", help = "Process netlists from this specific folder")

    parser.add_argument("--filename", default = "-1", help = "Specify this arg when you want to obfuscate only one specific netlist")

    parser.add_argument("--slash", default = False, help = "Replace logic 0 or 1 starting with a forward/backslash")

    args = parser.parse_args()

    start_time = time.time() 
    preprocess_netlist(args.foldername, args.filename, args.slash)
    elapsed_time = time.time() - start_time
    print(f"Finished in {elapsed_time} seconds")

if __name__ == "__main__":
    main()
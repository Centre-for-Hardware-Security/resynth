# Netlist Blinding Workflow

Run `blind_netlist.py` with `--folderpath` set to the directory of the netlists that must be blinded, as well as `--gzip` toggled on.

## fsed

Scripts for performing text search and replacement, based on an input dictionary of target strings and their replacement values. This script should not be manually run. Instead, `blind_netlist.py` calls it. 

## LVT_asap7

ASAP7 cell libraries. Used briefly in logic equivalence checking of the blinded netlists and the original netlists. 

## blind_netlist.py

This script parses a netlist or folder of netlists, extracts all instance and net names, and replaces them with generic labels of "gate" or "net," followed by a sequence of numbers.

**Parameters:**

* `--folderpath`  
    Load target netlists from this folder.  
    **Default:** `../netlists`

* `--filename`  
    Blind only one specific netlist by specifying its filename.  
    **Default:** `None`

* `--blindregisters`  
    Blind all registers or wires along with the gates. We recommend leaving it default.  
    **Default:** `True`

* `--wrapper`  
    Create a wrapper file containing only port connections and an instance of the blinded netlist (used in logic equivalence checking). We recommend leaving it on default. 
    **Default:** `False`

* `--gzip`  
    Save the blinded netlists into compressed gzip files.
    **Default:** `True`
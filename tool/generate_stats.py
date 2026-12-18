import os
import re
import numpy as np
import json
import gzip
import argparse

def load_cell_data(filepath):
    """
    Loads cell area and type information from the specified file.
    The file format is expected to be 'cell_name:area:type'.
    """
    cell_areas = {}
    flop_types = set()
    gate_types = set()

    print(f"Loading definitive cell data from '{filepath}'...")
    try:
        with open(filepath, 'r') as f:
            for line in f:
                if line.startswith('#') or not line.strip():
                    continue
                
                parts = line.strip().split(':')
                if len(parts) == 3:
                    name, area_str, cell_type = parts
                    cell_areas[name] = float(area_str)
                    if cell_type == 'flop':
                        flop_types.add(name)
                    else: 
                        gate_types.add(name)
                else:
                    print(f"Warning: Skipping malformed line in cell data file: {line.strip()}")

    except FileNotFoundError:
        print(f"ERROR: Cell data file not found at '{filepath}'.")
        print("This file is required to run the script. Please generate it first.")
        return None, None, None

    if not cell_areas:
        print("ERROR: Cell data file is empty or could not be parsed.")
        return None, None, None

    print(f"Loaded {len(cell_areas)} cells: {len(flop_types)} flops and {len(gate_types)} gates.")
    return cell_areas, flop_types, gate_types

# --- Load All Cell Data Dynamically ---
CELL_DATA_FILE = '../tool/cell_areas.txt'
ASAP7_CELL_AREAS, ASAP7_FLOP_TYPES, ASAP7_GATE_TYPES = load_cell_data(CELL_DATA_FILE)

# Exit if the essential cell data could not be loaded
if ASAP7_CELL_AREAS is None:
    exit()

def parse_netlist(filepath):
    """
    Parses a single flattened SystemVerilog netlist file to count gate and flop
    instantiations using the dynamically loaded cell lists.
    """
    gate_count = 0
    flop_count = 0
    total_area = 0.0
    
    instance_pattern = re.compile(r"^\s*(\w+)(?=\s|$)")

    open_func = gzip.open if filepath.endswith('.gz') else open
    try:
        with open_func(filepath, 'rt', errors='ignore') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith(('//', 'module', 'endmodule', 'input', 'output', 'wire')):
                    continue

                match = instance_pattern.match(line)
                if match:
                    cell_type = match.group(1)
                    cell_type = cell_type.strip()
                    
                    if cell_type in ASAP7_FLOP_TYPES:
                        flop_count += 1
                    elif cell_type in ASAP7_GATE_TYPES:
                        gate_count += 1
                    
                    total_area += ASAP7_CELL_AREAS.get(cell_type, 0.0)

    except FileNotFoundError:
        print(f"Error: Netlist file not found at {filepath}")
        return 0, 0, 0.0
    except Exception as e:
        print(f"Error parsing {filepath}: {e}")
        return 0, 0, 0.0

    return gate_count, flop_count, total_area

def get_netlist_stats(netlist_dir):
    """
    Scans a directory for netlist files, parses filenames for metadata,
    and gathers statistics for each individual netlist.
    """
    all_netlist_stats = []
    if not os.path.isdir(netlist_dir):
        print(f"Error: Netlist directory '{netlist_dir}' not found.")
        return all_netlist_stats

    print("\nParsing netlists...")
    # count = 0
    for filename in os.listdir(netlist_dir):
        if filename.endswith('.v.gz'):
            # if (count > 865):
            #     break
            # else:
            #     count = count + 1
            #     print(count)

            base_filename = filename[:-len('.v.gz')]
            parts = base_filename.split('.')
            if len(parts) >= 4:
                if (len(parts) == 5):
                    design_name, tool, age, speed, blinded = parts
                elif (len(parts) == 4):
                    design_name, tool, age, speed = parts
                filepath = os.path.join(netlist_dir, filename)
                gates, flops, area = parse_netlist(filepath)
                all_netlist_stats.append({
                    "name": design_name, "tool": tool, "age": age, "speed": speed,
                    "gates": gates, "flops": flops, "area": area
                })
            else:
                print(f"Warning: Skipping file with unexpected name format: {filename}")
    return all_netlist_stats

def generate_readme_content(combined_data):
    """
    Generates the Markdown content for the README.md file.
    """
    # Start the README content directly with the Netlist Statistics section
    readme_content = "## Netlist Statistics\n\n"
    readme_content += "The netlist files have been parsed to extract statistics for each combination of synthesis tool, age, and speed setting. "
    readme_content += "The 'Total Area' is a summation of each cell's area from a technology library lookup table.\n\n"
    
    combined_data_sorted = sorted(combined_data, key=lambda x: (x['name'].lower(), x['tool'], x['age'], x['speed']))
    
    # --- Netlist Statistics Table (Per-Netlist) ---
    readme_content += "### Individual Netlist Metrics\n\n"
    readme_content += "| Design Name | Tool | Age | Speed | Gate Count | Flop Count | Total Area (µm²) |\n"
    readme_content += "|-------------|------|-----|-------|------------|------------|------------------|\n"
    for item in combined_data_sorted:
        readme_content += f"| {item['name']} | {item['tool']} | {item['age']} | {item['speed']} | {item['gates']} | {item['flops']} | {item['area']:.2f} |\n"
        
    # --- Summary Statistics ---
    readme_content += "\n### Summary Statistics\n\n"
    if not combined_data:
        readme_content += "- No netlist data to summarize.\n"
        return readme_content
    
    all_gates = [item['gates'] for item in combined_data]
    all_flops = [item['flops'] for item in combined_data]
    all_areas = [item['area'] for item in combined_data]
    
    avg_gates = np.mean(all_gates)
    avg_flops = np.mean(all_flops)
    avg_area = np.mean(all_areas)
    
    biggest_gate_netlist = max(combined_data, key=lambda x: x.get('gates', -1))
    smallest_gate_netlist = min(combined_data, key=lambda x: x.get('gates', float('inf')))
    biggest_flop_netlist = max(combined_data, key=lambda x: x.get('flops', -1))
    smallest_flop_netlist = min(combined_data, key=lambda x: x.get('flops', float('inf')))
    biggest_area_netlist = max(combined_data, key=lambda x: x.get('area', -1))
    smallest_area_netlist = min(combined_data, key=lambda x: x.get('area', float('inf')))
    
    def get_full_id(item):
        return f"{item['name']}.{item['tool']}.{item['age']}.{item['speed']}"
        
    readme_content += f"- **Total Netlists Processed:** {len(combined_data)}\n"
    readme_content += f"- **Average Gate Count:** {avg_gates:.2f}\n"
    readme_content += f"- **Average Flop Count:** {avg_flops:.2f}\n"
    readme_content += f"- **Average Total Area:** {avg_area:.2f} µm²\n"
    readme_content += f"- **Biggest Netlist (Gates):** {get_full_id(biggest_gate_netlist)} ({biggest_gate_netlist['gates']} gates)\n"
    readme_content += f"- **Smallest Netlist (Gates):** {get_full_id(smallest_gate_netlist)} ({smallest_gate_netlist['gates']} gates)\n"
    readme_content += f"- **Biggest Netlist (Flops):** {get_full_id(biggest_flop_netlist)} ({biggest_flop_netlist['flops']} flops)\n"
    readme_content += f"- **Smallest Netlist (Flops):** {get_full_id(smallest_flop_netlist)} ({smallest_flop_netlist['flops']} flops)\n"
    readme_content += f"- **Biggest Netlist (Area):** {get_full_id(biggest_area_netlist)} ({biggest_area_netlist['area']:.2f} µm²)\n"
    readme_content += f"- **Smallest Netlist (Area):** {get_full_id(smallest_area_netlist)} ({smallest_area_netlist['area']:.2f} µm²)\n"
    return readme_content

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description = "Generate netlist statistics for a given folder")

    parser.add_argument("--netlist-folder", default = "../blinded_netlists", help = "Load target netlists from this folder")

    args = parser.parse_args()

    netlist_directory = args.netlist_folder

    # The design sources are no longer used for the README but could be used for other purposes
    # For now, we can comment out the parts that are no longer needed for the final output.
    design_sources_raw_text = """
    aes: Course material as reference
    ...
    """

    # 1. Get per-netlist statistics
    netlist_stats = get_netlist_stats(netlist_directory)
    # print("\n--- Raw Per-Netlist Statistics ---")
    # print(json.dumps(netlist_stats, indent=2))

    # 2. Generate README.md content using only the netlist stats
    readme_content = generate_readme_content(netlist_stats)

    # 3. Write the README.md file to the new location
    readme_filepath = f"{netlist_directory}/README.md"
    with open(readme_filepath, "w") as f:
        f.write(readme_content)

    print(f"\nREADME content generated successfully at '{readme_filepath}' with netlist statistics.")
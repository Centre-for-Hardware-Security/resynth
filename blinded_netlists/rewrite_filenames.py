#!/usr/bin/env python3
import argparse
import os
import sys

def transform(name, case_insensitive=True):
    """
    Convert:
      aes_128_toolB_new_slow_obfuscated.v.gz
    to:
      aes_128.toolB.new.slow.obfuscated.v.gz

    Rules:
      - Only operate on *.v.gz
      - Keep underscores BEFORE the 'toolX' token as-is
      - Change the underscore BEFORE 'toolX' to a dot
      - Replace ALL underscores AFTER 'toolX' (up to .v.gz) with dots
      - Preserve '.v.gz'
    """
    suffix = '.v.gz'
    if not name.endswith(suffix):
        return None, "not .v.gz"

    base = name[:-len(suffix)]  # strip '.v.gz'
    hay = base.lower() if case_insensitive else base
    idx = hay.find('_tool')
    if idx == -1:
        return None, "no _tool token (case-insensitive)" if case_insensitive else "no _tool token"

    # Determine end of 'tool...' token: letters/digits only
    start_tool = idx + 1  # points to 't' in 'tool'
    j = start_tool + 4  # after 'tool'
    while j < len(base) and base[j].isalnum():
        j += 1
    # prefix (kept as-is), tool token (kept as-is), remainder to be dotted
    prefix = base[:idx]               # everything before the underscore of _tool
    tool_token = base[start_tool:j]   # e.g., 'toolB'
    remainder = base[j:]              # may start with '_' or '.'

    # Clean remainder: drop leading separators, then convert underscores to dots
    remainder = remainder.lstrip('_.')
    remainder = remainder.replace('_', '.')

    if prefix:
        new_base = f"{prefix}.{tool_token}" + (f".{remainder}" if remainder else "")
    else:
        new_base = f"{tool_token}" + (f".{remainder}" if remainder else "")

    return f"{new_base}{suffix}", None

def main():
    ap = argparse.ArgumentParser(description="Rename *.v.gz files to use dots after the 'toolX' token.")
    ap.add_argument('--dir', '-d', default='.', help='Directory to process (default: current directory)')
    ap.add_argument('--apply', action='store_true', help='Actually perform renames (default: dry run)')
    ap.add_argument('--overwrite', action='store_true', help='Overwrite if target exists')
    ap.add_argument('--case-sensitive', action='store_true', help='Match _tool case-sensitively (default: case-insensitive)')
    ap.add_argument('-v', '--verbose', action='store_true', help='Verbose: print per-file reasoning')
    args = ap.parse_args()

    try:
        names = sorted(os.listdir(args.dir))
    except Exception as e:
        print(f"Error listing {args.dir!r}: {e}", file=sys.stderr)
        sys.exit(1)

    candidates = [n for n in names if os.path.isfile(os.path.join(args.dir, n)) and n.endswith('.v.gz')]
    if args.verbose:
        print(f"Found {len(candidates)} *.v.gz files in {os.path.abspath(args.dir)}")

    changes = []
    for n in candidates:
        new_name, reason = transform(n, case_insensitive=not args.case_sensitive)
        if new_name is None:
            if args.verbose:
                print(f"[skip] {n}: {reason}")
            continue
        if new_name == n:
            if args.verbose:
                print(f"[skip] {n}: already in desired format")
            continue
        changes.append((os.path.join(args.dir, n), os.path.join(args.dir, new_name)))
        if args.verbose:
            print(f"[plan] {n} -> {os.path.basename(new_name)}")

    if not changes:
        print("No files to rename.")
        if not candidates:
            print("Tip: no *.v.gz files were found in this directory. Use --dir /path/to/folder")
        else:
            print("Tip: run with -v to see why each file was skipped.")
        return

    print("Proposed renames:")
    for src, dst in changes:
        print(f"  {os.path.basename(src)}  -->  {os.path.basename(dst)}")

    if not args.apply:
        print("\nDry-run only. Re-run with --apply to perform renames.")
        return

    for src, dst in changes:
        if os.path.exists(dst):
            if not args.overwrite:
                print(f"Skipping (target exists): {os.path.basename(src)}", file=sys.stderr)
                continue
            try:
                os.remove(dst)
            except Exception as e:
                print(f"Failed to remove existing {dst}: {e}", file=sys.stderr)
                continue
        try:
            os.rename(src, dst)
            if args.verbose:
                print(f"[done] {os.path.basename(src)} -> {os.path.basename(dst)}")
        except Exception as e:
            print(f"Failed to rename {src} -> {dst}: {e}", file=sys.stderr)

    print("Done.")

if __name__ == '__main__':
    main()

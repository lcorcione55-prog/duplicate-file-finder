#!/usr/bin/env python3
"""List duplicate files. Read-only: it never deletes or changes anything."""
import argparse
import hashlib
import os
from collections import defaultdict


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_duplicates(folders, min_size=1):
    by_size, seen = defaultdict(list), set()
    for folder in folders:
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in files:
                path = os.path.join(root, name)
                if os.path.islink(path):
                    continue
                try:
                    info = os.stat(path)
                except OSError:
                    continue
                # Count each real file once (hard links, overlapping folders).
                identity = (info.st_dev, info.st_ino) if info.st_ino else os.path.abspath(path)
                if identity not in seen and info.st_size >= min_size:
                    seen.add(identity)
                    by_size[info.st_size].append(path)
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = defaultdict(list)
        for path in paths:
            try:
                by_hash[digest(path)].append(path)
            except OSError:
                print(f"skipped (unreadable): {path}")
        groups += [(size, sorted(p)) for p in by_hash.values() if len(p) > 1]
    return sorted(groups, key=lambda g: -g[0] * (len(g[1]) - 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--min-size", type=int, default=1, help="ignore files under N bytes")
    args = parser.parse_args()
    for folder in args.folders:
        if not os.path.isdir(folder):
            parser.error(f"not a folder: {folder}")
    groups = find_duplicates(args.folders, args.min_size)
    for size, paths in groups:
        print(f"\n{len(paths)} copies, {size:,} bytes each:")
        for path in paths:
            print(f"  {path}")
    wasted = sum(s * (len(p) - 1) for s, p in groups)
    print(f"\n{len(groups)} duplicate sets, {wasted / 1e6:.1f} MB could be freed.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Chunk reader for long-text-reader skill.

Reads text files in chunks with optional overlap to preserve cross-boundary continuity.

Usage:
    python chunk_reader.py read --file <path> --start <N> --lines <M> [--overlap <N>]
    python chunk_reader.py estimate --file <path>
    python chunk_reader.py search --file <path> --pattern <regex> [--context <N>]
"""

import argparse
import os
import re
import sys


def _read_file(filepath):
    """Read file with auto encoding detection."""
    if not os.path.exists(filepath):
        print(f"[ERROR] File not found: {filepath}", file=sys.stderr)
        return None, None

    encodings = ["utf-8", "utf-8-sig", "gbk", "latin-1"]
    for enc in encodings:
        try:
            with open(filepath, "r", encoding=enc) as fh:
                return fh.readlines(), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return None, None


def cmd_read(args):
    """Read a line range, with optional overlap for continuity."""
    lines, _enc = _read_file(args.file)
    if lines is None:
        return 1

    total = len(lines)
    overlap = args.overlap or 0
    start = max(1, args.start)
    end = min(total, start + args.lines - 1)
    view_end = end  # what the user asked for

    if start > total:
        print(f"[ERROR] Start line {start} exceeds total {total}", file=sys.stderr)
        print(f"Total lines: {total}")
        return 1

    # Determine overlap boundaries
    if overlap > 0:
        overlap_start = max(1, start - overlap)
        overlap_end = min(total, end + overlap)
        has_pre_overlap = overlap_start < start
        has_post_overlap = overlap_end > end
    else:
        overlap_start = start
        overlap_end = end
        has_pre_overlap = False
        has_post_overlap = False

    line_width = len(str(total))

    # Header
    fname = os.path.basename(args.file)
    if overlap > 0:
        print(f"=== {fname} L{start}-L{end} (overlap +/-{overlap}, total {total}) ===")
    else:
        print(f"=== {fname} L{start}-L{end} (of {total}) ===")

    # Pre-overlap (dimmed context)
    if has_pre_overlap:
        print(f"~~~ PRE-OVERLAP L{overlap_start}-L{start-1} (context continuity) ~~~")
        for i in range(overlap_start - 1, start - 1):
            line = lines[i].rstrip()
            print(f" {i+1:>{line_width}}| {line}")
        print("~~~ MAIN CHUNK ~~~")

    # Main chunk
    for i in range(start - 1, end):
        line = lines[i].rstrip()
        print(f">{i+1:>{line_width}}| {line}")

    # Post-overlap (dimmed preview)
    if has_post_overlap:
        print("~~~ POST-OVERLAP (preview of next chunk for continuity) ~~~")
        for i in range(end, overlap_end):
            line = lines[i].rstrip()
            print(f" {i+1:>{line_width}}| {line}")

    progress = end / total * 100
    remainder = total - end
    chunk_num = ((start - 1) // args.lines) + 1
    total_chunks = (total + args.lines - 1) // args.lines
    print(f"\n--- Progress: Chunk {chunk_num}/{total_chunks}, L{end}/{total} ({progress:.0f}%), {remainder} lines remaining ---")
    return 0


def cmd_estimate(args):
    """Estimate file size and recommend chunk strategy with overlap."""
    size_bytes = os.path.getsize(args.file)

    lines = None
    for enc in ["utf-8", "utf-8-sig", "gbk", "latin-1"]:
        try:
            with open(args.file, "r", encoding=enc) as fh:
                lines = fh.readlines()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue

    if lines is None:
        print(f"[ERROR] Cannot decode: {args.file}", file=sys.stderr)
        return 1

    line_count = len(lines)
    size_kb = size_bytes / 1024

    if line_count < 300:
        strategy = "Read entire file (no skill needed)"
        chunk, overlap = "N/A", 0
    elif line_count < 1000:
        strategy = "Chunked: 200 lines/chunk + 30 overlap"
        chunk, overlap = 200, 30
    elif line_count < 5000:
        strategy = "Chunked: 150 lines/chunk + 25 overlap"
        chunk, overlap = 150, 25
    else:
        strategy = "Chunked: 100 lines/chunk + 20 overlap + search first"
        chunk, overlap = 100, 20

    total_chunks = (line_count + chunk - 1) // chunk if chunk != "N/A" else 1

    print(f"File: {args.file}")
    print(f"Size: {size_bytes:,} bytes ({size_kb:.1f} KB)")
    print(f"Lines: {line_count:,}")
    print(f"Strategy: {strategy}")
    if chunk != "N/A":
        print(f"Chunks: ~{total_chunks} x {chunk} lines, overlap: +/-{overlap} lines")
    return 0


def cmd_search(args):
    """Search with context."""
    lines, _enc = _read_file(args.file)
    if lines is None:
        return 1

    ctx = args.context or 2
    pattern = re.compile(args.pattern, re.IGNORECASE)
    total = len(lines)
    matches = []

    for i, line in enumerate(lines):
        if pattern.search(line):
            start = max(0, i - ctx)
            end = min(total, i + ctx + 1)
            snippet = "".join(
                f"{j+1:>{len(str(total))}}| {lines[j].rstrip()}\n"
                for j in range(start, end)
            )
            matches.append((i + 1, snippet))

    if not matches:
        print(f"No matches for: {args.pattern}")
        return 0

    # Deduplicate: overlapping matches get merged
    unique = []
    last_end = -1
    for lno, snip in sorted(matches):
        if lno > last_end:
            unique.append((lno, snip))
            last_end = lno + (args.context or 2)

    print(f"Found {len(unique)} unique match zone(s) for '{args.pattern}' in {args.file}:\n")
    for lno, snip in unique:
        print(f"--- Match at line {lno} ---")
        print(snip)
    return 0


def main():
    parser = argparse.ArgumentParser(description="Chunk reader for long-text-reader")
    sub = parser.add_subparsers(dest="command", required=True)

    p_read = sub.add_parser("read", help="Read a line range with optional overlap")
    p_read.add_argument("--file", required=True, help="File path")
    p_read.add_argument("--start", required=True, type=int, help="Start line (1-based)")
    p_read.add_argument("--lines", required=True, type=int, help="Lines to read")
    p_read.add_argument("--overlap", type=int, default=0,
                        help="Overlap lines on each side for continuity (default: 0)")

    p_est = sub.add_parser("estimate", help="Estimate file scale")
    p_est.add_argument("--file", required=True, help="File path")

    p_search = sub.add_parser("search", help="Search with context")
    p_search.add_argument("--file", required=True, help="File path")
    p_search.add_argument("--pattern", required=True, help="Regex pattern")
    p_search.add_argument("--context", type=int, default=2, help="Context lines")

    args = parser.parse_args()
    handlers = {"read": cmd_read, "estimate": cmd_estimate, "search": cmd_search}
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())

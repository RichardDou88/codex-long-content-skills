#!/usr/bin/env python3
"""Checkpoint manager for long-doc-builder skill.

Saves, restores, and cleans intermediate document checkpoints during
page-by-page document construction.

Usage:
    python checkpoint.py save --docx <path> --page <N> --output-dir <dir> [--summary "..."]
    python checkpoint.py restore --page <N> --checkpoint-dir <dir> --output <target>
    python checkpoint.py clean --checkpoint-dir <dir>
    python checkpoint.py list --checkpoint-dir <dir>
"""

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path


CHECKPOINT_NAME = "page-{page:04d}.docx"
META_NAME = "checkpoint_meta.json"


def _meta_path(checkpoint_dir: Path) -> Path:
    return checkpoint_dir / META_NAME


def _load_meta(checkpoint_dir: Path) -> dict:
    mp = _meta_path(checkpoint_dir)
    if mp.exists():
        return json.loads(mp.read_text(encoding="utf-8"))
    return {}


def _save_meta(checkpoint_dir: Path, meta: dict) -> None:
    _meta_path(checkpoint_dir).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def cmd_save(args: argparse.Namespace) -> int:
    docx = Path(args.docx)
    if not docx.exists():
        print(f"[ERROR] DOCX not found: {docx}", file=sys.stderr)
        return 1

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    target = out_dir / CHECKPOINT_NAME.format(page=args.page)
    shutil.copy2(docx, target)

    meta = _load_meta(out_dir)
    meta[str(args.page)] = {
        "page": args.page,
        "file": str(target.name),
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "summary": args.summary or "",
    }
    _save_meta(out_dir, meta)

    print(f"[OK] Checkpoint saved: {target}")
    print(f"     Page: {args.page}, Summary: {args.summary or '(none)'}")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    checkpoint_dir = Path(args.checkpoint_dir)
    source = checkpoint_dir / CHECKPOINT_NAME.format(page=args.page)

    if not source.exists():
        print(f"[ERROR] Checkpoint not found: {source}", file=sys.stderr)
        meta = _load_meta(checkpoint_dir)
        available = sorted(meta.keys(), key=int)
        if available:
            print(f"       Available pages: {', '.join(available)}", file=sys.stderr)
        return 1

    target = Path(args.output)
    shutil.copy2(source, target)
    print(f"[OK] Restored page {args.page} -> {target}")
    return 0


def cmd_clean(args: argparse.Namespace) -> int:
    checkpoint_dir = Path(args.checkpoint_dir)
    if not checkpoint_dir.exists():
        print(f"[OK] Checkpoint directory does not exist, nothing to clean.")
        return 0

    count = 0
    for f in checkpoint_dir.glob("page-*.docx"):
        f.unlink()
        count += 1

    meta_path = _meta_path(checkpoint_dir)
    if meta_path.exists():
        meta_path.unlink()

    print(f"[OK] Cleaned {count} checkpoint(s) from {checkpoint_dir}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    checkpoint_dir = Path(args.checkpoint_dir)
    meta = _load_meta(checkpoint_dir)

    if not meta:
        print("(no checkpoints found)")
        return 0

    print(f"Checkpoints in {checkpoint_dir}:")
    for key in sorted(meta.keys(), key=int):
        entry = meta[key]
        docx_file = checkpoint_dir / entry["file"]
        status = "EXISTS" if docx_file.exists() else "MISSING"
        print(f"  Page {entry['page']:>4} | {entry['saved_at']} | {status}")
        if entry.get("summary"):
            print(f"           {entry['summary']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Checkpoint manager for long-doc-builder"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_save = sub.add_parser("save", help="Save current DOCX as checkpoint")
    p_save.add_argument("--docx", required=True, help="Path to current DOCX")
    p_save.add_argument("--page", required=True, type=int, help="Page number")
    p_save.add_argument("--output-dir", required=True, help="Checkpoint directory")
    p_save.add_argument("--summary", default="", help="One-line page summary")

    p_restore = sub.add_parser("restore", help="Restore a checkpoint")
    p_restore.add_argument("--page", required=True, type=int, help="Page number to restore")
    p_restore.add_argument("--checkpoint-dir", required=True, help="Checkpoint directory")
    p_restore.add_argument("--output", required=True, help="Target DOCX path")

    p_clean = sub.add_parser("clean", help="Remove all checkpoints")
    p_clean.add_argument("--checkpoint-dir", required=True, help="Checkpoint directory")

    p_list = sub.add_parser("list", help="List all checkpoints")
    p_list.add_argument("--checkpoint-dir", required=True, help="Checkpoint directory")

    args = parser.parse_args()

    handlers = {
        "save": cmd_save,
        "restore": cmd_restore,
        "clean": cmd_clean,
        "list": cmd_list,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())

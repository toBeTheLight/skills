#!/usr/bin/env python3
"""盘点用户提供的来源，输出 JSON 清单；不读取正文。"""
import argparse
import json
import os
import sys
from pathlib import Path

EXCLUDE_DIRS = {".git", "node_modules", "dist", "__pycache__", ".workbuddy"}


def describe(path: Path):
    item = {
        "path": str(path),
        "exists": path.exists(),
        "type": "unknown",
        "size_bytes": 0,
        "files": 0,
        "first_heading": "",
    }
    if not path.exists():
        return item
    if path.is_dir():
        item["type"] = "directory"
        for root, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for f in files:
                fp = Path(root) / f
                try:
                    item["size_bytes"] += fp.stat().st_size
                except OSError:
                    pass
                item["files"] += 1
    else:
        item["type"] = path.suffix.lower().lstrip(".") or "file"
        item["size_bytes"] = path.stat().st_size
        item["files"] = 1
        if path.suffix.lower() in (".md", ".markdown", ".html", ".htm", ".txt"):
            try:
                with path.open(encoding="utf-8", errors="ignore") as fh:
                    for line in fh:
                        if line.lstrip().startswith("#"):
                            item["first_heading"] = line.strip().lstrip("# ").strip()
                            break
            except OSError:
                pass
    return item


def main():
    ap = argparse.ArgumentParser(description="Inventory user-provided sources")
    ap.add_argument("sources", nargs="+", help="paths or URLs supplied by the user")
    ap.add_argument("-o", "--output", help="write JSON to this file; default stdout")
    args = ap.parse_args()
    items = []
    for i, src in enumerate(args.sources, 1):
        if "://" in src:
            items.append({"id": f"S{i}", "path": src, "exists": None,
                          "type": "url", "size_bytes": 0, "files": 0,
                          "first_heading": "", "note": "URL 可达性需另行验证"})
        else:
            info = describe(Path(src).expanduser())
            info = {"id": f"S{i}", **info}
            items.append(info)
    payload = {"sources": items, "total": len(items),
               "missing": [x["id"] for x in items if x["exists"] is False]}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()

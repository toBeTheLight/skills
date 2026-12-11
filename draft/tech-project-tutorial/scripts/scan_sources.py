#!/usr/bin/env python3
"""盘点来源，并给代码来源建一份轻量索引。

输出:
- 目录: 文件树（深度 ≤3）、语言分布、符号索引（class/function/route）、表名
- 单文件: 类型、大小、符号、表名
- URL: 只登记，可达性另行验证

不做 AST；符号用正则提取，带文件与行号，供 S1 直接引用为证据位置。
"""
import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

EXCLUDE_DIRS = {".git", "node_modules", "dist", "build", "__pycache__", ".workbuddy", ".venv", "venv", ".idea", ".vscode"}
TEXT_EXT = {".md", ".markdown", ".html", ".htm", ".txt"}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".kt", ".go", ".rs",
            ".cs", ".php", ".rb", ".scala", ".sql"}
MAX_FILES = 3000
MAX_SYMBOLS = 800
MAX_TREE_DEPTH = 3
MAX_READ_BYTES = 512 * 1024

SYMBOL_RES = [
    ("class", re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:public\s+|private\s+|protected\s+)?(?:abstract\s+|final\s+)?class\s+([A-Za-z_]\w*)")),
    ("interface", re.compile(r"^\s*(?:export\s+)?interface\s+([A-Za-z_]\w*)")),
    ("function", re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_]\w*)")),
    ("function", re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_]\w*)\s*=\s*(?:async\s*)?\(")),
    ("function", re.compile(r"^\s*def\s+([A-Za-z_]\w*)")),
    ("function", re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)")),
    ("function", re.compile(r"^\s*(?:pub\s+)?fn\s+([A-Za-z_]\w*)")),
    ("struct", re.compile(r"^\s*(?:pub\s+)?(?:struct|enum|trait)\s+([A-Za-z_]\w*)")),
    ("type", re.compile(r"^\s*type\s+([A-Za-z_]\w*)\s+(?:struct|interface)")),
    ("method", re.compile(r"^\s*(?:public|private|protected)\s+[\w<>\[\],\s]+\s+([A-Za-z_]\w*)\s*\(")),
]
ROUTE_RES = [
    re.compile(r"@(Get|Post|Put|Delete|Patch)Mapping\s*\(\s*[\"']([^\"']+)"),
    re.compile(r"\b(?:router|app|server)\.(get|post|put|delete|patch)\s*\(\s*[\"']([^\"']+)"),
]
TABLE_RE = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"\[]?([A-Za-z_]\w*)", re.I)


def read_text(path: Path) -> str:
    if path.stat().st_size > MAX_READ_BYTES:
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def extract(text: str, path: Path, symbols: list, tables: list) -> None:
    for i, line in enumerate(text.splitlines(), 1):
        for kind, rx in SYMBOL_RES:
            m = rx.match(line)
            if m:
                if len(symbols) < MAX_SYMBOLS:
                    symbols.append({"kind": kind, "name": m.group(1), "file": str(path), "line": i})
                break
        for rx in ROUTE_RES:
            m = rx.search(line)
            if m:
                if len(symbols) < MAX_SYMBOLS:
                    symbols.append({"kind": "route", "name": f"{m.group(1).upper()} {m.group(2)}", "file": str(path), "line": i})
                break
        m = TABLE_RE.search(line)
        if m:
            tables.append(m.group(1))


def build_tree(root: Path) -> dict:
    def walk(d: Path, depth: int) -> dict:
        node = {"dirs": {}, "files": []}
        try:
            entries = sorted(d.iterdir(), key=lambda p: (p.is_file(), p.name))
        except OSError:
            return node
        for e in entries:
            if e.name in EXCLUDE_DIRS:
                continue
            if e.is_dir():
                if depth < MAX_TREE_DEPTH:
                    node["dirs"][e.name] = walk(e, depth + 1)
                else:
                    node["dirs"][e.name] = {"dirs": {"...": {}}, "files": []}
            else:
                node["files"].append(e.name)
        return node
    return walk(root, 1)


def scan_dir(path: Path) -> dict:
    item = {"path": str(path), "exists": True, "type": "directory",
            "files": 0, "size_bytes": 0, "languages": {}, "symbols": [], "tables": [],
            "tree": build_tree(path), "truncated": False}
    langs = Counter()
    symbols, tables = [], []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            fp = Path(root) / f
            item["files"] += 1
            if item["files"] > MAX_FILES:
                item["truncated"] = True
                break
            try:
                item["size_bytes"] += fp.stat().st_size
            except OSError:
                pass
            ext = fp.suffix.lower()
            if ext in TEXT_EXT:
                langs[ext] += 1
            elif ext in CODE_EXT:
                langs[ext] += 1
                try:
                    extract(read_text(fp), fp, symbols, tables)
                except OSError:
                    pass
        if item["truncated"]:
            break
    item["languages"] = dict(langs.most_common())
    item["symbols"] = symbols
    item["tables"] = sorted(set(tables))
    return item


def scan_file(path: Path) -> dict:
    ext = path.suffix.lower()
    item = {"path": str(path), "exists": True, "type": ext.lstrip(".") or "file",
            "files": 1, "size_bytes": path.stat().st_size, "cwd": str(Path.cwd())}
    if ext in TEXT_EXT:
        item["first_heading"] = next((l.strip().lstrip("# ").strip()
                                      for l in read_text(path).splitlines()
                                      if l.lstrip().startswith("#")), "")
    if ext in CODE_EXT:
        symbols, tables = [], []
        extract(read_text(path), path, symbols, tables)
        item["symbols"] = symbols
        item["tables"] = sorted(set(tables))
    return item


def main() -> int:
    ap = argparse.ArgumentParser(description="Inventory sources (with lightweight code index)")
    ap.add_argument("sources", nargs="+", help="paths or URLs supplied by the user")
    ap.add_argument("-o", "--output", help="write JSON to this file; default stdout")
    args = ap.parse_args()

    items = []
    for i, src in enumerate(args.sources, 1):
        if "://" in src:
            items.append({"id": f"S{i}", "path": src, "exists": None, "type": "url",
                          "size_bytes": 0, "files": 0, "note": "URL 可达性需另行验证"})
            continue
        p = Path(src).expanduser()
        if not p.exists():
            items.append({"id": f"S{i}", "path": str(p), "exists": False, "type": "missing",
                          "size_bytes": 0, "files": 0})
            continue
        info = scan_dir(p) if p.is_dir() else scan_file(p)
        items.append({"id": f"S{i}", **info})

    payload = {"sources": items, "total": len(items),
               "missing": [x["id"] for x in items if x["exists"] is False],
               "summary": {
                   "symbols": sum(len(x.get("symbols", [])) for x in items),
                   "tables": sum(len(x.get("tables", [])) for x in items),
               }}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

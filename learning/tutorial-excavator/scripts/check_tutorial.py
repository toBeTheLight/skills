#!/usr/bin/env python3
"""结构校验：检查教程 HTML 是否具备必需章节、图注、练习与可读性问题。"""
import argparse
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

REQUIRED_IDS = [f"c{i}" for i in range(0, 14)]


class Parser(HTMLParser):
    VOID = {"meta", "br", "hr", "img", "line", "rect", "path", "circle",
            "marker", "input", "link"}

    def __init__(self):
        super().__init__()
        self.open = Counter()
        self.close = Counter()
        self.ids = set()
        self.hrefs = set()

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.open[tag] += 1
        d = dict(attrs)
        if d.get("id"):
            self.ids.add(d["id"])
        if tag == "a" and d.get("href", "").startswith("#"):
            self.hrefs.add(d["href"][1:])

    def handle_endtag(self, tag):
        if tag not in self.VOID:
            self.close[tag] += 1


def main():
    ap = argparse.ArgumentParser(description="Validate generated capability tutorial HTML")
    ap.add_argument("html", help="path to tutorial HTML")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any error")
    args = ap.parse_args()
    p = Path(args.html)
    s = p.read_text(encoding="utf-8")
    parser = Parser()
    parser.feed(s)

    errors = []
    warnings = []

    unbalanced = [(t, n, parser.close[t]) for t, n in parser.open.items()
                  if t not in Parser.VOID and parser.close[t] != n]
    if unbalanced:
        errors.append(f"unbalanced tags: {unbalanced}")

    missing_ids = [x for x in REQUIRED_IDS if x not in parser.ids]
    if missing_ids:
        errors.append(f"missing chapter ids: {missing_ids}")

    bad_anchor = [h for h in parser.hrefs if h not in parser.ids]
    if bad_anchor:
        errors.append(f"broken anchors: {bad_anchor}")

    if s.count("图 T") < 3 and s.count('class="figcap"') < 3:
        warnings.append("fewer than 3 figure captions found")

    if "练习" not in s:
        errors.append("no exercises found")

    if "检查点" not in s:
        warnings.append("no checkpoint found")

    placeholders = re.findall(r"(TODO|PLACEHOLDER|FIXME|待填写|\[...\])", s)
    if placeholders:
        errors.append(f"unresolved placeholders: {sorted(set(placeholders))[:10]}")

    if "决策" in s and "原因" not in s:
        errors.append("decisions present but no reason explanation found")

    result = {
        "file": str(p),
        "bytes": len(s),
        "lines": s.count("\n") + 1,
        "svg": s.count("<svg"),
        "tables": s.count("<table>"),
        "errors": errors,
        "warnings": warnings,
        "ok": not errors,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.strict and errors:
        sys.exit(1)


if __name__ == "__main__":
    main()

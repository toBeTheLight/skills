#!/usr/bin/env python3
"""装配后处理：HTML 中重复的 id（marker 等）改为唯一，并同步 url(#id) 引用。

用法：python3 dedupe_ids.py <tutorial.html>
"""
import argparse
import re
from collections import Counter
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tutorial")
    p = Path(ap.parse_args().tutorial)
    doc = p.read_text(encoding="utf-8")
    ids = re.findall(r'\bid="([^"]+)"', doc)
    dup = {k: v for k, v in Counter(ids).items() if v > 1}
    if not dup:
        print("ID 已唯一")
        return
    for name, count in dup.items():
        occ = list(re.finditer(r'\bid="' + re.escape(name) + r'"', doc))
        refs = list(re.finditer(r'url\(#' + re.escape(name) + r'\)', doc))
        # 从后往前改，避免位置漂移
        for idx in range(len(occ) - 1, 0, -1):
            new = f"{name}__{idx + 1}"
            m = occ[idx]
            doc = doc[:m.start()] + doc[m.start():].replace(f'id="{name}"', f'id="{new}"', 1)
            if idx < len(refs):
                r = refs[idx]
                doc = doc[:r.start()] + doc[r.start():].replace(f'url(#{name})', f'url(#{new})', 1)
        print(f"去重 {name}: {count} → 1 + {count - 1} 后缀")
    p.write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    main()

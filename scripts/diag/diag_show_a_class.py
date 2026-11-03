# -*- coding: utf-8 -*-
"""diag_show_a_class.py — 列出 A 类（指向旧副本）的实际硬编码（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INV = os.path.join(ROOT, ".diag", "paths_inventory.json")


def main():
    with open(INV, encoding="utf-8") as f:
        inv = json.load(f)
    total = 0
    for rel, hits in sorted(inv.items()):
        arr = [h for h in hits if h["cat"] == "A 旧副本" and not h["comment"]]
        if not arr:
            continue
        print(f"\n{rel}  ({len(arr)} 处)")
        for h in arr:
            total += 1
            print("   L%-4d %s" % (h["line"], h["text"][:110]))
    print(f"\n合计 {total} 处")
    return 0


if __name__ == "__main__":
    sys.exit(main())
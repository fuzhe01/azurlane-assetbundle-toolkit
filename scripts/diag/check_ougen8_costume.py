# -*- coding: utf-8 -*-
"""check_ougen8_costume.py — 检查 costume_params.json 里 ougen_8 的条目（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, "Output", "gallery_v2", "costume_params.json")


def main():
    with open(P, encoding="utf-8") as f:
        d = json.load(f)
    print(f"顶层 {len(d)} 个模型")
    print(f"有 ougen_8? {'ougen_8' in d}")
    v = d.get("ougen_8")
    if not v:
        print("相近 key:", [k for k in d if "ougen" in k.lower()])
        return 1
    print(f"ougen_8 条数: {len(v)}")
    print()
    hdr = ("id", "label", "draw", "kind", "lo", "hi", "def", "target")
    print(f"{hdr[0]:<18}{hdr[1]:<20}{hdr[2]:<14}{hdr[3]:<10}"
          f"{hdr[4]:>5}{hdr[5]:>5}{hdr[6]:>6}{str(hdr[7]):>8}")
    print("-" * 84)
    for it in v:
        line = (f"{str(it.get('id')):<18}{str(it.get('label'))[:18]:<20}"
                f"{str(it.get('draw')):<14}{str(it.get('kind')):<10}"
                f"{str(it.get('lo')):>5}{str(it.get('hi')):>5}"
                f"{str(it.get('def')):>6}{str(it.get('target')):>8}")
        print(line)

    # 找丝袜相关
    print("\n=== 丝袜相关条目 ===")
    found = False
    for it in v:
        s = json.dumps(it, ensure_ascii=False)
        if any(k in s for k in ("袜", "Stock", "Shose")):
            print(f"  {json.dumps(it, ensure_ascii=False)}")
            found = True
    if not found:
        print("  🔴 **没有丝袜条目** ⇒ 前端 COSTUME 表里就没有丝袜开关")
    return 0


if __name__ == "__main__":
    sys.exit(main())
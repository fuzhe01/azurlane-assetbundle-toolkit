# -*- coding: utf-8 -*-
"""l2d_dump_silk_entries.py — 完整 dump 3 个丝袜开关条目（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")

KEYS = ["40303703", "40303704", "40303705"]


def main():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)

    for k in KEYS:
        v = l2d.get(k)
        if not v:
            print(f"{k} 不存在")
            continue
        print("=" * 88)
        print(f"条目 {k}   draw_able={v.get('draw_able_name')}   "
              f"parameter={v.get('parameter')}")
        print("=" * 88)
        for fld, val in v.items():
            s = (json.dumps(val, ensure_ascii=False)
                 if not isinstance(val, str) else val)
            if len(s) > 500:
                s = s[:500] + " …"
            print(f"  {fld:<24} {s}")
        print()

    # 同时 dump TouchDrag15/16/17 对应的动作条目（若有 action_trigger）
    print("=" * 88)
    print("这 3 个区对应的 action_trigger / action_trigger_active")
    print("=" * 88)
    for k in KEYS:
        v = l2d.get(k) or {}
        at = v.get("action_trigger")
        ata = v.get("action_trigger_active")
        print(f"\n{k}:")
        print(f"  action_trigger        = {json.dumps(at, ensure_ascii=False)}")
        print(f"  action_trigger_active = {json.dumps(ata, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
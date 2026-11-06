# -*- coding: utf-8 -*-
"""c_check_curve_gap.py — 查 curve_sets 缺失是否按字母序截断（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L = os.path.join(ROOT, "Output", "Live2D")
CS = os.path.join(ROOT, "Output", "gallery_v2", "motion_curve_sets.json")


def main():
    with open(CS, encoding="utf-8") as f:
        cs = json.load(f)
    print(f"curve_sets 里 {len(cs)} 个模型")

    # 所有有 motion 的模型
    withm = []
    for m in sorted(os.listdir(L)):
        d = os.path.join(L, m, "motion")
        if os.path.isdir(d):
            fs = [f for f in os.listdir(d) if f.endswith(".motion3.json")]
            if fs:
                withm.append(m)
    print(f"有 motion 的模型 {len(withm)}")

    missing = [m for m in withm if m not in cs]
    print(f"\n缺失 {len(missing)} 个")
    if missing:
        print(f"  字母序范围: {missing[0]} → {missing[-1]}")
        idx_first = withm.index(missing[0])
        idx_last = withm.index(missing[-1])
        span = idx_last - idx_first + 1
        cont = (span == len(missing))
        print(f"  在有序列表里的位置: {idx_first} ~ {idx_last}（跨度 {span}）")
        print(f"  缺失数 {len(missing)} vs 跨度 {span} ⇒ "
              f"{'连续（处理中断）' if cont else '分散（个别失败）'}")

        keys_in_cs = sorted(cs)
        lo = [k for k in keys_in_cs if k < missing[0]]
        hi = [k for k in keys_in_cs if k > missing[-1]]
        print(f"\n  curve_sets 里小于 {missing[0]} 的最后一个: {lo[-1] if lo else None}")
        print(f"  curve_sets 里大于 {missing[-1]} 的第一个: {hi[0] if hi else None}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
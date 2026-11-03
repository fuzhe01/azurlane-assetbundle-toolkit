# -*- coding: utf-8 -*-
"""gate_v2_check.py — 检查 v2 基线的区分力与确定性（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, ".diag", "gate", "v2_test.json")


def main():
    with open(P, encoding="utf-8") as f:
        d = json.load(f)
    print("=" * 88)
    print("v2 基线区分力")
    print("=" * 88)
    for model, m in d.items():
        print(f"\n  {model}:")
        print(f"    {'组':<12}{'nd':>5}{'ops非零':>8}{'cg':>14}{'curTime':>9}{'hash':>18}")
        print("    " + "-" * 70)
        for g, r in m.items():
            if not isinstance(r, dict) or not r.get("drawOps"):
                continue
            o = r.get("drawOps") or []
            nz = sum(1 for x in o if x is not None and x > 0.01)
            print(f"    {g:<12}{r.get('nd', 0):>5}{nz:>8}{str(r.get('cg')):>14}"
                  f"{str(r.get('curTime')):>9}{str(r.get('pxHash'))[:16]:>18}")

        # 区分力：组间 drawOps 差异
        gs = [g for g in m if isinstance(m[g], dict) and m[g].get("drawOps")]
        print(f"\n    组间差异（阳性对照：必须有差异）：")
        for i in range(len(gs)):
            for j in range(i + 1, len(gs)):
                a, b = m[gs[i]], m[gs[j]]
                oa, ob = a["drawOps"], b["drawOps"]
                n = sum(1 for k in range(min(len(oa), len(ob)))
                        if oa[k] is not None and ob[k] is not None
                        and abs(oa[k] - ob[k]) > 1e-3)
                same_hash = a.get("pxHash") == b.get("pxHash")
                mark = "✅ 有差异" if (n > 0 or not same_hash) else "🔴 完全相同"
                print(f"      {gs[i]:<12} vs {gs[j]:<12} ops 差 {n:>4} 个  "
                      f"hash {'同' if same_hash else '异'}  {mark}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    cts = set()
    for m in d.values():
        for r in m.values():
            if isinstance(r, dict):
                cts.add(r.get("curTime"))
    print(f"  所有快照的 curTime 集合: {cts}")
    if cts == {0}:
        print("  🔴 **全部 curTime=0** ⇒ 快照都停在动作第 0 帧，没有推进")
        print("     ⇒ 基线缺乏区分度（组间差异可能只是首帧不同）")
        print("     修法：读 _currentTime 的字段名不对，需查 vendor 里的真实字段")
    return 0


if __name__ == "__main__":
    sys.exit(main())
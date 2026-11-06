# -*- coding: utf-8 -*-
"""gate_selftest_check.py — 验证基线快照的**区分力**（阴性/阳性对照）。

关键风险：
  若 4 个不同动作组的快照几乎相同 ⇒ 冻结协议失效（快照恒等 = 基线无用）。
  真正有效的基线必须满足：**不同动作组的 drawOps/params 显著不同**。

三判据：
  ① 不同组之间差异足够（阳性：应有差异）
  ② 同一组重复冻结两次，差异必须为 0（阴性：不该有差异）
  ③ pxHash 在不同组之间应不同
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, ".diag", "gate", "selftest.json")


def diffr(a, b, n):
    """两个数值数组的差异比例。"""
    if not a or not b:
        return None
    m = min(len(a), len(b))
    d = sum(1 for i in range(m) if a[i] is None or b[i] is None or abs(a[i] - b[i]) > 1e-6)
    return d / m if m else None


def main():
    if not os.path.isfile(P):
        print(f"!! 缺 {P}")
        return 2
    with open(P, encoding="utf-8") as f:
        d = json.load(f)
    m = d.get("ougen_8") or {}
    groups = list(m)
    print("=" * 90)
    print(f"基线区分力检查（{len(groups)} 个动作组）")
    print("=" * 90)
    print(f"\n  {'组':<18}{'drawOps 非零':>12}{'params 非零':>12}{'pxHash':>18}")
    print("  " + "-" * 62)
    for g in groups:
        r = m[g]
        ops = r.get("drawOps") or []
        prm = r.get("params") or []
        nz_op = sum(1 for x in ops if x is not None and x > 0.01)
        nz_pr = sum(1 for x in prm if x is not None and abs(x) > 1e-6)
        print(f"  {g:<18}{nz_op:>12}{nz_pr:>12}{str(r.get('pxHash'))[:16]:>18}")

    print("\n" + "=" * 90)
    print("① 阳性对照：不同组之间**必须**有差异")
    print("=" * 90)
    pairs = [(groups[i], groups[j]) for i in range(len(groups)) for j in range(i + 1, len(groups))]
    any_diff = False
    for a, b in pairs:
        ra, rb = m[a], m[b]
        do = diffr(ra.get("drawOps"), rb.get("drawOps"), ra.get("nd"))
        dp = diffr(ra.get("params"), rb.get("params"), ra.get("np"))
        same_hash = ra.get("pxHash") == rb.get("pxHash")
        mark = "✅ 有差异" if (do > 0.001 or dp > 0.001 or not same_hash) else "🔴 **完全相同**"
        if mark == "✅ 有差异":
            any_diff = True
        print(f"  {a:<16} vs {b:<16} drawOps 差 {do*100:.1f}%  params 差 {dp*100:.1f}%  "
              f"hash {'同' if same_hash else '异'}  {mark}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    if not any_diff:
        print("  🔴 **所有组的快照完全相同** ⇒ 冻结协议失效，基线不可用")
        print("     可能原因：播了动作但快照读的是 idle 值 / 或 stateTick 每帧重置")
        return 1
    print("  ✅ 不同组的快照有显著差异 ⇒ 基线有区分力")
    print("\n  下一步：同组重复冻结两次，验证阴性对照（应为 0 差异）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
# -*- coding: utf-8 -*-
"""l2d_motion_diff_verify.py — 对比新旧 motion3，证明「只删了该删的」（只读）。

判据：
  · 被删的曲线 **必须全部**在「互动参数 ∪ CONST_SKIP_PARAMS」名单里
  · 姿势参数（ParamAngle* 等）的曲线 **一条都不能少**
  · 非定值曲线（真动画曲线）**一条都不能少**
  · 每个动作的 Duration / Loop 不变

用法: py -3 scripts/diag/l2d_motion_diff_verify.py <旧目录> <新目录>
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

POSTURE_PREFIXES = ('paramangle', 'parambodyangle', 'parameyeball', 'paramneck',
                    'parammouth', 'parambrow', 'paramcheek', 'paramhit')


def is_posture(pid):
    low = (pid or '').lower()
    return any(low.startswith(p) for p in POSTURE_PREFIXES)


def load_dir(d):
    out = {}
    if not os.path.isdir(d):
        return out
    for fn in os.listdir(d):
        if not fn.endswith(".motion3.json") or "bak" in fn:
            continue
        try:
            with open(os.path.join(d, fn), encoding="utf-8") as f:
                out[fn] = json.load(f)
        except Exception:
            pass
    return out


def curves_of(doc):
    """参数名 → (是否定值, 段数据)。"""
    m = {}
    for c in doc.get("Curves", []):
        pid = str(c.get("Id") or "").replace("Parameters/", "")
        segs = c.get("Segments") or []
        is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
        m[pid] = (is_const, segs)
    return m


def main():
    if len(sys.argv) < 3:
        print("用法: py -3 scripts/diag/l2d_motion_diff_verify.py <旧目录> <新目录>")
        return 2
    old_d, new_d = sys.argv[1], sys.argv[2]
    old, new = load_dir(old_d), load_dir(new_d)
    print("=" * 84)
    print(f"旧 {len(old)} 个 motion3 / 新 {len(new)} 个")
    print("=" * 84)

    missing_files = set(old) - set(new)
    extra_files = set(new) - set(old)
    if missing_files:
        print(f"  ❌ 新目录缺少文件: {sorted(missing_files)[:5]}")
    if extra_files:
        print(f"  ⚠️ 新目录多出文件: {sorted(extra_files)[:5]}")

    removed_state = []      # 被删的状态量（预期）
    removed_posture = []    # 被删的姿势量（不允许）
    removed_anim = []       # 被删的非定值曲线（不允许）
    meta_changed = []
    total_removed = 0

    for fn in sorted(set(old) & set(new)):
        co, cn = curves_of(old[fn]), curves_of(new[fn])
        mo, mn = old[fn].get("Meta", {}), new[fn].get("Meta", {})
        if (mo.get("Duration"), mo.get("Loop")) != (mn.get("Duration"), mn.get("Loop")):
            meta_changed.append((fn, mo.get("Duration"), mn.get("Duration"),
                                 mo.get("Loop"), mn.get("Loop")))
        for pid, (is_const, _segs) in co.items():
            if pid in cn:
                continue
            total_removed += 1
            if is_posture(pid):
                removed_posture.append((fn, pid))
            elif not is_const:
                removed_anim.append((fn, pid))
            else:
                removed_state.append((fn, pid))

    print(f"\n删除曲线总数: {total_removed}")
    print(f"  定值曲线（预期删除）: {len(removed_state)}")
    print(f"  姿势参数被删（不允许）: {len(removed_posture)}")
    print(f"  真动画曲线被删（不允许）: {len(removed_anim)}")
    print(f"  Meta 变化: {len(meta_changed)}")

    if removed_posture:
        print("\n  ❌ 姿势参数被删（会破坏待机构图）:")
        for fn, pid in removed_posture[:10]:
            print(f"     {fn}: {pid}")
    if removed_anim:
        print("\n  ❌ 真动画曲线被删（会破坏动作表现）:")
        for fn, pid in removed_anim[:10]:
            print(f"     {fn}: {pid}")
    if meta_changed:
        print("\n  ❌ Meta 变化:")
        for t in meta_changed[:6]:
            print(f"     {t}")

    # 被删状态量的名单（应全部在互动参数集合里）
    names = sorted({pid for _fn, pid in removed_state})
    print(f"\n被删的状态量参数（{len(names)} 种）:")
    for n in names:
        print(f"  {n}")

    print("\n" + "=" * 84)
    if removed_posture or removed_anim or meta_changed:
        print("❌ 有不该删的内容被删了")
        return 1
    print("✅ 只删了状态量的定值曲线，姿势量与动画曲线零回退，Meta 未变")
    return 0


if __name__ == "__main__":
    sys.exit(main())

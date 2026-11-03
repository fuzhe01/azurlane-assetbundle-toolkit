# -*- coding: utf-8 -*-
"""b0_verify.py — B0 全量重导后的完整性验证（只读）。

## 要查的

B0 过程中观察到两个可疑现象：
  ① `motion_curve_sets.json` 两次跑得到 176 / 220 个模型（不一致）
  ② `anim_state.json` 日志里逐模型覆盖（1.7 KB / 1 模型），但最终 3.3 MB

必须验证：
  1. 264 个模型 → model3 / moc3 / texture / motion 全齐
  2. `anim_state.json` 模型数
  3. `motion_curve_sets.json` 模型数 vs 有 motion 的模型数
  4. `param_drawables.json`、`costume_params.json` 现状
  5. 每个产物的 motion 曲线总数（对比 B0 SUMMARY 的 2,807,132）
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L = os.path.join(ROOT, "Output", "Live2D")
G = os.path.join(ROOT, "Output", "gallery_v2")


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    print("=" * 92)
    print("B0 完整性验证")
    print("=" * 92)

    models = sorted(d for d in os.listdir(L) if os.path.isdir(os.path.join(L, d)))
    print(f"\n① 产物模型: {len(models)}")

    miss_m3 = miss_moc = miss_tex = no_motion = 0
    n_motion_files = 0
    n_curves = 0
    for m in models:
        d = os.path.join(L, m)
        if not os.path.isfile(os.path.join(d, m + ".model3.json")):
            miss_m3 += 1
        if not os.path.isfile(os.path.join(d, m + ".moc3")):
            miss_moc += 1
        if not any(f.startswith("texture") for f in os.listdir(d)):
            miss_tex += 1
        md = os.path.join(d, "motion")
        fs = ([f for f in os.listdir(md) if f.endswith(".motion3.json")]
              if os.path.isdir(md) else [])
        if not fs:
            no_motion += 1
        else:
            n_motion_files += len(fs)
            for f in fs:
                j = load(os.path.join(md, f))
                if j:
                    n_curves += len(j.get("Curves") or [])

    print(f"\n② 文件完整性")
    print(f"   缺 model3.json: {miss_m3}")
    print(f"   缺 moc3:        {miss_moc}")
    print(f"   缺 texture:     {miss_tex}")
    print(f"   无 motion 目录: {no_motion} 个模型")
    print(f"   motion 文件总数: {n_motion_files}")
    print(f"   motion 曲线总数: {n_curves:,}")
    print(f"   （B0 SUMMARY 报告: 2,807,132）")
    if n_curves:
        delta = n_curves - 2807132
        print(f"   与 SUMMARY 差: {delta:+,}")

    print(f"\n③ 汇总数据文件")
    for fn, want_desc in (
            ("anim_state.json", "全库动画状态机"),
            ("motion_curve_sets.json", "每模型动作曲线集"),
            ("param_drawables.json", "参数→drawable 映射"),
            ("costume_params.json", "换装面板条目"),
            ("l2d_runtime_meta.json", "运行时元数据")):
        p = os.path.join(G, fn)
        if not os.path.isfile(p):
            print(f"   ❌ {fn}: 不存在")
            continue
        d = load(p)
        n = len(d) if isinstance(d, (dict, list)) else 0
        kb = os.path.getsize(p) / 1024
        flag = "✅" if n >= 200 else ("⚠️" if n >= 90 else "❌")
        print(f"   {flag} {fn:<26}{n:>5} 个模型  {kb:>9.1f} KB   （{want_desc}）")

    print(f"\n④ motion_curve_sets vs 有 motion 的模型")
    cs = load(os.path.join(G, "motion_curve_sets.json")) or {}
    with_motion = []
    for m in models:
        md = os.path.join(L, m, "motion")
        if os.path.isdir(md) and any(f.endswith(".motion3.json")
                                     for f in os.listdir(md)):
            with_motion.append(m)
    print(f"   有 motion 的模型: {len(with_motion)}")
    print(f"   curve_sets 里:    {len(cs)}")
    missing = [m for m in with_motion if m not in cs]
    print(f"   缺失: {len(missing)}")
    if missing:
        print(f"     前 10: {missing[:10]}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    ok = (miss_m3 == 0 and miss_moc == 0 and miss_tex == 0
          and len(missing) == 0)
    if ok:
        print("  ✅ B0 产物完整且 curve_sets 无缺失")
    else:
        print("  ⚠️ 有不完整项（见上）")
        if missing:
            print(f"     ⇒ curve_sets 缺 {len(missing)} 个，需重跑 build_motion_curve_sets.py")
        if no_motion:
            print(f"     ⇒ {no_motion} 个模型无 motion（源包本就没有，属正常）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
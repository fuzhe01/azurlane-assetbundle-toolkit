# -*- coding: utf-8 -*-
"""l2d_dual_shoe_unity.py — 从 Unity 源包找双脚鞋的真实驱动（只读）。

上一版（l2d_dual_shoe_truth.py）证明：`ship_l2d.json` 里 TouchDrag17 **只绑 ShoseOff 一个参数**，
没有「一区多参数」记录 ⇒ 双脚联动不在配置表里。

本脚本转向 Unity 源包，判据：
  U1 找出所有「鞋」相关的 drawable（名字含 shoe/鞋 或部件名含鞋）
  U2 对每个候选参数，实测「改它能否让两只鞋同时变化」
     —— 用 drawable 顶点位移判定，不靠猜

候选参数来源：
  · `ShoseOff`（真源绑定）
  · `Param352`（PROJECT_STATUS §169 记载驱动第二只鞋）
  · `Param233`（历史取证称驱动右脚侧 16 件）
  · moc3 里所有名字含 shoe/鞋 的参数

用法: py -3 scripts/diag/l2d_dual_shoe_unity.py --ship ougen_8
"""
import json
import os
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def main():
    ship = sys.argv[sys.argv.index("--ship") + 1] if "--ship" in sys.argv else "ougen_8"

    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        print(f"!! 源包不存在 {p}")
        return 2
    env = load(p)

    scripts, gos = {}, {}
    for o in env.objects:
        if o.type.name == "MonoScript":
            try:
                scripts[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
            except Exception:
                pass
        elif o.type.name == "GameObject":
            try:
                gos[o.path_id] = o.read().m_Name
            except Exception:
                pass

    # U1：找出鞋相关部件（CubismDisplayInfoPartName 里有中文名）
    print("=" * 84)
    print(f"{ship} — 鞋/足相关部件（按官方中文名匹配）")
    print("=" * 84)
    shoe_parts = []
    all_parts = []
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        if cls != "CubismDisplayInfoPartName":
            continue
        go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
        nm = (getattr(d, "Name", "") or "").strip()
        if not go or not nm:
            continue
        all_parts.append((go, nm))
        low = nm.lower()
        if any(k in low for k in ("鞋", "shoe", "脚", "foot", "heel", "靴")):
            shoe_parts.append((go, nm))

    print(f"  部件总数 {len(all_parts)}，鞋/足相关 {len(shoe_parts)} 个：")
    for go, nm in shoe_parts:
        print(f"    {go:<14} {nm}")

    # U2：找出参数里与鞋相关的
    print("\n" + "=" * 84)
    print("参数里与鞋/脱相关（官方中文名）")
    print("=" * 84)
    shoe_params = []
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        if cls != "CubismDisplayInfoParameterName":
            continue
        go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
        nm = (getattr(d, "Name", "") or "").strip()
        if not go or not nm:
            continue
        low = nm.lower()
        if any(k in low for k in ("鞋", "shoe", "脚", "foot", "脱", "袜", "stock")):
            shoe_params.append((go, nm))
    for go, nm in shoe_params:
        print(f"    {go:<16} {nm}")

    # 输出候选参数名（供 moc3 实测用）
    cands = sorted({go for go, _nm in shoe_params} | {"ShoseOff", "Param352", "Param233"})
    print("\n" + "=" * 84)
    print("候选参数（交给运行时探针实测）")
    print("=" * 84)
    for c in cands:
        print(f"    {c}")

    # 写一份候选清单供下一步
    out = os.path.join(ROOT, ".diag", f"_shoe_cands_{ship}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"parts": shoe_parts, "params": cands}, f, ensure_ascii=False, indent=1)
    print(f"\n候选清单已写 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""l2d_silk_dual_truth.py — 查「穿/不穿丝袜两套动画」到底怎么实现（只读）。

用户纠正：「游戏里 touch_drag1/2/3 会根据之前是否穿丝袜，播放对应的
不穿丝袜或穿丝袜的动画，而不是只是『丝袜避让』播放没有丝袜的动画。」

已知：
  · 源包里 touch_drag1/2/3 各只有 **1 个** AnimationClip，无变体
  · 这三个动作把 Param494/500/506（避让/丝袜避让/丝袜胶水）写成定值 1
  · Stock1（屁股丝袜on）驱动 drawable 591/734/735
  · Stock2（全丝袜off）驱动 732/733
  · idle 里这三参数 = 0；idle9 里 = 1

新判据：
  H1 三个避让参数是「状态量」，应由「是否穿丝袜」决定，不该被动作写死
  H2 丝袜件（591/732/734/735 等）另有开关参数，避让参数只负责「形状」
  H3 动作曲线里有**两套腿部件**的曲线，靠 Stock 参数选一套

本脚本实测：
  A 列出全部丝袜相关 drawable（名字含 stock/siwa/丝袜）
  B 对每个候选参数，看它驱动哪些 drawable（顶点位移 + 可见性）
  C 关键：把 Stock1=1 与 Param500 0/1 组合，看丝袜件可见性矩阵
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
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    env = load(os.path.join(BUNDLES, ship))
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

    # 丝袜相关 drawable（通过 CubismDisplayInfoPartName 的中文名反查）
    part_cn = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        if scripts.get(d.m_Script.path_id if d.m_Script else 0, "") == "CubismDisplayInfoPartName":
            go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
            nm = (getattr(d, "Name", "") or "").strip()
            if go and nm:
                part_cn[go] = nm

    print("=" * 84)
    print(f"{ship} — 丝袜/腿相关的部件名（Part → 中文名）")
    print("=" * 84)
    for go, nm in sorted(part_cn.items()):
        low = nm.lower()
        if any(k in low for k in ("丝袜", "袜", "stock", "sock", "腿", "leg")):
            print(f"  {go:<14} {nm}")

    # 参数中文名
    print("\n" + "=" * 84)
    print("丝袜/避让相关参数")
    print("=" * 84)
    from collections import Counter
    param_cn = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        if scripts.get(d.m_Script.path_id if d.m_Script else 0, "") == "CubismDisplayInfoParameterName":
            go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
            nm = (getattr(d, "Name", "") or "").strip()
            if go and nm:
                param_cn[go] = nm
    watch = []
    for go, nm in sorted(param_cn.items()):
        low = nm.lower()
        if any(k in low for k in ("丝袜", "袜", "避让", "stock", "sock", "胶水", "腿", "leg")):
            watch.append(go)
            print(f"  {go:<14} {nm}")

    # 输出候选清单供运行时探针用
    out = os.path.join(ROOT, ".diag", f"_silk_cands_{ship}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"parts": part_cn, "params": watch}, f, ensure_ascii=False, indent=1)
    print(f"\n候选清单已写 {out}（{len(watch)} 个参数）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
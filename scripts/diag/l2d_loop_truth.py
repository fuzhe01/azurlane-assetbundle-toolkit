# -*- coding: utf-8 -*-
"""l2d_loop_truth.py — 核实 Meta.Loop 是否来自真源（只读）。

用户问题 1：「全库 idle* 的 Meta.Loop=true 和真源一致吗？（循环是没错的，
游戏里也应该是循环，只是确认数据是不是来自真源）」

导出器代码：`"Loop": bool(getattr(muscle, "m_LoopTime", False))`
  ⇒ 来自 Unity AnimationClip 的 **m_LoopTime** 字段，不是按名字猜。

本脚本从源包直接读 m_LoopTime，与产物 motion3 的 Meta.Loop 逐条比对。
判据：
  · 一致率 100% ⇒ 来自真源
  · 有差异 ⇒ 找出哪些动作不一致
"""
import json
import os
import sys
import warnings
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")
LIVE2D = os.path.join(ROOT, "Output", "Live2D")


def main():
    ships = sys.argv[1:] or ["ougen_8"]
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    for ship in ships:
        src = os.path.join(BUNDLES, ship)
        out = os.path.join(LIVE2D, ship, "motion")
        if not os.path.isfile(src):
            print(f"!! {ship}: 源包不存在")
            continue
        if not os.path.isdir(out):
            print(f"!! {ship}: 无产物目录")
            continue

        env = load(src)
        clips = {}
        for o in env.objects:
            if o.type.name != "AnimationClip":
                continue
            try:
                d = o.read()
            except Exception:
                continue
            nm = getattr(d, "m_Name", "") or ""
            mc = getattr(d, "m_MuscleClip", None)
            loop = False
            if mc is not None:
                try:
                    loop = bool(getattr(mc, "m_LoopTime", False))
                except Exception:
                    pass
            clips[nm] = loop

        print("=" * 76)
        print(f"{ship} — 源包 AnimationClip {len(clips)} 个")
        print("=" * 76)

        same = diff = missing = 0
        diffs = []
        for fn in sorted(os.listdir(out)):
            if not fn.endswith(".motion3.json") or "bak" in fn:
                continue
            name = fn.replace(".motion3.json", "")
            try:
                with open(os.path.join(out, fn), encoding="utf-8") as f:
                    j = json.load(f)
            except Exception:
                continue
            prod = bool(j.get("Meta", {}).get("Loop"))
            if name not in clips:
                missing += 1
                continue
            if clips[name] == prod:
                same += 1
            else:
                diff += 1
                diffs.append((name, clips[name], prod))

        print(f"\n产物 motion3 与源包 m_LoopTime 比对：")
        print(f"  一致: {same}")
        print(f"  不一致: {diff}")
        print(f"  源包找不到同名 clip: {missing}")
        for d in diffs[:12]:
            print(f"    {d[0]:<24} 源={d[1]}  产物={d[2]}")

        # 源包里的 loop 分布
        c = Counter(clips.values())
        print(f"\n源包 m_LoopTime 分布: {dict(c)}")
        idle_loop = {k: v for k, v in clips.items() if k.startswith("idle")}
        print(f"idle* 的 m_LoopTime: {dict(Counter(idle_loop.values()))}")
        for k in sorted(idle_loop)[:8]:
            print(f"    {k:<16} loop={idle_loop[k]}")

        print("\n" + "=" * 76)
        if diff == 0 and missing == 0:
            print("  ✅ Meta.Loop 与源包 m_LoopTime **逐条一致** ⇒ 确实来自真源")
        else:
            print("  ⚠️ 存在不一致，需逐条查")

    return 0


if __name__ == "__main__":
    sys.exit(main())

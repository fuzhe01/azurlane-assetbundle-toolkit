# -*- coding: utf-8 -*-
"""l2d_drag1_clips.py — 查 touch_drag1/2/3 是否有「穿丝袜/不穿丝袜」两套动画（只读）。

用户纠正：「游戏里动作 touch_drag1/2/3 会根据**之前是否穿丝袜**播放对应的
不穿丝袜或者穿丝袜的动画，而不是只是『丝袜避让』播放没有丝袜的动画。」

判据：Unity 源包里 touch_drag1 相关的 AnimationClip 有几个？
  · 若只有 1 个 ⇒ 单套动画（我上一轮的结论）
  · 若有 2 个（名字带 stock/siwa 或不同变体）⇒ 双套动画，按状态选
另外查 AnimatorController 的状态机里，是否有「根据参数分支」的转移。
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

    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        print(f"!! 源包不存在 {p}")
        return 2
    env = load(p)

    clips = []
    controllers = []
    for o in env.objects:
        t = o.type.name
        if t == "AnimationClip":
            try:
                d = o.read()
            except Exception:
                continue
            clips.append(getattr(d, "m_Name", "") or "")
        elif t == "AnimatorController":
            try:
                controllers.append(o.read())
            except Exception:
                pass

    print("=" * 84)
    print(f"{ship} — AnimationClip 共 {len(clips)} 个")
    print("=" * 84)

    # 找 drag1/2/3 相关的
    print("\n与 touch_drag1/2/3 相关的 clip：")
    for c in sorted(clips):
        low = c.lower()
        if any(k in low for k in ("drag1", "drag2", "drag3")):
            print(f"  {c}")

    print("\n含 stock/siwa/丝袜/silk 的 clip：")
    for c in sorted(clips):
        low = c.lower()
        if any(k in low for k in ("stock", "siwa", "silk", "sock")):
            print(f"  {c}")

    print("\n全部 clip 名（前 60）：")
    for c in sorted(clips)[:60]:
        print(f"  {c}")

    # AnimatorController 状态机
    print("\n" + "=" * 84)
    print(f"AnimatorController 共 {len(controllers)} 个")
    print("=" * 84)
    for ac in controllers:
        try:
            name = getattr(ac, "m_Name", "") or "?"
            states = getattr(ac, "m_AnimationClips", None)
            print(f"\n  controller={name}")
            # 找状态机里的参数
            try:
                layers = ac.m_Controller.m_Layers
                for L in layers:
                    sm = L.m_StateMachine
                    pnames = [p.m_Name for p in (sm.m_States or [])][:20]
                    print(f"    layer 状态: {pnames}")
            except Exception as e:
                print(f"    (读 layers 失败: {str(e)[:60]})")
            # 参数表
            try:
                ps = ac.m_Controller.m_AnimatorParameters
                print(f"    参数: {[(p.m_Name, p.m_Type) for p in ps]}")
            except Exception as e:
                print(f"    (读参数失败: {str(e)[:60]})")
        except Exception as e:
            print(f"  !! {str(e)[:80]}")

    # 关键：看是否有「同名的不同变体」
    print("\n" + "=" * 84)
    print("按基名分组（看是否有变体）")
    print("=" * 84)
    from collections import defaultdict
    groups = defaultdict(list)
    for c in clips:
        base = c.lower()
        for k in ("_hx", "_n", "_2", "_3", "_on", "_off", "stock", "siwa"):
            if base.endswith(k):
                groups[base[:-len(k)]].append(c)
                break
        else:
            groups[base].append(c)
    multi = {k: v for k, v in groups.items() if len(v) > 1}
    if multi:
        for k, v in sorted(multi.items())[:15]:
            print(f"  {k}: {v}")
    else:
        print("  （没有同名变体）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
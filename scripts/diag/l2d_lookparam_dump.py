# -*- coding: utf-8 -*-
"""l2d_lookparam_dump.py — dump CubismLookParameter（眼神/头部跟随的轴与幅度真源）。

背景：项目前端直接每帧写 ParamEyeBallX/Y，幅度是写死的；
而 Unity 源包里 CubismLookParameter 明确给出 Axis + Factor（每个参数各自的增益）。
本脚本只读，用来判断「前端幅度 vs 游戏真源」差多少。
"""
import os
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def dump(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BASE, ship)
    if not os.path.isfile(p):
        print(f"!! 缺源包 {ship}")
        return
    env = load(p)
    sc, gos = {}, {}
    for o in env.objects:
        if o.type.name == "MonoScript":
            sc[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
        elif o.type.name == "GameObject":
            gos[o.path_id] = o.read().m_Name

    print(f"== {ship}")
    n = 0
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = sc.get(d.m_Script.path_id if d.m_Script else 0, "")
        if cls != "CubismLookParameter":
            continue
        go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
        axis = getattr(d, "Axis", None)
        factor = getattr(d, "Factor", None)
        axis_name = {0: "X", 1: "Y", 2: "Z"}.get(axis, str(axis))
        print(f"   GO={go:<22} Axis={axis_name:<3} Factor={factor}")
        n += 1
    if n == 0:
        print("   （无 CubismLookParameter）")


def main():
    ships = sys.argv[1:] or ["ougen_8"]
    for s in ships:
        dump(s)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

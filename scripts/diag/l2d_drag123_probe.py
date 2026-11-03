# -*- coding: utf-8 -*-
"""l2d_drag123_probe.py — 查 touch_drag1/2/3 为何播「没穿丝袜」的动画（只读）。

用户描述：
  「在 Stock1 ▸ on 的情况下触发 touch_drag1/2/3，这三个动作都播的是
    不穿丝袜时候的动画，播完后丝袜还在。」

可能原因：
  R1 这三个动作的 motion3 里**有**丝袜相关曲线（定值 0），播时把丝袜关掉
  R2 动作曲线没有丝袜参数，但动作**烘焙的动画内容**本身是光腿姿态
     （即美术做动作时就是光腿，动画里的腿部顶点/贴图就是光腿）
  R3 有别的参数（如 Stock2 / Param102 丝袜切换）在这三个动作里被写

判据：列出这三个 motion3 里所有与「丝袜/腿」相关的曲线及其值序列，
      并与 idle（穿丝袜时）对比。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")

# 丝袜/腿部相关参数（含官方中文名匹配到的）
WATCH_PREFIX = ("stock", "siwa", "丝袜", "leg", "thigh", "shose", "shoe")


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"

    # 先从 Unity 源包拿「参数 ID → 中文名」，用于识别丝袜相关参数
    import warnings
    warnings.filterwarnings("ignore")
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    src = os.path.join(BUNDLES, ship)
    param_cn = {}
    if os.path.isfile(src):
        env = load(src)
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
        for o in env.objects:
            if o.type.name != "MonoBehaviour":
                continue
            try:
                d = o.read()
            except Exception:
                continue
            if scripts.get(d.m_Script.path_id if d.m_Script else 0, "") != "CubismDisplayInfoParameterName":
                continue
            go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
            nm = (getattr(d, "Name", "") or "").strip()
            if go and nm:
                param_cn[go] = nm

    # 找出所有「丝袜/腿」相关参数
    watch = set()
    for pid, nm in param_cn.items():
        low = nm.lower()
        if any(k in low for k in ("丝袜", "袜子", "stock", "腿", "leg", "thigh")):
            watch.add(pid)
            print(f"  相关参数: {pid:<12} {nm}")
    for extra in ("Stock1", "Stock2", "Param102", "ShoseOff"):
        watch.add(extra)

    print(f"\n监视参数 {len(watch)} 个: {sorted(watch)}\n")

    mdir = os.path.join(LIVE2D, ship, "motion")
    if not os.path.isdir(mdir):
        print(f"!! 无 {mdir}")
        return 2

    print("=" * 88)
    print("touch_drag1/2/3 与 idle 的丝袜相关曲线对比")
    print("=" * 88)

    targets = ["idle", "touch_drag1", "touch_drag2", "touch_drag3",
               "touch_idle14", "idle9"]
    for name in targets:
        f = os.path.join(mdir, name + ".motion3.json")
        if not os.path.isfile(f):
            print(f"\n{name}: 文件不存在")
            continue
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception as e:
            print(f"\n{name}: 解析失败 {e}")
            continue
        curves = d.get("Curves", [])
        hits = []
        for c in curves:
            pid = str(c.get("Id") or "").replace("Parameters/", "")
            if pid not in watch:
                continue
            segs = c.get("Segments") or []
            vals = [segs[i] for i in range(2, len(segs), 3)] if len(segs) > 2 else []
            is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
            hits.append((pid, param_cn.get(pid, ""), is_const,
                         vals[0] if vals else None, vals[-1] if vals else None,
                         len(segs)))
        print(f"\n{name}: 共 {len(curves)} 条曲线，其中丝袜/腿相关 {len(hits)} 条")
        for h in hits:
            print(f"   {h[0]:<14} {h[1]:<16} {'定值' if h[2] else '动画'} "
                  f"first={h[3]} last={h[4]} segs={h[5]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""l2d_hitarea_truth_gap.py — 为什么真源清单缺这 3 个模型（只读，UnityPy）。

核心疑问：
  `.diag/hitareas_truth.json` 有 264 个模型，但 **ougen_8 / qiershazhi_2 /
  yilishabai_6 都不在里面**，而它们正是我们唯一有产物的 3 个模型。
  可它们在 model3.json 里有 44/26/3 个 HitAreas。

本脚本直接读源包，查这 3 个模型的 CubismRaycastable 到底在不在：
  ① 源包里有没有这 3 个 bundle
  ② 它们的 MonoBehaviour 里 CubismRaycastable 有几个、宿主 GameObject 名是什么
  ③ 对比一个「真源里有」的模型（abeikelongbi_3）作为阳性对照
"""
import json
import os
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")

TARGETS = ["ougen_8", "qiershazhi_2", "yilishabai_6"]
CONTROL = ["abeikelongbi_3", "aerbien_3"]


def inspect(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        return {"err": "bundle 不存在"}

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

    # 统计各类
    cls_count = {}
    raycast = []
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        if not cls:
            continue
        cls_count[cls] = cls_count.get(cls, 0) + 1
        if "Raycastable" in cls or "Raycaster" in cls:
            go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
            raycast.append((cls, go))

    return {"cls": cls_count, "raycast": raycast,
            "total_mb": sum(cls_count.values())}


def main():
    print("=" * 92)
    print("真源清单缺口排查")
    print("=" * 92)

    print("\n【目标：我们唯一有产物的 3 个模型】")
    for s in TARGETS:
        r = inspect(s)
        print(f"\n  {s}")
        if r.get("err"):
            print(f"    ❌ {r['err']}")
            continue
        rc = r["raycast"]
        print(f"    MonoBehaviour 总数 {r['total_mb']}")
        print(f"    Raycastable/Raycaster 组件: {len(rc)} 个")
        if rc:
            for cls, go in rc[:12]:
                print(f"      {cls:<26} ← {go}")
        # 关键类是否存在
        keys = {k: v for k, v in r["cls"].items()
                if any(x in k for x in ("Raycast", "CubismModel", "Live2dChar"))}
        print(f"    相关类: {keys}")

    print("\n" + "-" * 92)
    print("【阳性对照：真源清单里有记录的模型】")
    for s in CONTROL:
        r = inspect(s)
        print(f"\n  {s}")
        if r.get("err"):
            print(f"    ❌ {r['err']}")
            continue
        rc = r["raycast"]
        print(f"    MonoBehaviour 总数 {r['total_mb']}")
        print(f"    Raycastable/Raycaster 组件: {len(rc)} 个")
        for cls, go in rc[:12]:
            print(f"      {cls:<26} ← {go}")

    # 真源清单里到底有哪些 key
    truth_p = os.path.join(ROOT, ".diag", "hitareas_truth.json")
    if os.path.isfile(truth_p):
        with open(truth_p, encoding="utf-8") as f:
            truth = json.load(f)
        print("\n" + "=" * 92)
        print("真源清单的 key 形态")
        print("=" * 92)
        ks = sorted(truth)
        print(f"  共 {len(ks)} 个 key")
        print(f"  前 12: {ks[:12]}")
        print(f"  后 12: {ks[-12:]}")
        for t in TARGETS:
            print(f"  '{t}' 在清单里? {t in truth}")
        # 有没有带 _hx 后缀
        hx = [k for k in ks if "_hx" in k or "_ex" in k]
        print(f"  带变体后缀的: {len(hx)} 个，例 {hx[:6]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
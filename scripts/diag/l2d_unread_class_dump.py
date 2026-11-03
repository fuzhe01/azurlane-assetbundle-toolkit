# -*- coding: utf-8 -*-
"""l2d_unread_class_dump.py — dump 未读 Cubism 类的实际字段值（只读）。

目的：`l2d_unity_class_audit.py` 只告诉你「有哪些类没读」，
本脚本回答「那些类里装的是什么数据、缺了它会有什么表现」。

用法: py -3 scripts/diag/l2d_unread_class_dump.py --ship ougen_8
"""
import argparse
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")

TARGETS = [
    "Live2dChar", "CubismPartColorsEditor", "CubismMouthController",
    "CubismCriSrcMouthInput", "CubismLookParameter", "CubismMaskController",
    "CubismParameter", "CubismPart", "CubismDisplayInfoParameterName",
    "CubismDisplayInfoPartName", "CubismRenderer", "CubismDrawable",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ship", default="ougen_8")
    ap.add_argument("--limit", type=int, default=2, help="每个类 dump 几个样本")
    args = ap.parse_args()

    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    path = None
    for n in os.listdir(BUNDLES):
        if args.ship.lower() in n.lower():
            path = os.path.join(BUNDLES, n)
            break
    if not path:
        print(f"!! 未找到 {args.ship} 源包")
        return 2

    env = load(path)
    scripts, gos, mbs = {}, {}, []
    for o in env.objects:
        t = o.type.name
        if t == "MonoScript":
            scripts[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
        elif t == "GameObject":
            gos[o.path_id] = o.read().m_Name
        elif t == "MonoBehaviour":
            mbs.append(o)

    by_class = {}
    for o in mbs:
        try:
            d = o.read()
            cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        except Exception:
            continue
        if cls in TARGETS:
            by_class.setdefault(cls, []).append((d, o))

    print(f"源包: {os.path.basename(path)}\n")
    for cls in TARGETS:
        items = by_class.get(cls, [])
        if not items:
            continue
        print("=" * 76)
        print(f"## {cls}  （共 {len(items)} 个）")
        for d, o in items[:args.limit]:
            go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
            print(f"  -- GameObject={go!r} path_id={o.path_id}")
            try:
                raw = d.__dict__
            except Exception:
                raw = {}
            for k, v in raw.items():
                if k.startswith("_"):
                    continue
                s = repr(v)
                if len(s) > 220:
                    s = s[:220] + f"...(len={len(s)})"
                print(f"       {k} = {s}")
        # 统计某类字段的取值分布（帮助判断语义）
        if cls in ("CubismPartColorsEditor", "CubismLookParameter", "CubismMouthController"):
            vals = Counter()
            for d, _ in items:
                for k, v in getattr(d, "__dict__", {}).items():
                    if k.startswith("_"):
                        continue
                    vals[f"{k}={repr(v)[:40]}"] += 1
            print(f"  字段取值分布（{len(items)} 个实例）:")
            for k, n in vals.most_common(12):
                print(f"       {n:>4}  {k}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

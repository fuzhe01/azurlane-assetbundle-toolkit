# -*- coding: utf-8 -*-
"""l2d_unity_class_audit.py — 枚举源包里全部 Live2D/Cubism 相关的 MonoBehaviour 类，
对照项目已提取的类，找出「游戏里有、我们没读」的数据（只读）。

背景：Unity 版 Live2D 把 model3/physics3/moc3 都转成了 MonoBehaviour
（CubismModel / CubismPhysicsController / CubismRaycastable ...）。
所以「还有什么没提取」= 「还有哪些类名没出现在我们的脚本里」。

判据：类名来自 MonoScript 的 m_ClassName（权威），不是按字段猜。
用法: py -3 scripts/diag/l2d_unity_class_audit.py --ship ougen_8 [--ship ...]
"""
import argparse
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles")

# 项目脚本里已经读过的 Cubism 类（人工维护，来自 grep）
CONSUMED = {
    "CubismModel", "CubismPhysicsController", "CubismRaycastable",
    "CubismRenderController", "CubismMoc", "CubismUpdateController",
}


def find_bundle(ship):
    """在 live2d 类目下按名字找源包。"""
    base = os.path.join(BUNDLES, "live2d")
    if not os.path.isdir(base):
        return []
    hits = []
    for name in os.listdir(base):
        if ship.lower() in name.lower():
            hits.append(os.path.join(base, name))
    return hits


def scan(bundle_path):
    from UnityPy import load
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    env = load(bundle_path)
    scripts = {}
    gos = {}
    mbs = []
    for o in env.objects:
        t = o.type.name
        if t == "MonoScript":
            d = o.read()
            scripts[o.path_id] = (getattr(d, "m_ClassName", "") or "")
        elif t == "GameObject":
            gos[o.path_id] = o.read().m_Name
        elif t == "MonoBehaviour":
            mbs.append(o)
    cnt = Counter()
    samples = {}
    for o in mbs:
        try:
            d = o.read()
            sp = d.m_Script.path_id if d.m_Script else 0
        except Exception:
            continue
        cls = scripts.get(sp, "")
        if not cls:
            continue
        cnt[cls] += 1
        if cls not in samples:
            samples[cls] = gos.get(getattr(d, "m_GameObject", None).path_id
                                   if getattr(d, "m_GameObject", None) else 0, "")
    return cnt, samples, len(mbs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ship", action="append", default=[])
    args = ap.parse_args()
    ships = args.ship or ["ougen_8"]

    if not os.path.isdir(BUNDLES):
        print(f"!! 源目录不存在: {BUNDLES}")
        return 2

    grand = Counter()
    for ship in ships:
        bs = find_bundle(ship)
        if not bs:
            print(f"[{ship}] 未找到源包")
            continue
        for b in bs:
            try:
                cnt, samples, total = scan(b)
            except Exception as e:
                print(f"[{ship}] {os.path.basename(b)} 读取失败: {e}")
                continue
            print(f"\n[{ship}] {os.path.basename(b)} — MonoBehaviour {total} 个")
            cub = [(c, n) for c, n in cnt.items() if "cubism" in c.lower()
                   or "live2d" in c.lower() or "physics" in c.lower()]
            cub.sort(key=lambda x: -x[1])
            print(f"  Live2D 相关类 {len(cub)} 种：")
            for c, n in cub:
                mark = "✅ 已读" if c in CONSUMED else "❌ 未读"
                print(f"    {mark}  {c:<42}{n:>5}   样本GO={samples.get(c,'')}")
                grand[c] += n
            other = [(c, n) for c, n in cnt.items() if not any(
                k in c.lower() for k in ("cubism", "live2d", "physics"))]
            other.sort(key=lambda x: -x[1])
            if other:
                print(f"  其它 MonoBehaviour 类（前 10）: {other[:10]}")

    print("\n" + "=" * 74)
    unread = [(c, n) for c, n in grand.items() if c not in CONSUMED]
    unread.sort(key=lambda x: -x[1])
    print(f"汇总：{len(grand)} 种 Live2D 相关类，未读 {len(unread)} 种")
    for c, n in unread:
        print(f"  ❌ {c:<44}{n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

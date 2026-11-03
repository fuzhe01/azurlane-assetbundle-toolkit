# -*- coding: utf-8 -*-
"""l2d_displayname_audit.py — 审计 CubismDisplayInfoParameterName / PartName 的官方中文名。

背景：源包里 582 个参数 + 310 个部件都带官方中文名（如 Param9='下臂旋转'、
Part225='口红 留下吻痕'），但产物 `costume_params.json` 的 label 字段只是回填内部 ID，
前端参数面板显示的是 `Param436` 这种不可读的名字。

本脚本只读，统计全库覆盖率，判断是否值得接入。
用法: py -3 scripts/diag/l2d_displayname_audit.py [--limit N]
"""
import argparse
import os
import sys
import warnings
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def scan(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        return None
    env = load(p)
    sc, gos = {}, {}
    for o in env.objects:
        if o.type.name == "MonoScript":
            sc[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
        elif o.type.name == "GameObject":
            gos[o.path_id] = o.read().m_Name

    pn, pt = {}, {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = sc.get(d.m_Script.path_id if d.m_Script else 0, "")
        if cls not in ("CubismDisplayInfoParameterName", "CubismDisplayInfoPartName"):
            continue
        go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
        nm = getattr(d, "Name", "") or ""
        if not nm or not go:
            continue
        if cls == "CubismDisplayInfoParameterName":
            pn[go] = nm
        else:
            pt[go] = nm
    return pn, pt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只扫前 N 个模型，0=全库")
    args = ap.parse_args()

    ships = sorted(os.listdir(BUNDLES))
    if args.limit:
        ships = ships[:args.limit]

    print("=" * 88)
    print(f"CubismDisplayInfo 中文名覆盖率（扫描 {len(ships)} 个源包）")
    print("=" * 88)

    tot_p = tot_pn = tot_t = tot_tn = 0
    has_p = has_t = 0
    samples = []
    for i, ship in enumerate(ships, 1):
        r = scan(ship)
        if r is None:
            continue
        pn, pt = r
        if pn:
            has_p += 1
            tot_pn += len(pn)
        if pt:
            has_t += 1
            tot_tn += len(pt)
        if len(samples) < 5 and pn:
            samples.append((ship, list(pn.items())[:3]))

    print(f"\n有参数中文名的模型: {has_p}/{len(ships)}")
    print(f"参数中文名条目合计: {tot_pn}")
    print(f"有部件中文名的模型: {has_t}/{len(ships)}")
    print(f"部件中文名条目合计: {tot_tn}")

    print("\n样例（模型 → 参数中文名）:")
    for ship, items in samples:
        print(f"  {ship:<18} {items}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if tot_pn == 0:
        print("  ❌ 全库无参数中文名，不值得接入")
        return 1
    print(f"  ✅ 全库 {tot_pn} 条参数中文名 + {tot_tn} 条部件中文名可用")
    print("  ⇒ 前端参数面板可显示「下臂旋转」而不是「Param9」，零推断、纯真源")
    return 0


if __name__ == "__main__":
    sys.exit(main())

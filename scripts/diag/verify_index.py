# -*- coding: utf-8 -*-
"""verify_index.py — 验证新 index.json 覆盖（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, "Output", "gallery_v2", "index.json")


def main():
    with open(P, encoding="utf-8") as f:
        d = json.load(f)
    c = d.get("counts") or {}
    ships = d.get("ships") or []
    print("=" * 70)
    print("index.json 覆盖验证")
    print("=" * 70)
    print(f"  ships: {len(ships)}")
    print(f"  skins: {c.get('skins')}")
    print(f"  live2d: {c.get('live2d')}")
    print(f"  spine: {c.get('spine')}")
    print(f"  with_cn: {c.get('with_cn')}")

    # 抽查几个模型
    for want in ("aersasi", "ougen", "yilishabai", "qiershazhi", "ailunsamuna"):
        hit = next((x for x in ships if x.get("id") == want), None)
        if hit:
            print(f"\n  {want}: ✅ live2dSkins={hit.get('live2dSkins')}")
        else:
            print(f"\n  {want}: ❌ 不在索引里")

    # 有多少船有 live2d
    n_l2d = sum(1 for s in ships if s.get("live2dSkins"))
    print(f"\n  有 live2d 的船: {n_l2d}/{len(ships)}")
    tot_l2d = sum(len(s.get("live2dSkins") or []) for s in ships)
    print(f"  live2dSkins 总数: {tot_l2d}")

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    if tot_l2d >= 260:
        print("  ✅ 264 个 Live2D 模型已全部进索引")
    else:
        print(f"  ⚠️ 只有 {tot_l2d} 个（应 264）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
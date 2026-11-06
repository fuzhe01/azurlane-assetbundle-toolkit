# -*- coding: utf-8 -*-
"""diag_truth_keys.py — 核对真源清单的 key 与源包实际文件（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")
AB = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def main():
    with open(TRUTH, encoding="utf-8") as f:
        t = json.load(f)
    ks = sorted(t)
    print(f"真源清单: {len(ks)} 个 key")
    print(f"  前 8: {ks[:8]}")
    print(f"  后 8: {ks[-8:]}")
    for x in ("ougen_8", "qiershazhi_2", "yilishabai_6"):
        print(f"  {x!r} 在清单里? {x in t}")

    ab = sorted(os.listdir(AB)) if os.path.isdir(AB) else []
    print(f"\n源包 live2d: {len(ab)} 个文件")
    print(f"  前 8: {ab[:8]}")
    for x in ("ougen_8", "qiershazhi_2", "yilishabai_6"):
        print(f"  源包里有 {x!r}? {x in ab}")

    print("\n清单 key 与源包的差集：")
    only_truth = sorted(set(ks) - set(ab))
    only_ab = sorted(set(ab) - set(ks))
    print(f"  只在清单不在源包: {len(only_truth)} 个，例 {only_truth[:8]}")
    print(f"  只在源包不在清单: {len(only_ab)} 个，例 {only_ab[:8]}")
    if only_ab:
        print("\n  ⇒ 这些源包**没被提取**（可能就是缺的那批）：")
        for x in only_ab[:20]:
            print(f"     {x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
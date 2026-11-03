# -*- coding: utf-8 -*-
"""l2d_motion_dress_curves.py — 检查动作曲线是否驱动装扮参数（只读，磁盘层）。

用户报：「播放某些动作时某些参数只有默认值了（应该与播放前的参数有关，
比如动作前角色穿着丝袜，动作播放时角色也应该穿着丝袜）」。

可能原因：
  R1 动作曲线**显式写了**这些参数（那就是源模型行为，不是 bug）
  R2 导出时把「定值曲线」当默认值丢了（ConstantClip 未导出）
  R3 前端在动作播放时把无曲线参数复位成默认值（我们自己的逻辑）

判据：直接扫 motion3.json，看 Stock1/ShoseOff 等是否出现在 Curves 里，
以及若出现，其值序列是什么（0→0 / 1→1 还是 1→0 的渐变）。
"""
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")

WATCH = ["Stock1", "Stock2", "ShoseOff", "Cloth1", "Cloth2", "Cloth3",
         "BondEyes", "ShowStar", "KissShow"]


def main():
    ships = sys.argv[1:] or ["ougen_8"]
    for ship in ships:
        mdir = os.path.join(LIVE2D, ship, "motion")
        if not os.path.isdir(mdir):
            print(f"!! {ship}: 无 motion 目录")
            continue
        print("=" * 78)
        print(f"## {ship}")
        print("=" * 78)

        hits = defaultdict(list)
        nfile = 0
        for fn in sorted(os.listdir(mdir)):
            if not fn.endswith(".motion3.json") or "bak" in fn:
                continue
            nfile += 1
            try:
                with open(os.path.join(mdir, fn), encoding="utf-8") as f:
                    d = json.load(f)
            except Exception:
                continue
            for c in d.get("Curves", []):
                pid = str(c.get("Id") or "").replace("Parameters/", "")
                if pid not in WATCH:
                    continue
                segs = c.get("Segments") or []
                vals = [segs[i] for i in range(2, len(segs), 3)] if len(segs) > 2 else []
                hits[pid].append({
                    "motion": fn.replace(".motion3.json", ""),
                    "target": c.get("Target"),
                    "first": vals[0] if vals else None,
                    "last": vals[-1] if vals else None,
                    "nseg": len(segs),
                })

        print(f"motion3 文件 {nfile} 个\n")
        if not hits:
            print("  ✅ 没有任何动作曲线驱动这些装扮参数")
            print("     ⇒ 若画面仍掉装扮，问题在前端复位逻辑，不是源数据")
            continue

        for pid, arr in hits.items():
            print(f"\n  {pid}: 被 {len(arr)} 个动作驱动")
            for h in arr[:8]:
                print(f"     {h['motion']:<22} first={h['first']} last={h['last']} segs={h['nseg']}")

        # 判定：这些曲线是「恒定为 0」还是「真的有值」
        print("\n" + "-" * 78)
        print("判定：曲线是恒定为 0（把装扮关掉）还是保持非零")
        print("-" * 78)
        for pid, arr in hits.items():
            zeros = sum(1 for h in arr if h["first"] == 0 and h["last"] == 0)
            nonz = sum(1 for h in arr if (h["last"] or 0) != 0)
            print(f"  {pid:<14} 恒 0: {zeros:<3} 末值非零: {nonz:<3} 总: {len(arr)}")
            if zeros and zeros == len(arr):
                print("     ⚠️ 全部恒 0 ⇒ 这些动作**主动关闭**该装扮（源模型行为）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

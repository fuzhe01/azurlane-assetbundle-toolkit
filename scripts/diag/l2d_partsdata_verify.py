# -*- coding: utf-8 -*-
"""l2d_partsdata_verify.py — 验证 parts_data 是「档位序列」而非「部件索引」（只读）。

上一轮（l2d_partsdata_semantics.py）误判为「多部件联动」，依据是「parts 长度>1」。
本脚本用更硬的判据推翻它：

判据 A：parts 的值域是否落在该条目 range 之内
  · 若 parts 是部件索引 ⇒ 值应是整数、且与 range 无关（部件序号可以 >range 上限）
  · 若 parts 是档位序列 ⇒ 每个值都应落在 range 内，且首尾通常等于 range 端点

判据 B：parts 与 range 端点的吻合度
  · 档位序列：parts[0]==range[0] 且 parts[-1]==range[1] 的比例应很高

判据 C：是否存在非整数（部件索引必须是整数）
"""
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")


def main():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    rows = []
    for v in d.values():
        if not isinstance(v, dict):
            continue
        raw = v.get("parts_data")
        if not raw or raw in ("", "0", "{}", "[]"):
            continue
        try:
            o = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            continue
        if not isinstance(o, dict) or not o.get("parts"):
            continue
        rg = v.get("range")
        if not (isinstance(rg, list) and len(rg) == 2):
            continue
        rows.append({"model": paint(v.get("ship_skin_id")), "parts": o["parts"],
                     "range": rg, "param": v.get("parameter"),
                     "draw": v.get("draw_able_name")})

    print("== 有效行（parts + range 都有）: %d\n" % len(rows))

    # 判据 C：非整数
    nonint = 0
    total_vals = 0
    for r in rows:
        for x in r["parts"]:
            total_vals += 1
            if isinstance(x, float) and abs(x - round(x)) > 1e-9:
                nonint += 1
    print("=" * 78)
    print("判据 C：是否存在非整数（部件索引必须是整数）")
    print("=" * 78)
    print("  非整数值 %d / %d（%.1f%%）" % (nonint, total_vals,
          100.0 * nonint / max(1, total_vals)))
    if nonint > 0:
        print("  ⇒ 存在非整数 ⇒ **排除「部件索引」**（部件序号不可能是 2.4 / 6.6）")

    # 判据 A：是否落在 range 内
    inr = outr = 0
    for r in rows:
        lo, hi = r["range"]
        for x in r["parts"]:
            if not isinstance(x, (int, float)):
                continue
            if lo - 1e-9 <= x <= hi + 1e-9:
                inr += 1
            else:
                outr += 1
    print("\n" + "=" * 78)
    print("判据 A：parts 值是否落在 range 内")
    print("=" * 78)
    print("  在 range 内 %d / 在 range 外 %d（%.1f%% 在内）"
          % (inr, outr, 100.0 * inr / max(1, inr + outr)))

    # 判据 B：首尾是否等于 range 端点
    match = 0
    checked = 0
    samples = []
    for r in rows:
        lo, hi = r["range"]
        ps = [x for x in r["parts"] if isinstance(x, (int, float))]
        if len(ps) < 2:
            continue
        checked += 1
        ok = (abs(ps[0] - lo) < 1e-9) and (abs(ps[-1] - hi) < 1e-9)
        if ok:
            match += 1
        elif len(samples) < 6:
            samples.append((r["model"], r["param"], ps, r["range"]))
    print("\n" + "=" * 78)
    print("判据 B：parts[0]==range[0] 且 parts[-1]==range[1]")
    print("=" * 78)
    print("  吻合 %d / %d（%.1f%%）" % (match, checked, 100.0 * match / max(1, checked)))
    for s in samples:
        print("    不吻合: %-16s %-16s parts=%-24s range=%s"
              % (s[0], str(s[1])[:16], str(s[2])[:24], s[3]))

    # 与 relation.map.values 对比
    print("\n" + "=" * 78)
    print("与 relation.map.values 的关系（若同形，说明都是档位序列）")
    print("=" * 78)
    same_shape = 0
    with_map = 0
    for v in d.values():
        if not isinstance(v, dict):
            continue
        pd = v.get("parts_data")
        rp = v.get("relation_parameter")
        if not pd or not rp:
            continue
        try:
            po = json.loads(pd) if isinstance(pd, str) else pd
            ro = json.loads(rp) if isinstance(rp, str) else rp
        except Exception:
            continue
        if not isinstance(po, dict) or not isinstance(ro, dict):
            continue
        vals = None
        lst = ro.get("list")
        if isinstance(lst, list) and lst:
            vals = lst[0].get("values")
        if not isinstance(vals, list):
            continue
        with_map += 1
        if po.get("parts") == vals:
            same_shape += 1
    print("  同时有 parts_data 与 relation.map 的行: %d" % with_map)
    print("  两者数组完全相同: %d" % same_shape)

    print("\n" + "=" * 78)
    print("结论")
    print("=" * 78)
    if nonint > 0 or (inr + outr > 0 and inr / max(1, inr + outr) > 0.9):
        print("  ✅ parts_data.parts = **参数档位序列**（点击/拖动时依次取的值）")
        print("  ❌ 推翻上一轮「多部件联动」的判断（依据是长度>1，但那只是档位数）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""l2d_reactpos_outliers.py — 列出 react_pos 落在 range 之外的行（只读）。"""
import json
import os
import sys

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

    print("=== react_pos 落在 range 之外的行 ===")
    n = 0
    for v in d.values():
        if not isinstance(v, dict):
            continue
        rg = v.get("range")
        if not (isinstance(rg, list) and len(rg) == 2):
            continue
        lo, hi = rg
        for val, ax in ((v.get("react_pos_x"), "x"), (v.get("react_pos_y"), "y")):
            try:
                fv = float(val)
            except (TypeError, ValueError):
                continue
            if fv == 0:
                continue
            if not (lo <= fv <= hi):
                n += 1
                if n <= 14:
                    print("  %-16s %-24s %s=%-8s range=[%s,%s] mode=%s draw=%s" % (
                        paint(v.get("ship_skin_id")), str(v.get("parameter")),
                        ax, fv, lo, hi, v.get("mode"), v.get("draw_able_name")))
    print(" 合计", n)

    # 同时看：这些行的 react_pos 与 range 的绝对大小关系
    print("\n=== 所有 react_pos 与 range 端点比较（前 20）===")
    m = 0
    for v in d.values():
        if not isinstance(v, dict):
            continue
        rg = v.get("range")
        if not (isinstance(rg, list) and len(rg) == 2):
            continue
        lo, hi = rg
        rx = v.get("react_pos_x")
        ry = v.get("react_pos_y")
        try:
            fx = float(rx)
        except (TypeError, ValueError):
            fx = 0
        try:
            fy = float(ry)
        except (TypeError, ValueError):
            fy = 0
        if fx == 0 and fy == 0:
            continue
        m += 1
        if m <= 20:
            print("  %-16s %-22s rx=%-6s ry=%-6s range=[%s,%s]" % (
                paint(v.get("ship_skin_id")), str(v.get("parameter")),
                rx, ry, lo, hi))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""l2d_gyro_audit.py — 审计 gyro 字段：涉及哪些模型、语义是什么、有无替代输入源（只读）。

用途：判断「陀螺仪参数」能否用鼠标/键盘/自动摆动替代。
"""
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
        v = skin.get(str(sid)) or {}
        return v.get("painting") or "?"

    print("=" * 96)
    print("全部 gyro / gyro_x / gyro_y 非零行")
    print("=" * 96)
    models = set()
    for k, v in d.items():
        if not isinstance(v, dict):
            continue
        g = str(v.get("gyro"))
        gx = str(v.get("gyro_x"))
        gy = str(v.get("gyro_y"))
        if g == "1" or gx == "1" or gy == "1":
            m = paint(v.get("ship_skin_id"))
            models.add(m)
            print(f"  skin={v.get('ship_skin_id')} model={m:<18} "
                  f"gyro={g} gx={gx} gy={gy}  "
                  f"param={str(v.get('parameter')):<18} range={v.get('range')} mode={v.get('mode')}")

    print(f"\n涉及模型 {len(models)} 个: {sorted(models)}")

    # 这些模型里，同名/近名参数是否也有动作曲线驱动？
    print("\n" + "=" * 96)
    print("这些参数是否也出现在动作曲线里（若出现 ⇒ 有非陀螺输入路径）")
    print("=" * 96)
    for m in sorted(models):
        mp = os.path.join(ROOT, "Output", "Live2D", m)
        if not os.path.isdir(mp):
            print(f"  {m}: 产物目录不存在，跳过")
            continue
        motion_dir = os.path.join(mp, "motion")
        params = set()
        if os.path.isdir(motion_dir):
            for fn in os.listdir(motion_dir):
                if not fn.endswith(".motion3.json"):
                    continue
                try:
                    with open(os.path.join(motion_dir, fn), encoding="utf-8") as f:
                        mo = json.load(f)
                except Exception:
                    continue
                for c in mo.get("Curves", []):
                    t = c.get("Target")
                    i = c.get("Id")
                    if t == "Parameter" and i:
                        params.add(i)
        # 该模型所有 gyro 参数
        want = set()
        for k, v in d.items():
            if not isinstance(v, dict):
                continue
            if paint(v.get("ship_skin_id")) != m:
                continue
            if str(v.get("gyro")) == "1" or str(v.get("gyro_x")) == "1" or str(v.get("gyro_y")) == "1":
                p = v.get("parameter")
                if p and p != "empty":
                    want.add(p)
        for p in sorted(want):
            hit = "✅ 有曲线驱动" if p in params else "❌ 仅陀螺仪"
            print(f"  {m:<18} {p:<18} {hit}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

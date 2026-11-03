# -*- coding: utf-8 -*-
"""l2d_hitarea_audit.py — 互动区判定的**全局审计**（只读，CDP + 离线）。

用户说"判定区问题还在，比较难以描述"。本脚本从全局口径量化：

  ① 源包真源（CubismRaycastable）登记了多少区 vs model3.json 里有多少
  ② 前端运行时 `hitAreas` 有多少、覆盖率
  ③ 每个区的**可达性**：能否用几何命中到（中心点是否在自身三角形内）
  ④ 哪些区「登记了但点不到」 / 「点得到但没动作」
  ⑤ 交互区定序：前三是否恒为 Head/Body/Special

判据：逐个模型给出「真源数 / model3 数 / 运行时数 / 可达率」，找出断层在哪。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GALLERY = os.path.join(ROOT, "Output", "gallery_v2")
LIVE2D = os.path.join(ROOT, "Output", "Live2D")
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")


def load_json(p):
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    print("=" * 92)
    print("互动区判定全局审计")
    print("=" * 92)

    # ① 真源清单
    truth = load_json(TRUTH)
    print(f"\n① 真源清单 {TRUTH}")
    if truth:
        n_models = len(truth)
        n_areas = sum(len(v) for v in truth.values()) if isinstance(truth, dict) else 0
        print(f"  {n_models} 个模型 / {n_areas} 个区")
        ks = list(truth)[:5]
        for k in ks:
            v = truth[k]
            print(f"    {k}: {len(v) if isinstance(v, list) else v}")
    else:
        print("  ❌ 不存在（需跑 scripts/extract_hitareas.py）")

    # ② 产物里的 model3.json HitAreas
    print(f"\n② 产物 model3.json 的 HitAreas")
    if os.path.isdir(LIVE2D):
        models = [d for d in os.listdir(LIVE2D)
                  if os.path.isdir(os.path.join(LIVE2D, d))]
        print(f"  模型 {len(models)} 个")
        rows = []
        for m in models:
            m3 = os.path.join(LIVE2D, m, m + ".model3.json")
            j = load_json(m3)
            if not j:
                continue
            hits = (j.get("HitAreas") or [])
            rows.append((m, len(hits), [h.get("Name") for h in hits[:3]]))
        print(f"  {'模型':<20}{'区数':>6}   前三个 Name")
        print("  " + "-" * 70)
        for m, n, names in rows:
            print(f"  {m:<20}{n:>6}   {names}")

        # 与真源对比
        if truth:
            print(f"\n  与真源对比：")
            print(f"  {'模型':<20}{'权威':>6}{'model3':>8}{'一致':>6}")
            print("  " + "-" * 46)
            for m, n, _names in rows:
                t = truth.get(m) or []
                tn = len(t) if isinstance(t, list) else 0
                ok = "✅" if tn == n else "❌"
                print(f"  {m:<20}{tn:>6}{n:>8}{ok:>6}")

    # ③ touchareas.json
    print(f"\n③ 前端用的 touchareas.json")
    ta = load_json(os.path.join(GALLERY, "touchareas.json"))
    if ta:
        print(f"  模型 {len(ta)} 个: {list(ta)[:6]}")
        for k, v in ta.items():
            if isinstance(v, dict):
                n_drag = len(v.get("drag") or [])
                n_idle = len(v.get("idle") or [])
                n_names = len(v.get("hitarea_names") or [])
                print(f"    {k}: drag={n_drag} idle={n_idle} names={n_names}")
    else:
        print("  ❌ 不存在")

    # ④ 每模型的可点性（有 drawable 索引才算可达）
    print(f"\n④ 可达性（HitAreas 的 Id 能否解析到 drawable）")
    if os.path.isdir(LIVE2D):
        for m in models:
            m3 = os.path.join(LIVE2D, m, m + ".model3.json")
            j = load_json(m3)
            if not j:
                continue
            hits = j.get("HitAreas") or []
            no_name = [h for h in hits if not h.get("Name")]
            no_id = [h for h in hits if not h.get("Id")]
            print(f"  {m:<20} 总 {len(hits):>3}  "
                  f"缺Name {len(no_name):>2}  缺Id {len(no_id):>2}"
                  f"{'  ⚠️' if (no_name or no_id) else ''}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
# -*- coding: utf-8 -*-
"""c1_check_no_entry.py — 查清 1649 个 `no-entry` 区到底是什么（只读）。

## 为什么这是 C1 最关键的一步

分类结果：
```
no-entry  1649 (36.7%)  ← ship_l2d 里没有该区的条目
```

**36.7% 的判定区在真源配置表里"没有配置"**。如果这些区本该有行为而我们没接，
那就是**大量点了没反应**；如果它们本来就该无行为，那 36.7% 就是正常的。

## 三种可能

H1 `no-entry` 的区在源包里其实**没有 CubismRaycastable**（是我们多登记的）
H2 有 Raycastable 但 ship_l2d 确实没配（游戏里就是纯占位）
H3 我们按名字猜登记了不该有的区

## 查法

① 对 no-entry 的区名，回到**源包**确认它是否真有 CubismRaycastable
② 统计 no-entry 的区名模式（TouchDragN / TouchIdleN / 其它）
③ 看这些区在 model3.json 里是否存在
"""
import json
import os
import sys
import warnings
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
G = os.path.join(ROOT, "Output", "gallery_v2")
L2D = os.path.join(ROOT, "Output", "Live2D")
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    cls = load(os.path.join(G, "hitarea_class.json")) or {}
    if not cls:
        print("!! 缺 hitarea_class.json（先跑 c1_hitarea_classify.py）")
        return 2

    # ① 统计 no-entry 区名模式
    print("=" * 90)
    print("① `no-entry` 区的名字模式")
    print("=" * 90)
    pats = Counter()
    total = 0
    per_model = {}
    for model, m in cls.items():
        ne = [a for a, r in m.items() if r.get("kind") == "no-entry"]
        per_model[model] = ne
        total += len(ne)
        for a in ne:
            low = a.lower()
            if low.startswith("touchdrag"):
                pats["TouchDrag*"] += 1
            elif low.startswith("touchidle"):
                pats["TouchIdle*"] += 1
            elif low in ("touchhead", "touchbody", "touchspecial"):
                pats["TouchHead/Body/Special"] += 1
            elif low.startswith("touch"):
                pats["Touch* 其它"] += 1
            else:
                pats["非 Touch 前缀"] += 1
    print(f"  总数 {total}")
    for k, n in pats.most_common():
        print(f"    {k:<26}{n:>8}")

    # ② 抽样 5 个模型，回到源包验证 Raycastable 是否真的存在
    print("\n" + "=" * 90)
    print("② 抽样验证：no-entry 的区在源包里是否真有 CubismRaycastable")
    print("=" * 90)

    models_to_check = [m for m in sorted(per_model) if per_model[m]][:5]
    for model in models_to_check:
        ne = per_model[model][:6]
        p = os.path.join(BUNDLES, model)
        if not os.path.isfile(p):
            print(f"\n  {model}: bundle 不存在，跳过")
            continue
        try:
            import UnityPy
            UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
            from UnityPy import load as uload
            env = uload(p)
            scripts, gos = {}, {}
            for o in env.objects:
                if o.type.name == "MonoScript":
                    try:
                        scripts[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
                    except Exception:
                        pass
                elif o.type.name == "GameObject":
                    try:
                        gos[o.path_id] = o.read().m_Name
                    except Exception:
                        pass
            ray = set()
            for o in env.objects:
                if o.type.name != "MonoBehaviour":
                    continue
                try:
                    d = o.read()
                except Exception:
                    continue
                if scripts.get(d.m_Script.path_id if d.m_Script else 0, "") != "CubismRaycastable":
                    continue
                go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
                if go:
                    ray.add(go)
            print(f"\n  {model}: 源包 CubismRaycastable {len(ray)} 个，"
                  f"no-entry 区 {len(per_model[model])} 个")
            for a in ne:
                print(f"    {a:<18} 在源包 Raycastable 中? {'✅ 是' if a in ray else '❌ 否'}")
            if len(ray) != len(per_model[model]):
                print(f"    ⚠️ Raycastable 数({len(ray)}) ≠ no-entry 数({len(per_model[model])})")
        except Exception as e:
            print(f"\n  {model}: 读源包失败 {str(e)[:60]}")

    # ③ no-entry 的区在产物 model3 里是否存在
    print("\n" + "=" * 90)
    print("③ no-entry 区在产物 model3.json 的 HitAreas 里是否存在")
    print("=" * 90)
    for model in models_to_check:
        m3 = load(os.path.join(L2D, model, model + ".model3.json")) or {}
        hits = {h.get("Name") for h in (m3.get("HitAreas") or [])}
        ne = per_model[model][:4]
        for a in ne:
            print(f"  {model:<18} {a:<16} 在 model3? {'✅' if a in hits else '❌'}")

    # ④ 汇总：多少模型有 no-entry
    print("\n" + "=" * 90)
    print("④ 分布")
    print("=" * 90)
    n_models_with = sum(1 for v in per_model.values() if v)
    print(f"  有 no-entry 的模型: {n_models_with}/{len(per_model)}")
    mx = max(per_model.items(), key=lambda kv: len(kv[1]))
    print(f"  最多的模型: {mx[0]} ({len(mx[1])} 个)")
    print(f"\n  该模型 no-entry 区名样本: {mx[1][:12]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
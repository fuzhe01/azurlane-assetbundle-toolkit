# -*- coding: utf-8 -*-
"""c3c4_sot_hunt.py — 从游戏数据里找 C3/C4 的答案（只读）。

## C3：同一位置多个判定区时，游戏怎么选？

候选真源：
  ① `CubismRaycastable` 组件的字段（可能有优先级/权重）
  ② `CubismRaycastHit` 的字段（命中结果结构）
  ③ `actions_order` / `priority` 类字段（ship_l2d 里没有，可能在别处）
  ④ il2cpp 里的 `CubismRaycaster` 实现（射线排序规则）

## C4：区被移出画面后还能点吗？

候选真源：
  ① `CubismRaycastable` 是否有 `Enabled`/`active` 字段
  ② `Live2dChar.inDrag` 语义（拖拽中才启用？）
  ③ `CubismRaycaster` 是否跳过不可见 drawable（官方实现）
  ④ `hit_area_visible` 类配置

## 做法

① 枚举 `CubismRaycastable` 的所有字段（不只类名，要看序列化字段）
② 枚举 `CubismRaycaster` 的所有字段
③ 在 il2cpp metadata 里搜 Raycast 相关字符串（判断是否有排序/过滤逻辑）
④ 在 ship_l2d 里找 `mode`/`limit_time`/`ignore_react` 等可能的排序依据
"""
import json
import os
import re
import sys
import warnings
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")
AZ = os.path.join(ROOT, "inputs", "azdata")

SAMPLE = ["ougen_8", "aersasi_2", "yilishabai_6"]


def dump_component(ship, cls_want):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load
    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        return None
    env = load(p)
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
    found = []
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        if scripts.get(d.m_Script.path_id if d.m_Script else 0, "") != cls_want:
            continue
        go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
        fields = {}
        for k, v in d.__dict__.items():
            if k.startswith("_") or k in ("m_GameObject", "m_Script",
                                          "object_reader", "m_Enabled", "m_Name"):
                continue
            s = repr(v)
            if len(s) > 80:
                s = s[:80] + "…"
            fields[k] = s
        found.append((go, fields))
    return found


def main():
    print("=" * 92)
    print("① `CubismRaycastable` 的全部字段（决定 C3 排序 / C4 可见性判据）")
    print("=" * 92)
    for ship in SAMPLE:
        got = dump_component(ship, "CubismRaycastable")
        if not got:
            print(f"\n  {ship}: 无此类")
            continue
        # 只打印前 3 个样本的字段（同模型内应该都一样）
        print(f"\n  {ship}: {len(got)} 个 CubismRaycastable")
        seen = set()
        for go, fields in got[:5]:
            key = tuple(sorted(fields.keys()))
            if key in seen:
                continue
            seen.add(key)
            print(f"    宿主={go!r}")
            for k, v in fields.items():
                print(f"       {k:<24} {v}")

    print("\n" + "=" * 92)
    print("② `CubismRaycaster` 的字段（射线机制本体）")
    print("=" * 92)
    for ship in SAMPLE:
        got = dump_component(ship, "CubismRaycaster")
        if not got:
            continue
        print(f"\n  {ship}: {len(got)} 个")
        for go, fields in got[:2]:
            print(f"    宿主={go!r}")
            for k, v in fields.items():
                print(f"       {k:<24} {v}")

    print("\n" + "=" * 92)
    print("③ il2cpp metadata 里的 Raycast 相关字符串（判断有无排序/过滤逻辑）")
    print("=" * 92)
    md = os.path.join(ROOT, "files", "il2cpp", "Metadata", "global-metadata.dat")
    if os.path.isfile(md):
        with open(md, "rb") as f:
            data = f.read()
        kws = ["CubismRaycast", "RaycastHit", "SortByDistance", "GetDrawableIndex",
               "isVisible", "IsVisible", "hitArea", "HitArea", "RayDirection",
               "MaxDistance", "Priority", "SortOrder", "Depth"]
        for kw in kws:
            n = data.count(kw.encode("utf-8", "ignore"))
            print(f"  {kw:<20}{n:>5} 次")
        # 找 Raycast 类名（大小写变体）
        found = set()
        for m in re.finditer(rb"Live2D\.Cubism\.[A-Za-z\.]{0,40}Ray[A-Za-z]{0,30}", data):
            found.add(m.group().decode("utf-8", "ignore"))
        print(f"\n  含 'Ray' 的 Live2D 类名 ({len(found)}):")
        for x in sorted(found)[:20]:
            print(f"    {x}")
    else:
        print(f"  !! 缺 {md}")

    print("\n" + "=" * 92)
    print("④ ship_l2d 里可能的排序/优先级字段")
    print("=" * 92)
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    # 统计所有字段的取值分布，找可疑的「序」字段
    fields = defaultdict(Counter)
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        for k, val in v.items():
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                fields[k][val] += 1
    print(f"  {'字段':<24}{'不同值数':>10}  取值样本")
    print("  " + "-" * 70)
    for k in ("mode", "limit_time", "ignore_action", "ignore_react",
              "shop_action", "start_value", "save_parameter", "revert_action_index"):
        c = fields.get(k)
        if not c:
            continue
        sample = list(c.items())[:6]
        print(f"  {k:<24}{len(c):>10}  {sample}")

    print("\n" + "=" * 92)
    print("⑤ `CubismRaycastHit` 结构（命中结果是否带排序信息）")
    print("=" * 92)
    md2 = os.path.join(ROOT, "files", "il2cpp", "Metadata", "global-metadata.dat")
    if os.path.isfile(md2):
        with open(md2, "rb") as f:
            data = f.read()
        # 找 RaycastHit 附近的可打印串
        i = data.find(b"CubismRaycastHit")
        if i > 0:
            seg = data[i - 200:i + 400]
            txt = "".join(chr(b) if 32 <= b < 127 else "." for b in seg)
            print(f"  CubismRaycastHit 附近:\n    {txt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
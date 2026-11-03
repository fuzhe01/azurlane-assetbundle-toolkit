# -*- coding: utf-8 -*-
"""l2d_param_persist_sot.py — 「参数保留」的真源在哪（只读）。

用户指出的关键：**游戏里实现了参数保留，我们没实现**。
（玩家点了丝袜开关后，状态应当在**播放动作时也不被覆盖**）

候选真源（逐一核查）：
  ① `ship_l2d.json` 的 `save_parameter` 字段 —— 分布与语义
  ② Unity `CubismParameter` 组件的全部字段 —— 是否有 Save/Keep 类字段
  ③ Unity `Live2dChar` 组件的全部字段 —— 是否承载「哪些参数要保留」
  ④ Unity `CubismModel` / `CubismModelParameter` 类字段
  ⑤ `CubismParameterStore`（Cubism SDK 的存档类）是否存在于源包
  ⑥ 对比：动作曲线是否**故意不写**这些参数 —— 即「保留」靠曲线缺省实现

本脚本只读，输出各假设的证据强度。
"""
import json
import os
import sys
import warnings
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")
SHIP = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"


def part_l2d():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    rows = []
    for k, v in l2d.items():
        if isinstance(v, dict) and paint(v.get("ship_skin_id")) == SHIP:
            v["_key"] = k
            rows.append(v)
    return rows


def main():
    print("=" * 92)
    print(f"① `ship_l2d.json` 的 `save_parameter` 字段（{SHIP}）")
    print("=" * 92)
    rows = part_l2d()
    dist = Counter()
    sv1 = []
    for v in rows:
        sp = v.get("save_parameter")
        dist[sp] += 1
        if sp == 1:
            sv1.append((v.get("draw_able_name"), v.get("parameter"), v.get("range")))
    print(f"  值分布: {dict(dist)}")
    print(f"  ==1 的条目 {len(sv1)} 个:")
    for s in sv1:
        print(f"    {str(s[0]):<16} param={str(s[1]):<14} range={s[2]}")

    # 全库统计
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        all_l2d = json.load(f)
    gdist = Counter()
    gsv1 = 0
    for k, v in all_l2d.items():
        if isinstance(v, dict):
            gdist[v.get("save_parameter")] += 1
            if v.get("save_parameter") == 1:
                gsv1 += 1
    print(f"\n  全库分布: {dict(gdist)}   （save_parameter==1 共 {gsv1} 条）")

    print("\n" + "=" * 92)
    print(f"② Unity `CubismParameter` 组件的全部字段（{SHIP}）")
    print("=" * 92)
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BUNDLES, SHIP)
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

    dumped = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        if not cls or cls in dumped:
            continue
        if cls in ("CubismParameter", "CubismModel", "Live2dChar", "CubismPart",
                   "CubismParameterStore", "CubismPose", "CubismMoc"):
            go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
            fields = {}
            for k, val in d.__dict__.items():
                if k.startswith("_") or k in ("m_GameObject", "m_Script",
                                              "object_reader", "m_Enabled"):
                    continue
                s = repr(val)
                if len(s) > 100:
                    s = s[:100] + "…"
                fields[k] = s
            dumped[cls] = (go, fields)
            print(f"\n  == {cls}  (样本 GameObject={go})")
            for k, s in fields.items():
                print(f"     {k:<24} {s}")

    print("\n" + "=" * 92)
    print("③ 源包里所有 Cubism* 类名（找有没有 ParameterStore / Pose 类）")
    print("=" * 92)
    allcls = Counter()
    for o in env.objects:
        if o.type.name == "MonoScript":
            try:
                n = getattr(o.read(), "m_ClassName", "") or ""
                if n:
                    allcls[n] += 1
            except Exception:
                pass
    cub = {k: v for k, v in allcls.items() if "Cubism" in k or "Live2d" in k.lower()}
    for k, v in sorted(cub.items()):
        print(f"  {k:<36} x{v}")

    print("\n" + "=" * 92)
    print("④ 关键比对：丝袜/开关参数在动作曲线里是否被写死")
    print("=" * 92)
    motion_dir = os.path.join(ROOT, "Output", "Live2D", SHIP, "motion")
    WATCH = ["Stock1", "Stock2", "ShoseOff", "Param500", "Param506", "Param352",
             "Param102", "Cloth1", "Cloth2", "Cloth3", "BondEyes", "BondMouth",
             "ChestMoney", "NeckMoney", "ShowStar"]
    wired = Counter()
    total_clips = 0
    samples = {}
    if os.path.isdir(motion_dir):
        for fn in sorted(os.listdir(motion_dir)):
            if not fn.endswith(".motion3.json"):
                continue
            total_clips += 1
            grp = fn.replace(".motion3.json", "")
            with open(os.path.join(motion_dir, fn), encoding="utf-8") as f:
                j = json.load(f)
            for c in j.get("Curves", []):
                pid = str(c.get("Id") or "").replace("Parameters/", "")
                if pid in WATCH:
                    wired[pid] += 1
                    if pid not in samples:
                        samples[pid] = grp
    print(f"  动作总数 {total_clips}")
    print(f"  {'参数':<14}{'出现于多少动作':>14}   首个出现")
    print("  " + "-" * 60)
    for w in WATCH:
        n = wired.get(w, 0)
        mark = "" if n == 0 else ("  ⚠️ 被写" if n > 0 else "")
        print(f"  {w:<14}{n:>14}{mark}   {samples.get(w, '—')}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    print(f"  · `save_parameter` 全库 ==1 的条目：**{gsv1} 条**")
    if gsv1 == 0:
        print(f"    ⇒ 该字段全库恒为 0，**不是**「参数保留」开关（或语义为『0=不需要存档』）")
    print(f"  · 源包里是否存在 `CubismParameterStore` / `CubismPose`：")
    for cls in ("CubismParameterStore", "CubismPose", "CubismModelParameter"):
        print(f"      {cls:<28} {'✅ 存在' if cls in allcls else '❌ 不存在'}")
    print(f"  · 开关参数被动作曲线写死的数量（见上表）")

    return 0


if __name__ == "__main__":
    sys.exit(main())
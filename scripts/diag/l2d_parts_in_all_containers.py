# -*- coding: utf-8 -*-
"""l2d_parts_in_all_containers.py — 检查 PartOpacity 曲线是否藏在 Streamed/Dense 容器（只读）。

背景（上轮的检查盲区）：
  §「Parts/ 绑定 = 0 条」这个结论，我只数了 `m_ClipBindingConstant.genericBindings`。
  但 AnimationClip 的曲线有**三容器**（§17 记过）：
    m_StreamedClip（curveCount 条，数据在 m_CurveBuffer 里）
    m_DenseClip   （m_CurveCount 条，样本在 m_SampleArray）
    m_ConstantClip（m_Data 是定值列表）
  `genericBindings` 的**下标**是对三容器的**总曲线序号空间**，而不是只看它自己有几条。

真源依据（Live2D 官方文档）：
  1) Pose 手册明说：「如果 AnimationClip 中的 PartOpacity 曲线与 Stepped 匹配，
     会被加工为 Linear 曲线」「在 Pose 动态内加工通过 Stepped 设置的 Parts 的 Opacity 曲线」
     ⇒ **部件可见性确实走 AnimationClip**，只是绑定的 path 属于 `Parts/` 前缀。
  2) `Parts Visibility` 官方编辑流程 = 在 Model Track 里给部件插 0/100 关键帧。

本脚本：
  A 打印每个 clip 的三容器曲线数与 genericBindings 总数的**对齐关系**
  B 收集**全部**未被解析（既不在 Parameters/ 也不在 Parts/ 哈希表里）的 path
  C 尝试把这些 path 与 `PartOpacity` 建立映射（部件名 / 部件序号两种假设）
  D 关键：比较 `genericBindings` 总数 vs 三容器总曲线数 —— 若相等，
     说明下标空间就是全部曲线，那么「Parts/ 绑定 0 条」是**可信**的
"""
import binascii
import json
import os
import sys
import warnings
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def _crc(s):
    return binascii.crc32(s.encode("utf-8")) & 0xFFFFFFFF


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    env = load(os.path.join(BUNDLES, ship))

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

    comp_go = {"CubismParameter": set(), "CubismPart": set()}
    part_opacity = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        if cls not in comp_go:
            continue
        go = getattr(d, "m_GameObject", None)
        if go is None:
            continue
        nm = gos.get(go.path_id)
        if not nm:
            continue
        comp_go[cls].add(nm)
        if cls == "CubismPart":
            try:
                part_opacity[nm] = float(getattr(d, "Opacity", 1.0))
            except Exception:
                pass

    hash_param = {_crc("Parameters/" + n): n for n in comp_go["CubismParameter"]}
    hash_part = {_crc("Parts/" + n): n for n in comp_go["CubismPart"]}

    print(f"源包 {ship}: CubismParameter {len(comp_go['CubismParameter'])} / "
          f"CubismPart {len(comp_go['CubismPart'])}\n")

    # ===== A. 三容器 vs genericBindings 对齐 =====
    print("=" * 96)
    print("A. 每个 clip 的三容器曲线数 vs genericBindings 总数")
    print("=" * 96)
    print(f"{'clip':<20}{'streamed':>10}{'dense':>8}{'constant':>10}{'合计':>8}"
          f"{'bindings':>10}{'对齐':>6}")
    print("-" * 96)

    clips = []
    for o in env.objects:
        if o.type.name != "AnimationClip":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        name = getattr(d, "m_Name", "") or ""
        sc = dc = cc = 0
        try:
            sc = int(d.m_MuscleClip.m_Clip.data.m_StreamedClip.curveCount or 0)
        except Exception:
            pass
        try:
            dc = int(d.m_MuscleClip.m_Clip.data.m_DenseClip.m_CurveCount or 0)
        except Exception:
            pass
        try:
            cc = len(d.m_MuscleClip.m_Clip.data.m_ConstantClip.data or [])
        except Exception:
            pass
        try:
            gb = len(d.m_ClipBindingConstant.genericBindings or [])
        except Exception:
            gb = 0
        total = sc + dc + cc
        ok = "✅" if total == gb else "❌"
        clips.append((name, sc, dc, cc, total, gb, ok))

    # 只打关键 clip + 统计
    key = ("idle", "idle9", "touch_drag1", "touch_drag2", "touch_drag3",
           "touch_idle14", "mail")
    for c in sorted(clips):
        if c[0] in key:
            print(f"{c[0]:<20}{c[1]:>10}{c[2]:>8}{c[3]:>10}{c[4]:>8}{c[5]:>10}{c[6]:>6}")
    n_ok = sum(1 for c in clips if c[6] == "✅")
    n_bad = sum(1 for c in clips if c[6] == "❌")
    print(f"\n  全部 {len(clips)} 个 clip: 三容器合计==bindings **{n_ok} 个** / "
          f"不等 **{n_bad} 个**")
    if n_bad:
        print("  ⚠️ 不等意味着 bindings 不是全部曲线的下标空间 ⇒ 需要逐一查")
        for c in clips:
            if c[6] == "❌":
                print(f"     {c[0]:<20} 合计{c[4]} bindings{c[5]}")

    # ===== B. 收集全部未解析 path =====
    print("\n" + "=" * 96)
    print("B. 全部 path 的解析归属统计（跨所有 clip）")
    print("=" * 96)
    cnt = Counter()
    unresolved = Counter()
    part_names_hit = set()
    for o in env.objects:
        if o.type.name != "AnimationClip":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        try:
            gb = d.m_ClipBindingConstant.genericBindings
        except Exception:
            continue
        for b in gb:
            ph = getattr(b, "path", 0) & 0xFFFFFFFF
            if ph in hash_param:
                cnt["Parameters/"] += 1
            elif ph in hash_part:
                cnt["Parts/"] += 1
                part_names_hit.add(hash_part[ph])
            else:
                cnt["未解析"] += 1
                unresolved[ph] += 1

    for k, v in cnt.items():
        print(f"  {k:<14}{v}")
    print(f"\n  未解析的不同 hash 值 {len(unresolved)} 个；出现次数前 10:")
    for ph, n in unresolved.most_common(10):
        print(f"    {ph:<12} {n} 次")

    # ===== C. 未解析 path 尝试映射到部件 =====
    print("\n" + "=" * 96)
    print("C. 未解析 path 能否映射到部件（两种假设）")
    print("=" * 96)
    if not unresolved:
        print("  ✅ 没有未解析 path ⇒ `Parts/` 绑定确实是 0")
    else:
        # 假设1：crc32("Parts/<名>") 已在 hash_part 里 ⇒ 已被解析，不算未解析
        # 假设2：可能是 crc32(部件 GameObject 名) 不带前缀
        bare_part = {_crc(n): n for n in comp_go["CubismPart"]}
        bare_param = {_crc(n): n for n in comp_go["CubismParameter"]}
        hit_bare_part = sum(1 for ph in unresolved if ph in bare_part)
        hit_bare_param = sum(1 for ph in unresolved if ph in bare_param)
        print(f"  未解析 path 中：")
        print(f"    匹配 crc32('<部件名>')（无前缀）: {hit_bare_part} / {len(unresolved)}")
        print(f"    匹配 crc32('<参数名>')（无前缀）: {hit_bare_param} / {len(unresolved)}")
        if hit_bare_part:
            print("    ⇒ 这些很可能是**部件可见性**，只是前缀不是 'Parts/'")
            samples = [bare_part[ph] for ph in unresolved if ph in bare_part][:10]
            print(f"    样例部件: {samples}")

    # ===== D. CubismPart.Opacity 初始值分布 =====
    print("\n" + "=" * 96)
    print("D. CubismPart.Opacity 初始值分布（是否为『默认哪些部件可见』的真源）")
    print("=" * 96)
    dist = Counter(round(v, 3) for v in part_opacity.values())
    print(f"  部件总数 {len(part_opacity)}；Opacity 取值分布：")
    for v, n in sorted(dist.items()):
        print(f"    {v:<8}{n} 个")
    zero = [n for n, v in part_opacity.items() if v < 0.01]
    if zero:
        print(f"\n  **初始 Opacity=0 的部件 {len(zero)} 个**（这些默认不可见）：")
        # 用 part 中文名反查
        part_cn = {}
        for o in env.objects:
            if o.type.name != "MonoBehaviour":
                continue
            try:
                dd = o.read()
            except Exception:
                continue
            if scripts.get(dd.m_Script.path_id if dd.m_Script else 0, "") != "CubismDisplayInfoPartName":
                continue
            go = gos.get(getattr(getattr(dd, "m_GameObject", None), "path_id", 0), "")
            nm = (getattr(dd, "Name", "") or "").strip()
            if go and nm:
                part_cn[go] = nm
        for n in zero[:25]:
            print(f"    {n:<12} {part_cn.get(n, '（无中文名）')}")
    else:
        print("\n  所有部件初始 Opacity 都是 1 ⇒ 它不承载『默认隐藏』信息")

    return 0


if __name__ == "__main__":
    sys.exit(main())
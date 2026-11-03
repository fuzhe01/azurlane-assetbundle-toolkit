# -*- coding: utf-8 -*-
"""l2d_parts_curves_check.py — 查源包 AnimationClip 里是否有 `Parts/` 前缀曲线（只读）。

背景（重大线索）：
  `extract_motions.py` 的注释写着：
    「genericBindings[i].path = crc32("<前缀>/<GameObject 名>")
     前缀 Parameters/ → Target=Parameter，Parts/ → Target=PartOpacity
     （部件可见性 = 官方换装拼接逻辑）」
  但实测全库 motion3.json 里 `Target` **只有 Parameter，0 条 PartOpacity**。

  而 NB：丝袜两套件（`Part136 丝袜大腿` / `Part137 全光腿`）**没有任何参数**能改变其可见性
  ⇒ 它们的切换很可能就是靠 `Parts/` 曲线（PartOpacity）！

  若源包里确实有 Parts/ 曲线而我们的导出丢了它们，就是**重大遗漏**，
  直接解释了「穿/不穿丝袜两套动画」为什么还原不出来。

判据：
  · 用 `_crc("Parts/<GameObject>")` 映射，统计每个 clip 里 Parts/ 绑定的数量
  · 找出这些绑定对应哪些部件名（特别是丝袜相关的）
  · 与产物 motion3 的曲线数对比，算出丢失量
"""
import binascii
import json
import os
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")
LIVE2D = os.path.join(ROOT, "Output", "Live2D")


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

    # 收集「挂了 CubismParameter / CubismPart 的 GameObject 名」→ 哈希
    comp_go = {"CubismParameter": set(), "CubismPart": set()}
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
        if nm:
            comp_go[cls].add(nm)

    hash_param = {_crc("Parameters/" + n): n for n in comp_go["CubismParameter"]}
    hash_part = {_crc("Parts/" + n): n for n in comp_go["CubismPart"]}

    print(f"源包 {ship}: CubismParameter {len(comp_go['CubismParameter'])} 个 / "
          f"CubismPart {len(comp_go['CubismPart'])} 个\n")

    # 逐个 clip 统计 Parts/ 绑定
    total_parts_bind = 0
    total_param_bind = 0
    other_bind = 0
    per_clip = {}
    part_names_hit = set()
    for o in env.objects:
        if o.type.name != "AnimationClip":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        name = getattr(d, "m_Name", "") or ""
        try:
            gb = d.m_ClipBindingConstant.genericBindings
        except Exception:
            gb = []
        np_ = npart = nother = 0
        for b in gb:
            ph = getattr(b, "path", 0) & 0xFFFFFFFF
            if ph in hash_param:
                np_ += 1
            elif ph in hash_part:
                npart += 1
                part_names_hit.add(hash_part[ph])
            else:
                nother += 1
        total_param_bind += np_
        total_parts_bind += npart
        other_bind += nother
        per_clip[name] = (np_, npart, nother, len(gb))

    print("=" * 84)
    print("源包 AnimationClip 的绑定类型统计")
    print("=" * 84)
    print(f"  Parameters/ 绑定总数: {total_param_bind}")
    print(f"  Parts/      绑定总数: {total_parts_bind}")
    print(f"  其它（未解析）      : {other_bind}")

    print(f"\n涉及到的部件名（{len(part_names_hit)} 个）:")
    for n in sorted(part_names_hit):
        print(f"  {n}")

    # 关键 clip
    print("\n" + "=" * 84)
    print("重点 clip 的绑定构成（Parameters / Parts / 其它 / 总数）")
    print("=" * 84)
    for k in ("idle", "idle9", "touch_drag1", "touch_drag2", "touch_drag3", "touch_idle14"):
        if k in per_clip:
            print(f"  {k:<16}{per_clip[k]}")

    # 与产物对比
    print("\n" + "=" * 84)
    print("与产物 motion3 对比（看是否丢了 Parts 曲线）")
    print("=" * 84)
    mdir = os.path.join(LIVE2D, ship, "motion")
    for k in ("idle", "touch_drag1", "touch_drag2", "touch_drag3"):
        f = os.path.join(mdir, k + ".motion3.json")
        if not os.path.isfile(f) or k not in per_clip:
            continue
        try:
            with open(f, encoding="utf-8") as fh:
                j = json.load(fh)
        except Exception:
            continue
        prod = len(j.get("Curves", []))
        np_, npart, nother, tot = per_clip[k]
        print(f"  {k:<16} 源绑定 {tot}（P{nP if False else np_} / Parts{npart} / 其它{nother}）"
              f"  → 产物曲线 {prod}")

    print("\n" + "=" * 84)
    print("结论")
    print("=" * 84)
    if total_parts_bind > 0:
        print(f"  ⚠️ 源包里有 **{total_parts_bind} 条 Parts/ 绑定**，但产物里 0 条 PartOpacity 曲线")
        print("  ⇒ **导出器丢了部件可见性曲线** —— 这就是「丝袜两套动画」还原不出来的原因！")
    else:
        print("  ✅ 源包里本来就没有 Parts/ 绑定 ⇒ 部件可见性不走 clip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
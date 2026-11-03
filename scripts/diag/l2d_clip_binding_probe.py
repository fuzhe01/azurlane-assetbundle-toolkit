# -*- coding: utf-8 -*-
"""l2d_clip_binding_probe.py — 验证 AnimationClip 绑定解码器本身是否正确（阳性对照）。

背景：l2d_gyro_motion_check.py 报「出现参数 0 个」，这可能是
  (a) 真的没有曲线，或 (b) 我读错了字段。
必须用**已知有曲线**的模型做阳性对照：ougen_8 的 idle 有 580 条曲线，
若解码器读出来 0，说明是解码器坏了，结论不成立。

用法: py -3 scripts/diag/l2d_clip_binding_probe.py --ship ougen_8
"""
import argparse
import os
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ship", default="ougen_8")
    args = ap.parse_args()

    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BUNDLES, args.ship)
    if not os.path.isfile(p):
        print(f"!! 源包不存在 {p}")
        return 2
    env = load(p)

    clips = [o for o in env.objects if o.type.name == "AnimationClip"]
    print(f"== {args.ship}  AnimationClip 共 {len(clips)} 个")

    total_params = set()
    for o in clips[:6]:
        try:
            d = o.read()
        except Exception as e:
            print(f"  读失败: {e}")
            continue
        name = getattr(d, "m_Name", "?")
        # 尝试多种路径读 genericBindings
        cands = []
        try:
            cands.append(("m_ClipBindingConstant.genericBindings",
                          d.m_ClipBindingConstant.genericBindings))
        except Exception as e:
            cands.append(("m_ClipBindingConstant", f"ERR {e}"))
        try:
            cands.append(("m_StreamedClip", len(d.m_StreamedClip or [])))
        except Exception as e:
            cands.append(("m_StreamedClip", f"ERR {e}"))
        try:
            cands.append(("m_DenseClip.m_SampleArray", len(d.m_DenseClip.m_SampleArray or [])))
        except Exception as e:
            cands.append(("m_DenseClip", f"ERR {e}"))
        try:
            cands.append(("m_ConstantClip.data", len(d.m_ConstantClip.data or [])))
        except Exception as e:
            cands.append(("m_ConstantClip", f"ERR {e}"))

        print(f"\n  -- clip={name!r}")
        for label, val in cands:
            if isinstance(val, list):
                print(f"     {label}: list len={len(val)}")
                if val and hasattr(val[0], "path"):
                    ps = []
                    for b in val:
                        pa = b.path
                        if isinstance(pa, bytes):
                            pa = pa.decode("utf-8", "ignore")
                        ps.append(str(pa))
                    pref = [x for x in ps if x.startswith("Parameters/")]
                    total_params |= {x[len("Parameters/"):] for x in pref}
                    print(f"        前 3 path: {ps[:3]}")
                    print(f"        Parameters/* 命中: {len(pref)}")
            else:
                print(f"     {label}: {val}")

    print(f"\n== 累计 Parameters 参数名 {len(total_params)} 个")
    print(f"   样例: {sorted(total_params)[:10]}")
    if len(total_params) == 0:
        print("\n⚠️ 阳性对照失败：ougen_8 已知 idle 有 580 条曲线，解码器读出 0 ⇒ 解码器坏了，")
        print("   上一份 gyro 结论不可信，必须换读法重测。")
        return 1
    print("\n✅ 阳性对照通过：解码器能读出参数名")
    return 0


if __name__ == "__main__":
    sys.exit(main())

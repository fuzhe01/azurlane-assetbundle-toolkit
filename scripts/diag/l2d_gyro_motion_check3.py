# -*- coding: utf-8 -*-
"""l2d_gyro_motion_check3.py — gyro 参数是否有动作曲线驱动（复用项目权威映射）。

前两版都错了，记录在此以免重犯：
  v1 按 path.startswith("Parameters/") 匹配 → path 实际是 crc32 数字，命中 0
  v2 想从 moc3 二进制捞名字 → moc3 不是 TextAsset，取不到
正确做法 = 项目 `extract_motions.py` 的既有实现：
  genericBindings[i].path == crc32("<Parameters|Parts>/<GameObject 名>")
  参数真名挂在 GameObject 上（CubismParameter.m_Name 为空）

本脚本：复用该映射，判断 gyro 参数是否也在任意 AnimationClip 里被驱动。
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
AZ = os.path.join(ROOT, "inputs", "azdata")
MODELS = ["aijier_3", "fengyun_4", "qianwei_2", "tiancheng_3", "wuerlixi_2", "yilishabai_6"]


def _crc(s):
    return binascii.crc32(s.encode("utf-8")) & 0xFFFFFFFF


def load_env(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load
    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        return None
    return load(p)


def go_name_hashes(env):
    """GameObject 名 → 前缀哈希映射（只认挂了 CubismParameter/CubismPart 的对象）。"""
    go_names = {}
    for obj in env.objects:
        if obj.type.name == "GameObject":
            try:
                go_names[obj.path_id] = obj.read().m_Name
            except Exception:
                pass

    scripts = {}
    for obj in env.objects:
        if obj.type.name == "MonoScript":
            try:
                scripts[obj.path_id] = getattr(obj.read(), "m_ClassName", "") or ""
            except Exception:
                pass

    comp_go = {"CubismParameter": set(), "CubismPart": set()}
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            data = obj.read()
        except Exception:
            continue
        sr = getattr(data, "m_Script", None)
        if not sr:
            continue
        cls = scripts.get(sr.path_id, "")
        if cls not in comp_go:
            continue
        go = getattr(data, "m_GameObject", None)
        if go is None:
            continue
        nm = go_names.get(go.path_id)
        if nm:
            comp_go[cls].add(nm)

    hashes = {}
    for nm in comp_go["CubismParameter"]:
        hashes[_crc("Parameters/" + nm)] = nm
    for nm in comp_go["CubismPart"]:
        hashes.setdefault(_crc("Parts/" + nm), nm)
    return hashes, comp_go


def clip_curves(env, hashes):
    """返回全部 clip 里被驱动的参数名集合。"""
    driven = set()
    nclip = 0
    for obj in env.objects:
        if obj.type.name != "AnimationClip":
            continue
        nclip += 1
        try:
            d = obj.read()
        except Exception:
            continue
        bc = getattr(d, "m_ClipBindingConstant", None)
        for b in (getattr(bc, "genericBindings", None) or []):
            ph = getattr(b, "path", 0) & 0xFFFFFFFF
            nm = hashes.get(ph)
            if nm:
                driven.add(nm)
    return driven, nclip


def gyro_params():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or "?"

    out = {}
    for v in d.values():
        if not isinstance(v, dict):
            continue
        if str(v.get("gyro")) == "1":
            m = paint(v.get("ship_skin_id"))
            p = v.get("parameter")
            if p and p != "empty":
                out.setdefault(m, set()).add(p)
    return out


def main():
    # 阳性对照
    print("=" * 90)
    print("阳性对照 ougen_8（已知 idle 580 条曲线）")
    print("=" * 90)
    env = load_env("ougen_8")
    if env is None:
        print("!! 缺源包")
        return 2
    hashes, comps = go_name_hashes(env)
    print(f"  CubismParameter {len(comps['CubismParameter'])} 个 / CubismPart {len(comps['CubismPart'])} 个")
    driven, nclip = clip_curves(env, hashes)
    print(f"  clip {nclip} 个 / 被驱动参数 {len(driven)} 个")
    print(f"  样例: {sorted(driven)[:10]}")
    if len(driven) < 50:
        print("  ⚠️ 阳性对照不足，结论不可信")
        return 1
    print("  ✅ 阳性对照通过\n")

    want = gyro_params()
    print("=" * 90)
    print("gyro 参数是否有动作曲线驱动")
    print("=" * 90)
    for ship in MODELS:
        ws = want.get(ship, set())
        e = load_env(ship)
        if e is None:
            print(f"\n## {ship}: 缺源包")
            continue
        h, c = go_name_hashes(e)
        dr, nc = clip_curves(e, h)
        print(f"\n## {ship}  clip {nc} / 被驱动参数 {len(dr)} / gyro 参数 {sorted(ws)}")
        for p in sorted(ws):
            mark = "✅ 有曲线驱动" if p in dr else "❌ 无曲线（仅陀螺仪）"
            print(f"   {p:<20} {mark}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

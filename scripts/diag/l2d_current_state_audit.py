# -*- coding: utf-8 -*-
"""l2d_current_state_audit.py — 为「完整还原方案」建立实测基线（只读，离线）。

不调浏览器，只读文件/产物，回答方案必须先知道的 6 个问题：
  ① 真源覆盖率：源包 264 模型，产物只有 3 个 ⇒ 缺口多大
  ② 前端机制清单：index.html 里实现了哪些「游戏行为」，各自覆盖率
  ③ 判定区真源 vs 产物一致性
  ④ 参数保留链条的完整性
  ⑤ 已知会踩坑的机制（§196 以来记录的）
  ⑥ 每个机制可用的验证脚本存在性
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, "gallery_src", "index.html")
G = os.path.join(ROOT, "Output", "gallery_v2")
L2D = os.path.join(ROOT, "Output", "Live2D")
AB = os.path.join(ROOT, "files", "AssetBundles", "live2d")
AZ = os.path.join(ROOT, "inputs", "azdata")


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    print("=" * 96)
    print("① 覆盖：源包 vs 产物")
    print("=" * 96)
    n_ab = len(os.listdir(AB)) if os.path.isdir(AB) else 0
    n_out = len([d for d in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, d) )]) \
        if os.path.isdir(L2D) else 0
    print(f"  源包 live2d: {n_ab} 个")
    print(f"  已重导产物: {n_out} 个")
    print(f"  覆盖率: {n_out/n_ab*100:.1f}%" if n_ab else "")
    outs = sorted(os.listdir(L2D)) if os.path.isdir(L2D) else []
    print(f"  产物模型: {outs}")

    print("\n" + "=" * 96)
    print("② 前端机制清单（index.html 里已实现的能力）")
    print("=" * 96)
    with open(IDX, encoding="utf-8") as f:
        src = f.read()
    MECH = [
        ("三层跟随（头/身/眼）", r"__l2LookTableNow|LookTable|lookTable"),
        ("拖拽手感（DampingTime）", r"DampingTime|trailTau|tau"),
        ("口型（CubismCriSrcMouthInput）", r"VoiceLevel|mouth|MouthOpenY"),
        ("gyro 陀螺仪", r"gyroTable|gyro"),
        ("参数保留（paramExec 优先级）", r"P_COSTUME|paramExec\.put"),
        ("跨状态量（listener_data）", r"actionStatePins|captureActionState"),
        ("触发门控（enable/ignore）", r"_gateIgnore|action_trigger_active"),
        ("回落（action_trigger_active.idle）", r"fallback_idle|animDispatch"),
        ("WriteDefaultValues（_wdvSkipIdx）", r"_wdvSkipIdx|_writeDefaults"),
        ("换装成组联动（COSTUME_LINK）", r"COSTUME_LINK"),
        ("判定区（CubismRaycastable）", r"hitareas_truth|_load_hitarea_truth|hitAreas"),
        ("互动区命中（hitAt 随机池）", r"const hitAt=|hitAll"),
        ("装扮热区几何（costumeBoxes）", r"costumeBoxes|__costumeGeo"),
        ("参数平滑 smooth/revert", r"setParamSmooth|_smoothTw"),
        ("relation_parameter xy/map", r"relation\.xy|relation\.map"),
        ("react_condition 待机门控", r"_reactBlocked|react_condition"),
        ("动作进度条/暂停", r"_l2InitProgress|_paused"),
    ]
    for name, pat in MECH:
        n = len(re.findall(pat, src))
        mark = "✅" if n else "❌"
        print(f"  {mark} {name:<32} 命中 {n} 次")

    print("\n" + "=" * 96)
    print("③ 判定区真源 vs 产物")
    print("=" * 96)
    truth = load(os.path.join(ROOT, ".diag", "hitareas_truth.json")) or {}
    print(f"  真源清单: {len(truth)} 个模型")
    tot_areas = sum(len(v.get("areas") or []) for v in truth.values())
    print(f"  真源总区数: {tot_areas}")
    for m in outs:
        t = truth.get(m) or {}
        areas = t.get("areas") or []
        groups = t.get("groups") or {}
        nulls = [a for a in areas if not groups.get(a)]
        m3 = load(os.path.join(L2D, m, m + ".model3.json")) or {}
        hits = m3.get("HitAreas") or []
        print(f"  {m:<16} 真源 {len(areas)} 区 / model3 {len(hits)} 区 / 无动作组 {len(nulls)}")

    print("\n" + "=" * 96)
    print("④ 产物数据文件")
    print("=" * 96)
    for fn in ("costume_params.json", "l2d_runtime_meta.json", "motion_curve_sets.json",
               "param_drawables.json", "touchareas.json", "ship_l2d_map.json",
               "anim_state.json", "motion_chain.json"):
        p = os.path.join(G, fn)
        ok = os.path.isfile(p)
        size = os.path.getsize(p) if ok else 0
        print(f"  {'✅' if ok else '❌'} {fn:<26}{size:>10} B")
        if fn == "l2d_runtime_meta.json" and ok:
            d = load(p) or {}
            print(f"      模型 {len(d)} 个（含 look/params/parts/char/gyro）")
        if fn == "costume_params.json" and ok:
            d = load(p) or {}
            print(f"      模型 {len(d)} 个有换装条目")

    print("\n" + "=" * 96)
    print("⑤ 真源表字段使用情况（ship_l2d 35 字段）")
    print("=" * 96)
    l2d = load(os.path.join(AZ, "ship_l2d.json")) or {}
    if l2d:
        fields = Counter()
        for v in l2d.values():
            if isinstance(v, dict):
                for k, val in v.items():
                    if val not in (None, "", [], {}, 0, False):
                        fields[k] += 1
        print(f"  总条目 {len(l2d)}")
        print(f"  {'字段':<26}{'非空条数':>10}")
        for k, n in fields.most_common(40):
            print(f"  {k:<26}{n:>10}")

    print("\n" + "=" * 96)
    print("⑥ 验证脚本存在性（每个机制都要有可跑的判据）")
    print("=" * 96)
    DIAG = os.path.join(ROOT, "scripts", "diag")
    KEY = [
        "l2d_param_retain_verify.py", "l2d_index_audit.py", "l2d_savedparams_order.py",
        "l2d_hitarea_audit.py", "l2d_hit_regression.py", "l2d_retention_audit.py",
        "l2d_moc3_groups.py", "l2d_loop_truth.py", "check_paths.py",
        "diag_server_correct.py", "l2d_page_load_probe.py",
    ]
    for fn in KEY:
        p = os.path.join(DIAG, fn)
        print(f"  {'✅' if os.path.isfile(p) else '❌'} {fn}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
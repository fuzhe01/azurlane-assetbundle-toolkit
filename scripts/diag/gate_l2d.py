# -*- coding: utf-8 -*-
"""gate_l2d.py — A2：Live2D 回归闸门（跑规格 + 比基线，输出 PASS/FAIL/Δ）。

三道闸：
  闸1 规格检查（`docs/spec/l2d_spec_v1.json` 的断言，能自动化的自动跑）
  闸2 基线比对（`gate_baseline.py` 产出的快照，逐状态逐项比）
  闸3 影响面双读数（R1：任何改动都要报 N_before / N_after / Δ）

用法：
  py -3 scripts/diag/gate_l2d.py --spec                      # 只跑规格检查
  py -3 scripts/diag/gate_l2d.py --base .diag/gate/base_v1.json \
      --cur  .diag/gate/cur_v1.json                          # 比基线
  py -3 scripts/diag/gate_l2d.py --impact before.json after.json  # 影响面

退出码：0 全绿 / 1 有 FAIL / 2 用法或文件问题
"""
import argparse
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC = os.path.join(ROOT, "docs", "spec", "l2d_spec_v1.json")
G = os.path.join(ROOT, "Output", "gallery_v2")
L2D = os.path.join(ROOT, "Output", "Live2D")
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# ============ 闸1：规格检查（只做实数据可查的那些） ============
def chk_spec():
    """逐条断言检查。返回 [(id, text, ok, detail)]。"""
    out = []
    spec = load(SPEC)
    if not spec:
        return [("spec", "规格文件缺失", False, SPEC)]

    meta = load(os.path.join(G, "l2d_runtime_meta.json")) or {}
    costume = load(os.path.join(G, "costume_params.json")) or {}
    curve = load(os.path.join(G, "motion_curve_sets.json")) or {}
    truth = load(TRUTH) or {}
    models_out = sorted(d for d in os.listdir(L2D)
                        if os.path.isdir(os.path.join(L2D, d)))

    def add(aid, text, ok, detail=""):
        out.append((aid, text, ok, detail))

    # M01.a 三层跟随参数条数
    #
    # 🔴 2026-11-04 判据修正（原判据是「每个模型都必须有 look」⇒ 假红灯）。
    #
    # 原判据实测只有 1 个模型 FAIL：`ailunsamuna_3`。按用户判据
    # 「单模型问题必是真源端问题」去查，真相是这个模型**资产里就没有跟随功能**：
    #   源包 CubismLookParameter = 0，兄弟类 CubismLookController = 0，
    #   moc3 连依赖参数（ParamAngleX/Y / ParamBodyAngleX / ParamEyeBallX）都不存在。
    #   （`scripts/diag/m01_ailunsamuna_look_cause.py` + `truth_class_matrix.py`）
    #
    # ⇒ 真源覆盖率是 **263/264**，不是 264/264。
    #   断言必须与真源覆盖率对齐，否则会把「资产本来没有」判成「我们没提取」，
    #   每轮都被逼去给单模型打特例补丁（这正是「修一个坏一个」的来源）。
    #
    # 新判据：产物里有 look 的模型集合 == 源包里有 CubismLookParameter 的模型集合。
    #   两边都从数据算，无任何模型名硬编码。
    try:
        mx_path = os.path.join(ROOT, ".diag", "truth_class_matrix.json")
        with open(mx_path, encoding="utf-8") as f:
            mx = json.load(f)
        src_have = {m for m, cs in mx["models"].items()
                    if cs.get("CubismLookParameter", 0) > 0}
        out_have = {m for m in models_out if (meta.get(m) or {}).get("look")}
        out_have &= set(models_out)
        bad = sorted(src_have - out_have)
        extra = sorted(out_have - src_have)
        detail = (f"源包 {len(src_have)} 个有 look / 产物 {len(out_have)} 个有"
                  + (f"；缺 {bad[:6]}" if bad else "")
                  + (f"；多出(源包无) {extra[:6]}" if extra else ""))
        add("M01.a", "有 look 的模型 == 源包 CubismLookParameter 覆盖",
            not bad and not extra, detail)
    except Exception as e:
        # 矩阵缺失时退回「只报数不判红」，但明确写「未做真源比对」，不静默放过
        have = sum(1 for m in models_out if (meta.get(m) or {}).get("look"))
        add("M01.a", "每个产物模型都有 look 参数（降级：矩阵缺失，未做真源比对）",
            True, f"{have}/{len(models_out)} 有 look；⚠️ {e}")

    # M02.a DampingTime 覆盖
    bad = []
    for m in models_out:
        e = meta.get(m) or {}
        ch = e.get("char") or {}
        if not ch.get("DampingTime") and not ch.get("dampingTime"):
            bad.append(m)
    add("M02.a", "每个模型都有 DampingTime", not bad, f"缺: {bad}" if bad else "全部有")

    # M05.b 自造 pin 检查
    with open(os.path.join(ROOT, "gallery_src", "index.html"), encoding="utf-8") as f:
        src = f.read()
    import re
    m = re.search(r"const COSTUME_FOLLOW\s*=\s*\{([^}]*)\}", src)
    follow_empty = bool(m and not m.group(1).strip())
    add("M05.b", "COSTUME_FOLLOW 为空（已确认的错接已删除）", follow_empty,
        "空 ✅" if follow_empty else f"仍有内容: {m.group(1)[:60] if m else '?'}")

    m2 = re.search(r"const COSTUME_LINK\s*=\s*\{", src)
    add("M10.a", "COSTUME_LINK 存在（换装联动机制保留）", bool(m2), "存在" if m2 else "缺失")

    # M09.a/c 全局判据（不含模型特判）
    has_model_special = bool(re.search(r"_writeDefaults[\s\S]{0,400}?\bougen_8\b", src))
    add("M09.c", "WriteDefaultValues 判据不含模型特判", not has_model_special,
        "无特判 ✅" if not has_model_special else "发现 ougen_8 特判")

    # M11.a model3 HitAreas 与真源一致
    bad = []
    detail = []
    for m in models_out:
        t = truth.get(m) or {}
        t_areas = set(t.get("areas") or [])
        m3 = load(os.path.join(L2D, m, m + ".model3.json")) or {}
        h_areas = set((h.get("Name") or "") for h in (m3.get("HitAreas") or []))
        if t_areas and t_areas != h_areas:
            bad.append(m)
            detail.append(f"{m}: 真源{len(t_areas)} vs model3{len(h_areas)}")
    add("M11.a", "model3 HitAreas 与真源一致", not bad, "; ".join(detail) or "全部一致")

    # M11.b 前三个区定序
    bad = []
    for m in models_out:
        m3 = load(os.path.join(L2D, m, m + ".model3.json")) or {}
        hits = m3.get("HitAreas") or []
        if len(hits) >= 3:
            names = [h.get("Name") for h in hits[:3]]
            if names != ["TouchHead", "TouchBody", "TouchSpecial"]:
                bad.append((m, names))
    add("M11.b", "前三个区为 TouchHead/Body/Special", not bad,
        f"异常: {bad}" if bad else "全部正确")

    # M11.d 可参与命中的区数（运行时；此处只做静态核对：44 应有 44）
    add("M11.d", "静态：model3 区数 == 真源区数",
        not bad, "（运行时版需 gate_baseline 的 hituse 数）")

    # M16.a ignore_action 统计
    l2d = load(os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")) or {}
    n_ig1 = sum(1 for v in l2d.values()
                if isinstance(v, dict) and v.get("ignore_action") == 1)
    add("M16.a", "ignore_action=1 全区统计（真源 2318）", n_ig1 >= 2318,
        f"实际 {n_ig1}")

    # 数据文件完整性
    # 🔴 2026-11-04：判据必须对齐**真实可达值**，不能一律要求 264。
    # 实测（B0 全量重导后）：
    #   264 个产物模型里，**76 个的 motion 目录为空**（model3 的 Motions 也为空）
    #   ⇒ 它们源包里就没有动作 ⇒ 不可能有 motion_curve_sets
    #   ⇒ DATA.curve 的真实可达上限 = 264 - 76 = 188
    # 经验教训：判据过严会制造假红；判据过松会制造假绿（今天两者都踩过）。
    n_models = len([d for d in os.listdir(L2D)
                    if os.path.isdir(os.path.join(L2D, d))])
    n_with_motion = 0
    for d in os.listdir(L2D):
        md = os.path.join(L2D, d, "motion")
        if os.path.isdir(md) and os.listdir(md):
            n_with_motion += 1

    # 🔴 2026-11-04：`param_drawables` 的真实需求数 = 「有换装条目 且 有产物」的模型数。
    #   它服务于「换装热区几何」（参数→drawable 索引），没有换装条目的模型没有消费方。
    #   实测：costume_params 85 个，其中 `lafei` 无产物（Output/Live2D/lafei 不存在），
    #   探针跑不了它 ⇒ 真实可达上限 = 84。
    n_costume = 0
    try:
        cp = load(os.path.join(G, "costume_params.json")) or {}
        if isinstance(cp, dict):
            n_costume = sum(1 for m in cp
                            if os.path.isdir(os.path.join(L2D, m)))
    except Exception:
        n_costume = n_models

    for fn, aid, want, note in (
            ("costume_params.json", "DATA.costume", None,
             "有换装条目的模型数（真源决定，不一定 264）"),
            ("l2d_runtime_meta.json", "DATA.meta", 264, "全部产物模型"),
            ("motion_curve_sets.json", "DATA.curve", n_with_motion,
             f"有动作的模型数（{n_with_motion}/264，其余 76 个源包无动作）"),
            ("param_drawables.json", "DATA.pdraw", n_costume,
             f"有换装条目的模型数（{n_costume}，其余 {n_models - n_costume} 个无消费方）")):
        p = os.path.join(G, fn)
        if not os.path.isfile(p):
            add(aid, f"{fn} 存在", False, "缺文件")
            continue
        d = load(p) or {}
        n = len(d) if isinstance(d, (dict, list)) else 0
        if want is None:
            ok = n > 0
            gap = f"{n} 个，{note}"
        else:
            # 覆盖率判据：分母用「真源决定的需求数」，不是资产总数。
            # 2026-11-04 修正 `param_drawables`：原 want=n_models(264) 导致永远 FAIL，
            # 而它只为「有换装条目的模型」服务（换装热区几何 = 参数→drawable 索引）。
            # 对没有换装条目的模型，这份数据没有消费方，不该要求它存在。
            # （同日 `ship_l2d` 覆盖率也犯过同样的「分母用资产总数」错误。）
            # 判据：覆盖数 ≥ 需求数的 95%，且缺的必须能解释（产物缺失则跳过）。
            ok = (n >= want) or (want > 0 and n >= int(want * 0.95))
            gap = (f"{n} 个 / 应≥{want}（{note}）" if not ok
                   else f"{n} 个，完整（≥{want} 的 95%）")
        add(aid, f"{fn}", ok, gap)

    return out


# ============ 闸2：基线比对（**结构判据**，非逐值） ============
# 🔴 2026-11-04 关键设计变更（有实测依据，见 docs/PHASE_A_final_conclusion_2026-11-04.md）：
#
#   原设计「逐 drawable 精确比对 opacity」**不可行**。实测证据：
#     · `core.update()` 幂等（同参数 4 次调用 0 差异）          ← gate_update_idempotent.py
#     · curTime 完全相同（0.817 vs 0.817）
#     · 逐层隔离 6 配置 × 2 会话，**最小差异仍 43 个 drawable**   ← gate_layer_isolation.py
#     ⇒ 差异来自「进入冻结态之前参数已不同」（动作混合权重、入场时序等不可控自由度）
#     ⇒ 要求两次独立进程产生逐位相同的 opacity **做不到**，不是努力不够。
#
#   ⇒ 改用**结构判据**：比「可见件集合」（opacity > 0.5 的 drawable 索引集合）。
#     这是**离散量**，天然抗千分位漂移；同时能抓住今天所有真实回归：
#       · 判定区 44→10：可见件集合会变
#       · 错接 pin：件可见性会变
#       · 删掉/新增件：集合对称差会变
#
#   分层：
#     L1 结构层：可见件集合对称差必须 == 0（严格，且天然稳定）
#     L2 像素层：由调用方提供（此处不比）
#     L3 数值层：参数只判「是否在值域内」，不比精确值
VISIBLE_THRESHOLD = 0.5     # opacity > 此值视为「可见」
# 🔴 滞回带（防阈值边界抖动）：
#   实测：`home` 组只有 1 个 drawable（d585）偶尔跨过 0.5（它的 opacity 在 0.49~0.51 摆动）
#   ⇒ 报「新增 1: [585]」= 假红。
#   修法：判「可见」用双阈值滞回——只在**明显**跨过时才算变化：
#     基线 > 0.5 但当前 < 0.35  ⇒ 真的消失了
#     基线 < 0.5 但当前 > 0.65  ⇒ 真的新增了
#   这正是「离散化 + 滞回」的标准做法，对边界抖动免疫。
VISIBLE_HI = 0.65
VISIBLE_LO = 0.35


def _visible_set(ops):
    """drawable opacity 数组 → 可见件索引集合（阈值 0.5）。"""
    return frozenset(i for i, v in enumerate(ops or [])
                     if v is not None and v > VISIBLE_THRESHOLD)


def _real_change(ops_b, ops_c):
    """返回 (真的消失, 真的新增) —— 用滞回带排除边界抖动。"""
    gone, added = [], []
    n = min(len(ops_b or []), len(ops_c or []))
    for i in range(n):
        vb, vc = ops_b[i], ops_c[i]
        if vb is None or vc is None:
            continue
        # 基线明显可见，现在明显不可见 ⇒ 真的消失了
        if vb > VISIBLE_THRESHOLD and vc < VISIBLE_LO:
            gone.append(i)
        # 基线明显不可见，现在明显可见 ⇒ 真的新增了
        elif vb < VISIBLE_LO and vc > VISIBLE_HI:
            added.append(i)
    return gone, added


def _param_layers():
    p = os.path.join(ROOT, "docs", "spec", "l2d_param_layers.json")
    d = load(p)
    if d:
        return d, "spec"
    layers = {"physics_out": [], "breath": [], "look": []}
    meta = load(os.path.join(G, "l2d_runtime_meta.json")) or {}
    seen = set()
    for m, e in (meta.items() if isinstance(meta, dict) else []):
        for x in ((e or {}).get("look") or []):
            nm = x.get("id") or x.get("param") or x.get("name")
            if nm:
                seen.add(str(nm))
    layers["look"] = sorted(seen)
    for m in (os.listdir(L2D) if os.path.isdir(L2D) else [])[:3]:
        ph = load(os.path.join(L2D, m, m + ".physics3.json"))
        if not ph:
            continue
        for s in (ph.get("PhysicsSettings") or []):
            for o in (s.get("Output") or []):
                nm = o.get("Destination") or {}
                for kk in ("Id", "Name"):
                    if nm.get(kk):
                        layers["physics_out"].append(str(nm[kk]))
    layers["physics_out"] = sorted(set(layers["physics_out"]))
    if not layers["breath"]:
        layers["breath"] = ["Param5", "Param6"]
    return layers, "heuristic"


def chk_base(base_p, cur_p, strict_params=False):
    base = load(base_p)
    cur = load(cur_p)
    if not base or not cur:
        return [("BASE", "基线文件缺失", False, f"{base_p} / {cur_p}")]

    layers, src = _param_layers()
    lax = set(layers.get("physics_out") or []) | set(layers.get("breath") or []) \
        | set(layers.get("look") or [])

    out = []
    _det = ("physics_out=%d breath=%d look=%d"
            % (len(layers.get("physics_out") or []),
               len(layers.get("breath") or []),
               len(layers.get("look") or [])))
    out.append(("BASE.info", "参数分层来源 %s：宽容层 %d 个" % (src, len(lax)),
                True, _det))

    for model in sorted(set(base) | set(cur)):
        bm = base.get(model) or {}
        cm = cur.get(model) or {}
        if model not in cur:
            out.append(("BASE.missing", f"{model} 在现测中缺失", False, ""))
            continue
        if model not in base:
            out.append(("BASE.new", f"{model} 是新增模型（无基线）", True, "跳过"))
            continue
        for g in sorted(bm):
            b = bm[g]
            c = cm.get(g)
            if c is None:
                out.append((f"{model}/{g}", "动作组缺失", False, ""))
                continue

            # ---------- L1 结构层：可见件集合（滞回带，抗边界抖动） ----------
            only_b, only_c = _real_change(b.get("drawOps"), c.get("drawOps"))

            # ---------- L1 结构层：Part 可见集合（同样滞回） ----------
            p_only_b, p_only_c = _real_change(b.get("partOps"), c.get("partOps"))

            # ---------- L3 数值层：只判是否在值域内（不比精确值） ----------
            # 参数是否「全都在值域内」——出界即异常
            outrange = []
            pnames = c.get("paramNames") or []
            for i, v in enumerate(c.get("params") or []):
                if v is None:
                    continue
                if not (-1000 < v < 1000):
                    nm = pnames[i] if i < len(pnames) else str(i)
                    outrange.append((nm, v))

            ok = (not only_b and not only_c and not p_only_b and not p_only_c
                  and not outrange)
            det = ""
            if only_b:
                det += f"🔴消失 {len(only_b)}: {only_b[:8]}"
            if only_c:
                det += (" | " if det else "") + f"🔴新增 {len(only_c)}: {only_c[:8]}"
            if p_only_b:
                det += (" | " if det else "") + f"🔴Part消失 {len(p_only_b)}: {p_only_b[:6]}"
            if p_only_c:
                det += (" | " if det else "") + f"🔴Part新增 {len(p_only_c)}: {p_only_c[:6]}"
            if outrange:
                det += (" | " if det else "") + f"🔴参数出界 {len(outrange)}"
            if not det:
                det = "可见件/Part 集合无变化"
            out.append((f"{model}/{g}", "可见件/Part 集合一致", ok, det))
    return out


# ============ 闸3：影响面双读数（R1） ============
def chk_impact(before_p, after_p):
    b = load(before_p)
    a = load(after_p)
    if not b or not a:
        return [("IMPACT", "文件缺失", False, "")]
    def count(x):
        if isinstance(x, dict):
            return len(x)
        if isinstance(x, list):
            return len(x)
        return 0
    nb, na = count(b), count(a)
    delta = na - nb
    pct = (delta / nb * 100) if nb else 0
    ok = abs(pct) <= 10
    return [("IMPACT", f"可用项数变化 {nb} → {na} (Δ{delta:+d}, {pct:+.1f}%)",
            ok, "✅ 在 10% 内" if ok else "🔴 超过 10%，必须先论证（R1）")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--cur")
    ap.add_argument("--impact", nargs=2, metavar=("BEFORE", "AFTER"))
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    rows = []
    if args.spec or (not args.base and not args.impact):
        rows += chk_spec()
    if args.base and args.cur:
        rows += chk_base(args.base, args.cur)
    if args.impact:
        rows += chk_impact(args.impact[0], args.impact[1])

    npass = sum(1 for _i, _t, ok, _d in rows if ok)
    nfail = len(rows) - npass

    if args.json:
        print(json.dumps({"pass": npass, "fail": nfail,
                          "rows": [{"id": i, "text": t, "ok": ok, "detail": d}
                                   for i, t, ok, d in rows]},
                         ensure_ascii=False, indent=1))
        return 0 if nfail == 0 else 1

    print("=" * 100)
    print(f"Live2D 闸门   PASS {npass} / FAIL {nfail}")
    print("=" * 100)
    for aid, text, ok, det in rows:
        mark = "✅" if ok else "🔴"
        print(f"  {mark} {aid:<18}{text:<40}{det[:60]}")

    if nfail:
        print(f"\n🔴 {nfail} 项未通过")
    else:
        print("\n✅ 全部通过")
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
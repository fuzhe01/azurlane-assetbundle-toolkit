# -*- coding: utf-8 -*-
"""待办 1/2/3 合并执行：手写表回真源核对 + revert 定性 + LOST 定性。

## 待办1  COSTUME_DRAG / STATE_TOGGLES 逐项回真源
   ougen_8 栽在 COSTUME_DRAG 手写 `Param373`，而真源是 `MoveCamera`。
   对表里每个 (模型, id)，问：真源该皮肤的对应行里，
   · 这个 id 是不是 `parameter`？
   · 这个 id 是不是 `draw_able_name`？
   · 两者都不是 ⇒ 无真源出处（推断）

## 待办2  revert 49 条
   区分「空 vs -1」（等价）与「正数 vs -1」（语义相反）。

## 待办3  LOST 12 条
   该 skin 是否有模型目录 / 是否在画廊 index。

用法：py -3 scripts/diag/audit_todo123.py
"""
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")
SKIN = os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json")
IDX = os.path.join(ROOT, "Output", "gallery_v2", "index.json")


def load(p):
    return json.load(open(p, encoding="utf-8"))


def main():
    src = load(SRC)
    mp = load(MAP)
    skin = load(SKIN)

    skin_to_model = {}
    for k, v in skin.items():
        if isinstance(v, dict):
            p = str(v.get("painting") or "").strip()
            if p:
                skin_to_model[str(k)] = p
    model_to_skin = defaultdict(list)
    for s, m in skin_to_model.items():
        model_to_skin[m].append(s)

    rows = [v for v in src.values() if isinstance(v, dict)]

    # ══════════════ 待办 1：手写表回真源 ══════════════
    print("=" * 70)
    print("待办 1：前端手写表逐项回真源核对")
    print("=" * 70)

    manual = {
        "COSTUME_DRAG": {
            "feiteliekaer_4": ["touch_drag28"],
            "ougen_8": ["Param373"],
        },
        "STATE_TOGGLES": {
            "ougen_8": ["touchdrag17", "ShoseOff"],
            "aersasi_2": ["touchdrag1", "touch_drag1"],
        },
    }

    for tname, ent in manual.items():
        print()
        print("--- %s ---" % tname)
        for model, ids in ent.items():
            skins = model_to_skin.get(model, [])
            print("  模型 %s  (skin %s)" % (model, skins))
            # 收集该模型所有真源行
            mrows = [r for r in rows if str(r.get("ship_skin_id")) in set(skins)]
            params = set(str(r.get("parameter") or "").strip() for r in mrows)
            draws = set(str(r.get("draw_able_name") or "").strip() for r in mrows)
            for i in ids:
                as_param = i in params
                as_draw = i in draws
                if as_param:
                    src_row = next(r for r in mrows
                                   if str(r.get("parameter") or "").strip() == i)
                    verdict = "✅ 真源 parameter"
                    extra = "draw=%s off=(%s,%s) range=%s" % (
                        src_row.get("draw_able_name"), src_row.get("offset_x"),
                        src_row.get("offset_y"), src_row.get("range"))
                elif as_draw:
                    src_row = next(r for r in mrows
                                   if str(r.get("draw_able_name") or "").strip() == i)
                    verdict = "⚠️ 只是 drawable 名，不是 parameter"
                    extra = "真源这行 parameter=%r" % src_row.get("parameter")
                else:
                    verdict = "❌ 真源里既不是 parameter 也不是 drawable"
                    extra = "（无出处 ⇒ 推断/猜测）"
                print("    %-14s %s   %s" % (i, verdict, extra))

    # ══════════════ 待办 2：revert 49 条 ══════════════
    print()
    print("=" * 70)
    print("待办 2：revert 49 条差异定性")
    print("=" * 70)

    page_by_id = {}
    for model, rws in mp.items():
        for r in rws:
            if r.get("id"):
                page_by_id[r["id"]] = (model, r)

    def num(v, d=0.0):
        if v is None or v == "" or v == []:
            return d
        try:
            return float(v)
        except (TypeError, ValueError):
            return d

    diff = []
    for r in rows:
        rid = r.get("id")
        if rid not in page_by_id:
            continue
        model, p = page_by_id[rid]
        sv, pv = num(r.get("revert"), -1), num(p.get("revert"), -1)
        if abs(sv - pv) > 1e-6:
            diff.append({"id": rid, "model": model,
                         "draw": p.get("draw"),
                         "src": r.get("revert"), "page": p.get("revert"),
                         "src_n": sv, "page_n": pv})

    cats = Counter()
    for d in diff:
        s, p = d["src_n"], d["page_n"]
        if p == -1 and s > 0:
            cats["★_真源回弹_页面不回弹(语义相反)"] += 1
        elif s == -1 and p > 0:
            cats["★_真源不回弹_页面回弹(语义相反)"] += 1
        elif (s <= 0) != (p <= 0):
            cats["★_回弹与否判断相反"] += 1
        else:
            cats["数值不同但同为回弹/不回弹"] += 1

    print("revert 差异条数 : %d" % len(diff))
    for k, n in cats.most_common():
        print("  %-36s %d" % (k, n))
    print()
    severe = [d for d in diff if d["src_n"] != d["page_n"]
              and ((d["src_n"] <= 0) != (d["page_n"] <= 0))]
    print("语义相反（真缺陷）: %d" % len(severe))
    for d in severe[:20]:
        print("  %-18s %-14s 真源=%-6s 页面=%s" % (
            d["model"], d["draw"], d["src"], d["page"]))
    mild = [d for d in diff if d not in severe]
    print()
    print("仅数值不同（同为回弹）前 10:")
    for d in mild[:10]:
        print("  %-18s %-14s 真源=%-6s 页面=%s" % (
            d["model"], d["draw"], d["src"], d["page"]))

    # ══════════════ 待办 3：LOST 12 条 ══════════════
    print()
    print("=" * 70)
    print("待办 3：LOST 12 条定性")
    print("=" * 70)

    src_ids = {r.get("id") for r in rows if r.get("id")}
    page_ids = set(page_by_id)
    lost = sorted(src_ids - page_ids)
    print("LOST 条数 : %d" % len(lost))
    for rid in lost:
        r = next(x for x in rows if x.get("id") == rid)
        sid = str(r.get("ship_skin_id"))
        model = skin_to_model.get(sid)
        in_mp = model in mp if model else False
        print("  id=%-10s skin=%-8s draw=%-12s param=%-20s model=%-16s in_map=%s"
              % (rid, sid, r.get("draw_able_name"), r.get("parameter"),
                 model or "(无)", in_mp))

    out = os.path.join(ROOT, ".diag", "audit_todo123.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"revert_diff": diff, "revert_severe": severe, "lost": lost},
                  f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
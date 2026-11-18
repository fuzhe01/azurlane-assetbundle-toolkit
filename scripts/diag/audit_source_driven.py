# -*- coding: utf-8 -*-
"""真源驱动审计（双向）—— 回答「还有多少 ougen_8 式漏项」。

## 方法论（这是本脚本存在的理由）
之前所有审计都是**页面驱动**：拿页面产物去和真源比，只能发现「搬错了」，
发现不了「该做没做」——因为漏掉的东西在页面里根本不存在，无从比对。

`ougen_8` 就是这么漏的：
    真源写着 TouchDrag20 → MoveCamera → offset_x=200
    页面手写表写的是 Param373（从 moc3 猜的）
    数据管线审计看不见它（手写表不过管线）

本脚本改成**真源驱动**：从真源出发枚举「游戏里存在交互的地方」，
逐个问「页面对这一行做了什么」。答案只能是：
    BOUND       页面绑了参数，且参数名 = 真源参数名          ✅
    BOUND_OTHER 页面绑了参数，但名字不同                    ⚠️  需人判
    ACTION_ONLY 页面只播动作，不驱动参数                     ✅/⚠️ 看真源语义
    MANUAL      走前端手写表（COSTUME_DRAG / STATE_TOGGLES） 需回真源核对
    NOTHING     页面完全没处理                               ❌ 候选漏项

用法：
    py -3 scripts/diag/audit_source_driven.py            # 汇总
    py -3 scripts/diag/audit_source_driven.py --detail   # 逐条
    py -3 scripts/diag/audit_source_driven.py --only NOTHING
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, r"scripts")
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")
SKIN = os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json")
HTML = os.path.join(ROOT, "gallery_src", "index.html")


# ────────────────────── 1. 解析前端手写表 ──────────────────────
def parse_manual_tables():
    """从 index.html 抽出 COSTUME_DRAG / STATE_TOGGLES / COSTUME_DEFAULT_ON 的条目。

    不用正则瞎猜，改为**按大括号配对**截取整张表，再从中提取 `'模型名': [...]`。
    """
    txt = open(HTML, encoding="utf-8").read()
    out = {}

    def block(const_name):
        m = re.search(r"^const\s+%s\s*=\s*\{" % re.escape(const_name),
                      txt, re.M)
        if not m:
            return ""
        i = m.end() - 1
        depth = 0
        while i < len(txt):
            c = txt[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return txt[m.end() - 1:i + 1]
            i += 1
        return txt[m.end() - 1:]

    for name in ("COSTUME_DRAG", "STATE_TOGGLES", "COSTUME_DEFAULT_ON"):
        body = block(name)
        entries = defaultdict(list)
        # 去注释再抽，避免注释里的示例被当成真条目
        clean = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
        for mm in re.finditer(r"'([A-Za-z0-9_]+)'\s*:\s*\[(.*?)\]", clean, re.S):
            model = mm.group(1)
            inner = mm.group(2)
            ids = re.findall(r"(?:id|trigger)\s*:\s*'([^']+)'", inner)
            if ids:
                entries[model].extend(ids)
        out[name] = dict(entries)
    return out


# ────────────────────── 2. 真源：什么算「有交互」 ──────────────────────
def row_is_interactive(r):
    """真源里这一行是否要求玩家能做点什么。"""
    reasons = []
    if r.get("offset_x") or r.get("offset_y"):
        reasons.append("drag")           # 拖动
    at = r.get("action_trigger")
    if isinstance(at, dict) and at:
        reasons.append("action")         # 点击/按住播动作
    elif isinstance(at, str) and at.strip():
        reasons.append("action")
    if r.get("parts_data"):
        pd = r["parts_data"]
        if isinstance(pd, dict) and pd.get("parts"):
            reasons.append("parts")      # 档位切换
    if r.get("relation_parameter"):
        rp = r["relation_parameter"]
        if isinstance(rp, dict) and rp.get("list"):
            reasons.append("relation")
    if r.get("listener_data"):
        ld = r["listener_data"]
        if isinstance(ld, dict) and (ld.get("change") or ld.get("apply")):
            reasons.append("listener")
    if r.get("react_condition"):
        rc = r["react_condition"]
        if isinstance(rc, dict) and rc:
            reasons.append("react")
    return reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=60)
    a = ap.parse_args()

    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))
    skin = json.load(open(SKIN, encoding="utf-8"))
    manual = parse_manual_tables()

    # skin_id → 模型目录名（用 painting 字段）
    skin_to_model = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        p = str(v.get("painting") or "").strip()
        if p:
            skin_to_model[k] = p

    print("=== 前端手写表盘点 ===")
    for n, e in manual.items():
        tot = sum(len(v) for v in e.values())
        print("  %-20s %d 条 / %d 模型  %s"
              % (n, tot, len(e), dict(e) if e else "（空）"))
    print()

    # 页面 map: 模型 → 两种索引
    #   by_id  —— 权威配对键（真源行 id 唯一，产物直接落 id）
    #   by_draw —— 兜底（仅当产物缺 id 时用；多行 drawable 会互相覆盖 ⇒ 不可作权威）
    page_by_id = {}
    page_by_model_draw = {}
    all_page_ids = []
    for model, rows in mp.items():
        for r in rows:
            if r.get("id"):
                page_by_id[r["id"]] = (model, r)
                all_page_ids.append(r["id"])
            if r.get("draw"):
                page_by_model_draw[(model, str(r["draw"]).lower())] = r

    # ★ 自检 R-B：配对键唯一性。若 draw 名有大量重复，按 draw 配对必然制造假缺陷。
    draw_keys = list(page_by_model_draw.keys())
    dup_draw = len(draw_keys) - len(set(k[1] for k in draw_keys))
    print("[pairing-audit] 产物 id 唯一: %s (%d ids / %d unique)" %
          (len(all_page_ids) == len(set(all_page_ids)), len(all_page_ids), len(set(all_page_ids))))
    print("[pairing-audit] 同模型内 draw 名重复组数: %d  ← 这些必须按 id 配对" % dup_draw)

    # 手写表索引：模型 → set(id)
    manual_by_model = defaultdict(set)
    for tname, ent in manual.items():
        for model, ids in ent.items():
            for i in ids:
                manual_by_model[model].add(i.lower())

    rows = [v for v in src.values() if isinstance(v, dict)]
    verdicts = []
    for r in rows:
        reasons = row_is_interactive(r)
        if not reasons:
            continue
        sid = r.get("ship_skin_id")
        model = skin_to_model.get(str(sid))
        draw = str(r.get("draw_able_name") or "")
        par = str(r.get("parameter") or "").strip()
        rec = {
            "id": r.get("id"), "skin": sid, "model": model, "draw": draw,
            "src_param": par, "reasons": reasons,
            "offset": [r.get("offset_x"), r.get("offset_y")],
            "range": r.get("range"),
        }
        if not model:
            rec["verdict"] = "NO_MODEL"      # 该 skin 无模型目录
            verdicts.append(rec)
            continue
        # ★ 配对口径（2026-11-18 修正）：优先按 id，兜底才按 draw。
        # 之前只按 draw 配对，对「同一 drawable 多行绑不同参数」的模型
        # （shengluyisi_5 等 152 组）会取到最后一行，制造 55 条假 BOUND_OTHER。
        hit = page_by_id.get(r.get("id"))
        pr = hit[1] if hit else page_by_model_draw.get((model, draw.lower()))
        in_manual = draw.lower() in manual_by_model.get(model, set()) or \
            par.lower() in manual_by_model.get(model, set())

        if not hit and pr is not None:
            rec["match_by"] = "draw(兜底,多行不可靠)"
        else:
            rec["match_by"] = "id"

        if pr is None:
            rec["verdict"] = "NOTHING" if not in_manual else "MANUAL_ONLY"
            rec["page"] = None
        else:
            pp = str(pr.get("param") or "").strip()
            rec["page"] = {"kind": pr.get("kind"), "param": pp,
                           "action": pr.get("action")}
            if in_manual:
                rec["verdict"] = "MANUAL"
            elif pp and par and pp.lower() == par.lower():
                rec["verdict"] = "BOUND"
            elif pp and par and pp.lower() != par.lower():
                rec["verdict"] = "BOUND_OTHER"
            elif pp and not par:
                rec["verdict"] = "BOUND_EXTRA"
            elif not pp and par:
                rec["verdict"] = "ACTION_ONLY"
            else:
                rec["verdict"] = "NO_PARAM_BOTH"
        verdicts.append(rec)

    print("=== 真源驱动的判定分布（%d 个有交互的行）===" % len(verdicts))
    c = Counter(v["verdict"] for v in verdicts)
    for k, n in c.most_common():
        mark = {"BOUND": "✅", "NO_PARAM_BOTH": "✅", "ACTION_ONLY": "·",
                "MANUAL": "·", "MANUAL_ONLY": "·", "BOUND_OTHER": "⚠️",
                "BOUND_EXTRA": "⚠️", "NOTHING": "❌", "NO_MODEL": "—"}.get(k, "?")
        print("  %-16s %-4s %d" % (k, mark, n))

    warn = [v for v in verdicts if v["verdict"] in ("BOUND_OTHER", "NOTHING")]
    print()
    print("=== ⚠️ 需要人判的 %d 条 ===" % len(warn))
    for v in warn[:a.limit]:
        print("  %-18s %-14s 真源=%-22s 页面=%-22s [%s] %s"
              % (v["model"] or "?", v["draw"], v["src_param"] or "(空)",
                 (v.get("page") or {}).get("param") or "(空)",
                 v["verdict"], ",".join(v["reasons"])))

    if a.detail:
        for name in ("NOTHING", "BOUND_OTHER", "BOUND_EXTRA"):
            grp = [v for v in verdicts if v["verdict"] == name]
            print()
            print("--- %s 全量 %d 条 ---" % (name, len(grp)))
            for v in grp[:a.limit]:
                print("  %-18s %-14s src=%-22s page=%-22s off=%s range=%s"
                      % (v["model"] or "?", v["draw"], v["src_param"] or "(空)",
                         (v.get("page") or {}).get("param") or "(空)",
                         v["offset"], v["range"]))

    out = os.path.join(ROOT, ".diag", "audit_source_driven.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"manual_tables": manual, "verdicts": verdicts},
                  f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
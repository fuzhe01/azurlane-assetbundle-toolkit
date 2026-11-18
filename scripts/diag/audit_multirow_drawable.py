# -*- coding: utf-8 -*-
"""结构性发现核对：真源「同一 drawable 多行绑不同参数」有多普遍。

`shengluyisi_5` 的 TouchIdle1 在真源里出现 5 次（touch_drag3/6/9/12/15），
页面只能绑一个 ⇒ 这**不是绑错**，而是「真源一对多、页面一对一」的结构性差异。

本脚本量化这个模式：
    ① 全库有多少 (skin, drawable) 组合在真源里出现 >1 次
    ② 其中页面对它绑了几个参数
    ③ 那些「真源多行、页面只绑 1 个」的，是否属于可接受的简化

用法：py -3 scripts/diag/audit_multirow_drawable.py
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


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))
    skin = json.load(open(SKIN, encoding="utf-8"))

    skin_to_model = {}
    for k, v in skin.items():
        if isinstance(v, dict):
            p = str(v.get("painting") or "").strip()
            if p:
                skin_to_model[str(k)] = p

    rows = [v for v in src.values() if isinstance(v, dict)]

    # 真源：按 (skin, draw) 分组
    grp = defaultdict(list)
    for r in rows:
        k = (str(r.get("ship_skin_id")), str(r.get("draw_able_name") or ""))
        grp[k].append(r)

    multi = {k: v for k, v in grp.items() if len(v) > 1}
    print("真源 (skin, drawable) 组合总数 : %d" % len(grp))
    print("其中出现 >1 次的              : %d" % len(multi))
    print()
    dist = Counter(len(v) for v in multi.values())
    print("重复次数分布 :", dict(sorted(dist.items())))

    # 只看这些多行组里，各行参数名是否不同
    diff_param = 0
    same_param = 0
    for k, vs in multi.items():
        ps = set(str(r.get("parameter") or "").strip() for r in vs)
        if len(ps) > 1:
            diff_param += 1
        else:
            same_param += 1
    print()
    print("多行组中「各行参数名不同」: %d" % diff_param)
    print("多行组中「各行参数名相同」: %d" % same_param)

    # 页面对这些多行组绑了几个
    print()
    print("=== 多行组的页面处理 ===")
    samples = []
    for k, vs in list(multi.items()):
        sid, draw = k
        model = skin_to_model.get(sid)
        if not model or model not in mp:
            continue
        prows = [r for r in mp[model]
                 if str(r.get("draw") or "").lower() == draw.lower()]
        src_ps = [str(r.get("parameter") or "").strip() for r in vs]
        page_ps = [str(r.get("param") or "").strip() for r in prows]
        nz_src = [p for p in src_ps if p and p != "empty"]
        nz_page = [p for p in page_ps if p]
        samples.append({
            "model": model, "draw": draw,
            "src_rows": len(vs), "src_params": src_ps,
            "page_rows": len(prows), "page_params": page_ps,
            "src_uniq": len(set(nz_src)), "page_uniq": len(set(nz_page)),
        })

    # 分类
    c = Counter()
    for s in samples:
        if s["src_uniq"] <= 1:
            c["A_真源本身只有一个参数"] += 1
        elif s["page_uniq"] == 0:
            c["B_页面一个都没绑"] += 1
        elif s["page_uniq"] == 1:
            c["C_真源多参数_页面只绑1个"] += 1
        elif s["page_uniq"] >= s["src_uniq"]:
            c["D_页面绑全了"] += 1
        else:
            c["E_页面绑了部分"] += 1

    print("可对照的模型内多行组 : %d" % len(samples))
    for k2, n in c.most_common():
        print("  %-26s %d" % (k2, n))

    print()
    print("=== C 类明细（真源多参数、页面只绑 1 个）前 30 ===")
    cc = [s for s in samples if s["src_uniq"] > 1 and s["page_uniq"] == 1]
    for s in cc[:30]:
        print("  %-18s %-14s 真源 %d 参数 %s → 页面 %s"
              % (s["model"], s["draw"], s["src_uniq"],
                 [p for p in s["src_params"] if p and p != "empty"][:6],
                 s["page_params"]))

    print()
    print("=== B 类明细（真源有参数、页面一个都没绑）前 20 ===")
    bb = [s for s in samples if s["src_uniq"] >= 1 and s["page_uniq"] == 0]
    for s in bb[:20]:
        print("  %-18s %-14s 真源=%s"
              % (s["model"], s["draw"], [p for p in s["src_params"] if p and p != "empty"][:6]))

    out = os.path.join(ROOT, ".diag", "audit_multirow.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"cats": dict(c), "samples": samples}, f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
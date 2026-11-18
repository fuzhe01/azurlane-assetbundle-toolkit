# -*- coding: utf-8 -*-
"""定性：BOUND_OTHER（55 条）+ NOTHING（267 条）到底是真缺陷还是测量噪声。

## 为什么要分
`audit_source_driven.py` 只做配对，不下结论。这两类里混着：
    · 真缺陷（页面绑错参数 / 完全没做）
    · 模型名映射错（skin.painting ≠ 画廊目录名 ⇒ 拿错模型的页面数据）
    · moc3 里没有该参数（绑了也没用）
    · 真源 `empty` 哨兵（本来就没参数）

先判「这个模型名对不对」，再判「这个参数在 moc3 里有没有」，
剩下的才是真缺陷。

用法：py -3 scripts/diag/audit_source_driven_verdict.py
"""
import json
import os
import sys
from collections import Counter

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

AUDIT = os.path.join(ROOT, ".diag", "audit_source_driven.json")
MOC3 = os.path.join(ROOT, "Output", "gallery_v2", "moc3_params.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")


def main():
    d = json.load(open(AUDIT, encoding="utf-8"))
    vs = d["verdicts"]
    moc3 = json.load(open(MOC3, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))

    def params_of(model):
        v = moc3.get(model)
        if v is None:
            return None
        if isinstance(v, list):
            return set(str(x) for x in v)
        if isinstance(v, dict):
            for k in ("params", "parameters", "list"):
                if isinstance(v.get(k), list):
                    return set(str(x) for x in v[k])
            return set(str(x) for x in v.keys())
        return None

    page_models = set(mp)

    cats = Counter()
    real = []

    for v in vs:
        name = v["verdict"]
        if name not in ("NOTHING", "BOUND_OTHER", "BOUND_EXTRA"):
            continue
        model = v.get("model")
        srcp = str(v.get("src_param") or "").strip()

        # 1) 模型名在不在画廊 index 里
        if model not in page_models:
            cats["Z_model_not_in_gallery"] += 1
            continue
        # 2) 真源 empty 哨兵
        if srcp in ("", "empty"):
            cats["Y_src_empty_sentinel"] += 1
            continue
        # 3) moc3 里有没有这个参数
        ps = params_of(model)
        if ps is None:
            cats["X_model_not_in_moc3"] += 1
            continue
        if srcp not in ps:
            cats["W_param_not_in_moc3"] += 1
            continue

        # 剩下的：moc3 有、模型在、真源不是哨兵
        cats["★_REAL_" + name] += 1
        real.append(v)

    print("=== 定性结果 ===")
    order = ["★_REAL_BOUND_OTHER", "★_REAL_NOTHING", "★_REAL_BOUND_EXTRA",
             "W_param_not_in_moc3", "X_model_not_in_moc3",
             "Y_src_empty_sentinel", "Z_model_not_in_gallery"]
    for k in order:
        if cats.get(k):
            print("  %-26s %d" % (k, cats[k]))
    for k, n in cats.items():
        if k not in order:
            print("  %-26s %d" % (k, n))

    # 真缺陷按模型聚合
    print()
    print("=== ★ 真缺陷候选 %d 条，按模型 ===" % len(real))
    mc = Counter(v["model"] for v in real)
    for m, n in mc.most_common(20):
        print("  %-20s %d" % (m, n))

    print()
    print("=== BOUND_OTHER 明细（绑错名字，最可疑）===")
    bo = [v for v in real if v["verdict"] == "BOUND_OTHER"]
    print("数量 : %d" % len(bo))
    for v in bo[:50]:
        print("  %-18s %-14s 真源=%-24s 页面=%-22s off=%s"
              % (v["model"], v["draw"], v["src_param"],
                 (v.get("page") or {}).get("param") or "(空)", v["offset"]))

    print()
    print("=== NOTHING 明细（完全没处理，前 40）===")
    no = [v for v in real if v["verdict"] == "NOTHING"]
    print("数量 : %d" % len(no))
    for v in no[:40]:
        print("  %-18s %-14s 真源=%-24s off=%s reasons=%s"
              % (v["model"], v["draw"], v["src_param"] or "(空)",
                 v["offset"], ",".join(v["reasons"])))

    out = os.path.join(ROOT, ".diag", "audit_source_driven_verdict.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"cats": dict(cats), "real": real}, f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
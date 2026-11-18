# -*- coding: utf-8 -*-
"""验证：页面 param 为空的 1955 行，其真源参数名是否真实存在于该模型 moc3。

## 为什么必须查
v2 审计发现 1955 行「真源有 parameter、页面 param 空」。
但这**不一定是缺陷**——如果那个参数名在对应模型的 moc3 里根本不存在，
页面丢弃它是**正确**的（绑了也写不进 core）。

只有「moc3 里存在」的行才是真缺陷。

用法：py -3 scripts/diag/audit_param_missing_moc3.py
"""
import json
import os
import sys
from collections import Counter

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

MOC3 = os.path.join(ROOT, "Output", "gallery_v2", "moc3_params.json")
AUDIT = os.path.join(ROOT, ".diag", "audit_param_missing.json")


def main():
    if not os.path.isfile(AUDIT):
        print("先跑 audit_param_missing.py")
        return 2
    d = json.load(open(AUDIT, encoding="utf-8"))
    rows = d["all"]

    moc3 = json.load(open(MOC3, encoding="utf-8"))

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

    has = []
    no_moc3 = []
    missing = []
    for it in rows:
        m = it["model"]
        par = str(it["src_par"] or "").strip()
        # ⚠️ "empty" 是**真源的哨兵值**，表示"这行没有参数"，不是参数名。
        #    第一版把它算进"真缺陷"，导致 1826 这个假数字（feiteliekaer_4 86 条全是它）。
        if par in ("", "empty"):
            missing.append(it)
            continue
        ps = params_of(m)
        if ps is None:
            no_moc3.append(it)
            continue
        if par in ps:
            has.append(it)
        else:
            missing.append(it)

    print("页面 param 空的行总数 : %d" % len(rows))
    print()
    print("  moc3 有该参数 ⇒ **真缺陷**（页面该绑却没绑）: %d" % len(has))
    print("  moc3 无该参数 ⇒ 页面丢弃是正确的          : %d" % len(missing))
    print("  该模型不在 moc3_params.json 里            : %d" % len(no_moc3))

    if has:
        print()
        print("=== ★ 真缺陷清单（moc3 里存在但页面没绑）===")
        mc = Counter(x["model"] for x in has)
        print("涉及模型 %d 个: %s" % (len(mc), dict(mc.most_common(10))))
        print()
        # 只列可拖动的（有 offset）
        drag = [x for x in has if x["offset_x"] or x["offset_y"]]
        print("其中「可拖动」的 : %d 条 ← 这些拖动在页面上不改参数" % len(drag))
        for x in drag[:40]:
            print("  %-18s %-14s 参数=%-22s offx=%-6s offy=%-6s range=%s"
                  % (x["model"], x["draw"], x["src_par"],
                     x["offset_x"], x["offset_y"], x["range"]))

    if missing:
        print()
        print("=== 非缺陷（moc3 无该参数）的前 20 ===")
        for x in missing[:20]:
            print("  %-18s %-14s 参数=%-24s" % (x["model"], x["draw"], x["src_par"]))

    out = os.path.join(ROOT, ".diag", "audit_param_missing_moc3.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"real_defect": has, "not_defect": missing,
                   "no_moc3": no_moc3}, f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
# -*- coding: utf-8 -*-
"""待办 3 终局：LOST/低覆盖是不是「大小写不匹配」造成的测量假象。

## 发现
`audit_model_row_coverage.py` 报 5 个模型覆盖率 0%，`buleisite_2` 只有 15%。
但磁盘上这些目录**都存在**：
    真源 painting = liekexingdunII_2   磁盘 = liekexingdunii_2   ← 大小写不同
    lafeiii_3 / yuekechengii_3 / beianpudunii_2 同理

⇒ 若按大小写不敏感配对，覆盖率可能恢复。
  但也可能真的丢了行 —— 必须分辨。

本脚本：用 casefold 重新配对，重算覆盖率。差异即"真丢失"。

用法：py -3 scripts/diag/audit_coverage_casefold.py
"""
import json
import os
import sys
from collections import defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")
SKIN = os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json")
L2D = os.path.join(ROOT, "Output", "Live2D")

SUSPECT = ["lafei", "liekexingdunII_2", "yuekechengII_3", "lafeiII_3",
           "beianpudunII_2", "buleisite_2", "yilishabai_6"]


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))

    # 磁盘目录 + map 键，都建 casefold 索引
    disk = {d.name.casefold(): d.name for d in os.scandir(L2D) if d.is_dir()}
    mp_cf = {k.casefold(): k for k in mp}

    skin_to_model = {}
    for k, v in json.load(open(SKIN, encoding="utf-8")).items():
        if isinstance(v, dict):
            p = str(v.get("painting") or "").strip()
            if p:
                skin_to_model[str(k)] = p

    src_cnt = defaultdict(int)
    src_rows_by_model = defaultdict(list)
    for r in src.values():
        if not isinstance(r, dict):
            continue
        m = skin_to_model.get(str(r.get("ship_skin_id")))
        if m:
            src_cnt[m] += 1
            src_rows_by_model[m].append(r)

    print("=== 逐模型：大小写配对后能否恢复 ===")
    print("%-22s %-8s %-10s %-10s %-10s %s" %
          ("真源 painting", "真源行", "页面(原)", "页面(cf)", "磁盘目录", "结论"))
    for m in SUSPECT:
        s = src_cnt.get(m, 0)
        p_exact = len(mp.get(m, []))
        key_cf = mp_cf.get(m.casefold())
        p_cf = len(mp.get(key_cf, [])) if key_cf else 0
        dsk = disk.get(m.casefold(), "(无)")
        if p_exact == p_cf:
            concl = "大小写不影响"
        elif p_cf > p_exact:
            concl = "★ 大小写导致漏读"
        else:
            concl = "?"
        print("%-22s %-8d %-10d %-10d %-10s %s"
              % (m, s, p_exact, p_cf, dsk, concl))

    print()
    print("=== 全库重算（casefold 配对）===")
    tot_s = tot_p = 0
    still_bad = []
    for m, s in src_cnt.items():
        key = mp_cf.get(m.casefold())
        p = len(mp.get(key, [])) if key else 0
        tot_s += s
        tot_p += min(p, s)
        if s >= 5 and p == 0:
            still_bad.append((m, s, p, disk.get(m.casefold(), "(无)")))

    print("真源总行(sum) : %d" % tot_s)
    print()
    print("=== casefold 后仍然 0 覆盖的（真丢失）===")
    if not still_bad:
        print("  (无)")
    for m, s, p, dsk in still_bad:
        print("  %-24s 真源 %3d 行  磁盘=%s" % (m, s, dsk))

    # 逐模型细看 SUSPECT 的丢失行
    print()
    print("=== SUSPECT 明细：真源有、页面无 的行 ===")
    for m in SUSPECT:
        key = mp_cf.get(m.casefold())
        prows = mp.get(key, []) if key else []
        pids = {r.get("id") for r in prows}
        srows = src_rows_by_model.get(m, [])
        missing = [r for r in srows if r.get("id") not in pids]
        if not missing:
            continue
        print("  --- %s : 丢 %d / %d 行 ---" % (m, len(missing), len(srows)))
        for r in missing[:8]:
            print("     id=%-10s draw=%-14s param=%-20s off=(%s,%s)"
                  % (r.get("id"), r.get("draw_able_name"), r.get("parameter"),
                     r.get("offset_x"), r.get("offset_y")))


if __name__ == "__main__":
    main()
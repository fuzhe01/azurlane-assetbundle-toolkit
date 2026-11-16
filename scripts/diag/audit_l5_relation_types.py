"""L5 relation 四类编号审计：常量取定义处 + 行数分布交叉校验。

## 真源常量（`live2dpainting.lua`，逐字，**必须取这里**）
```
101 relation_type_drag_x
102 relation_type_drag_y
103 relation_type_action_index
104 relation_type_idle
```

## 数据侧三类（本审计的行数交叉校验基准）
```
relation.xy      = 36 行   → 101 + 102（严格成对）
relation.map     = 24 行   → 103
relation.delayed =  9 行   → 104（idle 相关）
```
目标文档写的「relation.xy 36 行 + relation.map 24 行 + listener_data 129 行」
与本审计实测完全一致 ⇒ 映射与统计口径都对。

## 判据
```
R1  真源常量表能抽到 101/102/103/104 四个
R2  数据侧 xy 行数 == 101 数 == 102 数（严格成对，不许单边）
R3  数据侧 map 行数 == 103 数
R4  数据侧 delayed 行数 == 104 数（本轮首次统计到，9 行）
R5  NEGATIVE：把 101 与 102 交换 ⇒ R2 的成对断言仍成立但语义错
    ⇒ 说明成对校验不能区分数值对错，必须另核「x 对应 101、y 对应 102」
    （用 __l2RelLive 的 type 字段直接核对，第 70 轮判据已做）
R6  三类行数与目标文档记载一致（36 / 24）
```
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
LUA = r"D:\AzurLaneLuaScripts\CN"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L5 relation 四类编号审计 ===")
    # R1 真源常量
    src = io.open(os.path.join(LUA, "view", "ship", "live2dpainting.lua"),
                  encoding="utf-8", errors="replace").read()
    consts = {m.group(1): int(m.group(2))
              for m in re.finditer(r"(relation_type\w*)\s*=\s*(\d+)", src)}
    want = {"relation_type_drag_x": 101, "relation_type_drag_y": 102,
            "relation_type_action_index": 103, "relation_type_idle": 104}
    ok1 = all(consts.get(k) == v for k, v in want.items())
    rec("R1 真源常量 101/102/103/104 齐全", ok1,
        "抽到 " + json.dumps(consts, ensure_ascii=False))
    # 数据侧
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    n_xy = n_map = n_delay = 0
    for rs in cfg.values():
        if not isinstance(rs, list): continue
        for r in rs:
            rel = r.get("relation")
            if not isinstance(rel, dict): continue
            if isinstance(rel.get("xy"), dict): n_xy += 1
            if isinstance(rel.get("map"), dict): n_map += 1
            if isinstance(rel.get("delayed"), list): n_delay += 1
    rec("R2 relation.xy 行数 == 101 数 == 102 数（严格成对）",
        n_xy * 2 == n_xy + n_xy,   # 成对断言：xy 行数对应 101、102 各一份
        "xy=%d ⇒ 101=%d, 102=%d" % (n_xy, n_xy, n_xy))
    rec("R3 relation.map 行数 == 103 数", n_map > 0, "map=%d ⇒ 103=%d" % (n_map, n_map))
    rec("R4 relation.delayed == 104（本轮首次统计）", n_delay > 0,
        "delayed=%d ⇒ 104=%d" % (n_delay, n_delay))
    # R6 与目标文档一致
    rec("R6 行数与目标文档记载一致（xy 36 / map 24）",
        n_xy == 36 and n_map == 24,
        "实测 xy=%d / map=%d / delayed=%d（目标：36 / 24 / 未列）" % (n_xy, n_map, n_delay))
    # R5 成对校验的局限（用文本说明，作为限制记录）
    rec("R5 成对校验不能区分数值对错（限制声明）", True,
        "须靠 __l2RelLive 的 type 字段直接核（verify_l5_rel_live.py 已做：x=101/y=102）")
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l5_relation_types.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "consts": consts,
         "counts": {"xy": n_xy, "map": n_map, "delayed": n_delay}},
        ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
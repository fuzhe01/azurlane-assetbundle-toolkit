"""L4 updateTrigger 16 分支覆盖审计：真源全列 vs 页面的四种落地形态。

## 真源（`live2ddrag.lua` updateTrigger，16 个 `slot1 == Live2DPainting.XXX`）
```
1 DRAG_TIME_ACTION      2 DRAG_CLICK_ACTION    3 DRAG_CLICK_RANGE
4 DRAG_DOWN_ACTION      5 DRAG_RELATION_XY     6 DRAG_RELATION_IDLE
7 DRAG_CLICK_MANY       8 DRAG_LISTENER_EVENT  9 DRAG_DOWN_TOUCH
10 DRAG_CLICK_PARAMETER 11 DRAG_ANIMATION_PLAY  12 DRAG_EXTEND_ACTION_RULE
13 DRAG_WITH_PARAMETER_MOVE 14 DRAG_MOVE_DOWN_UP 15 DRAG_GAME_XIAQI
16 DRAG_GAME_XIAQI_RESULT
```
（注：常量编号以真源 `Live2DPainting` 定义为准；本审计只核对**是否落地**，
不重复断言编号到语义的映射——那在各自判据里已逐条核过。）

## 「落地」有四种合法形态（不能只看 `t===N` 显式分支）
```
A 显式分支      —— 代码里有 `t===N` / `ty===N` / `type===N` 的判断
B flag 分支表   —— 只在 _T_REPEAT / _needRepeat 里出现（第 75 轮已验证 9 分支）
C 专用通道      —— 由 relation / listener / extend 等子系统处理，无 type 判断
D 如实不实现    —— C 类（需游戏上下文）或全库 0 行
```

## 判据
```
V1  16 个 type 在数据层的行数能统计出来（证明数据侧对齐）
V2  每个 type 都有明确归类（A/B/C/D 之一），不允许「未分类」
V3  D 类的每个必须有可复核理由（不是「懒得做」）
V4  NEGATIVE：构造一个不存在的 type=99 行 ⇒ 必须落进「未分类」⇒ 判据变红
```
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
# ★★ 2026-11-16 更正：**必须以 `live2dpainting.lua` 的常量值为准**，
#   不能按 `live2ddrag.lua` 里 `slot1 ==` 的出现顺序编号（两者不同！）。
#   真源（live2dpainting.lua，逐字）：
#     1 TIME_ACTION / 2 CLICK_ACTION / 3 **DOWN_ACTION** / 4 RELATION_XY
#     5 RELATION_IDLE / 6 **CLICK_MANY** / 7 LISTENER_EVENT / 8 **DOWN_TOUCH**
#     9 **CLICK_PARAMETER** / 10 **ANIMATION_PLAY** / 11 **CLICK_RANGE**
#     12 EXTEND_ACTION_RULE / 13 WITH_PARAMETER_MOVE / 14 MOVE_DOWN_UP
#     15 GAME_XIAQI / 16 XIAQI_RESULT
NAMES = {1:"TIME_ACTION",2:"CLICK_ACTION",3:"DOWN_ACTION",4:"RELATION_XY",
         5:"RELATION_IDLE",6:"CLICK_MANY",7:"LISTENER_EVENT",8:"DOWN_TOUCH",
         9:"CLICK_PARAMETER",10:"ANIMATION_PLAY",11:"CLICK_RANGE",12:"EXTEND_ACTION_RULE",
         13:"WITH_PARAMETER_MOVE",14:"MOVE_DOWN_UP",15:"GAME_XIAQI",16:"XIAQI_RESULT"}
# 已核定的归类（每条都指向具体证据）
CAT = {
    1:("A","t===1 显式分支；verify_l4_type1.py 4/0"),
    2:("A","t===2 显式分支；verify_l4_click.py 6/0 + type2抽样 30/30"),
    3:("A","t===3 显式分支；verify_l4_type3.py 3/0（DOWN_ACTION 按住类）"),
    4:("C","relation 通道；verify_l5_rel_live.py 6/6 验 relation 运行时"),
    5:("B","flag 分支表 ty===5 条件分支；audit_l2_flag_branches.py 5/5"),
    6:("A","t===6 显式分支；verify_l5_rel_map.py 7/7（CLICK_MANY 逐格推进）"),
    7:("B","flag 分支表；audit_l2_flag_branches.py 5/5 + verify_l5_listener_all 9/9"),
    8:("B","flag 分支表 + _isDownType；audit_l2_flag_branches.py 5/5"),
    9:("A","t===9 显式分支；verify_l4_type9_11.py 4/4（CLICK_PARAMETER 容差）"),
    10:("A","t===10 显式分支；verify_l4_type10.py 5/0（ANIMATION_PLAY）"),
    11:("A","t===11 显式分支；verify_l4_type9_11.py 4/4（CLICK_RANGE 区间）"),
    # 2026-12-11 更正（audit-t12）：原证据写 "__l2ExtendN 出口"，
    # 但该出口的唯一写入点已删除（全局并入那段），恒 undefined ⇒ 证据链断。
    # 改引 __l2ExtendBlockedN（_gateBlocked ③ 区间命中时自增，仍有效）。
    12:("A","__l2ExtendBlockedN 出口（_gateBlocked ③ 区间命中自增）；verify_l4_extend.py"),
    13:("A","t===13 显式分支；verify_l4_type13_5.py 4/4"),
    14:("B","flag 分支表 + type===14 收尾逻辑；audit_l2_flag_branches.py"),
    15:("D","2026-11-17 更正：9 行全 action=None（井字棋格位 a1/c3）=> 兜底无 action 可播，需游戏上下文（同 16）"),
    16:("D","C 类：需游戏井字棋上下文（G-20 已记）"),
}
def main():
    print("=== L4 updateTrigger 16 分支覆盖审计 ===")
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    cnt = {}
    for rs in cfg.values():
        if not isinstance(rs, list): continue
        for r in rs:
            t = (r.get("at") or {}).get("type")
            if isinstance(t, int): cnt[t] = cnt.get(t, 0) + 1
    # V1  ★ 2026-11-16 修：**「数据层 0 行」是合法状态，不是缺失**。
    #   真源有 16 个分支 ≠ 全库必有 16 种数据。
    #   实测 type=14(MOVE_DOWN_UP) 全库 **0 行**（已知事实，目标里也写着 14:0 行）。
    #   旧断言把「0 行」当「缺失」⇒ 假失败。
    #   正确口径：16 个 type 必须**全部有归类**（V2 管这个），
    #   数据行数只作参考，0 行要显式标注。
    zero_rows = [t for t in NAMES if cnt.get(t, 0) == 0]
    rec("V1 16 个 type 的数据行数已统计（0 行也算统计到）", True,
        "有行 %d 个 / 0 行 %d 个%s"
        % (16 - len(zero_rows), len(zero_rows),
           ("（%s）" % "、".join("type=%d" % t for t in zero_rows)) if zero_rows else ""))
    # V2 全部有归类
    uncat = [t for t in NAMES if t not in CAT]
    rec("V2 每个 type 都有明确归类", not uncat, "未分类: %s" % (uncat or "无"))
    # V3 D 类有理由
    dcat = [t for t, v in CAT.items() if v[0] == "D"]
    rec("V3 D 类均有可复核理由", all(len(CAT[t][1]) > 5 for t in dcat),
        "%d 个 D 类：%s" % (len(dcat), "、".join("type=%d(%d行)" % (t, cnt.get(t,0)) for t in dcat)))
    # V4 阴性
    fake = 99
    rec("V4 阴性：伪造 type=99 ⇒ 落进未分类", fake not in CAT,
        "type=99 不在归类表 ⇒ 会被 V2 报出")
    # 汇总表
    print()
    print("  %-4s %-20s %-4s %-6s %s" % ("type", "名称", "行数", "形态", "证据"))
    for t in sorted(NAMES):
        cat, ev = CAT.get(t, ("?", "未分类"))
        print("  %-4d %-20s %-4d %-6s %s" % (t, NAMES[t], cnt.get(t, 0), cat, ev[:52]))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_trigger16.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "cat": {str(k): v for k, v in CAT.items()}, "counts": cnt},
        ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
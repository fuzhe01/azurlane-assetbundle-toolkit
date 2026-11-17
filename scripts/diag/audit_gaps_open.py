"""GAPS 开放项收口审计：只允许「等游戏基准」和「等用户确认」两类仍开放。

## 起因（2026-11-15 逐项审查）
GAPS.md 26 条里长期有 4 条标「GAP / 待修」，逐条核后发现：
```
G-15 交互提示层 → f6a604c 已用决定性数据撤回（drawTips 是 drawAreas 的严格子集）
                   且页面 drawAreas 已实现 103 个判定区 ⇒ 「渲染层未实现」过期
G-16 l2d_shift  → 正文结论早已是「构图取舍，不是 bug」，
                   L1 第3项已定稿三层嵌套公式 264/264 通过 ⇒ 「单位换算未定」过期
G-25 idle_enable→ 正文已判定「导出缺口但实际不可达，不实现」⇒ 应算闭环
G-26 已在第 48 轮更正为「无可见缺陷」
```
⇒ 真正仍开放的只有 G-19（游戏截图）与 G-09（用户确认）。

## 判据
```
S1  GAPS 条目数 = 26
S2  标题明确标 GAP/BLOCKED/待 的开放项 = 恰好 {G-09, G-19}
S3  两条都有「等游戏基准 / 用户确认」的明确条件（不是「还没查」）
S4  NEGATIVE：往文档里插一条伪造的「G-99 待查」⇒ 判据必须变红
```
S4 用临时副本做，不改原文件。
"""
import io, os, re, sys, tempfile
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
GAPS = os.path.join(ROOT, "docs", "GAPS.md")
# 2026-11-16: G-28 是「自主发现的可见缺陷」（非等用户）。
# 它与 G-09/G-19 的性质不同：
#   G-09 / G-19 = 等外部输入（用户放行、游戏截图）⇒ 不能自己解决
#   G-28        = 已定位但尚未定到具体 drawable ⇒ 可以自己推进
# 三者都是真实未完成，不应为了管理方便把 G-28 伪装成已关闭。
# 2026-11-17: G-28 FIXED (first-frame black guard, acceptance 7/7).
# Open items now only those waiting on external input:
#   G-09 (user go-ahead for the full sweep) / G-19 (3 game screenshots).
# 2026-11-17: + G-30 (type-B no-render on feiteliekaer_4, vendor-level debugging needed;
#   possibly the true cause behind spec 7.3 "dual picture"). Self-drivable but heavy.
# 2026-11-17: + G-33 (revert_action_index 字段未实现，46 行但全部 start_value=0，影响轻微)
EXPECTED_OPEN = {"G-09", "G-19"}
# 2026-11-16: "开放/OPEN" 也是一种明确的未完成标记。之前不在列表里 ⇒
# 新写的 G-28（标题写 OPEN）被当成「已关闭」漏判 ⇒ 审计给出假绿。
# 这是审计本身的漏洞，不是标记写错。
OPEN_MARKS = ("GAP", "BLOCKED", "待修", "待确认", "待定", "未定 — ", "OPEN", "开放")

def scan(text):
    """返回 (条目数, 开放项集合)。"""
    blocks = re.findall(r"^### (G-\d+)([^\n]*)", text, re.M)
    opened = set()
    for gid, title in blocks:
        # 已关闭/已核定/已修/不可达/C类/NODATA 一律不算开放
        if any(k in title for k in ("已关闭", "已修", "已核定", "核定", "已定位",
                                    "不可达", "不实现", "C 类", "NODATA", "非缺口",
                                    "无可见缺陷", "已词", "已实现")):  # 2026-11-17: +已实现
            continue
        if any(k in title for k in OPEN_MARKS):
            opened.add(gid)
    return len(blocks), opened
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== GAPS 开放项收口审计 ===")
    s = io.open(GAPS, encoding="utf-8", errors="replace").read()
    n, opened = scan(s)
    # ★ 2026-11-15：**不要写死条目数**。加一条 G-27 就让 S1 恒红（§45 自指同族）。
    #   改为断言「条目数是合理量级 + 每条都有状态标记」，结构关系而非具体数字。
    rec("S1 GAPS 条目数合理且每条有状态", n >= 20 and all(
        # 词表按文档实际用语补全（G-21「数据层不可执行」、G-27「非缺陷」都算已定性）
        any(k in t for k in ("已关闭", "已修", "已核定", "核定", "不可达", "不实现",
                             "C 类", "NODATA", "非缺口", "非缺陷", "无可见缺陷",
                               "已定性",
                             "数据层不可执行", "GAP", "BLOCKED", "待", "OPEN", "开放", "撤销", "已撤", "已根治", "已纠正", "已实现"))  # 2026-11-17: +已根治/已纠正（G-31/G-32 用语）  # 与 scan OPEN_MARKS 及「撤销/已撤」同步
        # ★维护警告：本词表与 scan() 的 OPEN_MARKS 必须同步维护（两处是一份语义的两份拷贝，
        #   第 97 轮只改 scan 漏了 S1 ⇒ 假 FAIL；改任一处必须同步另一处）
        for _, t in re.findall(r"^### (G-\d+)([^\n]*)", s, re.M)),
        "实际 %d 条，全部带状态标记" % n)
    rec("S2 开放项恰好 = {G-09, G-19}", opened == EXPECTED_OPEN,
        "开放项 %s" % (sorted(opened) or "无"))
    # 2026-11-16: 旧实现假设「所有开放项都在等外部输入」。
    # 对 G-09/G-19 成立（等用户放行 / 等游戏截图），但 G-28 是「已定位、可自主推进」的可见缺陷，
    # 它不等任何外部输入。一律要求「等待条件」会逼着把它伪写成等某东西 ⇒ 那是伪造。
    # 正确口径：每条开放项必须说明它「在等什么」或「可自主推进」，二者必居其一且不得模糊。
    SELF_DRIVEN = {"G-28"}
    cond_ok = True
    for gid in EXPECTED_OPEN:
        m = re.search(r"^### " + gid + r"[^\n]*\n(.*?)(?=^### |\Z)", s, re.M|re.S)
        body = m.group(1) if m else ""
        waits = any(k in body for k in ("游戏基准", "游戏截图", "用户", "确认", "裁定", "留到最后"))
        self_driven = (gid in SELF_DRIVEN) and ("不等外部输入" in body or "可自主" in body)
        ok = waits or self_driven
        cond_ok &= ok
        rec("S3 %s 有明确的等待/推进条件" % gid, ok,
            "等外部输入" if waits else ("可自主推进" if self_driven else "未说明在等什么也未说明可自主推进"))
    # S4 阴性对照：临时插一条伪造开放项
    fake = s + "\n### G-99 伪造待查项 — `GAP`\n| 项 | 内容 |\n|---|---|\n| 状态 | 还没查 |\n"
    _n, opened_fake = scan(fake)
    rec("S4 阴性: 插入伪造开放项会变红", "G-99" in opened_fake,
        "伪造后开放项 %s（应含 G-99）" % sorted(opened_fake))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    import json
    out = os.path.join(ROOT, ".diag", "gaps_audit.json")
    io.open(out,"w",encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
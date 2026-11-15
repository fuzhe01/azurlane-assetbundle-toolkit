"""L6 解阻就绪度审计：确认「收到 3 张截图后能立即出结论」。

## 不做什么
不猜 L6、不改 L6 代码、不把 blocked 伪装成已解决。
只验「等待条件」是否写全、口径是否唯一、判定分支是否完整。

## 判据
```
B1  G-19 仍标 BLOCKED（未被偷偷解封）
B2  解阻条件明确列出 3 张截图，且每张有具体触发条件
B3  我方三档基准数字齐全且口径统一为「遮罩裁切边界」
B4  判定分支完整：一致 / 不一致 / 图片不足 三种都有处置
B5  明确写「不猜、不改代码」
```
"""
import io, os, re, sys, json
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L6 解阻就绪度审计（不猜、不改 L6）===")
    s = io.open(os.path.join(ROOT, "docs", "GAPS.md"), encoding="utf-8", errors="replace").read()
    m = re.search(r"^### G-19[^\n]*\n(.*?)(?=^### |\Z)", s, re.M|re.S)
    title = re.search(r"^### G-19([^\n]*)", s, re.M)
    body = m.group(1) if m else ""
    rec("B1 G-19 仍标 BLOCKED", bool(title) and "BLOCKED" in title.group(1),
        (title.group(1).strip()[:64] if title else "缺条目"))
    # B2 三张图的条件
    need = ["①", "②", "③", "idle17", "最左", "最右"]
    rec("B2 3 张截图的触发条件齐全", all(k in body for k in need),
        "命中 %d/%d" % (sum(1 for k in need if k in body), len(need)))
    # B3 三档数字 + 口径统一
    nums = ["221..519", "41..338", "-557..-259"]
    rec("B3 三档基准数字齐全", all(k in body for k in nums),
        "三档: %s" % ", ".join(nums))
    rec("B3b 口径统一为遮罩裁切边界",
        "遮罩裁切边界" in body and "顶点" in body,
        "已写明「顶点 vs 裁切边界」的差异，比对用后者")
    # B4 三种判定分支
    branches = ["非缺陷", "定位到", "基准不足"]
    rec("B4 三种判定分支完整", all(k in body for k in branches),
        "一致/不一致/图片不足 均有处置")
    # B5
    rec("B5 明确不猜、不改代码",
        "不猜" in body and "不改" in body,
        "保持 blocked 纪律")
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l6_readiness.json")
    io.open(out,"w",encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
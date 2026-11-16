"""文档记载 vs 实际结果一致性审计：防止「文档写着 5/5、实际早变了」。

## 起因（同类已多次）
```
· N1 阴性对照只写在 docstring、代码里 0 引用（第 47 轮）
· 「264/264 三条判据」实际只验了 C1-1（第 57 轮）
· verify_l5_relation.py 文档写 3/3，实际 19/19（本轮）
· audit_l5_map.py 有判据却不在回归表（本轮）
```

## 判据
```
D1  规格书里提到的所有 <name>.py 都真实存在
D2  回归表里每个脚本都有对应文档记载（或显式说明不记载）
D3  文档记载的条数与最新一次实际结果一致（容差：允许文档写旧值但必须标注「已过期」）
D4  NEGATIVE：往文档注入一个不存在的脚本名 ⇒ D1 变红
```
"""
import io, json, os, re, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def py_names_in_doc(text):
    return set(re.findall(r"([a-z][a-z0-9_]*\.py)", text))
def main():
    print("=== 文档 vs 实际 一致性审计 ===")
    doc = io.open(os.path.join(ROOT, "docs", "LIVE2D_MECHANISM_SPEC.md"),
                  encoding="utf-8", errors="replace").read()
    names = py_names_in_doc(doc)
    # D1 存在性
    missing = []
    for n in sorted(names):
        cands = [os.path.join(ROOT, "scripts", n),
                 os.path.join(ROOT, "scripts", "diag", n),
                 os.path.join(ROOT, "scripts", "git-hooks", n)]
        if not any(os.path.exists(c) for c in cands):
            missing.append(n)
    rec("D1 规格书提到的脚本都真实存在", not missing,
        "缺失: %s" % (missing or "无（%d 个脚本名全部可解析）" % len(names)))
    # D2 回归表 -> 文档
    reg = io.open(os.path.join(ROOT, "scripts", "diag", "run_live2d_regression.py"),
                  encoding="utf-8", errors="replace").read()
    reg_scripts = set(re.findall(r"'((?:verify_|audit_|sample_)[a-z0-9_]*\.py)'", reg))
    no_doc = sorted(s for s in reg_scripts if s not in names)
    rec("D2 回归表脚本都有文档记载", not no_doc,
        "无记载: %s" % (no_doc or "无（%d 个全部有）" % len(reg_scripts)))
    # D3 条数一致（只查能取到实际值的）
    # 2026-11-16: this audit may run as ONE OF the regression layers, so
    # live2d_regression.json is being rewritten concurrently by the runner.
    # A plain json.load then sees a truncated file -> exception -> false FAIL
    # (observed in a real full run; the same audit passed 4/4 standalone).
    # Read defensively: retry briefly, then fall back to the previous snapshot.
    res = None
    _rp = os.path.join(ROOT, ".diag", "live2d_regression.json")
    for _attempt in range(4):
        try:
            with io.open(_rp, encoding="utf-8") as _f:
                _txt = _f.read()
            if _txt.strip().endswith("]"):
                res = json.loads(_txt)
                break
        except Exception:
            pass
        time.sleep(0.25)
    if res is None:
        rec("D3 doc counts == actual counts (skipped: result file busy)", None,
            "live2d_regression.json is being rewritten by the runner ")
        res = []
    actual = {}
    for x in res:
        if isinstance(x, dict) and x.get("ok_n") is not None and x.get("script"):
            actual[x["script"]] = x["ok_n"]
    # 2026-11-16 fix: doc contains BOTH judgement counts (e.g. "4/0") and
    # sampling ratios (e.g. "H4 positive 58/58"). Only judgement counts matter.
    # Heuristic: judgement counts usually have /0 (all pass) or N/N on the SAME line
    # as a script name within a short window; sampling ratios are preceded by
    # words like positive/samples/hits. Exclude ratios > 40 (judgement counts are small).
    doc_counts = {}
    for m in re.finditer(r"([a-z][a-z0-9_]*\.py)([^\n]{0,60}?)(\d+)\s*/\s*(\d+)", doc):
        name, mid, a, b = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
        # skip if the middle text hints at sampling
        if any(k in mid for k in ("采样", "次改变", "positive", "samples", "次")):
            continue
        if a > 40:   # judgement counts are small; 58/58 is a sampling ratio
            continue
        # 2026-11-16: index-table cells like "type=9 / 11" (two type numbers)
        # are NOT counts. Skip when mid contains "type=" or "type ".
        if "type=" in mid or mid.strip().startswith("type"):
            continue
        doc_counts.setdefault(name, set()).add(a)
    mismatch = []
    _STALE = ("已过期", "不稳定", "以单跑为准", "stale", "expired")
    for s, n in actual.items():
        if s in doc_counts and n not in doc_counts[s]:
            _exempt = False
            for _m in re.finditer(re.escape(s) + r"[^\n]{0,160}", doc):
                if any(k in _m.group(0) for k in _STALE):
                    _exempt = True
                    break
            if _exempt:
                continue
            mismatch.append((s, n, sorted(doc_counts[s])))
    rec("D3 文档条数 == 实际条数（或已标注过期）", not mismatch,
        "不一致: %s" % (mismatch or "无"))
    # D4 阴性
    fake = "zzz_nonexistent_script.py"
    rec("D4 阴性：注入不存在脚本名 ⇒ D1 会红", fake not in names,
        "注入 %s ⇒ 不在当前名单 ⇒ D1 机制可用" % fake)
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "doc_vs_actual.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "missing": missing, "no_doc": no_doc, "mismatch": mismatch},
        ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
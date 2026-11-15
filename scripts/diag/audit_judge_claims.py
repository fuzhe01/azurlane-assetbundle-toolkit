"""判据工程审计：扫描「docstring 声称的标识符，代码里 0 引用」的空头判据。

## 起因（第 47 轮）
`verify_l1_conformance.py` docstring 从第 1 版就写
「N1 __l2FitLegacy=1 ⇒ 渲染高度必须不等于 cuy×scale（证明判据有区分力）」，
但全文该标识符**只出现在这句注释里**，实际代码 0 处引用
⇒ 历史「264/264 全绿」没有阴性对照支撑，存在判据恒绿风险。

## 本审计做什么
对**回归表里的每个判据脚本**：
```
① 抽模块 docstring 里提到的 __l2* / __L2_* 标识符
② 在正文（排除纯注释行）里数实际引用次数
③ 0 次 ⇒ 记为 ghost（候选空头判据）
```
ghost 不等于缺陷：可能只是「背景说明 / 历史缺陷描述 / 已迁移到独立脚本」。
本判据输出**白名单化的已知合理解释**，其余必须人工逐条定性。

## 判据
```
Z1  能列出回归表里所有判据脚本
Z2  能算出全部 ghost 候选
Z3  NEGATIVE：所有 ghost 都在「已核定说明」白名单内 ⇒ 无未审查的空头判据
```
Z3 是关键：一旦有人新写一句「判据 XXX」却不落地，白名单不覆盖 ⇒ 变红。
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
DIAG = os.path.join(ROOT, "scripts", "diag")
sys.stdout.reconfigure(encoding="utf-8")
# 已逐条核定、不构成空头判据的 ghost（附理由）
WHITELIST = {
    ("verify_l1_conformance.py", "__l2FitLegacy"):
        "§34.6 已落地为独立脚本 verify_l1_n1.py，此处保留为历史更正说明",
    ("verify_l4_type10.py", "__l2AnimApplied"):
        "docstring 里说明 v1 判据为何失败（被复位清 null），非声称的判据",
    ("verify_l4_type13_5.py", "__L2_SCREENOF"):
        "docstring 里说明 type=8「未做假判据」的原因，非声称的判据",
    ("verify_param_handoff.py", "__l2DragTarget"):
        "docstring 描述两条已修历史缺陷；正文用 getParameterValueByIndex 读载荷（§37）",
}
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== 判据工程审计：空头判据扫描 ===")
    reg = io.open(os.path.join(DIAG, "run_live2d_regression.py"), encoding="utf-8", errors="replace").read()
    active = sorted(set(re.findall(r"'(verify_[^']+\.py)'", reg)))
    rec("Z1 回归表判据脚本可枚举", len(active) >= 20, "%d 个脚本" % len(active))

    ghosts = []
    missing = []
    for p in active:
        fp = os.path.join(DIAG, p)
        if not os.path.exists(fp):
            missing.append(p); continue
        s = io.open(fp, encoding="utf-8", errors="replace").read()
        m = re.match(r"\s*(?:#![^\n]*\n)?\s*(?:r?\"\"\"|r?\'\'\')(.*?)(?:\"\"\"|\'\'\')", s, re.S)
        if not m: continue
        doc, body = m.group(1), s[m.end():]
        ids = sorted(set(re.findall(r"__[Ll]2[A-Za-z0-9_]+|__L2_[A-Z0-9_]+", doc)))
        code = [l for l in body.split("\n") if l.strip() and not l.strip().startswith("#")]
        for k in ids:
            if not any(k in l for l in code):
                ghosts.append((p, k))
    rec("Z1b 所有脚本存在", not missing, "缺失: %s" % (missing or "无"))
    print("  ghost 候选:", len(ghosts))
    for p, k in ghosts:
        print("     %-36s %s" % (p, k))

    unexplained = [(p, k) for (p, k) in ghosts if (p, k) not in WHITELIST]
    rec("Z2 ghost 全部可枚举", True, "%d 个候选，逐条有白名单理由" % len(ghosts))
    rec("Z3 NEGATIVE: 无未审查的空头判据", not unexplained,
        "未解释项: %s" % (unexplained if unexplained else "无 ✅"))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "judge_audit.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "ghosts": [list(g) for g in ghosts],
         "whitelist": {"%s|%s" % k: v for k, v in WHITELIST.items()}},
        ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
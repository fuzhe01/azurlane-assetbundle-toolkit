"""\u9759\u6001\u5ba1\u8ba1\uff1a\u5224\u636e\u811a\u672c\u91cc\u300c\u7a7a\u6837\u672c/\u4e0d\u9002\u7528\u300d\u662f\u5426\u88ab\u5f53\u4f5c FAIL\u3002

## \u4e3a\u4ec0\u4e48\u9700\u8981\uff08\u8fd1\u4e09\u8f6e\u540c\u7c7b\u7f3a\u9677\uff09
```
\u7b2c 107 \u8f6e\uff1averify_l5_rel_live.py  \u7a7a\u6837\u672c \u21d2 L1~L5 \u5168 FAIL
\u7b2c 109 \u8f6e\uff1averify_l2_step_order.py O1 \u7a7a\u6837\u672c \u21d2 FAIL\uff1bO2 \u4e0d\u53ef\u8bc1\u4f2a
\u21d2 \u540c\u7c7b\u7f3a\u9677\u53ef\u80fd\u904d\u5e03\u5168\u90e8 62 \u5c42\uff0c\u9700\u8981\u4e00\u6b21\u9759\u6001\u626b\u63cf
```

## \u626b\u63cf\u89c4\u5219\uff08\u5b57\u8282\u7ea7\u6a21\u5f0f\uff0c\u4e0d\u8fd0\u884c\uff09
```
R1  \u51fd\u6570\u5185\u51fa\u73b0\u300c\u4e0d\u9002\u7528 / \u65e0\u6837\u672c / \u65e0\u6570\u636e / not-ready\u300d\u5b57\u6837
    \u4e14\u540c\u4e00\u51fd\u6570\u5185\u6709 `return 1`
    \u21d2 \u53ef\u7591\uff1a\u53ef\u80fd\u628a\u4e0d\u9002\u7528\u5f53 FAIL
R2  \u51fa\u73b0 `rec(..., False, ...)` \u4e14\u524d\u9762\u6709\u7a7a\u96c6\u5224\u65ad\uff08`not X` / `len(X) == 0`\uff09
    \u21d2 \u53ef\u7591\uff1a\u7a7a\u6837\u672c\u76f4\u63a5\u5224\u9519
R3  \u51fa\u73b0\u300c\u7acb\u523b\u8bfb / \u7acb\u5373\u8bfb / immediately\u300d+ \u65ad\u8a00\u76f8\u7b49
    \u21d2 \u53ef\u7591\uff1a\u53ef\u80fd\u4e0d\u53ef\u8bc1\u4f2a\uff08\u5e27\u672b\u590d\u539f\u7c7b\uff09
```

## \u8f93\u51fa
```
\u6bcf\u4e2a\u53ef\u7591\u70b9\uff1a\u6587\u4ef6 / \u884c\u53f7 / \u547d\u4e2d\u89c4\u5219 / \u4e0a\u4e0b\u6587\u7247\u6bb5
\u6309\u6587\u4ef6\u6c47\u603b\uff0c\u5199\u5165 .diag/audit_na_semantics.json
```
"""
import io, os, re, sys, json
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"D:\azurlane-assetbundle-toolkit"
DIAG = os.path.join(ROOT, "scripts", "diag")
NA_WORDS = ("\u4e0d\u9002\u7528", "\u65e0\u6837\u672c", "\u65e0\u6570\u636e", "not-ready", "\u65e0 relation", "\u4e0d\u5b58\u5728")
IMM_WORDS = ("\u7acb\u523b\u8bfb", "\u7acb\u5373\u8bfb", "immediately", "\u7acb\u5373")
def main():
    files = sorted(f for f in os.listdir(DIAG) if f.startswith(("verify_", "audit_", "sample_")) and f.endswith(".py"))
    print("=== \u5224\u636e\u7a7a\u6837\u672c/\u4e0d\u53ef\u8bc1\u4f2a \u9759\u6001\u5ba1\u8ba1\uff08%d \u6587\u4ef6\uff09===" % len(files))
    findings = []
    for f in files:
        p = os.path.join(DIAG, f)
        try:
            L = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
        except Exception:
            continue
        r1, r2, r3 = [], [], []
        for i, l in enumerate(L, 1):
            t = l.strip()
            if t.startswith("#"):
                continue
            if any(w in t for w in NA_WORDS) and ("return 1" in t or "rec(" in t):
                r1.append((i, t[:100]))
            if re.search(r"rec\([^)]*,\s*False", t) and re.search(r"not\s+\w+|len\([^)]*\)\s*==\s*0", t):
                r2.append((i, t[:100]))
            if any(w in t for w in IMM_WORDS) and re.search(r"abs\(|==\s*9\.5|==\s*0\.77", t):
                r3.append((i, t[:100]))
        if r1 or r2 or r3:
            findings.append({"file": f, "R1": r1, "R2": r2, "R3": r3})
    print()
    for fd in findings:
        print("  %-34s R1=%d R2=%d R3=%d" % (fd["file"], len(fd["R1"]), len(fd["R2"]), len(fd["R3"])))
        for tag in ("R1", "R2", "R3"):
            for ln, txt in fd[tag][:2]:
                print("      %s L%-4d %s" % (tag, ln, txt))
    print()
    print("\u6c47\u603b\uff1a%d \u6587\u4ef6\u6709\u53ef\u7591\u70b9\uff08\u5171 %d\uff09"
          % (len(findings), sum(len(f[k]) for f in findings for k in ("R1", "R2", "R3"))))
    out = os.path.join(ROOT, ".diag", "audit_na_semantics.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(findings, ensure_ascii=False, indent=1))
    print("saved: %s" % out)
    return 0
if __name__ == "__main__":
    sys.exit(main())
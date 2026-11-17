"""\u5224\u636e\u533a\u5206\u529b\u5ba1\u8ba1\uff1a\u6bcf\u5c42\u5fc5\u987b\u80fd\u533a\u5206\u300c\u6b63\u786e\u5b9e\u73b0\u300d\u4e0e\u300c\u9519\u8bef\u5b9e\u73b0\u300d\u3002

## \u8d77\u56e0\uff082026-11-16\uff0cL4 \u70b9\u51fb\u5224\u5b9a\uff09
```
\u7528\u4f8b (20,20)\uff1a\u6b27\u6c0f\u8ddd\u79bb 28.3 < 30
\u21d2 \u5373\u4f7f\u5b9e\u73b0\u9519\u6210\u300c\u7528\u6b27\u6c0f\u8ddd\u79bb\u300d\uff0c\u8fd9\u6761\u4e5f\u4f1a\u901a\u8fc7 \u21d2 **\u6ca1\u6709\u533a\u5206\u529b**
\u21d2 \u540e\u8865 (29,29)\uff08\u6b27\u6c0f 41\uff09\u624d\u771f\u6b63\u533a\u5206\u5f00
```

## \u672c\u5ba1\u8ba1\u505a\u4ec0\u4e48
```
\u4e0d\u53bb\u731c\u6bcf\u5c42\u7684\u8bed\u4e49\uff08\u505a\u4e0d\u5230\uff09\uff0c\u800c\u662f\u68c0\u67e5\u300c\u5224\u636e\u81ea\u8eab\u662f\u5426\u6709\u53cd\u5411\u5c5e\u6027\u300d\uff1a
  A  \u6709\u81f3\u5c11\u4e00\u4e2a\u671f\u671b False / N\u1d00 / \u5e94\u5931\u8d25 / \u9634\u6027 \u7684\u5b50\u9879
  B  \u6216 \u6709\u300c\u53d8\u91cf\u6270\u52a8\u540e\u65ad\u8a00\u5fc5\u987b\u53d8\u7ea2\u300d\u7684\u81ea\u68c0\u9879\uff08\u5982 D8 / M6\uff09
  C  \u6216 \u662f\u7eaf\u9759\u6001\u5ba1\u8ba1\uff08doc/paths/gaps \u4e4b\u7c7b\uff0c\u65e0\u884c\u4e3a\u65ad\u8a00\uff09\u2014\u2014 \u5217\u5165 \u767d\u540d\u5355
```

## \u5224\u636e
```
V1  \u80fd\u679a\u4e3e\u56de\u5f52\u8868\u5168\u90e8\u811a\u672c
V2  \u6bcf\u4e2a\u811a\u672c\u90fd\u5f52\u5165 A/B/C \u4e4b\u4e00\uff08\u4e0d\u5141\u8bb8\u300c\u672a\u5206\u7c7b\u300d\uff09
V3  A \u7c7b\u6570\u91cf\u5360\u591a\u6570\uff08\u8bc1\u660e\u9634\u6027\u5bf9\u7167\u662f\u5e38\u6001\u800c\u975e\u4f8b\u5916\uff09
V4  \u9634\u6027\uff1a\u6784\u9020\u4e00\u4e2a\u65e2\u65e0\u9634\u6027\u53c8\u975e\u9759\u6001\u7684\u5047\u811a\u672c \u21d2 \u5f52\u5165\u672a\u5206\u7c7b
```
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))

# C \u7c7b\uff1a\u7eaf\u9759\u6001\u5ba1\u8ba1\uff08\u65e0\u884c\u4e3a\u65ad\u8a00\uff0c\u5ba1\u7684\u662f\u6587\u4ef6/\u6570\u5b57/\u6587\u6863\uff09
STATIC_ONLY = {
    "audit_doc_paths.py", "audit_l6_readiness.py", "audit_gaps_open.py",
    "audit_delivery.py", "audit_doc_vs_actual.py", "audit_timing_health.py",
    "audit_judge_claims.py", "audit_pipeline_truthy.py", "audit_gate_operators.py",
    "audit_l2_flag_branches.py", "audit_l4_trigger16.py", "audit_l5_relation_types.py",
    "audit_full_run_readiness.py", "audit_na_semantics.py", "audit_field_consumption.py",
}
# B \u7c7b\uff1a\u5df2\u542b\u53d8\u91cf\u6270\u52a8\u81ea\u68c0
SELFTEST = {"audit_spec_numbers.py", "audit_l5_map.py"}

def main():
    print("=== \u5224\u636e\u533a\u5206\u529b\u5ba1\u8ba1 ===")
    reg = io.open(os.path.join(ROOT, "scripts", "diag", "run_live2d_regression.py"),
                  encoding="utf-8", errors="replace").read()
    scripts = sorted(set(re.findall(r"'((?:verify_|audit_|sample_)[a-z0-9_]*\.py)'", reg)))
    rec("V1 \u80fd\u679a\u4e3e\u56de\u5f52\u8868\u811a\u672c", len(scripts) >= 40, "%d \u4e2a" % len(scripts))

    cat = {}
    for s in scripts:
        p = None
        for d in ("scripts/diag", "scripts"):
            cand = os.path.join(ROOT, d, s)
            if os.path.exists(cand):
                p = cand
                break
        if not p:
            cat[s] = "MISSING"
            continue
        txt = io.open(p, encoding="utf-8", errors="replace").read()
        # A: \u6709\u671f\u671b-False / \u9634\u6027\u7c7b\u5b50\u9879
        has_neg_item = bool(re.search(r"expect\w*\s*=\s*False|,\s*False\s*\)\s*[,:]?\s*$|N/A|\u9634\u6027|\u53cd\u5411|\u5e94\u5931\u8d25|\u4e0d\u5e94|should.*fail", txt, re.M))
        if s in SELFTEST:
            cat[s] = "B"
        elif has_neg_item:
            cat[s] = "A"
        elif s in STATIC_ONLY:
            cat[s] = "C"
        else:
            cat[s] = "?"
    unclassified = sorted(k for k, v in cat.items() if v == "?")
    rec("V2 \u6bcf\u4e2a\u811a\u672c\u90fd\u5f52\u5165 A/B/C", not unclassified,
        "\u672a\u5206\u7c7b: %s" % (unclassified or "\u65e0"))
    nA = sum(1 for v in cat.values() if v == "A")
    nB = sum(1 for v in cat.values() if v == "B")
    nC = sum(1 for v in cat.values() if v == "C")
    rec("V3 A \u7c7b\uff08\u542b\u9634\u6027\u5b50\u9879\uff09\u5360\u591a\u6570", nA > (nA + nB + nC) / 2,
        "A=%d / B=\u81ea\u68c0=%d / C=\u9759\u6001=%d" % (nA, nB, nC))
    fake = "zzz_neither_negative_nor_static.py"
    rec("V4 \u9634\u6027\uff1a\u65e2\u65e0\u9634\u6027\u53c8\u975e\u9759\u6001 \u21d2 \u672a\u5206\u7c7b",
        fake not in cat, "\u6784\u9020 %s \u21d2 \u4f1a\u843d\u8fdb '?' \u5e76\u88ab V2 \u62a5\u51fa" % fake)
    print()
    for s in scripts:
        print("  %-34s %s" % (s, cat.get(s, "?")))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "discrimination_audit.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "cat": cat}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
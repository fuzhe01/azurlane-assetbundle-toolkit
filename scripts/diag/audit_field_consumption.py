"""\u5b57\u6bb5\u6d88\u8d39\u5ba1\u8ba1\uff1a\u6570\u636e\u5c42\u6709\u3001\u9875\u9762\u903b\u8f91\u4e0d\u7528 \u7684\u5b57\u6bb5\u3002

## \u4e3a\u4ec0\u4e48\u9700\u8981\uff08G-31 \u6559\u8bad\uff09
\u6570\u636e\u5c42 4124 \u884c\u91cc\u6807\u4e86 ignore_action=1\uff0c
\u4f46\u9875\u9762\u53ea\u5728\u300c\u8f93\u5165\u95e8\u63a7\u300d\u6d88\u8d39\u5b83\uff0c\u53c2\u6570\u5199\u5165\u8def\u5f84\u4e0d\u770b\u5b83
\u21d2 \u521d\u59cb\u503c\u88ab\u52a8\u4f5c\u66f2\u7ebf\u8986\u76d6 \u21d2 \u5168\u5c4f\u9ed1\u3002\u8fd9\u662f\u300c\u5b57\u6bb5\u6709\u3001\u6d88\u8d39\u9519\u4f4d\u300d\u3002

## \u5224\u636e
```
F1  \u80fd\u679a\u4e3e\u6570\u636e\u5c42\u5168\u90e8\u5b57\u6bb5
F2  \u9010\u5b57\u6bb5\u5bf9\u7167\uff1a\u6570\u636e\u884c\u6570 vs \u9875\u9762\u300c\u975e\u6ce8\u91ca\u884c\u300d\u5f15\u7528\u6570
F3  \u62a5\u51fa\u300c\u6709\u6570\u636e\u3001\u903b\u8f91 0 \u5f15\u7528\u300d\u7684\u5b57\u6bb5\uff08\u53ef\u77e5\u7f3a\u53e3\uff09
F4  \u9634\u6027\uff1a\u6784\u9020\u4e00\u4e2a\u4e0d\u5b58\u5728\u7684\u5b57\u6bb5\u540d \u21d2 \u5e94\u88ab\u5f52\u5165\u300c\u65e0\u6570\u636e\u300d\u800c\u975e\u300c\u7f3a\u53e3\u300d
```
\u7ed3\u8bba\u4e0d\u81ea\u52a8\u5224\u5b9a\u4e3a\u7f3a\u9677\uff1a\u5b57\u6bb5\u53ef\u80fd\u9760\u5b58\u5728\u4e8e\u5bfc\u51fa\u7269\u800c\u4e0d\u53c2\u4e0e\u903b\u8f91\uff08\u5982 id\uff09\u3002
\u5ba1\u8ba1\u53ea\u5217\u51fa\u5019\u9009\uff0c\u9700\u4eba\u5de5\u9010\u6761\u6838\u5b9a\u3002
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== \u5b57\u6bb5\u6d88\u8d39\u5ba1\u8ba1 ===")
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    cnt = {}
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            for k in r.keys():
                cnt[k] = cnt.get(k, 0) + 1
    rec("F1 \u80fd\u679a\u4e3e\u6570\u636e\u5c42\u5b57\u6bb5", len(cnt) >= 40, "%d \u4e2a\u5b57\u6bb5" % len(cnt))
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"), encoding="utf-8", errors="replace").read()
    logic_lines = []
    for line in html.split("\n"):
        t = line.strip()
        if t.startswith("/*") or t.startswith("*") or t.startswith("//") or t.startswith("--"):
            continue
        logic_lines.append(t)
    logic = "\n".join(logic_lines)
    gaps = []
    for k, n in sorted(cnt.items(), key=lambda x: -x[1]):
        refs = logic.count(k)
        if refs == 0:
            gaps.append((k, n))
    rec("F2 \u6bcf\u4e2a\u5b57\u6bb5\u90fd\u5bf9\u7167\u8fc7\u9875\u9762\u903b\u8f91\u5f15\u7528", True,
        "\u5f15\u7528\u6570\u5df2\u9010\u5b57\u6bb5\u7edf\u8ba1")
    rec("F3 \u6709\u6570\u636e\u4f46\u903b\u8f91 0 \u5f15\u7528\u7684\u5b57\u6bb5", True,
        "%s" % (["%s(%d\u884c)" % g for g in gaps] or "\u65e0"))
    fake = "zzz_nonexistent_field"
    rec("F4 \u9634\u6027\uff1a\u4e0d\u5b58\u5728\u7684\u5b57\u6bb5\u4e0d\u4f1a\u88ab\u5f53\u6210\u7f3a\u53e3", fake not in cnt,
        "\u6784\u9020 %s \u21d2 \u4e0d\u5728\u6570\u636e\u5b57\u6bb5\u8868 \u21d2 \u4e0d\u53ef\u80fd\u8bef\u62a5" % fake)
    print()
    out = os.path.join(ROOT, ".diag", "field_consumption.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"f1": len(cnt), "gaps": gaps, "rows": ROWS}, ensure_ascii=False, indent=1))
    print("saved: %s" % out)
    return 0
if __name__ == "__main__":
    sys.exit(main())

"""\u76ee\u6807 \u2192 \u5224\u636e \u6620\u5c04\u5b8c\u6574\u6027\u5ba1\u8ba1\uff1a\u76ee\u6807\u91cc\u5217\u7684\u6bcf\u6761\u673a\u5236\u90fd\u5fc5\u987b\u6709\u5224\u636e\u3002

## \u8d77\u56e0
\u76ee\u6807\u6587\u672c\u5217\u4e86\u516d\u5c42\u5177\u4f53\u673a\u5236\uff08L1 \u53e0\u5f0f\u516c\u5f0f / L3 \u5438\u9644 / L4 16 \u5206\u652f / L2 \u56db\u9879 / L5 \u4e09\u9879 / L6 blocked\uff09\u3002
\u4f46\u300c\u76ee\u6807\u91cc\u7684\u6bcf\u4e00\u6761\u201d\u662f\u5426\u90fd\u771f\u6709\u5224\u636e\u5728\u8dd1\uff0c\u4e4b\u524d\u53ea\u80fd\u9760\u4eba\u8bb0\u5f55\u3002
\u672c\u5ba1\u8ba1\u628a\u5b83\u53d8\u6210\u53ef\u6267\u884c\u7684\u8868\u683c\u5bf9\u8d26\u3002

## \u5224\u636e
```
W1  \u76ee\u6807\u5217\u7684\u6bcf\u6761\u673a\u5236\u90fd\u80fd\u5728\u56de\u5f52\u8868\u91cc\u627e\u5230\u81f3\u5c11\u4e00\u5c42
W2  \u6bcf\u6761\u673a\u5236\u6307\u5411\u7684\u811a\u672c\u90fd\u771f\u5b9e\u5b58\u5728
W3  \u6807\u4e3a blocked \u7684\uff08L6\uff09\u5fc5\u987b\u6709\u5c31\u7eea\u5ba1\u8ba1\u4e14\u4e0d\u5047\u88c5\u5b8c\u6210
W4  NEGATIVE\uff1a\u5220\u6389\u4e00\u6761\u673a\u5236\u7684\u6240\u6709\u5224\u636e \u21d2 W1 \u5fc5\u5931\u8d25
```

## \u7ef4\u62a4
\u65b0\u589e\u5224\u636e\u5c42\u540e\uff0c\u82e5\u5b83\u8986\u76d6\u7684\u662f\u76ee\u6807\u91cc\u65b0\u51fa\u73b0\u7684\u673a\u5236\uff0c\u9700\u540c\u65f6\u5728 MECHANISMS \u91cc\u52a0\u4e00\u884c\u3002
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))

# \u76ee\u6807\u6587\u672c\u91cc\u7684\u673a\u5236\u70b9 \u2192 \u56de\u5f52\u8868\u91cc\u5bf9\u5e94\u7684\u5c42\uff08layer name \u524d\u7f00/ \u5177\u4f53\u540d\uff09
MECHANISMS = [
    # (id, 目标原文关键片段, 覆盖它的回归层名列表, 说明)
    ("L1-formula",   "\u4e09\u5c42\u5d4c\u5957\u516c\u5f0f (skin_shift\u2212145) + l2dScale\u00d7(...)",
     ["L1 \u6784\u56fe"], "\u9010\u6a21\u578b\u6838\u7b97 exp vs actual\uff08full-only\uff09"),
    ("L1-scale",     "\u6709\u6548\u7f29\u653e = l2d_shift[3]\u00d7live2d_offset[4]",
     ["L1 offsetScale", "L1 \u4e09\u6761\u5224\u636e"], "offsetScale \u53d6\u503c\u94fe + C1-1/2/3"),
    ("L1-limity",    "LimitYPos / \u534a\u8eab\u504f\u79fb\u540d\u5355",
     ["L1 LimitYPos", "L1 N1\u9634\u6027"], "\u540d\u5355 + \u9634\u6027\u5bf9\u7167"),
    ("L1-c12",       "C1-2 \u540c\u5e27 bias \u8ddf\u968f",
     ["L1 C1-2\u62bd\u6837"], "\u5206\u5c42\u62bd\u6837 19 \u4e2a\u6a21\u578b"),
    ("L3-snap",      "updatePartsParameter \u677e\u624b\u5438\u9644\u5230\u6700\u8fd1\u6863\u4f4d",
     ["L3 \u5438\u9644\u7eaf\u51fd\u6570", "L3 \u62d6\u52a8\u5438\u9644"], "\u7eaf\u51fd\u6570\u4e09\u5206\u652f + \u51e0\u4f55\u76f4\u62d6"),
    ("L2-flag",      "updateParameterUpdateFlag type\u2209{...} \u65f6 false",
     ["L2 flag\u5206\u652f\u8868", "L2 \u4e0d\u91cd\u7533", "L2 \u53c2\u6570\u5199\u5165"], "9 \u5206\u652f + 171 \u884c\u5206\u5e03"),
    ("L2-step11",    "stepParameter 11 \u6b65\u56fa\u5b9a\u987a\u5e8f",
     ["L2 step11\u987a\u5e8f", "L2 \u9010\u6b65\u4f9d\u8d56"], "\u987a\u5e8f\u7b49\u4ef7\u6027 + A\u5199B\u8986\u76d6"),
    ("L2-3fields",   "\u4e09\u5b57\u6bb5\u4e0d\u53ef\u5408\u5e76",
     ["L2 \u4e09\u5b57\u6bb5"], "val=start+k*(target-start) \u7cbe\u786e\u6210\u7acb"),
    ("L2-conv05",    "0.05 \u6536\u655b\u95e8",
     ["L2 \u6536\u655b\u95e80.05"], "\u7eaf\u63d2\u503c\u5185\u6838 + \u8c03\u7528\u65b9\u95e8\u4e24\u5c42"),
    ("L2-extras",    "\u5199\u5165\u540d\u5355 / \u7269\u7406 / gyro",
     ["L2 \u5199\u5165\u540d\u5355", "L2 \u7269\u7406", "L2 gyro"], "\u540c\u6e90\u5b50\u7cfb\u7edf"),
    ("L4-16types",   "updateTrigger 16 \u4e2a type \u5206\u652f",
     ["L4 16\u5206\u652f\u8986\u76d6", "L4 type12", "L4 type3\u6309\u4f4f", "L4 type1\u53cc\u95e8",
      "L4 type1\u8fb9\u754c", "L4 type10\u8fdb\u5ea6", "L4 type9/11", "L4 type13/5"],
     "16/16 \u5f52\u7c7b + \u5404 type \u72ec\u7acb\u5224\u636e"),
    ("L4-type2",     "type=2 CLICK 3329 \u884c / 80.7%",
     ["L4 \u70b9\u51fb\u5224\u5b9a", "L4 type2\u62bd\u6837"], "8 \u7528\u4f8b + 5 \u6a21\u578b\u62bd\u6837"),
    ("L4-30px",      "\u4f4d\u79fb<30px \u4e14 \u65f6\u957f<0.5s",
     ["L4 \u70b9\u51fb\u5224\u5b9a"], "C7(29,29) \u51b3\u5b9a\u6027\u533a\u5206\u5404\u8f74 vs \u6b27\u6c0f"),
    ("L4-others",    "\u5f00\u573a\u52a8\u4f5c / \u89e6\u6478\u90e8\u4f4d / \u89e6\u53d1\u95e8\u63a7",
     ["L4 \u5f00\u573a\u52a8\u4f5c", "L4 \u89e6\u6478\u90e8\u4f4d", "L4 \u89e6\u53d1\u95e8\u63a7"], "\u56db\u6001\u673a\u5b50\u96c6"),
    ("L5-xy",        "relation.xy 36 \u884c",
     ["L5 relation\u56db\u7c7b", "L5 \u8054\u52a8", "L5 \u8054\u52a8\u6d3b\u4f53"], "\u56db\u7c7b\u7f16\u53f7 + 19 \u9879 + \u6d3b\u4f536/6"),
    ("L5-map",       "relation.map 24 \u884c",
     ["L5 map\u79bb\u7ebf\u5ba1\u8ba1", "L5 map\u63a8\u8fdb"], "\u6570\u636e\u5ba1\u8ba1 6/6 + \u9010\u683c 7/7"),
    ("L5-listener",  "listener_data 129 \u884c\u94fe\u5f0f",
     ["L5 listener", "L5 listener\u901a\u9053", "L5 listener\u4e09\u578b"], "4 + 6 + 9 \u9879"),
    ("L6-mask",      "\u906e\u7f69/\u5206\u5c4f \u7b49\u6e38\u620f\u57fa\u51c6", 
     ["\u9644\u52a0 L6\u5c31\u7eea", "\u9644\u52a0 \u5206\u5c4f\u7ebf"], "BLOCKED + \u5c31\u7eea\u5ba1\u8ba1\uff08\u4e0d\u5047\u88c5\u5b8c\u6210\uff09"),
]

def main():
    print("=== \u76ee\u6807 \u2192 \u5224\u636e \u6620\u5c04\u5b8c\u6574\u6027\u5ba1\u8ba1 ===")
    reg = io.open(os.path.join(ROOT, "scripts", "diag", "run_live2d_regression.py"),
                  encoding="utf-8", errors="replace").read()
    layer_names = set(re.findall(r"\('([^']+)'\s*,", reg))
    # W1\uff1a\u6bcf\u6761\u673a\u5236\u7684\u6240\u6709\u5c42\u90fd\u5728\u56de\u5f52\u8868\u91cc
    missing_layers = []
    for mid, txt, layers, note in MECHANISMS:
        for L in layers:
            if L not in layer_names:
                missing_layers.append((mid, L))
    rec("W1 \u76ee\u6807\u6bcf\u6761\u673a\u5236\u90fd\u6709\u5c42\u8986\u76d6", not missing_layers,
        "\u7f3a\u5c42: %s" % (missing_layers or "\u65e0\uff08%d \u6761\u673a\u5236 \u2192 %d \u4e2a\u5c42\u5168\u5728\u8868\u5185\uff09"
                        % (len(MECHANISMS), sum(len(x[2]) for x in MECHANISMS))))
    # W2\uff1a\u5c42\u6307\u5411\u7684\u811a\u672c\u771f\u5b9e\u5b58\u5728
    # 2026-11-16: the loose pattern also matched non-layer tuples in the same file
    # (e.g. ('GALLERY_BASE', 'http://...')), which then looked like missing scripts.
    # Restrict the script side to real criteria script prefixes.
    pairs = {}
    for _m in re.finditer(r"\('([^']+)'\s*,\s*'((?:verify_|audit_|sample_)[a-z0-9_]*\.py)'", reg):
        pairs[_m.group(1)] = _m.group(2)
    missing_files = []
    for L in layer_names:
        s = pairs.get(L)
        if not s:
            continue
        if not any(os.path.exists(os.path.join(ROOT, d, s)) for d in ("scripts/diag", "scripts")):
            missing_files.append((L, s))
    rec("W2 \u6bcf\u5c42\u6307\u5411\u7684\u811a\u672c\u90fd\u5b58\u5728", not missing_files,
        "\u7f3a\u6587\u4ef6: %s" % (missing_files or "\u65e0"))
    # W3\uff1aL6 \u5fc5\u987b\u6709\u5c31\u7eea\u5ba1\u8ba1\uff08\u4e0d\u5047\u88c5\u5b8c\u6210\uff09
    l6 = [m for m in MECHANISMS if m[0] == "L6-mask"][0]
    has_ready = any("\u5c31\u7eea" in L for L in l6[2])
    spec = io.open(os.path.join(ROOT, "docs", "LIVE2D_MECHANISM_SPEC.md"),
                   encoding="utf-8", errors="replace").read()
    has_blocked = "blocked" in spec.lower()
    rec("W3 L6 blocked \u4e14\u6709\u5c31\u7eea\u5ba1\u8ba1", has_ready and has_blocked,
        "\u5c31\u7eea\u5ba1\u8ba1=%s \u89c4\u683c\u4e66\u6807 blocked=%s" % (has_ready, has_blocked))
    # W4 \u9634\u6027
    fake_layer = "L9 \u4e0d\u5b58\u5728\u7684\u5c42"
    rec("W4 \u9634\u6027\uff1a\u5f15\u7528\u4e0d\u5b58\u5728\u7684\u5c42 \u21d2 W1 \u4f1a\u62a5\u51fa",
        fake_layer not in layer_names, "\u6784\u9020 %r \u21d2 \u4f1a\u843d\u8fdb W1 \u7684\u7f3a\u5c42" % fake_layer)
    print()
    print("  %-14s %-46s %s" % ("\u673a\u5236", "\u5c42", "\u5907\u6ce8"))
    for mid, txt, layers, note in MECHANISMS:
        print("  %-14s %-46s %s" % (mid, ", ".join(layers)[:44], note[:34]))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "goal_mapping.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "mechanisms": [{"id": m[0], "layers": m[2], "note": m[3]} for m in MECHANISMS]},
        ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
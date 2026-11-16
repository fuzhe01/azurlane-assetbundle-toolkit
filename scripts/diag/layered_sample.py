"""L2~L5 \u5206\u5c42\u62bd\u6837\u8c03\u5ea6\u5668\uff1a\u4e3a\u5168\u5e93\u6279\u91cf\u56de\u5f52\u63d0\u4f9b\u7a33\u5b9a\u6027\u9884\u4f30\u3002

## \u5b9a\u4f4d
```
\u7528\u6237\u95e8\u63a7\u5df2\u7531\u6570\u636e\u6ee1\u8db3\uff08\u53ef\u89c1\u95ee\u9898\u6e05\u96f6\uff09\uff0c\u4f46\u6279\u91cf\u56de\u5f52\u5c1a\u672a\u5f97\u5230\u4eb2\u81ea\u786e\u8ba4\u3002
\u672c\u8c03\u5ea6\u5668\u7528 20 \u4e2a\u6a21\u578b\u00d7 L2/L3/L5 \u5404\u5c42\u5355\u6a21\u578b\u5224\u636e\uff0c\u9884\u4f30\u6279\u91cf\u8fd0\u884c\u7684\u7a33\u5b9a\u6027\u3002
L4 \u4e0d\u5728\u5185\uff08type2 \u62bd\u6837\u5df2\u6709 5 \u6a21\u578b\u4e13\u7528\u5224\u636e\uff09\u3002
```

## \u5c42\u9009\u62e9\uff08\u5355\u6a21\u578b\u5224\u636e\u3001\u652f\u6301 SHIP env\uff09
```
L2: verify_l2_params.py       \uff08\u53c2\u6570\u5199\u5165\uff09
L3: verify_l3_snap.py         \uff08\u62d6\u52a8\u5438\u9644\uff0c\u9700 feiteliekaer_4/TouchDrag28 \u7279\u5b9a\u7ed3\u6784\uff0c\u9700\u6309\u6a21\u578b\u9009\u53ef\u884c\u6837\u672c\uff09
L5: verify_l5_rel_live.py     \uff08relation \u8fd0\u884c\u65f6\uff09
```
L3 \u82e5\u6a21\u578b\u65e0\u53ef\u884c\u6837\u672c\u4f1a\u8fd4\u56de skip \u2014\u2014 \u8bb0\u5f55\u4e0d\u8ba1\u5931\u8d25\u3002
"""
import io, os, sys, json, subprocess, time
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"D:\azurlane-assetbundle-toolkit"
PY = sys.executable
# 2026-11-17: only scripts that actually honour the SHIP env var can be sampled.
# verify_l2_params.py hardcodes its models (L113/L171) -> it would run the same model
# 20 times and report a meaningless 20/20. Replaced with the SHIP-aware L2 scripts.
LAYERS = [
    ("L2 写入名单", "verify_l2_write_list.py"),
    ("L2 三字段",   "verify_l2_three_fields.py"),
    ("L2 step11",   "verify_l2_step_order.py"),
    ("L2 收敛0.05", "verify_l2_converge05.py"),
    ("L3 吸附",     "verify_l3_snap.py"),
    ("L5 rel_live", "verify_l5_rel_live.py"),
]
def run(ship, script):
    env = os.environ.copy()
    env["SHIP"] = ship
    env["AL_NO_PURGE"] = "1"
    env["PYTHONPATH"] = ROOT + r"\scripts;" + ROOT + r"\scripts\diag"
    try:
        r = subprocess.run([PY, os.path.join(ROOT, "scripts", "diag", script)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=300, env=env, cwd=ROOT)
        return r.returncode, (r.stdout or "")[-400:], (r.stderr or "")[-160:]
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except Exception as e:
        return 1, "", str(e)[:120]
def main():
    n = int(os.environ.get("SAMPLE_N", "20"))
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    import random
    models = sorted(m for m, mr in cfg.items() if isinstance(mr, list) and len(mr) > 0)
    random.seed(20261117)
    sample = random.sample(models, min(n, len(models)))
    print("=== L2/L5 \u5206\u5c42\u62bd\u6837\uff08%d \u6a21\u578b\uff09===" % len(sample))
    summary = []
    for ship in sample:
        row = {"ship": ship}
        for name, script in LAYERS:
            rc, out, err = run(ship, script)
            # 2026-11-17: several criteria `return 1` when the model simply LACKS the data
            # they need (no parts_data / no relation rows). That is "not applicable", not
            # "the mechanism broke". Detect it from output text rather than changing the
            # exit-code semantics of every existing script.
            NA_MARKS = ("\u4e0d\u9002\u7528", "\u65e0\u6837\u672c", "\u65e0\u6570\u636e",
                        "\u8df3\u8fc7", "\u4e0d\u5b58\u5728", "\u65e0 relation", "not-ready", "0 \u9879", "0 \u6761")
            if rc == 0:
                row[name] = "PASS"
            elif any(m in out for m in NA_MARKS) or "skip" in out.lower():
                row[name] = "N/A"
            else:
                row[name] = "FAIL"
            if row[name] == "FAIL":
                row[name + "_tail"] = (out[-180:] or err[-180:])
        summary.append(row)
        print("  %-20s %s" % (ship, " | ".join("%s=%s" % (k.split()[0], row.get(k, "?")) for k, _ in LAYERS)))
    # \u6c47\u603b
    print()
    fails = [r for r in summary if any(r.get(name) == "FAIL" for name, _ in LAYERS)]
    skips = [r for r in summary if any(r.get(name) == "N/A" for name, _ in LAYERS)]
    print("\u6c47\u603b\uff1a\u6a21\u578b %d\uff0cFAIL %d\uff0cN/A %d" % (len(summary), len(fails), len(skips)))
    for f in fails:
        for name, _ in LAYERS:
            if f.get(name) == "FAIL":
                print("   FAIL %-16s %-12s %s" % (f["ship"], name, f.get(name + "_tail", "")[:120]))
    out = os.path.join(ROOT, ".diag", "layered_sample.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"sample": sample, "results": summary}, ensure_ascii=False, indent=1))
    print("saved: %s" % out)
    return 0
if __name__ == "__main__":
    sys.exit(main())
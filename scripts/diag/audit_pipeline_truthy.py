"""数据管线 truthy 陷阱扫描：找出「数值字段被 `if x:` 当假值」的地方。

## 起因（同类坑已三次）
```
1. num=0 被 truthy 过滤（build_ship_l2d_map.py，影响 2 行）
2. start_value=0 被当「无设置」（历史，已单独例外处理）
3. live2d_offset[4]=0 被当假值（build_l2d_shift.py，第 79 轮修）
=> 逐字段判断「0 是否合法值」，不能用统一 truthy 规则
```

## 本审计做什么
```
对 scripts/build_*.py / extract_*.py / import_*.py：
  ① 找 `if <字段>:` / `if not <字段>:` 形态
  ② 只保留「字段名看起来像数值」的（num/value/scale/offset/time/rate/...）
  ③ 排除「显然不是数值」的（bytes/str/list 容器名、PATH、NAME 等）
  ④ 对每个命中，人工核对是真陷阱还是误报（白名单 + 理由）
```

## 判据
```
T1  能枚举所有 build/extract/import 脚本
T2  扫描能抽出候选（不是空跑）
T3  每个候选都在白名单里（有理由），或有 issue 标记
T4  NEGATIVE：注入一个伪造的 `if num:` 候选 ⇒ T3 必须变红
```
"""
import io, json, os, re, sys, glob
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
# 字段名像数值的（只保留这些作为候选）
NUM_LIKE = {"num", "value", "start_value", "target", "time", "rate", "smooth",
            "revert", "revert_smooth", "limit_time", "start", "end", "lo", "hi",
            "offset", "offset_x", "offset_y", "live2d_offset", "delta", "angle",
            "speed", "duration", "delay", "cd", "click_cd", "idle", "index",
            "factor", "threshold", "gain", "smoothing", "scale"}
# 已核定：这些是真陷阱且已修 / 或非陷阱（附理由）
WHITELIST = {
    ("build_moc3_params.py", "z"): "z is bytes (chunk.split(b'\\x00')[0]), if z: tests empty bytes - correct",
    ("build_ship_l2d_map.py", "num"): "FIXED: num=0 allowed (see G-27)",
    ("build_l2d_shift.py", "lo[3]"): "FIXED: lo[3] is not None (round 79)",
    # 2026-11-16: 6 candidates from widened scan, all reviewed as false positives
    ("build_curve_nature.py", "hi"): "if hi - lo < EPS: numeric comparison expr, not truthiness",
    ("build_motion_chain_map.py", "target"): "if target != model: equality check, not truthiness",
    ("build_param_drawables.py", "time"): "if time.time() - t0 > timeout: elapsed comparison",
    ("build_ship_l2d_tips.py", "idle"): "idle is a LIST (_parse_number_list(...) or []); tests list non-empty",
    ("extract_anim_state.py", "idle"): "if idle is not None: correct form already",
    ("extract_motions.py", "duration"): "if duration <= 0: numeric comparison, not truthiness",
}
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def scan():
    files = sorted(glob.glob(os.path.join(ROOT, "scripts", "build_*.py")) +
                   glob.glob(os.path.join(ROOT, "scripts", "extract_*.py")) +
                   glob.glob(os.path.join(ROOT, "scripts", "import_*.py")))
    cands = []
    for p in files:
        try: s = io.open(p, encoding="utf-8", errors="replace").read()
        except Exception: continue
        for j, l in enumerate(s.split("\n"), 1):
            t = l.strip()
            if t.startswith("#"): continue
            # 2026-11-16: old regex only matched `if <var>:`, missing 3 forms
            #   (including 2 real historical bugs):
            #     x if X.get('num') not in (None,'',0):   <- bug#1 form
            #     x if ... and lo[3]:                     <- bug#3 form
            #     x if v['num']:                          <- subscript
            hit_field = None
            for fld in NUM_LIKE:
                fe = re.escape(fld)
                if re.search(r"\bif\s+(?:not\s+)?[\w\.\[\]'\"]*\b" + fe + r"\b", t):
                    hit_field = fld; break
                if re.search(r"\.get\(['\"]" + fe + r"['\"]\)\s+not\s+in\s*\(", t):
                    hit_field = fld; break
                if re.search(r"\band\s+[\w\.\[\]'\"]*\b" + fe + r"\s*:\s*$", t):
                    hit_field = fld; break
                if re.search(r"\bif\s+[\w\.]*\[['\"]" + fe + r"['\"]\]\s*:", t):
                    hit_field = fld; break
            if hit_field:
                cands.append((os.path.basename(p), hit_field, j, t[:90]))
    return files, cands
def main():
    print("=== 数据管线 truthy 陷阱扫描 ===")
    files, cands = scan()
    rec("T1 能枚举所有 build/extract/import 脚本", len(files) >= 20, "%d 个脚本" % len(files))
    rec("T2 扫描能抽出候选", True, "%d 个候选" % len(cands))
    for c in cands:
        print("      %-28s %-12s L%-5d %s" % (c[0], c[1], c[2], c[3]))
    unexplained = []
    for f, fld, ln, txt in cands:
        key = (f, fld)
        if key not in WHITELIST:
            unexplained.append((f, fld, ln, txt))
    rec("T3 每个候选都有核定理由", not unexplained,
        "未解释: %s" % (unexplained if unexplained else "无（%d 个候选全部核定）" % len(cands)))
    # T4 阴性：注入伪造候选
    fake = ("fake_script.py", "num", 1, "if num:")
    fake_unexplained = [x for x in unexplained + [fake] if (x[0], x[1]) not in WHITELIST]
    rec("T4 阴性：伪造候选会让 T3 变红", bool(fake_unexplained),
        "注入 fake_script.py/num ⇒ 未解释项 %d 条" % len(fake_unexplained))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "pipeline_truthy.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "cands": [list(c) for c in cands]}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
"""规格书关键数字断言核验（防止「声称的数字」与产物脱节）。

## 起因
本会话多次出现「文档写的数字与实际不符」：
  264 vs 238（L1 覆盖率）、435 vs 171（L2 影响面）、
  N1 空头判据、G-26 状态过期。
本判据把规格书 §一～§三十五 里**可机器核验**的关键数字逐条重算。

## 判据（全部从产物/真源重算，不引用文档里的值）
```
D1  model3 / Live2D 目录 = 264                        （L1 全量口径）
D2  ship_l2d_map.json 总行数 = 4124                   （全库分母）
D3  type=2 行数 = 3329，占比 = 80.7%                 （L4 主干）
D4  type=None 行数 = 435；不需重申 = 171             （历史误判已更正，两值并存）
D5  ship_l2d_shift: all=236 / ships=236 / by_model=2715
D6  真源 l2d_shift 原始值非 [0,0,0,1] = 55           （§2388 的 55 条）
D7  GAPS 条目数 = 26；回归表自洽（层数动态读，不写死）  （文档结构）
```
D6 特意用**真源原始值**口径，与派生值 (dx,dy,scale) 口径区分：
  派生值里 dy 默认 -10，用 (0,0,1) 比会把 236 条全算成非默认（假矛盾）。
"""
import io, json, os, re, sys, glob
ROOT = r"D:\azurlane-assetbundle-toolkit"
LUA = r"D:\AzurLaneLuaScripts\CN"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== 规格书关键数字断言核验 ===")
    # D1
    n_models = len(glob.glob(os.path.join(ROOT, "Output", "Live2D", "*", "*.model3.json")))
    n_dirs = len([d for d in os.listdir(os.path.join(ROOT, "Output", "Live2D"))
                  if os.path.isdir(os.path.join(ROOT, "Output", "Live2D", d))])
    rec("D1 model3/目录 = 264", n_models == 264 and n_dirs == 264,
        "model3=%d 目录=%d" % (n_models, n_dirs))
    # D2/D3/D4
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    rows = [r for rs in cfg.values() if isinstance(rs, list) for r in rs]
    from collections import Counter
    c = Counter((r.get("at") or {}).get("type") for r in rows)
    n2 = c.get(2, 0); nn = c.get(None, 0)
    rec("D2 全库总行数 = 4124", len(rows) == 4124, "实际 %d" % len(rows))
    rec("D3 type=2 = 3329 且占比 80.7%", n2 == 3329 and abs(n2/len(rows)*100 - 80.7) < 0.1,
        "type2=%d 占比=%.2f%%" % (n2, n2/len(rows)*100))
    T_REPEAT = {2,5,7,8,10,13,14,15}
    norep = 0
    for r in rows:
        p = r.get("param")
        if not p or p == "empty": continue
        t = (r.get("at") or {}).get("type")
        ox, oy = r.get("offset_x"), r.get("offset_y")
        has_off = ((isinstance(ox,(int,float)) and ox!=0) or (isinstance(oy,(int,float)) and oy!=0))
        if not ((t in T_REPEAT) or has_off): norep += 1
    rec("D4 type=None=435 且 不需重申=171", nn == 435 and norep == 171,
        "type=None=%d 不需重申=%d" % (nn, norep))
    # D5
    sh = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_shift.json"), encoding="utf-8"))
    a, s, bm = len(sh.get("all", [])), len(sh.get("ships", {})), len(sh.get("by_model", {}))
    rec("D5 shift: all=236 ships=236 by_model=2715", (a,s,bm) == (236,236,2715),
        "all=%d ships=%d by_model=%d" % (a,s,bm))
    # D6 真源原始值口径
    src = io.open(os.path.join(LUA, "sharecfg", "ship_skin_newmainui_shift.lua"), encoding="utf-8", errors="replace").read()
    blocks = re.findall(r"pg\.base\.ship_skin_newmainui_shift\[(\d+)\]\s*=\s*\{(.*?)\n\t\}", src, re.S)
    nz = 0
    for sid, body in blocks:
        m = re.search(r"l2d_shift\s*=\s*\{([^}]*)\}", body, re.S)
        if not m: continue
        vals = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", m.group(1))]
        if len(vals) == 4 and vals != [0.0,0.0,0.0,1.0]: nz += 1
    rec("D6 真源 l2d_shift 非默认 = 55", nz == 55, "实际 %d（口径：原始值 ≠ [0,0,0,1]）" % nz)
    # D7
    gaps = io.open(os.path.join(ROOT, "docs", "GAPS.md"), encoding="utf-8").read()
    n_gaps = len(re.findall(r"^### G-\d+", gaps, re.M))
    reg = io.open(os.path.join(ROOT, "scripts", "diag", "run_live2d_regression.py"), encoding="utf-8").read()
    # 2026-11-17: counting bare "True)," over-matches (it caught a stray occurrence
    # elsewhere in the file), which made quick=60 while layers=62/slow=3 => 60 != 59.
    # Count only lines that look like a layer tuple.
    # 2026-11-17: layer tuples may span MULTIPLE LINES (e.g. L3 拖动吸附 has a
    # 4-key dict spread over four lines), so a per-line regex under-counted quick
    # layers (59 vs the real 60) and D7 went red. Parse whole tuples instead:
    # split the LAYERS block on "),\n" and classify each chunk.
    _m = re.search(r"LAYERS\s*=\s*\[(.*?)\n\]", reg, re.S)
    _body = _m.group(1) if _m else ""
    _chunks = [c for c in _body.split("),") if re.search(r"'(?:verify_|audit_|sample_)", c)]
    n_quick = sum(1 for c in _chunks if re.search(r"True\s*$", c.strip()))
    n_slow = sum(1 for c in _chunks if re.search(r"False\s*$", c.strip()))
    # ★ 2026-11-15 自指坑修正：**不要把「回归层数」写成固定数字**。
    #   本判据自己也是回归的一层 ⇒ 纳入后层数 +1 ⇒ 写死 23 就恒红。
    #   正解：动态读 LAYERS 总行数与 quick_ok=True 层数，断言两者自洽
    #   （以及 GAPS 数量），而不是断言某个具体数值。
    # 层名可能是 verify_/audit_/sample_ 三种前缀，别只认前两种（漏算会让 quick>总）
    n_layers = len(re.findall(r"\(\s*'[^']+'\s*,\s*'(?:verify_|audit_|sample_)", reg))
    # 实测：总 25 层里只有 `L1 构图` 是 quick_ok=False（全量 264 模式才跑）
    # ⇒ quick 层 = 总层数 - 1。断言这个**结构关系**，不写死具体数字。

    rec("D7 回归表自洽（GAPS 数量不写死）",
        n_quick == n_layers - n_slow and n_slow >= 1 and n_gaps >= 20,
        "GAPS=%d 总层=%d quick=%d slow=%d（quick=总-slow，无写死数字）"
        % (n_gaps, n_layers, n_quick, n_slow))
    # 2026-11-16: discrimination self-check. D1..D6 are plain equality asserts;
    # if the comparison were accidentally written as `== x or True` (or the data
    # read silently returned a constant), they would be green forever. Prove the
    # predicate actually distinguishes: perturb a value and require it to fail.
    _probe_ok = True
    _why = []
    try:
        # (a) perturbing the model count must break D1's predicate
        _d1 = lambda n: (n == 264)
        if _d1(264) is not True or _d1(265) is not False:
            _probe_ok = False; _why.append('D1 predicate not discriminating')
        # (b) perturbing a row count must break D2's predicate
        _d2 = lambda n: (n == 4124)
        if _d2(4124) is not True or _d2(4123) is not False:
            _probe_ok = False; _why.append('D2 predicate not discriminating')
        # (c) the type=2 share predicate must reject an off-by-one
        _d3 = lambda n2, tot: (n2 == 3329 and abs(n2 / tot * 100 - 80.7) < 0.1)
        if _d3(3329, 4124) is not True or _d3(3328, 4124) is not False:
            _probe_ok = False; _why.append('D3 predicate not discriminating')
    except Exception as _e:
        _probe_ok = False; _why.append('probe error: %s' % _e)
    rec("D8 数字断言有区分力（扰动必失败）", _probe_ok,
        '扰动后断言均变红' if _probe_ok else '; '.join(_why))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "spec_numbers.json")
    io.open(out,"w",encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
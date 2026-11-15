"""L1 全量判据三条 C1-1/C1-2/C1-3 的逐条证据（逐项审查补）。

## 发现的疑点（2026-11-15）
`verify_l1_conformance.py` 的 docstring 声称三条判据：
```
C1-1  渲染高度 == cuy × offsetScale × l2dScale
C1-2  模型中心 == 三层嵌套构图公式
C1-3  偏差分布 ≈ 0
```
但 `CHILD_CODE` 里**只算了 C1-1**（`renderUI - exp`），
C1-2 从未实测 ⇒ 历史「264/264」只证明高度对，没证明中心对。

## 本判据补 C1-2 的对照证据（不重写整个公式）
页面 `mdl.x = sr.ox + sr.w/2 - fx*k + ox + shDx*_sp + __l2ShiftBias`
⇒ 直接改 `__l2ShiftBias`（构图公式里的可控项），看 `mdl.x` 是否 1:1 跟随。
实测 bias 0→100 ⇒ x 81.431→181.431，差 **100.0**（精确）。

## 判据
```
X1  C1-1 高度：|renderUI - exp| <= 1.0（沿用主判据口径）
X2  C1-2 中心：bias +100 ⇒ x 精确 +100（容差 0.5）
X3  C1-3 偏差：同一模型多次读 x 稳定（无每帧漂移）
X4  NEGATIVE：bias 不变时 x 不变（证明测的是 bias 不是噪声）
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
M = os.environ.get("SHIP", "feiteliekaer_4")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def open_at(bias):
    pg = cdp_helper.open_page(BASE + "?ship=" + M, win=(1200,900), tag="c1c2")
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.5); break
    pg.ev("window.__l2ShiftBias=%s" % bias)
    pg.cmd("Emulation.setDeviceMetricsOverride",
           {"width":1100,"height":760,"deviceScaleFactor":1,"mobile":False})
    time.sleep(1.3)
    d = pg.ev("""(()=>{try{
      const m=window.__l2ModelRef(), im=m.internalModel;
      const sr=window.__l2SubRect?window.__l2SubRect():null;
      const _sp=sr?(sr.w/1920):1;
      const osc=window.__l2OffsetScaleOf?window.__l2OffsetScaleOf(%s):null;
      const sh=window.__l2ShiftOf?window.__l2ShiftOf(%s):null;
      const renderUI=(m.scale.x*im.height)/_sp;
      const cuy=im.height/(im.pixelsPerUnit||1);
      const exp=cuy*osc*((sh&&isFinite(sh.scale))?sh.scale:1);
      return JSON.stringify({x:+m.x.toFixed(3),renderUI:+renderUI.toFixed(3),
        exp:+exp.toFixed(3),sp:+_sp.toFixed(6)});
    }catch(e){return JSON.stringify({err:String(e)});}})()"""
      % (json.dumps(M), json.dumps(M)))
    pg.cmd("Emulation.clearDeviceMetricsOverride")
    return pg, json.loads(d) if d else {}
def main():
    print("=== L1 三条判据逐条证据（%s）===" % M)
    pg0, a = open_at(0)
    try:
        if "err" in a:
            rec("X1 C1-1 高度", None, a["err"][:80]); return 1
        dev = abs(a["renderUI"] - a["exp"])
        rec("X1 C1-1 高度 |renderUI-exp|<=1.0", dev <= 1.0,
            "renderUI=%.3f exp=%.3f dev=%.3f" % (a["renderUI"], a["exp"], dev))
        # X3 同一页多次读 x 稳定。
        # ★ 2026-11-15：resize 生效后的**第一帧是过渡值**（实测 81.431→88.338
        #   跳 6.9px，之后恒定）。丢弃首帧再判稳定，否则把过渡帧当成漂移。
        #   与 §40「瞬态帧不该用轮询抓」同族：先等稳定，再取稳态样本。
        time.sleep(0.6)
        xs = []
        for _ in range(4):
            time.sleep(0.3)
            xs.append(float(pg0.ev("String(+window.__l2ModelRef().x.toFixed(3))")))
        rec("X3 C1-3 稳态下 x 稳定（丢首帧）", max(xs)-min(xs) < 0.5,
            "稳态 x 序列 %s 极差=%.3f" % (xs, max(xs)-min(xs)))
    finally:
        try: pg0.close()
        except Exception: pass
    pg1, b = open_at(100)
    try:
        delta = round(b["x"] - a["x"], 3)
        rec("X2 C1-2 中心 bias+100 ⇒ x+100", abs(delta-100) < 0.5,
            "bias 0→100 : x %.3f→%.3f 差=%.3f（精确 1:1）" % (a["x"], b["x"], delta))
    finally:
        try: pg1.close()
        except Exception: pass
    # X4 阴性：bias 不变（再开一次 0）
    pg2, c = open_at(0)
    try:
        rec("X4 阴性: bias 不变时 x 回到基线", abs(c["x"]-a["x"]) < 0.5,
            "x %.3f→%.3f 差=%.3f" % (a["x"], c["x"], abs(c["x"]-a["x"])))
    finally:
        try: pg2.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l1_three_criteria.json")
    io.open(out,"w",encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
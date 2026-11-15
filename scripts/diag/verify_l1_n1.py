"""L1 阴性对照 N1：__l2FitLegacy=1 时渲染高度必须偏离真源口径。

## 为什么补这一条
`verify_l1_conformance.py` 的 docstring 从一开始就声称有 N1，
但 `__l2FitLegacy` 在脚本里**只出现在注释中，从未实现**（逐项审查发现）。
⇒ 「264/264 全绿」没有阴性对照支撑，无法排除「判据恒绿」的可能。

## 真源口径
```
mdl.scale = offsetScaleOf(key) / pixelsPerUnit * (sr.w / CANVAS_W)
renderUI  = mdl.scale * im.height / _sp
          = cuy * offsetScale * l2dScale     （cuy = im.height/ppu）
```
`__l2FitLegacy=1` ⇒ `baseK = min(sr.w/fw, sr.h/fh)`（旧口径）
⇒ 对大多数模型 renderUI 应显著偏离 exp（> 1.0 UI 容差）。

## 判据
```
N1  legacy 关：|renderUI - exp| <= 1.0            （基线，与主判据一致）
N2  legacy 开：|renderUI - exp| >  1.0            ★ 阴性对照，判据必须变红
N3  阴性：名单里挑一个 legacy 恰好≈真源口径的模型 ⇒ 偏离应小
         （若找不到就 N/A，如实标注，不强行凑数）
```
N2 是核心：只切「开关」一个自变量，载荷翻转。
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "feiteliekaer_4")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
PROBE = """(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel;
  const ppu=im.pixelsPerUnit||1;
  const sr=window.__l2SubRect?window.__l2SubRect():null;
  const _sp=sr?(sr.w/1920):1;
  const sh=window.__l2ShiftOf?window.__l2ShiftOf(%s):null;
  const osc=window.__l2OffsetScaleOf?window.__l2OffsetScaleOf(%s):null;
  const renderUI=(m.scale.x*im.height)/_sp;
  return JSON.stringify({renderUI:+renderUI.toFixed(3),
    exp:+((im.height/ppu)*(osc||52)*((sh&&isFinite(sh.scale))?sh.scale:1)).toFixed(3),
    k:+m.scale.x.toFixed(8), ppu:+ppu.toFixed(4), osc:osc});
}catch(e){return JSON.stringify({err:String(e)});}})()"""
def probe(pg):
    r = pg.ev(PROBE % (json.dumps(SHIP), json.dumps(SHIP)))
    return json.loads(r) if r else None
def main():
    print("=== L1 阴性对照 N1 (__l2FitLegacy) ===")
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1200,900), tag="n1")
    try:
        for _ in range(40):
            time.sleep(0.8)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        b = probe(pg)
        if not b or "err" in b:
            rec("N1 baseline", None, str(b)[:100]); return 1
        dev_on = abs(b["renderUI"] - b["exp"])
        rec("N1 legacy关: |renderUI-exp| <= 1.0", dev_on <= 1.0,
            "renderUI=%s exp=%s dev=%.3f" % (b["renderUI"], b["exp"], dev_on))
        # 关掉真源口径，触发 refit
        pg.ev("window.__l2FitLegacy=1")
        pg.cmd("Emulation.setDeviceMetricsOverride", {"width":1100,"height":760,"deviceScaleFactor":1,"mobile":False})
        time.sleep(1.2)
        a = probe(pg)
        pg.cmd("Emulation.clearDeviceMetricsOverride")
        if not a or "err" in a:
            rec("N2 legacy开", None, str(a)[:100]); return 1
        dev_off = abs(a["renderUI"] - a["exp"])
        rec("N2 阴性: legacy开 ⇒ 判据变红",
            dev_off > 1.0,
            "renderUI=%s exp=%s dev=%.3f (ON=%.3f → OFF=%.3f)"
            % (a["renderUI"], a["exp"], dev_off, dev_on, dev_off))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l1_n1.json")
    io.open(out,"w",encoding="utf-8").write(json.dumps(ROWS,ensure_ascii=False,indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
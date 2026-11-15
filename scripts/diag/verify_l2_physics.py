"""L2 physics driver audit."""
import argparse, io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-40s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.2); return True
    return False
HOOK = """(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const p=im.physics; if(!p) return 'no-physics';
  const core=im.coreModel; const names=NAMES;
  const idx=names.map(function(n){return core.getParameterIndex(n);});
  window.__phDiff={}; window.__phCalls=0;
  for(var q=0;q<names.length;q++) window.__phDiff[names[q]]=[];
  const orig=p.evaluate.bind(p);
  p.evaluate=function(m,d){
    var b=idx.map(function(i){return i>=0?core.getParameterValueByIndex(i):null;});
    var r=orig(m,d);
    var a=idx.map(function(i){return i>=0?core.getParameterValueByIndex(i):null;});
    window.__phCalls++;
    for(var k=0;k<names.length;k++){
      if(b[k]!==null&&a[k]!==null&&window.__phDiff[names[k]].length<300)
        window.__phDiff[names[k]].push(+(a[k]-b[k]).toFixed(6));
    }
    return r;
  };
  return 'hooked';
}catch(e){return String(e)}})()"""
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ship", default="aerbien_3")
    ap.add_argument("--param", default="ParamBodyAngleZ")
    a = ap.parse_args(); ship, param = a.ship, a.param
    print("=== L2 physics driver audit  %s / %s ===" % (ship, param))
    # ★★ 2026-11-15 修：阳性对照必须用**该模型 physics3.json 里真实声明的 Output 参数**。
    #   上一版写死了 ParamHairFront/ParamSkirt 这种通用名，而本作品叫 ParamQianFa1_1 等
    #   ⇒ H4 恒空 ⇒ 无法证明「物理确实在跑」。
    import glob as _glob
    CONTROLS = []
    try:
        _LD = os.path.join(ROOT, "Output", "Live2D", ship)
        _pf = _glob.glob(os.path.join(_LD, "*.physics3.json"))
        if _pf:
            _pj = json.load(io.open(_pf[0], encoding="utf-8"))
            for _s in (_pj.get("PhysicsSettings") or []):
                for _o in (_s.get("Output") or []):
                    _id = (_o.get("Destination") or {}).get("Id")
                    if _id and _id not in CONTROLS:
                        CONTROLS.append(_id)
        print("  physics3 outputs: %s%s" % (CONTROLS[:6], " ..." if len(CONTROLS) > 6 else ""))
    except Exception as _e:
        print("  read physics3 failed: %s" % _e)
    CONTROLS = CONTROLS[:10] or ["ParamAngleX","ParamAngleY","ParamBodyAngleX"]
    diffs = {}
    pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1200,900), tag="phys")
    try:
        if not wait_ready(pg):
            rec("H1 physics exists", None, "not ready"); return 1
        d = pg.ev("""(()=>{try{const im=window.__l2ModelRef().internalModel;return JSON.stringify({has:!!im.physics,type:im.physics?String(im.physics.constructor&&im.physics.constructor.name):null,rigSettings:(im.physics&&im.physics._physicsRig&&im.physics._physicsRig.settings)?im.physics._physicsRig.settings.length:-1});}catch(e){return JSON.stringify({err:String(e)})}})()""")
        o = json.loads(d) if d else {}
        rec("H1 physics exists", o.get("has") is True, "type=%s settings=%s" % (o.get("type"), o.get("rigSettings")))
        pg.cmd("Input.dispatchMouseEvent", {"type":"mouseMoved","x":1000,"y":400,"button":"none"})
        time.sleep(1.2)
        watch = [param] + [c for c in CONTROLS if c != param]
        r = pg.ev(HOOK.replace("NAMES", json.dumps(watch)))
        if r != "hooked":
            rec("H2 evaluate called", None, "hook failed: %s" % str(r)[:90]); return 1
        time.sleep(1.0)
        calls = int(pg.ev("String(window.__phCalls||0)"))
        rec("H2 evaluate called", calls > 10, "%d calls per second" % calls)
        diffs = json.loads(pg.ev("JSON.stringify(window.__phDiff||{})") or "{}")
        def nz(name):
            arr = diffs.get(name) or []
            return sum(1 for x in arr if abs(x) > 1e-6), len(arr)
        c0, t0 = nz(param)
        rec("H3 target NOT changed by physics", t0 > 0 and c0 == 0, "%s: %d samples, %d nonzero" % (param, t0, c0))
        pos = [(n,)+nz(n) for n in watch if n != param and nz(n)[1] > 0]
        hit = [x for x in pos if x[1] > 0]
        rec("H4 control: physics does change some params", len(hit) > 0, "%s" % ([x[0] for x in hit][:6] or "none - H3 zero may mean physics idle"))
        if hit: print("     detail: %s" % [(x[0], "%d/%d" % (x[1], x[2])) for x in hit[:6]])
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_physics.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps({"rows": ROWS, "diffs": diffs}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
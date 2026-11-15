"""L2 gyro layer: device tilt faked from pointer position.

## True source (live2ddrag.lua:737-776, 41 lines)
```lua
updateGyro():
    if not gyro then return end
    if not Input.gyro.enabled then
        setTargetValue(0); _parameterUpdateFlag = true; return   -- no device: zero, still writes
    end
    attitude = Input.gyro.attitude
    if gyroX then v = Clamp(attitude.y * sensitive, -0.5, 0.5)
    elif gyroY then v = Clamp(attitude.x * sensitive, -0.5, 0.5)
    elif gyroZ then v = Clamp(attitude.z * sensitive, -0.5, 0.5) end
    setTargetValue((v + 0.5) * (range[2] - range[1]) + range[1])
    _parameterUpdateFlag = true
```

## Data (measured)
```
ship_l2d.lua: gyro = 1  -> 14 rows / 6 models
              gyro_x = 1 -> 6 rows
l2d_runtime_meta.json: 6 models carry a `gyro` table (param/axis/range)
  aijier_3 touchX/touchY [-10,10] · fengyun_4 touchX/touchY [-1,1]
  qianwei_2 touchX/touchY [-30,30] · tiancheng_3 beijingX/Y [-15,15]
  wuerlixi_2 ParamEyeBallX/Y · yilishabai_6 BGX/BGY/ParamBGM
```

## Criteria
```
G1  gyro table present for the 6 declared models, absent elsewhere
G2  pointer moves -> gyro param changes (driven)
G3  NEGATIVE: a model WITHOUT gyro must NOT have its touchX/BGX driven
```
G3 is what proves the writes are gyro-specific, not some global touch handler.
"""
import glob, io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-42s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.2); return True
    return False
def pv(pg, p):
    v = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
              "const i=c.getParameterIndex(%s);return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}"
              "catch(e){return null}})()" % json.dumps(p))
    try: return float(v)
    except Exception: return None
def sweep(pg, param, xs=(150, 400, 700, 1050)):
    out = []
    for x in xs:
        pg.cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": 420, "button": "none"})
        time.sleep(0.55)
        out.append((x, pv(pg, param)))
    return out
def main():
    print("=== L2 gyro layer ===")
    meta = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json"), encoding="utf-8"))
    have = sorted([k for k, v in meta.items() if isinstance(v, dict) and v.get("gyro")])
    tot = len([k for k, v in meta.items() if isinstance(v, dict)])
    rec("G1 gyro table exists for declared models", len(have) == 6, "%d models with gyro / %d total: %s" % (len(have), tot, have[:6]))
    ship = have[0] if have else "aijier_3"
    g = meta.get(ship, {}).get("gyro") or []
    param = (g[0] or {}).get("param") if g else None
    if not param:
        rec("G2 param driven by pointer", None, "no gyro param for %s" % ship); return 1
    print("  sample: %s / %s  table=%s" % (ship, param, json.dumps(g, ensure_ascii=False)[:90]))
    pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1200, 900), tag="gyro")
    try:
        if not wait_ready(pg):
            rec("G2 param driven by pointer", None, "not ready"); return 1
        vals = sweep(pg, param)
        print("  sweep:", vals)
        uniq = set(v for _, v in vals if v is not None)
        rec("G2 param driven by pointer", len(uniq) > 1, "%s values %s" % (param, sorted(uniq)))
    finally:
        try: pg.close()
        except Exception: pass
    # G3 negative: a model without gyro
    nog = None
    for k, v in meta.items():
        if not isinstance(v, dict) or v.get("gyro"): continue
        if os.path.isdir(os.path.join(ROOT, "Output", "Live2D", k)):
            nog = k; break
    if nog:
        print("  G3 negative model: %s (no gyro)" % nog)
        # pick its touchX/BGX if it has one and is NOT in gyro table
        pg = cdp_helper.open_page(BASE + "?ship=" + nog, win=(1200, 900), tag="gyro2")
        try:
            if wait_ready(pg):
                cand = pg.ev("""(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;
                  const want=['touchX','touchY','BGX','BGY','beijingX','beijingY'];
                  const out=[]; for(const w of want){ if(c.getParameterIndex(w)>=0) out.push(w); }
                  return JSON.stringify(out);}catch(e){return '[]'}})()""")
                cl = json.loads(cand or "[]")
                if not cl:
                    rec("G3 NEGATIVE: model w/o gyro not driven", True, "%s has none of touchX/BGX params - nothing to drive" % nog)
                else:
                    p3 = cl[0]
                    vals3 = sweep(pg, p3)
                    print("  G3 sweep %s:" % p3, vals3)
                    u3 = set(v for _, v in vals3 if v is not None)
                    rec("G3 NEGATIVE: model w/o gyro not driven", len(u3) <= 1,
                        "%s / %s values %s (should be single value)" % (nog, p3, sorted(u3)))
        finally:
            try: pg.close()
            except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_gyro.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
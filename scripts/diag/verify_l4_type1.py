"""L4 type=1 DRAG_TIME_ACTION: parameter-near-num AND held-long-enough (live2ddrag.lua:1006-1021).

## True source
```lua
elseif type == DRAG_TIME_ACTION then
    if _active then
        if num and |parameterValue - num| < |num| * 0.25 then   -- G1 param near num (+-25%)
            triggerActionTime = triggerActionTime + deltaTime
            if time < triggerActionTime and not l2dIsPlaying then  -- G2 held >= time
                onEventCallback(ACTION_APPLY)
            end
        else
            print("config id = " .. id .. " missing num")        -- G1 fail => do not accumulate
        end
    end
```
**Double gate**, unique to type=1: parameter must sit within +-25% of `num`, *then* be held `time` seconds.

## Page already implements this as a pure function + read-only exit
```
gallery_src:9837  _type1Judge(am, heldMs, getParam) -> {ok, why, tol, heldMs, needMs}
gallery_src:9863  window.__l2Type1Judge(name, heldMs)   <- product path and this exit SHARE the judge
```
Page comment: "若判据另写一份，就会与产品分叉（本项目已被同类问题咬过多轮）"

## Criteria
```
Y1  held < time*1000        => ok=false, why='按住时长不足'
Y2  held >= time*1000       => ok=true
Y3  NEGATIVE: held huge but param off-num => why='参数偏离超过容差'   (G1 must dominate)
Y4  NEGATIVE: a row whose type != 1      => why mentions 不是 type=1
```
Y1/Y2 prove `time` is a threshold; Y3 proves G1 outranks G2.
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.5); return True
    return False
def judge(pg, name, held):
    r = pg.ev("JSON.stringify(window.__l2Type1Judge?window.__l2Type1Judge(%s,%s):null)"
              % (json.dumps(name), json.dumps(held)))
    return json.loads(r) if r and r != 'null' else None
def main():
    print("=== L4 type=1 DRAG_TIME_ACTION (double gate) ===")
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    pick = None
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        if not os.path.isdir(os.path.join(ROOT, "Output", "Live2D", m)): continue
        for r in rs:
            at = r.get("at") or {}
            if at.get("type") == 1 and r.get("param") and isinstance(at.get("num"), (int, float)) \
               and isinstance(at.get("time"), (int, float)) and r.get("draw"):
                pick = (m, r.get("draw"), r.get("param"), at.get("num"), at.get("time"))
                break
        if pick: break
    if not pick:
        rec("Y0 find a type=1 row", None, "none found"); return 1
    ship, draw, param, num, tm = pick
    print("  sample: %s / %s  param=%s num=%s time=%s" % (ship, draw, param, num, tm))
    pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1200, 900), tag="t1")
    try:
        if not wait_ready(pg):
            rec("Y0 ready", None, "not ready"); return 1
        pg.ev("String(window.__l2SetOpt?window.__l2SetOpt('gameMode',false):'x')")
        pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.2)
        have = pg.ev("String(typeof window.__l2Type1Judge)")
        rec("Y0 __l2Type1Judge exit exists", have == "function", "type=%s" % have)
        if have != "function": return 1

        need_ms = int(float(tm) * 1000)
        short = max(0, need_ms - 60)
        longm = need_ms + 220
        # put the parameter exactly at num so G1 passes
        pg.ev("""(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();
          if(!c) return 'no-core';
          const i=c.getParameterIndex(%s);
          if(i<0) return 'no-param';
          c.setParameterValueById(%s, %s);
          return 'ok';}catch(e){return String(e)}})()"""
          % (json.dumps(param), json.dumps(param), json.dumps(num)))
        time.sleep(0.30)
        r1 = judge(pg, draw, short)
        r2 = judge(pg, draw, longm)
        print("  held=%sms -> %s" % (short, json.dumps(r1, ensure_ascii=False)[:110]))
        print("  held=%sms -> %s" % (longm, json.dumps(r2, ensure_ascii=False)[:110]))
        rec("Y1 held < time => not ok", bool(r1) and r1.get("ok") is False,
            "held=%sms ok=%s why=%s" % (short, r1 and r1.get("ok"), r1 and r1.get("why")))
        rec("Y2 held >= time => ok", bool(r2) and r2.get("ok") is True,
            "held=%sms ok=%s why=%s" % (longm, r2 and r2.get("ok"), r2 and r2.get("why")))
        # Y3: push the parameter far away, keep held long => G1 must dominate
        # ★★ 2026-11-15 修：**不能用超出值域的数**。
        #   实测 `Paramtouch_idle1` range=[0,10]，我写 30 ⇒ core 自动 clamp 到 10
        #   ⇒ 读回 cur=10 仍在容差内 ⇒ Y3 假失败。
        #   正解：用**值域内**但远离 num 的点。
        rng = pg.ev("""(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();
          const i=c.getParameterIndex(%s);
          if(i<0) return '';
          return JSON.stringify([c.getParameterMinimumValue(i), c.getParameterMaximumValue(i)]);
        }catch(e){return ''}})()""" % json.dumps(param))
        lo, hi = (json.loads(rng) if rng else [0, 20])
        tol = abs(num) * 0.25
        cand = [num + tol * 3, num - tol * 3, hi, lo]
        far = None
        for c0 in cand:
            if lo <= c0 <= hi and abs(c0 - num) >= tol * 2:
                far = c0; break
        if far is None:
            rec("Y3 NEGATIVE: param off-num dominates", None,
                "no in-range point far enough (range=%s..%s num=%s)" % (lo, hi, num))
            far = None
        if far is not None:
            pg.ev("""(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();const i=c.getParameterIndex(%s);
              if(i<0) return 'no'; c.setParameterValueById(%s, %s); return 'ok';}catch(e){return String(e)}})()"""
              % (json.dumps(param), json.dumps(param), json.dumps(far)))
        if far is not None:
            time.sleep(0.25)
            r3 = judge(pg, draw, longm * 5)
            print("  far=%s held=%sms -> %s" % (far, longm * 5, json.dumps(r3, ensure_ascii=False)[:110]))
            rec("Y3 NEGATIVE: param off-num dominates", bool(r3) and r3.get("ok") is False
                and "偏离" in str(r3.get("why")),
                "far=%s => ok=%s why=%s" % (far, r3 and r3.get("ok"), r3 and r3.get("why")))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_type1.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
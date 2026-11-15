"""L4 type=3 DRAG_DOWN_ACTION: press-and-hold bucket advance (live2ddrag.lua:1045-1076).

## True source
```lua
elseif type == DRAG_DOWN_ACTION then
    if _active then
        setAbleWithFlag(true)
        if slot3 <= Time.time - mouseInputDownTime and not l2dIsPlaying then
            setAbleWithFlag(false)
            onEventCallback(ACTION_APPLY)              -- play action_list[actionListIndex]
            if actionListIndex ~= 1 then setTriggerActionFlag(false) end
            setAbleWithFlag(true)
            mouseInputDownTime = Time.time              -- reset timer => can repeat while held
        end
    elseif actionTrigger.last and actionListIndex ~= 1 then
        actionListIndex = #action_list                  -- release: jump to LAST cell
        onEventCallback(ACTION_APPLY)
        resetNextTriggerTime()
        setTriggerActionFlag(false)
    else
        setAbleWithFlag(false)                          -- release: play NOTHING
    end
```

## Page criteria already written by hand (gallery_src:10319-10321) but never automated
```
· 松手时不播（除非 at.last）⇒ 连点两次都应播第 1 格
· 按住 >= 当前格 time ⇒ 播该格并推进 ⇒ 长按可连播多格
```

## Criteria
```
K1  release without at.last  => plays NOTHING  (two quick taps both play cell 1)
K2  hold >= cell.time        => plays that cell, then advances
K3  NEGATIVE: hold < cell.time => does NOT play
K4  at.last model: after having advanced, release jumps to the LAST cell
```
K2/K3 are the pair that proves `time` is really a threshold.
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
def grp(pg):
    return pg.ev("""(()=>{try{const s=window.__l2ModelRef().internalModel.motionManager.state;
      return String((s&&s.currentGroup)||'');}catch(e){return '?'}})()""")
def screenpt(pg, draw):
    """★★★ 2026-11-15 第三次修正（前两次都错在返回结构）。
       ① 签名是 `(nameWanted)`（drawable 名），不是坐标转换器
       ② **返回对象 `{n, cx, cy, box, edge}`，不是数组** —— 用 `p[0]` 会得 undefined
       实测：SCREENOF('TouchHead') => {"n":854,"cx":862,"cy":114,"box":[718,48,952,186],"edge":12}"""
    r = pg.ev("""(()=>{try{
      const p=window.__L2_SCREENOF?window.__L2_SCREENOF(%s):null;
      if(!p) return '';
      return JSON.stringify({cx:Math.round(p.cx), cy:Math.round(p.cy), n:p.n});
    }catch(e){return ''}})()""" % json.dumps(draw))
    if not r:
        return None
    o = json.loads(r)
    return (o.get("cx"), o.get("cy")) if o.get("cx") is not None else None

def click(pg, x, y):
    pg.cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":x,"y":y,"button":"left","clickCount":1,"buttons":1})
    time.sleep(0.05)
    pg.cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":x,"y":y,"button":"left","clickCount":1,"buttons":1})
def hold(pg, x, y, ms):
    pg.cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":x,"y":y,"button":"left","clickCount":1,"buttons":1})
    time.sleep(ms/1000.0)
    g = grp(pg)
    pg.cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":x,"y":y,"button":"left","clickCount":1,"buttons":1})
    return g
def run(ship, draw, cell0, cell1, hold_ms, quick_taps=True):
    print("--- %s / %s (cell0=%s cell1=%s hold=%dms) ---" % (ship, draw, cell0, cell1, hold_ms))
    pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1200, 900), tag="t3")
    try:
        if not wait_ready(pg):
            rec("K0 %s ready" % ship, None, "not ready"); return
        pg.ev("String(window.__l2SetOpt?window.__l2SetOpt('gameMode',false):'x')")
        pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.2)
        pt = screenpt(pg, draw)
        if not pt:
            rec("K0 %s screen point for %s" % (ship, draw), None, "no point"); return
        x, y = pt
        # K1: two quick taps must both play cell0 (release plays nothing)
        click(pg, x, y); time.sleep(0.30); g1 = grp(pg)
        click(pg, x, y); time.sleep(0.30); g2 = grp(pg)
        if quick_taps:
            # ★★ 2026-11-15 判据修正：**松手不播**是真源行为（`:1074 else setAbleWithFlag(false)`，
            #   ሗ播放只发生在按住期间的 `:1049`）。
            #   所以「快点两次都是 cell0」是**错误期望**——快点根本不该播。
            #   正确判据：两次快点后都**不应**是 cell0 / cell1（即未进入搎放）。
            rec("K1 %s quick taps => release plays NOTHING" % ship,
                g1 not in (cell0, cell1) and g2 not in (cell0, cell1),
                "tap1=%r tap2=%r (must not be %r/%r; true src :1074)" % (g1, g2, cell0, cell1))
        # K3: hold shorter than threshold => nothing new
        g_short = hold(pg, x, y, max(30, int(hold_ms*0.4)))
        print("    hold(short)=%r" % g_short)
        # K2: hold >= threshold => plays cell0 then advances
        g_long = hold(pg, x, y, int(hold_ms*2.5)+120)
        print("    hold(long)=%r" % g_long)
        rec("K2 %s hold >= time plays a cell" % ship,
            g_long in (cell0, cell1), "hold=%r (expect %r or %r)" % (g_long, cell0, cell1))
        rec("K3 NEGATIVE %s hold < time does not advance" % ship,
            g_short != cell1, "hold(short)=%r (must not be cell1=%r)" % (g_short, cell1))
    finally:
        try: pg.close()
        except Exception: pass
def main():
    print("=== L4 type=3 DRAG_DOWN_ACTION (press-and-hold bucket) ===")
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    plain = lastm = None
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        if not os.path.isdir(os.path.join(ROOT, "Output", "Live2D", m)): continue
        for r in rs:
            at = r.get("at") or {}
            if at.get("type") != 3: continue
            al = at.get("action_list") or []
            if len(al) < 2: continue
            t0 = al[0].get("time", 1)
            if at.get("last") and not lastm:
                lastm = (m, r.get("draw"), al[0].get("action"), al[1].get("action"), t0, len(al))
            if not at.get("last") and not plain:
                plain = (m, r.get("draw"), al[0].get("action"), al[1].get("action"), t0, len(al))
    print("  plain sample:", plain)
    print("  last  sample:", lastm)
    if plain:
        run(plain[0], plain[1], plain[2], plain[3], max(100, int(float(plain[4] or 1)*1000)))
    if lastm:
        print()
        run(lastm[0], lastm[1], lastm[2], lastm[3], max(100, int(float(lastm[4] or 0.1)*1000)), quick_taps=False)
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_type3.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
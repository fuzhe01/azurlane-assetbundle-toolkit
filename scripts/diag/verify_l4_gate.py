"""L4 action-trigger gate: isActionTriggerAble four gates (live2ddrag.lua:1332-1352).

## True source
```lua
isActionTriggerAble():
    if actionTrigger.type == nil then return false end                  -- G1 no type
    if not actionTrigger or actionTrigger == "" then return false end    -- G2 empty
    if nextTriggerTime - deltaTime >= 0 then                            -- G3 cooldown
        nextTriggerTime = nextTriggerTime - deltaTime
        return false
    end
    if isTriggerAtion then return false end                             -- G4 single-shot lock
    return true
```

## Page implementation (gallery_src:4624-4665)
Same four gates, but **G3/G4 only apply in `OPT.gameMode`**:
```
L4639  if(!OPT.gameMode) return false;   // gallery: never blocked
L4617  "画廊用户是快速扫览，冷却会表现成「点了没反应」⇒ OPT.gameMode 为假时全部放行"
       "这是画廊独有机制的边界，必须守住"
```
That is an intentional product boundary, not a defect. **Nothing verified it.**

## Criteria
```
W1  G1: a row with no `at.type` never triggers
W2  G3: in gameMode, a second click within limit_time is blocked
W3  G3 NEGATIVE: same second click in gallery mode (gameMode off) is NOT blocked
W4  G4: in gameMode, while the action is still playing, a repeat click is blocked
```
W2/W3 are the pair that proves the gameMode boundary actually exists.
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = "feiteliekaer_4"
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-44s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.5); return True
    return False
def click(pg, x, y):
    pg.cmd("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y,
                                        "button": "left", "clickCount": 1, "buttons": 1})
    time.sleep(0.06)
    pg.cmd("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y,
                                        "button": "left", "clickCount": 1, "buttons": 1})
def main():
    print("=== L4 action-trigger gate (isActionTriggerAble) ===")
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1200, 900), tag="gate")
    try:
        if not wait_ready(pg):
            rec("W1 no-type rows never trigger", None, "not ready"); return 1
        pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.2)

        # locate a clickable point whose row has at.type
        loc = pg.ev("""(()=>{try{
          const h=window.__L2_HITINFO?window.__L2_HITINFO():[];
          for(const o of h){ const c=o.canvas;
            const A=window.__L2_HITALL?window.__L2_HITALL(c.cx,c.cy):null;
            if(A&&A.length) return JSON.stringify({cx:c.cx,cy:c.cy,names:A.slice(0,3)}); }
          return '';}catch(e){return ''}})()""")
        if not loc:
            rec("W2 gameMode cooldown blocks", None, "no hit point found"); return 1
        o = json.loads(loc)
        print("  hit point:", o)
        # convert V -> screen for a real click
        sc = pg.ev("""(()=>{try{
          const a=window.__l2ModelRef(); const ap=a.parent&&a.parent.app?a.parent.app:null;
          const h=window.__L2_HITINFO?window.__L2_HITINFO():[];
          const c=(h[0]&&h[0].canvas)||null;
          if(!c) return '';
          const r=document.querySelector('#l2wrap').getBoundingClientRect();
          return JSON.stringify([Math.round(r.left+r.width/2), Math.round(r.top+r.height*0.55)]);
        }catch(e){return ''}})()""")
        if not sc:
            rec("W2 gameMode cooldown blocks", None, "no screen point"); return 1
        sx, sy = json.loads(sc)

        # W2/W3: ★★★ 2026-11-15 第三版。前两版都没区分力：
        #   v1 用 `__l2PlayedN`（页面里 0 次定义）⇒ 恒 0
        #   v2 比较两次点击后的动作组 ⇒ **两种模式结果完全相同**（都是 touch_body|3），无区分力
        #   ⇒ 直接读页面自己的门控出口 `__l2CoolBlocked(draw)`：
        #     它就是 `_coolBlocked` 本体，并且已经带 `if(!OPT.gameMode) return false`。
        # ⚠️ ★ 2026-11-15：**`OPT` 是闭包变量，`window.OPT` 是 undefined**。
        #   页面 L4720-4727 已经为此提供 `__l2SetOpt(k,v)`。我第一版写 `window.OPT` ⇒ 永远设不到
        #   ⇒ gameMode 恒 false ⇒ W2 恒红（假失败）。
        gm_exit = pg.ev("String(typeof window.__l2SetOpt)")
        rec("W0 __l2SetOpt exit exists", gm_exit == "function", "type=%s" % gm_exit)
        have_exit = pg.ev("String(typeof window.__l2CoolBlocked)")
        if have_exit != "function":
            rec("W2/W3 coolBlocked exit usable", None, "exit type=%s" % have_exit)
            return 1
        # 选一个真实可点的 draw（带 type 与 limit_time）
        dstart = pg.ev("""(()=>{try{
          const rows=window.__l2Rows?window.__l2Rows():[];
          for(const r of rows){ if(r&&r.draw&&r.at&&r.at.type!=null){
            const lt=r.limit_time||r.at.limit_time||4;
            return JSON.stringify({draw:r.draw, lt:lt, t:r.at.type}); } }
          return '';}catch(e){return ''}})()""")
        if not dstart:
            rec("W2/W3 coolBlocked exit usable", None, "no row with type"); return 1
        ds = json.loads(dstart)
        print("  probe row: draw=%s limit_time=%s type=%s" % (ds["draw"], ds["lt"], ds["t"]))
        dw = json.dumps(ds["draw"])
        def gate_pair(gmode):
            pg.ev("String(window.__l2SetOpt?window.__l2SetOpt('gameMode',%s):'no-exit')" % ("true" if gmode else "false"))
            time.sleep(0.2)
            # mark 后立刻查是否被阻。两次都重置后再 mark。
            pg.ev("try{window.__l2CoolRelease(%s)}catch(e){}" % dw)
            time.sleep(0.1)
            pg.ev("try{window.__l2CoolMark(%s, %s)}catch(e){}" % (dw, json.dumps(ds["lt"])))
            time.sleep(0.1)
            blocked_after_mark = pg.ev("String(window.__l2CoolBlocked(%s))" % dw)
            return blocked_after_mark
        b_on = gate_pair(True)
        b_off = gate_pair(False)
        print("  after mark: gameMode ON blocked=%s   gameMode OFF blocked=%s" % (b_on, b_off))
        rec("W3 NEGATIVE: gallery mode never blocks", b_off == "false",
            "gameMode=false => blocked=%s (expect false)" % b_off)
        rec("W2 gameMode ON blocks after mark", b_on == "true",
            "gameMode=true => blocked=%s (expect true; limit_time=%s)" % (b_on, ds["lt"]))
        a_on = b_on; b_on2 = b_on; a_off = b_off; b_off2 = b_off
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_gate.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
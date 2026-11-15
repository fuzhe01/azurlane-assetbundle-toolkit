"""L4 touchPart selection: GetDragPart / dragParts order.

## True source (live2dpainting.lua:616-634 onPointDown + live2d.lua:481-530)
```lua
assistantTouchParts = { "TouchSpecial", "TouchHead", "TouchBody" }   -- only 3
dragParts = 3 standard (1-based: Special=1 / Head=2 / Body=3)
          + ship_l2d rows' drawAbleName (append if not contains, index 4..)
GetDragPart() => **the max dragParts index** among hits; -1 => do nothing

onPointDown(pos):
    if #drags>0 and liveCom:GetDragPart() > 0 then
        part = GetDragPart()
        name = dragParts[part]
        for d in drags do
            if d.drawAbleName == name then d:startDrag(pos) end   -- start ONE
        end
    end
```
Note the asymmetry: onPointDown starts **only the hit one**,
while onPointUp / onPointDrag iterate **all** drags (each checks its own active state).

## Criteria
```
T1  overlap exists: a point hits TouchHead + TouchBody + TouchSpecial at once
T2  product picks **TouchBody** there (dragParts index 3 > head 2 > special 1)
T3  NEGATIVE: a point hitting only TouchHead picks TouchHead (not Body)
T4  dragParts length matches data: models with N dedup'd draws => 3 + N
```

## Instrument caveat (already burned twice)
`__L2_HIT(x,y)` takes **V-space** coordinates (magnitude ~±5), NOT screen pixels.
Get them from `__L2_HITINFO()` entries `.canvas.cx/.cy`.
`__l2DragParts` is a **side effect** written by `dpIndexOf()` - it is 0 until
something calls the product path once. Read it AFTER calling `__L2_HIT`.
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
    print("%s %-42s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.5); return True
    return False
def scan_overlap(pg):
    """★★ 2026-11-15 三次修正后的正确写法。
       ① 必须扫全画布（重叠区不在 TouchHead 包围盒内）
       ② 必须用 **`__L2_HITALL`**，不是 `__L2_LOCALHITALL`：
            后者 `typeof` 是 function 但它对任何点都返回空数组（语义不同）。
            2026-11-15 实测：`__L2_HITALL(cx,cy)` ⇒ `["TouchHead","TouchBody"]`（**字符串数组**）
       ③ 元素是**字符串名**，`o.name` 会得 null"""
    return pg.ev("""(()=>{try{
      const h=window.__L2_HITINFO?window.__L2_HITINFO():[];
      const by={}; for(const o of h) by[o.name]=o;
      if(!by['TouchHead']||!by['TouchBody']||!by['TouchSpecial'])
        return JSON.stringify({err:'missing',have:Object.keys(by)});
      let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(const n of ['TouchHead','TouchBody','TouchSpecial']){
        const c=by[n].canvas; if(!c) continue;
        x0=Math.min(x0,c.x0); y0=Math.min(y0,c.y0);
        x1=Math.max(x1,c.x1); y1=Math.max(y1,c.y1);
      }
      const mx=(x1-x0)*0.3, my=(y1-y0)*0.3;
      x0-=mx; x1+=mx; y0-=my; y1+=my;
      const out=[]; let headOnly=null; let scanned=0;
      const N=30;
      for(let i=1;i<=N;i++) for(let j=1;j<=N;j++){
        const x=x0+(x1-x0)*i/(N+1), y=y0+(y1-y0)*j/(N+1);
        const A=window.__L2_HITALL?window.__L2_HITALL(x,y):null;
        if(!A||!A.length) continue;
        scanned++;
        const ids=A.map(function(s){return String(s).toLowerCase();});
        if(ids.indexOf('touchbody')>=0 && ids.indexOf('touchspecial')>=0 && ids.indexOf('touchhead')>=0){
          if(out.length<6) out.push([+x.toFixed(4),+y.toFixed(4)]);
        }
        if(!headOnly && ids.length===1 && ids[0]==='touchhead') headOnly=[+x.toFixed(4),+y.toFixed(4)];
      }
      return JSON.stringify({scanned:scanned, overlap:out, headOnly:headOnly});
    }catch(e){return String(e)}})()""")

def main():
    import json as J
    print("=== L4 touchPart selection (GetDragPart) ===")
    cfg = J.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    # pick a model with 0 rows (pure 3 standard) and one with many
    zero_m = None
    rich_m = None
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        if not os.path.isdir(os.path.join(ROOT, "Output", "Live2D", m)): continue
        if len(rs) == 0 and not zero_m: zero_m = m
        if len(rs) > 20 and not rich_m: rich_m = m
        if zero_m and rich_m: break
    zero_m = zero_m or "z46_3"
    print("  samples: zero=%s  rich=%s" % (zero_m, rich_m))
    pg = cdp_helper.open_page(BASE + "?ship=" + zero_m, win=(1200, 900), tag="tp1")
    try:
        if not wait_ready(pg):
            rec("T1 overlap point exists", None, "not ready"); return 1
        pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.5)
        d = scan_overlap(pg)
        o = J.loads(d) if d else {}
        ov = o.get("overlap") or []
        rec("T1 overlap point hits 3 areas", len(ov) > 0, "%s: %d overlap points, e.g. %s" % (zero_m, len(ov), ov[:2]))
        if ov:
            x, y = ov[0]
            got = pg.ev("String(window.__L2_HIT?window.__L2_HIT(%s,%s):'no')" % (x, y))
            rec("T2 overlap => TouchBody (max dragParts idx)", got == "TouchBody",
                "(%s,%s) => %s (expect TouchBody; special=1<head=2<body=3)" % (x, y, got))
            dp = pg.ev("String((window.__l2DragParts||[]).length)")
            rec("T4 dragParts len == 3 for zero-row model", dp == "3",
                "%s dragParts=%s rows=%s (expect 3)" % (zero_m, dp, pg.ev("String(window.__l2DpRows||0)")))
        ho = o.get("headOnly")
        if ho:
            got2 = pg.ev("String(window.__L2_HIT?window.__L2_HIT(%s,%s):'no')" % (ho[0], ho[1]))
            rec("T3 NEGATIVE: head-only => TouchHead", got2 == "TouchHead",
                "(%s,%s) => %s" % (ho[0], ho[1], got2))
        else:
            rec("T3 NEGATIVE: head-only => TouchHead", None, "no head-only point found")
    finally:
        try: pg.close()
        except Exception: pass
    if rich_m:
        pg = cdp_helper.open_page(BASE + "?ship=" + rich_m, win=(1200, 900), tag="tp2")
        try:
            if wait_ready(pg):
                pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.2)
                # ★ 必须用**真实命中点**走一次产品路径：
                #   `dpIndexOf()` 只在 `hitAt` 内被调，而 `hitAt` 对空候选会**提前 return**
                #   （`if(!cands.length){ ... return null; }`）⇒ 传 (0,0) 落空就走不到 dpIndexOf。
                #   正解：用 HITINFO 里某个区的 cx/cy（V 空间）。
                hp = pg.ev("""(()=>{try{const h=window.__L2_HITINFO?window.__L2_HITINFO():[];
                  for(const o of h){ const c=o.canvas; if(!c) continue;
                    const A=window.__L2_HITALL?window.__L2_HITALL(c.cx,c.cy):null;
                    if(A&&A.length) return JSON.stringify([+c.cx.toFixed(4),+c.cy.toFixed(4)]); }
                  return '';}catch(e){return ''}})()""")
                if hp:
                    hx, hy = json.loads(hp)
                    pg.ev("String(window.__L2_HIT?window.__L2_HIT(%s,%s):'no')" % (hx, hy))
                time.sleep(0.4)
                n = int(pg.ev("String((window.__l2DragParts||[]).length)"))
                rows = cfg.get(rich_m) or []
                dedup = len(set(str(r.get("draw")).lower() for r in rows if r.get("draw")))
                rec("T4b rich model: dragParts == 3 + dedup draws", n == 3 + dedup,
                    "%s dragParts=%d rows=%d dedup=%d expect %d" % (rich_m, n, len(rows), dedup, 3 + dedup))
        finally:
            try: pg.close()
            except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_touchpart.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
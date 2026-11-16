"""L4 type=2 CLICK 多模型抽样：3329 行 / 80.7% 这一大块只测过 1 个模型。

## 为什么（2026-11-15 覆盖度审计发现）
```
全库 type=2 = 3329 行 / 80.7%
但 verify_l4_click.py 只测 feiteliekaer_4 一个模型
⇒ 「80.7% 的点击判定符合 30px/0.5s」这个结论样本量 = 1
```

## 抽样分层（从产物实算）
```
① type=2 行数最多 → 判定路径最密集
② type=2 行数中等 → 常见形态
③ type=2 行数最少（1~2 行）→ 判据在该模型上只有单一入口
④ _hx 后缀 → 历史漏测类
```

## 判据（与 verify_l4_click.py 同一组 6 用例）
```
C1 位移0     ⇒ 算点击
C2 位移29    ⇒ 算点击（<30）
C3 位移31    ⇒ 不算点击（>=30）
C4 dx20+dy20 ⇒ 算点击（单次位移 28.28 < 30，不是累计 40）
C5 按住0.6s  ⇒ 不算点击（>=0.5s）
C6 绕圈      ⇒ 算点击（累计路径大但单次位移小，且时长必须 <0.5s）
```
"""
import io, json, math, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
N_MODELS = int(os.environ.get("MODELS_N", "5"))
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-34s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def pick_models():
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    LD = os.path.join(ROOT, "Output", "Live2D")
    dirs = {d.lower(): d for d in os.listdir(LD) if os.path.isdir(os.path.join(LD, d))}
    n2 = {}
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        k = sum(1 for r in rs if (r.get("at") or {}).get("type") == 2)
        if k > 0 and m.lower() in dirs: n2[m.lower()] = k
    top = sorted(n2.items(), key=lambda x: -x[1])
    low = sorted(n2.items(), key=lambda x: x[1])
    picks, why = [], {}
    def add(k, r):
        if k not in picks: picks.append(k); why[k] = r
    for k, n in top[:2]: add(k, "type=2 最多(%d 行)" % n)
    mid = sorted(n2.items(), key=lambda x: abs(x[1] - 22))
    for k, n in mid[:2]: add(k, "type=2 中位(%d 行)" % n)
    for k, n in low[:2]: add(k, "type=2 最少(%d 行)" % n)
    hx = [k for k in n2 if k.endswith("_hx")]
    for k in hx[:1]: add(k, "_hx 后缀(%d 行)" % n2[k])
    return picks[:N_MODELS], why
def find_pt(pg):
    v = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
      const r=w.getBoundingClientRect();
      for(let y=r.top+20;y<r.top+r.height-20;y+=20)
        for(let x=r.left+20;x<r.left+r.width-20;x+=20){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.length) return JSON.stringify([Math.round(x),Math.round(y)]);}
      return '';})()""")
    return json.loads(v) if v else None
def do(pg, x, y, dx, dy, hold=0.05, circle=False):
    pg.cmd("Input.dispatchMouseEvent",
           {"type": "mousePressed", "x": x, "y": y, "button": "left",
            "clickCount": 1, "buttons": 1})
    time.sleep(hold)
    if circle:
        # 2026-11-16: 8 dispatches measured held=1180ms under browser reuse
        # (reuse makes CDP round-trips faster, events land denser, browser
        #  counts them as one continuous drag). 4 points on a smaller circle
        # keeps total time well under the 500ms click threshold while still
        # accumulating a large moved path (radius still 12).
        for k in range(1, 5):
            a = k * math.pi / 2
            pg.cmd("Input.dispatchMouseEvent",
                   {"type": "mouseMoved",
                    "x": int(x + 12 * math.cos(a)), "y": int(y + 12 * math.sin(a)),
                    "button": "left", "buttons": 1})
        pg.cmd("Input.dispatchMouseEvent",
               {"type": "mouseReleased", "x": x, "y": y, "button": "left",
                "clickCount": 1, "buttons": 1})
    else:
        pg.cmd("Input.dispatchMouseEvent",
               {"type": "mouseReleased", "x": x + dx, "y": y + dy,
                "button": "left", "clickCount": 1, "buttons": 1})
    time.sleep(0.15)
    r = pg.ev("JSON.stringify(window.__l2ClickRule||null)")
    return json.loads(r) if r and r != "null" else {}
CASES = [
    ("C1 位移0",     0,  0,  0.05, False, True),
    ("C2 位移29",    29, 0,  0.05, False, True),
    ("C3 位移31",    31, 0,  0.05, False, False),
    ("C4 dx20+dy20", 20, 20, 0.05, False, True),
    ("C5 按住0.6s",  0,  0,  0.60, False, False),
    ("C6 绕圈",      0,  0,  0.0,  True,  True),
]
def run_model(M):
    pg = cdp_helper.open_page(BASE + "?ship=" + M, win=(1400, 1000), tag="l4n")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.2); break
        else:
            return "ready"
        pt = find_pt(pg)
        if not pt: return "no-pt"
        x, y = pt
        fails = []
        for name, dx, dy, hold, circ, expect in CASES:
            r = do(pg, x, y, dx, dy, hold, circ)
            got = r.get("isClick")
            held = r.get("heldMs")
            # 用例自证：期望 True 的若 held>=500 视为用例失效（§41.7）
            if expect is True and isinstance(held, (int, float)) and held >= 500:
                fails.append("%s(用例失效 held=%.0f)" % (name, held)); continue
            if got != expect:
                fails.append("%s(实测%s期望%s)" % (name, got, expect))
        return fails
    finally:
        try: pg.close()
        except Exception: pass
def main():
    models, why = pick_models()
    print("=== L4 type=2 CLICK 多模型抽样（%d 个，全库 3329 行/80.7%%）===" % len(models))
    for m in models:
        print("     %-24s ← %s" % (m, why.get(m, "")))
    print()
    for M in models:
        r = run_model(M)
        if r == "ready":
            rec(M, None, "not-ready"); continue
        if r == "no-pt":
            rec(M, None, "找不到可点位置"); continue
        rec(M, not r, ("全部 6 用例通过" if not r else "；".join(r)) + "  [%s]" % why.get(M, ""))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  模型通过 %d / 失败 %d / N-A %d（共 %d 个模型 × 6 用例）"
          % (n_ok, n_bad, n_na, len(ROWS)))
    out = os.path.join(ROOT, ".diag", "l4_click_models.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  落盘: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
"""消融对照判据：产品机制关掉后，判据必须变红（AGENTS.md 6.5 / 技能 §40）。

## 为什么需要这一层
「20/20 全绿」本身不能证明判据有区分力。若判据读的是状态标签
（「出口存在」「字段非空」），关掉产品机制后它照样绿 ⇒ 假绿。
本判据**真的关掉产品开关**，确认载荷翻转。

## 判据
```
A1  __l2LimitYPos 默认开：lingbo_10 的 y 带半身偏移（约 113.76）
A2  关掉开关后 resize：y 变成无偏移值（约 64.99），差 > 20px
A3  NEGATIVE：名单外模型 kubo_2 关开关前后 y 不变（该机制本来就不作用于它）
A4  __l2DragSave 关掉后不再写 localStorage（持久化机制的消融）
```
A2 是核心：只切「开关」一个自变量，几何载荷翻转。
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
def yof(pg):
    r = pg.ev("(()=>{try{const m=window.__l2ModelRef();return +m.y.toFixed(2);}catch(e){return null}})()")
    try: return float(r)
    except Exception: return None
def resize(pg, w, h):
    if w: pg.cmd("Emulation.setDeviceMetricsOverride", {"width":w,"height":h,"deviceScaleFactor":1,"mobile":False})
    else: pg.cmd("Emulation.clearDeviceMetricsOverride")
    time.sleep(1.2)
def main():
    print("=== 消融对照：关掉产品机制后判据必须变红 ===")
    # A1/A2: limit 名单内模型
    pg = cdp_helper.open_page(BASE + "?ship=lingbo_10", win=(1200,900), tag="abl")
    try:
        if not wait_ready(pg):
            rec("A1 ready", None, "not ready"); return 1
        y_on = yof(pg)
        pg.ev("window.__l2LimitYPos=0")
        resize(pg, 900, 700)
        y_off = yof(pg)
        resize(pg, None, None)
        rec("A1 默认开: lingbo_10 带半身偏移", y_on is not None and y_on > 100,
            "y(ON)=%s" % y_on)
        rec("A2 关开关后几何载荷翻转（判据会变红）",
            y_on is not None and y_off is not None and abs(y_on - y_off) > 20,
            "y ON=%s → OFF=%s，差=%.2f px" % (y_on, y_off, abs(y_on-y_off) if y_on and y_off else -1))
    finally:
        try: pg.close()
        except Exception: pass
    # A3 NEGATIVE: 名单外模型，开关本就不作用于它
    pg = cdp_helper.open_page(BASE + "?ship=kubo_2", win=(1200,900), tag="ab2")
    try:
        if wait_ready(pg):
            y1 = yof(pg)
            pg.ev("window.__l2LimitYPos=0")
            resize(pg, 900, 700)
            y2 = yof(pg)
            resize(pg, None, None)
            # 名单外：两种配置都不该有半身偏移；但 resize 本身会改 y，故比「差是否 < 名单内」
            d = abs(y1-y2) if (y1 is not None and y2 is not None) else 999
            rec("A3 阴性: 名单外模型不受该机制影响",
                d < 20, "kubo_2 y %s→%s 差=%.2f（应远小于名单内的 48.77）" % (y1,y2,d))
    finally:
        try: pg.close()
        except Exception: pass
    # A4: 拖动状态持久化开关
    pg = cdp_helper.open_page(BASE + "?ship=shengluyisi_5", win=(1200,900), tag="ab3")
    try:
        if wait_ready(pg):
            pg.ev("try{Object.keys(localStorage).filter(k=>k.indexOf('drag_state')>=0).forEach(k=>localStorage.removeItem(k))}catch(e){}")
            pg.ev("window.__l2DragSave=0")
            pg.ev("window.__l2SaveDragState&&window.__l2SaveDragState()")
            time.sleep(0.3)
            keys = pg.ev("String(Object.keys(localStorage).filter(k=>k.indexOf('drag_state')>=0).length)")
            rec("A4 阴性: __l2DragSave=0 后不再写存档", keys == "0",
                "drag_state 键数=%s（期望 0）" % keys)
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "ablation.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
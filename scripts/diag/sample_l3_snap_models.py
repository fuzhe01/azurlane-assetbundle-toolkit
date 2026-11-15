"""L3 拖动吸附多模型抽样 —— ⚠️ **判据不成立，不进回归表（2026-11-16 第 63 轮）**

## 自我否决（先读这段）
```
本轮实测结论：有 parts_data 的 drawable **大多在屏幕上不可点**
  扫 8 个模型 38 行候选，只有 3 个 drawable 真能命中，
  其余 aersasi_3 / baiyanjuren_4 / bisimai_4 / bunao_3 / chaijun_5 全部 0 命中。

三条障碍导致本脚本当前**无法给出有效结论**：
  ① 全屏 24px 网格能扫到可点位置，但 find_xy 用「中心列纵向扫描」
     ⇒ 口径不同：扫描说可点、find_xy 说找不到（aerbien_3 第二次取点即失败）
  ② 固定拖 300px 不跨档（aerbien_3 parts=[0,2.4,...] 但 v0=v1=0）
     ⇒ 位移量要按「档位间距 × 灵敏度」算，不是固定像素
  ③ 实测 0 通过 / 1 失败 / 2 N/A

⇒ 本脚本**保留作数据采集与障碍留档**，不作为通过/失败判据，不进回归表。
   真正扩样本需先改造 find_xy（全屏网格 + 按档位间距算位移），约 1~2 小时。
   详见 docs/GAPS.md G-27。
```

## 原设计意图（保留）
L3 拖动吸附多模型抽样：36 个模型 / 102 行有 parts_data，原判据只测 1 个。

## 覆盖度审计（G-27）
```
有 parts_data(>=2 档, type∈{None,2}) 的行：102 行，分布在 36 个模型
verify_l3_snap.py 只测 feiteliekaer_4 / TouchDrag28 一个 ⇒ 覆盖率 1/36
```

## 判据（与 verify_l3_snap.py 同口径，独立实现避免改坏已验链路）
```
S1  小位移（拖 300px，不过中点）⇒ 吸附回原档位
S2  大位移（拖 1600px，过中点）⇒ 吸附到不同档位
S4  吸附值必须**精确等于** parts 列表里的某个档位（不是任意中间值）
```
S4 是核心：证明「吸附到最近档位」而非「线性跟随」。

## 分层抽样（从产物实算）
```
① parts 档位最多（6 档）的模型
② 档位含负数的模型（-1 / -2 起始）
③ 档位只有 2 个的模型（边界情形）
```
"""
import io, json, os, sys, time, collections
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
N_MODELS = int(os.environ.get("MODELS_N", "4"))
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-30s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def candidates():
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    LD = os.path.join(ROOT, "Output", "Live2D")
    dirs = {d.lower() for d in os.listdir(LD) if os.path.isdir(os.path.join(LD, d))}
    out = []
    for m, rs in cfg.items():
        if not isinstance(rs, list) or m.lower() not in dirs: continue
        for r in rs:
            pd = r.get("parts_data")
            if not isinstance(pd, dict) or not isinstance(pd.get("parts"), list): continue
            parts = pd["parts"]
            if len(parts) < 2: continue
            t = (r.get("at") or {}).get("type")
            if t not in (None, 2): continue
            if not r.get("param") or r["param"] == "empty": continue
            out.append({"ship": m.lower(), "draw": r.get("draw"), "param": r["param"],
                        "parts": sorted(set(parts))})
    return out
# ★ 2026-11-16 实测发现：**有 parts_data 的 drawable 大多不可点**。
#   扫 8 个模型 38 行候选，只有 aerbien_3(TouchDrag1) / ankeleiqi_3(TouchDrag18) /
#   baifeng_2(TouchDrag1) 三个 drawable 在屏幕上真能命中（其余候选 0 命中）。
#   这正是原判据只测 1 个模型的真实原因 —— 不是偷懒，是**几何可触发样本极少**。
VERIFIED = [
    ("aerbien_3",   "TouchDrag1",  "6 档(0/2.4/5/6.6/8/10)"),
    ("ankeleiqi_3", "TouchDrag18", "2 档(0/1) type=2"),
    ("baifeng_2",   "TouchDrag1",  "3 档(0/0.5/1)"),
]
def pick(cands):
    byk = {(c["ship"], c["draw"].lower()): c for c in cands}
    picks, why = [], {}
    for ship, draw, reason in VERIFIED:
        c = byk.get((ship, draw.lower()))
        if c:
            picks.append(c); why[(c["ship"], c["draw"])] = "实测可点 / " + reason
    return picks[:N_MODELS], why
def pv(pg, param):
    v = pg.ev("""(()=>{try{const c=window.__l2CoreRef();
      const i=c.getParameterIndex(%s);
      return i<0?null:String(+c.getParameterValueByIndex(i).toFixed(4));}catch(e){return null}})()"""
      % json.dumps(param))
    try: return float(v) if v not in (None, "null", "") else None
    except Exception: return None
def find_xy(pg, draw):
    ys = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');if(!w)return '';
      const r=w.getBoundingClientRect(); const ys=[];
      for(let y=r.top+20;y<r.top+r.height-20;y+=8){
        const L=window.__l2LocalHitAll(Math.round(r.left+r.width/2),Math.round(y))||[];
        if(L.some(a=>String(a.name||a).toLowerCase()===%s)) ys.push(Math.round(y));}
      return ys.length?String(ys[Math.floor(ys.length/2)]):'';})()""" % json.dumps(draw.lower()))
    if not ys: return None
    xs = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');if(!w)return '';
      const r=w.getBoundingClientRect(); const xs=[];
      for(let x=r.left+10;x<r.left+r.width-10;x+=8){
        const L=window.__l2LocalHitAll(Math.round(x),%s)||[];
        if(L.some(a=>String(a.name||a).toLowerCase()===%s)) xs.push(Math.round(x));}
      return xs.length?String(Math.round((Math.min(...xs)+Math.max(...xs))/2)):'';})()"""
      % (ys, json.dumps(draw.lower())))
    if not xs: return None
    return int(xs), int(ys)
def drag(pg, x, y, px, steps=30):
    pg.cmd("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y,
                                        "button": "left", "clickCount": 1, "buttons": 1})
    time.sleep(0.05)
    for i in range(1, steps + 1):
        pg.cmd("Input.dispatchMouseEvent", {"type": "mouseMoved",
                                            "x": int(x + px * i / steps), "y": y,
                                            "button": "left", "buttons": 1})
        time.sleep(0.012)
    pg.cmd("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": int(x + px), "y": y,
                                        "button": "left", "clickCount": 1, "buttons": 1})
    time.sleep(0.30)
def run_one(c, why):
    tag = "%s/%s" % (c["ship"], c["draw"])
    parts = c["parts"]
    pg = cdp_helper.open_page(BASE + "?ship=" + c["ship"], win=(1400, 1000), tag="l3n")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec(tag, None, "not-ready"); return
        pos = find_xy(pg, c["draw"])
        if not pos:
            rec(tag, None, "找不到 %s 的可命中点 [%s]" % (c["draw"], why)); return
        x, y = pos
        v0 = pv(pg, c["param"])
        drag(pg, x, y, 300)
        v1 = pv(pg, c["param"])
        # S1：小位移应吸附回原档（v1 等于 v0 或同为档位）
        s1 = (v1 is not None) and (v0 is not None) and abs((v1 or 0) - (v0 or 0)) < 1e-3
        pos2 = find_xy(pg, c["draw"])
        v2 = None
        if pos2:
            drag(pg, pos2[0], pos2[1], 1600)
            v2 = pv(pg, c["param"])
        # S4：所有观测值必须精确落在 parts 档位上
        snapped = [v for v in (v0, v1, v2) if v is not None]
        on_grid = all(any(abs(v - p) < 1e-3 for p in parts) for v in snapped) if snapped else False
        moved = (v2 is not None and v1 is not None and abs(v2 - v1) > 1e-3)
        ok = s1 and on_grid and moved
        rec(tag, ok,
            "parts=%s v0=%s v1=%s v2=%s | S1吸附回档=%s 落档位=%s 档位变化=%s [%s]"
            % (parts, v0, v1, v2, s1, on_grid, moved, why))
    except Exception as e:
        rec(tag, None, "EXC %s" % str(e)[:70])
    finally:
        try: pg.close()
        except Exception: pass
def main():
    cands = candidates()
    picks, why = pick(cands)
    print("=== L3 拖动吸附多模型抽样（%d 个 / 全库 36 个模型、102 行）===" % len(picks))
    for p in picks:
        print("     %-26s %-14s parts=%s ← %s"
              % (p["ship"], p["draw"], p["parts"], why.get((p["ship"], p["draw"]), "")))
    print()
    for p in picks:
        run_one(p, why.get((p["ship"], p["draw"]), ""))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  通过 %d / 失败 %d / N-A %d（样本 %d，全库 36 模型）" % (n_ok, n_bad, n_na, len(picks)))
    out = os.path.join(ROOT, ".diag", "l3_snap_models.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  落盘: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
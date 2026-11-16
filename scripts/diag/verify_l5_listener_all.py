"""L5 listener_data 三通道全覆盖：type=1 / 2 / 3 各一种，含交叉阴性对照。

## 上一轮只验了 type=1
```
listener_data 129 行 / 41 模型
type 分布：1(PLAY) 54 / 2(DRAG_CLICK) 68 / 3(CHANGE_IDLE) 7
上轮 verify_l5_listener_ch.py 只覆盖 type=1
```

## 三通道的匹配名**类型不同**（这是最容易误实现的地方）
```
type=1 (PLAY)        names = 动作名字符串   e.g. ["touch_drag1"]
type=2 (DRAG_CLICK)  names = 区名字符串     e.g. ["TouchDrag9"]
type=3 (CHANGE_IDLE) names = **idle 号数字** e.g. [1] / [0] / [7]   ← 数字不是名
```
真源 `getChangeCheckName:215-233` 逐字：ch3 → `return ev.idle`（**号**）。

## 判据（每个类型：命中 + 类型内阴性 + 跨通道阴性）
```
A1  type=1: ch1 + 正确动作名     ⇒ 命中
A2  type=1: ch1 + 错误名         ⇒ 不命中
A3  type=1: ch2 + 用动作名当区名  ⇒ 不命中（跨通道）
B1  type=2: ch2 + 正确区名       ⇒ 命中
B2  type=2: ch2 + 错误区名       ⇒ 不命中
B3  type=2: ch1 + 用区名当动作名  ⇒ 不命中（跨通道）
C1  type=3: ch3 + 正确 idle 号    ⇒ 命中
C2  type=3: ch3 + 错误 idle 号    ⇒ 不命中
C3  type=3: ch2 + 用 idle 号当区名 ⇒ 不命中（跨通道）
```
**跨通道阴性（A3/B3/C3）是本判据的核心区分力**：
若实现把四种名字混着试（历史 bug，见 index.html:3423-3425 注释），
这三条会全部误命中。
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
    print("%s %-44s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def probe(pg, ch, ctx):
    return pg.ev("""(()=>{try{return JSON.stringify(window.__l2ListenerApply(%d,%s));
      }catch(e){return 'EXC'}})()""" % (ch, ctx))
def openp(ship):
    pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1400, 1000), tag="l5all")
    for _ in range(45):
        time.sleep(1.0)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.2); break
    return pg
def main():
    print("=== L5 listener 三通道全覆盖（type=1/2/3）===")
    # A: type=1  aersasi_3 / TouchDrag18 (type=1, change=[[1,["touch_drag1"],1]])
    pg = openp("aersasi_3")
    try:
        a1 = probe(pg, 1, '{actionName:"touch_drag1"}')
        rec("A1 type=1: ch1 正确动作名 ⇒ 命中", a1 == "true", "ret=%s" % a1)
        a2 = probe(pg, 1, '{actionName:"no_such_action_xyz"}')
        rec("A2 type=1: ch1 错误名 ⇒ 不命中", a2 == "false", "ret=%s" % a2)
        a3 = probe(pg, 2, '{draw:"touch_drag1"}')
        rec("A3 type=1: ch2 用动作名当区名 ⇒ 不命中", a3 == "false", "ret=%s" % a3)
    finally:
        try: pg.close()
        except Exception: pass
    # B: type=2  aijier_4 / TouchDrag8 (type=2, change=[[2,["TouchDrag9"],0]])
    pg = openp("aijier_4")
    try:
        b1 = probe(pg, 2, '{draw:"TouchDrag9"}')
        rec("B1 type=2: ch2 正确区名 ⇒ 命中", b1 == "true", "ret=%s" % b1)
        b2 = probe(pg, 2, '{draw:"NoSuchAreaXYZ"}')
        rec("B2 type=2: ch2 错误区名 ⇒ 不命中", b2 == "false", "ret=%s" % b2)
        b3 = probe(pg, 1, '{actionName:"TouchDrag9"}')
        rec("B3 type=2: ch1 用区名当动作名 ⇒ 不命中", b3 == "false", "ret=%s" % b3)
    finally:
        try: pg.close()
        except Exception: pass
    # C: type=3  baifeng_2 / TouchDrag16 (type=3, change=[[2,[1],0]])
    pg = openp("baifeng_2")
    try:
        c1 = probe(pg, 3, '{idle:"1"}')
        rec("C1 type=3: ch3 正确 idle 号 ⇒ 命中", c1 == "true", "ret=%s" % c1)
        c2 = probe(pg, 3, '{idle:"99"}')
        rec("C2 type=3: ch3 错误 idle 号 ⇒ 不命中", c2 == "false", "ret=%s" % c2)
        c3 = probe(pg, 2, '{draw:"1"}')
        rec("C3 type=3: ch2 用 idle 号当区名 ⇒ 不命中", c3 == "false", "ret=%s" % c3)
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l5_listener_all.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
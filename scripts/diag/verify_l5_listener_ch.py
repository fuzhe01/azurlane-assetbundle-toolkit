"""L5 listener_data（129 行 / 41 模型）：三通道匹配语义 + 阴性对照。

## 真源（`live2ddrag.lua` `getChangeCheckName:215-233`，页面注释 :3413-3421 逐字引用）
```lua
getChangeCheckName(ch, ev):
    if ch == ON_ACTION_PLAY(1)           then return ev.action           -- 动作名
    elseif ch == ON_ACTION_DRAG_CLICK(2) then return ev.draw_able_name   -- 区名
    elseif ch == ON_ACTION_CHANGE_IDLE(3)then return ev.idle             -- idle **号**
    end
    return nil                                                            -- 4/5/6/7 恒 nil
```
⇒ **每个通道只有一个合法匹配名，不能混用**。

## 页面 ctx 字段名（`index.html:3428-3430`，与真源不同名，易踩）
```js
ch===1 → ctx.actionName      （不是 ctx.action）
ch===2 → ctx.draw            （不是 ctx.draw_able_name）
ch===3 → ctx.idle            （idle 号，字符串化）
其他   → 直接 return false
```

## 判据（用 aersasi_3/TouchDrag18，其 listener_data.type=1）
```
N1  ch=1 + 匹配 actionName        ⇒ 命中（ret=true）
N2  ch=1 + 不匹配 actionName      ⇒ 不命中（ret=false）
N3  ch=2 + 该行 type=1            ⇒ **不命中**（通道不符）★ 关键
N4  ch=99 非法通道                ⇒ false（真源 4/5/6/7 恒 nil）
N5  命中时目标参数实际被写（读 core 值，不是只看 ret）
```
N3 是本判据的核心：证明「通道必须与 listener_data.type 一致」，
不是「任何通道都能命中」。
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "aersasi_3")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L5 listener_data 三通道语义（%s）===" % SHIP)
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="l5lis")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("N0 ready", None, "not-ready"); return 1
        rec("N0 出口可用", pg.ev("String(typeof window.__l2ListenerApply)") == "function",
            "__l2ListenerApply = %s" % pg.ev("String(typeof window.__l2ListenerApply)"))
        def apply(ch, ctx):
            return pg.ev("""(()=>{try{return JSON.stringify(window.__l2ListenerApply(%d,%s));
              }catch(e){return 'EXC'}})()""" % (ch, ctx))
        def val(p):
            return pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);
              return i<0?'NA':String(+c.getParameterValueByIndex(i).toFixed(4))})()"""
              % json.dumps(p))
        # N1 ch1 匹配
        r1 = apply(1, '{actionName:"touch_drag1"}')
        rec("N1 ch=1 匹配 actionName ⇒ 命中", r1 == "true", "ret=%s" % r1)
        time.sleep(0.25)
        v1 = val("touch_drag1")
        rec("N5 命中时目标参数实际被写", v1 not in (None, "", "NA", "0.0000"),
            "touch_drag1 = %s（change 期望值 1）" % v1)
        # N2 ch1 不匹配
        r2 = apply(1, '{actionName:"no_such_action_xyz"}')
        rec("N2 ch=1 不匹配 ⇒ 不命中", r2 == "false", "ret=%s" % r2)
        # N3 ch2 但该行 type=1
        r3 = apply(2, '{draw:"touch_idle30"}')
        rec("N3 ch=2 但该行 type=1 ⇒ 不命中", r3 == "false",
            "ret=%s（通道必须与 listener_data.type 一致）" % r3)
        # N4 非法通道
        r4 = apply(99, '{draw:"touch_idle30"}')
        rec("N4 ch=99 非法通道 ⇒ false", r4 == "false", "ret=%s" % r4)
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l5_listener_ch.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
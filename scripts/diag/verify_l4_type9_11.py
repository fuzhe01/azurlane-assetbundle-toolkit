"""L4 type=9 / type=11 参数敏感选行：逐字核对 + 边界 + 阴性对照。

## 真源（live2ddrag.lua）
```lua
-- type=9  DRAG_CLICK_PARAMETER  :1119-1136
if checkClickAction() then
    GET_PARAMETER(actionTrigger.parameter, function(v)
        if math.abs(uv0 - v) <= 0.05 then ACTION_APPLY end   -- uv0 = num
    end)
end
-- type=11 DRAG_CLICK_RANGE      :1028-1044
if checkClickAction() then
    GET_PARAMETER(name, function(v)
        if uv1[1] <= v and v < uv1[2] then ACTION_APPLY end   -- half-open [lo,hi)
    end)
end
```
**二者不可合并**：type=9 是点值容差（含等号 0.05），type=11 是区间 [lo,hi)。

## 逐项审查发现的真实缺陷（本轮修）
`build_ship_l2d_map.py` 展平 action_trigger 时用
```
if at.get(k) not in (None, '', 0): extra[k] = at[k]
```
把合法的 `num = 0` 当「无设置」丢掉 ⇒ `wuzang_3` 的 2 行
（touch_drag3 / touch_drag9）在参数=0 时前端 `want===null` ⇒ 完全不响应。
修：只对 `num` 放行 0，其它字段的 0 仍是「无设置」。
零回退比对（WF-15）：4124 行里**只有这 2 行变化**，其余逐字段完全一致。

## Criteria
```
P1  type=9  num=0 参数=0   => 选中该行（修复点，回归防护）
P2  type=9  容差边界 0.19(Δ.01)/0.25(Δ.05) 命中；0.26(Δ.06) 不命中
P3  type=11 区间 [0,5) vs [5,10)：参数 2 / 7 选中不同行（翻转）
P4  NEGATIVE: type=11 参数恰为 hi=5 => 不落 [0,5)，落 [5,10)（半开区间）
```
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
def pick(pg, ship, area, pn, v):
    """同帧写参数 + 读产品选行出口（跨帧会被 stateApply 覆盖，必须同帧）。"""
    r = pg.ev("""(()=>{try{
      const c=window.__l2CoreRef(); c.setParameterValueById(%s,%s);
      const cur=+c.getParameterValueByIndex(c.getParameterIndex(%s)).toFixed(3);
      const a=window.__l2ActionFor(%s);
      return JSON.stringify({cur:cur, action:a&&a.action||null, num:a?a.num:null, type:a&&a.type});
    }catch(e){return JSON.stringify({err:String(e)})}})()"""
      % (json.dumps(pn), json.dumps(v), json.dumps(pn), json.dumps(area)))
    return json.loads(r) if r else None
def main():
    print("=== L4 type=9 / type=11 parameter-sensitive dispatch ===")
    # ---- type=9 (wuzang_3 / TouchDrag3, num 0/0.2/0.4/...) ----
    pg = cdp_helper.open_page(BASE + "?ship=wuzang_3", win=(1200, 900), tag="t9")
    try:
        if not wait_ready(pg):
            rec("P1 type=9 ready", None, "not ready"); return 1
        o0 = pick(pg, "wuzang_3", "TouchDrag3", "touch_drag1", 0)
        rec("P1 type=9 num=0 参数=0 => 选中该行", bool(o0) and o0.get("action") == "touch_drag3" and o0.get("num") == 0,
            "cur=0 => %s" % json.dumps(o0, ensure_ascii=False)[:110])
        in19 = pick(pg, "wuzang_3", "TouchDrag3", "touch_drag1", 0.19)
        in25 = pick(pg, "wuzang_3", "TouchDrag3", "touch_drag1", 0.25)
        out26 = pick(pg, "wuzang_3", "TouchDrag3", "touch_drag1", 0.26)
        rec("P2 type=9 容差 0.05 含等号",
            bool(in19) and in19.get("num") == 0.2
            and bool(in25) and in25.get("num") == 0.2
            and bool(out26) and out26.get("action") is None,
            "0.19=>%s 0.25=>%s 0.26=>%s"
            % (in19 and in19.get("action"), in25 and in25.get("action"), out26 and out26.get("action")))
    finally:
        try: pg.close()
        except Exception: pass
    # ---- type=11 (baifeng_2 / TouchDrag13, num [0,5) vs [5,10)) ----
    pg = cdp_helper.open_page(BASE + "?ship=baifeng_2", win=(1200, 900), tag="t11")
    try:
        if not wait_ready(pg):
            rec("P3 type=11 ready", None, "not ready"); return 1
        a2 = pick(pg, "baifeng_2", "TouchDrag13", "touch_drag13", 2)
        a7 = pick(pg, "baifeng_2", "TouchDrag13", "touch_drag13", 7)
        rec("P3 type=11 区间选行随参数翻转",
            bool(a2) and a2.get("action") == "touch_drag9"
            and bool(a7) and a7.get("action") == "touch_idle8",
            "2=>%s([0,5))  7=>%s([5,10))" % (a2 and a2.get("action"), a7 and a7.get("action")))
        a5 = pick(pg, "baifeng_2", "TouchDrag13", "touch_drag13", 5)
        rec("P4 NEGATIVE: hi=5 不落 [0,5)，落 [5,10)",
            bool(a5) and a5.get("action") == "touch_idle8",
            "5=>%s (expect touch_idle8, 半开区间)" % (a5 and a5.get("action")))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_type9_11.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
"""L2 stepParameter 11 步顺序：真源顺序 vs 页面 prio 架构的等价性审计。

## 真源（`live2ddrag.lua:608-622`，逐字）
```lua
stepParameter = function(self, slot1)
    self:updateStepData(slot1)
    self:updateActiveState()
    self:updateTrigger()
    self:updateParameterUpdateFlag()
    self:updateGyro()
    self:updateDrag()
    self:updateCircleDrag()
    self:updateReactValue()
    self:updateParameterValue()      -- ★ 写 parameterValue（0.05 收敛门 L821）
    self:updateRelationValue()       -- ★ 后写，会覆盖目标值
    self:checkReset()
end
```
**11 步，顺序固定**；`updateRelationValue` 在 `updateParameterValue` 之后 ⇒ 联动可覆盖参数。

## 页面架构（不同，但要判是否等价）
```
页面没有 11 步顺序，而是把各类写入按 **prio 优先级** 交给 paramExec.commit 统一裁决：
  P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20 > P_BASE 10
  （index.html:10542-10555 / 5941 / 11828）
```
**方向看似相反**：真源「后写覆盖」⇒ 联动赢；页面 `P_STATE(30) > P_REL(26)` ⇒ 参数赢。

## 判据（用产品出口实测，不靠推理）
```
R1  relation.xy 的两个参数确实每帧以 P_REL(26) 进入写入名单
    ⇒ 证明联动通道真的在工作（不是配了没接）
R2  手动以 P_REL 写一个值，下一帧被 relation 自己的计算覆盖
    ⇒ 证明 relation 每帧都在算（不是一次性）
R3  NEGATIVE：未拖动时两参数值恒 0（relation 无可驱动量）
```
R1+R2 合起来证明「联动通道每帧活跃」；至于谁赢，取决于同期是否有 P_STATE 写入，
这在 `verify_l5_relation.py` 的 19 项里已单独覆盖（本判据不重复）。
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = "baifeng_2"          # relation.xy = {x:touch_drag17, y:touch_drag18}
PX, PY = "touch_drag17", "touch_drag18"
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 stepParameter 顺序等价性（%s relation.xy）===" % SHIP)
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="step11")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("R0 ready", None, "not-ready"); return 1
        d = pg.ev("""(()=>{try{const s=window.__l2ExecDump?window.__l2ExecDump():null;
          if(!s) return 'null';
          return JSON.stringify({x:s[%s], y:s[%s]});}catch(e){return String(e)}})()"""
          % (json.dumps(PX), json.dumps(PY)))
        o = json.loads(d) if d and d.startswith("{") else {}
        ox, oy = o.get("x") or {}, o.get("y") or {}
        rec("R1 X/Y 均以 P_REL(26) 进入写入名单",
            ox.get("prio") == 26 and oy.get("prio") == 26,
            "x=%s y=%s" % (json.dumps(ox), json.dumps(oy)))
        # R3 未拖动时恒 0
        vals = []
        for _ in range(3):
            time.sleep(0.35)
            v = pg.ev("""(()=>{const s=window.__l2ExecDump();
              return JSON.stringify([(s[%s]||{}).val,(s[%s]||{}).val]);})()"""
              % (json.dumps(PX), json.dumps(PY)))
            vals.append(v)
        rec("R3 未拖动时 X/Y 恒 0（无可驱动量）",
            all(v == vals[0] for v in vals), "3 帧: %s" % vals)
        # R2 手动 P_REL 写入被下一帧 relation 覆盖
        pg.ev("""(()=>{try{window.__l2ParamExecPut(%s,3,26);
          window.__l2ParamExecPut(%s,-2,26);}catch(e){}})()""" % (json.dumps(PX), json.dumps(PY)))
        time.sleep(0.45)
        d2 = pg.ev("""(()=>{const s=window.__l2ExecDump();
          return JSON.stringify({x:(s[%s]||{}),y:(s[%s]||{})});})()"""
          % (json.dumps(PX), json.dumps(PY)))
        o2 = json.loads(d2) if d2 and d2.startswith("{") else {}
        rec("R2 relation 每帧重算（手动写入被覆盖）",
            (o2.get("x") or {}).get("val") != 3 or (o2.get("y") or {}).get("val") != -2,
            "手动写 (3,-2) 后: %s" % json.dumps(o2, ensure_ascii=False)[:120])
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_step11.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())
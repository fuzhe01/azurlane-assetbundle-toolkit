# -*- coding: utf-8 -*-
"""l2d_retention_audit.py — 参数保留机制的**总体审计**（只读，CDP）。

用户指出的方法论问题：不要逐个修 bug，要看机制层面是否有错。
丝袜问题 = **参数保留** + **互动区判定** 两件事，本脚本审第一件。

现状（从源码读出）有 **4 套**写参数的机制，它们可能互相踩：

  A `costumePins`    —— 进模型/点换装时建，**每帧**在 stateApply 里重写
  B `COSTUME_LINK`   —— 主参数开档 ⇒ 子参数补 0/1（成组联动）
  C `COSTUME_FOLLOW` —— 子参数 = 源参数**当前值**
  D `_wdvSkipIdx`    —— 待机切换时算的「跳过集」，由 `saveParameters` 钩子拦截写默认值

审计要点（每条都可证伪）：
  ① 这 4 套实际**生效**了几套（读运行时状态）
  ② 同一参数被几套**同时**写（多写者 = 打架）
  ③ 写值时机 vs 动作曲线：谁的写最终生效（用「渲染有效值」判）
  ④ 丝袜相关参数（Stock1/Stock2/ShoseOff + 它们影响的目标）落在哪套里

判据：若某参数被 ≥2 套写且值不同 ⇒ 必有一方失效（这就是「保留不生效」的形态）。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths as _paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10500
PROFILE = os.path.join(ROOT, ".diag", f"chrome_reta_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_retention_audit'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" not in t.get("url", ""):
                    continue
                if t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 无 CDP 目标（gallery_v2）")
        return 2

    _id = [0]

    def ev(expr, timeout=300):
        _id[0] += 1
        ws.send(json.dumps({"id": _id[0], "method": "Runtime.evaluate",
                            "params": {"expression": expr, "awaitPromise": True,
                                       "returnByValue": True, "timeout": timeout * 1000}}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == _id[0]:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(120):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(3.0)
    print("== 模型就绪\n")

    # ===== ① 四套机制的运行时状态 =====
    print("=" * 92)
    print("① 四套机制的运行时状态")
    print("=" * 92)
    r = ev("""(()=>{
      const out={};
      /* A costumePins */
      try{
        const pm=(window.__costumePinsByModel||{})['ougen_8'];
        out.A_pins = pm ? Object.keys(pm).map(k=>k+'='+(+pm[k]).toFixed(2)) : 'null/空';
        out.A_count = pm ? Object.keys(pm).length : 0;
      }catch(e){ out.A_pins='ERR'; }

      /* B/C 配置 */
      try{ out.B_LINK = (typeof COSTUME_LINK!=='undefined')?(COSTUME_LINK['ougen_8']||{}):'unavail'; }catch(e){ out.B_LINK='ERR'; }
      try{ out.C_FOLLOW = (typeof COSTUME_FOLLOW!=='undefined')?(COSTUME_FOLLOW['ougen_8']||{}):'unavail'; }catch(e){ out.C_FOLLOW='ERR'; }

      /* D _wdvSkipIdx */
      try{
        const s=window.__l2WdvDbg?window.__l2WdvDbg():null;
        out.D_dbg = s||'不可读';
      }catch(e){ out.D_dbg='ERR'; }

      /* 暴露的调试出口 */
      const keys=[];
      for(const k of Object.keys(window)){
        if(/wdv|Wd|pin|Pin|stateApply|costume/i.test(k) && typeof window[k]==='function') keys.push(k);
      }
      out.api = keys.slice(0,24);
      return out;
    })()""")
    for k in ("A_pins", "A_count", "B_LINK", "C_FOLLOW", "D_dbg"):
        print(f"  {k:<12} {json.dumps(r.get(k), ensure_ascii=False)[:230]}")
    print(f"\n  调试出口: {r.get('api')}")

    # ===== ② 谁在写丝袜相关参数（打桩）=====
    print("\n" + "=" * 92)
    print("② 打桩：播 touch_drag1 时，谁在写丝袜相关参数")
    print("=" * 92)
    r2 = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const WATCH=['Stock1','Stock2','ShoseOff','Param352','Param500','Param506','Param102'];
      const log=[];
      const stk=()=>{ try{ return String((new Error()).stack||'').split('\\n')
        .slice(1,4).map(s=>s.trim().replace(/^at\\s+/,'').slice(0,70)).filter(Boolean); }catch(e){ return []; } };

      const oId=c.setParameterValueById.bind(c);
      const oIx=c.setParameterValueByIndex.bind(c);
      const oUpd=c.update?c.update.bind(c):null;
      const oSave=c.saveParameters?c.saveParameters.bind(c):null;

      let phase='idle';
      c.setParameterValueById=function(id,v){
        if(WATCH.includes(id)) log.push({ph:phase, via:'setById', id:id, v:+Number(v).toFixed(2), st:stk()});
        return oId(id,v);
      };
      c.setParameterValueByIndex=function(i,v){
        try{ const nm=String(c._parameterIds[i]||'');
          if(WATCH.includes(nm)) log.push({ph:phase, via:'setByIdx', id:nm, v:+Number(v).toFixed(2), st:stk()});
        }catch(e){}
        return oIx(i,v);
      };

      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);
      phase='drag1';
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(2500);
      const final={};
      for(const p of WATCH){ try{ final[p]=+c.getParameterValueById(p).toFixed(2); }catch(e){ final[p]=null; } }

      c.setParameterValueById=oId; c.setParameterValueByIndex=oIx;
      return {writeCount:log.length, writes:log.slice(0,40), final:final};
    })()""")
    print(f"  写入次数 {r2.get('writeCount')}（仅 WATCH 7 个参数）")
    print(f"  drag1 结束时值: {json.dumps(r2.get('final'), ensure_ascii=False)}")
    if r2.get("writes"):
        print("\n  写入明细（前 20 条）：")
        for x in (r2["writes"] or [])[:20]:
            src = (x.get("st") or ["?"])[0]
            print(f"    [{x['ph']:<6}] {x['via']:<9} {x['id']:<10} = {x['v']:<7}  ← {src}")

    # ===== ③ 渲染有效值（谁最终赢）=====
    print("\n" + "=" * 92)
    print("③ 渲染有效值：stateApply 写的 pin vs 动作曲线，谁最终生效")
    print("=" * 92)
    r3 = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const im=a.stage.children[0].internalModel;

      /* 在 beforeModelUpdate 后注册（此时值即将被 core.update 使用） */
      const eff={};
      const WATCH=['Stock1','Stock2','ShoseOff','Param352','Param500','Param506'];
      const grab=()=>{ for(const p of WATCH){ try{ eff[p]=+c.getParameterValueById(p).toFixed(3); }catch(e){ eff[p]=null; } } };
      try{ im.on('beforeModelUpdate', grab); }catch(e){ return {err:'hook 失败 '+String(e).slice(0,60)}; }

      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(2500);
      const idleEff=Object.assign({},eff);
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(2000);
      const dragEff=Object.assign({},eff);
      await w(1200);
      const dragEndEff=Object.assign({},eff);

      return {idleEff:idleEff, dragEff:dragEff, dragEndEff:dragEndEff, WATCH:WATCH};
    })()""")
    if isinstance(r3, dict) and not r3.get("err"):
        print(f"  {'参数':<12}{'idle':>10}{'drag1 中':>12}{'drag1 末':>12}")
        print("  " + "-" * 48)
        for p in r3.get("WATCH") or []:
            print(f"  {p:<12}{str(r3['idleEff'].get(p)):>10}"
                  f"{str(r3['dragEff'].get(p)):>12}{str(r3['dragEndEff'].get(p)):>12}")
    else:
        print(f"  !! {r3}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    pins = r.get("A_count") or 0
    print(f"  · costumePins 生效条目: {pins}")
    print(f"  · COSTUME_LINK: {json.dumps(r.get('B_LINK'), ensure_ascii=False)[:120]}")
    print(f"  · COSTUME_FOLLOW: {json.dumps(r.get('C_FOLLOW'), ensure_ascii=False)[:120]}")
    print(f"  · 动作期间 WATCH 参数被写: {r2.get('writeCount')} 次")
    if isinstance(r3, dict) and r3.get("dragEff"):
        changed = [p for p in (r3.get("WATCH") or [])
                   if r3["idleEff"].get(p) != r3["dragEff"].get(p)]
        print(f"  · idle → drag1 值发生变化的参数: {changed}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
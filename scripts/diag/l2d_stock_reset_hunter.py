# -*- coding: utf-8 -*-
"""l2d_stock_reset_hunter.py — 谁把 Stock1/Stock2 复位成 0（只读，CDP）。

已知事实（本轮已证）：
  ① `Stock1`/`Stock2` 在 **所有动作**（含 idle）都没有曲线 ⇒ 不受动作驱动
  ② 但实测「设 Stock2=1 → 读回 0」⇒ **有别的写入者在复位**
  ③ 结果：丝袜件（Part136/137/264/266）在 4 种组合下 opacity **完全不变**
     ⇒ 用户报的「固定播放」= **丝袜切换整体失效**，不是三个动作独有的

本脚本：停 ticker 后设值，反复读，逐层排查谁复位：
  A 停 ticker 后设值 → 读回（若被复位 ⇒ 有同步写入者）
  B 打桩 setParameterValueById/ByIndex/loadParameters/saveParameters
     记录 Stock1/Stock2 的所有写入与调用栈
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


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10166"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_stockhunt_{PORT}")


def main():
    ps = "$ErrorActionPreference='SilentlyContinue';Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    url = f"http://127.0.0.1:{SRV}/gallery_v2/index.html?ship={SHIP}&_t={int(time.time()*1000)}"
    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(120):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" in t.get("url", "") and t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 连不上 CDP")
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(90):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    # ===== A. 停 ticker 后设值，看是否被复位 =====
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      const steps=[];
      steps.push({tag:'初始', S1:g('Stock1'), S2:g('Stock2')});

      // 只写当前值（不写存档）
      c.setParameterValueById('Stock2', 1);
      steps.push({tag:'写当前值1(未写存档)', S1:g('Stock1'), S2:g('Stock2')});

      // 再写存档
      const i2=c.getParameterIndex('Stock2');
      if(i2>=0 && c._savedParameters) c._savedParameters[i2]=1;
      steps.push({tag:'再写存档=1', S1:g('Stock1'), S2:g('Stock2')});

      // update 后
      try{ c.update(); }catch(e){}
      steps.push({tag:'update后', S1:g('Stock1'), S2:g('Stock2'),
                  saved2:(i2>=0&&c._savedParameters)?+c._savedParameters[i2].toFixed(3):null});

      // 再读一次（模拟下一帧）
      try{ c.update(); }catch(e){}
      steps.push({tag:'再update后', S1:g('Stock1'), S2:g('Stock2'),
                  saved2:(i2>=0&&c._savedParameters)?+c._savedParameters[i2].toFixed(3):null});

      return {steps:steps, i2:i2,
              ranges:{S1:[c.getParameterMinimumValue(c.getParameterIndex('Stock1')),
                          c.getParameterMaximumValue(c.getParameterIndex('Stock1')),
                          c.getParameterDefaultValue(c.getParameterIndex('Stock1'))],
                      S2:[c.getParameterMinimumValue(i2), c.getParameterMaximumValue(i2),
                          c.getParameterDefaultValue(i2)]}};
    })()""")
    print("=" * 88)
    print("A. 停 ticker 后设 Stock2=1 的逐步结果")
    print("=" * 88)
    for s in (r.get("steps") or []):
        print(f"  {s}")
    print(f"\n  值域 S1[min,max,def]={r.get('ranges',{}).get('S1')}  "
          f"S2={r.get('ranges',{}).get('S2')}")

    # ===== B. 打桩找复位者 =====
    r2 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const W=['Stock1','Stock2'];
      const log=[];
      const stk=()=>{ try{ return String((new Error()).stack||'').split('\\n')
        .slice(1,5).map(s=>s.trim().replace(/^at\\s+/,'')).filter(Boolean); }catch(e){ return []; } };

      const oId=c.setParameterValueById.bind(c);
      const oIx=c.setParameterValueByIndex.bind(c);
      const oLoad=c.loadParameters?c.loadParameters.bind(c):null;

      c.setParameterValueById=function(id,v){
        if(W.includes(id)) log.push({via:'setById', id:id, v:+Number(v).toFixed(3), st:stk()});
        return oId(id,v);
      };
      c.setParameterValueByIndex=function(i,v){
        try{ const nm=String(c._parameterIds[i]||'');
          if(W.includes(nm)) log.push({via:'setByIndex', id:nm, v:+Number(v).toFixed(3), st:stk()});
        }catch(e){}
        return oIx(i,v);
      };
      if(oLoad){
        c.loadParameters=function(){ log.push({via:'loadParameters', id:'-', v:null, st:stk()}); return oLoad(); };
      }

      log.length=0;
      c.setParameterValueById('Stock2', 1);
      const i2=c.getParameterIndex('Stock2');
      if(i2>=0&&c._savedParameters) c._savedParameters[i2]=1;
      try{ c.update(); }catch(e){}
      const after1=+c.getParameterValueById('Stock2').toFixed(3);
      try{ c.update(); }catch(e){}
      const after2=+c.getParameterValueById('Stock2').toFixed(3);

      c.setParameterValueById=oId; c.setParameterValueByIndex=oIx;
      if(oLoad) c.loadParameters=oLoad;

      return {after1:after1, after2:after2, writeCount:log.length, writes:log.slice(0,20)};
    })()""")
    print("\n" + "=" * 88)
    print("B. 打桩：谁在写 Stock1/Stock2")
    print("=" * 88)
    print(f"  update 后 S2={r2.get('after1')}  再 update 后 S2={r2.get('after2')}")
    print(f"  写入次数 {r2.get('writeCount')}")
    for w_ in (r2.get("writes") or []):
        print(f"\n    {w_['via']:<14} {w_['id']} = {w_['v']}")
        for fr in (w_.get("st") or [])[:3]:
            print(f"       {fr[:100]}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    steps = {s.get("tag"): s for s in (r.get("steps") or [])}
    w2 = (steps.get("写当前值1(未写存档)") or {}).get("S2")
    a2 = (steps.get("再写存档=1") or {}).get("S2")
    u2 = (steps.get("update后") or {}).get("S2")
    print(f"  写当前值后 S2={w2}  写存档后 S2={a2}  update后 S2={u2}")
    if u2 == 0 or (r2.get("after1") == 0):
        print(f"\n  🔴 **确认：Stock2 被复位到 0**")
        print(f"     ⇒ 这就是丝袜切换失效的直接原因")
        if r2.get("writeCount"):
            print(f"     ⇒ 写入者见上方调用栈")
        else:
            print(f"     ⇒ 打桩期间**没有** setter 调用，但值还是变了")
            print(f"       ⇒ 说明是通过 `_parameterValues` 数组直写，或 `moc3` 的 keyform 级")
    else:
        print(f"  ✅ Stock2 保持住了")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
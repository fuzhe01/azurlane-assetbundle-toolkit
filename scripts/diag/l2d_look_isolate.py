# -*- coding: utf-8 -*-
"""l2d_look_isolate.py — 隔离实验：为什么参数写对了但画面不变（只读，CDP）。

已知：
  · eyeT 正确（-0.8 → 0.8）
  · 参数值正确（ParamAngleX 24 = 0.8×30）
  · 但两次截图**像素完全相同**

三种可能，逐个排除：
  H1 参数写入被 loadParameters 复原（时序问题）
  H2 参数写入生效了，但这些参数**不影响这个模型的可视外观**（如被遮罩/无对应部件）
  H3 截图机制本身有问题（headless 下 canvas 内容没更新）

判据：
  · H1：在 LOW ticker 里写完后，**立即**读回该参数，看是否还是写的值
  · H2：把 ParamAngleX 强行设成极值（-30 与 +30），看像素是否变
  · H3：连拍 5 帧，看是否有任何两帧不同（若有，截图机制没问题）
"""
import hashlib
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
PORT = int(arg("--cdp", "9666"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_lookiso_{PORT}")


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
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

    def ev(expr, timeout=90):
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

    # H3 先排除：连拍 5 帧看是否有可能不同
    print("=" * 70)
    print("H3 截图机制检验：连拍 5 帧")
    print("=" * 70)
    r3 = ev("""(async()=>{
      const a=l2State&&l2State.app; const cv=a&&a.view;
      const grab=()=>{ const c=document.createElement('canvas');
        c.width=cv.width; c.height=cv.height;
        c.getContext('2d').drawImage(cv,0,0);
        return c.toDataURL('image/png'); };
      const hs=[];
      for(let i=0;i<5;i++){
        await new Promise(r=>setTimeout(r,300));
        hs.push(grab().length);
      }
      return {lens:hs, allSame: hs.every(x=>x===hs[0])};
    })()""")
    print("  ", json.dumps(r3, ensure_ascii=False))

    # H2：强行把 ParamAngleX 设成极值，看像素变不变
    print("\n" + "=" * 70)
    print("H2 参数是否影响外观：强行设 ParamAngleX = -30 / +30")
    print("=" * 70)
    r2 = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
      const im=m&&m.internalModel, core=im&&im.coreModel;
      const cv=a.view;
      const grab=()=>{ const c=document.createElement('canvas');
        c.width=cv.width; c.height=cv.height;
        c.getContext('2d').drawImage(cv,0,0);
        return c.toDataURL('image/png'); };

      // 停掉 ticker，避免被覆盖
      const tk=a.ticker; const wasStarted=tk.started;
      try{ tk.stop(); }catch(e){}

      const setAndGrab=(v)=>{
        core.setParameterValueById('ParamAngleX', v);
        core.update();
        return grab();
      };
      const imgA=setAndGrab(-30);
      const imgB=setAndGrab(30);
      // 读回确认
      const readA=(()=>{ core.setParameterValueById('ParamAngleX',-30); core.update();
                         return +core.getParameterValueById('ParamAngleX').toFixed(2); })();
      const readB=(()=>{ core.setParameterValueById('ParamAngleX',30); core.update();
                         return +core.getParameterValueById('ParamAngleX').toFixed(2); })();
      try{ if(wasStarted) tk.start(); }catch(e){}
      return {lenA:imgA.length, lenB:imgB.length, same:(imgA===imgB),
              readA:readA, readB:readB};
    })()""")
    print("  ", json.dumps(r2, ensure_ascii=False))

    # H1：检查 LOW ticker 写入后是否被复原
    print("\n" + "=" * 70)
    print("H1 写入时序：在 beforeModelUpdate 里写 vs 在 ticker LOW 里写")
    print("=" * 70)
    r1 = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
      const im=m&&m.internalModel, core=im&&im.coreModel;

      // 在 beforeModelUpdate 事件里写（vendor 在 model.update() 之前 emit）
      const log=[];
      const onB=()=>{
        try{
          core.setParameterValueById('ParamAngleX', 30);
          log.push({where:'beforeModelUpdate', val:+core.getParameterValueById('ParamAngleX').toFixed(2)});
        }catch(e){}
      };
      try{ im.on('beforeModelUpdate', onB); }catch(e){ return {err:'无法挂事件 '+e}; }
      await new Promise(r=>setTimeout(r,600));
      try{ im.off('beforeModelUpdate', onB); }catch(e){}

      // 事件里写完，外面读到的值
      const outside=+core.getParameterValueById('ParamAngleX').toFixed(2);
      return {log:log.slice(-4), outside:outside};
    })()""")
    print("  ", json.dumps(r1, ensure_ascii=False)[:500])

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    if isinstance(r3, dict):
        print(f"  H3 截图机制: {'✅ 正常（帧长有变化）' if not r3.get('allSame') else '⚠️ 5 帧全同'}")
    if isinstance(r2, dict):
        if r2.get("same") is False:
            print("  H2 参数影响外观: ✅ 设 -30/+30 画面**不同**")
        else:
            print("  H2 参数影响外观: ❌ 设 -30/+30 画面**相同** ⇒ 该参数不驱动可见件")
        print(f"     读回: -30→{r2.get('readA')}  +30→{r2.get('readB')}")
    if isinstance(r1, dict) and r1.get("log"):
        print(f"  H1 beforeModelUpdate 写入: {r1['log']}  外部读到 {r1.get('outside')}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""l2d_t1_who_overwrites.py — T1 真因：谁在覆盖 Stock1/Stock2（只读，CDP）。

上一版发现：
  穿丝袜（预设 Stock1=0, Stock2=0）与脱丝袜（Stock2=1）两组，
  **播 touch_drag1/2/3 时读到的 Stock1/Stock2 都是 0**
  ⇒ 我预设的值被**覆盖**了 ⇒ 「固定播放」的直接机制

本脚本打桩 `setParameterValueById`，抓「谁在写 Stock1/Stock2」：
  ① 手动设 Stock2=1
  ② 播 touch_drag1
  ③ 记录所有对 Stock1/Stock2 的写入（值 + 调用栈）

判据：若写入发生在「动作曲线更新」阶段，说明是 motion 写的（源数据问题）；
      若发生在我们的 stateTick/pins，说明是前端写的。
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
PORT = int(arg("--cdp", "10034"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t1who_{PORT}")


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

    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const im=a.stage.children[0].internalModel;
      const WATCH=['Stock1','Stock2'];
      const log=[];

      /* 打桩 setParameterValueById 与 setParameterValueByIndex（两条写入路径都要覆盖） */
      const oId=c.setParameterValueById.bind(c);
      const oIx=c.setParameterValueByIndex.bind(c);
      const stackOf=()=>{ try{
        const st=String((new Error()).stack||'').split('\\n').slice(1,6)
          .map(s=>s.trim().replace(/^at\\s+/,'')).filter(Boolean);
        return st;
      }catch(e){ return []; } };

      c.setParameterValueById=function(id,v){
        if(WATCH.includes(id)) log.push({via:'byId', id:id, v:+Number(v).toFixed(3), st:stackOf()});
        return oId(id,v);
      };
      c.setParameterValueByIndex=function(i,v){
        try{ const nm=String(c._parameterIds[i]||''); 
          if(WATCH.includes(nm)) log.push({via:'byIndex', id:nm, v:+Number(v).toFixed(3), st:stackOf()});
        }catch(e){}
        return oIx(i,v);
      };

      /* 基线：播 idle 稳定 */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);

      /* 预设脱丝袜 */
      oId('Stock1',0); oId('Stock2',1);
      try{ const i1=c.getParameterIndex('Stock1');
           if(i1>=0&&c._savedParameters) c._savedParameters[i1]=0; }catch(e){}
      try{ const i2=c.getParameterIndex('Stock2');
           if(i2>=0&&c._savedParameters) c._savedParameters[i2]=1; }catch(e){}
      c.update();
      const presetVals={S1:+c.getParameterValueById('Stock1').toFixed(3),
                        S2:+c.getParameterValueById('Stock2').toFixed(3)};

      /* 播 touch_drag1，记录写入 */
      log.length=0;
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(2000);
      const during={S1:+c.getParameterValueById('Stock1').toFixed(3),
                    S2:+c.getParameterValueById('Stock2').toFixed(3)};
      await w(1500);
      const after={S1:+c.getParameterValueById('Stock1').toFixed(3),
                   S2:+c.getParameterValueById('Stock2').toFixed(3)};

      /* 恢复打桩 */
      c.setParameterValueById=oId;
      c.setParameterValueByIndex=oIx;

      return {preset:presetVals, during:during, after:after,
              writeCount:log.length, writes:log.slice(0,25),
              pins:(window.__costumePinsByModel||{})[%s]||{},
              follow:(typeof COSTUME_FOLLOW!=='undefined')?(COSTUME_FOLLOW[%s]||{}):'unavail',
              link:(typeof COSTUME_LINK!=='undefined')?(COSTUME_LINK[%s]||{}):'unavail'};
    })()""" % (json.dumps(SHIP), json.dumps(SHIP), json.dumps(SHIP)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("预设 vs 播放中 vs 播放后")
    print("=" * 90)
    print(f"  预设(脱丝袜): {json.dumps(r.get('preset'), ensure_ascii=False)}")
    print(f"  播放中      : {json.dumps(r.get('during'), ensure_ascii=False)}")
    print(f"  播放后      : {json.dumps(r.get('after'), ensure_ascii=False)}")
    print(f"\n  pins       : {json.dumps(r.get('pins'), ensure_ascii=False)}")
    print(f"  COSTUME_FOLLOW: {json.dumps(r.get('follow'), ensure_ascii=False)}")
    print(f"  COSTUME_LINK  : {json.dumps(r.get('link'), ensure_ascii=False)}")

    print(f"\n  Stock1/Stock2 被写入 **{r.get('writeCount')}** 次")
    for w_ in (r.get("writes") or []):
        print(f"\n    {w_['via']:<8} {w_['id']:<8} = {w_['v']}")
        for fr in (w_.get("st") or [])[:3]:
            print(f"       {fr[:110]}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    preset = r.get("preset") or {}
    during = r.get("during") or {}
    if preset.get("S2") == 1 and during.get("S2") == 0:
        print(f"  ❌ **确认覆盖**：预设 Stock2=1，播放中变成 {during.get('S2')}")
        if r.get("writeCount"):
            print(f"     ⇒ 有 {r['writeCount']} 次写入，见上方的调用栈")
        else:
            print(f"     ⇒ **没有任何 setter 调用** ⇒ 说明是通过 `_parameterValues` 数组直写")
            print(f"        （motion 的曲线引擎不经过 setter）⇒ 是**动作曲线**写的")
    elif preset.get("S2") == during.get("S2"):
        print(f"  ✅ 未被覆盖（Stock2 保持 {during.get('S2')}）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
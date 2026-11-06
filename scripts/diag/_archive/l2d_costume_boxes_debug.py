# -*- coding: utf-8 -*-
"""l2d_costume_boxes_debug.py — 查为什么 costumeBoxes() 找不到 TouchDrag15/16/17（只读，CDP）。

上一版实测：
  `__costumeToggle('TouchDrag15')` → **false**
  源码：`window.__costumeToggle=(id)=>{ const b=costumeBoxes().find(o=>o.id===id); return b?costumeToggle(b):false; };`

⇒ `costumeBoxes()` 里没有 id === 'TouchDrag15' 的项。
源码注释说：`costumeBoxes()` 要求 `PARAM_DRAWABLES` 里有该参数的 drawable 索引。

本脚本诊断：
  ① `costumeBoxes()` 的实际内容（id 列表、数量）
  ② `PARAM_DRAWABLES` 里有没有 Stock1/Stock2/ShoseOff
  ③ `__l2CostumeById`（另一入口）能否工作
  ④ COSTUME 表里有没有这 3 项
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
PORT = int(arg("--cdp", "10232"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_cbox_{PORT}")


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
    time.sleep(3.2)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(()=>{
      const out={};
      /* ① costumeBoxes() 实际内容 */
      try{
        const b=window.__costumeBoxes?window.__costumeBoxes():null;
        if(b){ out.boxCount=b.length;
          out.boxIds=b.map(x=>x&&x.id).slice(0,40);
          out.has15=b.some(x=>x&&x.id==='TouchDrag15');
          out.has16=b.some(x=>x&&x.id==='TouchDrag16');
          out.has17=b.some(x=>x&&x.id==='TouchDrag17');
          out.sample=b.slice(0,3).map(x=>x?{id:x.id,draw:x.draw,param:x.param}:null);
        } else out.costumeBoxes='不可用';
      }catch(e){ out.costumeBoxesErr=String(e).slice(0,120); }

      /* ② PARAM_DRAWABLES */
      try{
        const p=window.__PARAM_DRAWABLES||window.PARAM_DRAWABLES||null;
        if(p){ out.pdKeys=Object.keys(p).length;
          out.pdHas={'Stock1':!!p['Stock1'],'Stock2':!!p['Stock2'],
                     'ShoseOff':!!p['ShoseOff'],'Param352':!!p['Param352']};
          out.pdSamples=Object.keys(p).slice(0,12);
          out.stock1Val=JSON.stringify(p['Stock1']||null).slice(0,120);
        } else out.paramDrawables='不可用';
      }catch(e){ out.pdErr=String(e).slice(0,120); }

      /* ③ STOGS（STATE_TOGGLES 的运行时表） */
      try{
        const s=window.__stateTogglesInfo?window.__stateTogglesInfo():null;
        if(s){ out.stogCount=s.length;
          out.stogAll=s.map(x=>({id:x.id,trig:x.trigger,onV:x.onV,offV:x.offV})).slice(0,25);
        } else out.stogs='不可用';
      }catch(e){ out.stogsErr=String(e).slice(0,120); }

      /* ④ TOUCHAREAS 结构（为何只有 3 个区） */
      try{
        const ta=window.TOUCHAREAS||null;
        if(ta){ out.taModels=Object.keys(ta).slice(0,8);
          out.taModelCount=Object.keys(ta).length;
          const m=ta[%s];
          out.taThisModel = m?Object.keys(m).length:'无';
          out.taThisKeys = m?Object.keys(m).slice(0,20):null;
        } else out.touchareas='不可用';
      }catch(e){ out.taErr=String(e).slice(0,120); }

      /* ⑤ costumeTarget / COSTUME 表 */
      try{
        const cm=(typeof COSTUME!=='undefined')?(Object.keys(COSTUME[%s]||{})):null;
        out.costumeTable = cm?cm.slice(0,30):'COSTUME 不可见';
      }catch(e){ out.costErr=String(e).slice(0,120); }

      return out;
    })()""" % (json.dumps(SHIP), json.dumps(SHIP)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("① costumeBoxes()")
    print("=" * 90)
    if isinstance(r.get("costumeBoxes"), str):
        print(f"  {r['costumeBoxes']}")
    else:
        print(f"  总数 {r.get('boxCount')}")
        print(f"  ids: {r.get('boxIds')}")
        print(f"  含15={r.get('has15')} 含16={r.get('has16')} 含17={r.get('has17')}")
        print(f"  样例: {json.dumps(r.get('sample'), ensure_ascii=False)}")
    if r.get("costumeBoxesErr"):
        print(f"  ERR: {r['costumeBoxesErr']}")

    print("\n" + "=" * 90)
    print("② PARAM_DRAWABLES")
    print("=" * 90)
    print(f"  {json.dumps(r.get('paramDrawables') if isinstance(r.get('paramDrawables'),str) else {k: r.get(k) for k in ('pdKeys','pdHas','pdSamples','stock1Val')}, ensure_ascii=False, indent=1)[:600]}")
    if r.get("pdErr"):
        print(f"  ERR: {r['pdErr']}")

    print("\n" + "=" * 90)
    print("③ STATE_TOGGLES（运行时）")
    print("=" * 90)
    print(f"  总数 {r.get('stogCount')}")
    for x in (r.get("stogAll") or []):
        print(f"    {json.dumps(x, ensure_ascii=False)}")

    print("\n" + "=" * 90)
    print("④ TOUCHAREAS")
    print("=" * 90)
    print(f"  模型数 {r.get('taModelCount')}  样例: {r.get('taModels')}")
    print(f"  本模型的区数: {r.get('taThisModel')}")
    print(f"  本模型区列表: {r.get('taThisKeys')}")

    print("\n" + "=" * 90)
    print("⑤ COSTUME 表")
    print("=" * 90)
    print(f"  {r.get('costumeTable')}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    if isinstance(r.get("boxCount"), int) and r.get("has15") is False:
        print(f"  🔴 costumeBoxes() 里**没有** TouchDrag15/16/17（共 {r.get('boxCount')} 项）")
        print(f"     ⇒ `__costumeToggle('TouchDrag15')` 必然返回 false")
        if not (r.get("pdHas") or {}).get("Stock1"):
            print(f"     ⇒ 根因：PARAM_DRAWABLES 里**没有 Stock1** ⇒ 算不出热区框")
        print(f"     ⇒ 这就是「点丝袜开关没反应」的直接原因")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
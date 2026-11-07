# -*- coding: utf-8 -*-
"""l2d_shoe612_offscreen.py — 判定第二只鞋（drawable 612）是否落在可视区外（只读，CDP）。

§192 已证明：ShoseOff 单参数同时驱动 194/195/612（双脚联动在数据层成立）。
用户仍报「只能控制一只脚」⇒ 唯一剩下的可能：612 渲染了但**看不见**。

判据（三步，缺一不可）：
  ① 612 的顶点包围盒（V 空间）vs 画布范围（im.width/height / ppu）
  ② 612 的 opacity（>0.01 才算"画出来了"）
  ③ 与 194/195 的屏幕距离（若 612 在另一处，说明是另一只脚而非同一位置）

用法: py -3 scripts/diag/l2d_shoe612_offscreen.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9611"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_shoe612_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_shoe612_offscreen'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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

    def ev(expr, timeout=180):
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
    time.sleep(2)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const im=m&&m.internalModel, core=im&&im.coreModel;
      if(!core) return {err:'no core'};
      const ppu=im.pixelsPerUnit||1;
      const cux=im.width/ppu, cuy=im.height/ppu;   // V 空间画布尺寸（中心原点）

      const WATCH=[194,195,612,757,828];
      const info=(i)=>{
        try{
          const vp=core.getDrawableVertexPositions(i);
          if(!vp||!vp.length) return null;
          let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
          for(let k=0;k+1<vp.length;k+=2){
            if(vp[k]<x0)x0=vp[k]; if(vp[k]>x1)x1=vp[k];
            if(vp[k+1]<y0)y0=vp[k+1]; if(vp[k+1]>y1)y1=vp[k+1];
          }
          // opacity：尝试多种 API 名
          let op=null;
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            try{ if(typeof core[fn]==='function'){ op=core[fn](i); break; } }catch(e){}
          }
          try{
            if(op===null && core._model && core._model.drawables
               && core._model.drawables.opacities){
              op=core._model.drawables.opacities[i];
            }
          }catch(e){}
          // 是否在画布内
          const inCanvas = !(x1 < -cux/2 || x0 > cux/2 || y1 < -cuy/2 || y0 > cuy/2);
          return {box:[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)],
                  op:(op===null?null:+Number(op).toFixed(3)), inCanvas:inCanvas};
        }catch(e){ return {err:String(e)}; }
      };

      const out={};
      for(const i of WATCH) out[i]=info(i);

      // 分别在三档下看 612
      const ix=core.getParameterIndex('ShoseOff');
      const per={};
      if(ix>=0){
        for(const v of [core.getParameterMinimumValue(ix),
                        core.getParameterDefaultValue(ix),
                        core.getParameterMaximumValue(ix)]){
          core.setParameterValueById('ShoseOff', v); core.update();
          per['v'+v]={d612:info(612), d194:info(194), d195:info(195)};
        }
        try{ core.setParameterValueById('ShoseOff', core.getParameterDefaultValue(ix)); core.update(); }catch(e){}
      }
      return {canvas:{cux:+cux.toFixed(2), cuy:+cuy.toFixed(2)}, ppu:ppu,
              base:out, tristate:per};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    cv = r.get("canvas") or {}
    print(f"画布（V 空间）: {cv.get('cux')} x {cv.get('cuy')}   ppu={r.get('ppu')}")
    print("\n" + "=" * 80)
    print("默认档下各 drawable 的包围盒 / 不透明度 / 是否在画布内")
    print("=" * 80)
    for i, d in (r.get("base") or {}).items():
        if not d or d.get("err"):
            print(f"  {i}: {d}")
            continue
        print(f"  drawable {i:<5} box={d.get('box')}  opacity={d.get('op')}  在画布内={d.get('inCanvas')}")

    print("\n" + "=" * 80)
    print("三档下第二只鞋（612）的表现")
    print("=" * 80)
    for k, v in (r.get("tristate") or {}).items():
        d = (v or {}).get("d612") or {}
        print(f"  ShoseOff={k:<6} box={d.get('box')} opacity={d.get('op')} 在画布内={d.get('inCanvas')}")

    print("\n" + "=" * 80)
    print("判定")
    print("=" * 80)
    d612 = (r.get("base") or {}).get("612") or {}
    if d612.get("inCanvas") is False:
        print("  ⚠️ 612 的包围盒**完全在画布外** ⇒ 第二只鞋看不见 = 「只能控制一只脚」的解释")
    elif d612.get("op") is not None and d612.get("op", 1) <= 0.01:
        print(f"  ⚠️ 612 的 opacity={d612.get('op')} ⇒ 被隐藏")
    else:
        print("  ✅ 612 在画布内且有透明度 ⇒ 应该看得见；若用户仍看不到，需查遮罩")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

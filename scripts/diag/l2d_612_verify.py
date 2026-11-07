# -*- coding: utf-8 -*-
"""l2d_612_verify.py — 复核 Param352 是否真能让 612 可见（只读，CDP）。

冲突点：
  · l2d_find_612_opacity.py 扫全部参数，报 Param352: 0→1（能让 612 可见）
  · l2d_costume_link_probe.py 联动把 Param352 设成 1 后，612 opacity 仍为 0

两者矛盾，必须查清。可能原因：
  A1 find 脚本扫完后还原了 Param352，还原动作本身干扰了结果
  B1 612 的可见性还依赖别的参数（组合条件）
  C1 opacity 的读取 API 不稳定（不同调用返回不同值）
  D1 612 在 Param352=1 时需要 **update 两次** 才生效

本脚本做**逐步隔离**：只改 Param352，多次 update，每次读 opacity 与顶点。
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
PORT = int(arg("--cdp", "9644"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_v612_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_612_verify'):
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
      const im=m&&m.internalModel, core=im&&im.internalModel?im.internalModel.coreModel:im.coreModel;
      if(!core) return {err:'no core'};

      // opacity 的多种读法，全部列出（避免 API 名猜错导致假值）
      const OP=(i)=>{
        const out={};
        try{ if(typeof core.getDrawableOpacity==='function') out.a=+Number(core.getDrawableOpacity(i)).toFixed(3); }catch(e){ out.aErr=String(e).slice(0,40); }
        try{ if(typeof core.getDrawableOpacityByIndex==='function') out.b=+Number(core.getDrawableOpacityByIndex(i)).toFixed(3); }catch(e){ out.bErr=String(e).slice(0,40); }
        try{
          const dd=core._model&&core._model.drawables;
          if(dd&&dd.opacities) out.c=+Number(dd.opacities[i]).toFixed(3);
        }catch(e){}
        try{
          const dd=core._model&&core._model.drawables;
          if(dd&&dd._opacities) out.d=+Number(dd._opacities[i]).toFixed(3);
        }catch(e){}
        return out;
      };
      const VP=(i)=>{ try{ const v=core.getDrawableVertexPositions(i);
        return v&&v.length?[+v[0].toFixed(2),+v[1].toFixed(2)]:null; }catch(e){ return null; } };

      const RD=p=>{ try{ return +core.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      const snap=(tag)=>({tag:tag, op612:OP(612), vp612:VP(612), op194:OP(194),
                          vp194:VP(194), p352:RD('Param352'), p233:RD('Param233'),
                          shose:RD('ShoseOff')});

      const seq=[];
      seq.push(snap('初始'));

      // 只改 Param352 = 1，多次 update
      core.setParameterValueById('Param352', 1);
      for(let k=1;k<=3;k++){ core.update(); seq.push(snap('P352=1 update x'+k)); }

      // 再改 ShoseOff = 1
      core.setParameterValueById('ShoseOff', 1);
      for(let k=1;k<=2;k++){ core.update(); seq.push(snap('+ShoseOff=1 update x'+k)); }

      // 再改 Param233 = 1
      core.setParameterValueById('Param233', 1);
      for(let k=1;k<=2;k++){ core.update(); seq.push(snap('+P233=1 update x'+k)); }

      return {seq:seq};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 100)
    print("逐步隔离：每次只改一个参数，观察 612 的 opacity 与顶点")
    print("=" * 100)
    for s in r.get("seq") or []:
        print(f"\n  [{s['tag']}]  P352={s.get('p352')} P233={s.get('p233')} Shose={s.get('shose')}")
        print(f"     612 opacity 读法: {json.dumps(s.get('op612'), ensure_ascii=False)}")
        print(f"     612 顶点: {s.get('vp612')}")
        print(f"     194 opacity 读法: {json.dumps(s.get('op194'), ensure_ascii=False)}")
        print(f"     194 顶点: {s.get('vp194')}")

    print("\n" + "=" * 100)
    print("判定")
    print("=" * 100)
    seq = r.get("seq") or []
    if seq:
        first = seq[0].get("op612") or {}
        last = seq[-1].get("op612") or {}
        print(f"  612 opacity 各读法: 初始 {first} → 最终 {last}")
        anypos = any((isinstance(v, (int, float)) and v > 0.01)
                     for v in (last or {}).values())
        if anypos:
            print("  ✅ Param352=1 后 612 确实可见")
        else:
            print("  ⚠️ 所有读法都显示 612 opacity=0")
            print("     ⇒ 要么 612 的可见性不由 opacity 决定（走遮罩/绘制顺序），")
            print("        要么 find 脚本那次 0→1 是**误报**（还原动作造成的假信号）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""l2d_real_pointer_probe.py — 走**真实 pointermove 路径**验证三层跟随（只读，CDP）。

为什么需要这个探针：
  上一轮的 l2d_look3_probe.py 直接改 `window.__eyeT`，**绕过了产品路径**
  `wrap.addEventListener('pointermove', ...)`，因此是假绿灯 ——
  即使真实鼠标路径被 `if(!OPT.eye) return` 挡掉，它也报"生效"。

本探针用 CDP 的 Input.dispatchMouseEvent 派发**真实鼠标移动**，再看参数变化。
判据：
  ① OPT.eye 的当前值（含 localStorage 里的旧值）
  ② 真实 pointermove 后 eyeT 是否更新（若不更新 ⇒ 被 OPT.eye 挡了）
  ③ 真实 pointermove 后三层参数是否变化

用法: py -3 scripts/diag/l2d_real_pointer_probe.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9544"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_realptr_{PORT}")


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

    def rpc(method, params, timeout=60):
        _id[0] += 1
        mid = _id[0]
        ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def ev(expr, timeout=60):
        r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                     "returnByValue": True, "timeout": timeout * 1000})
        if r is None:
            return {"err": "no result"}
        if "exceptionDetails" in r:
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
        return r.get("result", {}).get("value")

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

    # ① OPT.eye 与 localStorage
    p1 = ev("""(()=>{
      let ls=null;
      try{ ls=JSON.parse(localStorage.getItem('l2opt')||localStorage.getItem('dsh_l2_opt')||'{}'); }catch(e){}
      // 找所有可能的 OPT_KEY
      const keys={}; for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i);
        if(/opt/i.test(k)) keys[k]=localStorage.getItem(k); }
      return {optEye:(typeof OPT!=='undefined')?OPT.eye:'undef',
              optGameMode:(typeof OPT!=='undefined')?OPT.gameMode:'undef',
              lsKeys:keys};
    })()""")
    print("① 开关状态:", json.dumps(p1, ensure_ascii=False)[:400])

    # ② 真实鼠标移动 → eyeT 是否更新
    print("\n② 派发真实鼠标移动（CDP Input.dispatchMouseEvent）")
    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")
    print("   画布框:", json.dumps(box, ensure_ascii=False))
    if not isinstance(box, dict):
        print("   !! 拿不到画布框")
        ws.close()
        return 2

    before = ev("(()=>{const t=window.__eyeT; return t?{x:t.x,y:t.y}:null;})()")
    print("   移动前 eyeT:", json.dumps(before, ensure_ascii=False))

    # 先移到中心，再移到右上角
    cx = box["x"] + box["w"] / 2
    cy = box["y"] + box["h"] / 2
    tx = box["x"] + box["w"] * 0.85
    ty = box["y"] + box["h"] * 0.15
    for (mx, my) in [(cx, cy), (tx, ty), (tx, ty)]:
        rpc("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": mx, "y": my,
                                         "button": "none", "buttons": 0})
        time.sleep(0.25)

    after = ev("(()=>{const t=window.__eyeT; return t?{x:+t.x.toFixed(4),y:+t.y.toFixed(4)}:null;})()")
    print("   移动后 eyeT:", json.dumps(after, ensure_ascii=False))

    # ③ 三层参数是否变化
    time.sleep(0.5)
    p3 = ev("""(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const P=['ParamAngleX','ParamAngleY','ParamBodyAngleX','ParamBodyAngleY',
               'ParamEyeBallX','ParamEyeBallY'];
      const o={}; for(const p of P){ try{ o[p]=+core.getParameterValueById(p).toFixed(3); }catch(e){ o[p]=null; } }
      return o;
    })()""")
    print("   三层参数当前值:", json.dumps(p3, ensure_ascii=False))

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    eye_on = isinstance(p1, dict) and p1.get("optEye") is True
    eyeT_moved = (isinstance(before, dict) and isinstance(after, dict)
                  and (abs(after.get("x", 0) - before.get("x", 0)) > 1e-3
                       or abs(after.get("y", 0) - before.get("y", 0)) > 1e-3))
    print(f"  OPT.eye = {p1.get('optEye') if isinstance(p1, dict) else '?'}"
          f"  ⇒ {'✅ 开启' if eye_on else '❌ 关闭（真实路径被挡）'}")
    print(f"  真实 pointermove 后 eyeT 变化 = {eyeT_moved}"
          f"  ⇒ {'✅ 产品路径通' if eyeT_moved else '❌ 产品路径不通'}")
    if isinstance(p3, dict):
        vals = [v for v in p3.values() if v is not None]
        nonzero = [v for v in vals if abs(v) > 1e-6]
        print(f"  三层参数非零个数 = {len(nonzero)}/{len(vals)}")
    if eye_on and eyeT_moved:
        print("\n✅ 真实鼠标路径可用 —— 若用户仍看不到，是其它层（缓存/开关未刷新）")
    else:
        print("\n❌ 真实鼠标路径被挡 —— 这就是用户「看不到跟随」的直接原因")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

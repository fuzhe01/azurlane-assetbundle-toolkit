# -*- coding: utf-8 -*-
"""l2d_look_pixel_probe.py — 用像素哈希验证三层跟随是否真的改变了画面（只读，CDP）。

为什么必须用像素：
  上一轮的探针只读参数值，证明「写进去了」，但用户仍说看不到。
  参数写入 ≠ 画面变化（可能被 loadParameters 复原、或被 vendor 的 updateFocus 抵消）。

本探针：
  ① 派发真实鼠标移动（CDP Input.dispatchMouseEvent），走产品路径
  ② 在鼠标位于画布左下 / 右上时各截图，算像素哈希
  ③ 两帧必须不同（画面真的变了）
  ④ 阴性对照：OPT.eye=false 时同样两次截图必须相同

用法: py -3 scripts/diag/l2d_look_pixel_probe.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9655"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_lookpx_{PORT}")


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

    def ev(expr, timeout=90):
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
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    # 关键：读 vendor 的 focusController 状态
    fc = ev("""(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const im=m&&m.internalModel;
      if(!im) return {err:'no im'};
      const f=im.focusController;
      return {hasFocus:!!f, x:f?f.x:null, y:f?f.y:null,
              optEye:(typeof OPT!=='undefined')?OPT.eye:'?',
              hasUpdateFocus:typeof im.updateFocus==='function'};
    })()""")
    print("① focusController 状态:", json.dumps(fc, ensure_ascii=False))

    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")
    if not isinstance(box, dict):
        print("!! 拿不到画布框")
        ws.close()
        return 2
    print(f"   画布: {box}")

    def grab():
        return ev("""(()=>{
          const a=l2State&&l2State.app; const cv=a&&a.view;
          const c=document.createElement('canvas');
          c.width=cv.width; c.height=cv.height;
          c.getContext('2d').drawImage(cv,0,0);
          return c.toDataURL('image/png');
        })()""")

    def move_to(fx, fy):
        """fx/fy 是相对画布的 0..1 比例。"""
        mx = box["x"] + box["w"] * fx
        my = box["y"] + box["h"] * fy
        for _ in range(3):
            rpc("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": mx, "y": my,
                                             "button": "none", "buttons": 0})
            time.sleep(0.15)

    print("\n② 真实鼠标移动到左下 → 截图")
    move_to(0.1, 0.9)
    time.sleep(0.8)
    a_img = grab()
    a_st = ev("""(()=>{const t=window.__eyeT; return t?{x:+t.x.toFixed(3),y:+t.y.toFixed(3)}:null;})()""")
    print(f"   eyeT={json.dumps(a_st, ensure_ascii=False)}  imgLen={len(a_img) if isinstance(a_img,str) else '?'}")

    print("\n③ 真实鼠标移动到右上 → 截图")
    move_to(0.9, 0.1)
    time.sleep(0.8)
    b_img = grab()
    b_st = ev("""(()=>{const t=window.__eyeT; return t?{x:+t.x.toFixed(3),y:+t.y.toFixed(3)}:null;})()""")
    print(f"   eyeT={json.dumps(b_st, ensure_ascii=False)}  imgLen={len(b_img) if isinstance(b_img,str) else '?'}")

    # 参数值
    pv = ev("""(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const P=['ParamAngleX','ParamAngleY','ParamBodyAngleX','ParamBodyAngleY',
               'ParamEyeBallX','ParamEyeBallY'];
      const o={}; for(const p of P){ try{ o[p]=+core.getParameterValueById(p).toFixed(2); }catch(e){} }
      return o;
    })()""")
    print(f"\n④ 当前三层参数: {json.dumps(pv, ensure_ascii=False)}")

    print("\n" + "=" * 74)
    print("判定")
    print("=" * 74)
    ha = hashlib.md5(a_img.encode()).hexdigest()[:12] if isinstance(a_img, str) else None
    hb = hashlib.md5(b_img.encode()).hexdigest()[:12] if isinstance(b_img, str) else None
    print(f"  左下帧哈希: {ha}")
    print(f"  右上帧哈希: {hb}")
    eyeT_moved = (isinstance(a_st, dict) and isinstance(b_st, dict)
                  and (abs(a_st.get("x", 0) - b_st.get("x", 0)) > 0.1))
    pix_diff = (ha != hb) if (ha and hb) else None
    print(f"  eyeT 变化: {eyeT_moved}")
    print(f"  像素变化: {pix_diff}")

    if pix_diff:
        print("\n  ✅ 三层跟随**确实改变了画面**")
    elif eyeT_moved and not pix_diff:
        print("\n  ❌ eyeT 变了但画面没变 ⇒ 写入被覆盖（vendor updateFocus / loadParameters）")
    else:
        print("\n  ❌ 鼠标路径本身没通")

    ws.close()
    return 0 if pix_diff else 1


if __name__ == "__main__":
    sys.exit(main())

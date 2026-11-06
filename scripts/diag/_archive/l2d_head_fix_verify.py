# -*- coding: utf-8 -*-
"""l2d_head_fix_verify.py — 验证 head/body/special 派发修正（只读，CDP）。

修复内容：点击 `TouchHead` 时，若无 ACTION_MAP 条目，按 Cubism 命名约定
直连 `touch_head`（且必须在 groups 里真实存在）。

本脚本用产品真实路径验证：
  ① 读 `groups` 确认 touch_head/body/special 都在
  ② 对每个区名的中心点调产品自己的 `__L2_HIT`，看返回区名
  ③ 模拟点击（走 `__L2_SCREENOF` 找屏幕点 + 真实 pointerdown）太重，
     改为直接验证「派发前会选中哪个 group」——用产品暴露的 actionFor + 命名约定
  ④ 最终判据：读当前播放的组，确认点击 head 后是 touch_head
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11500
PROFILE = os.path.join(ROOT, ".diag", f"chrome_headfx_{PORT}")


def main():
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
        print("!! 无 CDP")
        return 2

    _id = [0]

    def ev(expr, timeout=400):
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

    # ① groups 是否含三个标准组
    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      let groups=[];
      try{ groups=im.motionManager.groups||[]; }catch(e){}
      if(!groups.length){
        try{ const ms=im.motionManager.motionGroups; groups=Object.keys(ms||{}); }catch(e){}
      }
      const want=['touch_head','touch_body','touch_special'];
      const found={};
      for(const w of want) found[w]=groups.find(x=>String(x).toLowerCase()===w)||null;
      return {groupCount:groups.length, found:found,
              hasAny:want.filter(w=>found[w])};
    })()""")
    print("=" * 84)
    print("① 模型动作组里有 touch_head/body/special 吗")
    print("=" * 84)
    print(f"  动作组总数: {r.get('groupCount')}")
    for k, v in (r.get("found") or {}).items():
        print(f"  {k:<16} {'✅ ' + str(v) if v else '❌ 不存在'}")

    # ② 用产品路径找屏幕点并真实点击
    print("\n" + "=" * 84)
    print("② 真实点击验证（走 __L2_SCREENOF 定位 + 页面 pointerdown）")
    print("=" * 84)

    # 先回 idle（否则页面停在 login，点击可能被门控挡住）
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.4)
    st0 = ev("""(()=>{ const a=l2State&&l2State.app;
      return (a.stage.children[0].internalModel.motionManager.state.currentGroup)||null; })()""")
    print(f"  起始动作组: {st0}")

    for area in ("TouchHead", "TouchBody", "TouchSpecial"):
        r2 = ev("""(()=>{
          const scr=window.__L2_SCREENOF?window.__L2_SCREENOF(%s):null;
          return scr;
        })()""" % json.dumps(area))
        if not r2 or not isinstance(r2, dict):
            print(f"  {area:<16} 找不到屏幕点: {r2}")
            continue
        x, y = r2.get("cx"), r2.get("cy")
        print(f"\n  {area:<16} 屏幕点 ≈ ({x}, {y})")
        # 用产品真实路径：dispatchEvent(pointerdown) 在 wrap 上
        # ⚠️ 必须补齐 button/pointerId/pointerType/isPrimary —— 产品 onDown 判 `e.button!==0`
        #    且 PointerEvent 构造时缺省 button=0 但某些浏览器会丢；一次补全免得假红。
        r3 = ev("""(async()=>{
          const w=ms=>new Promise(r=>setTimeout(r,ms));
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          const cv=document.querySelector('canvas');
          if(!cv) return {err:'无 canvas'};
          const wrap=cv.parentElement||cv;
          const before=(im.motionManager.state&&im.motionManager.state.currentGroup)||null;
          const x=%s, y=%s;
          const mk=(type)=>new PointerEvent(type,{clientX:x,clientY:y,bubbles:true,
            cancelable:true,pointerId:1,pointerType:'touch',isPrimary:true,button:0,buttons:1});
          wrap.dispatchEvent(mk('pointerdown'));
          await w(140);
          wrap.dispatchEvent(new PointerEvent('pointerup',{clientX:x,clientY:y,bubbles:true,
            cancelable:true,pointerId:1,pointerType:'touch',isPrimary:true,button:0,buttons:0}));
          await w(1400);
          const after=(im.motionManager.state&&im.motionManager.state.currentGroup)||null;
          /* 同时读一下命中判定，确认点中了哪个区 */
          let hitName=null, hitAll=null;
          try{ hitName=window.__L2_HIT?window.__L2_HIT(x,y):null; }catch(e){}
          try{ hitAll=window.__L2_HITALL?window.__L2_HITALL(x,y):null; }catch(e){}
          return {before:before, after:after, x:x, y:y, hitName:hitName, hitAll:hitAll};
        })()""" % (x, y))
        if isinstance(r3, dict) and not r3.get("err"):
            print(f"    命中判定: hit={r3.get('hitName')}  all={r3.get('hitAll')}")
            print(f"    点击前={r3.get('before')}  点击后={r3.get('after')}")
            want = {"TouchHead": "touch_head", "TouchBody": "touch_body",
                    "TouchSpecial": "touch_special"}[area]
            got = str(r3.get("after") or "")
            ok = got.lower() == want
            print(f"    {'✅ 正确' if ok else '🔴 错误'}：期望 {want}，实际 {got}")
        else:
            print(f"    !! {r3}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
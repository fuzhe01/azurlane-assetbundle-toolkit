# -*- coding: utf-8 -*-
"""l2d_costume_probe2.py — 确认 COSTUME / PARAM_DRAWABLES 在页面里能否取到（只读，CDP）。

背景：8777 已改为服务本仓库（`ensure_server_l2d.py` 分叉判据 PASS，7/7 字节一致），
6 个关键 JSON 页内 fetch 全 200。但 `typeof COSTUME` 仍报 undefined。

三种可能：
  H1 暴露方式不对（`Object.defineProperty` 的 getter 在某个作用域没生效）
  H2 异步加载未完成时读（`loadCostumeMap()` 是 promise）
  H3 该变量只在 renderLive2D 内部可见，不是全局

判据：直接读 `window.COSTUME`、`window.PARAM_DRAWABLES`，
并调 `loadCostumeMap()` 拿返回值对照。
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

PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10400
PROFILE = os.path.join(ROOT, ".diag", f"chrome_costprobe_{PORT}")
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"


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
        print("!! 连不上 CDP（没有 gallery_v2 标签）")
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

    r = ev("""(async()=>{
      const out={};
      const desc=(v)=>{
        if(v===undefined) return 'undefined';
        if(v===null) return 'null';
        if(Array.isArray(v)) return 'array['+v.length+']';
        if(typeof v==='object') return 'object{'+Object.keys(v).length+'}';
        return typeof v;
      };
      /* ① window 上的直读 */
      try{ out.winCOSTUME = desc(window.COSTUME); }catch(e){ out.winCOSTUME='ERR'; }
      try{ out.winPD = desc(window.PARAM_DRAWABLES); }catch(e){ out.winPD='ERR'; }
      try{ out.winTouch = desc(window.TOUCHAREAS); }catch(e){ out.winTouch='ERR'; }
      try{ out.winMeta = desc(window.__L2D_META||window.L2D_META); }catch(e){ out.winMeta='ERR'; }

      /* ② 枚举所有暴露的全局入口 */
      const keys=[];
      for(const k of Object.keys(window)){
        if(/COSTUME|PARAM_DRAW|TOUCHAREAS|L2D_META|MOTION_CURVES/i.test(k)) keys.push(k);
      }
      out.globals = keys.slice(0,20);

      /* ③ 调 loader 拿返回值（这是权威答案） */
      try{
        if(typeof loadCostumeMap==='function'){
          const m=await loadCostumeMap();
          out.loaderCostume = desc(m);
          const sub=m && m['%s'];
          out.loaderSub = sub? (Array.isArray(sub)?('array['+sub.length+']'):desc(sub)) : '无 ougen_8';
          out.loaderSubIds = Array.isArray(sub)?sub.map(x=>x&&x.id).slice(0,20):null;
        } else out.loaderCostume='loadCostumeMap 不可见';
      }catch(e){ out.loaderCostume='ERR '+String(e).slice(0,60); }

      /* ④ 页面渲染后 window.COSTUME 是否变成对象 */
      try{ out.winCOSTUME_after = desc(window.COSTUME); }catch(e){}

      /* ⑤ costumeBoxes 现在能算出来吗 */
      try{
        if(typeof window.__costumeBoxes==='function'){
          const b=window.__costumeBoxes();
          out.boxCount=b.length;
          out.boxIds=b.map(x=>x&&x.id).slice(0,20);
          out.boxHasSilk=b.map(x=>x&&x.id).filter(x=>['Stock1','Stock2','ShoseOff'].includes(x));
        } else out.boxCount='不可用';
      }catch(e){ out.boxCount='ERR '+String(e).slice(0,60); }

      return out;
    })()""" % "ougen_8")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 84)
    print("读取结果")
    print("=" * 84)
    for k in ("winCOSTUME", "winPD", "winTouch", "winMeta",
              "loaderCostume", "loaderSub", "winCOSTUME_after", "boxCount", "boxHasSilk"):
        print(f"  {k:<22} {json.dumps(r.get(k), ensure_ascii=False)[:200]}")
    print(f"\n  相关全局键: {r.get('globals')}")
    print(f"  loader 拿到 ougen_8 的 ids: {json.dumps(r.get('loaderSubIds'), ensure_ascii=False)[:260]}")
    print(f"  costumeBoxes ids: {json.dumps(r.get('boxIds'), ensure_ascii=False)[:260]}")

    print("\n" + "=" * 84)
    print("判定")
    print("=" * 84)
    if isinstance(r.get("loaderSub"), str) and "array" in str(r.get("loaderSub")):
        print("  ✅ loadCostumeMap() 能拿到 ougen_8 的数组 ⇒ 数据没问题")
        if r.get("winCOSTUME") in ("undefined", "null"):
            print("  ⚠️ 但 window.COSTUME 取不到 ⇒ **暴露/时机问题**，不是数据问题")
            print("     ⇒ 验收脚本 `l2d_param_retain_verify.py` 读 window.COSTUME 会拿到空")
            print("     ⇒ 该改的是**读取方式**（改调 loadCostumeMap 或读其他入口）")
    elif torch_ok := (r.get("boxCount") not in (None, "不可用")):
        print(f"  ✅ costumeBoxes 可用，{r.get('boxCount')} 项")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
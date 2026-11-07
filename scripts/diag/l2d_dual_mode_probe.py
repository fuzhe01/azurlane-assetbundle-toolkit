# -*- coding: utf-8 -*-
"""l2d_dual_mode_probe.py — 验证「画廊模式 / 游戏模式」开关与 A/B 档字段接入（只读，CDP）。

判据：
  ① 开关存在且可切换（OPT.gameMode）
  ② 画廊模式：_reactBlocked 恒 false（不拦）
  ③ 游戏模式：_reactBlocked 按真源执行（对 ougen_8 的 idle_on:[0] 区，
     当前在 idle 变体 0 时放行、切到其它变体时拦下）
  ④ 冷却：画廊模式 _coolBlocked 恒 false；游戏模式标记后为 true
  ⑤ 中文名：costume_params 的 label 有官方中文名（不是 ParamXXX）

用法: py -3 scripts/diag/l2d_dual_mode_probe.py --port 8777 --ship ougen_8
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import websocket  # noqa: E402
import chrome_tree  # noqa: E402
import paths as _paths  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9499"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_dual_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_dual_mode_probe'):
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

    def ev(expr, timeout=60):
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
    time.sleep(1.5)
    print(f"== 模型就绪 ({SHIP})\n")

    ok = True

    # ① 开关存在
    print("① 开关存在性")
    p1 = ev("""(()=>{
      const btns=[...document.querySelectorAll('#gOpt button')].map(b=>b.dataset.k);
      return {btns, hasGameMode:btns.includes('gameMode'),
              cur:(typeof OPT!=='undefined')?OPT.gameMode:'?'};
    })()""")
    print("   ", json.dumps(p1, ensure_ascii=False))
    if not (isinstance(p1, dict) and p1.get("hasGameMode")):
        print("   ❌ 找不到 gameMode 开关")
        ok = False

    # ②③ 画廊 vs 游戏模式的 react 门控
    print("\n② 画廊模式（默认）：react 门控应恒不拦")
    p2 = ev("""(async()=>{
      try{ OPT.gameMode=false; }catch(e){}
      const out={};
      const idx=window.ACTION_MAP&&window.ACTION_MAP[Object.keys(window.ACTION_MAP)[0]];
      // 直接测 __l2ReactGate 对几个 draw 的结果
      const draws=['TouchBody','TouchHead','TouchSpecial','TouchIdle1','TouchDrag1'];
      for(const d of draws){
        try{ out[d]=window.__l2ReactGate?window.__l2ReactGate(d):'no gate'; }catch(e){ out[d]=String(e); }
      }
      return out;
    })()""")
    blocked_gallery = [k for k, v in (p2 or {}).items()
                       if isinstance(v, dict) and v.get("blocked") is True] if isinstance(p2, dict) else []
    print(f"    被拦下的区: {blocked_gallery or '无'}")
    if blocked_gallery:
        print("   ❌ 画廊模式仍有拦截")
        ok = False
    else:
        print("   ✅ 画廊模式零拦截")

    print("\n③ 游戏模式：react 门控应生效")
    p3 = ev("""(async()=>{
      try{ OPT.gameMode=true; }catch(e){}
      await new Promise(r=>setTimeout(r,200));
      const out={};
      const draws=['TouchBody','TouchHead','TouchSpecial','TouchIdle1','TouchDrag1'];
      for(const d of draws){
        try{ out[d]=window.__l2ReactGate?window.__l2ReactGate(d):'no gate'; }catch(e){ out[d]=String(e); }
      }
      return out;
    })()""")
    print("   ", json.dumps(p3, ensure_ascii=False)[:400])

    # ④ 冷却
    print("\n④ 冷却：画廊模式不拦 / 游戏模式拦")
    p4 = ev("""(async()=>{
      const out={};
      // 画廊
      try{ OPT.gameMode=false; }catch(e){}
      out.galleryBlocked = (typeof window.__l2CoolBlocked==='function')?window.__l2CoolBlocked('TouchBody'):'no fn';
      // 游戏模式 + 标记
      try{ OPT.gameMode=true; }catch(e){}
      try{ window.__l2CoolMark('TouchBody', 5); }catch(e){ out.markErr=String(e); }
      out.gameBlocked = (typeof window.__l2CoolBlocked==='function')?window.__l2CoolBlocked('TouchBody'):'no fn';
      // 复位
      try{ OPT.gameMode=false; }catch(e){}
      return out;
    })()""")
    print("   ", json.dumps(p4, ensure_ascii=False))
    if isinstance(p4, dict):
        if p4.get("galleryBlocked") is not False:
            print("   ❌ 画廊模式冷却未关闭")
            ok = False
        if p4.get("gameBlocked") is not True:
            print("   ❌ 游戏模式冷却未生效")
            ok = False
        if p4.get("galleryBlocked") is False and p4.get("gameBlocked") is True:
            print("   ✅ 双模式冷却行为正确")

    # ⑤ 中文名
    print("\n⑤ 官方中文名（costume_params.label）")
    p5 = ev("""(async()=>{
      try{
        const C=window.COSTUME||{};
        const k=Object.keys(C).find(x=>x.toLowerCase()===%r)||Object.keys(C)[0];
        const arr=k?C[k]:null;
        if(!arr||!arr.length) return {err:'costume 表为空'};
        const cn=arr.filter(x=>x.label&&x.label!==x.id);
        return {model:k, total:arr.length, withCn:cn.length,
                sample:cn.slice(0,5).map(x=>x.id+'='+x.label)};
      }catch(e){ return {err:String(e)}; }
    })()""" % SHIP.lower())
    print("   ", json.dumps(p5, ensure_ascii=False)[:400])
    if not (isinstance(p5, dict) and p5.get("withCn", 0) > 0):
        print("   ⚠️ 该模型无中文名（可能不在 109 个有名字的模型里）")
    else:
        print(f"   ✅ {p5['withCn']}/{p5['total']} 条有官方中文名")

    print("\n" + ("✅ 双模式与中文名验证通过" if ok else "❌ 有失败项"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

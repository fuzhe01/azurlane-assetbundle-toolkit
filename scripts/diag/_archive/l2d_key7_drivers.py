# -*- coding: utf-8 -*-
"""l2d_key7_drivers.py — 只输出「谁驱动 Part136 丝袜大腿 / Part137 全光腿」（只读，CDP）。

已确认（l2d_stock_effect.py，停 ticker 单变量）：
  Stock2 0→1 变化 0 件   ⇒ **Stock2 是无效参数**
  Stock1 0→1 变化 12 件（Part40 右腿 / Part42 左腿）
  Param500 0→1 变化 15 件（含 d733 全丝袜 / d735 无丝袜 / d737 脱鞋）

本脚本只回答一个问题：
  Part136 丝袜大腿 [562,563,564,568] 和 Part137 全光腿 [569,570,571]
  到底有没有参数能驱动？若有，是哪些？

输出精简（不打印全数组，避免刷屏）：
  仅打印「该参数的哪个取值能让目标件 opacity 变化」。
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

THIGH = [562, 563, 564, 568]
BARE = [569, 570, 571]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10188"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_key7_{PORT}")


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

    def ev(expr, timeout=900):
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

    # 停 ticker，idle 态
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.6)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];
      const THIGH=__THIGH__, BARE=__BARE__;
      const ALL=THIGH.concat(BARE);

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opAll=()=>ALL.map(i=>OP(i));

      /* 基线快照 */
      const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
      const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                          c.update(); };
      restore();
      const baseOps=opAll();

      const hits=[];
      for(let p=0;p<N;p++){
        const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
        const dv=c.getParameterDefaultValue(p);
        const cur=baseVals[p];
        /* 逐个试 3 个候选值：min / max / default（避开当前值） */
        const cands=[lo,hi,dv].filter(x=>Math.abs(x-cur)>1e-6);
        for(const target of cands){
          restore();
          c.setParameterValueByIndex(p, target);
          c.update();
          const ops=opAll();
          let ch=0; const det=[];
          for(let k=0;k<ALL.length;k++){
            const b=baseOps[k], o=ops[k];
            if(b===null||o===null) continue;
            if(Math.abs(b-o)>0.03){ ch++; det.push({d:ALL[k], from:b, to:o}); }
          }
          if(ch>0){
            hits.push({pid:String(ids[p]), idx:p, val:+target.toFixed(3),
                       changed:ch, det:det.slice(0,7)});
          }
        }
      }
      restore();
      return {N:N, ALL:ALL, baseOps:baseOps, hitCount:hits.length, hits:hits.slice(0,30)};
    })()""".replace("__THIGH__", json.dumps(THIGH)).replace("__BARE__", json.dumps(BARE)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 88)
    print("目标件（Part136 丝袜大腿 / Part137 全光腿）")
    print("=" * 88)
    print(f"  drawable: 丝袜大腿={THIGH}  全光腿={BARE}")
    print(f"  当前 idle 态 opacity: {r.get('baseOps')}")

    print("\n" + "=" * 88)
    print("谁能驱动它们")
    print("=" * 88)
    if not r.get("hitCount"):
        print("  🔴 **没有任何参数的任何取值能改变这 7 个件**")
        print("     ⇒ 它们在 ougen_8 里是**死件**（模型有但游戏不用）")
        print("     ⇒ 用户说的「丝袜大腿」不是这两个部件")
    else:
        print(f"  命中 {r.get('hitCount')} 个 (参数,取值) 组合：")
        for h in (r.get("hits") or []):
            print(f"\n    {h['pid']:<16}(idx={h['idx']:<4}) = {h['val']:<8} 改变 {h['changed']} 件")
            for d in (h.get("det") or []):
                kind = "丝袜大腿" if d["d"] in THIGH else "全光腿"
                print(f"        d{d['d']:<5} ({kind}) {d['from']} → {d['to']}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 88)
    print("汇总：本轮关于丝袜的硬事实")
    print("=" * 88)
    print("  1. Stock2【全丝袜off】 0→1 变化 **0 件** ⇒ **无效参数**")
    print("  2. Stock1【屁股丝袜on】 0→1 变化 12 件（Part40 右腿 / Part42 左腿）")
    print("  3. Param500【丝袜避让】 0→1 变化 15 件（d733 全丝袜 / d735 无丝袜 / d737 脱鞋 + 腿件）")
    print("  4. Part136 丝袜大腿 / Part137 全光腿：" +
          ("**无任何参数可驱动**" if not r.get("hitCount") else f"{r.get('hitCount')} 个可驱动"))

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
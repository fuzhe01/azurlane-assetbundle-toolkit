# -*- coding: utf-8 -*-
"""l2d_silk_key_parts.py — 只看用户说的关键件：丝袜大腿(Part136) / 全丝袜(Part264) / 无丝袜(Part266)

上一版发现的探针缺陷（已记录）：
  停 ticker 后 `COSTUME_FOLLOW`（stateTick）不再运行 ⇒ `Param500` 不会跟随 `Stock2`
  ⇒ idle 组测出「0 件变化」，是**假阴性**

本版修正：停 ticker 后，**手动执行一次 follow 语义**（Param500 <- Stock2），
等价于 ticker 运行时的状态。

然后只看用户真正关心的件：
  Part136 丝袜大腿 [562,563,564,568]
  Part264 全丝袜   [733]
  Part266 无丝袜   [735]
  Part137 全光腿   [569,570,571]
  Part291 脱丝袜   [829]
  Part289 全丝袜   [830]

判据：这四组组合下，这些件的 opacity 数组
  (Stock1, Stock2) =
    (0,0) 穿全丝袜
    (0,1) 全脱
    (1,0) 屁股丝袜on
    (1,1) 屁股丝袜on + 全丝袜off   ← **用户说的「丝袜大腿on + 屁股丝袜off」**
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

KEY = {
    "Part136 丝袜大腿": [562, 563, 564, 568],
    "Part264 全丝袜": [733],
    "Part266 无丝袜": [735],
    "Part137 全光腿": [569, 570, 571],
    "Part291 脱丝袜": [829],
    "Part289 全丝袜": [830],
}
COMBOS = [(0, 0, "穿全丝袜"), (0, 1, "全脱"), (1, 0, "屁股丝袜on"), (1, 1, "屁股袜on+全袜off")]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10155"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkkp_{PORT}")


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

    APPLY = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const S1=%d, S2=%d;
      // 设 Stock1/Stock2（写当前值+存档）
      for(const [p,v] of [['Stock1',S1],['Stock2',S2]]){
        try{ c.setParameterValueById(p,v); }catch(e){}
        try{ const i=c.getParameterIndex(p);
             if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
      }
      // 🔴 关键修正：手动执行 COSTUME_FOLLOW（停 ticker 后 stateTick 不跑）
      try{
        const fl=(typeof COSTUME_FOLLOW!=='undefined')?(COSTUME_FOLLOW[%s]||{}):{};
        for(const sub in fl){
          const src=fl[sub];
          let sv=null;
          try{ sv=+c.getParameterValueById(src); }catch(e){ sv=null; }
          if(sv!==null && isFinite(sv)){
            try{ c.setParameterValueById(sub, sv); }catch(e){}
            try{ const i=c.getParameterIndex(sub);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=sv; }catch(e){}
          }
        }
      }catch(e){}
      try{ c.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){}
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      return {S1:g('Stock1'), S2:g('Stock2'), p500:g('Param500'), p506:g('Param506'),
              p352:g('Param352')};
    })()""" % (0, 0, json.dumps(SHIP))   # 占位，实际在下面替换

    SNAP = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
        }}catch(e){} return null; };
      const out={};
      for(const [k,ds] of Object.entries(__KEY__)){
        out[k]=ds.map(i=>OP(i));
      }
      return out;
    })()""".replace("__KEY__", json.dumps(KEY))

    def apply_combo(s1, s2, follow=True):
        js = """(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const S1=%d, S2=%d;
          for(const [p,v] of [['Stock1',S1],['Stock2',S2]]){
            try{ c.setParameterValueById(p,v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          }
          %s
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          return {S1:g('Stock1'), S2:g('Stock2'), p500:g('Param500'), p506:g('Param506')};
        })()""" % (s1, s2,
                   """try{
          const fl=(typeof COSTUME_FOLLOW!=='undefined')?(COSTUME_FOLLOW[%s]||{}):{};
          for(const sub in fl){
            const src=fl[sub];
            let sv=null;
            try{ sv=+c.getParameterValueById(src); }catch(e){ sv=null; }
            if(sv!==null && isFinite(sv)){
              try{ c.setParameterValueById(sub, sv); }catch(e){}
              try{ const i=c.getParameterIndex(sub);
                   if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=sv; }catch(e){}
            }
          }
        }catch(e){}""" % json.dumps(SHIP) if follow else "")
        r = ev(js)
        time.sleep(0.25)
        return r

    for grp in ("touch_drag1", "touch_drag2", "touch_drag3", "idle"):
        print("=" * 92)
        print(f"【{grp}】")
        print("=" * 92)
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.2)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        time.sleep(1.4)
        ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
        time.sleep(0.25)

        snaps = {}
        for s1, s2, label in COMBOS:
            st = apply_combo(s1, s2, follow=True)
            snaps[label] = (st, ev(SNAP))

        ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

        # 输出
        hdr = f"{'部件':<18}" + "".join(f"{c[2]:>18}" for c in COMBOS)
        print(hdr)
        print("-" * 92)
        for k, ds in KEY.items():
            row = f"{k:<18}"
            for _, _, label in COMBOS:
                v = (snaps.get(label) or (None, {}))[1]
                row += f"{str(v.get(k) if isinstance(v, dict) else '?'):>18}"
            print(row)

        print(f"\n  参数状态:")
        for _, _, label in COMBOS:
            st = (snaps.get(label) or (None, {}))[0]
            print(f"    {label:<18} {json.dumps(st, ensure_ascii=False)}")

        # 关键判定：最后两列（屁股袜on+全袜off）是否与「穿全丝袜」不同
        vA = (snaps.get("穿全丝袜") or (None, {}))[1]
        vD = (snaps.get("屁股袜on+全袜off") or (None, {}))[1]
        if isinstance(vA, dict) and isinstance(vD, dict):
            diffs = [k for k in KEY if vA.get(k) != vD.get(k)]
            print(f"\n  「穿全丝袜」vs「屁股袜on+全袜off」有差异的部件: {diffs or '**无**'}")
            if not diffs:
                print(f"  🔴 **两者完全相同** ⇒ 这两组设置下丝袜件表现一样")
        print()

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
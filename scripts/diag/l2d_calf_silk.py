# -*- coding: utf-8 -*-
"""l2d_calf_silk.py — Part142 小腿 是否就是「小腿丝袜」，由谁驱动（只读，CDP）。

用户提问「有没有小腿丝袜这个参数」点出的关键结构：
  部件层面腿分三段：
    Part136 丝袜大腿 [562,563,564,568]  ← 本轮已证：无参数驱动，恒 0
    Part137 全光腿   [569,570,571]      ← 本轮已证：无参数驱动，恒 0
    **Part142 小腿    [612..628]**      ← 之前扫 Param352 时见过它变化！
  参数层面**没有**「小腿丝袜」这个名字（只有 Param102/500/506/Stock1/Stock2）

假设：**Part142 小腿 就是丝袜的小腿段**，由 Param352 驱动。
若成立，则：
  · `Param352` 在 idle=0、touch_drag1/2/3=1（定值）
  · ⇒ 播这三个动作时小腿段**被强行显示**，与玩家丝袜设置无关
  = **「固定播放」的直接机制**

本脚本验证：
  ① Part142 小腿 的全部 drawable + 当前 opacity
  ② 它的驱动参数（逐个参数扫）
  ③ touch_drag1/2/3 播放中 vs idle 时，它的 opacity 差
  ④ Param352 的完整驱动集（它到底控制哪些件）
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
PORT = int(arg("--cdp", "10199"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_calf_{PORT}")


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

    # ===== ① Part142 小腿 的 drawable 清单 =====
    r1 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      let parent=null; try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const nd=c.getDrawableCount();
      const byPart={};
      for(let i=0;i<nd;i++){
        const p=parent?parent[i]:-1;
        if(p<0) continue;
        const nm=String(pids[p]||('P'+p));
        (byPart[nm]=byPart[nm]||[]).push({i:i, op:OP(i)});
      }
      return {calf:byPart['Part142']||[], thigh:byPart['Part136']||[],
              bare:byPart['Part137']||[], pids:pids.length};
    })()""")
    print("=" * 84)
    print("① 三段腿的 drawable（idle 态）")
    print("=" * 84)
    for k, label in (("thigh", "Part136 丝袜大腿"), ("bare", "Part137 全光腿"),
                     ("calf", "Part142 小腿")):
        arr = r1.get(k) or []
        print(f"  {label}: {[(x['i'], x['op']) for x in arr]}")

    # ===== ② Part142 小腿 的驱动参数 =====
    print("\n" + "=" * 84)
    print("② 扫参数：谁驱动 Part142 小腿")
    print("=" * 84)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    r2 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];
      const T=(__CALF__);
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opT=()=>T.map(i=>OP(i));

      const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
      const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                          c.update(); };
      restore();
      const baseOps=opT();

      const hits=[];
      for(let p=0;p<N;p++){
        const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
        const dv=c.getParameterDefaultValue(p);
        const cur=baseVals[p];
        for(const target of [lo,hi,dv]){
          if(Math.abs(target-cur)<1e-6) continue;
          restore();
          c.setParameterValueByIndex(p, target);
          c.update();
          const ops=opT();
          let ch=0;
          for(let k=0;k<T.length;k++){
            if(baseOps[k]!==null && ops[k]!==null && Math.abs(baseOps[k]-ops[k])>0.03) ch++;
          }
          if(ch>0) hits.push({pid:String(ids[p]), val:+target.toFixed(3),
                              changed:ch, from:baseOps, to:ops});
        }
      }
      restore();
      return {baseOps:baseOps, hitCount:hits.length, hits:hits.slice(0,12)};
    })()""".replace("__CALF__", json.dumps([x["i"] for x in (r1.get("calf") or [])])))

    print(f"  基线 opacity: {r2.get('baseOps')}")
    if not r2.get("hitCount"):
        print("  🔴 无参数驱动 Part142 小腿")
    else:
        for h in (r2.get("hits") or []):
            print(f"    {h['pid']:<16} = {h['val']:<8} 改变 {h['changed']} 件  "
                  f"{h['from']} → {h['to']}")

    # ===== ③ Param352 的完整驱动集 =====
    print("\n" + "=" * 84)
    print("③ Param352 到底驱动哪些件（完整）")
    print("=" * 84)
    r3 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const N=c.getParameterCount();
      let parent=null; try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];
      const nd=c.getDrawableCount();
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const snap=()=>{ const o=[]; for(let i=0;i<nd;i++) o.push(OP(i)); return o; };
      const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
      const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]); c.update(); };
      restore();
      const b=snap();
      const p352=c.getParameterIndex('Param352');
      const res=[];
      for(const v of [0,1]){
        restore();
        c.setParameterValueByIndex(p352, v); c.update();
        const o=snap();
        for(let i=0;i<nd;i++){
          if(b[i]!==null&&o[i]!==null&&Math.abs(b[i]-o[i])>0.03){
            const pn=(parent&&parent[i]>=0)?String(pids[parent[i]]||''):'';
            res.push({d:i, part:pn, base:b[i], at:v, now:o[i]});
          }
        }
      }
      restore();
      return {n:res.length, res:res.slice(0,40)};
    })()""")
    print(f"  驱动 {r3.get('n')} 个件：")
    for x in (r3.get("res") or []):
        print(f"    d{x['d']:<5} {x['part']:<10} 基线{x['base']} → Param352={x['at']} 时 {x['now']}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    # ===== ④ touch_drag1 播放中 Part142 的状态 =====
    print("\n" + "=" * 84)
    print("④ 播 touch_drag1 时 Part142 小腿 / Param352 的实际状态")
    print("=" * 84)
    for grp in ("idle", "touch_drag1", "touch_drag2", "touch_drag3"):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.0)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        time.sleep(1.5)
        st = ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const im=a.stage.children[0].internalModel;
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
            }}catch(e){} return null; };
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const C=__CALF__;
          return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
                  p352:g('Param352'),
                  calfOps:C.map(i=>OP(i)),
                  calfPart:(()=>{ try{
                    const pi=c._partIds.indexOf('Part142');
                    return pi>=0?+c.getPartOpacityByIndex(pi).toFixed(2):null;
                  }catch(e){ return null; })()};
        })()""".replace("__CALF__", json.dumps([x["i"] for x in (r1.get("calf") or [])])))
        print(f"  {grp:<14} {json.dumps(st, ensure_ascii=False)}")

    print("\n" + "=" * 84)
    print("判定")
    print("=" * 84)
    print("  结构（部件名）：腿分三段 Part136 丝袜大腿 / Part137 全光腿 / Part142 小腿")
    print("  参数（名字）：**没有**「小腿丝袜」——只有 Param102/500/506/Stock1/Stock2")
    hit352 = any(h["pid"] == "Param352" for h in (r2.get("hits") or []))
    if hit352:
        print("  ✅ Part142 小腿 **由 Param352 驱动** pressures")
        print("     ⇒ 若 Param352 在 touch_drag1/2/3 里是定值 1（离线已证），")
        print("       那小腿段会被**强行显示**，与玩家丝袜设置无关")
        print("     ⇒ **这就是「固定播放」的机制**")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
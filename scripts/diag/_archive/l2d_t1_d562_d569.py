# -*- coding: utf-8 -*-
"""l2d_t1_d562_d569.py — 查 d562(丝袜大腿) / d569(全光腿) 到底由谁控制（只读，CDP）。

用户纠正后的关键理解：
  「固定播放『丝袜大腿on + 屁股丝袜off』的动画」
  → `Stock1`=屁股丝袜on、`Stock2`=全丝袜off
  → 对应 §200 实测：
      `Stock1=1` → `Part136 丝袜大腿`(drawable562) op 0→1
      `Stock2=1` → `Part137 全光腿`(drawable569)  op 0→1
  → **我上一版实测这两件在穿/脱两组里「都是 0」——这就是问题本身！**

本脚本（用正确做法，不靠 _partIds 猜名字）：
  ① 直接对 drawable 562 / 569，扫全部 582 个参数，
     找出**每个参数单独能否让它们的 opacity 变化**
  ② 分两种基线：
     A) 在 idle 态扫（模型静止）
     B) 在 touch_drag1 **冻结后**扫（动作已摆好姿势）
     —— 若 A 能找到驱动参数、B 找不到，说明**动作把它们的可见性锁死了**
  ③ 同时读这两件的**顶点**，看是否有几何差异

⚠️ 每轮完全重建基线（避免假命中）。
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

TARGETS = [562, 569]   # 丝袜大腿 / 全光腿


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10067"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t1d562_{PORT}")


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

    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, c=im.coreModel;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];
      const T=__TARGETS__;

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const VP=(i)=>{ try{
        const v=c.getDrawableVertexPositions(i);
        if(!v||v.length<8) return null;
        return {x0:+v[0].toFixed(2), y0:+v[1].toFixed(2),
                x2:+v[Math.floor(v.length/2)].toFixed(2),
                n:v.length/2};
      }catch(e){ return null; } };
      const snapT=()=>T.map(i=>({i:i, op:OP(i), vp:VP(i)}));

      const freeze=async()=>{
        try{
          const q=(im.motionManager.queueManager._motions)||[];
          const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
          if(e&&e._motion&&!e._motion.__frozen){
            e._motion.__frozen=true;
            e._motion.doUpdateParameters=function(){ return false; };
          }
        }catch(e){}
        await w(300);
      };

      /* ---- 通用扫描：给定基线快照，逐参数扫，看谁能改 T 的 opacity ---- */
      const scanFrom=(baseVals)=>{
        const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                            c.update(); };
        restore();
        const baseOps=T.map(i=>OP(i));
        const baseBroken=baseOps.filter(o=>o!==null&&o<0.1).length;
        const hits=[];
        for(let p=0;p<N;p++){
          const ix=p;
          const lo=c.getParameterMinimumValue(ix), hi=c.getParameterMaximumValue(ix);
          const cur=baseVals[p];
          const target=(Math.abs(cur-lo)>Math.abs(cur-hi))?lo:hi;
          if(Math.abs(target-cur)<1e-6) continue;
          restore();
          c.setParameterValueByIndex(ix, target);
          c.update();
          const ops=T.map(i=>OP(i));
          let recovered=0, changed=0;
          for(let k=0;k<T.length;k++){
            const b=baseOps[k], o=ops[k];
            if(b===null||o===null) continue;
            if(Math.abs(b-o)>0.01) changed++;
            if(b<0.1 && o>0.5) recovered++;
          }
          if(changed>0) hits.push({pid:String(ids[p]), idx:p, target:+target.toFixed(2),
                                    from:+cur.toFixed(3), recovered:recovered,
                                    changed:changed, ops:ops});
        }
        restore();
        return {baseOps:baseOps, baseBroken:baseBroken, hits:hits};
      };

      /* ===== 基线 A：idle（静止） ===== */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3200);
      await freeze();
      const idleVals=[]; for(let i=0;i<N;i++) idleVals.push(c.getParameterValueByIndex(i));
      const idleState=snapT();
      const scanIdle=scanFrom(idleVals);

      /* ===== 基线 B：touch_drag1 冻结后 ===== */
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(2600);
      await freeze();
      const dragVals=[]; for(let i=0;i<N;i++) dragVals.push(c.getParameterValueByIndex(i));
      const dragState=snapT();
      const scanDrag=scanFrom(dragVals);

      /* ===== 再回 idle，看能否恢复 ===== */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3200);
      await freeze();
      const backState=snapT();

      return {
        N:N,
        idleState:idleState, dragState:dragState, backState:backState,
        scanIdle:{baseOps:scanIdle.baseOps, baseBroken:scanIdle.baseBroken,
                  hitCount:scanIdle.hits.length, hits:scanIdle.hits.slice(0,20)},
        scanDrag:{baseOps:scanDrag.baseOps, baseBroken:scanDrag.baseBroken,
                  hitCount:scanDrag.hits.length, hits:scanDrag.hits.slice(0,20)}
      };
    })()""".replace("__TARGETS__", json.dumps(TARGETS)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 92)
    print("目标件在三种状态下的 opacity / 顶点")
    print("=" * 92)
    for label, key in (("idle（静止）", "idleState"),
                       ("touch_drag1（冻结）", "dragState"),
                       ("回到 idle", "backState")):
        print(f"\n  [{label}]")
        for x in (r.get(key) or []):
            print(f"    drawable {x['i']:<5} opacity={x['op']}  顶点首点={x['vp']}")

    print("\n" + "=" * 92)
    print("① 在 idle 态扫描：谁能改变这两个件的 opacity")
    print("=" * 92)
    sa = r.get("scanIdle") or {}
    print(f"  基线 opacity = {sa.get('baseOps')}（不可见 {sa.get('baseBroken')} 个）")
    print(f"  命中 {sa.get('hitCount')} 个参数")
    for h in (sa.get("hits") or []):
        print(f"    {h['pid']:<20} → {h['target']}  改变 {h['changed']} 件 "
              f"(恢复 {h['recovered']})  结果={h['ops']}")

    print("\n" + "=" * 92)
    print("② 在 touch_drag1 冻结态扫描：谁能改变")
    print("=" * 92)
    sd = r.get("scanDrag") or {}
    print(f"  基线 opacity = {sd.get('baseOps')}（不可见 {sd.get('baseBroken')} 个）")
    print(f"  命中 {sd.get('hitCount')} 个参数")
    for h in (sd.get("hits") or []):
        print(f"    {h['pid']:<20} → {h['target']}  改变 {h['changed']} 件 "
              f"(恢复 {h['recovered']})  结果={h['ops']}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    ni, nd = sa.get("hitCount", 0), sd.get("hitCount", 0)
    print(f"  idle 态可驱动参数: {ni} 个")
    print(f"  drag1 态可驱动参数: {nd} 个")
    if ni > 0 and nd == 0:
        print("\n  ❌ **确认 T1**：")
        print("     · idle 态下这两个件**可被参数驱动**（有 {0} 个候选）".format(ni))
        print("     · 但 touch_drag1 冻结后**没有任何参数能改它们**")
        print("     ⇒ 说明动作把它们的可见性**锁死**了（曲线写定值 / 或顶点被动画覆盖）")
        print("     ⇒ 这就是用户看到的「固定播放」")
    elif nd > 0:
        print(f"\n  ⚠️ drag1 态仍有 {nd} 个参数能驱动 ⇒ 不是完全锁死，需查具体是哪些")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
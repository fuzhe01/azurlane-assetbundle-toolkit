# -*- coding: utf-8 -*-
"""l2d_hand_minimal.py — 从 14 个候选中找「最小充分子集」（只读，CDP）。

上一版二分收敛到 14 个参数（组合条件），能恢复 3/3。
  Param174 Param23 Param163 Param24 Param25 Param27 Param30 Param118 Param31
  Beimian_Hand_A Beimian_Hand_B Param14 MB_xingfengyaobai Param15

本版：从这 14 个里逐个剔除，找「去掉它就恢复不了」的必要参数（贪心最小化）。
判据：每次剔除一个，若仍能恢复 3/3 ⇒ 它是**冗余**的，可从集合移除。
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

TARGETS = [39, 40, 41]
CANDS = ["Param174", "Param23", "Param163", "Param24", "Param25", "Param27",
         "Param30", "Param118", "Param31", "Beimian_Hand_A", "Beimian_Hand_B",
         "Param14", "MB_xingfengyaobai", "Param15"]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9922"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_handmin_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_hand_minimal'):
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
      const T=__TARGETS__;
      const CANDS=__CANDS__;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opT=()=>T.map(i=>OP(i));
      const rec=(ops)=>ops.filter(o=>o!==null&&o>0.1).length;

      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);
      const idleVals=[]; for(let i=0;i<N;i++) idleVals.push(c.getParameterValueByIndex(i));

      try{ window.__l2play&&window.__l2play('mail'); }catch(e){}
      await w(2500);
      try{
        const q=(im.motionManager.queueManager._motions)||[];
        const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
        if(e&&e._motion&&!e._motion.__frozen){
          e._motion.__frozen=true;
          e._motion.doUpdateParameters=function(){ return false; };
        }
      }catch(e){}
      await w(300);
      const mailVals=[]; for(let i=0;i<N;i++) mailVals.push(c.getParameterValueByIndex(i));

      const restoreMail=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, mailVals[i]); c.update(); };
      const trial=(names)=>{
        restoreMail();
        for(const nm of names){
          const ix=c.getParameterIndex(nm);
          if(ix>=0) c.setParameterValueByIndex(ix, idleVals[ix]);
        }
        c.update();
        return rec(opT());
      };

      /* 贪心最小化：逐个尝试剔除 */
      let cur=CANDS.slice();
      const log=[];
      log.push({tag:`初始 ${cur.length} 个`, rec:trial(cur)});
      let changed=true;
      while(changed){
        changed=false;
        for(const nm of cur.slice()){
          const test=cur.filter(x=>x!==nm);
          const r2=trial(test);
          if(r2>=3){ cur=test; changed=true;
            log.push({tag:`移除 ${nm} → ${cur.length} 个仍恢复 3`, rec:r2}); }
        }
      }
      restoreMail();
      const finalOps=opT().map(o=>o===null?null:+o.toFixed(2));
      const finalRec=trial(cur);

      /* 每个必要参数的单独贡献 */
      const contrib=[];
      for(const nm of cur){
        const only=trial([nm]);
        contrib.push({id:nm, alone:only});
      }

      return {log:log, minimal:cur, minimalCount:cur.length,
              finalRec:finalRec, finalOps:finalOps,
              contrib:contrib, N:N,
              values:cur.map(nm=>{ const ix=c.getParameterIndex(nm);
                return {id:nm, mail:+mailVals[ix].toFixed(3), idle:+idleVals[ix].toFixed(3),
                        lo:c.getParameterMinimumValue(ix), hi:c.getParameterMaximumValue(ix),
                        def:c.getParameterDefaultValue(ix)}; })};
    })()""".replace("__TARGETS__", json.dumps(TARGETS)).replace("__CANDS__", json.dumps(CANDS)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("贪心最小化过程")
    print("=" * 90)
    for e in r.get("log") or []:
        print(f"  {e['tag']:<46}恢复 {e['rec']}/3")

    print("\n" + "=" * 90)
    print(f"★ 最小充分子集：{r.get('minimalCount')} 个参数（恢复 {r.get('finalRec')}/3）")
    print("=" * 90)
    vals = {v["id"]: v for v in (r.get("values") or [])}
    for nm in r.get("minimal") or []:
        v = vals.get(nm) or {}
        print(f"  {nm:<24} mail={v.get('mail'):<9} → idle={v.get('idle'):<9}  "
              f"值域=[{v.get('lo')},{v.get('hi')}] 默认={v.get('def')}")

    print("\n  单个参数各自的贡献（归位它一个能恢复几个）：")
    for c in r.get("contrib") or []:
        print(f"    {c['id']:<24}{c['alone']}/3")

    print(f"\n  最终 opacity: {r.get('finalOps')}")

    print("\n" + "=" * 90)
    print("结论")
    print("=" * 90)
    if r.get("minimalCount", 0) <= 3:
        print(f"  ✅ {r.get('minimalCount')} 个参数就是全部根因 —— 可以直接修")
    else:
        print(f"  ⚠️ 需要 {r.get('minimalCount')} 个参数**同时**正确 ⇒ 是组合条件")
        print("     很可能这是一整套「姿势」（手/腕/臂的骨骼），mail 把它们摆成了别的姿势")
        print("     ⇒ 「手掌消失」可能不是 bug，而是**mail 动作本身的姿势**（手在背后/被遮挡）")
        print("     ⇒ 需与游戏画面对照确认")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
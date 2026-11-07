# -*- coding: utf-8 -*-
"""l2d_hand_forensics2.py — T5 第二步：Param163 归位后，找剩余 3 个的控制参数（只读，CDP）。

第一步结论（`l2d_hand_forensics.py`）：
  · `mail` 播放时 5 个目标 drawable（38/39/40/41/337）**全部 opacity=0**
    （`idle` 时全部 1）
  · 把 `Param163` 从 mail 的 1 回退到 idle 的 0 ⇒ **恢复 2 个**（38 与 337）
  · 剩余 **39/40/41**（都属 `Part11`）仍未恢复

本步：
  ① 固定 `Param163=0`，重建基线，再逐参数扫，找能让 39/40/41 恢复的
  ② 每轮完全重建基线（不重建会得假命中 —— 另一会话踩过）
  ③ 阴性对照：确认基线重建后确实回到「3 个不可见」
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

TARGETS = [39, 40, 41]      # 剩余 3 个（都在 Part11）


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9889"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_handfx2_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_hand_forensics2'):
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

    def ev(expr, timeout=600):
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
      const T=%s;

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };

      /* 1) idle → 记录全部参数 */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);
      const N=c.getParameterCount();
      const idleVals=[]; for(let i=0;i<N;i++) idleVals.push(c.getParameterValueByIndex(i));
      const idleOps=T.map(i=>OP(i));
      const idlePartOp={};
      try{
        const pc=c.getPartCount();
        for(const pi of [8,11]){
          try{ idlePartOp[pi]=+Number(c.getPartOpacityByIndex(pi)).toFixed(3); }catch(e){}
        }
      }catch(e){}

      /* 2) mail → 记录全部参数 + 冻结 */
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
      const mailOps=T.map(i=>OP(i));

      /* 3) 把 Param163 先归位（上一步证明它能恢复 38/337） */
      const i163=c.getParameterIndex('Param163');
      const restoreMail=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, mailVals[i]); c.update(); };
      const restoreMail163zero=()=>{ restoreMail();
        if(i163>=0){ c.setParameterValueByIndex(i163, idleVals[i163]); c.update(); } };

      restoreMail163zero();
      const after163=T.map(i=>OP(i));

      /* 4) 固定 163=idle 值，再逐参数扫 */
      const base=[]; for(let i=0;i<N;i++) base.push(mailVals[i]);
      if(i163>=0) base[i163]=idleVals[i163];

      const restoreBase=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, base[i]); c.update(); };
      restoreBase();
      const baseOps=T.map(i=>OP(i));
      const baseBroken=baseOps.filter(o=>o!==null&&o<0.1).length;

      const hits=[];
      const ids=c._parameterIds||[];
      for(let p=0;p<N;p++){
        if(p===i163) continue;
        if(Math.abs(base[p]-idleVals[p])<1e-4) continue;
        restoreBase();
        c.setParameterValueByIndex(p, idleVals[p]);
        c.update();
        const now=T.map(i=>OP(i));
        const nb=now.filter(o=>o!==null&&o<0.1).length;
        if(baseBroken-nb>0){
          hits.push({pid:String(ids[p]), idx:p,
                     mailV:+base[p].toFixed(3), idleV:+idleVals[p].toFixed(3),
                     recovered:baseBroken-nb, ops:now.map(o=>o===null?null:+o.toFixed(2))});
        }
      }
      restoreBase();

      /* 5) 部件的 opacity 也要看（可能不是 drawable 级） */
      let partOps={};
      try{
        for(const pi of [8,11]) partOps[pi]=+Number(c.getPartOpacityByIndex(pi)).toFixed(3);
      }catch(e){}

      return {N:N, idleOps:idleOps.map(o=>o===null?null:+o.toFixed(2)),
              mailOps:mailOps.map(o=>o===null?null:+o.toFixed(2)),
              after163:after163.map(o=>o===null?null:+o.toFixed(2)),
              baseOps:baseOps.map(o=>o===null?null:+o.toFixed(2)),
              baseBroken:baseBroken, hits_count:hits.length, hits:hits.slice(0,15),
              idlePartOp:idlePartOp, mailPartOp:partOps};
    })()""" % json.dumps(TARGETS))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 86)
    print("目标（剩余 3 个，都属 Part11）")
    print("=" * 86)
    print(f"  idle 时        : {r.get('idleOps')}")
    print(f"  mail 时        : {r.get('mailOps')}")
    print(f"  Param163 归位后: {r.get('after163')}")
    print(f"  基线(163+mail) : {r.get('baseOps')}  不可见 {r.get('baseBroken')} 个")

    print(f"\n  部件 opacity — idle: {r.get('idlePartOp')}  mail: {r.get('mailPartOp')}")

    print("\n" + "=" * 86)
    print("能让剩余 3 个恢复的参数")
    print("=" * 86)
    print(f"  命中 {r.get('hits_count')} 个")
    for h in r.get("hits") or []:
        print(f"    {h['pid']:<16}(idx={h['idx']:<4}) "
              f"mail={h['mailV']} → idle={h['idleV']}  恢复 {h['recovered']}  "
              f"ops={h['ops']}")

    print("\n" + "=" * 86)
    print("判定")
    print("=" * 86)
    if r.get("hits_count", 0) == 0:
        print("  ⚠️ **没有任何单个参数**能让 39/40/41 恢复")
        print("     ⇒ 三者都属 Part11，很可能是**部件级 opacity** 控制的")
        ipo, mpo = r.get("idlePartOp") or {}, r.get("mailPartOp") or {}
        try:
            p11_idle = ipo.get("11") or ipo.get(11)
            p11_mail = mpo.get("11") or mpo.get(11)
            print(f"     实测 Part11：idle={p11_idle} → mail={p11_mail}")
            if p11_idle is not None and p11_mail is not None and p11_idle > 0.1 and p11_mail < 0.1:
                print("     ✅ 确认：**Part11 的 opacity 在 mail 里从 1 掉到 0**")
                print("        = 整个部件被隐藏（不是单个 drawable）")
                print("     ⇒ 下一步要查「谁在改 Part opacity」（moc3 的 part opacity 曲线？）")
        except Exception:
            pass
    else:
        print("  ✅ 找到候选，见上表")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
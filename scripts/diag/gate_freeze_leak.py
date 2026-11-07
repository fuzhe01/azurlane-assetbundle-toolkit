# -*- coding: utf-8 -*-
"""gate_freeze_leak.py — 定位冻结协议的泄漏源（只读，CDP）。

阴性对照失败：同状态冻结 3 次，params 差异 64 个 / drawOps 差异 2 个。
需要找出**冻结后仍在改变参数的东西**。

排查清单：
  ① ticker 是否真的停了（started 状态）
  ② 停 ticker 后，连续两次读参数（中间不 update）是否变化
  ③ 调用 core.update() 后参数是否变化（说明有"帧内重算"）
  ④ 哪些参数在变（列出具体名字）
  ⑤ stateTick / 物理 / eyeBlink 谁在写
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
import paths as P  # noqa: E402

ROOT = P.ROOT
BROWSER = P.CHROME
MODEL = "ougen_8"
GROUP = "touch_drag1"
PORT = 12200
PROFILE = os.path.join(ROOT, ".diag", f"chrome_leak_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_freeze_leak'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      const c=im.coreModel;
      const np=c.getParameterCount();
      const readAll=()=>{ const o=[];
        for(let i=0;i<np;i++){ try{ o.push(+c.getParameterValueByIndex(i).toFixed(4)); }
          catch(e){ o.push(null); } } return o; };
      const names=()=>{ const o=[];
        for(let i=0;i<np;i++){ try{ o.push(String(c._parameterIds[i]||'')); }catch(e){ o.push(''); } }
        return o; };
      const nms=names();

      /* 播 drag1 到固定进度 */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(1800);
      try{ window.__l2play&&window.__l2play(%s); }catch(e){}
      await w(1400);

      /* ① 停 ticker 并确认状态 */
      const beforeStop={started:a.ticker.started};
      a.ticker.stop();
      await w(250);
      const afterStop={started:a.ticker.started};

      /* ② 停后连续两次读（不 update） */
      const t0=readAll();
      await w(400);
      const t1=readAll();
      const dNoUpdate=[];
      for(let i=0;i<np;i++) if(Math.abs((t0[i]||0)-(t1[i]||0))>1e-6) dNoUpdate.push(nms[i]);

      /* ③ 调 core.update() 后再读 */
      try{ c.update(); }catch(e){}
      await w(150);
      const t2=readAll();
      const dAfterUpd=[];
      for(let i=0;i<np;i++) if(Math.abs((t1[i]||0)-(t2[i]||0))>1e-6) dAfterUpd.push(nms[i]);

      /* ④ 再 update 一次 */
      try{ c.update(); }catch(e){}
      await w(150);
      const t3=readAll();
      const dUpd2=[];
      for(let i=0;i<np;i++) if(Math.abs((t2[i]||0)-(t3[i]||0))>1e-6) dUpd2.push(nms[i]);

      return {beforeStop:beforeStop, afterStop:afterStop,
              dNoUpdate:dNoUpdate.slice(0,20), nNoUpdate:dNoUpdate.length,
              dAfterUpd:dAfterUpd.slice(0,20), nAfterUpd:dAfterUpd.length,
              dUpd2:dUpd2.slice(0,20), nUpd2:dUpd2.length};
    })()""" % json.dumps(GROUP))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 88)
    print("① ticker 状态")
    print("=" * 88)
    print(f"  停之前: {json.dumps(r.get('beforeStop'))}")
    print(f"  停之后: {json.dumps(r.get('afterStop'))}")

    print("\n" + "=" * 88)
    print("② 停 ticker 后，什么都不做，400ms 内参数变化")
    print("=" * 88)
    print(f"  变化 {r.get('nNoUpdate')} 个")
    if r.get("dNoUpdate"):
        print(f"  清单: {r['dNoUpdate']}")

    print("\n" + "=" * 88)
    print("③ 调 core.update() 后参数变化")
    print("=" * 88)
    print(f"  变化 {r.get('nAfterUpd')} 个")
    if r.get("dAfterUpd"):
        print(f"  清单: {r['dAfterUpd']}")

    print("\n" + "=" * 88)
    print("④ 再 update 一次后变化")
    print("=" * 88)
    print(f"  变化 {r.get('nUpd2')} 个")
    if r.get("dUpd2"):
        print(f"  清单: {r['dUpd2']}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if r.get("nNoUpdate"):
        print(f"  🔴 停 ticker 后参数**仍在变**（{r['nNoUpdate']} 个）")
        print("     ⇒ ticker.stop() 没真正停掉写者（可能有 setTimeout / raf / promise 链）")
    elif r.get("nAfterUpd") or r.get("nUpd2"):
        print(f"  ⚠️ 停 ticker 后参数稳定，但 **core.update() 会改变参数**")
        print(f"     ⇒ 说明 update 内部有非幂等的重算（physics / eyeBlink / partOpacity）")
        print(f"     ⇒ 快照应**在最后一次 update 之后**读，且之后不再 update")
    else:
        print("  ✅ 停 ticker + 不 update ⇒ 参数完全稳定")
        print("     ⇒ 阴性对照失败的原因在别处（可能是页面的 stateTick 用 setTimeout 复活）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
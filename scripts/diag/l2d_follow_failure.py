# -*- coding: utf-8 -*-
"""l2d_follow_failure.py — 为什么 COSTUME_FOLLOW 在动作期间失效（只读，CDP）。

已确认（l2d_silk_visual_truth.py）：
  B 态点开 Stock2=1 后播 drag1：
    Stock2 = 1  ✅ 保留住了
    Param500 = 0  ❌ 没跟上（COSTUME_FOLLOW 的语义是 Param500=Stock2）

机制层根因假设：
  `costumePins['Param500']` 的值由 `stateTick` 里的 follow 循环写入；
  而 stateTick 与 paramExec.commit 的**执行顺序**决定谁赢。
  若 stateTick 在动作曲线之前读 Stock2（那时还是旧值），cs 里就被写成旧值。

本脚本读三层数据：
  ① `__l2ExecDump()` —— 上一帧 **paramExec 的裁决结果**（commit 前快照）
  ② 此时 costumePins 的实际内容
  ③ 此刻 coreModel 的参数值
三层对照即可看出「意图 → 裁决 → 落地」在哪一环断了。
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10900
PROFILE = os.path.join(ROOT, ".diag", f"chrome_folfail_{PORT}")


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

    PROBE = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const im=a.stage.children[0].internalModel;
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      /* ① paramExec 裁决快照（上一帧 commit 前的意图） */
      let exec=null;
      try{ exec=window.__l2ExecDump?window.__l2ExecDump():null; }catch(e){}
      const execPick={};
      if(exec) for(const k of ['Stock2','Param500','Param352','Param506','Stock1','ShoseOff']){
        if(exec[k]) execPick[k]=exec[k];
      }
      /* ② costumePins 实际内容 */
      const pm=(window.__costumePinsByModel||{})[SK]||{};
      /* ③ coreModel 当前值 */
      return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
              core:{S2:g('Stock2'), p500:g('Param500'), p352:g('Param352'), p506:g('Param506')},
              pins:Object.assign({},pm),
              exec:execPick};
    })()""".replace("SK", "'ougen_8'")

    def probe(tag):
        r = ev(PROBE)
        print(f"\n  [{tag}]")
        if isinstance(r, dict) and not r.get("err"):
            print(f"    动作组 : {r.get('cg')}")
            print(f"    ① 裁决 : {json.dumps(r.get('exec'), ensure_ascii=False)}")
            print(f"    ② pins : {json.dumps(r.get('pins'), ensure_ascii=False)}")
            print(f"    ③ 落地 : {json.dumps(r.get('core'), ensure_ascii=False)}")
        else:
            print(f"    !! {r}")
        return r

    # idle 态
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.5)
    probe("idle 态")

    # 点 Stock2 → 脱丝袜
    ev("(()=>{ try{ return window.__l2CostumeById('Stock2'); }catch(e){ return {err:1}; } })()")
    time.sleep(1.5)
    probe("点 Stock2 后（仍 idle）")

    # 播 drag1
    ev("(()=>{ try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){} return true; })()")
    time.sleep(1.2)
    r1 = probe("drag1 播放中 (1.2s)")
    time.sleep(1.0)
    r2 = probe("drag1 播放中 (2.2s)")

    print("\n" + "=" * 94)
    print("判定")
    print("=" * 94)
    if isinstance(r1, dict) and isinstance(r2, dict) and not r1.get("err"):
        pins = r2.get("pins") or {}
        execv = (r2.get("exec") or {}).get("Param500") or {}
        core = r2.get("core") or {}
        print(f"  costumePins['Param500'] = {pins.get('Param500')}")
        print(f"  paramExec 裁决 Param500  = {execv.get('val')} (prio={execv.get('prio')})")
        print(f"  coreModel Parameter500   = {core.get('p500')}")
        print(f"  coreModel Stock2         = {core.get('S2')}")
        print()
        if pins.get("Param500") == 0 and core.get("S2") == 1:
            print("  🔴 **确认**：Stock2=1 但 costumePins['Param500']=0")
            print("     ⇒ `stateTick` 里的 follow 循环读到的是**动作曲线写过的 Stock2**（可能为 0）")
            print("     ⇒ 或 follow 循环还没跑到（`STOGS` 里 Param500 不在 `_costumeOwned`，走 `continue`）")
        elif execv.get("val") is not None and execv.get("val") != core.get("p500"):
            print(f"  🔴 **裁决值({execv.get('val')}) ≠ 落地值({core.get('p500')})**")
            print("     ⇒ commit 之后又被别的东西覆盖（动作曲线 / loadParameters）")
        else:
            print("  ✅ 三层一致")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
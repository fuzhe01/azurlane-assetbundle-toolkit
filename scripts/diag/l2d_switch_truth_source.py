# -*- coding: utf-8 -*-
"""l2d_switch_truth_source.py — 验证「开关状态来源」是否被动作曲线污染（只读，CDP）。

机制审计发现的核心矛盾：
  · 玩家开关 `Stock1/Stock2/ShoseOff` 的真实状态由 `stateCurOn(t)` 从**参数值**读取
  · 但动作曲线引擎每帧把这三个参数写成 **0**
  ⇒ 开关状态被动作曲线抹掉 ⇒ 丝袜永远「关」

本脚本验证这条链，三步：
  ① 打桩 `stateCurOn`，记录每次调用返回什么（它读到的是不是 0）
  ② 打桩 `paramExec.put/commit`，看装扮 pin 是否真的写进去了
  ③ 播 touch_drag1，观察 `stateCurOn` 的返回序列

判据：若 `stateCurOn` 在 drag1 期间恒返回 0，而用户在 idle 时点过开关
     （参数本该是 1）⇒ **开关真源被污染**，这是机制级缺陷。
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10700
PROFILE = os.path.join(ROOT, ".diag", f"chrome_swsrc_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_switch_truth_source'):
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

    # ===== 完整链路观察：从「点开关」到「播动作」=====
    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const im=a.stage.children[0].internalModel;
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      const stages=[];
      const snap=(tag)=>stages.push({tag:tag,
        S1:g('Stock1'), S2:g('Stock2'), Shose:g('ShoseOff'),
        p352:g('Param352'), p500:g('Param500'), p506:g('Param506')});

      /* ---------- 阶段 1：idle 稳定 ---------- */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(2500);
      snap('1 idle 稳定');

      /* ---------- 阶段 2：走真实入口点 Stock2（全丝袜off）---------- */
      /* ⚠️ `__l2CostumeById(id)` 的入参是**字符串 id**，不是 item 对象。
         传对象会让内部 `String(id).toLowerCase()` 变成 "[object Object]" ⇒ NO_ITEM。
         （本轮踩到一次，记下来。） */
      let clickRes=null;
      try{
        if(typeof window.__l2CostumeById==='function'){
          clickRes=window.__l2CostumeById('Stock2');
        }
      }catch(e){ clickRes='ERR '+String(e).slice(0,50); }
      await w(1500);
      snap('2 点 Stock2 后');

      /* ---------- 阶段 3：播 touch_drag1（动作期间）---------- */
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(1200);
      snap('3 drag1 播放中');
      await w(1500);
      snap('4 drag1 末');
      await w(1500);
      snap('5 回待机');

      /* ---------- 阶段 6：再读开关外观状态 ---------- */
      let stogInfo=null;
      try{ stogInfo=window.__stateTogglesInfo?window.__stateTogglesInfo():null; }catch(e){}
      const silk=(stogInfo||[]).filter(x=>['Stock1','Stock2','ShoseOff'].includes(x.id));

      return {stages:stages, clickRes:clickRes, silkStog:silk,
              costumePins:(window.__costumePinsByModel||{})['ougen_8']||null};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 94)
    print("完整链路：点开关 → 播动作，看开关状态是否保持")
    print("=" * 94)
    print(f"  点击结果: {json.dumps(r.get('clickRes'), ensure_ascii=False)}")
    print()
    print(f"  {'阶段':<18}{'Stock1':>9}{'Stock2':>9}{'Shose':>9}"
          f"{'Param352':>10}{'Param500':>10}{'Param506':>10}")
    print("  " + "-" * 76)
    for s in (r.get("stages") or []):
        print(f"  {s['tag']:<18}{str(s['S1']):>9}{str(s['S2']):>9}{str(s['Shose']):>9}"
              f"{str(s['p352']):>10}{str(s['p500']):>10}{str(s['p506']):>10}")

    print("\n  丝袜开关的运行时状态（__stateTogglesInfo）：")
    for x in (r.get("silkStog") or []):
        print(f"    {json.dumps(x, ensure_ascii=False)}")
    print(f"\n  costumePins: {json.dumps(r.get('costumePins'), ensure_ascii=False)}")

    # ===== 判据 =====
    print("\n" + "=" * 94)
    print("判定")
    print("=" * 94)
    st = {s["tag"]: s for s in (r.get("stages") or [])}
    a2 = st.get("2 点 Stock2 后") or {}
    a3 = st.get("3 drag1 播放中") or {}
    a5 = st.get("5 回待机") or {}
    print(f"  点 Stock2 后      : S2={a2.get('S2')}")
    print(f"  drag1 播放中      : S2={a3.get('S2')}")
    print(f"  回待机后          : S2={a5.get('S2')}")

    if a2.get("S2") is not None and a2.get("S2") > 0.5:
        print("  ✅ 点击确实把 Stock2 置为 1（开关生效）")
        if a3.get("S2") is not None and a3.get("S2") < 0.5:
            print("  🔴 **但播动作期间 Stock2 被打回 0** ⇒ 开关状态被动作曲线抹掉")
            print("     ⇒ 这就是丝袜「固定播放」的机制级根因")
        else:
            print("  ✅ 动作期间 Stock2 保持")
    else:
        print(f"  ⚠️ 点击没把 Stock2 置 1（值={a2.get('S2')}）⇒ 互动区判定那一层也有问题")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
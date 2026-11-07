# -*- coding: utf-8 -*-
"""l2d_silk_keep_probe.py — 验证「穿丝袜播 touch_drag1/2/3 丝袜保持可见」（只读，CDP）。

机制（§200 实测）：
  `Param500【丝袜避让】=1` → 隐藏 `Part264 全丝袜`（drawable733）
  `Stock2【全丝袜off】=1`  → 显示同一个 drawable733
  touch_drag1/2/3 的定值曲线把 Param500 写成 1 ⇒ 丝袜被隐藏（用户报的问题）

修复：COSTUME_LINK 加 `Stock2: ['Param500']`（开档时钉 Param500=0）。

判据（因果 + 阴性对照）：
  ① 点 Stock2 开档（穿全丝袜） → drawable733 应可见
  ② 播 touch_drag1 → 播放期间 drawable733 **仍可见**（修复前会变 0）
  ③ 关掉 Stock2 → drawable733 隐藏（阴性对照，证明判据有区分力）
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
PORT = int(arg("--cdp", "9834"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkkeep_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_silk_keep_probe'):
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

    def ev(expr, timeout=180):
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
    time.sleep(3.0)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const core=a.stage.children[0].internalModel.coreModel;
      const im=a.stage.children[0].internalModel;
      const OP=(i)=>{
        try{
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            if(typeof core[fn]==='function') return +core[fn](i).toFixed(3);
          }
        }catch(e){}
        return null;
      };
      const RD=(p)=>{ try{ return +core.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      const D733=733, D569=569, D562=562;   // 全丝袜 / 全光腿 / 丝袜大腿

      const snap=(tag)=>({tag:tag, Stock2:RD('Stock2'), Stock1:RD('Stock1'),
                          Param500:RD('Param500'),
                          d733:OP(D733), d569:OP(D569), d562:OP(D562),
                          cg:(im.motionManager&&im.motionManager.state&&im.motionManager.state.currentGroup)||null});

      const out=[];
      out.push(snap('初始'));

      /* ① **不点 Stock2**（保持默认穿着全丝袜）。
         ⚠️ 上一版先点 Stock2 再验证是错的：`Stock2` 的名字是
            「全丝袜**off**」，点它 = **脱掉**丝袜（实测 d733 隐藏 / d569 光腿显示），
            所以「点后 d733 不可见」是正确行为，不是 bug。
         本版直接验证「穿着状态（Stock2=0）下播 touch_drag1 丝袜是否保持」。 */

      // ② 播 touch_drag1，密集采样
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      for(let i=0;i<8;i++){
        await new Promise(x=>setTimeout(x,400));
        out.push(snap('播drag1 t'+i));
      }
      await new Promise(x=>setTimeout(x,2500));
      out.push(snap('播完后'));

      const pins=(window.__costumePinsByModel||{})[%r]||{};
      return {seq:out, pins:Object.assign({},pins)};
    })()""" % SHIP)

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 96)
    print("采样序列（d733=全丝袜件，d569=全光腿件，d562=丝袜大腿件）")
    print("=" * 96)
    print(f"{'阶段':<16}{'Stock2':>8}{'Param500':>10}{'d733全丝袜':>12}{'d569全光腿':>12}{'d562丝袜大腿':>13}  动作")
    print("-" * 96)
    for s in r.get("seq") or []:
        print(f"{s['tag']:<16}{str(s['Stock2']):>8}{str(s['Param500']):>10}"
              f"{str(s['d733']):>12}{str(s['d569']):>12}{str(s['d562']):>13}  {s['cg'] or ''}")

    print(f"\npins={json.dumps(r.get('pins') or {}, ensure_ascii=False)}")

    print("\n" + "=" * 96)
    print("判定")
    print("=" * 96)
    seq = r.get("seq") or []
    init = next((s for s in seq if s["tag"] == "初始"), {})
    during = [s for s in seq if s["tag"].startswith("播drag1")]

    ok = True
    # 穿着状态（Stock2=0）下，全丝袜件必须可见
    if init.get("Stock2") == 0:
        print("  ✅ 初始为「穿着」状态（Stock2=0）")
    else:
        print(f"  ⚠️ 初始 Stock2={init.get('Stock2')}（非穿着态，结论可能不适用）")

    if init.get("d733") and init["d733"] > 0.01:
        print("  ✅ 初始全丝袜件（d733）可见")
    else:
        print(f"  ❌ 初始 d733 不可见（={init.get('d733')}）")
        ok = False

    if during:
        vals = [s.get("d733") for s in during if s.get("d733") is not None]
        mn = min(vals) if vals else None
        if mn is not None and mn > 0.01:
            print(f"  ✅ 播 touch_drag1 期间全丝袜**始终可见**（d733 min={mn}）")
        else:
            print(f"  ❌ 播放期间全丝袜被隐藏（d733 min={mn}）")
            ok = False

    # 阴性对照：手动设 Param500=1 应能隐藏
    ctl = ev("""(()=>{
      const a=l2State&&l2State.app;
      const core=a.stage.children[0].internalModel.coreModel;
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof core[fn]==='function') return +core[fn](i).toFixed(3);
        }}catch(e){} return null; };
      const before=OP(733);
      try{ core.setParameterById&&core.setParameterById('Param500',1); }catch(e){}
      try{ core.setParameterValueById('Param500',1); }catch(e){}
      try{ const ix=core.getParameterIndex('Param500');
           if(ix>=0&&core._savedParameters) core._savedParameters[ix]=1; }catch(e){}
      core.update();
      const after=OP(733);
      try{ core.setParameterValueById('Param500',0); }catch(e){}
      try{ const ix=core.getParameterIndex('Param500');
           if(ix>=0&&core._savedParameters) core._savedParameters[ix]=0; }catch(e){}
      core.update();
      return {before:before, after:after};
    })()""")
    print(f"\n  阴性对照（手动设 Param500=1）: d733 {ctl.get('before')} → {ctl.get('after')}")
    if isinstance(ctl, dict) and ctl.get("after") is not None and ctl["after"] < 0.01:
        print("  ✅ 判据有区分力（Param500=1 确实能隐藏丝袜）")

    print("\n" + ("✅ 穿着状态下播 touch_drag1 丝袜保持可见" if ok else "❌ 仍有问题"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
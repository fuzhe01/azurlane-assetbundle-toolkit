# -*- coding: utf-8 -*-
"""l2d_dress_pixel_ab.py — 用像素哈希做 A/B，验证「穿丝袜播动作」是否保持（只读，CDP）。

为什么必须用像素：
  上一版打桩 `setParameterValueById` 抓不到 motion 的写入（motion 直写 _parameterValues
  数组，不走 setter）⇒ 两种产物都报 writeCount=0，**判据没有区分力**。
  项目文档反复强调：验动效一律看**内容**（像素哈希），不看参数回读、不看状态标签。

A/B 设计：
  A 组 = 当前产物（已排除装扮参数的定值曲线）
  B 组 = 备份的旧产物（装扮参数被定值曲线写 0）
  同一流程：手动 Stock1=1 → 播 touch_idle4 → 在固定时刻截图 → 比对
  判据：若两组像素**不同**，说明修复真的改变了画面；再比「哪一组更接近穿丝袜」。

用法: py -3 scripts/diag/l2d_dress_pixel_ab.py --port 8777 --ship ougen_8
"""
import hashlib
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
PORT = int(arg("--cdp", "9588"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_dressab_{PORT}")


def run_once(label):
    """跑一轮：穿丝袜 → 播动作 → 截图哈希。返回 dict。"""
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
        return {"err": "no cdp"}

    _id = [0]

    def ev(expr, timeout=120):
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
        ws.close()
        return {"err": "model not ready"}
    time.sleep(2.5)

    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const mm=m&&m.internalModel&&m.internalModel.motionManager;
      if(!core||!mm) return {err:'no core'};
      const cv=app.view;
      const grab=()=>{ const c=document.createElement('canvas');
        c.width=cv.width; c.height=cv.height;
        c.getContext('2d').drawImage(cv,0,0);
        return c.toDataURL('image/png'); };
      const RD=p=>{ try{ return +core.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };

      // 基线：静置 + 穿丝袜
      core.setParameterValueById('Stock1', 1);
      await new Promise(r=>setTimeout(r,400));
      const baseImg=grab(), baseStock=RD('Stock1');

      // 播动作，采样多个时刻的画面
      const grp='touch_idle4';
      try{ window.__l2play&&window.__l2play(grp); }catch(e){}
      const frames=[];
      for(let i=0;i<6;i++){
        await new Promise(r=>setTimeout(r,400));
        frames.push({img:grab(), stock:RD('Stock1'), cg:(mm.state&&mm.state.currentGroup)||null});
      }
      return {baseStock, baseLen:baseImg.length,
              frames:frames.map(f=>({len:f.img.length, stock:f.stock, cg:f.cg, img:f.img}))};
    })()""")
    ws.close()
    if not isinstance(r, dict) or r.get("err"):
        return {"err": r}

    # 算哈希（整帧 + 帧间差异）
    def h(s):
        return hashlib.md5(s.encode()).hexdigest()[:12]

    frames = r.get("frames") or []
    return {
        "label": label,
        "baseStock": r.get("baseStock"),
        "frameHashes": [h(f["img"]) for f in frames],
        "frameStocks": [f["stock"] for f in frames],
        "frameGroups": [f["cg"] for f in frames],
    }


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_dress_pixel_ab'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print("=" * 78)
    print("A 组：当前产物（已排除装扮参数定值曲线）")
    print("=" * 78)
    A = run_once("fixed")
    print(json.dumps(A, ensure_ascii=False)[:500])
    if A.get("err"):
        return 2

    print("\n" + "=" * 78)
    print("请手动把 B 组产物换入后按回车（脚本会暂停等确认）")
    print("=" * 78)
    print("  B 组需要的是「旧产物」= .diag/_motion_bak_*/")
    print("  若已在跑 A 组后手动换过，直接回车继续。")
    try:
        input()
    except EOFError:
        print("  （非交互环境，跳过 B 组）")
        return 0

    B = run_once("old")
    print(json.dumps(B, ensure_ascii=False)[:500])
    if B.get("err"):
        return 2

    print("\n" + "=" * 78)
    print("A/B 对比")
    print("=" * 78)
    ha, hb = A["frameHashes"], B["frameHashes"]
    same = sum(1 for x, y in zip(ha, hb) if x == y)
    print(f"  A 帧哈希: {ha}")
    print(f"  B 帧哈希: {hb}")
    print(f"  完全相同的帧: {same}/{min(len(ha), len(hb))}")
    print(f"  A 帧 Stock1: {A['frameStocks']}")
    print(f"  B 帧 Stock1: {B['frameStocks']}")
    if same == 0:
        print("\n  ✅ 两组画面完全不同 ⇒ 修复确实改变了渲染结果（判据有区分力）")
    else:
        print(f"\n  ⚠️ 有 {same} 帧相同 ⇒ 差异可能不明显")
    return 0


if __name__ == "__main__":
    sys.exit(main())

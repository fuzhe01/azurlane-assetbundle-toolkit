# -*- coding: utf-8 -*-
"""run_param_probe2.py — param_drawables 探针（单连接版，修 sessionId 失效）。

## 上一版为什么全失败

`rpc_sess()` 每次调用都**新建 websocket 连接**，但 `Target.attachToTarget`
返回的 `sessionId` 是绑定在**原连接**上的 ⇒ 新连接发带 sessionId 的请求
拿不到任何响应（返回 `{}` / `value=null`）。

## 本版做法

不用 `Target.attachToTarget` / sessionId。
改为：createTarget 后，从 `/json` 列表里找到那个 target 的
`webSocketDebuggerUrl`，**直连该 page**（page 级连接不需要 sessionId）。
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9400
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 0
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_pp2_{PORT}")
BASE = "http://127.0.0.1:8777"

PROBE_JS = """(async()=>{
  const w=ms=>new Promise(r=>setTimeout(r,ms));
  const a=l2State&&l2State.app;
  if(!a) return {err:'l2State.app 不存在'};
  const m=a.stage.children[0];
  const im=m&&m.internalModel;
  if(!im) return {err:'internalModel 不存在'};
  const c=im.coreModel;
  const nd=c.getDrawableCount();
  const N=c.getParameterCount();
  const ids=c._parameterIds||[];

  const firstVert=(i)=>{ try{
    const v=c.getDrawableVertexPositions(i);
    return (v&&v.length>=2) ? [v[0],v[1]] : null; }catch(e){ return null; } };
  /* 2026-11-05 加 opacity：原来只比首顶点，**漏掉「只改 opacity 不改顶点」的件**
     （实测复刻 aerbien_3：585 参数出结果，但装扮参数只命中 11/15，
      缺的 4 个正是只改显隐的）。加 opacity 后速度不变（每件多 1 次调用）。 */
  const snap=()=>{ const o=[]; for(let i=0;i<nd;i++){
    const v=firstVert(i);
    let op=1; try{ op=c.getDrawableOpacity(i); }catch(e){}
    o.push(v ? [v[0],v[1],op] : [0,0,op]);
  } return o; };

  /* 停 ticker 做确定性扫描（呼吸/物理会干扰顶点） */
  try{ a.ticker.stop(); }catch(e){}
  const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
  const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                      c.update(); };
  restore();
  const b=snap();

  const drivers={};
  for(let p=0;p<N;p++){
    const pid=String(ids[p]||('Param'+p));
    const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
    const drv=[];
    for(const target of [lo,hi]){
      if(Math.abs(target-baseVals[p])<1e-9) continue;
      restore();
      c.setParameterValueByIndex(p, target);
      c.update();
      const o=snap();
      for(let i=0;i<nd;i++){
        if(!b[i]||!o[i]) continue;
        if(Math.abs(b[i][0]-o[i][0])>1e-4 || Math.abs(b[i][1]-o[i][1])>1e-4
           || Math.abs(b[i][2]-o[i][2])>0.05){
          if(drv.indexOf(i)<0) drv.push(i);
        }
      }
    }
    if(drv.length) drivers[pid]=drv;
  }
  restore();
  try{ a.ticker.start(); }catch(e){}
  return {drivers:drivers, nd:nd, np:N};
})()"""

READY_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    const im = (L && L.app && L.app.stage && L.app.stage.children[0])
               ? L.app.stage.children[0].internalModel : null;
    const G = window.GALLERY;
    return {hasIM:!!im, hasApp:!!(L&&L.app), l2null:(L===null),
            ships:(G&&G.ships)?G.ships.length:-1,
            cg:(im&&im.motionManager.state)?im.motionManager.state.currentGroup:null};
  }catch(e){ return {err:''+e}; }
})()"""


def page_rpc(ws, st, method, params=None, timeout=60):
    st[0] += 1
    mid = st[0]
    ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = json.loads(ws.recv())
        except Exception:
            return None
        if m.get("id") == mid:
            return m.get("result")
    return None


# 2026-11-05：进程泄漏防护（事故：跑 19 个模型堆了 345 个 msedge，内存掉到 4GB）
def _hard_clean():
    """清掉所有 pp2 profile 的浏览器进程（跨模型全局扫，不只当前那个）。"""
    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "$ErrorActionPreference='SilentlyContinue';"
             "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
             "Where-Object { $_.CommandLine -like '*pp2*' } | "
             "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    except Exception:
        pass


def _report_left():
    """打印残余 pp2 进程数；>40 视为异常（已再清一次）。"""
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
             "Where-Object { $_.CommandLine -like '*pp2*' } | Measure-Object).Count"],
            capture_output=True, text=True, timeout=60).stdout.strip()
        n = int(out or 0)
        print(f"       [clean] 残余 pp2 进程 {n}", flush=True)
        if n > 40:
            _hard_clean()
            print(f"       [clean] 二次清理（残余 {n} > 40）", flush=True)
    except Exception:
        pass


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('run_param_probe2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    l2d_root = os.path.join(P.OUT, "Live2D")
    models = sorted(d for d in os.listdir(l2d_root)
                    if os.path.isdir(os.path.join(l2d_root, d)))
    cp_path = os.path.join(P.OUT, "gallery_v2", "costume_params.json")
    with open(cp_path, encoding="utf-8") as f:
        cp = json.load(f)
    models = [m for m in models if m in cp]
    if LIMIT:
        models = models[:LIMIT]

    out_path = os.path.join(P.ROOT, ".diag", "param_drawables_probe.json")
    result = {}
    if os.path.isfile(out_path):
        try:
            with open(out_path, encoding="utf-8") as f:
                result = json.load(f)
        except Exception:
            result = {}

    t0 = time.time()
    for idx, mk in enumerate(models):
        if mk in result:
            continue
        url = f"{BASE}/gallery_v2/index.html?ship={mk}&_t={int(time.time()*1000)}"
        # 2026-11-05：保留「每模型一个浏览器」（复用它需要重构 ws 生命周期，风险更大），
        # 但**每 N 个模型强制做一次全量 pp2 清扫**。
        # 事故背景：原写法跑 19 个模型后堆了 **345 个 msedge 进程**（每次 launch 的
        # 收尾清理都失败），可用内存掉到 4GB，有整机卡死风险 —— 脚本自己的注释里
        # 也记过「用户实测电脑卡死重启」。⇒ 现在每 4 个模型硬清一次，并打印残余数。
        if idx % 4 == 3:
            _hard_clean()
            _report_left()
        prof = os.path.join(P.ROOT, ".diag", "pp2", mk)
        lps = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               "Where-Object { $_.CommandLine -like '*%s*' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
               % prof.replace("\\", "\\\\"))
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", lps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        bport = PORT + (idx % 20) * 2
        chrome_tree.launch([
            P.CHROME, f"--remote-debugging-port={bport}", "--remote-allow-origins=*",
            f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check",
            "--headless=new", "--window-size=1400,950", url],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        ws = None
        for _ in range(60):
            try:
                for t in json.load(urllib.request.urlopen(
                        f"http://127.0.0.1:{bport}/json")):
                    if "gallery_v2" not in t.get("url", ""):
                        continue
                    if t.get("webSocketDebuggerUrl"):
                        ws = websocket.create_connection(
                            t["webSocketDebuggerUrl"], timeout=90)
                        break
            except Exception:
                pass
            if ws:
                break
            time.sleep(0.5)
        if not ws:
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 打不开页面")
            continue

        st = [0]
        state = None
        for tick in range(60):
            time.sleep(0.6)
            r = page_rpc(ws, st, "Runtime.evaluate",
                         {"expression": READY_JS, "returnByValue": True}, 20)
            state = (r or {}).get("result", {}).get("value")
            if isinstance(state, dict) and state.get("hasIM"):
                break
        if not (isinstance(state, dict) and state.get("hasIM")):
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 未就绪: "
                  f"{json.dumps(state, ensure_ascii=False)[:110]}")
            ws.close()
            continue

        r = page_rpc(ws, st, "Runtime.evaluate",
                     {"expression": PROBE_JS, "awaitPromise": True,
                      "returnByValue": True, "timeout": 600000}, 600)
        val = (r or {}).get("result", {}).get("value")
        if isinstance(val, dict) and val.get("drivers"):
            result[mk] = val["drivers"]
            print(f"  [{idx+1}/{len(models)}] {mk:<18} {len(val['drivers'])} 参数"
                  f"（nd={val.get('nd')} np={val.get('np')}）"
                  f" 累计 {time.time()-t0:.0f}s")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False)
        else:
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 探测失败: "
                  f"{json.dumps(val, ensure_ascii=False)[:110]}")
        ws.close()
        # 🔴 2026-11-04 补：**每轮必须关掉浏览器**，否则累积泄漏。
        #   实测事故：跑完 40 个模型时残留 **551 个进程 / 9.07 GB / CPU 96%**，
        #   随后内存耗尽，CDP 全部 URLError，脚本永久卡死（产物 23 分钟不更新）。
        #   旧代码只 ws.close()，浏览器整棵树从来没被关过 —— 这才是「跑到一半崩了」的真因，
        #   不是网络、不是端口冲突、也不是宿主超时。
        #   判据：按 profile 精确清理 + 回读到 0 才算成功。
        try:
            for _pid in (chrome_tree.processes_for_profile(prof) or []):
                try:
                    chrome_tree.kill_tree(_pid)
                except Exception:
                    pass
        except Exception:
            pass
        # 兜底：按 profile 命令行精确匹配强杀（chrome_tree 记录的主进程 pid 可能已换）
        try:
            ps = ("$ErrorActionPreference='SilentlyContinue';"
                  "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
                  "Where-Object { $_.CommandLine -like '*%s*' } | "
                  "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
                  % prof.replace("\\", "\\\\"))
            subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        # 泄漏自检（非空即报警，不阻塞继续）
        try:
            left = len(chrome_tree.processes_for_profile(prof) or [])
            if left:
                print(f"       ⚠️ profile 清理后仍残留 {left} 个进程: {mk}")
        except Exception:
            pass
        # 🔴 2026-11-04 第二道：**跨模型全局清理**。
        #   上一版只清本轮 profile ⇒ 前面某轮若清理失败（kill 未生效/进程被 job 保护），
        #   残留会一直堆着，直到整机内存耗尽（用户实测电脑卡死重启）。
        #   判据：按 `.diag/pp2` 这个**共同前缀**做全局清扫，每轮都扫一次，防止任何漏网。
        try:
            gps = ("$ErrorActionPreference='SilentlyContinue';"
                   "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
                   "Where-Object { $_.CommandLine -like '*%s*' } | "
                   "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
                   % os.path.join(P.ROOT, '.diag', 'pp2').replace("\\", "\\\\"))
            subprocess.run(["powershell.exe", "-NoProfile", "-Command", gps],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        # 全局残留计数（按 pp2 前缀），>50 视为异常并打印，便于早期发现
        try:
            ps_cnt = ("(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
                      "Where-Object { $_.CommandLine -like '*%s*' } | Measure-Object).Count"
                      % os.path.join(P.ROOT, '.diag', 'pp2').replace("\\", "\\\\"))
            r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps_cnt],
                               capture_output=True, text=True, timeout=30)
            n_left = int((r.stdout or '0').strip() or 0)
            if n_left > 50:
                print(f"       ⚠️ 全局 pp2 残留 {n_left} 个进程（异常，已再清一次）")
                subprocess.run(["powershell.exe", "-NoProfile", "-Command", gps],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"\n  ✅ {out_path}（{len(result)} 个模型）  总耗时 {time.time()-t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('measure_perf_baseline2'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""修正版性能基线：用页面自己的出口 `__l2Ticker` / `__l2TickerState`，并处理 headless 降频。

## 关键前提（页面注释 L4481-4487 已记录）
```
headless 会在加载 18-25 秒后把出帧源降到精确 1 Hz（gapMax 193→1016 ms）
⇒ 产品代码本身没问题（core.update 6ms / render 11ms），只是没被喂帧
⇒ **判据：测帧率必须在 18 秒内，或用 __l2Ticker().stop() 自己推帧**
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10791

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_perf2')
os.makedirs(pref, exist_ok=True)
pe = pref.replace('\\', '\\\\')
kill = ("$ErrorActionPreference='SilentlyContinue';"
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                    f'--remote-debugging-port={CDP}', '--remote-allow-origins=*',
                    f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=kubo_2'
                    f'&ts={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(120):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs if 'gallery_v2' in x.get('url', '')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.2)
if ws is None:
    print('✗ CDP 连不上')
    sys.exit(2)

mid = [0]


def ev(expr, t=60, await_p=False):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True,
                                   'awaitPromise': await_p}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = (m.get('result') or {}).get('result', {})
            if (m.get('result') or {}).get('exceptionDetails'):
                det = (m['result']['exceptionDetails'] or {}).get('exception') or {}
                return {'__EXC': str(det.get('description') or '')[:180]}
            return r.get('value')
    return None


t0 = time.time()
for _ in range(80):
    time.sleep(0.3)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()") is True:
        break
print(f'模型就绪耗时: {time.time()-t0:.1f}s')

print()
print('=' * 88)
print('① ticker 回调数量（阶段5 子项①）')
print('=' * 88)
r = ev("""(()=>{
  try{
    const tk=(typeof window.__l2Ticker==='function')?window.__l2Ticker():null;
    if(!tk) return {err:'no __l2Ticker'};
    let n=0, node=tk._head||null;
    const seen=new Set();
    while(node && n<3000){ if(seen.has(node)) break; seen.add(node); n++; node=node.next; }
    return {callbacks:n, started:!!tk.started, fps:+(tk.FPS||0), deltaMS:+(tk.deltaMS||0)};
  }catch(e){ return {err:String(e)}; }
})()""")
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 88)
print('② 帧率（120 帧 rAF 采样，趁 18 秒窗口内）')
print('=' * 88)
r2 = ev("""(async()=>{
  return await new Promise(res=>{
    const ts=[]; let n=0;
    function step(t){ ts.push(t); if(++n<120) requestAnimationFrame(step);
      else { const d=[]; for(let i=1;i<ts.length;i++) d.push(ts[i]-ts[i-1]);
        d.sort((a,b)=>a-b);
        const med=d[Math.floor(d.length/2)];
        res({frames:ts.length, medianMs:+med.toFixed(2), fps:+(1000/med).toFixed(1),
             minMs:+d[0].toFixed(2), maxMs:+d[d.length-1].toFixed(2)}); } }
    requestAnimationFrame(step);
  });
})()""", 90, True)
print(' ', json.dumps(r2, ensure_ascii=False) if isinstance(r2, dict) else r2)

print()
print('=' * 88)
print('③ 核心耗时（core.update / render，用页面自己的测法）')
print('=' * 88)
print(' ', ev("""(()=>{
  try{
    const m=window.__l2ModelRef(); const im=m&&m.internalModel;
    const c=im&&im.coreModel;
    if(!c) return {err:'no core'};
    const t0=performance.now(); for(let i=0;i<20;i++) c.update();
    const dt=(performance.now()-t0)/20;
    return {coreUpdateMs:+dt.toFixed(2), drawables: c.getDrawableCount?c.getDrawableCount():0,
            params: c.getParameterCount?c.getParameterCount():0};
  }catch(e){ return {err:String(e)}; }
})()"""))

print()
print('=' * 88)
print('④ 内存 & 资源')
print('=' * 88)
print(' ', ev("""(()=>{
  const out={};
  try{ const p=performance.getEntriesByType('resource');
    out.resCount=p.length;
    let tot=0, mx=0, mxn='';
    for(const e of p){ tot+=(e.duration||0); if((e.duration||0)>mx){mx=e.duration;mxn=e.name.split('/').pop();} }
    out.resTotalMs=Math.round(tot); out.slowestMs=Math.round(mx); out.slowest=mxn;
  }catch(e){}
  try{ const m=performance.memory; out.heapMB=m?Math.round(m.usedJSHeapSize/1048576):null; }catch(e){}
  return out;
})()"""))

print()
print('=' * 88)
print('⑤ 曲线表规模')
print('=' * 88)
print(' ', ev("""(()=>{
  const C=window.__MOTION_CURVES||window.MOTION_CURVES;
  if(!C) return 'no curve table exit';
  const ks=Object.keys(C);
  let g=0; for(const k in C) g+=Object.keys(C[k]).length;
  return {models:ks.length, groups:g};
})()"""))

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

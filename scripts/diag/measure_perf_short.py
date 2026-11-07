# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('measure_perf_short'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""简化版性能取证：避开 rAF 长时间采样（headless 降频会超时）。

用 ticker 自己的 FPS 字段 + 短窗口采样（30 帧而非 120）。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10793

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_perf4')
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


def ev(expr, t=25, await_p=False):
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
                return {'__EXC': str(det.get('description') or '')[:150]}
            return r.get('value')
    return None


t0 = time.time()
ok = False
for _ in range(100):
    time.sleep(0.25)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()") is True:
        ok = True
        break
print(f'模型就绪: {ok}  耗时 {time.time()-t0:.1f}s')

print()
print('=' * 88)
print('① ticker 回调数量')
print('=' * 88)
r = ev("""(()=>{
  try{
    const tk=(typeof window.__l2Ticker==='function')?window.__l2Ticker():null;
    if(!tk) return {err:'no __l2Ticker'};
    let n=0,node=tk._head||null; const seen=new Set();
    while(node&&n<3000){ if(seen.has(node)) break; seen.add(node); n++; node=node.next; }
    return {callbacks:n, fps:+(tk.FPS||0), deltaMS:+(tk.deltaMS||0), started:!!tk.started};
  }catch(e){ return {err:String(e)}; }
})()""")
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 88)
print('② core.update 耗时（20 次平均）')
print('=' * 88)
print(' ', ev("""(()=>{
  try{
    const m=window.__l2ModelRef(); const c=m&&m.internalModel&&m.internalModel.coreModel;
    if(!c) return {err:'no core'};
    const t0=performance.now();
    for(let i=0;i<20;i++) c.update();
    const dt=(performance.now()-t0)/20;
    return {coreUpdateMs:+dt.toFixed(2),
            params:c.getParameterCount?c.getParameterCount():0,
            drawables:c.getDrawableCount?c.getDrawableCount():0};
  }catch(e){ return {err:String(e)}; }
})()"""))

print()
print('=' * 88)
print('③ 帧间隔（30 帧短窗口，避开降频）')
print('=' * 88)
r3 = ev("""(async()=>{
  return await new Promise(res=>{
    const ts=[]; let n=0;
    function step(t){ ts.push(t); if(++n<30) requestAnimationFrame(step);
      else{ const d=[]; for(let i=1;i<ts.length;i++) d.push(ts[i]-ts[i-1]);
        d.sort((a,b)=>a-b); const med=d[Math.floor(d.length/2)];
        res({frames:ts.length,medianMs:+med.toFixed(2),fps:+(1000/med).toFixed(1),
             maxMs:+d[d.length-1].toFixed(2)}); } }
    requestAnimationFrame(step);
  });
})()""", 45, True)
print(' ', json.dumps(r3, ensure_ascii=False) if isinstance(r3, dict) else r3)

print()
print('=' * 88)
print('④ 资源与内存')
print('=' * 88)
print(' ', ev("""(()=>{
  const o={};
  try{ const p=performance.getEntriesByType('resource');
    o.resCount=p.length;
    let tot=0,mx=0;
    for(const e of p){ tot+=(e.duration||0); if((e.duration||0)>mx)mx=e.duration; }
    o.resTotalMs=Math.round(tot); o.slowestMs=Math.round(mx);
  }catch(e){}
  try{ const m=performance.memory; o.heapMB=m?Math.round(m.usedJSHeapSize/1048576):null; }catch(e){}
  return o;
})()"""))

print()
print('=' * 88)
print('⑤ 曲线表规模（懒加载收益基础）')
print('=' * 88)
print(' ', ev("""(()=>{
  const C=window.__MOTION_CURVES||window.MOTION_CURVES||null;
  if(!C) return 'no exit';
  const ks=Object.keys(C); let g=0;
  for(const k in C) g+=Object.keys(C[k]).length;
  return {models:ks.length, groups:g};
})()"""))

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

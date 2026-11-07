# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('measure_perf_baseline'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""C 问：判断「该不该做阶段5」的最小取证方案 —— 先量出真实数据。

## 阶段5 的三个子项
  ① 12 ticker → 2       （性能：每帧回调数）
  ② 曲线懒加载           （性能：首屏加载耗时/内存）
  ③ 分段导航             （体验：大数据量下的可用性）

## 最小取证（只测不判断，拿数据说话）
  ① ticker 数：页面 `app.ticker._head` 链表长度 或 `app.ticker.count`
  ② 首屏耗时：navigate → GALLERY 可用 → 模型可交互，三段计时
  ③ 帧率：连续采样 requestAnimationFrame 间隔
  ④ 内存：performance.memory（若可用）
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10790

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_perf')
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


def ev(expr, t=40):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = (m.get('result') or {}).get('result', {})
            if (m.get('result') or {}).get('exceptionDetails'):
                return 'EXC'
            return r.get('value')
    return None


for _ in range(60):
    time.sleep(0.4)
    if ev("(window.GALLERY&&window.GALLERY.ships)?1:0") == 1:
        break
time.sleep(2.0)

print('=' * 88)
print('① ticker 回调数量（阶段5 子项①的量化指标）')
print('=' * 88)
print('  ticker.count =', ev("(function(){try{return window.__l2App? 'no' : "
                        "(window.__PIXI_APP||null) ? 'app' : 'unknown';}catch(e){return 'EXC';}})()"))
r = ev("""(()=>{
  try{
    let app=null;
    if(window.__l2ModelRef){ const m=window.__l2ModelRef(); app=m&&m._app; }
    if(!app && window.PIXI){ /* 找 ticker */ }
    const tk = app && app.ticker;
    if(!tk) return {err:'no ticker'};
    let n=0, node=tk._head||null;
    const seen=new Set();
    while(node && n<2000){ if(seen.has(node)) break; seen.add(node); n++; node=node.next; }
    return {count: n, hasCountProp: typeof tk.count, headExists: !!tk._head};
  }catch(e){ return {err:String(e)}; }
})()""")
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 88)
print('② 首屏分段耗时')
print('=' * 88)
r2 = ev("""(()=>{
  try{
    const nav = performance.getEntriesByType('navigation')[0]||{};
    const res = performance.getEntriesByType('resource');
    let jsMax=0, jsN=0, total=0;
    for(const e of res){ total += (e.duration||0); if(e.initiatorType==='script'){jsN++; jsMax=Math.max(jsMax,e.duration||0);} }
    return {domContentLoaded: Math.round(nav.domContentLoadedEventEnd||0),
      load: Math.round(nav.loadEventEnd||0),
      resources: res.length, jsResources: jsN, jsMaxMs: Math.round(jsMax),
      resTotalMs: Math.round(total)};
  }catch(e){ return {err:String(e)}; }
})()""")
print(' ', json.dumps(r2, ensure_ascii=False) if isinstance(r2, dict) else r2)

print()
print('=' * 88)
print('③ 帧率（连续 120 帧的间隔分布）')
print('=' * 88)
r3 = ev("""(async()=>{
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
})()""", 60)
print(' ', json.dumps(r3, ensure_ascii=False) if isinstance(r3, dict) else r3)

print()
print('=' * 88)
print('④ 内存')
print('=' * 88)
print(' ', ev("(function(){try{const m=performance.memory;return m?{usedMB:Math.round(m.usedJSHeapSize/1048576),totalMB:Math.round(m.totalJSHeapSize/1048576),limitMB:Math.round(m.jsHeapSizeLimit/1048576)}:'no performance.memory';}catch(e){return 'EXC';}})()"))

print()
print('=' * 88)
print('⑤ 曲线表规模（懒加载收益的量化基础）')
print('=' * 88)
print(' ', ev("(function(){try{const C=window.__MOTION_CURVES;if(!C)return 'no __MOTION_CURVES';let models=Object.keys(C).length;let attrs=0;for(const k in C)attrs+=Object.keys(C[k]).length;return {models:models,groupsTotal:attrs};}catch(e){return 'EXC';}})()"))

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

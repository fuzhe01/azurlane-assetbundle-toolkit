"""决定性：headless Chrome 的 rAF 与 PIXI ticker 到底各是多少 Hz？

## 矛盾
```
我上轮实测：ticker.FPS = 59.88，deltaMS = 16.7
父代理本轮报：rAF ~3.2Hz（帧间隔 285~313ms）
⇒ 两者不能同时成立（除非 ticker 不走 rAF）
```
## 三种可能
  ① ticker 走 rAF，但 PIXI 内部按"累积时间"算 FPS ⇒ FPS 读数虚高
  ② ticker 不走 rAF（产品自己用 setInterval 驱动）
  ③ rAF 真的 60Hz，父代理的 285ms 测量方式错了（例如用 sleep 而非 rAF 回调）

## 判据（一次测出三件事）
  · rAF 真实回调频率（连续 60 次 rAF 的时间戳差）
  · app.ticker 实际 tick 次数 / 墙钟时长
  · ticker.FPS / ticker.deltaMS 读数
  三者对照即可定性
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10940

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', f'hz_{int(time.time())}')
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
                    '--window-size=1300,900',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=ougen_8'
                    f'&ts={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(150):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.2)
if ws is None:
    print('X CDP 连不上')
    sys.exit(2)

mid = [0]


def ev(expr, t=40):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True, 'awaitPromise': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = (m.get('result') or {}).get('result', {})
            if (m.get('result') or {}).get('exceptionDetails'):
                det = (m['result']['exceptionDetails'] or {}).get('exception') or {}
                return {'__EXC': str(det.get('description') or '')[:170]}
            return r.get('value')
    return None


for _ in range(100):
    time.sleep(0.3)
    v = ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
           "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()")
    if v is True:
        break
time.sleep(2.0)

print('=' * 92)
print('① rAF 真实回调频率（60 次采样，await Promise）')
print('=' * 92)
r = ev("""new Promise(res=>{
  const ts=[]; let n=0;
  function step(t){
    ts.push(performance.now());
    n++;
    if(n<60) requestAnimationFrame(step);
    else {
      const gaps=[];
      for(let i=1;i<ts.length;i++) gaps.push(+(ts[i]-ts[i-1]).toFixed(1));
      gaps.sort((a,b)=>a-b);
      const med=gaps[Math.floor(gaps.length/2)];
      const total=ts[ts.length-1]-ts[0];
      res({n:ts.length, medianGapMs:med, minGap:gaps[0], maxGap:gaps[gaps.length-1],
           totalMs:+total.toFixed(0), hz:+(1000/med).toFixed(2)});
    }
  }
  requestAnimationFrame(step);
})""", 60)
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 92)
print('② 同一时刻：ticker 读数 + 实际 tick 计数')
print('=' * 92)
r2 = ev("""new Promise(res=>{
  try{
    const app = (window.__l2Ticker && window.__l2Ticker()) || null;
    const tk = app ? (app.ticker || app) : null;
    if(!tk) return res({err:'NO_TICKER_EXIT'});
    const f0 = tk.FPS, d0 = tk.deltaMS, c0 = tk.count;
    let cnt = 0;
    const orig = () => { cnt++; };
    tk.add(orig);
    const t0 = performance.now();
    setTimeout(()=>{
      try{ tk.remove(orig); }catch(e){}
      const dt = performance.now() - t0;
      res({FPS0:f0, deltaMS0:d0, count0:c0,
           count1:tk.count, myCount:cnt, wallMs:+dt.toFixed(0),
           myHz:+(1000/(dt/Math.max(1,cnt))).toFixed(2),
           FPSnow:tk.FPS, deltaMSnow:tk.deltaMS});
    }, 3000);
  }catch(e){ res({exc:String(e).slice(0,150)}); }
})""", 50)
print(' ', json.dumps(r2, ensure_ascii=False) if isinstance(r2, dict) else r2)

print()
print('=' * 92)
print('③ setInterval/setTimeout 基线（对照：非 rAF 驱动能到多少 Hz）')
print('=' * 92)
r3 = ev("""new Promise(res=>{
  let n=0; const ts=[];
  const t0=performance.now();
  const h=setInterval(()=>{ ts.push(performance.now()); n++; if(n>=60){
      clearInterval(h);
      const gaps=[]; for(let i=1;i<ts.length;i++) gaps.push(+(ts[i]-ts[i-1]).toFixed(1));
      gaps.sort((a,b)=>a-b);
      res({n:n, medianGapMs:gaps[Math.floor(gaps.length/2)], hz:+(1000/gaps[Math.floor(gaps.length/2)]).toFixed(2)});
  }},0);
})""", 50)
print(' ', json.dumps(r3, ensure_ascii=False) if isinstance(r3, dict) else r3)

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

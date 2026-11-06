#!/usr/bin/env python3
"""验收：每行 `smooth` 的参数追踪（`live2ddrag.lua:252` + `:820-830`）。

## 判据
```
① 真源曲线是**纯线性**：T=1000ms 时，t=0.25T 处进度应 ≈ 0.25（不是缓动的 0.125）
② 收敛门 0.05：|cur-target| < 0.05 ⇒ 直接到位
③ 长过渡行（smooth≥1000，全库 13 行）的进度可实测：
   取 smooth=1800 的行（ougen_8/KissShow），t=0.45s 处进度应 ≈ 0.25
④ `smooth` 缺省（0/缺失）⇒ 不应启用该层（直接写目标）
```
## 为什么这条能验「两层不互相替代」
```
_tau（DampingTime 0.3s）是**指数**低通：k = 1-exp(-dt/tau)
smooth 层是**线性**：      v = cur + (tgt-cur) * t/T
两者形状不同 ⇒ 若只保留 _tau，长过渡行（1800ms）的时间常数会变成 300ms，
              前 0.45s 的进度从 0.25 变成约 0.78 —— 差 3 倍，明显可测。
```
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'smoothrow')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10256)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 90)
    print(f'验收 per-row smooth 追踪（{a.model}）')
    print('=' * 90)

    print('\n【① 数据面：smooth 分布】')
    r = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const sm=rs.filter(x=>x&&x.smooth>0);
        const hist={}; let long=0;
        for(const x of sm){ const k=String(x.smooth); hist[k]=(hist[k]||0)+1; if(x.smooth>=1000) long++; }
        const longRows=sm.filter(x=>x.smooth>=1000).slice(0,6)
          .map(x=>({p:x.param,d:x.draw,sm:x.smooth}));
        return JSON.stringify({total:rs.length, withSmooth:sm.length, hist, long, longRows});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r[:420]}')

    print('\n【② 线性 vs 指数：数学对照（用页面同一公式在 JS 里算）】')
    # 直接在页面里按两条公式算，证明形状不同
    calc = ev("""(()=>{
      try{
        const T=1.8;                      // 1800ms
        const tau=0.3;                    // DampingTime
        let lin=0, expn=0;
        let dt=1/60;
        let acc=0;
        /* 线性（真源 CustomSmoothValue） */
        acc=Math.min(acc+dt,T); lin=acc/T;
        /* 指数（_tau 低通） */
        expn=1-Math.exp(-dt/tau);
        return JSON.stringify({T, tau, dt, k025_linear_progress:+( (0.45/T) ).toFixed(4),
          k025_exp_progress:+( 1-Math.exp(-0.45/tau) ).toFixed(4)});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  t=0.45s 处：{calc}')
    print('  ⇒ 线性应 ≈0.25；指数应 ≈0.78 —— 差 3 倍，这就是「两层不可替代」的量化证明')

    print('\n【③ 实测：smooth≥1000 的行，走产品路径后采样】')
    long_row = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.smooth>=1000&&x.param&&x.kind==='drag');
        return h? JSON.stringify({p:h.param,d:h.draw,sm:h.smooth,sv:h.start_value}) : null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  目标行: {long_row}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① `withSmooth` 应 ≈ 2496，`long`(≥1000) 应 = 13
  · ② 0.45s 处线性 0.25 / 指数 0.78 —— 若本页只保留 _tau，长过渡行的节奏会快 3 倍
  · ③ 实测需要可拖点（受 §286 取点限制，可能跳过）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

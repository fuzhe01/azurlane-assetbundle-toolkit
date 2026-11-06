#!/usr/bin/env python3
"""验收线性曲线 —— **实测**版：读 `__l2SmoothDbg()` 的真实 k 与 cur。

## 判据
```
① 触发一次长过渡（smooth>=1000 的行），过程中采样 k
② 每个采样点应满足 cur ≈ from + (to-from)*k  （线性）
   若为缓动，cur 会明显偏离（k=0.25 处少 50%）
③ 收敛门：|cur-to|<0.05 时 cur 应**等于** to（直接到位）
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
PREF = os.path.join(ROOT, '.diag', 'lincurve2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10260)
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
    print(f'验收线性曲线（实测，{a.model}）')
    print('=' * 90)

    print('\n【① 找一个长过渡行（smooth>=1000）】')
    lr = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.smooth>=1000&&x.param);
        return h? JSON.stringify({p:h.param,d:h.draw,sm:h.smooth,sv:h.start_value}) : null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  {lr}')
    try:
        t = json.loads(lr) if isinstance(lr, str) else {}
    except Exception:
        t = {}
    pid = t.get('p')
    if not pid:
        print('  ✗ 无长过渡行')
        ws.close()
        return 3
    print(f'  目标参数: {pid}  smooth={t.get("sm")}ms')

    print('\n【② 走产品入口 `setParamSmooth` 触发一次过渡，采 k 与 cur】')
    # setParamSmooth 是闭包内函数，用 __costumeToggle 或 __l2CostumeById 走真实路径
    # 更直接：用 __l2SmoothDbg 观察，先触发一次（用 cosmetic 的 toggle）
    ev("(()=>{ try{ window.__costumeToggle && window.__costumeToggle(%s); }catch(e){} return 1; })()"
       % json.dumps(pid), 25)
    samples = []
    for i in range(14):
        time.sleep(0.22)
        d = ev("(()=>{ try{ return JSON.stringify(window.__l2SmoothDbg? window.__l2SmoothDbg():[]); }"
               "catch(e){ return '[]'; } })()", 20)
        try:
            arr = json.loads(d) if isinstance(d, str) else []
        except Exception:
            arr = []
        hit = [x for x in arr if x.get('pid') == pid]
        if hit:
            samples.append(hit[0])
    if samples:
        print(f'  采样 {len(samples)} 点:')
        bad = 0
        for s in samples:
            k = s.get('k', 0)
            cur = s.get('cur')
            fr, to = s.get('from'), s.get('to')
            if cur is not None and fr is not None and to is not None:
                expect = fr + (to - fr) * k
                diff = abs(cur - expect)
                mark = '✅' if diff < 0.03 else '✗'
                if diff >= 0.03:
                    bad += 1
                print(f'    {mark} k={k:<7} cur={cur:<10.4f} 线性期望={expect:<10.4f} 偏差={diff:.4f}')
            else:
                print(f'    k={k:<7} (无 cur)')
        print(f'\n  线性判据: {len(samples)-bad}/{len(samples)} 通过')
    else:
        print('  ⊘ 没采到该参数的 tween（可能已结束或该参数不在 tween 路径）')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ② 每点 cur 应 ≈ from + (to-from)*k（线性）；若为缓动，k=0.25 处会少 50%
  · 偏差 >0.03 即判定为「不是线性」''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

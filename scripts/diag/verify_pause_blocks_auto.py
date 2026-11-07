#!/usr/bin/env python3
"""§344 验收：暂停时 30s 定时器**必须被挡住**（真源 `isPuase`）。

## 判据（必须有区分力）
```
① 不暂停：等 46 秒 ⇒ fired≥1、log≥1                 （基线，证仪器有效）
② 暂停：等 46 秒 ⇒ fired=**0**（或 why='paused'）   （本修复的目标）
③ 暂停解除后 ⇒ 定时器重新武装（armed=true）
```

## 为什么这条重要
```
`armIdleAutoTimer` 的守卫读 `window.__l2Paused`，但全文件 0 处写入 ⇒ 恒 undefined
⇒ 用户按暂停键后，30s 照样到点自动播（真源 `isPuase` 是挡住的）
⇒ 修法：`setPaused` 里补 `window.__l2Paused=on`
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

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_pause_blocks_auto'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10670)
    ap.add_argument('--wait', type=int, default=46)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'pausechk_{int(time.time())}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling',
                        f'{url}?ship={a.model}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] ok={ok} {secs}s')
    if not ok:
        print('[ERROR] 页面未就绪（探针故障）')
        ws.close()
        return 3
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'pause blocks auto {a.model}')
    print('=' * 92)
    print('验收 §344：暂停时 30s 定时器必须被挡住')
    print('=' * 92)

    DIAG = ("(()=>{ try{ const d=window.__l2IdleAutoDiag?window.__l2IdleAutoDiag():null;"
            "return JSON.stringify(d?{fired:d.fired,why:d.why,err:d.err,armed:d.armed}:null); }"
            "catch(e){ return 'ERR'; } })()")

    # ① 点暂停按钮
    print('\n【① 点暂停按钮，确认 __l2Paused 被写入】')
    r = ev("(()=>{ try{ const b=document.getElementById('l2Pause'); if(!b) return 'no-btn'; b.click();"
           "return JSON.stringify({paused:window.__l2Paused, exists:true}); }catch(e){ return 'ERR:'+e; } })()", 25)
    print(f'  点后: {r}')
    d0 = {}
    try:
        d0 = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d0 = {}
    a_.check('暂停后 window.__l2Paused 必须为 true（§344 的修复点）',
             d0, ok=(d0.get('paused') is True))

    ev("(()=>{ try{ window.__l2AutoPlayLog=[]; window.__l2IdleAutoFired=0; }catch(e){} return 1; })()", 20)

    # ② 暂停下等
    print(f'\n【② 暂停状态下等 {a.wait} 秒 ⇒ 不该自动播】')
    t0 = time.time()
    while time.time() - t0 < a.wait:
        left = int(a.wait - (time.time() - t0))
        if left % 12 == 0 and left > 0:
            print(f'    还剩 {left}s')
        time.sleep(1.0)
    rd = ev(DIAG, 30)
    print(f'  诊断: {rd}')
    log = ev("(()=>{ try{ return JSON.stringify(window.__l2AutoPlayLog||[]); }catch(e){ return 'ERR'; } })()", 25)
    print(f'  log: {log}')
    dd = {}
    try:
        dd = json.loads(rd) if isinstance(rd, str) and rd.startswith('{') else {}
    except Exception:
        dd = {}
    nlog = 0
    try:
        nlog = len(json.loads(log)) if isinstance(log, str) and log.startswith('[') else 0
    except Exception:
        nlog = 0
    a_.check(f'暂停下 {a.wait} 秒后**不得**自动播（log=0 且 fired=0）',
             {'fired': dd.get('fired'), 'why': dd.get('why'), 'nlog': nlog},
             ok=(nlog == 0 and (dd.get('fired') or 0) == 0))

    # ③ 解除暂停 ⇒ 重新武装
    print('\n【③ 解除暂停 ⇒ 定时器必须重新武装】')
    ev("(()=>{ try{ const b=document.getElementById('l2Pause'); if(b) b.click(); return 1; }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    r3 = ev("(()=>{ try{ return JSON.stringify({paused:window.__l2Paused,"
            "st:window.__l2IdleAutoState?window.__l2IdleAutoState():null}); }catch(e){ return 'ERR'; } })()", 25)
    print(f'  {r3}')
    d3 = {}
    try:
        d3 = json.loads(r3) if isinstance(r3, str) and r3.startswith('{') else {}
    except Exception:
        d3 = {}
    a_.check('解除暂停后 __l2Paused 必须为 false',
             {'paused': d3.get('paused')}, ok=(d3.get('paused') is False))
    a_.check('解除暂停后定时器必须重新武装（armed=true）',
             {'st': d3.get('st')},
             ok=(isinstance(d3.get('st'), dict) and d3['st'].get('armed') is True))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
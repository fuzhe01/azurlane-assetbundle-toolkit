#!/usr/bin/env python3
"""§325 诊断：30s 定时器「armed 但从不播」到底卡在哪。

## 三种可能（本脚本用诊断出口区分）
```
fired=0                      ⇒ 定时器**根本没触发**
                               （headless 后台节流 / 被 clearTimeout）
fired>0 & why=paused          ⇒ 被 __l2Paused 挡住
fired>0 & why=action:*        ⇒ 被「正在播非待机动作」挡住
fired>0 & why=emptypool       ⇒ mainIdleGroups() 返回空  ← 主怀疑
fired>0 & why=playfail:*      ⇒ play() 返回 false
fired>0 & err≠null            ⇒ 回调抛异常被吞
fired>0 & why=played:*        ⇒ **正常**
```

## 同时验证「Chrome 后台节流」假设
```
加 `--disable-background-timer-throttling` 等三个参数再跑
⇒ 若这次 fired>0，则上次是节流（环境问题）
⇒ 若仍 fired=0，则产品问题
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
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_idle_30s'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--wait', type=int, default=36)
    ap.add_argument('--port', type=int, default=10620)
    ap.add_argument('--no-throttle-off', action='store_true',
                    help='不加禁节流参数（对照组）')
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    PREF = os.path.join(ROOT, '.diag', 'auto35')
    WANT_URL = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    args = [P.chrome_or_die(), '--headless=new',
            f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
            f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
            '--window-size=1400,1000']
    if not a.no_throttle_off:
        args += ['--disable-background-timer-throttling',
                 '--disable-renderer-backgrounding',
                 '--disable-backgrounding-occluded-windows']
    args.append(f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8'
                f'&_t={int(time.time()*1000)}')

    chrome_tree.launch(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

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

    # 🔴 2026-11-06（§325b）**就绪门槛必须用 cdp_wait.wait_ready**
    #    ## 事故（本轮两次）
    #    ```
    #    原来用 `while(__l2ModelRef())` 轮询，失败也照样往下跑
    #    ⇒ 诊断出口返回 null（页面根本没加载）⇒ 被误读成「fired=0 ⇒ 定时器没触发」
    #    ⇒ 这是把**探针没就绪**当成**产品缺陷**
    #    ```
    #    ## 正确判据（cdp_wait 的三件：href 正确 + readyState complete + window.GALLERY 在）
    import cdp_wait
    _ok, _secs, _last = cdp_wait.wait_ready(ev, WANT_URL, budget=240)
    print(f'  [ready] ok={_ok} {_secs}s last={_last}')
    if not _ok:
        print('[ERROR] 页面在预算内未就绪（探针故障，非产品故障）')
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 2
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    DIAG = ("(()=>{ try{ return JSON.stringify(window.__l2IdleAutoDiag"
            "?window.__l2IdleAutoDiag():null); }catch(e){ return 'ERR'; } })()")
    LOG = ("(()=>{ try{ return JSON.stringify(window.__l2AutoPlayLog||[]); }"
           "catch(e){ return 'ERR'; } })()")

    print('=' * 92)
    print(f'30s 定时器诊断{"（禁节流 OFF，对照组）" if a.no_throttle_off else "（已禁 Chrome 后台节流）"}')
    print('=' * 92)

    print('\n【① 初始】')
    r0 = ev(DIAG, 30)
    print(f'  {r0}')

    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.5)

    print(f'\n【② 真等 {a.wait} 秒…】')
    t0 = time.time()
    while time.time() - t0 < a.wait:
        left = int(a.wait - (time.time() - t0))
        if left % 12 == 0 and left > 0:
            print(f'    还剩 {left}s')
        time.sleep(1.0)

    print('\n【③ 最终诊断】')
    r1 = ev(DIAG, 30)
    print(f'  {r1}')
    print(f'  log: {ev(LOG, 25)}')

    d = {}
    try:
        d = json.loads(r1) if isinstance(r1, str) and r1.startswith('{') else {}
    except Exception:
        d = {}
    print('\n【④ 判读】')
    fired = d.get('fired') or 0
    if fired == 0:
        print('  ⚠️ fired = 0 ⇒ **定时器根本没触发**')
        print('     · 若本次加了禁节流参数仍为 0 ⇒ 产品问题（setTimeout 未被 arm 或被 clear）')
        print('     · 若只有对照组为 0 ⇒ Chrome 后台节流（环境）')
    else:
        print(f'  fired = {fired} ⇒ 定时器触发过')
        print(f'  why   = {d.get("why")}')
        print(f'  err   = {d.get("err")}')
        print(f'  pool  = {str(d.get("pool"))[:200]}')
        print(f'  cur   = {d.get("cur")}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
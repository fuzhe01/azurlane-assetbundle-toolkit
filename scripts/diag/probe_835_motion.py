#!/usr/bin/env python3
"""S507 决定性验证：8.3502 是「还在动」还是「真停住」？

## 已有事实
```
touch_idle24: [0,12, 1,1.333,8, 2.667,4, 4,0]  ⇒ 12 → 0，Duration=4.0
8.3502 落在单调区间 **30.4%** 处 ⇒ 是 tween 的中间态
idle 组要求 ButtHeart1 = 0（常量曲线 [0,0,0,8,0]）
```

## 两种解释
```
H-A 「还在动」：4 秒 clip + smooth + 物理收敛，我的轮询窗口/节奏没覆盖到
     ⇒ 判据错（要更长的窗口，或更密的采样）
H-B 「真停住」：产品把 tween 断了（例如 pins 释放时机不对）
     ⇒ 真缺陷
```

## 判据（一条就能分开）
```
在 8.35 出现后，**继续采样 10 秒**，看值是否继续下降：
  · 继续降 ⇒ H-A（只是慢）
  · 恒等不变 ⇒ H-B（真停住）
⇒ 而且要记录"最后一次变化时刻"，用来定窗口下界
```
"""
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'ougen_8'
PARAM = 'ButtHeart1'
RESET = 'touch_idle24'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_835_motion'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's507_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=' + MODEL
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10960', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10960/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL: CDP')
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        return 3
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    read = ("(()=>{try{var c=window.__l2CoreRef();"
            "var pi=c.getParameterIndex(" + json.dumps(PARAM) + ");"
            "var m=window.__l2ModelRef();"
            "var g=(m&&m.internalModel.motionManager.state.currentGroup)||'';"
            "return JSON.stringify({v:(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null,"
            "g:String(g)});}catch(e){return 'ERR';}})()")

    def snap():
        r = ev(read, 25)
        try:
            d = json.loads(r)
            return d.get('v'), d.get('g')
        except Exception:
            return None, None

    print('')
    print('=' * 78)
    print('S507 %s/%s 播 %s 后 15 秒连续采样（每 0.25s）' % (MODEL, PARAM, RESET))
    print('=' * 78)

    ev("(()=>{try{window.__l2play(" + json.dumps(RESET) + ");}catch(e){}return 1;})()", 25)
    t0 = time.time()
    rows = []
    last_change_t = None
    prev = None
    while time.time() - t0 < 15.0:
        v, g = snap()
        el = time.time() - t0
        if v is not None and prev is not None and abs(v - prev) > 0.01:
            last_change_t = el
        prev = v if v is not None else prev
        rows.append((round(el, 2), v, g))
        time.sleep(0.25)

    # 打印精简版（每 0.5s 一条）
    print('\n  t(s)   v        group')
    lastprint = -1
    for el, v, g in rows:
        if el - lastprint >= 0.5 or el == rows[-1][0]:
            print('  %-6.2f %-9s %s' % (el, v, g))
            lastprint = el

    print('')
    print('=' * 78)
    print('最后一次变化时刻: %s s' % (('%.2f' % last_change_t) if last_change_t else '无'))
    fin = rows[-1][1] if rows else None
    print('最终值: %s' % fin)
    if fin is not None and abs(fin) <= 0.05:
        print('✅ 最终到达 0 ⇒ 只是慢（H-A），窗口/节奏问题')
    elif last_change_t and last_change_t > 2.0:
        print('⚠️ 仍在变化（最后变化 %.2fs）⇒ H-A：需要更长窗口' % last_change_t)
    else:
        print('❌ 恒等不变且偏离 0 ⇒ **H-B：产品真停住（复位不彻底）**')
    print('=' * 78)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())
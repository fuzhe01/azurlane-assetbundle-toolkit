#!/usr/bin/env python3
"""S513 审核提醒的压力测试：P_STATE(30) 会不会压过 actionStatePins 同名参数？

## 为什么必须验（审核的提醒）
```
§461 初始化 Override 用 P_STATE(30) 写一次
而 actionStatePins（动作状态钉值）也用 P_STATE（index.html L9227/L9246）
⇒ **同层** ⇒ 后写覆盖 ⇒ 取决于写入顺序
⇒ 若某个动作播放时把该参数写进 pins（listener_data / state_sets 表态）
   ⇒ 可能与初始化值冲突
```

## 判据（审核给的）
```
播完各类 touch_idle / touch_drag 后，那 4 个参数是否仍 == start_value
  · 仍等 ⇒ P_STATE 无冲突 ✅
  · 不等 ⇒ 有冲突，需要重新设计优先级（例如初始化用 P_COSTUME 之上、
            或改成"每帧重申 + 让路规则"）
```

## 4 个目标参数
```
qiershazhi_2  touch_drag7   = 1
mingji_2      ParamBox      = 1
gaoxiong_7    Touch_drag9   = 2
wuqi_3        touch_drag7   = 180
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

TARGETS = [
    ('qiershazhi_2', 'touch_drag7', 1),
    ('mingji_2', 'ParamBox', 1),
    ('gaoxiong_7', 'Touch_drag9', 2),
    ('wuqi_3', 'touch_drag7', 180),
]


def probe(model, param, want, port):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag',
                        's513_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=0x08000000)
    time.sleep(0.8)

    u = URL + '?ship=' + model
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return {'err': 'CDP'}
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
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    def read_v():
        r = ev("(()=>{try{var c=window.__l2CoreRef();"
               "var pi=c.getParameterIndex(" + json.dumps(param) + ");"
               "return (pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null;}"
               "catch(e){return null;}})()", 25)
        try:
            return float(r) if r is not None else None
        except Exception:
            return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    if not ok:
        ws.close()
        return {'err': 'not-ready'}
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    base = read_v()

    # 播若干个动作（覆盖 touch_idle / touch_drag / idle 三类）
    groups = ['touch_idle1', 'touch_idle2', 'touch_drag1', 'touch_drag2',
              'idle', 'touch_idle3']
    seen = []
    for g in groups:
        ev("(()=>{try{window.__l2play(" + json.dumps(g) + ");}catch(e){}return 1;})()", 25)
        # 等 3.5s 让动作起步并可能写 pins
        time.sleep(3.5)
        v = read_v()
        seen.append({'g': g, 'v': v})

    # 最终稳定后复查
    time.sleep(2.0)
    final = read_v()

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=0x08000000)
    time.sleep(0.6)
    return {'base': base, 'seen': seen, 'final': final, 'want': want}


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_init_stress'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print('=' * 88)
    print('S513 P_STATE 与 actionStatePins 冲突压力测试')
    print('=' * 88)
    print('判据：播完各类动作后，4 个参数是否仍 == start_value\n')
    fails = []
    for i, (model, param, want) in enumerate(TARGETS):
        r = probe(model, param, want, 10990 + i * 2)
        if 'err' in r:
            print('  ❌ %-16s %-14s 探针失败: %s' % (model, param, r['err']))
            fails.append((model, param, 'probe'))
            continue
        base = r['base']
        fin = r['final']
        drift = [x for x in r['seen'] if x['v'] is not None
                 and abs(x['v'] - want) > 0.05]
        ok = (fin is not None and abs(fin - want) <= 0.05)
        print('  %s %-16s %-14s 期望=%-5s 初始=%-8s 最终=%-8s 漂移次数=%d'
              % ('✅' if ok else '❌', model, param, want, base, fin, len(drift)))
        if drift:
            print('       漂移样本: %s' % json.dumps(drift[:4], ensure_ascii=False))
        if not ok:
            fails.append((model, param, want, fin))

    print('')
    print('=' * 88)
    if fails:
        print('❌ %d/%d 有冲突 ⇒ P_STATE 需要重新设计' % (len(fails), len(TARGETS)))
        for f in fails:
            print('   ', f)
    else:
        print('✅ 全部 4 个参数在播完多类动作后仍 == start_value ⇒ **P_STATE 无冲突**')
    print('=' * 88)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
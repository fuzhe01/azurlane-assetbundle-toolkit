#!/usr/bin/env python3
"""用 `__l2play`（产品自己的播放入口）触发 `_gateSets`，再读诊断。

## 我上一版的仪器错误
直接调 `mm.startMotion(...)` —— **绕过了页面的 `play(g)`**，
而 `_gateSets` 只在 `play()` 里被调用 ⇒ 门控从未装载 ⇒ `enable=null` 是**假阴性**。

证据：`__l2GateDbg.lastG` 一直是 `'login'`（开场动作），从未变成 `touch_idle3`。

## 正确做法
用 `window.__l2play(g)`（2828 行挂的出口），它是产品自己的入口。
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'gplay')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_via_play'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='adaerbote_3')
    ap.add_argument('--act', default='touch_idle3')
    ap.add_argument('--port', type=int, default=9922)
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
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 90)
    print(f'enable 门控（用 __l2play 触发，{a.model} / {a.act}）')
    print('=' * 90)

    print(f'\n【1】__l2play 可用性: {ev("(()=>typeof window.__l2play)()", 20)}')

    print(f'\n【2】用 __l2play 播 {a.act}')
    r = ev(f"(()=>{{ try{{ return JSON.stringify({{ok: window.__l2play('{a.act}')}}); }}"
           f"catch(e){{ return JSON.stringify({{err:''+e}}); }} }})()", 30)
    print(f'  {r}')
    time.sleep(2.5)

    d = ev("(()=>JSON.stringify(window.__l2GateDbg||{missing:true}))()", 20)
    print(f'\n【3】__l2GateDbg: {d}')

    print(f'\n【4】当前门控（读 enable/ignore）')
    g = ev("(()=>JSON.stringify(window.__l2Gate(null)))()", 20)
    print(f'  {g}')

    # 挑一个白名单内 / 外各测一次
    try:
        j = json.loads(d) if isinstance(d, str) else {}
    except Exception:
        j = {}
    en = None
    gv = ev("(()=>JSON.stringify(window.__l2Gate(null)))()", 20)
    try:
        gg = json.loads(gv) if isinstance(gv, str) else {}
        en = gg.get('enable')
    except Exception:
        en = None

    print(f'\n【5】双向测（白名单内 vs 外）')
    if en and len(en) > 0:
        inside = en[0]
        # 找一个不在白名单里的动作名
        allacts = ev("""(()=>{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          return JSON.stringify(Object.keys((m.internalModel.motionManager||{}).motionGroups||{}));
        })()""", 20)
        try:
            acts = json.loads(allacts) if isinstance(allacts, str) else []
        except Exception:
            acts = []
        outside = next((x for x in acts if x not in en), None)
        print(f'  白名单内: {inside}')
        print(f'  白名单外: {outside}')
        if outside:
            r_out = ev(f"(()=>JSON.stringify(window.__l2Gate('{outside}')))()", 20)
            print(f'  → 白名单外判定: {r_out}')
        r_in = ev(f"(()=>JSON.stringify(window.__l2Gate('{inside}')))()", 20)
        print(f'  → 白名单内判定: {r_in}')
    else:
        print(f'  ⚠️ enable 仍为空（{en}）')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 若 [3] 的 hits>0 且 enN>0 ⇒ 数据装载成功，门控生效
  · 若 enN 仍为 0 但 hits>0 ⇒ 该动作确实没有 enable 数据
  · 若 cacheHasSk=false ⇒ **KEY2ROWS_CACHE 未加载**（那是更底层的问题）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

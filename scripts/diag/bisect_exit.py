#!/usr/bin/env python3
"""定位 renderLive2D 在 2839~3543 之间的提前退出点：逐个测探针出口。"""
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
PREF = os.path.join(ROOT, '.diag', 'bisect')

# (定义行, 探针名)
PROBES = [
    (2568, '__l2CoolBlocked'),
    (2572, '__l2ReactGate'),
    (2598, '__l2Gate'),
    (2676, '__l2play'),
    (2827, '__l2InitProgress'),
    (2832, '__l2IdleSet'),
    (2839, '__l2ModelRef'),
    (2850, '__l2TickerState'),
    (2862, '__l2Ticker'),
    (2915, '__l2LookLeaveBehavior'),
    (2934, '__l2LookRange'),
    (2935, '__l2LookTable'),
    (3124, '__l2GyroTable'),
    (3141, '__l2GyroErr'),
    (3149, '__l2LookTableNow'),
    (3200, '__l2LookSavedWrites'),
    (3204, '__l2LookErr'),
    (3209, '__l2LookTick'),
    (3251, '__l2StepReact'),
    (3537, '__L2_HIT'),
    (3543, '__L2_HITUSE'),
    (4030, '__l2CostumeById'),
    (4042, '__l2CostumeBoxes'),
    (4203, '__L2_HITSHOW'),
    (4259, '__l2CnOf'),
    (4271, '__l2PartCnOf'),
    (4683, '__l2ClickMany'),
    (4696, '__l2RelInfo'),
    (4913, '__l2ExecDump'),
    (5141, '__l2ReactActive'),
    (5187, '__l2PartStep'),
    (5744, '__l2ClickRule'),
]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('bisect_exit'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='gaoxiong_7')
    ap.add_argument('--port', type=int, default=9878)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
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
                    return '__EXC'
                return r.get('result', {}).get('value')
        return None

    # 等模型
    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(2)

    print('=' * 86)
    print('二分定位：逐个测探针出口（定义行 → 是否存在）')
    print('=' * 86)
    print(f'\n{"定义行":>7}  {"探针名":<26} 状态')
    print('-' * 60)
    last_ok = None
    first_bad = None
    for ln, nm in PROBES:
        v = ev(f"(()=>{{ return typeof window.{nm}; }})()", 20)
        st = str(v)
        mark = '✅' if st == 'function' else ('⚠️' if st == 'number' or st=='boolean' or st=='object' else '❌')
        print(f'{ln:>7}  {nm:<26} {st} {mark}')
        if st == 'function':
            last_ok = (ln, nm)
        elif first_bad is None:
            first_bad = (ln, nm)

    print('\n' + '=' * 86)
    print('【结论】')
    print('=' * 86)
    if last_ok and first_bad:
        print(f'  最后执行成功的: {last_ok[1]}（行 {last_ok[0]}）')
        print(f'  第一个缺失的  : {first_bad[1]}（行 {first_bad[0]}）')
        print(f'  ⇒ **断点在行 {last_ok[0]} ~ {first_bad[0]} 之间**')
    elif not first_bad:
        print('  全部存在 ⇒ 无提前退出')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""§324 验收：30 秒自动播**真的会播**（不是只查 armed/ms）。

## 为什么必须真等 30 秒
```
审核子代理指出：`verify_idle_auto.py` ⑤ 只查 `ms===30000` 和 `armed` 存在
而注释写着「30s 代价高 ⇒ 缩短验证」但**代码没做**
⇒ 假绿
```
本脚本：**真等 31 秒**，看 `__l2AutoPlayLog` 是否记录了一次自动播。

## 判据
```
① 初始 `__l2IdleAutoState().armed === true`（定时器武装）
② 31 秒后 `__l2AutoPlayLog` 长度 ≥ 1（真的播了）
③ 播的动作必须是 main_*（池 = main_1..N）
④ 阴性：不等待（立刻读）时 log 必须为空 ⇒ 证明「31秒后的记录」是等待造成的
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
PREF = os.path.join(ROOT, '.diag', 'auto30')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_idle_auto_30s'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10610)
    ap.add_argument('--wait', type=int, default=34, help='等待秒数（30s 定时 + 余量）')
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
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

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'idle auto 30s {a.model}')
    print('=' * 96)
    print('验收 §324：30 秒自动播**真的会播**')
    print('=' * 96)

    # 先播一个待机组，确保「不在动作中」（否则定时器不触发）
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.5)
    ev("(()=>{ try{ window.__l2AutoPlayLog=[]; return 1; }catch(e){ return 0; } })()", 20)

    print('\n【① 初始状态】')
    r0 = ev("(()=>{ try{ return JSON.stringify(window.__l2IdleAutoState?window.__l2IdleAutoState():null); }"
            "catch(e){ return 'ERR'; } })()", 25)
    print(f'  {r0}')
    d0 = {}
    try:
        d0 = json.loads(r0) if isinstance(r0, str) and r0.startswith('{') else {}
    except Exception:
        d0 = {}
    a_.check('定时器必须已武装（armed === true）', d0, ok=(d0.get('armed') is True))
    a_.check('毫秒数必须是 30000', d0, ok=(d0.get('ms') == 30000))

    # ④ 阴性：立刻读
    print('\n【④ 阴性：等待前 log 必须为空】')
    rn = ev("(()=>{ try{ return JSON.stringify(window.__l2AutoPlayLog||[]); }catch(e){ return 'ERR'; } })()", 20)
    print(f'  {rn}')
    a_.check('等待前 __l2AutoPlayLog 必须为空（否则下面的记录不是等待造成的）',
             rn, ok=(str(rn) == '[]' or str(rn) == 'null'))

    # ② 真等
    print(f'\n【② 真等 {a.wait} 秒…】')
    t0 = time.time()
    while time.time() - t0 < a.wait:
        left = int(a.wait - (time.time() - t0))
        if left % 10 == 0 and left > 0:
            print(f'    还剩 {left}s')
        time.sleep(1.0)

    r1 = ev("(()=>{ try{ return JSON.stringify(window.__l2AutoPlayLog||[]); }catch(e){ return 'ERR'; } })()", 30)
    print(f'  {str(r1)[:400]}')
    log = []
    try:
        log = json.loads(r1) if isinstance(r1, str) and r1.startswith('[') else []
    except Exception:
        log = []
    print(f'  自动播记录条数: {len(log)}')

    # 🔴 §327：必须读诊断出口 —— 只看 log 无法区分「没触发」与「触发了但中途 return」
    rd = ev("(()=>{ try{ const d=window.__l2IdleAutoDiag?window.__l2IdleAutoDiag():null;"
            "return JSON.stringify(d?{fired:d.fired,why:d.why,err:d.err,pool:d.pool,cur:d.cur}:null); }"
            "catch(e){ return 'ERR:'+e; } })()", 30)
    print(f'  诊断: {rd}')
    dd = {}
    try:
        dd = json.loads(rd) if isinstance(rd, str) and rd.startswith('{') else {}
    except Exception:
        dd = {}
    a_.check('定时器必须触发过（fired ≥ 1）', dd, ok=((dd.get('fired') or 0) >= 1))
    a_.check('回调不应抛异常（err 为空）', dd, ok=(dd.get('err') in (None, '', 'null')))
    a_.check('池必须非空（pool 长度 ≥ 1）',
             {'pool': dd.get('pool')},
             ok=(isinstance(dd.get('pool'), list) and len(dd.get('pool') or []) >= 1))

    a_.check(f'等 {a.wait} 秒后必须**真的播过**（log ≥ 1 条）',
             {'n': len(log), 'log': log[:3], 'why': dd.get('why')}, ok=(len(log) >= 1))

    if log:
        names = [str(x[0]) if isinstance(x, (list, tuple)) else str(x) for x in log]
        print(f'  播的动作: {names}')
        a_.check('播的必须是 main_*（池 = main_1..N）',
                 {'names': names},
                 ok=all(n.startswith('main_') for n in names))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
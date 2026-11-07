#!/usr/bin/env python3
"""读 `__l2GateDbg` 判断 enable=null 的真实原因。"""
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
PREF = os.path.join(ROOT, '.diag', 'gdbg')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_dbg_read'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='adaerbote_3')
    ap.add_argument('--port', type=int, default=9920)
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

    print('=' * 88)
    print(f'__l2GateDbg 诊断（{a.model}）')
    print('=' * 88)

    print(f'\n【1】播 touch_idle3（触发 _gateSets）')
    ev("""(()=>{const m=window.__l2ModelRef();
           try{m.internalModel.motionManager.startMotion('touch_idle3',0,3);}catch(e){}
           return 1;})()""", 20)
    time.sleep(2)

    d = ev("(()=>JSON.stringify(window.__l2GateDbg||{missing:true}))()", 20)
    print(f'\n【2】__l2GateDbg: {d}')

    g = ev("(()=>JSON.stringify(window.__l2Gate(null)))()", 20)
    print(f'\n【3】__l2Gate(null): {g}')

    if isinstance(d, str) and 'missing' not in d:
        try:
            j = json.loads(d)
        except Exception:
            j = {}
        print('\n' + '=' * 88)
        print('【判读】')
        print('=' * 88)
        ck = j.get('cacheKeys') or []
        print(f'  skKey        = {j.get("skKey")!r}')
        print(f'  cacheHasSk   = {j.get("cacheHasSk")}')
        print(f'  cacheKeys    = {ck[:12]}  (共 {len(ck)})')
        print(f'  lastG        = {j.get("lastG")!r}')
        print(f'  rowsN        = {j.get("rowsN")}')
        print(f'  hits         = {j.get("hits")}')
        print(f'  enN / igN    = {j.get("enN")} / {j.get("igN")}')
        print()
        if not j.get('cacheHasSk'):
            if not ck:
                print('  ⇒ **KEY2ROWS_CACHE 完全为空** ⇒ loadShipL2dMap 没跑或被清空')
            else:
                print(f'  ⇒ 缓存里有 {len(ck)} 个键但**不含 {j.get("skKey")!r}**')
                print(f'     缓存键样例: {ck[:8]}')
        elif j.get('hits', 0) == 0:
            print(f'  ⇒ 缓存有数据（{j.get("rowsN")} 行）但**没有 action=={j.get("lastG")!r} 的行**')
        elif j.get('enN', 0) == 0:
            print(f'  ⇒ 找到 {j.get("hits")} 行但 **enable 全为空**')
        else:
            print('  ⇒ 数据正常')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

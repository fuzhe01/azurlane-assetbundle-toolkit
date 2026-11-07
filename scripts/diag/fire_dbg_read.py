#!/usr/bin/env python3
"""诊断：读 `__l2FireDbg` 看 fireTrigger 实际收到的 t 与字段。"""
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
PREF = os.path.join(ROOT, '.diag', 'fdbg')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('fire_dbg_read'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9948)
    a = ap.parse_args()

    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    mk = row = None
    for k, rs in d.items():
        for r in rs or []:
            if not isinstance(r, dict):
                continue
            at = r.get('at') or {}
            if at.get('type') == 13 and at.get('parameter') and at.get('action'):
                mk, row = k, r
                break
        if row:
            break
    at = row['at']
    pn, want = at['parameter'], float(at['num'])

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
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={mk}&_t={int(time.time()*1000)}'],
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
    print(f'__l2FireDbg 诊断（{mk} / {row.get("draw")} / {pn}）')
    print('=' * 88)

    print(f'\n【1】设参数到远离值并 fire')
    vr = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      const lo=+core.getParameterMinimumValue(i), hi=+core.getParameterMaximumValue(i);
      const far=(Math.abs({want}-lo)>Math.abs(hi-{want}))?lo:hi;
      core.setParameterValueById('{pn}', far);
      const afterSet=+core.getParameterValueByIndex(i);
      const r=window.__l2FireTrigger('{row.get("draw")}');
      return JSON.stringify({{lo,hi,far,afterSet, fired:r,
        dbg:window.__l2FireDbg||null}});
    }})()""", 30)
    print(f'  {str(vr)[:500]}')

    print(f'\n【2】设到 num 附近再 fire')
    v2 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      core.setParameterValueById('{pn}', {want});
      const afterSet=+core.getParameterValueByIndex(i);
      const r=window.__l2FireTrigger('{row.get("draw")}');
      return JSON.stringify({{afterSet, fired:r, dbg:window.__l2FireDbg||null}});
    }})()""", 30)
    print(f'  {str(v2)[:500]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  dbg.t 若不是 13 ⇒ `__l2ActionFor` 返回的 am 丢了 type
  dbg.t 是 13 但 ok 仍 true ⇒ `if(t===13)` 分支内的判定没拦住
     ⇒ 查 am.num / am.parameter 是否为 undefined''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""为什么 `_tw` 推进正常但参数值不变：查 `paramExec` 的优先级裁决。"""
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
PREF = os.path.join(ROOT, '.diag', 'pclear')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10082)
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
                        '--window-size=1200,800',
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
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 88)
    print(f'paramExec 优先级裁决（{a.model}）')
    print('=' * 88)

    print('\n【① 当前 pins / inAction / currentGroup】')
    v = ev("""(()=>{
      const m=window.__l2ModelRef();
      const pm=(window.__costumePinsByModel||{})['ougen_8']||null;
      return JSON.stringify({
        cg: m.internalModel.motionManager.state.currentGroup,
        pins: pm? Object.keys(pm).map(k=>k+'='+pm[k]).slice(0,8) : 'none',
      });
    })()""", 25)
    print(f'  {v}')

    print('\n【② 直接调 __costumeToggle 后看 exec dump】')
    ev("(()=>{ try{ window.__costumeToggle('ShoseOff'); }catch(e){} return 1; })()", 25)
    time.sleep(0.6)
    v2 = ev("(()=>JSON.stringify(window.__l2ExecDump?window.__l2ExecDump():{no:1}))()", 25)
    print(f'  {str(v2)[:500]}')
    v3 = ev("""(()=>{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const i=c.getParameterIndex('ShoseOff');
      return JSON.stringify({v:+c.getParameterValueByIndex(i)});
    })()""", 25)
    print(f'  值: {v3}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('  · __l2ExecDump 里若有 ShoseOff 且 prio=20(P_SMOOTH) ⇒ 写入排队了')
    print('  · 若 prio=40(P_COSTUME) 另有条目 ⇒ pins 抢占')
    print('  · 若 exec 里根本没有 ShoseOff ⇒ stateApply 那段没跑到（inAction 让路）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

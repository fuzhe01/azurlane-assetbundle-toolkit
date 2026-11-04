#!/usr/bin/env python3
"""查 STOGS 里 ShoseOff 那条的 `_on/_onV/_offV` 是否已初始化。"""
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
PREF = os.path.join(ROOT, '.diag', 'stogs')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10072)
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
    print(f'STOGS 初始化核对（{a.model}）')
    print('=' * 88)

    v = ev("""(()=>{
      const out={};
      out.hasExit = typeof window.__l2Stogs;
      // 若无出口，从 STATE_TOGGLES 读
      const G=window.STATE_TOGGLES;
      if(!G) return JSON.stringify({no:'STATE_TOGGLES 未挂 window'});
      const arr=G['ougen_8']||[];
      out.n=arr.length;
      out.list=arr.filter(t=>t.id==='ShoseOff'||t.id==='Stock1').map(t=>({
        id:t.id, trigger:t.trigger, _onV:t._onV, _offV:t._offV,
        _on:t._on, _last:t._last, _costumeOwned:t._costumeOwned
      }));
      out.triggerSample=arr.slice(0,6).map(t=>t.trigger+':'+t.id);
      return JSON.stringify(out);
    })()""", 35)
    print(f'\n【STATE_TOGGLES】\n  {str(v)[:600]}')

    print(f'\n【pins 当前值】')
    v2 = ev("""(()=>{
      const pm=(window.__costumePinsByModel||{})['ougen_8']||null;
      return JSON.stringify(pm? Object.keys(pm).slice(0,10).map(k=>({k, v:pm[k]})) : {none:true});
    })()""", 25)
    print(f'  {str(v2)[:400]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    print(f'  STOGS 条数={j.get("n")}  ShoseOff: {j.get("list")}')
    if j.get('list'):
        t = (j['list'] or [{}])[0]
        if t.get('_offV') is None or t.get('_onV') is None:
            print('  ⇒ **_onV/_offV 未初始化** ⇒ toggleState 会算出错误目标')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

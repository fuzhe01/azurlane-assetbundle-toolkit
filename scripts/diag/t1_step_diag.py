#!/usr/bin/env python3
"""定位 t1_regression_check 的异常来源（逐步执行，每步单独 try）。"""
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
PREF = os.path.join(ROOT, '.diag', 't1diag')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9954)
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
                    ex = r['exceptionDetails']
                    det = ex.get('exception') or {}
                    return '__EXC:%s %s' % (det.get('className') or det.get('type'),
                                            (det.get('description') or '')[:160])
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 90)
    print(f'逐步定位（{a.model}）')
    print('=' * 90)

    steps = [
        ('S1 __l2play 类型', "(()=>typeof window.__l2play)()"),
        ('S2 coreModel', "(()=>{const m=window.__l2ModelRef();return typeof m.internalModel.coreModel;})()"),
        ('S3 Stock2 索引', "(()=>{const c=window.__l2ModelRef().internalModel.coreModel;"
                          "return c.getParameterIndex('Stock2');})()"),
        ('S4 d733 索引', "(()=>{const c=window.__l2ModelRef().internalModel.coreModel;"
                        "return c.getDrawableIndex('d733');})()"),
        ('S5 设 Stock2=1', "(()=>{const c=window.__l2ModelRef().internalModel.coreModel;"
                          "const i=c.getParameterIndex('Stock2');"
                          "c.setParameterValueById('Stock2',1);"
                          "return +c.getParameterValueByIndex(i);})()"),
        ('S6 读 d733 可见', "(()=>{const c=window.__l2ModelRef().internalModel.coreModel;"
                          "const d=c.getDrawableIndex('d733');"
                          "return d>=0? (c.getDrawableDynamicFlagIsVisible(d)?1:0) : null;})()"),
        ('S7 play touch_drag1', "(()=>{ try{ return JSON.stringify({ok:window.__l2play('touch_drag1')}); }"
                               "catch(e){ return 'ERR '+e; } })()"),
    ]
    for label, expr in steps:
        v = ev(expr, 20)
        print(f'  {label}: {str(v)[:150]}')

    print()
    print('=' * 90)
    print('【所有参数名里含 Stock 的】')
    v = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const ids=(c._model&&c._model.parameters&&c._model.parameters.ids)||[];
      return JSON.stringify(ids.filter(x=>/stock/i.test(x)));
    })()""", 20)
    print(f'  {v}')

    print(f'\n【所有 drawable 名里含 d733/d735/d461/d609 的】')
    v2 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const out={};
      for(const nm of ['d733','d735','d461','d609','d562','d569']){
        out[nm]=c.getDrawableIndex(nm);
      }
      return JSON.stringify(out);
    })()""", 20)
    print(f'  {v2}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

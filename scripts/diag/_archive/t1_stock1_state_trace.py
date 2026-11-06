#!/usr/bin/env python3
"""`Stock1` 掉回 0 的最后一层：查 `_on` / `_com` / `_costumeOwned` 的实际状态。

## 已知
```
Stock1:  播放前 0.902  → 动作期 0.002 → 0    ❌
ShoseOff: 播放前 0.956 → 动作期 1      ✅
Cloth1:  播放前 0.159  → 动作期 1      ✅
BondEyes: 播放前 0      → 动作期 1      ✅
```
四个参数 `type` 全是 2、`smooth` 全是 100 ⇒ **配置完全相同，行为不同。**

## 候选
1. `Stock1` 的 `_on` 停在 0（`stateCurOn` 算错）
2. `costumePins` 覆写了它（但 P_COSTUME=40 更高，会产生「写 0」的效果）
3. `_costumeOwned` 为 true 且 pins 里是 0

## 判据
逐项读 `_on` / `_com` / pins，并在动作期采样 commit 的**实际写入值**。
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
PREF = os.path.join(ROOT, '.diag', 'st1b')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10128)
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
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, t=60):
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

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'Stock1 掉回 0 的状态追踪（{a.model}）')
    print('=' * 92)

    def dump():
        return ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const out={};
          for(const pn of ['Stock1','ShoseOff']){
            const ix=c.getParameterIndex(pn);
            out[pn]={cur:+c.getParameterValueByIndex(ix),
                     saved:c._savedParameters? +c._savedParameters[ix]:null,
                     dbg: window.__l2TwDbg? window.__l2TwDbg(pn):null};
          }
          const pm=(window.__costumePinsByModel||{})['ougen_8']||{};
          out.pins={Stock1:pm['Stock1'], ShoseOff:pm['ShoseOff']};
          return JSON.stringify(out);
        })()""", 30)

    print(f'\n【① 初始】\n  {dump()}')

    print(f'\n【② costumeToggle Stock1】')
    ev("(()=>{ try{ window.__costumeToggle('Stock1'); }catch(e){} return 1; })()", 25)
    for i in range(3):
        time.sleep(0.4)
        print(f'  +{(i+1)*400}ms  {dump()}')

    print(f'\n【③ 播动作 touch_drag1】')
    ev("(()=>{ window.__l2CommitWatch=new Set(['Stock1','ShoseOff']);"
       "window.__l2CommitLast=null; try{ window.__l2play('touch_drag1'); }catch(e){} return 1; })()", 25)
    for i in range(4):
        time.sleep(0.35)
        print(f'  +{(i+1)*350}ms  {dump()}')
        print(f'         commit={ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 pins[Stock1] 一直是 0 而 _on 是 1 ⇒ pins 覆写了
  · 若 _on 从 1 变 0 ⇒ stateCurOn 算错（把当前值当成了目标）
  · 若 commit 里 Stock1 被写成 0 ⇒ 有别的路径在写 0''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

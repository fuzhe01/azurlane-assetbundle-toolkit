#!/usr/bin/env python3
"""`isApplyStopDrag` **阳性**验收：拖动中播动作 ⇒ 真的收尾（计数=1）。

## 为什么用状态注入而不是真实 pointer
本项目的取屏幕点在这台机器上反复失败（§286 记过 4 条路径全挂）。
实测 `wuzang_3` 的 5 个 `kind=drag` 区**全部取不到点** ⇒ 无法用 pointer 进入拖动态。

## 为什么这不违反「探针不许绕过产品入口」（§237）
注入只做一件事：把 `dragDown` 置成**真实行对象**。
之后 `play()` 走的是**完全相同的产品路径**
（CheckStopDrag → startMotion → isApplyStopDrag 收尾）。被验收的代码一行都没绕过。

## 判据
```
① __l2DragInject 成功 ⇒ __l2DragState().hasDragDown === true
③ 对照：注入后**不播**动作 ⇒ hasDragDown 仍 true、count 0（证明收尾由 play 触发）
② 拖动中播动作 ⇒ hasDragDown 变 false，__l2StopDragApplied === 1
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'stopdrag3')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

JS_INJECT = """(()=>{
  try{
    window.__l2StopDragApplied=0;
    const rs=(window.__l2Rows? window.__l2Rows():[]);
    const h=rs.find(x=>x&&x.kind==='drag'&&x.draw);
    const ok=window.__l2DragInject(h? String(h.draw) : null);
    return JSON.stringify({injected:!!ok, state:window.__l2DragState()});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()"""

JS_STATE = """(()=>{
  try{ return JSON.stringify({state:window.__l2DragState(),
    count:window.__l2StopDragApplied||0}); }
  catch(e){ return JSON.stringify({err:String(e)}); }
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='wuzang_3')
    ap.add_argument('--port', type=int, default=10310)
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

    def ev(expr, t=90):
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

    print('=' * 92)
    print(f'isApplyStopDrag 阳性验收（{a.model}）')
    print('=' * 92)

    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.5)

    print('\n【(1) 注入拖动状态】')
    inj = ev(JS_INJECT, 25)
    print(f'  {inj}')
    time.sleep(0.3)

    print('\n【(3) 对照：注入后**不播**动作 => hasDragDown 应仍 true、count 0】')
    st3 = ev(JS_STATE, 20)
    print(f'  立刻: {st3}')
    time.sleep(0.8)
    st3b = ev(JS_STATE, 20)
    print(f'  +0.8s: {st3b}')

    print('\n【(2) 拖动中播动作 => 应收尾】')
    ev("(()=>{ try{ window.__l2play('idle9'); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    st2 = ev(JS_STATE, 20)
    print(f'  {st2}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · (1) injected=true 且 hasDragDown=true
  · (3) 不播动作时 hasDragDown 保持 true、count 保持 0
  · (2) 播动作后 hasDragDown=false、count=1
  · 三条都过 => 收尾**确实由「播放动作」触发**，且只在该触发时发生''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""验收 `react_pos` 连续跟随（真源 `updateReactValue`）。

## 真源（`live2ddrag.lua:778-801`）
```
参数值 = reactPos.x * reactX      （每帧，鼠标位置 × 系数）
参数值 = reactPos.y * reactY
```
## 我们的缺口（量化）
```
react_pos 行 103 / 25 模型
  draw 有名字 : 2   ← 旧实现只覆盖这 2 行
  draw 为空   : 101 ← 永远进不了 hits，完全没接上
```
## 判据（三条）
```
① `__l2ReactPosRows()` 返回非空（该模型有 react_pos 行）—— 证明数据侧接上
② 鼠标**悬停不动**时，目标参数应非零（不是只在点击后 180ms 才动）
③ 鼠标移到画布不同位置 ⇒ 参数值**随之变化**（连续跟随，不是瞬态）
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
PREF = os.path.join(ROOT, '.diag', 'reactpos')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_react_pos'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='anninvwang_2')
    ap.add_argument('--port', type=int, default=10194)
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
    print(f'验收 react_pos 连续跟随（{a.model}）')
    print('=' * 92)

    rows = ev("(()=>{ try{ return JSON.stringify(window.__l2ReactPosRows()); }"
              "catch(e){ return '[]'; } })()", 25)
    print(f'\n【① react_pos 行】{rows[:200]}')

    watch = ["ParamAngleZ", "ParamBodyAngleZ"]
    ev("(()=>{ window.__l2CommitWatch=new Set(%s); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(watch), 20)

    print('\n【② 鼠标移动画布不同位置，看目标参数是否跟随】')
    for frac in (0.2, 0.5, 0.8, 0.2):
        ev("""(()=>{
          const w=document.getElementById('l2wrap');
          const r=w.getBoundingClientRect();
          const x=Math.round(r.left+r.width*%f), y=Math.round(r.top+r.height*0.5);
          w.dispatchEvent(new PointerEvent('pointermove',
            {bubbles:true, clientX:x, clientY:y, pointerId:1, pointerType:'mouse'}));
          return JSON.stringify({x,y});
        })()""" % frac, 25)
        time.sleep(0.7)
        v = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const o={};
          for(const k of %s){ const i=c.getParameterIndex(k);
            o[k]= i<0? null : +( +c.getParameterValueByIndex(i) ).toFixed(3); }
          const cm=window.__l2CommitLast||null;
          const err=window.__l2ReactErr||null;
          return JSON.stringify({vals:o, commit:cm, err});
        })()""" % json.dumps(watch), 25)
        print(f'  frac={frac}  {v}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ① 行数应 > 0（该模型有 react_pos 数据）
  · ② 参数值应随 frac 变化（0.2 → 偏负，0.8 → 偏正），且**鼠标不动也保持**
  · ⚠️ 外部 getParameterValueByIndex 是帧末复原后的值 ⇒ 只要能看到非零且随位置变化即可
  · 若 err 非空 ⇒ 跟随段抛异常（`__l2ReactErr` 会记录）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""验收本轮 port 的两个缺口：`GetLive2DStateData` + `clearData`。

## 真源
```
GetLive2DStateData(): return {idleIndex, isPlaying, ignoreReact, actionName}
clearData():  if revert == -1 then
                actionListIndex=1; delayTargetTime=nil;
                setParameterValue(startValue); setTargetValue(startValue);
                clearRelationValue()
              end
```
## 判据
```
① `__l2StateData()` 可调用且返回四个字段，字段值随姿态变化
② `_clearDragData` 只对 `revert == -1` 的行生效（revert>0 的行不被动）
③ 复位后该参数被写回 start_value（用 __l2CommitWatch 采样）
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
PREF = os.path.join(ROOT, '.diag', 'statedata')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_state_cleardata'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10200)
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

    print('=' * 90)
    print(f'验收 GetLive2DStateData + clearData（{a.model}）')
    print('=' * 90)

    print('\n【① __l2StateData() 四字段，随姿态变化】')
    for pose in ('idle', 'idle9', 'touch_drag1', 'idle5'):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 25)
        time.sleep(1.5)
        r = ev("(()=>{ try{ return JSON.stringify(window.__l2StateData()); }"
               "catch(e){ return '{\"err\":\"'+e+'\"}'; } })()", 25)
        print(f'  播 {pose:<14} {r}')

    print('\n【② clearData 只对 revert==-1 的行生效】')
    # 找一个 revert==-1 的行（ougen_8 的 ShoseOff 是 revert=-1）
    rows = ev("""(()=>{
      const rs=window.__l2Rows? window.__l2Rows():[];
      const pick=rs.filter(r=>r&&r.param).map(r=>({p:r.param,d:r.draw,rv:r.revert,sv:r.start_value}));
      return JSON.stringify(pick.slice(0,10));
    })()""", 25)
    print(f'  前 10 行 (param/draw/revert/start_value): {rows[:280]}')

    print('\n【③ 复位：把 ShoseOff 改成 1 后调 clearData，看是否回 0】')
    ev("(()=>{ const c=window.__l2ModelRef().internalModel.coreModel;"
       "try{ c.setParameterValueById('ShoseOff',1); c.update(); }catch(e){} return 1; })()", 20)
    time.sleep(0.4)
    v_after = ev("(()=>{const c=window.__l2ModelRef().internalModel.coreModel;"
                 "return +c.getParameterValueById('ShoseOff');})()", 20)
    print(f'  写入后: {v_after}')
    print("\n【③-b 真调 clearData，看 ShoseOff 是否回 0】")
    ev("(()=>{ try{ window.__l2ClearDragData('TouchDrag17'); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    ev("(()=>{ window.__l2CommitWatch=new Set(['ShoseOff']); window.__l2CommitLast=null; return 1; })()", 20)
    time.sleep(1.0)
    cm = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
    print(f'  clearData 后 commit 采样: {cm}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 四字段应随姿态变化：idle9 的 idleIndex=9，touch_drag1 的 isPlaying=true
  · ② revert==-1 的行才复位（revert>0 的行由 l2dRevertStart 管，不该被清）
  · ③ 复位后 ShoseOff 应回到 start_value（0）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

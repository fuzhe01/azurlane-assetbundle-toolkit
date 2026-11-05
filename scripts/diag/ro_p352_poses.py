#!/usr/bin/env python3
"""只读：#3 的真相 —— `idle` 一只鞋 / `idle9` 两只鞋，是不是**真源本来如此**？

## 决定性实测（`ro_idle_vs_idle9.py`）
```
idle  进入时 Saved_Param352 = **0**
       点 ShoseOff → 194/195 隐、468/840 显、**612 始终 0**（只换一只）
idle9 进入时 Saved_Param352 = **1**
       点 ShoseOff → 194/195 显、**612 变 1**（两只齐全）→ 再点 → 612 回 0
```

## 关键事实
```
① Param352 **不被任何 motion3 驱动**（离线扫 55 个动作，0 命中）
   但第 2243 行实测记录：播 idle9 后 Param352=1
   ⇒ 说明它来自 **idle9 的构图写入**（T3 那段的 `_curveSets` 机制）
② Param352 不在 ship_l2d.json（真源业务层无配置）
③ Param352 驱动集含 612；ShoseOff 驱动集也含 612
   ⇒ 612 的最终 opacity = **两者 keyform 的组合**
```

## 本脚本要回答
`idle` 下点 ShoseOff 时，`Param352` 是否**应该**跟着变？

**判据**：查 `Param352` 在所有姿态的初始值分布。
```
若 Param352 只在 idle8/idle9 这类「特写变体」里为 1，其余姿态为 0
⇒ 它是**变体构图参数**，点击不该改它 ⇒ idle 一只鞋是**真源行为**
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'p352')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

POSES = ['idle', 'idle2', 'idle3', 'idle4', 'idle8', 'idle9', 'idle5',
         'touch_drag1', 'touch_idle14', 'home', 'mail', 'login', 'complete']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10170)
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'只读：Param352 在各姿态的初始值（{a.model}）')
    print('=' * 94)
    print('  （若它只在 idle8/idle9 为 1 ⇒ 它是变体构图参数，点击不该改它）')

    for pose in POSES:
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        time.sleep(2.0)
        v = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const gs=(k)=>{ const i=c.getParameterIndex(k);
                          return i<0?null:(c._savedParameters? +c._savedParameters[i]:null); };
          const cg=(m.internalModel.motionManager.state||{}).currentGroup||'';
          // 鞋件
          const bits={};
          for(const i of [194,195,468,840,612]){
            try{ bits[i]=+c.getDrawableOpacity(i).toFixed(2); }catch(e){}
          }
          return JSON.stringify({cg, p352:gs('Param352'), shoes:bits});
        })()""", 30)
        try:
            j = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            j = {}
        print(f'  {pose:<14} cg={j.get("cg"):<14} Param352={str(j.get("p352")):<6} '
              f'鞋件op={j.get("shoes")}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · 若 Param352=1 只出现在 idle8/idle9（特写变体）⇒ **它是变体构图参数**
     ⇒ 点击 ShoseOff 不该改它 ⇒ 「idle 一只鞋」是游戏真实行为，不是我们的 bug
  · 若多个姿态都是 1 ⇒ 差异来源另有其他
  · 关键：真源 ship_l2d.json 里 ShoseOff 只映射 ShoseOff 一个参数（§261 已证）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

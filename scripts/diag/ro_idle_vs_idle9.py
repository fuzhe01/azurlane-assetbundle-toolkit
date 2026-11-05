#!/usr/bin/env python3
"""只读：#3 idle vs idle9 下 ShoseOff / Param352 / 612 的实际状态对比。

## 用户实测报告（关键线索）
```
idle  的 TouchDrag17 → 只控**一只**鞋   （错误）
idle9 的 TouchDrag17 → 控**两只**鞋     （正确）
```
同一个区、同一个参数，只在**姿态**不同时行为不同
⇒ 说明有**姿态相关的隐藏状态**在起作用。

## 已知
```
ShoseOff 驱动集含 612
Param352 驱动集也含 612  ⇒ 612 的最终 opacity = 两参数 keyform 的组合
Param352 **不被任何 motion3 驱动**（实测 0 个动作含它）
```
⇒ 所以 `Param352` 的值只能来自：游戏代码 set / 默认值 / **我们自己的 pins**

## 本判据（只读）
对 `idle` 和 `idle9` 各取：
```
① Param352 当前值 + `_savedParameters` 里的值（避开 loadParameters 复原）
② 612 的 opacity
③ 点击 ShoseOff 前后这两者的变化
④ 612 与另一只鞋（194/195 或 468/840）的可达性
```
**⚠️ 必须用 `commit` 内采样读 Param352**，外部读会被复原（第 4 次踩过）。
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
PREF = os.path.join(ROOT, '.diag', 'idlecmp')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

SHOE_BITS = [194, 195, 468, 469, 612, 837, 840, 841]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10168)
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
    print(f'只读：idle vs idle9 的 ShoseOff/Param352/612 对比（{a.model}）')
    print('=' * 94)

    def snapshot():
        return ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const out={cg:(m.internalModel.motionManager.state||{}).currentGroup||''};
          const gv=(k)=>{ const i=c.getParameterIndex(k); return i<0?null:+c.getParameterValueByIndex(i); };
          const gs=(k)=>{ const i=c.getParameterIndex(k);
                          return i<0?null:(c._savedParameters? +c._savedParameters[i]:null); };
          out.Saved_ShoseOff=gs('ShoseOff'); out.Saved_Param352=gs('Param352');
          out.Cur_ShoseOff=gv('ShoseOff'); out.Cur_Param352=gv('Param352');
          const bits=[];
          for(const i of %s){
            let op=null, vis=null;
            try{ op=+c.getDrawableOpacity(i); }catch(e){}
            try{ vis=!!c.getDrawableDynamicFlagIsVisible(i); }catch(e){}
            bits.push({i, op: op===null?null:+op.toFixed(3), vis});
          }
          out.bits=bits;
          return JSON.stringify(out);
        })()""" % json.dumps(SHOE_BITS), 40)

    for pose in ('idle', 'idle9'):
        print(f'\n【姿态 {pose}】')
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        time.sleep(3.0)
        s = snapshot()
        print(f'  进入后: {str(s)[:700]}')

        # 点 ShoseOff 热区
        print(f'\n  点击 ShoseOff 热区…')
        pt = ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          const r=wrap.getBoundingClientRect();
          const step=8;
          for(let y=r.top+step; y<r.bottom; y+=step){
            for(let x=r.left+step; x<r.right; x+=step){
              const h=window.__costumeHit? window.__costumeHit(x,y):null;
              const id=h? (h.id||h):null;
              if(id==='ShoseOff') return JSON.stringify({x:+x.toFixed(0), y:+y.toFixed(0)});
            }
          }
          return null;
        })()""", 180)
        print(f'    找到点: {pt}')
        if not pt:
            print('    ⚠️ 该姿态画布内找不到 ShoseOff 可点区')
            continue
        try:
            j = json.loads(pt) if isinstance(pt, str) else {}
            cx, cy = j.get('x'), j.get('y')
        except Exception:
            continue

        ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
            clientX:%d, clientY:%d, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)});
          wrap.dispatchEvent(mk('pointerdown'));
          try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
            clientX:%d, clientY:%d, pointerId:1, button:0})); }catch(e){}
          return 1;
        })()""" % (cx, cy, cx, cy), 30)
        for i in range(3):
            time.sleep(0.4)
            s2 = snapshot()
            print(f'    +{(i+1)*400}ms: {str(s2)[:700]}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · 对比两姿态的 `Saved_Param352`：
      若 idle 下是 0、idle9 下是 1 ⇒ **Param352 的值就是差异来源**
  · 对比 612 的 op：
      若 idle 下点 ShoseOff 后 612 仍 0、idle9 下变 1 ⇒ 612 靠 Param352 而非 ShoseOff
  · 若两姿态 Param352 都 0 但 612 表现不同 ⇒ 差异在 keyform 的姿态依赖（更复杂）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == '__main__':
    sys.exit(main())

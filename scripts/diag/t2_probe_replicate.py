#!/usr/bin/env python3
"""完整复现 `build_param_drawables.py` 的 PROBE_JS，逐姿态看 `ShoseOff` 为何漏掉。

## 已排除
```
页面 5 秒就绪、hasShose=true、模型确是 ougen_8（582 参数）   ✅ 12s 够
产品运行时 ShoseOff 当前姿态驱动 9 件                        ✅ 能测到
costume_params['ougen_8'] 有 13 项                           ✅ 有输入
```
⇒ 唯一剩下的差异：**PROBE_JS 在 6 个姿态里循环，每次先 `__l2play(pose)` 再测。**

## 可疑点
`PROBE_JS` 第 86-94 行：
```js
c.setParameterValueByIndex(ix, lo); c.update();
const A = snap();
c.setParameterValueByIndex(ix, hi); c.update();
const B = snap();
...
c.setParameterValueByIndex(ix, cur);
```
**若动作正在播（`__l2play` 之后 2.2 秒仍有 motion 在跑），
`s c.update()` 会被 motion 曲线覆盖掉设值** ⇒ A/B 都是曲线值 ⇒ 差 0 ⇒ 判为「无驱动」。

⇒ 这与我前几轮踩的坑是同一族：**动作曲线每帧覆盖手动设值**。

## 本脚本验证
在 `idle` 姿态下，完全不 `__l2play`，只做 set→update→snap，看能否测出 ShoseOff 的驱动集。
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
PREF = os.path.join(ROOT, '.diag', 't2probe')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_probe_replicate'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10002)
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

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:130]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'复现 PROBE_JS 的 6 姿态循环（{a.model}）')
    print('=' * 92)

    v = ev("""(async()=>{
      const w = ms => new Promise(r=>setTimeout(r,ms));
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const N=c.getDrawableCount();
      const snap=()=>{
        const a=new Float64Array(N*3);
        for(let i=0;i<N;i++){
          try{ const p=c.getDrawableVertexPositions(i);
            a[i*3]=p&&p.length?p[0]:0; a[i*3+1]=p&&p.length?p[1]:0; }catch(e){}
          let op=1; try{ op=c.getDrawableOpacity(i); }catch(e){}
          a[i*3+2]=op;
        }
        return a;
      };
      const IDS=['ShoseOff','Stock1','Stock2','Cloth1','BondEyes','MoveCamera'];
      const POSES=['idle','touch_drag3','touch_idle18','touch_idle14','home','mail'];
      const perPose={};
      for(const pose of POSES){
        try{ if(window.__l2play) window.__l2play(pose); }catch(e){}
        await w(2200);
        const cg=m.internalModel.motionManager.state.currentGroup;
        const r={cg, drives:{}};
        for(const pid of IDS){
          const ix=c.getParameterIndex(pid);
          if(ix<0){ r.drives[pid]='NO_PARAM'; continue; }
          const lo=c.getParameterMinimumValue(ix), hi=c.getParameterMaximumValue(ix);
          const cur=c.getParameterValueByIndex(ix);
          try{ c.setParameterValueByIndex(ix, lo); c.update(); }catch(e){}
          const A=snap();
          try{ c.setParameterValueByIndex(ix, hi); c.update(); }catch(e){}
          const B=snap();
          let n=0;
          for(let i=0;i<N;i++){
            if(Math.abs(A[i*3]-B[i*3])>1e-3 || Math.abs(A[i*3+1]-B[i*3+1])>1e-3
               || Math.abs(A[i*3+2]-B[i*3+2])>0.05) n++;
          }
          try{ c.setParameterValueByIndex(ix, cur); }catch(e){}
          r.drives[pid]=n;
        }
        perPose[pose]=r;
      }
      return JSON.stringify(perPose);
    })()""", 90)

    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    print(f'\n  逐姿态驱动集（PROBE_JS 同逻辑）')
    for pose, r in j.items():
        if not isinstance(r, dict):
            continue
        d = r.get('drives') or {}
        print(f'\n  【{pose}】cg={r.get("cg")}')
        for k, n in d.items():
            print(f'    {k:<14} 驱动 {n} 件' if n != 'NO_PARAM' else f'    {k:<14} 参数不存在')

    print()
    print('=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若**每个姿态** ShoseOff 都是 0 件 ⇒ PROBE_JS 里 set 被 motion 覆盖 ⇒ 探测失效
  · 若至少一个姿态 >0 ⇒ 探测应能写进产物 ⇒ 产物缺失另有原因（如当时跑的是旧 costume_params）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

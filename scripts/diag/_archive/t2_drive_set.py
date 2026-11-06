#!/usr/bin/env python3
"""查 `ougen_8` 的装扮参数为什么探测不到（离线诊断 + 单模型复现）。

## 已确认的事实
```
产物 param_drawables.json:
  ougen_8    350 键 —— 全是 All_X / BG_White* / BrokenHair_* 等
              装扮参数 0/13 命中     ← 问题所在
  aersasi_3  16/16 命中              ← 对照组：正常
```
⇒ **不是通用缺陷，是 `ougen_8` 特有的。**

## 两种可能
| # | 原因 |
|---|---|
| A | 探测脚本运行时页面上加载的不是 `ougen_8`（url 参数/缓存问题）|
| B | 装扮参数在探测的 6 个姿态里**都不驱动任何 drawable**（值设到 min/max 无变化）|

## 判据：单模型复现，直接看 `getParameterIndex('ShoseOff')` 与驱动集
（离线可定 py-moc3 层面，但如果要验证「驱动集」必须走运行时）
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
PREF = os.path.join(ROOT, '.diag', 't2drv')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9998)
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
    print(f'{a.model}：装扮参数的驱动集（探测脚本的核心判据）')
    print('=' * 92)

    # 逐个装扮参数测驱动集（与 PROBE_JS 同逻辑，但只测一个姿态）
    v = ev("""(()=>{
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
      const ids=['ShoseOff','Stock1','Stock2','Cloth1','Cloth2','Cloth3',
                 'BondEyes','BondMouth','ChestMoney','NeckMoney','MoveCamera',
                 'ShowStar','L2dPlusShowStar'];
      const out={};
      for(const pid of ids){
        const ix=c.getParameterIndex(pid);
        if(ix<0){ out[pid]={missing:true}; continue; }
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
        try{ c.update(); }catch(e){}
        out[pid]={lo,hi,drives:n};
      }
      return JSON.stringify(out);
    })()""", 90)
    print(f'\n【驱动集（当前姿态）】')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    for k, val in j.items():
        if isinstance(val, dict) and val.get('missing'):
            print(f'  {k:<18} ❌ 参数不存在')
        elif isinstance(val, dict):
            mark = '✅' if val.get('drives', 0) > 0 else '❌ **0 件**'
            print(f'  {k:<18} [{val.get("lo")}, {val.get("hi")}]  驱动 {val.get("drives")} 件  {mark}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    zero = [k for k, val in j.items() if isinstance(val, dict) and val.get('drives') == 0]
    miss = [k for k, val in j.items() if isinstance(val, dict) and val.get('missing')]
    print(f'  参数不存在: {len(miss)} 个 {miss}')
    print(f'  **驱动 0 件**（探测不到映射的原因）: {len(zero)} 个 {zero}')
    print()
    if miss:
        print('  ⇒ 参数名不存在 ⇒ 页面加载的模型不对（可能不是 ougen_8）')
    elif zero:
        print('  ⇒ 这些参数在**当前姿态**下不驱动任何 drawable ⇒')
        print('     探测脚本必须换姿态（PROBE_JS 里的 POSES 是 idle/touch_drag3/touch_idle18/touch_idle14/home/mail）')
        print('     → 需验证换个姿态是否能测出驱动集')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

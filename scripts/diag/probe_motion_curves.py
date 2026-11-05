#!/usr/bin/env python3
"""探测：如何**同步**拿到某个动作组驱动的参数 Id 清单。

## 为什么需要
修「心形不该被固定」的关键判据是：
```
动作播放中，**曲线正在驱动的参数** → 不写 pins（让曲线自己跑渐显）
动作播放中，**曲线不驱动的参数**   → 照写 pins（否则点了没反应）
```
⇒ 必须能在 `stateApply`（每帧、同步）里查到「该动作组驱动了哪些参数」。

## 本脚本探测三条候选路径
```
① motionManager.definitions[group] 里有没有 `_curves` / `curves`
② 已加载的 Motion 实例（motionManager._motions 或类似）能否读参数 Id
③ 直接从 motion3.json 缓存（本页有没有存）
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
PREF = os.path.join(ROOT, '.diag', 'curves')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10390)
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
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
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
    print('探测：如何同步拿到「动作组驱动的参数 Id」')
    print('=' * 92)

    print('\n【① definitions[group] 的结构】')
    r = ev("""(()=>{
      try{
        const mm=window.__l2ModelRef().internalModel.motionManager;
        const d=(mm.definitions||{})['touch_idle11'];
        if(!d) return 'no-def';
        const one=d[0]||{};
        return JSON.stringify({keys:Object.keys(one),
          hasCurves: ('_curves' in one)||('Curves' in one),
          file:String(one.File||''), sample:one});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(r)[:500]}')

    print('\n【② motionManager 上可利用的字段】')
    r2 = ev("""(()=>{
      try{
        const mm=window.__l2ModelRef().internalModel.motionManager;
        const out={};
        for(const k of Object.keys(mm)){
          const v=mm[k];
          out[k]= Array.isArray(v)? ('arr['+v.length+']') : (typeof v);
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(r2)[:500]}')

    print('\n【③ 当前 motion 实例上可读的字段】')
    r3 = ev("""(()=>{
      try{
        const im=window.__l2ModelRef().internalModel;
        const mm=im.motionManager;
        const cur=(mm.state||{}).currentGroup||'';
        const m=mm._motions && mm._motions[0];
        const tgt = m || (mm.currentMotion) || null;
        if(!tgt) return JSON.stringify({cur:cur, motionsKeys:mm._motions? Object.keys(mm._motions).slice(0,5):null});
        const out={cur:cur, cls:String(tgt.constructor&&tgt.constructor.name||'')};
        for(const k of Object.keys(tgt)) out[k]= Array.isArray(tgt[k])? ('arr['+tgt[k].length+']') : (typeof tgt[k]);
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(r3)[:500]}')

    print('\n【④ 页面自己有没有缓存 motion json 的参数表】')
    r4 = ev("""(()=>{
      try{
        const keys=Object.keys(window).filter(k=>/motion|curve|paramset/i.test(k));
        return JSON.stringify(keys.slice(0,20));
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(r4)[:300]}')

    print('\n【⑤ 直接 fetch motion3.json 能否拿到（异步，但可预算缓存）】')
    r5 = ev("""(async()=>{
      try{
        const u='/gallery_v2/../Live2D/ougen_8/motion/touch_idle11.motion3.json';
        const res=await fetch(u);
        if(!res.ok) return 'http-'+res.status;
        const j=await res.json();
        const ids=(j.Curves||[]).filter(c=>c&&c.Target==='Parameter').map(c=>c.Id);
        return JSON.stringify({ok:true, n:ids.length, heart:ids.filter(x=>/Heart|Kiss/i.test(x))});
      }catch(e){ return 'ERR:'+e; }
    })()""", 40)
    print(f'  {str(r5)[:300]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

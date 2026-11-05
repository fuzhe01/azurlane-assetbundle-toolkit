#!/usr/bin/env python3
"""查「某参数是否真的驱动可见 drawable」—— 验证机制写入是否有画面效果。

## 为什么需要
§290/§292 已经把「type=7 监听事件 → 参数写入」跑通（`commit={"ButtHeart1":12}`）。
但**参数被写入 ≠ 画面有变化**：
```
如果该参数不驱动任何可见 drawable（或被某条更硬的曲线/物理压住），
用户仍然「看不到唇印/心形」⇒ 看起来像没修好
```
## 做法（运行时，不靠静态文件）
```
① Cubism core 里每个 drawable 的顶点输入来自参数；
   用 `core.getDrawableDynamicFlagIsVisible(i)` 查可见性，
   再用「把参数从 min 拉到 max、看该 drawable 的顶点/不透明度是否变」来判因果。
② 更简单可靠：用 `core.getDrawableOpacity(i)` 在参数 min/max 两端的值做差分。
   若两端无差异 ⇒ 该参数对可见性无影响。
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
PREF = os.path.join(ROOT, '.diag', 'paramdraw')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='ButtHeart1')
    ap.add_argument('--port', type=int, default=10292)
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

    def ev(expr, t=120):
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
    print(f'查参数 {a.param} 是否真的驱动可见 drawable（{a.model}）')
    print('=' * 92)

    print('\n【① 该参数存在吗？范围多大？】')
    d = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const i=c.getParameterIndex(%s);
        if(i<0) return JSON.stringify({exists:false});
        return JSON.stringify({exists:true, idx:i,
          min:+c.getParameterMinimumValue(i), max:+c.getParameterMaximumValue(i),
          def:+c.getParameterDefaultValue(i),
          cur:+c.getParameterValueByIndex(i)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(a.param), 30)
    print(f'  {d}')

    print('\n【② 把参数拉到 min / max，看各 drawable 的不透明度差分】')
    diff = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex(%s);
        if(pi<0) return JSON.stringify({err:'no param'});
        const lo=c.getParameterMinimumValue(pi), hi=c.getParameterMaximumValue(pi);
        const n=c.getDrawableCount();
        /* 基线：min 时所有 drawable 的 opacity */
        const snap=(v)=>{ c.setParameterValueByIndex(pi, v); c.update();
          const o=[]; for(let i=0;i<n;i++) o.push(+c.getDrawableOpacity(i)); return o; };
        const A=snap(lo), B=snap(hi);
        const changed=[];
        for(let i=0;i<n;i++){
          if(Math.abs(A[i]-B[i])>0.01){
            let nm='';
            try{ nm=String(c.getDrawableId(i)); }catch(e){}
            changed.push({i, minOpacity:+A[i].toFixed(3), maxOpacity:+B[i].toFixed(3), name:nm});
          }
        }
        /* 复位 */
        c.setParameterValueByIndex(pi, c.getParameterDefaultValue(pi)); c.update();
        return JSON.stringify({drawableCount:n, changedCount:changed.length,
          changed:changed.slice(0,12)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(a.param), 60)
    print(f'  {str(diff)[:600]}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ① exists=true 且 min/max 有意义 ⇒ 参数在模型里
  · ② changedCount > 0 ⇒ **该参数真的驱动可见变化**（画面应该能看到）
    changedCount == 0 ⇒ 参数写了但**没有任何可见效果** ⇒ 那就要查
                        ① 是否被别的曲线/物理压住
                        ② 该参数驱动的 drawable 是否恒不可见
                        ③ 是否需要配合别的参数（如透明度/位移双参数）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

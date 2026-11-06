#!/usr/bin/env python3
"""判「一只鞋」：这 4 个 `ShoseOff=0` 时可见的图元，到底覆盖**两只脚**还是**一只脚**。

## 判据（几何，不靠肉眼）
```
每个 drawable 的顶点包围盒 (x0,y0,x1,y1)。
若 4 个图元聚成 **两簇**（x 范围明显分开）⇒ 两只鞋都在 ⇒ 缺陷不在"缺一只"
若 4 个图元全部落在**同一簇**（x 范围高度重叠）⇒ 只有一只鞋的位置有内容
⇒ 那就是「一只鞋」

⚠️ 坐标系：`getDrawableVertexPositions` 返回 **V（画布中心原点、y 向上）**
   必须按 §286 的口径，不要混用 toLocal 的 P 空间。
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
PREF = os.path.join(ROOT, '.diag', 'oneshoe3')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10398)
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
    print(f'判「一只鞋」：4 个可见图元的几何分布（{a.model}）')
    print('=' * 92)

    for shoeOff in (0, 1):
        print(f'\n【ShoseOff = {shoeOff}】')
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const pi=c.getParameterIndex('ShoseOff');"
           "if(pi>=0) c.setParameterValueByIndex(pi,%d); c.update(); return 1; }catch(e){ return 0; } })()"
           % shoeOff, 25)
        time.sleep(0.4)
        r = ev("""(()=>{
          try{
            const c=window.__l2ModelRef().internalModel.coreModel;
            const n=c.getDrawableCount();
            const out=[];
            for(let i=0;i<n;i++){
              let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
              if(!/ArtMesh25[5-8]|ArtMesh676|ArtMesh315/.test(nm)) continue;
              const op=+c.getDrawableOpacity(i).toFixed(3);
              /* 顶点包围盒（V 空间） */
              let bb=null;
              try{
                const vp=c.getDrawableVertexPositions(i);
                if(vp&&vp.length){
                  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
                  for(let k=0;k+1<vp.length;k+=2){
                    const x=vp[k], y=vp[k+1];
                    if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;
                  }
                  bb={x0:+x0.toFixed(2),y0:+y0.toFixed(2),x1:+x1.toFixed(2),y1:+y1.toFixed(2),
                      cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2),
                      w:+(x1-x0).toFixed(2), h:+(y1-y0).toFixed(2), nv:vp.length/2};
                }
              }catch(e){}
              out.push({idx:i, name:nm, op:op, bb:bb});
            }
            return JSON.stringify(out);
          }catch(e){ return 'ERR:'+e; }
        })()""", 40)
        arr = []
        try:
            arr = json.loads(r) if isinstance(r, str) else []
        except Exception:
            arr = []
        for x in arr:
            print(f'    {x}')

        vis = [x for x in arr if x.get('op', 0) > 0.01 and x.get('bb')]
        if vis:
            xs = [x['bb']['cx'] for x in vis]
            print(f'  ⇒ 可见 {len(vis)} 个，中心 x = {xs}')
            if len(xs) >= 2:
                print(f'     x 跨度 = {round(max(xs)-min(xs),2)}'
                      f'（若 <2 说明全在一处 ⇒ 只有一只鞋的位置有内容）')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 ShoseOff=0 时可见图元的 x 中心**分两簇**（跨度大）⇒ 两只鞋都在，缺陷不在这里
  · 若全部**聚在一处**（跨度很小）⇒ 该参数只控制一个位置的鞋 ⇒ 另一只鞋由别的机制
  · 对比 =0 与 =1 两组可见图元的位置，能看出「脱鞋」到底换了哪一块''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

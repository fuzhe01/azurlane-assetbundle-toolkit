#!/usr/bin/env python3
"""定案：`ShoseOff` 如何控制「两只鞋」—— 分左右两侧逐档位测。

## 上一轮为什么漏了
```
我只做了「min→max 的 opacity 差分」⇒ 只看到左侧 4 个件的显隐
完全漏掉了 **顶点位移** 通道（右侧 ArtMesh843/833/848 是 dx/dy 在变）
⇒ **TODO T7 早就记过这条**：Param233「顶点位移有效、可见性无效」
   ⇒ 判据必须**同时测 opacity 与顶点**，不能只看一个
```
## 本轮实测已知（`diag_shoe_region.py`）
```
ShoseOff range=[-1,1]，受影响 11 个图元：
  左：ArtMesh255/256/257/676/258/315  → dop=1（纯显隐）+ dx/dy 小幅
  右：ArtMesh843(8.59,1.27)/833(8.23,0.62)/848(8.23,0.62) → dop=0 但 dx/dy 在动
      ArtMesh917/311 → dx=24.4 dy=89（远离正常范围，可能是被隐藏的备用件）
```
## 本脚本
```
① 分档位扫描 ShoseOff（-1, -0.5, 0, 0.5, 1），记录**左右两侧**每档的
   opacity + 顶点中心
② 结论：它到底是「左右两套鞋」还是「同一套鞋的两态」
③ 若右侧 843/833/848 在**某档位**下 op 变 1 ⇒ 那就是「第二只鞋」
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
PREF = os.path.join(ROOT, '.diag', 'shoesteps')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

WATCH = ['ArtMesh255', 'ArtMesh256', 'ArtMesh257', 'ArtMesh676', 'ArtMesh258',
         'ArtMesh315', 'ArtMesh843', 'ArtMesh833', 'ArtMesh848', 'ArtMesh917',
         'ArtMesh311', 'ArtMesh235', 'ArtMesh838', 'ArtMesh845', 'ArtMesh834']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10424)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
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
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 0; })()", 25)
    time.sleep(2.5)

    print('=' * 92)
    print(f'`ShoseOff` 分档位扫描 · 左右两侧细则（{a.model}）')
    print('=' * 92)

    JS = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const W=%s;
        const out={};
        for(const w of W){
          const i=names.indexOf(w);
          if(i<0){ out[w]=null; continue; }
          const op=+c.getDrawableOpacity(i).toFixed(3);
          let bb=null;
          try{
            const vp=c.getDrawableVertexPositions(i);
            if(vp&&vp.length){
              let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
              for(let k=0;k+1<vp.length;k+=2){
                const x=vp[k], y=vp[k+1];
                if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;
              }
              bb={cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2),
                  w:+(x1-x0).toFixed(2), h:+(y1-y0).toFixed(2)};
            }
          }catch(e){}
          out[w]={op:op, bb:bb};
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(WATCH)

    def setp(v):
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const p=c.getParameterIndex('ShoseOff');"
           "if(p>=0) c.setParameterValueByIndex(p,%s); return 1; }catch(e){ return 0; } })()"
           % v, 25)
        time.sleep(0.4)
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const p=c.getParameterIndex('ShoseOff');"
           "if(p>=0) c.setParameterValueByIndex(p,%s); c.update(); return 1; }catch(e){ return 0; } })()"
           % v, 25)
        time.sleep(0.5)

    for v in (-1, -0.5, 0, 0.5, 1):
        setp(v)
        r = ev(JS, 60)
        try:
            dd = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            dd = {}
        print(f'\n【ShoseOff = {v}】')
        for w in WATCH:
            x = dd.get(w)
            if x is None:
                print(f'    {w:<12} (不存在)')
                continue
            bb = x.get('bb') or {}
            print(f'    {w:<12} op={x.get("op")}  cx={bb.get("cx")} cy={bb.get("cy")}'
                  f'  {bb.get("w")}x{bb.get("h")}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 左侧件（255/256/257/676/258/315, cx≈-3~-6）随档位**显隐切换** ⇒ 那是左脚鞋
  · 右侧件（843/833/848, cx≈8.2~9.3）若某档 op 仍恒 0 ⇒ 右脚鞋**没在渲染**
    ⇒ 但它们的顶点在动 ⇒ **说明它们被 ShoseOff 驱动，只是 opacity 恒 0**
  · ArtMesh917/311 的 cx=-240~-265 属**画布外**（备用/废弃件）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

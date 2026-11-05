#!/usr/bin/env python3
"""「一只鞋」定案：按左右簇列出脚部图元，并检查**渲染顺序 / 被谁遮挡**。

## 已有证据
```
脚部（V 空间 y1 < -1）可见图元 72 个，聚成 3 簇：
  簇1 x=-6.87            1 个
  簇2 x∈[-4.86, 0.19]   43 个   ← 一侧脚
  簇3 x∈[2.67, 7.15]    28 个   ← 另一侧脚
⇒ 两处都有内容 ⇒ 不是"资产缺一只"
```
## 本脚本继续判
```
① 两簇里各自有哪些图元（名字 + 尺寸），看是否成对（左右鞋应该是同构的一对）
② 渲染顺序（renderOrder）：若一侧鞋的 order 早于裙摆 ⇒ 被裙摆盖住 ⇒ 那就"看不见"
③ 逐簇的**像素覆盖率**（用 getDrawableVertexPositions 面积估）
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
PREF = os.path.join(ROOT, '.diag', 'oneshoe5')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10404)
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)

    print('=' * 92)
    print(f'「一只鞋」定案：左右簇明细 + 渲染顺序（{a.model}）')
    print('=' * 92)

    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const rows=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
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
              bb={x0:+x0.toFixed(2),y0:+y0.toFixed(2),x1:+x1.toFixed(2),y1:+y1.toFixed(2),
                  cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2),
                  w:+(x1-x0).toFixed(2), h:+(y1-y0).toFixed(2)};
            }
          }catch(e){}
          if(!bb) continue;
          if(bb.y1 >= -1.0) continue;           /* 只看脚部 */
          rows.push({idx:i, name:nm, op:op, ord:i, bb:bb});
        }
        /* 左簇 = cx < 1.5，右簇 = cx >= 1.5（按实测分界） */
        const L=[], R=[];
        for(const x of rows){ if(x.bb.cx < 1.5) L.push(x); else R.push(x); }
        return JSON.stringify({n:n, total:rows.length, left:L, right:R});
      }catch(e){ return 'ERR:'+e; }
    })()""", 90)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    L = d.get('left') or []
    R = d.get('right') or []
    print(f'  脚部可见 {d.get("total")} 个 ⇒ 左簇 {len(L)} / 右簇 {len(R)}')

    def shape(rows, tag):
        print(f'\n  【{tag}：{len(rows)} 个】')
        # 按尺寸排序，大的在前（鞋本体应该是大件）
        big = sorted(rows, key=lambda x: -(x['bb']['w'] * x['bb']['h']))[:12]
        for x in big:
            bb = x['bb']
            print(f'    {x["name"]:<12} op={x["op"]}  '
                  f'x[{bb["x0"]},{bb["x1"]}] y[{bb["y0"]},{bb["y1"]}]  '
                  f'尺寸 {bb["w"]}x{bb["h"]}')
    shape(L, '左簇')
    shape(R, '右簇')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若左右簇里有**同尺寸同结构**的一对 ⇒ 两只鞋都建模了
    ⇒ 那「只看到一只」= 被上层（裙摆/裙纱）遮住 ⇒ 缺陷在渲染顺序，可通过 order 修
  · 若右簇最大的几个都很小（w*h 远小于左簇）⇒ 右脚只有零碎件，鞋本体缺失
    ⇒ 那是资产本身的问题，只能明确告知''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

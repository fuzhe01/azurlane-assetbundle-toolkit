#!/usr/bin/env python3
"""判「一只鞋」的最终证据：脚部区域（V 空间 y<0）的可见 drawable 几何分布。

## 为什么要这一步
```
已排除：
  · ShoseOff 值：4 个待机组下都是 0，pin=null，无残留
  · ShoseOff 控制的是 x∈[-2.45,-0.4] 那 6 个图元，**几何上不是脚部的鞋**
    （它们 bb 的 y 分别在 1.9~5.4（上半身）和 -3.3~3.0（长条裙摆））
⇒ 截图证实：脚部区域**只有一只黑色高跟鞋**（左上），右侧是裙摆布料
```
## 本脚本回答一个问题
```
脚部（V 空间 y < -1）一共有多少个**可见** drawable？
它们的 x 中心分布是**一簇**还是**两簇**？
  → 一簇  = 模型本身只有一只鞋（美术设计 / 资产缺件）
  → 两簇  = 两只鞋都在，那用户看到的「一只」另有原因（遮挡层顺序）
同时列出这些 drawable 是否被某个**参数**驱动（若是，就能修）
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
PREF = os.path.join(ROOT, '.diag', 'oneshoe4')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10402)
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)

    print('=' * 92)
    print(f'脚部区域可见图元的几何分布（{a.model}）')
    print('=' * 92)

    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const out=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
          const op=+c.getDrawableOpacity(i).toFixed(3);
          if(op<=0.01) continue;                 /* 只看可见的 */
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
                  cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2)};
            }
          }catch(e){}
          if(!bb) continue;
          /* 脚部：V 空间 y 的下方（模型总高约 ±7）⇒ 取 y1 < -1 */
          if(bb.y1 < -1.0){
            out.push({idx:i, name:nm, op:op, bb:bb});
          }
        }
        /* 也统计全部可见 drawable 的 y 范围，确认"下方"阈值对不对 */
        let ymin=1e9, ymax=-1e9;
        for(let i=0;i<n;i++){
          try{
            const vp=c.getDrawableVertexPositions(i);
            if(!vp||!vp.length) continue;
            for(let k=1;k<vp.length;k+=2){ if(vp[k]<ymin)ymin=vp[k]; if(vp[k]>ymax)ymax=vp[k]; }
          }catch(e){}
        }
        return JSON.stringify({total:n, ymin:+ymin.toFixed(2), ymax:+ymax.toFixed(2),
          foot:out});
      }catch(e){ return 'ERR:'+e; }
    })()""", 90)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  总 drawable {d.get("total")}   全模型 y 范围 [{d.get("ymin")}, {d.get("ymax")}]')
    foot = d.get('foot') or []
    print(f'  脚部（y1 < -1）可见图元: **{len(foot)}** 个')
    for x in foot[:20]:
        print(f'    {x}')

    if foot:
        xs = [x['bb']['cx'] for x in foot]
        xs_sorted = sorted(xs)
        print(f'\n  x 中心: {[round(v,2) for v in xs_sorted]}')
        # 简单聚类：相邻差 > 1.5 视为分簇
        clusters = [[xs_sorted[0]]]
        for v in xs_sorted[1:]:
            if v - clusters[-1][-1] > 1.5:
                clusters.append([v])
            else:
                clusters[-1].append(v)
        print(f'  ⇒ 聚成 **{len(clusters)}** 簇:')
        for ci, cl in enumerate(clusters):
            print(f'     簇{ci+1}: x∈[{round(min(cl),2)},{round(max(cl),2)}]  含 {len(cl)} 个')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · **1 簇** ⇒ 模型脚部只有一处有内容 ⇒ 「一只鞋」是资产/姿势本身，参数层无从修
  · **2 簇** ⇒ 两处都有内容，那「只看到一只」是**遮挡顺序**问题（裙摆盖住了一只）
  · 若脚部可见图元很少（<3），说明鞋可能是整块网格，另一只压根没建模''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

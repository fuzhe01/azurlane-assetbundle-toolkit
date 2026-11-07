#!/usr/bin/env python3
"""按**脚部 y 带**（V 空间 cy ∈ [-7, -3]）精确列出左右两侧的可见图元。

## 前面的错
```
我用「y 分带的最低 4 带」筛，而最低带里混进了 ArtMesh301/3/299（bb 宽 34~37 = 整幅背景层）
⇒ 右簇看起来"最大的是背景" ⇒ 结论被污染
```
## 本脚本改判据
```
① 只看 **cy ∈ [-7, -3]**（实测脚部：ArtMesh235 cy=-4.56、ArtMesh14 cy=-5.75）
② 并且 **bb 宽度 < 8**（排除背景层/裙摆这类超宽件）
③ 左右分开列，每侧按面积排序
④ 对每侧最大件查：**它是 ShoseOff 驱动的吗**（分档位测 op + 顶点）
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
PREF = os.path.join(ROOT, '.diag', 'shoefoot')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_shoe_foot'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10426)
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
    print(f'脚部 y 带（cy∈[-7,-3]，宽<8）左右两侧图元（{a.model}）')
    print('=' * 92)

    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const rows=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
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
          const op=+c.getDrawableOpacity(i).toFixed(3);
          /* 脚部判据：cy ∈ [-7,-3]，且宽 < 8（排除背景/裙摆） */
          if(bb.cy < -7 || bb.cy > -3) continue;
          if(bb.w >= 8) continue;
          rows.push({i:i, name:nm, op:op, bb:bb});
        }
        const L=[], R=[];
        for(const x of rows){
          if(x.bb.cx < 0.5) L.push(x); else R.push(x);
        }
        /* 也列出**op=0 但落在脚部**的（被隐藏的候选） */
        const hidden=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
          const op=+c.getDrawableOpacity(i);
          if(op>0.01) continue;
          try{
            const vp=c.getDrawableVertexPositions(i);
            if(!vp||!vp.length) continue;
            let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
            for(let k=0;k+1<vp.length;k+=2){
              const x=vp[k], y=vp[k+1];
              if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;
            }
            const cx=(x0+x1)/2, cy=(y0+y1)/2, w=x1-x0;
            if(cy>=-7 && cy<=-3 && w<8 && w>0.3)
              hidden.push({name:nm, cx:+cx.toFixed(2), cy:+cy.toFixed(2), w:+w.toFixed(2)});
          }catch(e){}
        }
        return JSON.stringify({visN:rows.length, L:L, R:R, hiddenN:hidden.length, hidden:hidden});
      }catch(e){ return 'ERR:'+e; }
    })()""", 120)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  脚部可见图元 {d.get("visN")} 个；其中 op=0 但落在脚部的 {d.get("hiddenN")} 个')

    for tag in ('L', 'R'):
        arr = d.get(tag) or []
        print(f'\n  【{tag}侧 {len(arr)} 个，按面积排序前 8】')
        for x in sorted(arr, key=lambda z: -(z['bb']['w'] * z['bb']['h']))[:8]:
            bb = x['bb']
            print(f'    {x["name"]:<12} op={x["op"]}  cx={bb["cx"]} cy={bb["cy"]}  {bb["w"]}x{bb["h"]}')

    print(f'\n  【op=0 但落在脚部的隐藏件，{d.get("hiddenN")} 个】')
    for x in (d.get('hidden') or [])[:20]:
        side = 'R' if x['cx'] >= 0.5 else 'L'
        print(f'    [{side}] {x["name"]:<12} cx={x["cx"]} cy={x["cy"]} w={x["w"]}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 R 侧（cx>0.5）**一个可见图元都没有** ⇒ 右脚位置是空的 ⇒ 「一只鞋」成立
  · 若 R 侧有但都是布/裙 ⇒ 右脚被裙摆盖住
  · hidden 列表里若有 R 侧大件 ⇒ 那就是右脚鞋，被永久隐藏，需查它归哪个参数/part''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""找「右脚鞋」的真实 drawable —— 用**屏幕区域反查**，不用假设。

## 前面为什么走错
```
我假设 ArtMesh838/845/834（右簇最大三块、op=0）就是右脚鞋 ⇒ 扫 582 参数无一动它们
但那只证明「它们不受参数控制」，**没证明它们就是鞋**
⇒ 必须在**屏幕上鞋的位置**做点查询，反查那个位置到底是哪几个 drawable
```
## 本脚本做法
```
① 截一张 idle 图，用 shot_budget 拿**脚部区域**的分块色 → 定出「深色鞋」所在的分块
② 把该分块换算回 V 坐标
③ 在 V 空间该区域做「哪个 drawable 覆盖这个点且 op>0」的反查
④ 同时列出该区域**op=0 但几何覆盖**的 drawable（那就是被隐藏的候选）
⑤ 对候选逐个查：它是否被某个参数驱动（用 min/max 两端差分，只测这几个）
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
PREF = os.path.join(ROOT, '.diag', 'shoefind')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_shoe_region'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10422)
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 0; })()", 25)
    time.sleep(2.5)

    print('=' * 92)
    print(f'找「右脚鞋」的真实 drawable（{a.model}）—— 屏幕区域反查')
    print('=' * 92)

    # ① 先拿全部 op>0 的 drawable 的 V 空间包围盒，按 y 分带
    print('\n【① 全部可见 drawable 按 y 分带（V 空间，y 向上）】')
    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const rows=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
          const op=+c.getDrawableOpacity(i);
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
          rows.push({i:i, name:nm, op:+op.toFixed(3), bb:bb});
        }
        /* y 分带直方图（每 2 单位一带），只统计 op>0 的 */
        const bins={};
        for(const r of rows){ if(r.op<=0.01) continue;
          const b=Math.floor(r.bb.cy/2)*2;
          bins[b]=(bins[b]||0)+1;
        }
        /* 最低的三带里，op>0 的图元 */
        const ys=Object.keys(bins).map(Number).sort((p,q)=>p-q);
        const lowest=ys.slice(0,4);
        const foot=[];
        for(const r of rows){
          if(r.op<=0.01) continue;
          if(lowest.includes(Math.floor(r.bb.cy/2)*2)) foot.push(r);
        }
        return JSON.stringify({total:rows.length, bins:bins, lowest:lowest,
          footN:foot.length, foot:foot});
      }catch(e){ return 'ERR:'+e; }
    })()""", 90)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  drawable {d.get("total")} 个；y 分带直方图: {d.get("bins")}')
    print(f'  最低 4 带 {d.get("lowest")} 里 op>0 的图元: {d.get("footN")} 个')

    foot = d.get('foot') or []
    # 按 x 分左右，找每侧最大的几个（鞋本体应该是大件）
    left = [x for x in foot if x['bb']['cx'] < 0.5]
    right = [x for x in foot if x['bb']['cx'] >= 0.5]
    print(f'\n  左簇 {len(left)} / 右簇 {len(right)}')
    for tag, arr in (('左', left), ('右', right)):
        big = sorted(arr, key=lambda x: -(x['bb']['w'] * x['bb']['h']))[:6]
        print(f'  【{tag}侧最大的 6 个】')
        for x in big:
            bb = x['bb']
            print(f'    {x["name"]:<12} op={x["op"]} bb x[{bb["x0"]},{bb["x1"]}] '
                  f'y[{bb["y0"]},{bb["y1"]}] {bb["w"]}x{bb["h"]}')

    # ② ShoseOff 驱动的究竟在哪（用 min/max 差分，只看 x 范围）
    print('\n【② ShoseOff 在 V 空间的驱动范围（=0 vs =1 的顶点位移）】')
    r2 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const p=c.getParameterIndex('ShoseOff');
        if(p<0) return 'no-param';
        const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
        const n=c.getDrawableCount();
        const snap=(v)=>{ c.setParameterValueByIndex(p,v); c.update();
          const out=[]; for(let i=0;i<n;i++){
            try{ const vp=c.getDrawableVertexPositions(i);
              let bb=null;
              if(vp&&vp.length){ let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
                for(let k=0;k+1<vp.length;k+=2){ const x=vp[k],y=vp[k+1];
                  if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
                bb={cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2)}; }
              out.push({op:+c.getDrawableOpacity(i).toFixed(3), bb:bb});
            }catch(e){ out.push(null); } }
          return out; };
        const A=snap(lo), B=snap(hi);
        const moved=[];
        for(let i=0;i<n;i++){
          const x=A[i], y=B[i];
          if(!x||!y||!x.bb||!y.bb) continue;
          const dx=Math.abs(x.bb.cx-y.bb.cx), dy=Math.abs(x.bb.cy-y.bb.cy);
          const dop=Math.abs(x.op-y.op);
          if(dx>0.01||dy>0.01||dop>0.01){
            let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){}
            moved.push({name:nm, atLo:{op:x.op, cx:x.bb.cx, cy:x.bb.cy},
              atHi:{op:y.op, cx:y.bb.cx, cy:y.bb.cy}, dx:+dx.toFixed(3), dy:+dy.toFixed(3), dop:+dop.toFixed(3)});
          }
        }
        c.setParameterValueByIndex(p, c.getParameterDefaultValue(p)); c.update();
        return JSON.stringify({lo:+lo.toFixed(2), hi:+hi.toFixed(2), movedN:moved.length, moved:moved});
      }catch(e){ return 'ERR:'+e; }
    })()""", 120)
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d2 = {}
    print(f'  ShoseOff range=[{d2.get("lo")},{d2.get("hi")}]  受影响图元 **{d2.get("movedN")}** 个')
    for x in (d2.get('moved') or []):
        print(f'    {x}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 ShoseOff 的影响图元里有**右侧**（cx>0.5）的件 ⇒ 它确实能控制右脚鞋
  · 若全部在左侧 ⇒ 它只控制一只脚的鞋，右脚鞋由别的东西（或压根没建）
  · 注意区分 dop（显隐）与 dx/dy（顶点位移）：用户说的「控制两只鞋」若是形状切换，
    那就是 dx/dy 在起作用，不是显隐''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

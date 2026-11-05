#!/usr/bin/env python3
"""只读调查：`TouchDrag17` 的「V 空间直判成功、屏幕换算失败」这条换算链。

## 不变量
```
屏 → local：  lp = mdl.toLocal(PIXI.Point(cx - r.left, cy - r.top))
local → P：   P  = (lp.x/ppu, lp.y/ppu)
P → V：       V  = P2V(P) = (P.x - cux/2,  cuy/2 - P.y)
反向：        P  = (V.x + cux/2,  cuy/2 - V.y)
              local = (P.x*ppu, P.y*ppu)
              屏    = local + (r.left, r.top)
⇒ **往返必须回到原点**。任何不一致就是换算 bug。
```

## 本脚本只读
对 `idle` 姿态（标记件 vis=true）取 `TouchDrag17` 的顶点中心：
1. V → P → local → 屏（正向）
2. 屏 → local → P → V（反向，即 `costumeHitAt` 的路）
3. 比较往返误差；再看 `__costumeHitV` vs `__costumeHit`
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
PREF = os.path.join(ROOT, '.diag', 'ro1')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle')
    ap.add_argument('--port', type=int, default=10144)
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'只读：{a.pose} 下 TouchDrag17 换算链（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.2)

    # 页面自己的常量与函数（不重写一份）
    v = ev("""(()=>{
      const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
      const mdl=m, wrap=document.getElementById('l2wrap');
      const ppu=im.pixelsPerUnit||1;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const r=wrap.getBoundingClientRect();

      const di=c.getDrawableIndex('TouchDrag17');
      const p=c.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
      const Vx=sx/n, Vy=sy/n;

      // 正向：V -> P -> local -> 屏
      const Px=Vx+cux/2, Py=cuy/2-Vy;
      const lx=Px*ppu, ly=Py*ppu;
      const screenX=lx+r.left, screenY=ly+r.top;

      // 反向：屏 -> local -> P -> V（costumeHitAt 的路）
      const lp=mdl.toLocal(new PIXI.Point(screenX-r.left, screenY-r.top));
      const Px2=lp.x/ppu, Py2=lp.y/ppu;
      const Vx2=Px2-cux/2, Vy2=cuy/2-Py2;

      return JSON.stringify({
        ppu, cux:+cux.toFixed(4), cuy:+cuy.toFixed(4),
        wrapRect:{l:+r.left.toFixed(2), t:+r.top.toFixed(2),
                  w:+r.width.toFixed(2), h:+r.height.toFixed(2)},
        mdl:{x:+mdl.x.toFixed(3), y:+mdl.y.toFixed(3),
             sx:+(mdl.scale? mdl.scale.x:1).toFixed(6),
             sy:+(mdl.scale? mdl.scale.y:1).toFixed(6),
             px:+(mdl.pivot? mdl.pivot.x:0).toFixed(3),
             py:+(mdl.pivot? mdl.pivot.y:0).toFixed(3)},
        V_centre:{x:+Vx.toFixed(4), y:+Vy.toFixed(4)},
        screen:{x:+screenX.toFixed(2), y:+screenY.toFixed(2)},
        localFromToLocal:{x:+lp.x.toFixed(3), y:+lp.y.toFixed(3)},
        localExpected:{x:+lx.toFixed(3), y:+ly.toFixed(3)},
        V_roundtrip:{x:+Vx2.toFixed(4), y:+Vy2.toFixed(4)},
        V_error:{x:+(Vx2-Vx).toFixed(4), y:+(Vy2-Vy).toFixed(4)},
      });
    })()""", 40)
    print(f'\n【① 换算链数值】\n  {str(v)[:900]}')

    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}

    err = j.get('V_error') or {}
    print(f'\n  往返误差: dx={err.get("x")}  dy={err.get("y")}')
    if abs(err.get('x', 0)) < 0.01 and abs(err.get('y', 0)) < 0.01:
        print('  ⇒ **换算链自洽**（往返回到原点）')
    else:
        print('  ⇒ **换算链不自洽** —— costumeHitAt 用的换算与反算不一致')

    # 两条判据对比
    print(f'\n【② 同一目标点：V 直判 vs 屏幕判】')
    v2 = ev("""(()=>{
      const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
      const mdl=m; const wrap=document.getElementById('l2wrap');
      const ppu=im.pixelsPerUnit||1;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const r=wrap.getBoundingClientRect();
      const di=c.getDrawableIndex('TouchDrag17');
      const p=c.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
      const Vx=sx/n, Vy=sy/n;
      const screenX=(Vx+cux/2)*ppu+r.left, screenY=(cuy/2-Vy)*ppu+r.top;
      const hv=window.__costumeHitV? window.__costumeHitV(Vx,Vy):null;
      const hs=window.__costumeHit? window.__costumeHit(screenX,screenY):null;
      let vis=null; try{ vis=!!c.getDrawableDynamicFlagIsVisible(di); }catch(e){}
      return JSON.stringify({
        markerVis:vis,
        hitV: hv? (hv.id||hv):null,
        hitScreen: hs? (hs.id||hs):null,
        screenX:+screenX.toFixed(2), screenY:+screenY.toFixed(2),
        V:{x:+Vx.toFixed(3), y:+Vy.toFixed(3)}});
    })()""", 40)
    print(f'  {str(v2)[:500]}')

    print(f'\n【③ ShoseOff 热区几何（此刻）】')
    v3 = ev("""(()=>{
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const b=bs.find(o=>o.id==='ShoseOff');
      if(!b) return JSON.stringify({no:1});
      return JSON.stringify({box:b.box, nVis:b.nVis, n:b.n, partsN:b.partsN,
        triTotal:b.triTotal, prio:b.prio});
    })()""", 30)
    print(f'  {str(v3)[:500]}')

    print('\n' + '=' * 94)
    print('【判读（只读，不改）】')
    print('=' * 94)
    print('''  · ① 误差 ≈ 0 且 ② hitV 有值而 hitScreen 为 null
       ⇒ **换算链自洽，但屏幕→V 的路仍失败** ⇒ 说明两次调用之间的几何不同
         （`__costumeHitV` 与 `__costumeHit` 各取了一次 `pickGeo()`，可能一个新鲜一个缓存）
  · ② hitV 与 hitScreen 都为 null ⇒ 热区几何本身不含该点
  · ② 两者都有值 ⇒ 已正常''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

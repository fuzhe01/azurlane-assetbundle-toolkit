#!/usr/bin/env python3
"""只读：#2 的最终判定 —— idle9 下三个区（15/16/17）是否**全都**点不动？

## 用户已知
「15/16 有条件关系是对的」——Stock1 全光腿后 15 移出画布、Stock2 全丝袜后 16 移出画布。
「idle9 时 touchdrag17 点击无反应」——用户把它当 bug。

## 关键问题
若 **15/16 在 idle9 下也点不动**，而用户认为它们"是对的"，
那么 **17 在 idle9 下点不动就是同一类现象**，不是 bug。

## 本脚本只读
在 idle9 下，对三个区各自的**标记件位置**做真实点击，比较结果：
- 若三个都无变化 ⇒ 一致行为，17 不特殊
- 若 15/16 有变化而 17 没有 ⇒ 17 确实特殊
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
PREF = os.path.join(ROOT, '.diag', 'ro4')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

CASES = [('TouchDrag15', 'Stock1'), ('TouchDrag16', 'Stock2'), ('TouchDrag17', 'ShoseOff')]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_three_areas_idle9'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10150)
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
    print(f'只读：{a.pose} 下三个区是否**全都**点不动（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.2)

    # 先看该姿态下三个标记件位置（含是否在画布外）
    print(f'\n【① 三个标记件在该姿态的位置与可见性】')
    info = {}
    for marker, param in CASES:
        v = ev("""(()=>{
          const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
          const wrap=document.getElementById('l2wrap');
          const ppu=im.pixelsPerUnit||1;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const s=m.scale? m.scale.x : 1;
          const mx=m.x||0, my=m.y||0;
          const r=wrap.getBoundingClientRect();
          const di=c.getDrawableIndex(%s);
          let vis=null; try{ vis=!!c.getDrawableDynamicFlagIsVisible(di); }catch(e){}
          const p=c.getDrawableVertexPositions(di);
          if(!p||p.length<2) return JSON.stringify({no:'no vertex'});
          let sx=0,sy=0,n=0;
          for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
          const Vx=sx/n, Vy=sy/n;
          const cx = r.left + mx + (Vx + cux/2)*ppu*s;
          const cy = r.top  + my + (cuy/2 - Vy)*ppu*s;
          const inWrap = cx>=r.left && cx<=r.right && cy>=r.top && cy<=r.bottom;
          const hs=window.__costumeHit? window.__costumeHit(cx,cy):null;
          return JSON.stringify({vis, V:{x:+Vx.toFixed(1), y:+Vy.toFixed(1)},
            screen:{x:+cx.toFixed(0), y:+cy.toFixed(0)}, inWrap,
            hit: hs? (hs.id||hs):null});
        })()""" % json.dumps(marker), 35)
        try:
            j = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            j = {}
        info[marker] = j
        print(f'  {marker:<14} vis={str(j.get("vis")):<6} 屏幕=({j.get("screen", {}).get("x")},'
              f'{j.get("screen", {}).get("y")}) inWrap={j.get("inWrap")} 命中={j.get("hit")}')

    # 真实点击（用标记件位置，即使在画布外也点 —— 用来证明"点不到"）
    print(f'\n【② 真实点击各标记件位置】')
    for marker, param in CASES:
        j = info.get(marker) or {}
        sc = j.get('screen') or {}
        cx, cy = sc.get('x'), sc.get('y')
        if cx is None:
            print(f'  {marker}: 无坐标，跳过')
            continue

        def readp():
            return ev("""(()=>{
              const c=window.__l2ModelRef().internalModel.coreModel;
              const ix=c.getParameterIndex(%s);
              return JSON.stringify({v:+c.getParameterValueByIndex(ix)});
            })()""" % json.dumps(param), 25)

        before = readp()
        ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
            clientX:%d, clientY:%d, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)});
          wrap.dispatchEvent(mk('pointerdown'));
          try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
            clientX:%d, clientY:%d, pointerId:1, button:0})); }catch(e){}
          return 1;
        })()""" % (cx, cy, cx, cy), 30)
        time.sleep(1.2)
        after = readp()
        print(f'  {marker:<14}→{param:<10} 点击前 {before} → 点后 {after}')

    print('\n' + '=' * 94)
    print('【判读（只读，不改）】')
    print('=' * 94)
    print('''  · 三个区**都**无变化 ⇒ 一致行为，17 不特殊（idle9 下真源也不会命中，因为 vis=false）
  · 只有 17 无变化 ⇒ 17 确实特殊，继续查
  · 注意 `TouchDrag16` 的标记件在 idle9 下 x≈-420（**画布外**）⇒ 用户说的"被移出画布"就是这个''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

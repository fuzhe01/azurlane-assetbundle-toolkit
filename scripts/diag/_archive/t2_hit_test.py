#!/usr/bin/env python3
"""T2 收尾（用产品自己的 `__costumeHit`）：确认点击位置命中哪个热区。

## 上一版的问题
我读 `__l2CostumeBoxes()` 里 `ShoseOff` 的 `n/nVis/box`，读到 undefined。
**但 `costumeBoxes()` 的元素字段名我并没有核实** —— 直接猜了 `n/nVis/box`。
⇒ 判据应当用**产品自己的命中函数** `__costumeHit(cx,cy)`（与 `onUp` 同一个），
   而不是我自己去读内部字段。

## 判据（三级）
| 断言 | 内容 |
|---|---|
| Q1 | `__costumeHit(热区中心)` 返回 `ShoseOff` |
| Q2 | 该点 `__l2LocalHitAll` 的判定区与热区面积比 |
| Q3 | 真实点击后 `ShoseOff` 变化 |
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
PREF = os.path.join(ROOT, '.diag', 't2hit')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--draw', default='TouchDrag17')
    ap.add_argument('--port', type=int, default=10014)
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
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40):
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
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 90)
    print(f'T2 收尾（产品自己的 __costumeHit，{a.model} / {a.draw}）')
    print('=' * 90)

    # 用 __costumeScreenOf（若存在）拿到可靠坐标
    print(f'\n【坐标与命中】')
    v = ev(f"""(()=>{{
      const out={{}};
      out.hasScreenOf = typeof window.__costumeScreenOf;
      // 用产品出口取屏幕点
      let cx=null, cy=null;
      if(out.hasScreenOf){{
        const s=window.__costumeScreenOf('ShoseOff');
        if(s){{ cx=s.x; cy=s.y; }}
      }}
      if(cx===null){{
        // 退回：drawable 顶点中心
        const m=window.__l2ModelRef(); const im=m.internalModel; const core=im.coreModel;
        const di=core.getDrawableIndex('{a.draw}');
        const p=core.getDrawableVertexPositions(di);
        let sx=0,sy=0,n=0;
        for(let k=0;k+1<p.length;k+=2){{ sx+=p[k]; sy+=p[k+1]; n++; }}
        const pvx=sx/n, pvy=sy/n;
        const ppu=im.pixelsPerUnit||1;
        const cux2=im.width/ppu, cuy2=im.height/ppu;
        const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
        const wr=document.getElementById('l2wrap').getBoundingClientRect();
        cx=wr.left+g.x; cy=wr.top+g.y;
      }}
      out.cx=cx; out.cy=cy;
      out.hit = (window.__costumeHit? window.__costumeHit(cx,cy) : null);
      out.local = (window.__l2LocalHitAll? window.__l2LocalHitAll(cx,cy) : null);
      return JSON.stringify(out);
    }})()""", 40)
    print(f'  {str(v)[:500]}')

    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    cx, cy = j.get('cx'), j.get('cy')

    # Q1
    hit = j.get('hit')
    hitid = None
    if isinstance(hit, dict):
        hitid = hit.get('id')
    elif isinstance(hit, str):
        hitid = hit
    print(f'\n  Q1 __costumeHit → {hitid}   {"✅ 命中热区" if hitid else "❌ 未命中任何热区"}')

    # Q2 面积比
    local = j.get('local') or []
    aMin = min([o.get('area') for o in local if isinstance(o.get('area'), (int, float)) and o['area'] > 0] or [None]) if local else None
    print(f'  Q2 判定区 {len(local)} 个，最小面积 {aMin}')

    # Q3 真实点击
    if cx is not None:
        print(f'\n【Q3 真实点击 ({cx:.0f},{cy:.0f})】')
        ev(f"""(()=>{{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {{bubbles:true,cancelable:true,
            clientX:{cx}, clientY:{cy}, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)}});
          wrap.dispatchEvent(mk('pointerdown'));
          try{{ window.dispatchEvent(new PointerEvent('pointerup', {{bubbles:true,
            clientX:{cx}, clientY:{cy}, pointerId:1, button:0}})); }}catch(e){{}}
          return 1;
        }})()""", 30)
        time.sleep(1.5)
        v4 = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const o={};
          for(const pn of ['ShoseOff','Param352']){ const i=c.getParameterIndex(pn);
            o[pn]= i>=0? +c.getParameterValueByIndex(i):null; }
          return JSON.stringify(o);
        })()""", 25)
        print(f'  点击后: {v4}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · Q1 命中 'ShoseOff' ⇒ 热区几何有效
  · Q3 ShoseOff 变化 ⇒ **T2 修复成功**
  · Q1 命中但 Q3 不变 ⇒ 面积裁决把它让给了判定区（cArea>aMin）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

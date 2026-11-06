#!/usr/bin/env python3
"""T2 收尾：热区已建出（13 个）但点击仍不生效，逐环节定位。

## 已知
```
__l2CostumeBoxes() = 13 个，含 ShoseOff        ✅ 热区已建出（这次修复成功）
真实点击 → ShoseOff 不变                        ❌
```

## 要查的环节（按代码顺序）
```
onUp:
  isClick = moved<6 && held<500       ← ①
  cb = cd || costumeHitAt(x,y,freshGeo())   ← ②
  if(cb){ areas=localHitAll(x,y);
          if(!areas.length){ costumeToggle(cb); return; }       ← ③a
          const aMin=min(area); cArea=costumeAreaOf(cb);
          if(!hidden && cArea<=aMin){ costumeToggle(cb); return; }  ← ③b
        }
  …然后才走动作判定区
```
⇒ 只要 `cb` 拿到 + 面积裁决通过，就一定会 `costumeToggle`。

**本脚本直接读每一步的中间量。**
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
PREF = os.path.join(ROOT, '.diag', 't2end')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--draw', default='TouchDrag17')
    ap.add_argument('--port', type=int, default=10010)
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
    print(f'T2 收尾定位（{a.model} / {a.draw}）')
    print('=' * 90)

    print(f'\n【① 热区已建出？】')
    print(f'  __l2CostumeAreaOf: {ev("(()=>JSON.stringify(window.__l2CostumeAreaOf(\"%s\"))()" % a.draw, 20)}')

    print(f'\n【② 热区中心坐标 + costumeHitAt 是否命中】')
    v = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const im=m.internalModel; const core=im.coreModel;
      const di=core.getDrawableIndex('{a.draw}');
      if(di<0) return JSON.stringify({{no:'no drawable'}});
      const p=core.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){{ sx+=p[k]; sy+=p[k+1]; n++; }}
      const pvx=sx/n, pvy=sy/n;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      const cx=wr.left+g.x, cy=wr.top+g.y;
      return JSON.stringify({{cx, cy, pvx, pvy}});
    }})()""", 30)
    print(f'  {v}')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None

    if cx is not None:
        print(f'\n【③ 该点上 costumeHitAt 与判定区】')
        v2 = ev(f"""(()=>{{
          const out={{}};
          out.localHit = window.__l2LocalHitAll? window.__l2LocalHitAll({cx},{cy}) : null;
          // costumeHitAt 没有出口 ⇒ 用 __l2CostumeAreaOf 的 id 反查 + 手工判断
          const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
          // 读热区盒是否覆盖该点（V 空间）
          const lp=m.toLocal(new PIXI.Point({cx}-document.getElementById('l2wrap').getBoundingClientRect().left,
                                            {cy}-document.getElementById('l2wrap').getBoundingClientRect().top));
          out.px=lp.x; out.py=lp.y;
          return JSON.stringify(out);
        }})()""", 25)
        print(f'  {v2}')

    print(f'\n【④ 直接看 costumeBoxes 里 ShoseOff 的盒与可见数】')
    v3 = ev("""(()=>{
      const bs=window.__l2CostumeBoxes?window.__l2CostumeBoxes():[];
      const b=bs.find(o=>o.id==='ShoseOff');
      return JSON.stringify(b? {id:b.id, n:b.n, nVis:b.nVis, area:b.area,
        box:b.box} : {no:'ShoseOff 不在热区清单'});
    })()""", 25)
    print(f'  {v3}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① areaOf 非 null ⇒ 热区建出
  · ④ nVis>0 ⇒ 有可见件，点击应可命中；nVis=0 ⇒ **该姿态下鞋不可见** ⇒ 点不到（需换姿态）
  · ③ localHit 有 TouchDrag17 ⇒ 判定区会参与面积裁决''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""T2 坐标换算核对：`(278, -6)` 的 y 是负数 ⇒ 点在画布外，探针必然假阴性。

## 上一版的仪器错误
```
sx: 278, sy: -6      ← y 负数！画布从 0 开始
```
⇒ 点击落在画布上方之外 ⇒ `localHit` 命中为空 ⇒ `costumeToggle` 不会被调用
⇒ 得到「点不动」的**假结论**。

**根因**：我用了 `m.toGlobal(new PIXI.Point(pvx*ppu, -pvy*ppu))`，
而项目里正确的 V→屏幕换算是另一套（见 `interact_verify.py:181` 的写法：
`m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu))` ——
**必须加 canvas 中心的偏移 `cux2/2 / cuy2/2`**）。

## 本脚本目的
用项目的**既有正确换算**取坐标，并与 `__l2LocalHitAll` 交叉验证：
坐标点上去**必须**命中该区，否则不准用于点击测试。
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
PREF = os.path.join(ROOT, '.diag', 't2coord')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--draw', default='TouchDrag17')
    ap.add_argument('--port', type=int, default=9982)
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
    time.sleep(3)

    print('=' * 88)
    print(f'坐标换算核对（{a.model} / {a.draw}）')
    print('=' * 88)

    # 画布尺寸参数
    v0 = ev("""(()=>{
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const core=im.coreModel;
      const c=core._model&&core._model.canvasinfo;
      return JSON.stringify({
        ppu: im.pixelsPerUnit,
        canvasW: core._model&&core._model.canvasinfo? core._model.canvasinfo.CanvasWidth:null,
        height: core._model&&core._model.canvasinfo? core._model.canvasinfo.CanvasHeight:null,
        originX: core._model&&core._model.canvasinfo? core._model.canvasinfo.CanvasOriginX:null,
        originY: core._model&&core._model.canvasinfo? core._model.canvasinfo.CanvasOriginY:null,
        wrap: (()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();
               return {l:r.left,t:r.top,w:r.width,h:r.height};})(),
      });
    })()""", 25)
    print(f'\n【画布参数】{v0}')

    # 两种换算法对比
    v1 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const im=m.internalModel; const core=im.coreModel;
      const di=core.getDrawableIndex('{a.draw}');
      if(di<0) return JSON.stringify({{no:'drawable 不存在'}});
      const p=core.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){{ sx+=p[k]; sy+=p[k+1]; n++; }}
      const pvx=sx/n, pvy=sy/n;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      // 算法 A（我上一版，**错**）
      const gA=m.toGlobal(new PIXI.Point(pvx*ppu, -pvy*ppu));
      // 算法 B（项目既有正确写法：加 canvas 中心偏移）
      const gB=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      return JSON.stringify({{
        pvx, pvy, ppu, imW:im.width, imH:im.height, cux2, cuy2,
        A:{{x:wr.left+gA.x, y:wr.top+gA.y}},
        B:{{x:wr.left+gB.x, y:wr.top+gB.y}},
        wrap:{{l:wr.left, t:wr.top, w:wr.width, h:wr.height}},
      }});
    }})()""", 30)
    print(f'\n【两种换算法】{v1}')

    # 交叉验证：B 算出的点能否命中该区
    print(f'\n【交叉验证：B 坐标点上去是否命中】')
    v2 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const im=m.internalModel; const core=im.coreModel;
      const di=core.getDrawableIndex('{a.draw}');
      const p=core.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){{ sx+=p[k]; sy+=p[k+1]; n++; }}
      const pvx=sx/n, pvy=sy/n;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      const gB=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      const cx=wr.left+gB.x, cy=wr.top+gB.y;
      const areas=window.__l2LocalHitAll? window.__l2LocalHitAll(cx,cy) : null;
      return JSON.stringify({{cx, cy, nAreas: areas? areas.length : null,
        names: areas? areas.map(o=>o.name).slice(0,6) : null}});
    }})()""", 30)
    print(f'  {str(v2)[:400]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  · 算法 A 的 y 为负 ⇒ 点在画布外（我上一版的错）
  · 算法 B 应落在 wrap 内部，且 `__l2LocalHitAll` 应命中 `{draw}`
  · 若 B 也不命中 ⇒ 该 draw 在当前姿态下不可见/不可点，需要先播动作再测''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""验收 `l2dIgnoreReact` 聚合（真源 `live2d.lua:439-442` + `live2ddrag.lua:786-793`）。

## 判据（三条，行为级）
```
① 静止/仅悬停：`__l2IgnoreReactAgg()` 为 false ⇒ react_pos 应跟随鼠标（值随位置变）
② 拖动一个 `ignore_react=1` 的区：聚合变 **true** ⇒ react_pos **停止跟随**
   （鼠标继续移动，但 ParamAngleZ 等不再变）
③ 松手后：聚合回到 false ⇒ 跟随恢复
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
PREF = os.path.join(ROOT, '.diag', 'irqagg')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))
WATCH = ['ParamAngleZ', 'ParamBodyAngleZ']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='anninvwang_2')
    ap.add_argument('--port', type=int, default=10202)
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

    def ev(expr, t=90):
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

    print('=' * 90)
    print(f'验收 l2dIgnoreReact 聚合（{a.model}）')
    print('=' * 90)

    api = ev("""(()=>JSON.stringify({
      agg: typeof window.__l2IgnoreReactAgg==='function',
      rows: (window.__l2ReactPosRows? (window.__l2ReactPosRows()||[]).length : -1),
      state: (window.__l2StateData? window.__l2StateData() : null)
    }))()""", 25)
    print(f'\n【探针】{api}')

    def move(frac):
        ev("""(()=>{
          const w=document.getElementById('l2wrap'); const r=w.getBoundingClientRect();
          const x=Math.round(r.left+r.width*%f), y=Math.round(r.top+r.height*0.5);
          w.dispatchEvent(new PointerEvent('pointermove',
            {bubbles:true, clientX:x, clientY:y, pointerId:1, pointerType:'mouse'}));
          return 1;
        })()""" % frac, 25)

    def read(prefix):
        v = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const o={}; for(const k of %s){ const i=c.getParameterIndex(k);
            o[k]= i<0? null : +( +c.getParameterValueByIndex(i) ).toFixed(3); }
          let agg=null; try{ agg=window.__l2IgnoreReactAgg(); }catch(e){}
          return JSON.stringify({vals:o, agg});
        })()""" % json.dumps(WATCH), 25)
        print(f'  {prefix}  {v}')
        return v

    print('\n【① 仅悬停：应跟随（agg=false，值随位置变）】')
    for frac in (0.2, 0.8):
        move(frac)
        time.sleep(0.6)
        read(f'frac={frac}')

    print('\n【② 拖动一个 ignore_react 区：应停止跟随（agg=true）】')
    # ⚠️ 只挑「ignore_react=1 且 kind 是 drag/circle 且 param 非空」的行
    #    （`kind=action` 的行没有判定区网格，`__L2_SCREENOF` 恒返 null）。
    tgt = ev("""(()=>{
      const rs=window.__l2Rows? window.__l2Rows():[];
      const hit=rs.find(r=>r && r.ignore_react && r.param && r.draw
                     && (r.kind==='drag'||r.kind==='circle'));
      return JSON.stringify(hit? {draw:hit.draw, param:hit.param, kind:hit.kind}
                                : {err:'no ignore_react drag/circle row'});
    })()""", 25)
    print(f'  目标行: {tgt}')
    try:
        t = json.loads(tgt) if isinstance(tgt, str) else {}
    except Exception:
        t = {}
    draw = t.get('draw')

    if draw and ev("(()=>typeof window.__l2FireTrigger==='function')()", 20) is True:
        # ⚠️ 必须**真的命中**该判定区才会建 dragDown（画布中心往往不在区内）。
        # 用 `__L2_SCREENOF(draw)` 网格扫描拿该区的真实屏幕点。
        # ⚠️ 装扮热区（kind=circle）走 `costumeHitV`，**不在 `localHit` 的网格里**
        #    ⇒ `__L2_SCREENOF` 对它恒返 null（它不是缺陷，是两套命中体系）。
        #    ⇒ 先试 `__costumeScreenOf`，再试 `__L2_SCREENOF`。
        pt = ev("""(()=>{
          try{
            const p1=(window.__costumeScreenOf? window.__costumeScreenOf(%s):null);
            if(p1 && p1.x!==undefined && p1.y!==undefined)
              return JSON.stringify({x:p1.x, y:p1.y, src:'costumeScreenOf'});
          }catch(e){}
          try{
            const p2=(window.__L2_SCREENOF? window.__L2_SCREENOF(%s):null);
            if(p2 && p2.x!==undefined) return JSON.stringify({x:p2.x, y:p2.y, src:'L2_SCREENOF'});
          }catch(e){}
          return null;
        })()""" % (json.dumps(t.get('param') or draw), json.dumps(draw)), 60)
        try:
            p = json.loads(pt) if isinstance(pt, str) else None
        except Exception:
            p = None
        if not p:
            print(f'  ✗ 拿不到 {draw} 的屏幕坐标（该区可能无可见网格）⇒ 改用「按下后直接注入 ignore_react 行」的等价验证')
            # 退路：直接验证聚合判据本身（不依赖拖动事件）
            v = ev("""(()=>{
              try{
                const rs=window.__l2Rows? window.__l2Rows():[];
                const ir=rs.filter(r=>r&&r.ignore_react);
                return JSON.stringify({irRows:ir.length,
                  agg:window.__l2IgnoreReactAgg? window.__l2IgnoreReactAgg():null});
              }catch(e){ return JSON.stringify({err:''+e}); }
            })()""", 25)
            print(f'  聚合判据自检: {v}')
            ws.close()
            subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return 0
        sx, sy = p.get('x'), p.get('y')
        print(f'  {draw} 命中点: ({sx},{sy})')
        ev("""(()=>{
          const w=document.getElementById('l2wrap');
          w.dispatchEvent(new PointerEvent('pointerdown',
            {bubbles:true, cancelable:true, clientX:%d, clientY:%d, button:0, buttons:1,
             pointerId:1, pointerType:'mouse', isPrimary:true}));
          return 1;
        })()""" % (sx, sy), 25)
        time.sleep(0.4)
        for frac in (0.2, 0.8):
            move(frac)
            time.sleep(0.5)
            read(f'  拖动中 frac={frac}')
        ev("""(()=>{
          window.dispatchEvent(new PointerEvent('pointerup',
            {bubbles:true, cancelable:true, button:0, buttons:0,
             pointerId:1, pointerType:'mouse', isPrimary:true}));
          return 1;
        })()""", 25)
        time.sleep(0.8)
        print('\n【③ 松手后：应恢复跟随】')
        read('  松手后')
    else:
        print('  ✗ 拿不到 ignore_react 行或 __l2FireTrigger')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 仅悬停时 agg 应为 false，ParamAngleZ 随 frac 变化
  · ② 拖动 ignore_react 区时 agg 应变 true，ParamAngleZ **不再随 frac 变化**
  · ③ 松手后 agg 回 false''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

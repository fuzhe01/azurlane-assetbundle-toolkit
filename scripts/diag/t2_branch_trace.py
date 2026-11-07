#!/python
"""T2 定位：点击到底走到哪一步（读 `__l2ClickRule` + 各分支探针）。

## 已知
- 坐标正确（`__l2LocalHitAll` 命中 `TouchDrag17`）✅
- 真实点击后 `ShoseOff` **不变** ❌

## 要区分的三条可能
| # | 分支 | 判据 |
|---|---|---|
| A | `isClick=false`（被当成拖动）| `__l2ClickRule.isClick` |
| B | `cb` 为 null（热区没登记）| `__l2CostumeAreaOf` |
| C | 面积裁决判给判定区 | `cArea > aMin` |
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
PREF = os.path.join(ROOT, '.diag', 't2step')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_branch_trace'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--draw', default='TouchDrag17')
    ap.add_argument('--port', type=int, default=9990)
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

    print('=' * 90)
    print(f'T2 分支定位（{a.model} / {a.draw}）')
    print('=' * 90)

    # ① 热区是否登记
    v1 = ev(f"""(()=>{{
      try{{
        const r=window.__l2CostumeAreaOf('{a.draw}');
        const all=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[]);
        return JSON.stringify({{areaOf:r, boxCount:all.length,
          ids:(all||[]).map(o=>o.id).slice(0,20)}});
      }}catch(e){{ return JSON.stringify({{err:''+e}}); }}
    }})()""", 25)
    print(f'  {str(v1)[:500]}')

    # ② 坐标 + 命中
    print(f'\n【② 坐标与命中】')
    v2 = ev(f"""(()=>{{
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
      const cx=wr.left+g.x, cy=wr.top+g.y;
      const areas=window.__l2LocalHitAll?window.__l2LocalHitAll(cx,cy):null;
      return JSON.stringify({{cx,cy,nAreas:areas?areas.length:null,
        names:areas?areas.map(o=>o.name).slice(0,5):null}});
    }})()""", 30)
    print(f'  {str(v2)[:300]}')

    # ③ 真实点击 + 读 clickRule
    print(f'\n【③ 真实点击 → 读 __l2ClickRule】')
    try:
        j = json.loads(v2) if isinstance(v2, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None
    if cx is None:
        print('  ✗ 无坐标')
        ws.close()
        return 1

    r = ev(f"""(()=>{{
      const wrap=document.getElementById('l2wrap');
      const mk=(tp)=>new PointerEvent(tp, {{bubbles:true,cancelable:true,
        clientX:{cx}, clientY:{cy}, pointerId:1, pointerType:'mouse',
        button:0, buttons:(tp==='pointerup'?0:1)}});
      wrap.dispatchEvent(mk('pointerdown'));
      try{{ window.dispatchEvent(new PointerEvent('pointerup', {{bubbles:true,
        clientX:{cx}, clientY:{cy}, pointerId:1, button:0}})); }}catch(e){{}}
      return JSON.stringify({{clicked:true}});
    }})()""", 30)
    time.sleep(1.2)
    v3 = ev("(()=>JSON.stringify(window.__l2ClickRule||{no:true}))()", 20)
    print(f'  __l2ClickRule: {v3}')

    v4 = ev("""(()=>{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const o={};
      for(const pn of ['ShoseOff','Param352']){ const i=c.getParameterIndex(pn);
        o[pn]= i>=0? +c.getParameterValueByIndex(i):null; }
      return JSON.stringify(o);
    })()""", 20)
    print(f'  点击后参数: {v4}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 若 areaOf=null ⇒ 该 draw **没登记成热区** ⇒ costumeToggle 永远不会被调
  · ③ 若 isClick=false ⇒ 被当成拖动（moved>=6 或 held>=500ms）
  · ② nAreas>0 且 ① 有 area ⇒ 才进入面积裁决''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

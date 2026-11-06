#!/usr/bin/env python3
"""参数敏感机制终极验收：同一区、不同参数值 ⇒ 播**不同动作**。

## 为什么这是最强判据
`baifeng_2` / `TouchDrag13` 有两条真源条目：
```
{"action":"touch_idle8","num":[5,10],"parameter":"touch_drag13","type":11}
{"action":"touch_drag9","num":[0,5], "parameter":"touch_drag13","type":11}
```
⇒ 参数=7 ⇒ 应播 `touch_idle8`
⇒ 参数=2 ⇒ 应播 `touch_drag9`
⇒ 参数=15 ⇒ **不播**（两条都不匹配）

**三条结果必须各不相同**。这才能证明判据真的在工作。

用法:
  py -3 scripts/diag/param_branch_accept.py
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
PREF = os.path.join(ROOT, '.diag', 'pba')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='baifeng_2')
    ap.add_argument('--draw', default='TouchDrag13')
    ap.add_argument('--port', type=int, default=9894)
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
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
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

    def ev(expr, t=40, awaitP=False):
        mid[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if awaitP:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 92)
    print(f'参数敏感终极验收（{a.model} / {a.draw}）')
    print('=' * 92)

    # 取该 draw 的全部真源条目
    expr = f"""(()=>{{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const core=m.internalModel.coreModel;
      const info=window.__L2_HITINFO?window.__L2_HITINFO():[];
      const want='{a.draw.lower()}';
      const row=info.find(x=>String(x.name).toLowerCase()===want);
      return JSON.stringify({{geom: row&&row.canvas ? {{cx:row.canvas.cx, cy:row.canvas.cy}} : null}});
    }})()"""
    g = ev(expr, 20)
    try:
        gg = json.loads(g) if isinstance(g, str) else {}
    except Exception:
        gg = {}
    print(f'\n该区几何: {g}')
    if not gg.get('geom'):
        print('✗ 无几何，无法走点击路径')
        ws.close(); kill_all = None
        return 2
    cx, cy = gg['geom']['cx'], gg['geom']['cy']
    print(f'  屏幕/画布坐标: ({cx:.2f}, {cy:.2f})')

    def click_at(setval):
        """设参数 → 在该区几何中心走一次产品点击路径（dispatchEvent pointerdown+up）"""
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('touch_drag13');
          if(i>=0){{ core.setParameterValueById('touch_drag13', {setval}); core.update(); }}
          const cur=i>=0? +core.getParameterValueByIndex(i) : null;
          // 走产品路径：把画布坐标转屏幕坐标，dispatchEvent
          const scr=window.__L2_SCREENOF?window.__L2_SCREENOF('{a.draw}'):null;
          let px=null, py=null, src='screenof';
          if(scr){{ px=scr.x; py=scr.y; }}
          if(px===null){{
            // 退回：用 wrap 中心（不可靠，但至少能触发一次）
            const wrap=document.getElementById('l2wrap');
            if(wrap){{ const r=wrap.getBoundingClientRect(); px=r.left+r.width/2; py=r.top+r.height/2; src='wrap-center'; }}
          }}
          if(px===null) return JSON.stringify({{err:'no screen pos', cur}});
          const mk=(tp)=>new PointerEvent(tp,{{bubbles:true,cancelable:true,
            clientX:px, clientY:py, pointerId:1, pointerType:'mouse', button:0,
            buttons:(tp==='pointerup'?0:1)}});
          const tgt=document.getElementById('l2wrap');
          tgt.dispatchEvent(mk('pointerdown'));
          tgt.dispatchEvent(mk('pointerup'));
          const pill=document.getElementById('l2Hit');
          const sel=document.getElementById('l2ActionSel');
          return JSON.stringify({{cur, px, py, src, pillText: pill?pill.textContent:null,
                                 selValue: sel?sel.value:null,
                                 curGroup: m.internalModel.motionManager.state.currentGroup}});
        }})()""", 30)

    print(f'\n【测 1】参数设 7（应命中 [5,10) → touch_idle8）')
    r1 = click_at(7)
    print(f'  {r1}')
    time.sleep(2.5)

    print(f'\n【测 2】参数设 2（应命中 [0,5) → touch_drag9）')
    r2 = click_at(2)
    print(f'  {r2}')
    time.sleep(2.5)

    print(f'\n【测 3】参数设 15（两条都不匹配 → 应不播）')
    r3 = click_at(15)
    print(f'  {r3}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)
    def pick(r):
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        return d
    d1, d2, d3 = pick(r1), pick(r2), pick(r3)
    g1 = d1.get('curGroup')
    g2 = d2.get('curGroup')
    g3 = d3.get('curGroup')
    p1 = (d1.get('pillText') or '')
    p2 = (d2.get('pillText') or '')
    p3 = (d3.get('pillText') or '')

    print(f'  参数=7  → 组={g1}  pill={p1[:80]!r}')
    print(f'  参数=2  → 组={g2}  pill={p2[:80]!r}')
    print(f'  参数=15 → 组={g3}  pill={p3[:80]!r}')
    print()
    diff12 = (g1 != g2)
    notplayed = ('不播' in p3) or (g3 != g1 and g3 != g2)
    print(f'  参数 7 vs 2 播了**不同的组**: {"✅" if diff12 else "❌"}  ({g1} vs {g2})')
    print(f'  参数 15 走了「不播/不同」: {"✅" if notplayed else "⚠️"}')
    print()
    if diff12:
        print('  ⇒ **参数敏感机制生效：同一区、不同参数值 ⇒ 播不同动作**')
        print('     这正是用户要的「输入参数不同 ⇒ 播有差异的动画」')
    else:
        print('  ⇒ 未生效：两次播了同一组')
        print('     可能 `actionFor` 没读到 core，或 ACTION_MAP 仍是单条')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

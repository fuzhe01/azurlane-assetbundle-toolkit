#!/usr/bin/env python3
"""T2 终极验收：**真实 DOM 点击**（不调用任何出口）。

## 为什么必须这样
记录里明确写着：
> 走**真实点击路径**（判定区命中 → `fireTrigger`），而不是调 `__l2CostumeById` 面板入口
> （项目既有教训：验交互必须走产品入口，绕过入口会得假绿）

而我前面用 `__l2CostumeById` 测出了「联动生效」—— 那**正是**记录警告的假绿路径。

## 本脚本做法
1. 用 `__l2CostumeAreaOf` / `__l2LocalHitAll` 拿到 `TouchDrag17` 热区的**屏幕坐标**
2. 在该坐标 dispatch 真实的 `pointerdown` + `pointerup`
3. 观察 `ShoseOff` 与 `Param352` 是否同步切换
4. **阴性对照**：点一处空白，确认不会误切换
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
PREF = os.path.join(ROOT, '.diag', 't2click')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_real_click'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--draw', default='TouchDrag17')
    ap.add_argument('--port', type=int, default=9980)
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
    print(f'T2 真实 DOM 点击验收（{a.model} / {a.draw}）')
    print('=' * 90)

    # 拿热区屏幕坐标：从 drawable 顶点中心换算
    v = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const im=m.internalModel; const core=im.coreModel;
      const di=core.getDrawableIndex('{a.draw}');
      if(di<0) return JSON.stringify({{no:'drawable 不存在'}});
      const p=core.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){{ sx+=p[k]; sy+=p[k+1]; n++; }}
      const pvx=sx/n, pvy=sy/n;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      return JSON.stringify({{sx:wr.left+g.x, sy:wr.top+g.y, pvx, pvy}});
    }})()""", 30)
    print(f'\n【热区屏幕坐标】{v}')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('sx'), j.get('sy')
    except Exception:
        cx = cy = None
    if cx is None:
        print('✗ 拿不到坐标')
        ws.close()
        return 1

    def snap(tag):
        r = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const o={};
          for(const pn of ['ShoseOff','Param352']){
            const i=c.getParameterIndex(pn);
            o[pn]= i>=0? +c.getParameterValueByIndex(i) : null;
          }
          return JSON.stringify(o);
        })()""", 20)
        print(f'  [{tag}] {r}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    print(f'\n【初始】')
    s0 = snap('init')

    print(f'\n【真实点击】在 ({cx:.0f}, {cy:.0f}) dispatch pointerdown + pointerup')
    r = ev(f"""(()=>{{
      const wrap=document.getElementById('l2wrap');
      const mk=(tp)=>new PointerEvent(tp, {{bubbles:true,cancelable:true,
        clientX:{cx}, clientY:{cy}, pointerId:1, pointerType:'mouse',
        button:0, buttons:(tp==='pointerup'?0:1)}});
      wrap.dispatchEvent(mk('pointerdown'));
      try{{ window.dispatchEvent(new PointerEvent('pointerup', {{bubbles:true,
        clientX:{cx}, clientY:{cy}, pointerId:1, button:0}})); }}catch(e){{}}
      return JSON.stringify({{clicked:[{cx},{cy}]}});
    }})()""", 30)
    print(f'  {r}')
    time.sleep(1.5)
    s1 = snap('after click1')

    print(f'\n【再点一次】')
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
    s2 = snap('after click2')

    # 阴性对照：点空白
    print(f'\n【阴性对照】点画布左下角空白处')
    ev("""(()=>{
      const wrap=document.getElementById('l2wrap');
      const r=wrap.getBoundingClientRect();
      const px=r.left+20, py=r.top+r.height-20;
      const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
        clientX:px, clientY:py, pointerId:1, pointerType:'mouse',
        button:0, buttons:(tp==='pointerup'?0:1)});
      wrap.dispatchEvent(mk('pointerdown'));
      try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true, clientX:px, clientY:py, pointerId:1, button:0})); }catch(e){}
      return 1;
    })()""", 30)
    time.sleep(1.2)
    s3 = snap('after blank click')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)

    def fmt(s):
        return 'ShoseOff=%s Param352=%s' % (s.get('ShoseOff'), s.get('Param352'))
    print(f'  初始        : {fmt(s0)}')
    print(f'  点一次后    : {fmt(s1)}')
    print(f'  点两次后    : {fmt(s2)}')
    print(f'  点空白后    : {fmt(s3)}')
    print()

    ch1 = (s1.get('ShoseOff') is not None and s0.get('ShoseOff') is not None
           and abs((s1.get('ShoseOff') or 0) - (s0.get('ShoseOff') or 0)) > 0.01)
    link = (s1.get('ShoseOff') is not None and s1.get('Param352') is not None
            and abs((s1.get('ShoseOff') or 0) - (s1.get('Param352') or 0)) < 0.02)
    blank_ok = (s3.get('ShoseOff') == s2.get('ShoseOff'))

    print(f'  P1 真实点击**改变了 ShoseOff**       : {"✅" if ch1 else "❌ 点不动"}')
    print(f'  P2 切换后 **Param352 同档**（联动）  : {"✅" if link else "❌ 未联动"}')
    print(f'  P3 阴性对照：点空白**不改变**        : {"✅" if blank_ok else "❌ 误触发"}')
    print()
    if ch1 and link and blank_ok:
        print('  ⇒ **双脚鞋联动在真实点击路径上生效**')
    elif not ch1:
        print('  ⇒ **真实点击点不动鞋** ⇒ T2 成立（用户反馈是对的）')
        print('     需查：热区是否被别的路径吞掉 / costumeBoxes 是否未登记该区')
    else:
        print('  ⇒ 切换生效但联动未成立 / 或阴性对照误触发')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

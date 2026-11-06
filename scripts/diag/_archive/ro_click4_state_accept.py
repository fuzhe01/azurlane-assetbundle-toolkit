#!/usr/bin/env python3
"""验收 `checkClickAction` 四态机：`focus` 区在不同「上一个动作」下的行为差异。

## 真源期望
```
focus=1 且正在播**同一**动作 → 延迟 0.1s（window.__l2Deferred 计数 +1）
focus=1 且正在播**别的**动作 → down 分支**不触发**（__l2ArmedBlocked +1）
其余                         → 立即（两个计数都不变）
```

## 本脚本
找 `ougen_8` 的 `focus=1` 动作区（`TouchDrag6/7/19`，`focus=1, down=1`），
在三种「上一个动作」状态下点击，读两个计数器。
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
PREF = os.path.join(ROOT, '.diag', 'cc4')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10152)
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'验收 checkClickAction 四态机（{a.model}）')
    print('=' * 94)

    # 列出 focus=1 的动作区及其 action
    print(f'\n【① focus=1 的区（真源 33 行里的 ougen_8 部分）】')
    v = ev("""(()=>{
      const rows=(window.__l2RowsOf? null:null);
      // 直接读 actionFor 的结果
      const out=[];
      for(const nm of ['TouchDrag6','TouchDrag7','TouchDrag19','TouchDrag1','TouchDrag18']){
        const am=window.__l2ActionFor? window.__l2ActionFor(nm):null;
        out.push({nm, action: am? am.action:null, focus: am? !!am.focus:null,
                  down: am? !!am.down:null, type: am? am.type:null});
      }
      return JSON.stringify(out);
    })()""", 30)
    print(f'  {v}')

    def counters():
        return ev("""(()=>JSON.stringify({
          blocked: window.__l2ArmedBlocked||0,
          deferred: window.__l2Deferred||0,
          cg: (window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||''
        }))()""", 25)

    print(f'\n【② 基线】{counters()}')

    # 三个场景
    cases = [
        ('播别的动作 → 点 focus 区', 'touch_drag1', 'TouchDrag6'),
        ('播同一个动作 → 点 focus 区', 'touch_drag1', 'TouchDrag6'),
        ('待机 → 点 focus 区', 'idle', 'TouchDrag6'),
    ]

    for label, prePose, area in cases:
        print(f'\n【{label}】')
        ev("(()=>{ window.__l2ArmedBlocked=0; window.__l2Deferred=0; return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(prePose), 25)
        time.sleep(2.2)
        print(f'  播 {prePose} 后: {counters()}')

        # 在该区中心点击
        v2 = ev("""(()=>{
          const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
          const wrap=document.getElementById('l2wrap');
          const ppu=im.pixelsPerUnit||1;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const s=m.scale? m.scale.x:1; const mx=m.x||0, my=m.y||0;
          const r=wrap.getBoundingClientRect();
          const di=c.getDrawableIndex(%s);
          if(di<0) return JSON.stringify({no:'missing'});
          const p=c.getDrawableVertexPositions(di);
          if(!p||p.length<2) return JSON.stringify({no:'no vertex'});
          let sx=0,sy=0,n=0;
          for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
          const Vx=sx/n, Vy=sy/n;
          const cx=r.left+mx+(Vx+cux/2)*ppu*s;
          const cy=r.top +my+(cuy/2-Vy)*ppu*s;
          return JSON.stringify({cx:+cx.toFixed(0), cy:+cy.toFixed(0), Vx:+Vx.toFixed(1), Vy:+Vy.toFixed(1)});
        })()""" % json.dumps(area), 30)
        print(f'  区 {area} 位置: {v2}')
        try:
            j = json.loads(v2) if isinstance(v2, str) else {}
            cx, cy = j.get('cx'), j.get('cy')
        except Exception:
            cx = cy = None
        if cx is None:
            print('  ✗ 无坐标')
            continue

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
        time.sleep(0.6)
        print(f'  点击后: {counters()}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · 「播别的动作」→ blocked 应 >0（真源 down 分支不触发）
  · 「播同一动作」→ deferred 应 >0（真源延迟 0.1s）
  · 「待机」      → 两者都为 0（立即触发）
  ⚠️ 若三个场景读数相同 ⇒ 四态机没被走到（可能 actionFor 返回的 am.focus 为 false）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())
